// Current panel and encrypted recovery records have separate lifetimes.
const systemScheme=matchMedia('(prefers-color-scheme: dark)');
function applyTheme(theme){
 $('#theme').value=theme;
 document.documentElement.dataset.theme=theme==='system'?(systemScheme.matches?'dark':'light'):theme;
}
systemScheme.onchange=()=>state&&applyTheme(state.theme);
$('#theme').onchange=async ev=>{
 const choice=ev.target.value;
 applyTheme(choice);
 try{await refresh(await call('theme',choice));}
 catch(e){applyTheme(state.theme);toast(e.message);}
};
$('#historyFilter').oninput=()=>state&&historyList();

async function measureCache(){
 if(!state||busy)return;
 try{
  const x=await call('cacheInfo');
  $('#cacheSize').textContent=x.count+' 个文件 · '+(size(x.bytes)||'0 KB')+'，退出时自动清理。';
 }catch(e){$('#cacheSize').textContent=e.message;}
}
$('#measureCache').onclick=measureCache;
$('#clearCache').onclick=()=>{
 modal('清理本次缓存','<p>将清除本窗口的临时媒体、解析结果和任务列表。已下载的文件、历史记录和账号会保留。</p><button id="confirmCache" class="primary">确认清理</button>');
 $('#confirmCache').onclick=async()=>{
  dialog.close();lock(true);
  try{
   const result=await call('clearCache');
   await refresh(result.state);
   toast(result.remaining?'有文件仍被占用，部分缓存未清除':'本次缓存已清理');
  }catch(e){toast(e.message);}
  finally{lock(false);await measureCache();}
 };
};

const taskRows=new Map();
let liveQueue=null;
const pendingTask=t=>['waiting','running'].includes(t.status);
const retryable=t=>['fail','cancel','skip'].includes(t.status);
function resetTasks(){
 taskRows.clear();liveQueue=null;$('#taskFilter').value='all';drawTasks();
}
function prepareTasks(items){
 const batch=items.map((el,i)=>{
  const title=el.closest('article').querySelector('.meta b').textContent;
  const t={el,i,title,kind:el.querySelector('strong').textContent,status:'waiting',label:'等待中'};
  taskRows.get(el)?.node?.remove();
  taskRows.delete(el);
  taskRows.set(el,t);
  return t;
 });
 liveQueue={batch,paused:false,id:null};
 $('#taskFilter').value='all';drawTasks();
}
function updateTasks(snap,detail){
 const q=liveQueue;
 if(!q)return;
 q.paused=snap.paused;
 q.stopping=snap.stopping;
 for(const [i,row] of snap.events){
  const t=q.batch[i];
  if(row.skipped){t.status='skip';t.label='已跳过';}
  else if(row.error){t.status='fail';t.label='失败 · '+row.error;}
  else{t.status='ok';t.label=row.warning||(['已保存',row.resolution,size(row.size)].filter(Boolean).join(' · '));t.path=row.path;}
 }
 if(detail){
  const p=snap.progress,t=q.batch[p.index];
  t.status='running';t.label=detail;t.ratio=p.total?Math.min(1,p.transferred/p.total):null;
 }
 drawTasks();
}
function finishTasks(){
 if(liveQueue)for(const t of liveQueue.batch){
  if(pendingTask(t)){t.status='cancel';t.label='未完成';}
 }
 liveQueue=null;drawTasks();
}
function retryTasks(rows){
 if(busy||!rows.length)return;
 const boxes=rows.map(t=>t.el.querySelector('input'));
 if(boxes.some(c=>!c.isConnected))return toast('请重新解析作品');
 return downloadRows(boxes,()=>boxes[0].onchange());
}
async function controlQueue(action,index){
 const q=liveQueue;
 if(!q?.id)return;
 const accepted=await call('queueControl',q.id,action,index);
 if(!accepted||q!==liveQueue)return;
 if(action==='skip'){
  const t=q.batch[index];t.status='skip';t.label='已跳过';
 }else q.paused=action==='pause';
 drawTasks();
}
$('#pauseQueue').onclick=()=>controlQueue(liveQueue?.paused?'resume':'pause');
$('#stopQueue').onclick=()=>$('#cancelBatch').click();
$('#retryQueue').onclick=()=>retryTasks([...taskRows.values()].filter(retryable));
$('#clearQueue').onclick=resetTasks;
$('#taskFilter').onchange=drawTasks;
function drawTasks(){
 const rows=[...taskRows.values()],q=liveQueue;
 const pending=rows.filter(pendingTask).length,done=rows.filter(t=>t.status==='ok').length;
 const left=rows.length-done-pending;
 $('#qcount').textContent=pending||left||state?.recovery?.rows.length||'';
 $('#queueSummary').textContent=rows.length?'已保存 '+done+' / '+rows.length+'　待处理 '+pending+'　未完成 '+left:'暂无任务';
 $('#queueMeter').value=rows.length?(rows.length-pending)/rows.length:0;
 $('#queueNote').textContent=q?.stopping?'正在取消，已保存的文件会保留。':q?.paused?'已暂停后续任务，当前文件会继续下载。':q?'按勾选顺序依次保存，可跳过等待中的项目。':'显示本次解析的任务。重新解析后，请在下载记录中查看已保存文件。';
 $('#pauseQueue').hidden=$('#stopQueue').hidden=!q;
 $('#stopQueue').disabled=!q?.id||q.stopping;
 $('#pauseQueue').disabled=$('#stopQueue').disabled||(!q?.paused&&!rows.some(t=>t.status==='waiting'));
 $('#pauseQueue').textContent=q?.paused?'继续队列':'暂停队列';
 $('#retryQueue').hidden=!left||busy;
 $('#clearQueue').hidden=!rows.length||busy;
 const filter=$('#taskFilter').value;
 const list=$('#queueList');
 if(!rows.length){
  if(list.querySelector('.empty button'))return;
  list.innerHTML='<div class="empty">解析作品后勾选媒体，点击「下载所选」。<button class="primary">前往解析</button></div>';
  list.querySelector('button').onclick=()=>page('home');return;
 }
 if(list.querySelector('.empty'))list.replaceChildren();
 let visible=0;
 for(const t of rows){
  const show=filter==='all'||(filter==='retry'?retryable(t):filter==='live'?pendingTask(t):t.status==='ok');
  if(!t.node){
   t.node=document.createElement('div');t.node.className='entry';
   t.node.innerHTML=icon('download',20)+'<div class="spacer"><strong></strong><small></small><progress class="fileMeter" max="1"></progress></div><button class="soft"></button>';
   t.node.querySelector('strong').textContent=t.title+' · '+t.kind;
  }
  const el=t.node;
  if(!el.isConnected)list.append(el);
  el.hidden=!show;
  if(!show)continue;
  visible++;el.dataset.state=t.status;
  const text=el.querySelector('small');
  if(text.textContent!==t.label)text.textContent=t.label;
  const meter=el.querySelector('progress');meter.hidden=t.status!=='running';
  if(t.ratio==null)meter.removeAttribute('value');else meter.value=t.ratio;
  const button=el.querySelector('button');button.hidden=false;
  if(t.status==='waiting'&&q?.id&&!q.stopping){
   button.textContent='跳过';button.onclick=()=>controlQueue('skip',t.i);
  }else if(retryable(t)&&!busy){
   button.textContent='重试';button.onclick=()=>retryTasks([t]);
  }else if(t.path&&!busy&&state.history.some(r=>r.path===t.path)){
   button.textContent='所在目录';button.onclick=()=>call('folder',t.path);
  }else button.hidden=true;
 }
 if(!visible)list.innerHTML='<div class="empty">没有符合条件的任务</div>';
}
resetTasks();

