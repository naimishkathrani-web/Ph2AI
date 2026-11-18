"""Bounded, two-leg PCM transport for the standalone Exotel lab.

Bridge IDs belong to this registry; provider call/stream IDs belong to leg adapters.
This module never mixes audio, loops it to its source, or invokes an AI service.
Python 3.11/3.12 is required by the existing stateful PCM resampler.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

from motabhai.audio import Resampler


Side = Literal["A", "B"]
SUPPORTED_SAMPLE_RATES = frozenset({8000, 16000, 24000})


class Leg(Protocol):
    """An already-started, mono PCM16 transport; no provider identity is inferred."""

    sample_rate: int

    async def send_audio(self, pcm: bytes) -> None: ...

    async def close(self) -> None: ...


class BridgeError(Exception):
    """Base error for this transport lab."""


class BridgeConflict(BridgeError):
    """A side or physical leg is already attached."""


class BridgeClosed(BridgeError):
    """The session or registry is shutting down."""


class BridgeTimeout(BridgeError, TimeoutError):
    """A bounded transport operation did not finish in time."""


def _side(side: str) -> Side:
    if side not in ("A", "B"):
        raise ValueError("side must be A or B")
    return side  # type: ignore[return-value]


def _rate(leg: Leg) -> int:
    rate = leg.sample_rate
    if type(rate) is not int or rate not in SUPPORTED_SAMPLE_RATES:
        raise ValueError("sample_rate must be 8000, 16000 or 24000 Hz PCM16 mono")
    if not callable(getattr(leg, "send_audio", None)) or not callable(getattr(leg, "close", None)):
        raise TypeError("leg must provide async send_audio() and close()")
    return rate


class BridgeSession:
    """A pair of legs with independent, ordered A->B and B->A workers.

    ``feed`` accepts immutable, aligned little-endian signed PCM16 bytes. It
    waits for bounded queue capacity, not for remote playback. A feed timeout
    or cancellation closes the entire session rather than silently dropping
    audio. ``closed`` means bounded cleanup has finished. The registry releases
    the ID after successful transport closes; an unconfirmed close leaves a
    reserved tombstone with ``cleanup_errors`` instead of allowing ID reuse.
    """

    def __init__(
        self,
        bridge_id: str,
        *,
        queue_size: int,
        enqueue_timeout: float,
        send_timeout: float,
        pair_timeout: float,
        close_timeout: float,
        max_frame_bytes: int,
        on_closed: Callable[[BridgeSession], Awaitable[None]],
    ) -> None:
        self.bridge_id = bridge_id
        self.ready = asyncio.Event()
        self.closed = asyncio.Event()
        self.reason: str | None = None
        self.cleanup_errors: tuple[str, ...] = ()
        self._stopping = asyncio.Event()
        self._legs: dict[Side, Leg] = {}
        self._rates: dict[Side, int] = {}
        self._queues: dict[Side, asyncio.Queue[bytes]] = {
            "A": asyncio.Queue(maxsize=queue_size),
            "B": asyncio.Queue(maxsize=queue_size),
        }
        self._enqueue_timeout = enqueue_timeout
        self._send_timeout = send_timeout
        self._close_timeout = close_timeout
        self._max_frame_bytes = max_frame_bytes
        self._on_closed = on_closed
        self._workers: list[asyncio.Task[None]] = []
        self._pending_puts: set[asyncio.Task[None]] = set()
        self._cleanup_task: asyncio.Task[None] | None = None
        self._counters = {
            name: {"accepted_frames": 0, "accepted_bytes": 0, "sent_frames": 0, "sent_bytes": 0}
            for name in ("A_to_B", "B_to_A")
        }
        self._pair_task = asyncio.create_task(self._pair_deadline(pair_timeout))

    @property
    def legs(self) -> dict[Side, Leg]:
        """A snapshot; changing the returned mapping cannot mutate the session."""
        return dict(self._legs)

    @property
    def counters(self) -> dict[str, dict[str, int]]:
        return {name: dict(counts) for name, counts in self._counters.items()}

    @property
    def queue_depths(self) -> dict[str, int]:
        return {side: queue.qsize() for side, queue in self._queues.items()}

    def _attach(self, side: Side, leg: Leg, rate: int) -> None:
        # Called under the registry lock; this operation has no await points.
        if self._stopping.is_set():
            raise BridgeClosed("bridge is closing")
        if side in self._legs or any(attached is leg for attached in self._legs.values()):
            raise BridgeConflict("side or leg is already attached")
        self._legs[side] = leg
        self._rates[side] = rate
        if len(self._legs) == 2:
            self._pair_task.cancel()
            self._workers = [
                asyncio.create_task(self._forward("A", "B")),
                asyncio.create_task(self._forward("B", "A")),
            ]
            self.ready.set()

    async def _pair_deadline(self, timeout: float) -> None:
        try:
            await asyncio.sleep(timeout)
        except asyncio.CancelledError:
            return
        if not self.ready.is_set():
            self._begin_close("pair timeout")

    async def feed(self, side: str, pcm: bytes) -> None:
        side = _side(side)
        if self._stopping.is_set():
            raise BridgeClosed("bridge is closing")
        if side not in self._legs:
            raise ValueError("source side is not attached")
        if not isinstance(pcm, bytes):
            raise TypeError("PCM payload must be immutable bytes")
        if len(pcm) % 2:
            raise ValueError("PCM must contain whole 16-bit samples")
        if len(pcm) > self._max_frame_bytes:
            raise ValueError("PCM frame exceeds max_frame_bytes")
        if not pcm:
            return

        put = asyncio.create_task(self._queues[side].put(pcm))
        self._pending_puts.add(put)
        stopping = asyncio.create_task(self._stopping.wait())
        try:
            done, _ = await asyncio.wait(
                {put, stopping},
                timeout=self._enqueue_timeout,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if self._stopping.is_set():
                raise BridgeClosed("bridge is closing")
            if put not in done:
                self._begin_close(f"enqueue timeout {side}")
                raise BridgeTimeout(f"audio queue for {side} did not drain")
            put.result()
            counts = self._counters[f"{side}_to_{'B' if side == 'A' else 'A'}"]
            counts["accepted_frames"] += 1
            counts["accepted_bytes"] += len(pcm)
        except asyncio.CancelledError:
            self._begin_close(f"feed cancelled {side}")
            raise
        finally:
            for task in (put, stopping):
                if not task.done():
                    task.cancel()
            await asyncio.gather(put, stopping, return_exceptions=True)
            self._pending_puts.discard(put)

    async def _forward(self, source: Side, target: Side) -> None:
        # Each worker owns its converter state. Never share it across legs.
        converter = Resampler(self._rates[source], self._rates[target])
        queue = self._queues[source]
        counts = self._counters[f"{source}_to_{target}"]
        try:
            while True:
                pcm = await queue.get()
                try:
                    output = converter.convert(pcm)
                    if output:
                        await asyncio.wait_for(
                            self._legs[target].send_audio(output), self._send_timeout
                        )
                        counts["sent_frames"] += 1
                        counts["sent_bytes"] += len(output)
                finally:
                    queue.task_done()
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            self._begin_close(f"send timeout {source}->{target}")
        except Exception as error:
            self._begin_close(f"send failed {source}->{target}: {type(error).__name__}")

    def _begin_close(self, reason: str) -> asyncio.Task[None]:
        if self._cleanup_task is None:
            self.reason = reason
            self._stopping.set()
            for put in self._pending_puts:
                put.cancel()
            self._cleanup_task = asyncio.create_task(self._shutdown())
        return self._cleanup_task

    async def close(self, reason: str = "closed") -> None:
        # Cancellation of a handler must not abandon either transport cleanup.
        await asyncio.shield(self._begin_close(reason))

    async def wait_closed(self) -> None:
        await self.closed.wait()

    async def _shutdown(self) -> None:
        tasks = [self._pair_task, *self._workers, *self._pending_puts]
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for queue in self._queues.values():
            while not queue.empty():
                queue.get_nowait()
                queue.task_done()

        async def close_leg(side: Side, leg: Leg) -> str | None:
            try:
                await asyncio.wait_for(leg.close(), self._close_timeout)
            except asyncio.CancelledError:
                return f"{side}: CancelledError"
            except Exception as error:
                # A failed close on one transport must not skip the other.
                return f"{side}: {type(error).__name__}"
            return None

        try:
            results = await asyncio.gather(
                *(close_leg(side, leg) for side, leg in self._legs.items())
            )
            self.cleanup_errors = tuple(result for result in results if result is not None)
            if self.cleanup_errors:
                self.reason = f"{self.reason}; transport cleanup incomplete"
        finally:
            try:
                await self._on_closed(self)
            finally:
                self.closed.set()


class BridgeRegistry:
    """Reserve an explicit bridge ID until every old leg finishes cleanup."""

    def __init__(
        self,
        *,
        queue_size: int = 8,
        enqueue_timeout: float = 2.0,
        # A maximum-size 8 kHz frame spans 6.25 seconds if the leg paces it.
        send_timeout: float = 10.0,
        pair_timeout: float = 30.0,
        close_timeout: float = 2.0,
        max_frame_bytes: int = 100_000,
    ) -> None:
        if type(queue_size) is not int or queue_size < 1:
            raise ValueError("queue_size must be a positive integer")
        if type(max_frame_bytes) is not int or max_frame_bytes < 2 or max_frame_bytes % 2:
            raise ValueError("max_frame_bytes must be a positive whole PCM16 frame size")
        for value in (enqueue_timeout, send_timeout, pair_timeout, close_timeout):
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError("timeouts must be finite positive seconds")
        self._options = dict(
            queue_size=queue_size,
            enqueue_timeout=enqueue_timeout,
            send_timeout=send_timeout,
            pair_timeout=pair_timeout,
            close_timeout=close_timeout,
            max_frame_bytes=max_frame_bytes,
        )
        self._sessions: dict[str, BridgeSession] = {}
        self._owners: dict[int, tuple[BridgeSession, Side]] = {}
        self._lock = asyncio.Lock()
        self._closed = False

    def get(self, bridge_id: str) -> BridgeSession | None:
        return self._sessions.get(bridge_id)

    async def attach(self, bridge_id: str, side: str, leg: Leg) -> BridgeSession:
        if not isinstance(bridge_id, str) or not bridge_id.strip() or len(bridge_id) > 128:
            raise ValueError("bridge_id must be a nonempty string of at most 128 characters")
        side = _side(side)
        rate = _rate(leg)
        async with self._lock:
            if self._closed:
                raise BridgeClosed("registry is closed")
            if id(leg) in self._owners:
                raise BridgeConflict("leg is already attached to a bridge")
            session = self._sessions.get(bridge_id)
            if session is None:
                session = BridgeSession(
                    bridge_id, on_closed=self._remove_closed, **self._options
                )
                self._sessions[bridge_id] = session
            session._attach(side, leg, rate)
            self._owners[id(leg)] = (session, side)
            return session

    async def detach(self, bridge_id: str, side: str, leg: Leg) -> bool:
        side = _side(side)
        async with self._lock:
            session = self._sessions.get(bridge_id)
            if session is None or session._legs.get(side) is not leg:
                return False
        await session.close(f"{side} disconnected")
        return True

    async def _remove_closed(self, session: BridgeSession) -> None:
        async with self._lock:
            if session.cleanup_errors:
                # Do not reuse an ID/leg while its old transport may still be
                # alive. Keep a closed tombstone for operator inspection.
                return
            if self._sessions.get(session.bridge_id) is session:
                del self._sessions[session.bridge_id]
            for side, leg in session._legs.items():
                if self._owners.get(id(leg)) == (session, side):
                    del self._owners[id(leg)]

    async def close(self) -> None:
        async with self._lock:
            self._closed = True
            sessions = list(self._sessions.values())
        await asyncio.gather(*(session.close("registry closed") for session in sessions))
