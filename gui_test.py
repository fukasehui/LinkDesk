"""Run an instrumented copy of our own UI with a self-test and a temporary working directory."""
import tempfile,os,sys,pathlib,threading,traceback
temp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ['LOCALAPPDATA']=temp.name
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo'):
        if (args[1][0] if event=='socket.connect' else args[0]) in ('localhost','127.0.0.1','::1'):return
        raise PermissionError('Offline test')
sys.addaudithook(offline)
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'dist'/'LinkDesk-1.5'/'app'))
import main
sys.excepthook=sys.__excepthook__
main.logging.disable(0)
# Exercise the real WebView bridge without network or user files.
import asyncio
from core.transfer import report as progress
generic=main.engine.Engine.generic
delayed=True
async def fake_generic(self,url):
    global delayed
    if 'slow.example.org' in url and delayed:
        delayed=False
        await asyncio.sleep(10)
    return await generic(self,url)
attempts=[]
paused=asyncio.Event()
original_control=main.Batch.control
def control(self,action,index=None):
    accepted=original_control(self,action,index)
    if accepted and action=='pause':
        paused.set()
    return accepted
main.Batch.control=control
async def fake_save(self,uid,index):
    attempts.append(uid)
    progress(256,1024)
    if len(attempts)==1:await asyncio.wait_for(paused.wait(),12)
    else:await asyncio.sleep(.1)
    if len(attempts) in (1,4):raise PermissionError
    return dict(path='fixture',size=1024)
main.engine.Engine.generic=fake_generic
main.engine.Engine.save=fake_save
create=main.webview.create_window
result=[]
def wrap(*a,**kw):
    kw['hidden']=True
    print("create window",flush=True)
    kw['html']=kw['html'].replace('<script>',"""<script>window.addEventListener('error',ev=>document.title="ERROR "+ev.message+' @'+ev.lineno);</script><script>""")
    kw['html']=kw['html'].replace('</body>',r'''<script>
 window.addEventListener("pywebviewready",async function(){
  const report={};
  try{
   for(let i=0;i<100&&!document.querySelector(".live");i++)await new Promise(r=>setTimeout(r,50));
   report.ready=!!document.querySelector(".live");
   report.platforms=document.querySelectorAll("#platformList button").length;
   $('#quickQuality').value='720';
   await $('#quickQuality').onchange({target:$('#quickQuality')});
   report.quality=$('#quality').value;
   report.shortlist=document.querySelectorAll("#shortlist button").length;
   report.width=document.documentElement.clientWidth;
   report.contentWidth=document.querySelector("main").scrollWidth;
   report.modeWidth=document.querySelector("main").clientWidth;
   const rows=await call('inspect','https://example.com/example.mp4');
   rows[0].title='Test <img src=x>???';
   results(rows);
   report.media=all(".item").length;
   report.checked=all(".item input:checked").length;
   report.escaped=!document.querySelector(".meta img");
   report.block=(await call('inspect','http://127.0.0.1/denied'))[0].error;
   const until=async fn=>{
    for(let n=0;n<18;n++){if(fn())return;await new Promise(r=>setTimeout(r,40));}
    throw Error('queue UI timeout');
   };
   src.value='https://slow.example.org/a.mp4 https://fast.example.org/b.mp4';
   lock(false);
   const running=go.onclick();
   await until(()=>!!document.querySelector('#work article')&&!$('#batchBar').hidden);
   report.partial=all('#work article').length;
   await $('#cancelBatch').onclick();
   await running;
   await $('#retryParse').onclick();
   report.retried=all('#work article').length;
   const downloading=$('#save').onclick();
   await until(()=>$('#batchLabel').textContent.includes('25%'));
   report.progress=$('#batchMeter').value;
   page('tasks');
   report.queue=all('#queueList .entry').length;
   await $('#pauseQueue').onclick();
   await until(()=>$('#pauseQueue').textContent==='继续队列');
   await until(()=>!!$('#queueList [data-state=fail]'));
   report.paused=!!$('#queueList [data-state=waiting]');
   await $('#pauseQueue').onclick();
   await downloading;
   report.failed=all('#work .fail').length;
   report.pending=all('#pendingList input').length;
   $('#taskFilter').value='retry';drawTasks();
   report.filtered=all('#queueList .entry:not([hidden])').length;
   await $('#queueList [data-state=fail] button').onclick();
   report.taskSaved=all('#queueList [data-state=ok]').length;
   report.pendingDone=$('#restorePanel').hidden;
   page('prefs');
   $('#theme').value='dark';await $('#theme').onchange({target:$('#theme')});
   report.dark=getComputedStyle(document.querySelector('aside')).backgroundColor;
   report.theme=(await call('status')).theme;
   $('#theme').value='light';await $('#theme').onchange({target:$('#theme')});
   report.light=getComputedStyle(document.querySelector('aside')).backgroundColor;
   report.saved=all('#work .ok').length;
   page('home');
   $('#selectNone').click();
   all('#work .item input')[1].click();
   await $('#save').onclick();
   page('tasks');await $('#restorePending').onclick();
   report.restored=all('#work .item input:checked').length===1&&all('#work .item input')[1].checked;
   await $('#save').onclick();
   report.restoreDone=$('#restorePanel').hidden;
   page('prefs');
   $('#clearCache').click();await $('#confirmCache').onclick();
   report.cleared=taskRows.size===0&&!$('#work').children.length;
   state.history=[{name:'sample.mp4',platform:'B站',kind:'视频',size:1024,path:'fixture',date:'today'}];
   $('#historyFilter').value='B站';historyList();
   report.historyMatch=all('#historyList .entry').length;
   $('#historyFilter').value='no_match';historyList();
   report.historyEmpty=all('#historyList .entry').length===0;
   $('#historyFilter').value='';await refresh();
   page('accounts');
   report.accountRows=all('.account-row').length;
   report.caps=$('#caps').textContent;
   const first=state.platforms.find(p=>p.key==='bilibili');
   accountDialog(first,'paste');
   $('#cookieValue').value='Cookie: fixture=offline-demo-111';
   await $('#accountConfirm').onclick();
   await new Promise(r=>setTimeout(r,100));
   report.persisted=$('#savedCount').textContent;
   report.unverified=!!document.querySelector('.acct-state.unverified');
   report.clean=!document.body.innerText.includes('offline-demo-111');
   accountDialog(state.platforms.find(p=>p.key==='bilibili'),'out');
   await $('#accountConfirm').onclick();
   report.removed=$('#savedCount').textContent;
  }catch(e){report.error=String(e);}
  window.pywebview.api.test_report(JSON.stringify(report));
 });
 </script></body>''')
    w=create(*a,**kw)
    def on_loaded():
        print('Loaded:',w.evaluate_js("[document.title,document.readyState,typeof window.pywebview,typeof window.pywebview?.api?.call,typeof refresh,document.getElementById('ready')?.textContent]"),flush=True)
    def shown():
        print('Shown',flush=True)
    def before():
        print('Before',flush=True)
        def nav(s,e):
            print('Navigation',str(e.Uri)[:40],e.Cancel,flush=True)
        def done(s,e):
            print('Navigate done',e.IsSuccess,e.WebErrorStatus,flush=True)
        w.native.webview.NavigationStarting+=nav
        w.native.webview.NavigationCompleted+=done
    w.events.loaded+=on_loaded
    w.events.before_show+=before
    w.events.shown+=shown
    return w
