"""Run using the bundled Python. Simulate an abrupt exit in an isolated child."""
import asyncio
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

DATA = b'\x00\x00\x00\x18ftypmp42'+bytes(range(256))*4096
PREFIX = 131072


async def child(state, url, mode):
    import engine
    from batch import Batch
    e = await engine.Engine(state).start()
    try:
        with patch.object(engine, 'check_url', lambda _: None):
            if mode == 'interrupt':
                e.preferences(state/'saved')
                row, = await e.inspect(url)
                job = Batch(e, 'download', [[row['uid'], 0]])
                async with asyncio.timeout(10):
                    while job.progress.get('transferred',0) < PREFIX:
                        assert not job.task.done(),job.events
                        await asyncio.sleep(.02)
                os._exit(27)
            pending, = e.recovery.summary()['rows']
            assert pending['size'] == PREFIX
            restore = Batch(e, 'restore', [pending['id']])
            await restore.task
            row = restore.events[0][1]
            assert row['items'][0]['restore']
            job = Batch(e, 'download', [[row['uid'], 0]])
            await asyncio.wait_for(job.task,10)
            assert Path(job.events[0][1]['path']).read_bytes()==DATA
            assert not e.recovery.records
    finally:
        await e.close()


def integration():
    requests = []
    done = threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            start = PREFIX if self.headers.get('Range') else 0
            requests.append((self.headers.get('Range'),self.headers.get('If-Range')))
            self.send_response(206 if start else 200)
            self.send_header('ETag','"fixture"')
            self.send_header('Content-Length',str(len(DATA)-start))
            if start:
                self.send_header('Content-Range',f'bytes {start}-{len(DATA)-1}/{len(DATA)}')
            self.end_headers()
            self.wfile.write(DATA[start:] if start else DATA[:PREFIX])
            if not start:
                done.wait(25)

    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),Handler) as http:
        threading.Thread(target=http.serve_forever,daemon=True).start()
        try:
            url = f'http://127.0.0.1:{http.server_port}/sample.mp4'
            for step, expected in [('interrupt',27),('recover',0)]:
                result = subprocess.run([sys.executable,'-I','-B','-X','utf8',
                                         __file__,tmp,url,step],timeout=25)
                assert result.returncode == expected,step
                done.set()
            assert requests == [(None,None),(f'bytes={PREFIX}-','"fixture"')],requests
            print('PASS two-process restart after abrupt exit, verified 128 KiB offset and exact output')
        finally:
            done.set()
            http.shutdown()


if __name__ == '__main__':
    if len(sys.argv)==1:
        integration()
    else:
        asyncio.run(child(Path(sys.argv[1]),sys.argv[2],sys.argv[3]))