function selectedRecovery(){
 return all('#pendingList input:checked').map(box=>box.value);
}
function syncPending(){
 const disabled=busy||!selectedRecovery().length;
 $('#forgetPending').disabled=$('#restorePending').disabled=disabled;
 all('#pendingList input').forEach(box=>box.disabled=busy);
}
function renderPending(){
 const {rows,warning}=state.recovery;
 $('#restorePanel').hidden=!rows.length&&!warning;
 $('#restoreHint').textContent=warning||'恢复时重新解析，核对勾选项后再下载。移除会删除对应断点，保留已保存文件。';
 const list=$('#pendingList');
 list.replaceChildren();
 for(const r of rows){
  const label=document.createElement('label');
  const box=document.createElement('input');box.type='checkbox';box.value=r.id;
  box.checked=rows.length<=20;box.onchange=syncPending;
  const title=document.createElement('span');title.textContent=r.title;title.title=r.title;
  const sub=document.createElement('small');
  sub.textContent=r.platform+' · '+r.kind+' '+(1+r.index)+(r.size?' · '+size(r.size):' · 待重新获取');
  label.append(box,title,sub);list.append(label);
 }
 syncPending();
}
$('#restorePending').onclick=async()=>{
 const ids=selectedRecovery();
 if(!ids.length||busy)return;
 if(ids.length>20)return toast('请分批恢复，每次最多 20 项');
 page('home');switchMode(false);resetTasks();$('#welcome').hidden=true;
 src.value='';await parseRows([],ids);
};
$('#forgetPending').onclick=()=>{
 const ids=selectedRecovery();
 if(!ids.length||busy)return;
 modal('移除未完成任务','<p>删除所选 '+ids.length+' 项的恢复记录和未下载完的片段。已保存文件不受影响。</p><button id="confirmForget" class="primary">确认移除</button>');
 $('#confirmForget').onclick=async()=>{
  dialog.close();await refresh(await call('forgetRecovery',ids));
 };
};