def report(self,value):
    import json
    result.append(json.loads(value))
    print(value,flush=True)
    threading.Timer(.3,self._window.destroy).start()
main.API.test_report=report
main.webview.create_window=wrap
timer=threading.Timer(55,lambda:os._exit(9))
timer.daemon=True
timer.start()
import faulthandler
faulthandler.dump_traceback_later(50)
print('start',flush=True)
main.run()
timer.cancel()
assert result and result[0]['platforms']==34 and result[0]['shortlist']==8 and result[0]['media']==2 and result[0]['checked']==1 and result[0]['block'] and result[0]['escaped']
assert result[0]['accountRows']==17 and result[0]['persisted']=='1' and result[0]['unverified'] and result[0]['clean'] and result[0]['removed']=='0'
assert result[0]['partial']==1 and result[0]['retried']==2 and result[0]['progress']==.25
assert result[0]['failed']==1 and result[0]['saved']==2
assert len(attempts)==5 and attempts[0]==attempts[2]!=attempts[1]
assert result[0]['queue']==2 and result[0]['paused'] and result[0]['filtered']==1
assert result[0]['taskSaved']==2 and result[0]['cleared']
assert result[0]['theme']=='dark' and result[0]['dark']!=result[0]['light']
assert result[0]['historyMatch']==1 and result[0]['historyEmpty']
assert result[0]['pending']==1 and result[0]['pendingDone']
assert result[0]['restored'] and result[0]['restoreDone']
assert result[0]['quality']=='720'
print('GUI PASS')
