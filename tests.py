r"""Offline regression tests. Run with runtime\python.exe -I -B -X utf8 tests.py."""
import sys,tempfile,subprocess,asyncio,os,io
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'app'))
from aiohttp import web
import engine
from batch import Batch

async def check_batches(e):
    # Hold workers at a barrier so completion order and concurrency are deterministic.
    async with e.accounts.gate:
        blocked=Batch(e,'parse','https://example.org/test.mp4')
        await asyncio.sleep(0)
        blocked.cancel()
        await asyncio.wait_for(blocked.task,1)
        assert blocked.events[0][1]['cancelled']
    original=e.generic
    active=set()
    peak=0
    ready=asyncio.Event()
    release=asyncio.Event()
    async def slow(url):
        nonlocal peak
        host=url.split('/')[2]
        assert host not in active
        active.add(host)
        peak=max(peak,len(active))
        if peak==3:ready.set()
        try:
            await release.wait()
            return await original(url)
        finally:
            active.remove(host)
    urls=['https://'+host+'.example.org/'+str(i)+'.mp4'
          for i,host in enumerate(['a','a','b','c','d'])]
    with patch.object(e,'generic',slow):
        job=Batch(e,'parse','http://localhost/a '+' '.join(urls))
        await asyncio.wait_for(ready.wait(),4)
        assert peak==3 and len(job.snapshot(0)['events'])==1 and not job.task.done()
        assert e.accounts.gate.locked()
        job.cancel()
        await asyncio.wait_for(job.task,4)
        assert not active and not e.accounts.gate.locked()
        assert sum(r.get('cancelled',False) for _,r in job.events)==5
    retry=Batch(e,'retry',' '.join(urls))
    await retry.task
    assert len(retry.events)==5 and all('uid' in r for _,r in retry.events)
    assert len(retry.snapshot(4)['events'])==1
    print('PASS incremental results, peak 3, host isolation, cancel, retry')

async def check_restart(d):
    data=b'\x00\x00\x00\x18ftypmp42'+bytes(range(256))*1024
    prefix=65536
    calls=[]
    release=asyncio.Event()
    mode='normal'
    async def serve(req):
        calls.append((req.headers.get('Range'),req.headers.get('If-Range')))
        headers={'ETag':'"first"'}
        if len(calls)==1:
            response=web.StreamResponse(headers={**headers,'Content-Length':str(len(data))})
            await response.prepare(req)
            await response.write(data[:prefix])
            await release.wait()
            return response
        if mode=='ignored':
            return web.Response(body=data,headers=headers)
        if mode=='changed':headers['ETag']='"second"'
        if 'Range' in req.headers:
            if mode=='416':return web.Response(status=416)
            start=prefix if mode!='wrong' else prefix-1
            headers['Content-Range']=f'bytes {start}-{len(data)-1}/{len(data)}'
            return web.Response(status=206,body=data[start:],headers=headers)
        return web.Response(body=data,headers=headers)
    app=web.Application()
    app.router.add_get('/asset.mp4',serve)
    runner=web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',0).start()
    url=f'http://127.0.0.1:{runner.addresses[0][1]}/asset.mp4?token=fixture-private'
    try:
        for mode in ('normal','changed','ignored','wrong','416'):
            calls.clear()
            release=asyncio.Event()
            state=d/mode
            e=await engine.Engine(state).start()
            try:
                e.preferences(state/'output')
                row,=await e.inspect(url)
                job=Batch(e,'download',[[row['uid'],0],[row['uid'],1]])
                async with asyncio.timeout(6):
                    while job.progress.get('transferred',0)<prefix:
                        assert not job.task.done(),job.events
                        await asyncio.sleep(.01)
                job.cancel()
                await job.task
                release.set()
                assert len(e.recovery.records)==2
                for f in e.recovery.root.glob('*.dpapi'):
                    assert b'fixture-private' not in f.read_bytes()
            finally:
                release.set()
                await e.close()
            e=await engine.Engine(state).start()
            try:
                records=e.recovery.summary()['rows']
                assert len(records)==2 and records[0]['size']==prefix,records
                job=Batch(e,'restore',[records[0]['id']])
                await job.task
                row=job.events[0][1]
                assert [m['restore'] for m in row['items']]==[True,False]
                save=Batch(e,'download',[[row['uid'],0]])
                await asyncio.wait_for(save.task,8)
                output=Path(save.events[0][1]['path'])
                assert output.read_bytes()==data
                assert calls[1]==(f'bytes={prefix}-','"first"'),calls
                assert len(calls)==(2 if mode in ('normal','ignored') else 3),calls
                assert len(e.recovery.records)==1 and not list(e.recovery.root.glob('*.chunk'))
                e.recovery.forget(records[1]['id'])
                assert not e.recovery.records
            finally:await e.close()
        print('PASS encrypted restart, Range/If-Range, changed ETag, 200, invalid 206 and 416')
    finally:await runner.cleanup()


