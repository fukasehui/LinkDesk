r"""Offline regression tests. Run with runtime\python.exe -I -B -X utf8 tests.py."""
import sys,tempfile,subprocess,asyncio,os,io
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'app'))
from aiohttp import web
import engine

async def test(d):
    e=await engine.Engine(d/'state').start()
    runner=None
    try:
        assert len(e.status()['platforms'])==34
        for q in engine.CAPS:e.preferences(d/'saved',q)
        urls=['https://www.bilibili.com/video/BV1uukYzeEHo','https://www.xiaoheihe.cn/app/bbs/link/187550351','https://xhslink.com/o/ye5zDwYi9O','https://www.douyin.com/video/7521023890996514083','https://www.youtube.com/watch?v=EKkzbbLYPuI']
        assert all(e.svc._match_text(u) for u in urls)
        assert engine.links('分享：'+urls[0]+'，'+urls[1]+'。 '+urls[0])==urls[:2]
        assert all('error' in x for x in await e.inspect('http://127.0.0.1/a.mp4 http://localhost/video'))
        print('PASS platform routing, settings, input validation',flush=True)
        tools=root/'tools' if (root/'tools').exists() else root/'dist'/'LinkDesk-1.1'/'tools'
        path=d/'sample.mp4'
        subprocess.run([tools/'ffmpeg.exe','-loglevel','error','-f','lavfi','-i','color=c=black:s=96x64:d=0.5','-c:v','libx264','-pix_fmt','yuv420p',path],check=True)
        buf=io.BytesIO()
        engine.Image.new('RGB',(16,16)).save(buf,'PNG')
        payload={'sample.mp4':path.read_bytes(),'photo.png':buf.getvalue(),'bad.mp4':b'<html>denied</html>'}
        async def handler(req):return web.Response(body=payload[req.match_info['name']])
        app=web.Application()
        app.router.add_get('/{name}',handler)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        base='http://127.0.0.1:'+str(runner.addresses[0][1])+'/'
        with patch.object(engine,'check_url',lambda url:None):
            video,image,bad=await e.inspect(' '.join(base+n for n in payload))
        assert 'uid' in video, video
        assert (await e.preview(image['uid'],0)).startswith('data:image/jpeg;base64,')
        one,two=await asyncio.gather(e.save(video['uid'],0),e.save(video['uid'],0))
        assert one['path']!=two['path']
        assert Path(one['path']).read_bytes()==Path(two['path']).read_bytes()==path.read_bytes()
        assert Path((await e.save(image['uid'],0))['path']).read_bytes()==buf.getvalue()
        assert 'sample.mp4' in Path((await e.save(video['uid'],1))['path']).read_text('utf-8-sig')
        try:await e.save(bad['uid'],0)
        except ValueError:pass
        else:raise AssertionError('HTML disguised as video')
        assert len(e.history)==4 and len(list(e.folder.iterdir()))==4
        assert len(engine.read_json(e.state/'history.json',[]))==4
        print('PASS actual HTTP MP4 + image, preview, repeat saves, text, rejected HTML, history')
    finally:
        if runner:await runner.cleanup()
        await e.close()
    assert not e.run.exists()
    print('PASS cleanup')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:asyncio.run(test(Path(tmp)))
