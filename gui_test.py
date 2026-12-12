"""Run an instrumented copy of our own UI with a self-test and a temporary working directory."""
import tempfile,os,sys,pathlib,threading,traceback
temp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ['LOCALAPPDATA']=temp.name
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo'):
        if (args[1][0] if event=='socket.connect' else args[0]) in ('localhost','127.0.0.1','::1'):return
        raise PermissionError('Offline test')
sys.addaudithook(offline)
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'dist'/'LinkDesk-1.1'/'app'))
import main
sys.excepthook=sys.__excepthook__
main.logging.disable(0)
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
timer=threading.Timer(30,lambda:os._exit(9))
timer.daemon=True
timer.start()
import faulthandler
faulthandler.dump_traceback_later(18)
print('start',flush=True)
main.run()
timer.cancel()
assert result and result[0]['platforms']==34 and result[0]['shortlist']==8 and result[0]['media']==2 and result[0]['checked']==1 and result[0]['block'] and result[0]['escaped']
assert result[0]['accountRows']==17 and result[0]['persisted']=='1' and result[0]['unverified'] and result[0]['clean'] and result[0]['removed']=='0'
print('GUI PASS')