async def check_quality(e):
    from unittest.mock import AsyncMock,PropertyMock,MagicMock
    from types import SimpleNamespace
    from core.parsers.xiaohongshu.parser import Media,Stream,Video,VideoFormat
    from core.parsers.kuaishou import CdnUrl,Photo,Atlas
    from core.exception import VerificationRequiredError
    import yt_dlp
    xhs=e.svc._parsers['xiaohongshu']
    note='a'*24
    links=engine.links('https://www.xiaohongshu.com/user/profile/'+'b'*24+'/'+note+
                       ' www.kuaishou.com/short-video/3abc https://www.youtube.com/shorts/EKkzbbLYPuI')
    assert len(links)==3 and all(e.svc._match_text(u) for u in links)
    assert links[0].endswith('/explore/'+note)
    obj=xhs._extract_initial_state_json('<script>window.__INITIAL_STATE__ =\n{"a":undefined,"b":"undefined"}; </script>')
    assert obj==dict(a=None,b='undefined')
    lo=VideoFormat(masterUrl='lo',width=720,height=1280)
    hi=VideoFormat(masterUrl='hi',width=1920,height=1080)
    vid=Video(Media(Stream(h264=[hi,lo])))
    assert vid.select_format(('h264',),720)==lo
    assert vid.select_format(('h264',),360)==lo
    assert vid.select_format(('h264',),1080)==hi
    hosts=[CdnUrl('a.example.org'),CdnUrl('b.example.org')]
    assert len(Atlas(cdn_list=hosts,img_route_list=['file']).urls(0))==2
    photo=Photo('sample',0,main_mv_urls=[*hosts,CdnUrl('a','one'),CdnUrl('b','two')])
    assert photo.video_urls==('one','two')
    e.preferences(quality='720')
    douyin=e.svc._parsers['douyin']
    client=MagicMock()
    resp=SimpleNamespace(status=200,headers={'Content-Range':'bytes 0-1/98765'},
                         url='https://example.org/test.mp4',content_type='video/mp4')
    client.get.return_value.__aenter__.return_value=resp
    with patch.object(type(douyin),'session',new_callable=PropertyMock,return_value=client):
        assert (await douyin.probe_video_url('test','https://example.org')).size==98765
        assert client.get.call_count==1 and 'ratio=720p' in client.get.call_args.args[0]
        resp.status=403
        try:await douyin.probe_video_url('test','https://example.org')
        except VerificationRequiredError:pass
        else:raise AssertionError('verification required')
        assert client.get.call_count==2
    b=e.svc._parsers['bilibili']
    video=SimpleNamespace(credential=SimpleNamespace(has_sessdata=lambda:False),
          get_info=AsyncMock(return_value=dict(bvid='BV1uukYzeEHo',title='sample',desc='',
          duration=1,owner=dict(mid=1,name='fixture',face=''),pubdate=1,ctime=1,
          stat=dict.fromkeys(('view','danmaku','reply','favorite','coin','share','like'),0))))
    captured=[]
    async def streams(**kwargs):
        captured.append(kwargs['quality'].name)
        return ('https://example.org/v.mp4',),()
    async def disk(url,**kwargs):
        file=e.cfg.temp_dir/kwargs['file_name']
        file.parent.mkdir(exist_ok=True,parents=True)
        file.write_bytes(b'test')
        return file
    with patch.object(b,'_get_video',AsyncMock(return_value=video)),patch.object(b,'extract_download_urls',streams),patch.object(b.downloader,'download',disk):
        first=await b.parse_video(bvid='BV1uukYzeEHo')
        e.preferences(quality='1080')
        second=await b.parse_video(bvid='BV1uukYzeEHo')
        video.get_download_url=AsyncMock(return_value={'dash':{'video':[
            dict(width=852,height=480),dict(width=640,height=360),dict(width=852,height=480)]}})
        meta=e.register(second,'BV1uukYzeEHo')
        assert await e.available_sizes(meta['uid'])==['640×360','852×480']
        assert await first.contents[0].get_path()!=await second.contents[0].get_path()
        assert captured==['_720P','_1080P'],captured
    with yt_dlp.YoutubeDL({'quiet':True,'format':engine.format_choice('720')}) as ydl:
        raw=dict(id='dummy',title='offline',formats=[dict(format_id=str(h),height=h,
            url=f'https://example.org/{h}.mp4',ext='mp4',vcodec='h264',acodec='aac') for h in (360,720,1080)])
        picked=ydl.process_video_result(raw,download=False)
        assert picked['height']==720
    print('PASS five-platform routing, quality isolation, variants, backups and format selection')


