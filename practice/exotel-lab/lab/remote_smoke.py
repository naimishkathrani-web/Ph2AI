"""Exercise deployed media transport with synthetic audio, not telephone calls."""
import asyncio
import base64
import json
from dotenv import dotenv_values
import httpx
import websockets
from lab.cloud_prepare import ROOT


async def main():
    cfg = dotenv_values(ROOT / '.env.lab')
    base, token, bridge = cfg['LAB_PUBLIC_BASE_URL'], cfg['LAB_TOKEN'], cfg['LAB_BRIDGE_ID']
    headers = {'X-Lab-Token': token}
    def start(sid):
        return json.dumps({'event': 'start', 'stream_sid': sid, 'start': {
            'stream_sid': sid, 'media_format': {'sample_rate': '8000', 'bit_rate': '16', 'encoding': 'audio/x-raw'}}})
    async with httpx.AsyncClient(base_url=base, timeout=45) as http:
        assert (await http.get('/health')).json()['status'] == 'ok'
        state = (await http.get('/lab/status', headers=headers)).json()
        if state['bridge'] or state['echo_connections'] or state['pending_connections']:
            raise RuntimeError('Existing lab connection found; no test started')
        root = base.replace('https://', 'wss://', 1)
        async with websockets.connect(f'{root}/lab/bridge/{token}/{bridge}/A', open_timeout=45) as a:
            await a.send(start('synthetic-A'))
            async with websockets.connect(f'{root}/lab/bridge/{token}/{bridge}/B', open_timeout=45) as b:
                await b.send(start('synthetic-B'))
                for _ in range(50):
                    state = (await http.get('/lab/status', headers=headers)).json()
                    if state['bridge'] and state['bridge']['ready']:
                        break
                    await asyncio.sleep(.1)
                else:
                    raise AssertionError('Hosted pair did not become ready')
                for source, target, sid, pcm in ((a, b, 'synthetic-A', b'\x13\x00'*1600),
                                                (b, a, 'synthetic-B', b'\x27\x00'*1600)):
                    await source.send(json.dumps({'event': 'media', 'stream_sid': sid,
                        'media': {'payload': base64.b64encode(pcm).decode()}}))
                    event = json.loads(await asyncio.wait_for(target.recv(), 10))
                    assert event['event'] == 'media'
                    assert base64.b64decode(event['media']['payload']) == pcm
                await a.send(json.dumps({'event': 'stop'}))
                assert json.loads(await asyncio.wait_for(b.recv(), 10))['event'] == 'clear'
                await asyncio.wait_for(b.wait_closed(), 10)
        for _ in range(50):
            if (await http.get('/lab/status', headers=headers)).json()['bridge'] is None:
                break
            await asyncio.sleep(.1)
        else:
            raise AssertionError('Hosted pair cleanup incomplete')
    print('Cloud Run health, paired audio in both directions and peer cleanup: PASS. Telephone calls: 0.')


if __name__ == '__main__':
    asyncio.run(main())
