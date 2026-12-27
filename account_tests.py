"""Offline Windows account regression tests. No live QR codes or user data."""
import asyncio,sys,json,tempfile,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent/'app'))
def local_only(event,args):
    if event in ('socket.getaddrinfo','socket.connect'):
        host=args[0] if event=='socket.getaddrinfo' else args[1][0]
        if host not in ('127.0.0.1','localhost','::1'):raise AssertionError('external request')
sys.addaudithook(local_only)
import engine
from accounts import SITES,header,Vault,protect
from core.models.login import LoginCredential,LoginEvent,LoginStatus
from core.downloaders.ytdlp import YtDlpDownloader
from core.utils.cookie import CookieJar

async def run(root):
    for bad in ['','tokenOnly','cookie: k=hello\nInjected: yes','k=1; k=2','Set-Cookie: k=1','x=1; Path=/','c='+'a'*65540]:
        try:header(bad)
        except ValueError:continue
        raise AssertionError('invalid import accepted')
    sample='offline-'+os.urandom(12).hex()
    raw=header('Cookie: demo='+sample+'; abc=xyz==')
    assert raw=='demo='+sample+'; abc=xyz=='
    def safe(e):
        assert sample not in json.dumps(e.status())
        for f in root.rglob('*'):
            if f.is_file():assert sample.encode() not in f.read_bytes()
    e=await engine.Engine(root).start()
    try:
        a=e.accounts
        platforms=[p for p in e.status()['platforms'] if p['account']]
        assert (len(platforms),sum(p['login'] for p in platforms),sum(p['account']['checkable'] for p in platforms))==(17,8,7)
        print('PASS 17 accounts, 8 QR flows, 7 checkers',flush=True)
        await a.replace('youtube',raw,True)
        file=a.vault.file('youtube')
        assert file.exists() and protect(file.read_bytes(),'youtube',True)==raw.encode()
        try:protect(file.read_bytes(),'tiktok',True)
        except OSError:pass
        else:raise AssertionError('cross-site blob')
        jar=e.svc._parsers['youtube'].cookiejar
        assert not jar.get_cookie_header_for_url('https://example.org/')
        with YtDlpDownloader.client({'cookiefile':jar.cookie_file,'quiet':True}) as ydl:
            assert ydl.cookiejar.get_cookie_header('https://www.youtube.com/').find(sample)>=0
        assert not list(e.run.rglob('*cookies.txt'))
        await a.replace('bilibili',raw,False)
        assert a.summary('bilibili')['status']=='unverified' and not a.vault.file('bilibili').exists()
        for answer,result in [(True,'valid'),(False,'invalid'),(None,'unavailable')]:
            async def verify(value):
                assert value==raw
                return answer
            e.svc._parsers['bilibili'].check_login=verify
            await a.check('bilibili')
            assert a.summary('bilibili')['status']==result
        print('PASS DPAPI scope, in-memory media cookies, check states',flush=True)
        async def qr():
            yield LoginEvent(LoginStatus.QR_READY,qr_code=b'fake-only')
            yield LoginEvent(LoginStatus.SCANNED)
            yield LoginCredential(raw)
        platform=e.svc._login_flows['douyin'][0]
        e.svc._login_flows['douyin']=(platform,qr)
        await a.begin('douyin',True)
        await a.task
        assert a.qr=={'status':'success'} and a.summary('douyin')['stored']
        assert e.svc._parsers['douyin'].cookiejar.get()['demo']==sample
        await e.clear_cache()
        assert e.svc._parsers['douyin'].cookiejar.get()['demo']==sample
        assert a.summary('douyin')['stored']
        platform=e.svc._login_flows['douyin'][0]
        async def delayed():
            yield LoginEvent(LoginStatus.QR_READY,qr_code=b'test-only')
            await asyncio.sleep(30)
        e.svc._login_flows['douyin']=(platform,delayed)
        await a.begin('douyin',False)
        await asyncio.sleep(.01)
        assert a.qr['status']=='qr_ready'
        await a.stop()
        assert e.cfg.get_cookies('douyin')==raw
        with patch('accounts.protect',side_effect=OSError()):
            try:await a.replace('douyin','demo=new',True)
            except ValueError:pass
            else:raise AssertionError('failed save did not roll back')
        assert e.cfg.get_cookies('douyin')==raw
        safe(e)
    finally:await e.close()
    print('PASS simulated QR, cancellation, rollback and no plaintext',flush=True)
    e=await engine.Engine(root).start()
    try:
        a=e.accounts
        assert not e.cfg.get_cookies('bilibili') and e.cfg.get_cookies('douyin')==raw
        assert a.summary('douyin')['status']=='unverified'
        e.results['stale']='old'
        await a.replace('douyin','',False)
        assert not e.results and not e.cfg.get_cookies('douyin')
        assert not a.vault.file('douyin').exists()
        assert not e.svc._parsers['douyin'].cookiejar.get()
        await a.replace('youtube',raw,False)
        assert not file.exists() and e.cfg.get_cookies('youtube')==raw
        file.write_bytes(b'corrupted')
        safe(e)
    finally:await e.close()
    e=await engine.Engine(root).start()
    try:
        assert e.accounts.summary('youtube')['status']=='locked'
        await e.accounts.replace('youtube','',False)
        assert not file.exists() and e.accounts.summary('youtube')['status']=='missing'
    finally:await e.close()
    print('PASS restart, logout, session-only replacement, corrupted record handling')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:asyncio.run(run(Path(d)))
