"""Transport-only tests: fake legs, no provider, model, or network calls."""

import asyncio
import struct
import unittest

from lab.bridge import BridgeClosed, BridgeConflict, BridgeRegistry, BridgeTimeout


def pcm(*samples):
    return struct.pack("<" + "h" * len(samples), *samples)


class FakeLeg:
    def __init__(self, rate=8000, *, send_gate=None, close_gate=None):
        self.sample_rate = rate
        self.send_gate = send_gate
        self.close_gate = close_gate
        self.received = asyncio.Queue()
        self.sent = []
        self.send_started = asyncio.Event()
        self.close_started = asyncio.Event()
        self.closed = asyncio.Event()
        self.close_calls = 0

    async def send_audio(self, data):
        self.send_started.set()
        if self.send_gate is not None:
            await self.send_gate.wait()
        if self.closed.is_set():
            raise ConnectionError("fake leg is closed")
        self.sent.append(data)
        self.received.put_nowait(data)

    async def close(self):
        self.close_calls += 1
        self.close_started.set()
        if self.close_gate is not None:
            await self.close_gate.wait()
        self.closed.set()


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    def registry(self, **kwargs):
        registry = BridgeRegistry(**kwargs)
        self.addAsyncCleanup(registry.close)
        return registry

    async def receive(self, leg):
        return await asyncio.wait_for(leg.received.get(), .5)

    async def pair(self, registry, a=None, b=None, bridge_id="parent-1"):
        a, b = a or FakeLeg(), b or FakeLeg()
        session = await registry.attach(bridge_id, "A", a)
        self.assertIs(await registry.attach(bridge_id, "B", b), session)
        return session, a, b

    async def test_bidirectional_ordered_routing_without_loopback(self):
        registry = self.registry()
        session, a, b = await self.pair(registry)
        self.assertTrue(session.ready.is_set())
        await asyncio.gather(session.feed("A", pcm(1, 2)), session.feed("B", pcm(-3, -4)))
        await session.feed("A", pcm(5, 6))
        self.assertEqual(await self.receive(b), pcm(1, 2))
        self.assertEqual(await self.receive(b), pcm(5, 6))
        self.assertEqual(await self.receive(a), pcm(-3, -4))
        self.assertEqual(a.sent, [pcm(-3, -4)])
        self.assertEqual(b.sent, [pcm(1, 2), pcm(5, 6)])
        self.assertEqual(session.counters["A_to_B"]["accepted_bytes"], 8)
        self.assertEqual(session.counters["B_to_A"]["sent_bytes"], 4)
        # Public state is a snapshot, not a mutation path.
        session.legs.clear()
        session.counters["A_to_B"]["sent_bytes"] = 999
        self.assertEqual(len(session.legs), 2)
        self.assertEqual(session.counters["A_to_B"]["sent_bytes"], 8)

    async def test_independent_stateful_resampling_in_both_directions(self):
        for target_rate in (16000, 24000):
            with self.subTest(target_rate=target_rate):
                registry = self.registry()
                session, a, b = await self.pair(
                    registry, FakeLeg(8000), FakeLeg(target_rate)
                )
                ratio = target_rate // 8000
                step = 6000 // ratio
                expected_upsampled = pcm(*range(0, 12001, step))
                await session.feed("A", pcm(0, 6000))
                await session.feed("A", pcm(12000))
                upsampled = await self.receive(b) + await self.receive(b)
                self.assertEqual(upsampled, expected_upsampled)

                # Deliberately split at a different boundary on the reverse leg.
                source_samples = list(range(0, 12001, step))
                await session.feed("B", pcm(*source_samples[:3]))
                await session.feed("B", pcm(*source_samples[3:]))
                downsampled = await self.receive(a) + await self.receive(a)
                self.assertEqual(downsampled, pcm(0, 6000, 12000))
                await session.close()

    async def test_pcm_validation_and_sample_rate_validation(self):
        registry = self.registry(max_frame_bytes=8)
        for bad_rate in (0, 7999, 44100, "8000"):
            with self.assertRaises(ValueError):
                await registry.attach("invalid", "A", FakeLeg(bad_rate))
        self.assertIsNone(registry.get("invalid"))
        session, a, b = await self.pair(registry)
        for invalid in (b"x", bytes(10)):
            with self.assertRaises(ValueError):
                await session.feed("A", invalid)
        with self.assertRaises(TypeError):
            await session.feed("A", bytearray(2))
        with self.assertRaises(ValueError):
            await session.feed("C", bytes(2))
        await session.feed("A", b"")
        self.assertFalse(session.closed.is_set())
        self.assertEqual(a.sent + b.sent, [])

    async def test_disconnect_closes_both_and_stale_detach_cannot_close_replacement(self):
        registry = self.registry()
        session, a, b = await self.pair(registry)
        self.assertTrue(await registry.detach("parent-1", "A", a))
        self.assertTrue(session.closed.is_set())
        self.assertTrue(a.closed.is_set() and b.closed.is_set())
        self.assertEqual((a.close_calls, b.close_calls), (1, 1))
        self.assertIsNone(registry.get("parent-1"))
        with self.assertRaises(BridgeClosed):
            await session.feed("B", pcm(1))
        replacement, c, d = await self.pair(registry)
        self.assertFalse(await registry.detach("parent-1", "A", a))
        self.assertIs(registry.get("parent-1"), replacement)
        self.assertFalse(c.closed.is_set() or d.closed.is_set())

    async def test_duplicate_side_or_leg_rejected_without_damaging_existing_session(self):
        registry = self.registry()
        a, rejected = FakeLeg(), FakeLeg()
        session = await registry.attach("parent-1", "A", a)
        with self.assertRaises(BridgeConflict):
            await registry.attach("parent-1", "A", rejected)
        with self.assertRaises(BridgeConflict):
            await registry.attach("parent-1", "B", a)
        with self.assertRaises(BridgeConflict):
            await registry.attach("different-parent", "A", a)
        self.assertFalse(a.closed.is_set() or rejected.closed.is_set())
        self.assertIsNone(registry.get("different-parent"))
        self.assertIs(await registry.attach("parent-1", "B", FakeLeg()), session)
        self.assertTrue(session.ready.is_set())

    async def test_bridge_id_reserved_until_both_old_transports_finish_closing(self):
        gate = asyncio.Event()
        registry = self.registry(close_timeout=.5)
        session, a, b = await self.pair(
            registry, FakeLeg(close_gate=gate), FakeLeg(close_gate=gate)
        )
        closing = asyncio.create_task(registry.detach("parent-1", "A", a))
        try:
            await asyncio.wait_for(a.close_started.wait(), .5)
            await asyncio.wait_for(b.close_started.wait(), .5)
            self.assertIs(registry.get("parent-1"), session)
            self.assertFalse(session.closed.is_set())
            with self.assertRaises(BridgeClosed):
                await registry.attach("parent-1", "A", FakeLeg())
        finally:
            gate.set()
            await closing
        self.assertTrue(session.closed.is_set())
        self.assertIsNone(registry.get("parent-1"))
        self.assertIsNot(await registry.attach("parent-1", "A", FakeLeg()), session)

    async def test_pair_timeout_releases_single_leg(self):
        registry = self.registry(pair_timeout=.02)
        a = FakeLeg()
        session = await registry.attach("parent-1", "A", a)
        await asyncio.wait_for(session.wait_closed(), .5)
        self.assertEqual(session.reason, "pair timeout")
        self.assertTrue(a.closed.is_set())
        self.assertFalse(session.ready.is_set())
        self.assertIsNone(registry.get("parent-1"))

    async def blocked_pair(self, **options):
        registry = self.registry(queue_size=1, **options)
        session, a, b = await self.pair(registry, b=FakeLeg(send_gate=asyncio.Event()))
        await session.feed("A", pcm(1))
        await asyncio.wait_for(b.send_started.wait(), .5)
        await session.feed("A", pcm(2))
        return registry, session, a, b

    async def test_enqueue_timeout_closes_both_instead_of_dropping_audio(self):
        registry, session, a, b = await self.blocked_pair(enqueue_timeout=.02)
        with self.assertRaises(BridgeTimeout):
            await session.feed("A", pcm(3))
        await asyncio.wait_for(session.wait_closed(), .5)
        self.assertEqual(session.reason, "enqueue timeout A")
        self.assertTrue(a.closed.is_set() and b.closed.is_set())
        self.assertEqual(session.queue_depths, {"A": 0, "B": 0})
        self.assertIsNone(registry.get("parent-1"))
        self.assertEqual(b.sent, [])

    async def test_cancelling_blocked_enqueue_closes_the_whole_session(self):
        registry, session, a, b = await self.blocked_pair()
        feeding = asyncio.create_task(session.feed("A", pcm(3)))
        await asyncio.sleep(0)
        self.assertFalse(feeding.done())
        feeding.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await feeding
        await asyncio.wait_for(session.wait_closed(), .5)
        self.assertEqual(session.reason, "feed cancelled A")
        self.assertTrue(a.closed.is_set() and b.closed.is_set())
        self.assertIsNone(registry.get("parent-1"))

    async def test_remote_send_timeout_closes_session(self):
        registry = self.registry(send_timeout=.02)
        session, a, b = await self.pair(registry, b=FakeLeg(send_gate=asyncio.Event()))
        await session.feed("A", pcm(1))
        await asyncio.wait_for(session.wait_closed(), .5)
        self.assertEqual(session.reason, "send timeout A->B")
        self.assertTrue(a.closed.is_set() and b.closed.is_set())
        self.assertEqual(session.counters["A_to_B"]["sent_bytes"], 0)

    async def test_disconnect_wakes_blocked_feed_and_drains_pending_put(self):
        registry, session, a, b = await self.blocked_pair(enqueue_timeout=5)
        feeding = asyncio.create_task(session.feed("A", pcm(3)))
        await asyncio.sleep(0)
        await registry.detach("parent-1", "B", b)
        with self.assertRaises(BridgeClosed):
            await asyncio.wait_for(feeding, .5)
        self.assertTrue(a.closed.is_set() and b.closed.is_set())
        self.assertEqual(session.queue_depths, {"A": 0, "B": 0})

    async def test_failed_transport_close_still_closes_peer_and_reserves_id(self):
        class FailedCloseLeg(FakeLeg):
            async def close(self):
                self.close_started.set()
                raise OSError("fake close failure")

        registry = self.registry()
        session, a, b = await self.pair(registry, a=FailedCloseLeg())
        await session.close("test teardown")
        self.assertTrue(session.closed.is_set())
        self.assertTrue(b.closed.is_set())
        self.assertEqual(session.cleanup_errors, ("A: OSError",))
        self.assertIs(registry.get("parent-1"), session)
        with self.assertRaises(BridgeClosed):
            await registry.attach("parent-1", "A", FakeLeg())

    async def test_hung_transport_close_has_bounded_cleanup_without_id_reuse(self):
        registry = self.registry(close_timeout=.02)
        session, a, b = await self.pair(
            registry, a=FakeLeg(close_gate=asyncio.Event())
        )
        await asyncio.wait_for(session.close(), .5)
        self.assertTrue(b.closed.is_set())
        self.assertTrue(session.closed.is_set())
        self.assertEqual(session.cleanup_errors, ("A: TimeoutError",))
        self.assertIs(registry.get("parent-1"), session)
        self.assertIn("cleanup incomplete", session.reason)


if __name__ == "__main__":
    unittest.main()