async def test(d):
    engine.write_json(d/'state'/'settings.json',dict(quality=[],folder=42))
    engine.write_json(d/'state'/'history.json',[None,{'path':42}])
    e=await engine.Engine(d/'state').start()
    assert e.quality=='1080' and e.history==[]
    runner=None
    try:
        assert len(e.status()['platforms'])==34
        sibling_store=engine.Recovery(e.state)
        assert not sibling_store.lock and sibling_store.warning
        assert (e.recovery.root/'owner.lock').read_bytes()==b''
        await check_batches(e)
        await check_quality(e)
        with patch.object(engine,'check_url',lambda url:None):
            await check_restart(d/'restart')
        for q in engine.CAPS:e.preferences(d/'saved',q)
        urls=['https://www.bilibili.com/video/BV1uukYzeEHo','https://www.xiaoheihe.cn/app/bbs/link/187550351','https://xhslink.com/o/ye5zDwYi9O','https://www.douyin.com/video/7521023890996514083','https://www.youtube.com/watch?v=EKkzbbLYPuI']
        assert all(e.svc._match_text(u) for u in urls)
        assert engine.links('分享：'+urls[0]+'，'+urls[1]+'。 '+urls[0])==urls[:2]
        assert all('error' in x for x in await e.inspect('http://127.0.0.1/a.mp4 http://localhost/video'))
        original=e.generic
        requests=[]
        async def transient(url):
            requests.append(url)
            if len(requests)==1:raise ConnectionResetError()
            return await original(url)
        with patch.object(e,'generic',transient):
            recovered,=await e.inspect('https://example.org/retry.mp4')
            assert 'uid' in recovered and len(requests)==2
        print('PASS transient parser retry')
        samples=engine.links('m.bilibili.com/video/BV1uukYzeEHo b23.tv/Abc1234 '
            'https://www.douyin.com/user/abc?modal_id=7521023890996514083 '
            'xhslink.com/o/ye5zDwYi9O www.youtube.com/watch?list=1&v=EKkzbbLYPuI '
            'https://www.youtube.com/embed/EKkzbbLYPuI')
        assert len(samples)==5 and all(e.svc._match_text(x) for x in samples),samples
        assert engine.links('a@b23.tv/abc badxhslink.com/o/abc')==[]
        assert engine.links('https://example.org/c?url=https://b23.tv/foo')==['https://example.org/c?url=https://b23.tv/foo']
        bv='BV1uukYzeEHo'
        mixed=f'推荐：{bv}   2，{urls[1]}。av123456 3 {bv} 2'
        assert engine.links(mixed)==[bv+' 2',urls[1],'av123456 3']
        assert all(e.svc._match_text(x) for x in engine.links(mixed))
        assert engine.links(urls[0]+'?x='+bv)==[urls[0]+'?x='+bv]
        assert engine.links('x'+bv+' '+bv+'X /av123456')==[]
        assert engine.links('“'+urls[1]+'”'+chr(8203)+bv)==[urls[1],bv]
        assert engine.links(bv+' 12月更新')==[bv]
        assert engine.links(bv+' 2')==[bv+' 2']
        try:await e.inspect(' '.join('av'+str(100000+i) for i in range(21)))
        except ValueError as ex:assert '20' in str(ex)
        else:raise AssertionError('batch limit')
        print('PASS platform routing, settings, input validation',flush=True)
        tools=root/'tools' if (root/'tools').exists() else root/'dist'/'LinkDesk-1.5'/'tools'
        path=d/'sample.mp4'
        subprocess.run([tools/'ffmpeg.exe','-loglevel','error','-f','lavfi','-i','color=c=black:s=96x64:d=0.5','-c:v','libx264','-pix_fmt','yuv420p',path],check=True)
        buf=io.BytesIO()
        engine.Image.new('RGB',(16,16)).save(buf,'PNG')
        payload={'sample.mp4':path.read_bytes(),'photo.png':buf.getvalue(),'bad.mp4':b'<html>denied</html>'}
        resume=asyncio.Event()
        async def handler(req):
            if req.match_info['name']=='slow.mp4':
                response=web.StreamResponse(headers={'Content-Length':'1048576'})
                await response.prepare(req)
                await response.write(b'x'*65536)
                await resume.wait()
                return response
            return web.Response(body=payload[req.match_info['name']])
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
        with patch.object(engine,'HERE',tools.parent/'app'):
            assert await e.measure_video(one['path'])=='96×64'
        assert Path(one['path']).read_bytes()==Path(two['path']).read_bytes()==path.read_bytes()
        assert Path((await e.save(image['uid'],0))['path']).read_bytes()==buf.getvalue()
        assert 'sample.mp4' in Path((await e.save(video['uid'],1))['path']).read_text('utf-8-sig')
        try:await e.save(bad['uid'],0)
        except ValueError:pass
        else:raise AssertionError('HTML disguised as video')
        assert len(e.history)==4 and len(list(e.folder.iterdir()))==4
        assert len(engine.read_json(e.state/'history.json',[]))==4
        with patch.object(engine,'write_json',side_effect=PermissionError):
            saved=await e.save(image['uid'],0)
        assert saved['warning'] and Path(saved['path']).read_bytes()==buf.getvalue()
        assert len(e.history)==5 and len(engine.read_json(e.state/'history.json',[]))==4
        with patch.object(engine,'check_url',lambda url:None):
            slow,=await e.inspect(base+'slow.mp4')
        job=Batch(e,'download',[[slow['uid'],0],[image['uid'],0]])
        try:
            async with asyncio.timeout(5):
                while not job.progress.get('transferred'):await asyncio.sleep(.01)
            assert job.progress['total']==1048576 and job.progress['transferred']==65536
            job.cancel()
            await asyncio.wait_for(job.task,4)
            assert not job.events and len(e.history)==5
            assert not list(e.run.rglob('*.part'))
        finally:resume.set()
        failed=Batch(e,'download',[[bad['uid'],0],[image['uid'],0]])
        await failed.task
        assert 'error' in failed.events[0][1] and 'path' in failed.events[1][1]
        payload['bad.mp4']=path.read_bytes()
        retry=Batch(e,'download',[[bad['uid'],0]])
        await retry.task
        assert Path(retry.events[0][1]['path']).read_bytes()==path.read_bytes()
        # A cancelled disk copy must not leave a partially saved file.
        class Stopped:
            stopping=True
        token=engine.transfer.current.set(Stopped())
        try:
            try:await e.save(image['uid'],0)
            except asyncio.CancelledError:pass
            else:raise AssertionError('copy not cancelled')
        finally:engine.transfer.current.reset(token)
        assert len(list(e.folder.iterdir()))==len(e.history)
        print('PASS download byte progress, cancellation, cleanup and failed-only retry')
        newer,=await e.inspect('https://example.org/new.mp4',replace_results=True)
        assert list(e.results)==[newer['uid']]
        queue=Batch(e,'download',[[newer['uid'],1]]*3)
        assert queue.control('pause')
        await asyncio.sleep(.05)
        assert not queue.events and queue.snapshot(0)['paused']
        assert queue.control('skip',1) and queue.control('resume')
        await asyncio.wait_for(queue.task,3)
        assert queue.events[1][1]['skipped'] and len(queue.events)==3
        queued=Batch(e,'download',[[newer['uid'],1]])
        queued.control('pause')
        await asyncio.sleep(.05)
        queued.cancel()
        await asyncio.wait_for(queued.task,2)
        assert queued.stopping and not queued.events
        e.preferences(theme='dark')
        assert engine.read_json(e.state/'settings.json',{})['theme']=='dark'
        assert e.cache_info()['bytes']>0
        old=e.run
        sibling=e.state/'linkdesk-other'
        sibling.mkdir()
        marker=sibling/'keep.txt'
        marker.write_text('keep')
        history=(e.state/'history.json').read_bytes()
        files=set(e.folder.iterdir())
        outcome=await e.clear_cache()
        assert not outcome['remaining'] and not old.exists() and e.run.exists()
        assert not e.results and marker.read_text()=='keep'
        assert (e.state/'history.json').read_bytes()==history and set(e.folder.iterdir())==files
        after,=await e.inspect('https://example.org/after.mp4')
        assert 'uid' in after and e.status()['theme']=='dark'
        print('PASS pause, skip, resume, paused cancellation, isolated cache rotation and theme')
        print('PASS history failure preserves completed file')
        print('PASS actual HTTP MP4 + image, preview, repeat saves, text, rejected HTML, history')
    finally:
        if runner:await runner.cleanup()
        await e.close()
    assert not e.run.exists()
    print('PASS cleanup')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:asyncio.run(test(Path(tmp)))
