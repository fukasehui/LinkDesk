"""Local yt-dlp fragment benchmark. Uses only a generated silent color clip."""
import os, statistics, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from core.downloaders.ytdlp import YtDlpDownloader


def benchmark(folder):
    tools = Path(sys.executable).resolve().parent.parent/'tools'
    subprocess.run([tools/'ffmpeg.exe','-loglevel','error','-f','lavfi','-i',
        'color=blue:s=160x90:r=10:d=12','-an','-c:v','libx264','-g','10',
        '-f','hls','-hls_list_size','0','-hls_time','1','clip.m3u8'],cwd=folder,check=True)
    files = {'/'+p.name:p.read_bytes() for p in folder.iterdir()}
    segments = [line for line in files['/clip.m3u8'].decode().splitlines() if line.endswith('.ts')]
    assert len(segments)==12
    expected = b''.join(files['/'+name] for name in segments)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            if self.path not in files:
                self.send_error(404)
                return
            if self.path.endswith('.ts'):
                time.sleep(.08)
            payload=files[self.path]
            self.send_response(200)
            self.send_header('Content-Length',str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f'http://127.0.0.1:{server.server_port}/clip.m3u8'
        times=[]
        try:
            for i in range(4):
                dst=folder/f'out{i}.ts'
                with YtDlpDownloader.client(dict(outtmpl=str(dst),hls_use_mpegts=True,
                          fixup='never',noprogress=True,no_warnings=True,proxy='')) as client:
                    start=time.perf_counter()
                    client.process_ie_result(dict(id='fixture',title='fixture',formats=[
                        dict(url=url,ext='ts',protocol='m3u8_native')]),download=True)
                    elapsed=time.perf_counter()-start
                assert dst.read_bytes()==expected
                if i:times.append(round(elapsed,3))
            print('PASS local fragmented transfer, seconds',times,'median',statistics.median(times))
        finally:
            server.shutdown()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        benchmark(Path(tmp))
