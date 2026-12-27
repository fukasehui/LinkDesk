"""Windows desktop entry point. LinkDesk · AGPL-3.0."""
import os,sys,ctypes,asyncio,threading,tempfile,traceback,contextlib,logging
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.environ['PATH']=str(ROOT.parent/'tools')+os.pathsep+os.environ.get('PATH','')
if sys.stdout is None:sys.stdout=open(os.devnull,'w',encoding='utf8')
if sys.stderr is None:sys.stderr=open(os.devnull,'w',encoding='utf8')
os.chdir(ROOT)
logging.disable(logging.WARNING)
def fatal(tp,exc,tb):
    folder=Path(os.environ['LOCALAPPDATA'])/'LinkDesk'
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'startup.log').write_text(''.join(traceback.format_exception(tp,exc,tb)),encoding='utf8')
    ctypes.windll.user32.MessageBoxW(None,f'启动失败，请检查程序文件和 Microsoft Edge WebView2 运行环境。\n{exc}\n详见 {folder / "startup.log"}','LinkDesk',16)
sys.excepthook=fatal
import truststore
truststore.inject_into_ssl()
import webview
import engine
from batch import Batch
from accounts import header

def clipboard_text():
    ui,k=ctypes.windll.user32,ctypes.windll.kernel32
    ui.GetClipboardData.restype=ctypes.c_void_p
    k.GlobalLock.argtypes=[ctypes.c_void_p]
    k.GlobalLock.restype=ctypes.c_void_p
    k.GlobalUnlock.argtypes=[ctypes.c_void_p]
    if not ui.OpenClipboard(None):return ''
    try:
        handle=ui.GetClipboardData(13)
        if handle and (ptr:=k.GlobalLock(handle)):
            try:return ctypes.wstring_at(ptr)[:60000]
            finally:k.GlobalUnlock(handle)
        return ''
    finally:ui.CloseClipboard()

class API:
    _batch=None

    async def _call(self,action,args):
        a=self._engine.accounts
        job=self._batch
        if action=='measureVideo':return await self._engine.measure_video(args[0])
        if action=='theme':return self._engine.preferences(theme=args[0])
        if action in ('cacheInfo','clearCache'):
            if (job and not job.task.done()) or a.gate.locked() or (a.task and not a.task.done()):
                raise ValueError('请等待当前任务、预览或登录结束。')
            async with a.gate:
                if action=='cacheInfo':return await asyncio.to_thread(self._engine.cache_info)
                return await self._engine.clear_cache()
        if action=='forgetRecovery':
            if job and not job.task.done():raise ValueError('请等待当前任务结束')
            for key in args[0]:self._engine.recovery.forget(key)
            return self._engine.status()
        if action=='queueControl':
            if not job or job.id!=args[0] or job.kind!='download':
                raise ValueError('队列已结束')
            return job.control(*args[1:])
        if action=='startBatch':
            kind,payload=args
            if kind not in ('parse','retry','download','restore'):raise ValueError('任务类型无效')
            if job and not job.task.done():raise ValueError('已有任务正在执行')
            self._batch=Batch(self._engine,kind,payload)
            return self._batch.id
        if action in ('pollBatch','cancelBatch'):
            if not job or args[0]!=job.id:raise ValueError('任务已结束')
            if action=='cancelBatch':
                job.cancel()
                return True
            snapshot=job.snapshot(args[1])
            if snapshot['done']:self._batch=None
            return snapshot
        if action=='qr':return a.qr.copy()
        if action=='stopLogin':
            async with a.gate:await a.stop()
            return self._engine.status()
        if action in {'inspect','search','preview','save','login','importCookie','logout','checkAccount','quality','availableSizes'}:
            async with a.gate:
                if a.task and not a.task.done():raise ValueError('请先完成或取消扫码。')
                if action=='login':return await a.begin(args[0],args[1] is True)
                if action=='importCookie':return await a.replace(args[0],header(args[1]),args[2] is True)
                if action=='checkAccount':return await a.check(args[0])
                if action=='logout':return await a.replace(args[0],'',False)
                return await self._dispatch(action,args)
        return await self._dispatch(action,args)

    async def _dispatch(self,action,args):
        s=self._engine
        if action=='status':return s.status()
        if action=='inspect':return await s.inspect(args[0][:60000],replace_results=True)
        if action=='availableSizes':return await s.available_sizes(args[0])
        if action=='preview':return await s.preview(*args)
        if action=='save':return await s.save(*args)
        if action=='quality':return s.preferences(quality=args[0])
        if action=='thumbnails':return s.preferences(thumbnails=args[0])
        if action=='choose':
            dest=await asyncio.to_thread(self._window.create_file_dialog,webview.FileDialog.FOLDER)
            return s.preferences(folder=dest[0]) if dest else s.status()
        if action=='folder':
            folder=s.folder
            if args:
                entry=next((x for x in s.history if x['path']==args[0]),None)
                if not entry:raise ValueError('没有找到此记录。')
                folder=Path(entry['path']).parent
                if not folder.is_dir():raise ValueError('目录已被移动或删除。')
            else:folder.mkdir(parents=True,exist_ok=True)
            os.startfile(str(folder))
            return True
        if action=='clip':return clipboard_text()
        if action=='clear':
            s.history=[]
            engine.write_json(s.state/'history.json',[])
            return True
        if action=='search':
            async with asyncio.timeout(35):
                found=await s.svc.search(args[0],args[1].strip()[:140],count=12)
                return [f.to_dict() for f in found]
        raise ValueError('未知操作')
    def call(self,action,args):
        try:
            response=asyncio.run_coroutine_threadsafe(self._call(action,args),self._loop).result()
            return {'data':response}
        except Exception as ex:
            if action in ('importCookie','login','checkAccount','logout') and type(ex) is not ValueError:
                return {'error':'账号操作未完成，请检查当前用户权限或稍后重试。'}
            return {'error':engine.describe(ex)}

def run():
    loop=asyncio.new_event_loop()
    api=API()
    api._loop=loop
    api._engine=loop.run_until_complete(engine.Engine().start())
    worker=threading.Thread(target=loop.run_forever,daemon=True)
    worker.start()
    page=(ROOT/'ui.html').read_text('utf8')
    page=page.replace('/* STYLE */',(ROOT/'ui.css').read_text('utf8')).replace('/* CODE */',(ROOT/'ui.js').read_text('utf8'))
    page=page.replace('/* ACCOUNTS_STYLE */',(ROOT/'accounts.css').read_text('utf8')).replace('/* ACCOUNTS_CODE */',(ROOT/'accounts.js').read_text('utf8'))
    page=page.replace('/* APPEARANCE */',(ROOT/'appearance.css').read_text('utf8')).replace('/* TASKS */',(ROOT/'tasks.js').read_text('utf8'))
    webview.settings['ALLOW_FILE_URLS']=False
    webview.settings['ALLOW_DOWNLOADS']=False
    win=webview.create_window('LinkDesk   ·   万能解析',html=page,width=1100,height=790,min_size=(820,620),js_api=api,background_color='#f5f7fb')
    api._window=win
    initial=True
    def lock_navigation(sender,args):
        nonlocal initial
        uri=str(args.Uri)
        if initial and uri.startswith('data:text/html;charset=utf-8;base64,'):
            initial=False
            return
        if uri!='about:blank':args.Cancel=True
    def protect():
        win.native.webview.NavigationStarting+=lock_navigation
        win.native.webview.AllowExternalDrop=False
        icon=ROOT/'mark.ico'
        if icon.exists():
            from System.Drawing import Icon
            win.native.Icon=Icon(str(icon))
    win.events.before_show+=protect
    try:webview.start(gui='edgechromium',private_mode=True)
    finally:
        async def shutdown():
            current=asyncio.current_task()
            tasks=[t for t in asyncio.all_tasks() if t is not current and not t.done()]
            for t in tasks:t.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            await api._engine.close()
        with contextlib.suppress(Exception):
            asyncio.run_coroutine_threadsafe(shutdown(),loop).result(timeout=9)
        loop.call_soon_threadsafe(loop.stop)
        worker.join(timeout=2)
        if not loop.is_running():loop.close()
if __name__=='__main__':run()
