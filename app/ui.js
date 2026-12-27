'use strict';
const $=q=>document.querySelector(q), all=q=>Array.from(document.querySelectorAll(q));
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={
 user:'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2',
 shield:'M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6',
 link:'M10 13a5 5 0 0 0 7 .5l4-4a5 5 0 0 0-7-7l-2 2 M14 11a5 5 0 0 0-7-.5l-4 4a5 5 0 0 0 7 7l2-2',
 clock:'M21 12a9 9 0 1 1-3-6.7L21 8m0-5v5h-5M12 7v5l3 2',
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 settings:'M3 7h5m5 0h8M3 17h10m5 0h3M8 7a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M13 17a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0',
 folder:'M3 19V5q0-1 1-1h6l2 3h8q1 0 1 1v2M3 19l2-8h17l-2 9H4z',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5',
 remove:'M6 6l12 12M18 6 6 18',clip:'M9 5H5v16h14V5h-4M9 3h6v4H9zM9 12h6M9 16h4',
 spark:'M10 3Q9 11 2 12q7 1 8 9 1-8 8-9-7-1-8-9M19 2v6M16 5h6',
 info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v.5',
 download:'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',
 视频:'M5 3v18l15-9z',文案:'M5 3h10l4 4v14H5zM9 11h6M9 15h6',音频:'M9 17V6l11-3v12M9 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0M20 15a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 图片:'M3 3h18v18H3zM3 17l6-6 4 4 3-3 5 5M16 8h.2'
};
const icon=(k,n=17)=>'<svg aria-hidden="true" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="'+(paths[k]||paths.图片)+'"/></svg>';
all('[data-i]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.i)));
const src=$('#source'),go=$('#go'),work=$('#work'),dialog=$('#modal'),body=$('#dialogBody');
let state,mode=false,busy=false,toastTimer,loginRun=0;
async function call(action,...args){
 const r=await window.pywebview.api.call(action,args);
 if(r.error) throw new Error(r.error);
 return r.data;
}
function toast(msg){
 const el=$('#toast');clearTimeout(toastTimer);el.textContent=msg;el.hidden=false;
 toastTimer=setTimeout(()=>el.hidden=true,3800);
}
window.addEventListener('unhandledrejection',ev=>toast(ev.reason.message||'操作失败'));
function page(name){
 if(name==='prefs')measureCache();
 if(name==='tasks')drawTasks();
 all('section').forEach(s=>s.hidden=s.id!==name);
 all('aside button').forEach(b=>b.classList.toggle('active',b.dataset.page===name));
 $('main').scrollTop=0;
}
all('[data-page]').forEach(b=>b.onclick=()=>page(b.dataset.page));
const marks={bilibili:['#fb739f','B站'],douyin:['#192338','♪'],xiaohongshu:['#fe334d','小红书'],xiaoheihe:['#32445d','盒'],youtube:['#ef3131','▶'],weibo:['#f6752c','微'],kuaishou:['#ff5724','快'],instagram:['#c44093','◎'],tiktok:['#222632','♪'],zhihu:['#2375eb','知'],x:['#172133','𝕏'],github:['#31374a','GH'],wechat_article:['#16b970','微'],shipinhao:['#f58a29','号']};
function badge(key,name){
 const [color,letter]=marks[key]||['#627bab',String(name).slice(0,1)];
 return '<span class="brandmark" style="background:'+color+';color:white;font-size:'+(letter.length>=3?10:letter.length===2?13:18)+'px">'+esc(letter)+'</span>';
}
const topKeys=['douyin','bilibili','xiaohongshu','youtube','xiaoheihe','kuaishou','weibo','instagram'];
function sites(){
 const term=$('#filter').value.trim().toLowerCase(),list=state.platforms;
 function fill(where,items){
  $(where).innerHTML=items.map(p=>'<button class="site">'+badge(p.key,p.name)+'<div><label>'+esc(p.name)+'</label><small>'+(p.connected?accountLabels[p.account?.status]||'已添加':p.login?'可扫码登录':p.account?'可导入 Cookie':'链接解析')+'</small></div></button>').join('')||'<p>没有匹配的平台</p>';
  all(where+' button').forEach((el,i)=>el.onclick=()=>details(items[i]));
 }
 fill('#shortlist',topKeys.map(k=>list.find(p=>p.key===k)).filter(Boolean));
 fill('#platformList',list.filter(p=>(p.key+p.name+(p.key==='bilibili'?'B站':'')).toLowerCase().includes(term)));
 $('#all').textContent='全部 '+list.length+' 个平台 ›';
 $('#intro').textContent='已加载 '+list.length+' 个平台解析器。点击查看登录选项，公开内容可直接尝试解析。';
}
$('#filter').oninput=()=>state&&sites();
function modal(title,html){
 $('#dialogTitle').textContent=title;body.innerHTML=html;dialog.showModal();
}
$('#close').onclick=()=>dialog.close();
dialog.onclose=()=>{body.replaceChildren();dialog.classList.remove('account-modal');finishAccountDialog();};
function details(p){
 const note={xiaoheihe:'帖子可能需要额外验证码。遇到验证提示请在官方客户端查看。',youtube:'可在账号管理中导入 YouTube 的 Cookie。访问权限由平台决定。',xiaohongshu:'请复制整段分享文案，保留原始链接里的参数。',bilibili:'支持视频链接、短链接和单独的 BV 号。部分清晰度需要登录。'};
 modal(p.name,'<p>'+esc(note[p.key]||'在「解析下载」粘贴作品链接，程序会自动识别平台。')+'</p>'+(p.search?'<p>支持按关键词搜索作品</p>':'')+(p.account?'<button id="manage" class="primary">管理账号</button>':'')+'<button id="backHome" class="plain">去粘贴链接</button>');
 $('#backHome').onclick=()=>{dialog.close();page('home');switchMode(false);src.focus();};
 if(p.account)$('#manage').onclick=()=>{
  dialog.close();$('#accountFilter').value=p.name;mineOnly=false;renderAccounts();page('accounts');
 };
}
const size=n=>!n?'':n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB';
const duration=n=>n>0?Math.floor(n/60)+':'+String(n%60).padStart(2,'0'):'';
function historyList(){
 const query=$('#historyFilter').value.trim().toLowerCase();
 const rows=state.history.filter(r=>[r.name,r.platform,r.kind].join(' ').toLowerCase().includes(query));
 $('#hcount').textContent=state.history.length||'';
 $('#clearHistory').disabled=!state.history.length||busy;
 $('#historyList').innerHTML=rows.map(r=>'<div class="entry">'+icon(r.kind,21)+'<div class="spacer"><strong>'+esc(r.name)+'</strong><small title="'+esc(r.path)+'">'+esc([r.platform,r.date,r.resolution,size(r.size)].join('　'))+'</small></div>'+(r.kind==='视频'&&!r.resolution?'<button class="soft measure">检测画质</button>':'')+'<button class="soft openPath">'+icon('folder')+'所在目录</button></div>').join('')||'<div class="empty">'+(query?'没有匹配的记录':'下载完成后，文件记录会出现在这里。')+'</div>';
 all('#historyList .entry').forEach((el,i)=>{
  el.querySelector('.openPath').onclick=()=>call('folder',rows[i].path);
  const measure=el.querySelector('.measure');
  if(measure)measure.onclick=async()=>{
   measure.disabled=true;
   try{
    const dims=await call('measureVideo',rows[i].path);
    toast('视频实际尺寸 '+dims);await refresh();
   }finally{measure.disabled=false;}
  };
 });
}
$('#clearHistory').onclick=()=>{
 modal('清空下载记录','<p>仅清除本机的记录，保留已经下载的文件。</p><button class="primary">确认清空</button>');
 $('#dialogBody button').onclick=async()=>{await call('clear');dialog.close();await refresh();};
};
async function refresh(value){
 const next=value||await call('status');
 if(state&&next.generation!==state.generation){
  resetTasks();previews.disconnect();work.replaceChildren();$('#welcome').hidden=false;
 }
 state=next;applyTheme(state.theme);renderPending();
 for(const s of ['#path','#dir']){$(s).textContent=state.folder;$(s).title=state.folder;}
 $('#quality').value=$('#quickQuality').value=state.quality;
 $('#thumbnails').checked=state.thumbnails;
 const menu=$('#searchSite'),old=menu.value;
 menu.innerHTML=state.platforms.filter(p=>p.search).map(p=>'<option value="'+esc(p.key)+'">'+esc(p.name)+'</option>').join('');
 if(old)menu.value=old;
 sites();historyList();renderAccounts();lock(busy);
}
all('.folder').forEach(b=>b.onclick=()=>call('folder'));
all('.change').forEach(b=>b.onclick=async()=>refresh(await call('choose')));
$('#quickQuality').innerHTML=$('#quality').innerHTML;
$('#quickQuality').onchange=$('#quality').onchange=async ev=>{await refresh(await call('quality',ev.target.value));toast('已保存，下次解析时生效');};
$('#thumbnails').onchange=async ev=>{await refresh(await call('thumbnails',ev.target.checked));toast('已保存，下次解析时生效');};
function lock(value){
 busy=value;
 $('#clearCache').disabled=$('#measureCache').disabled=busy||!state;
 if(state){drawTasks();syncPending();}
 if(state)all("#accountList button").forEach(b=>b.disabled=busy||accountBusy);
 all('.change,#quality,#quickQuality,#clear,#bySearch,#byURL,#paste,#searchSite').forEach(el=>el.disabled=busy||!state);
 src.readOnly=busy;
 $('#clearHistory').disabled=busy||!state?.history.length;
 $('#theme').disabled=!state;
 go.disabled=busy||!state||!src.value.trim();
}
src.oninput=()=>lock(busy);
src.onkeydown=e=>{if(e.key==='Enter'&&(e.ctrlKey||mode)&&!e.isComposing){e.preventDefault();go.click();}};
$('#paste').onclick=async()=>{
 const t=await call('clip');if(!t)return toast('剪贴板里没有文字');
 src.value=(src.value.trim()?src.value.trim()+'\n':'')+t;lock(false);src.focus();
};
function reset(){resetTasks();src.value='';work.replaceChildren();previews.disconnect();$('#welcome').hidden=false;lock(false);src.focus();}
$('#clear').onclick=reset;
const placeholder=src.placeholder;
function switchMode(search){
 if(mode===search)return;
 mode=search;reset();
 $('#byURL').classList.toggle('on',!mode);$('#bySearch').classList.toggle('on',mode);
 src.placeholder=mode?'输入作品关键词，选择下方的搜索平台…':placeholder;
 $('#quickQuality').hidden=mode;
 $('#paste').hidden=mode;$('#searchSite').hidden=!mode;
 go.innerHTML=mode?icon('search')+'搜索作品':icon('spark')+'解析并预览';
}
$('#bySearch').onclick=()=>switchMode(true);$('#byURL').onclick=()=>switchMode(false);
const previews=new IntersectionObserver(entries=>entries.forEach(async e=>{
 if(!e.isIntersecting)return;
 const el=e.target;previews.unobserve(el);
 try{
  const data=await call('preview',el.dataset.uid,+el.dataset.index);
  if(data?.startsWith('data:image/')&&el.isConnected){const img=new Image();img.src=data;el.replaceChildren(img);}
 }catch{}
}),{root:$('main'),rootMargin:'180px'});
function searchResults(rows){
 work.innerHTML=rows.map(r=>'<div class="entry">'+icon('视频')+'<div class="spacer"><strong>'+esc(r.title)+'</strong><small>'+esc([r.author,r.subtitle].filter(Boolean).join(' · '))+'</small></div><button class="plain">解析</button></div>').join('')||'<div class="empty">没有搜到作品，请换个关键词试试。</div>';
 all('#work button').forEach((b,i)=>b.onclick=()=>{switchMode(false);src.value=rows[i].url;lock(false);go.click();});
}
function errorCard(msg,url=''){
 return '<div class="card result"><div class="err">'+esc(msg)+'</div><div class="sub">'+esc(url.split('?')[0].slice(0,130))+'</div></div>';
}
async function runBatch(kind,payload,update){
 const bar=$('#batchBar'),label=$('#batchLabel'),meter=$('#batchMeter'),cancel=$('#cancelBatch');
 const downloading=kind==='download';
 $('#openQueue').hidden=!downloading;
 let id,offset=0,stopping=false;
 lock(true);
 bar.hidden=false;cancel.disabled=false;meter.removeAttribute('value');
 label.textContent=downloading?'准备下载…':'正在识别链接…';
 bar.scrollIntoView({block:'nearest'});
 cancel.onclick=async()=>{
  stopping=true;cancel.disabled=true;label.textContent='正在取消，等待当前操作结束…';
  if(id){
   try{await call('cancelBatch',id);}
   catch(e){if(!bar.hidden)toast(e.message);}
  }
 };
 try{
  id=await call('startBatch',kind,payload);
  if(downloading)liveQueue.id=id;
  if(stopping)await call('cancelBatch',id);
  for(;;){
   const snap=await call('pollBatch',id,offset);
   offset+=snap.events.length;
   if(snap.error)throw new Error(snap.error);
   const p=snap.progress;
   let detail='';
   if(downloading && p.stage){
    const fraction=p.total?Math.min(1,p.transferred/p.total):0;
    detail=p.stage+' '+(p.total?Math.floor(fraction*100)+'% · ':'')+size(p.transferred);
    if(p.speed && ['下载','续传'].includes(p.stage))detail+=' · '+size(p.speed)+'/s';
    if(p.total)meter.value=fraction;else meter.removeAttribute('value');
   }else meter.value=offset/snap.total;
   if(!stopping)label.textContent=downloading?
    '第 '+Math.min(offset+1,snap.total)+' / '+snap.total+' 项　'+detail:
    '已处理 '+offset+' / '+snap.total+' 条链接';
   if(downloading){
    if(snap.paused&&!snap.stopping)label.textContent+=' · 后续已暂停';
    updateTasks(snap,detail);
   }
   update(snap,detail);
   if(snap.done)return snap;
   await new Promise(resolve=>setTimeout(resolve,160));
  }
 }finally{
  bar.hidden=true;cancel.onclick=null;lock(false);
 }
}

async function parseRows(previous=[],restore=null){
 previews.disconnect();
 const rows=previous.slice(),retry=rows.length>0;
 const failed=rows.flatMap((r,i)=>r.error?[i]:[]);
 const payload=retry?failed.map(i=>rows[i].url).join('\n'):src.value;
 // Keep completed downloads and selections intact when retrying other links.
 const saved=new Map(all('#work .item').map(el=>{
  const k=el.querySelector('.thumb').dataset;
  return [k.uid+':'+k.index,el];
 }));
 if(!retry)work.replaceChildren();
 else all('#work button,#work input').forEach(el=>el.disabled=true);
 try{
  const last=await runBatch(restore?'restore':retry?'retry':'parse',restore||payload,snap=>{
   for(const [i,row] of snap.events){
    const index=retry?failed[i]:i;
    rows[index]=row;
    let slot=work.querySelector('[data-slot="'+index+'"]');
    if(!slot){
     slot=document.createElement('div');slot.dataset.slot=index;
     work.append(slot);
    }
    slot.innerHTML=card(row);
    slot.querySelectorAll('input').forEach(c=>c.disabled=true);
   }
  });
  if(last.stopping)toast('已取消，已完成的结果仍可使用');
  results(rows,saved);
  if(restore&&!last.stopping){
   const count=all('#work .item input:checked').length;
   toast(count?'已恢复 '+count+' 项，请核对后点击「下载所选」':'未匹配原项目，请核对解析结果后手动选择');
  }
 }catch(e){
  if(retry){results(previous,saved);toast(e.message);}
  else work.innerHTML=errorCard(e.message);
 }
}

async function downloadRows(queue,sync){
 const items=queue.map(c=>c.closest('.item'));
 prepareTasks(items);
 const payload=items.map(el=>{
  const k=el.querySelector('.thumb').dataset;
  return [k.uid,+k.index];
 });
 let done=0,warning='',active;
 const controls=all('#work button,#work input');
 controls.forEach(el=>el.disabled=true);
 try{
  const last=await runBatch('download',payload,(snap,detail)=>{
   for(const [i,row] of snap.events){
    const el=items[i],info=el.querySelector('small');
    el.classList.remove('ok','fail');
    if(row.skipped){info.textContent='已跳过';continue;}
    if(row.error){
     el.classList.add('fail');info.textContent='失败：'+row.error;info.title=row.error;
    }else{
     el.classList.add('ok');warning=row.warning||warning;
     info.textContent=row.warning||(['已保存',row.resolution,size(row.size)].filter(Boolean).join(' · '));info.title=row.path;
     queue[i].checked=false;done++;
    }
    if(active===el)active=null;
   }
   if(detail){
    active=items[snap.progress.index];
    active.classList.remove("ok");
    active.querySelector('small').textContent=detail;
   }
  });
  if(active)active.querySelector('small').textContent='已取消，可重新下载';
  toast((last.stopping?'已取消，':'')+'已保存 '+done+' / '+queue.length+' 项'+(warning?'。'+warning:''));
  await refresh();
 }finally{
  finishTasks();controls.forEach(el=>el.disabled=false);sync();
 }
}

function card(r){
  if(r.error)return errorCard(r.error,r.url);
  const site=state.platforms.find(p=>p.name===r.platform||p.name.toLowerCase()===r.platform.toLowerCase());
  const probe=r.bili?'<button class="soft levels" data-id="'+esc(r.uid)+'">查看可用尺寸</button>':'';
  const cells=r.items.map(m=>{
   const checked=m.restore??(!['文案','封面'].includes(m.kind)||r.items.length===1);
   const hint=[m.resolution,duration(m.duration),size(m.size)].filter(Boolean).join(' · ');
   return '<label class="item"><span class="thumb" data-uid="'+esc(r.uid)+'" data-index="'+m.id+'" data-show="'+m.preview+'">'+icon(m.kind,21)+'</span><div class="spacer"><strong>'+esc(m.kind)+' '+(m.id+1)+'</strong><small class="item-state">'+esc(hint)+'</small></div><input type="checkbox" '+(checked?'checked':'')+'></label>';
  }).join('');
  return '<article class="card result"><div class="meta">'+badge(site?.key,r.platform)+'<div class="spacer"><b>'+esc(r.title)+'</b><div class="sub">'+esc([r.platform,r.author,r.preference?'偏好 '+r.preference:''].filter(Boolean).join(' · '))+'</div></div>'+probe+'</div>'+(r.text&&r.text!==r.title?'<div class="details">'+esc(r.text)+'</div>':'')+'<div class="items">'+cells+'</div></article>';
}
function results(rows,saved=new Map()){
 const media=rows.flatMap(r=>r.items||[]);
 const actions='<div class="row actions"><h2>解析结果</h2><small>共 '+media.length+' 项</small><button id="selectAll" class="soft">全选</button><button id="selectNone" class="soft">取消全选</button><span class="spacer"></span><button class="primary" id="save"></button></div>';
 work.innerHTML=(media.length?actions:'')+rows.map((r,i)=>'<div data-slot="'+i+'">'+card(r)+'</div>').join('');
 for(const el of all('#work .item')){
  const k=el.querySelector('.thumb').dataset,old=saved.get(k.uid+':'+k.index);
  if(old){old.querySelector('input').disabled=false;el.replaceWith(old);}
 }
 const failed=rows.filter(r=>r.error);
 if(failed.length){
  const retry=document.createElement('button');
  retry.className='soft';retry.id='retryParse';
  retry.textContent='重试失败或取消的链接 ('+failed.length+')';
  retry.onclick=()=>parseRows(rows);
  work.prepend(retry);
 }
 all('#work .levels').forEach(btn=>btn.onclick=async()=>{
  if(busy)return;
  btn.disabled=true;btn.textContent='查询中…';
  try{
   const sizes=await call('availableSizes',btn.dataset.id);
   const note=document.createElement('small');
   note.textContent=sizes.length?'当前视频流 '+sizes.join(' · '):'站点未列出可用尺寸';
   btn.closest('.meta').after(note);btn.remove();
  }catch(e){btn.disabled=false;btn.textContent='查看可用尺寸';toast(e.message);}
 });
 const thumbs=all('[data-show="true"]');
 const loadPreviews=()=>thumbs.forEach(el=>previews.observe(el));
 if(state.thumbnails)loadPreviews();
 else if(thumbs.length){
  const btn=document.createElement('button');
  btn.className='soft';btn.textContent='加载缩略图';
  btn.onclick=()=>{btn.remove();loadPreviews();};
  $('#save').before(btn);
 }
 if(!media.length)return;
 const boxes=all('#work input'),selected=()=>boxes.filter(c=>c.checked),btn=$('#save');
 const retry=document.createElement('button');
 retry.className='soft';retry.id='retryDownload';btn.before(retry);
 const failures=()=>boxes.filter(c=>c.closest('.item').classList.contains('fail'));
 function sync(){
  const n=selected().length,f=failures().length;
  btn.innerHTML=icon('download')+'下载所选 ('+n+')';btn.disabled=n===0;
  retry.hidden=!f;retry.textContent='重试下载失败项 ('+f+')';
 }
 retry.onclick=()=>downloadRows(failures(),sync);
 boxes.forEach(el=>el.onchange=sync);
 $('#selectAll').onclick=()=>{boxes.forEach(c=>c.checked=true);sync();};
 $('#selectNone').onclick=()=>{boxes.forEach(c=>c.checked=false);sync();};
 sync();
 btn.onclick=()=>downloadRows(selected(),sync);
}
go.onclick=async()=>{
 if(go.disabled)return;
 resetTasks();
 lock(true);previews.disconnect();$('#welcome').hidden=true;
 work.innerHTML='<div class="row center"><span class="spinner"></span>'+(mode?'正在搜索作品…':'正在识别链接，获取作品信息…')+'</div>';
 try{
  if(mode)searchResults(await call('search',$('#searchSite').value,src.value));
  else await parseRows();
 }catch(e){work.innerHTML=errorCard(e.message);}
 finally{lock(false);work.scrollIntoView({block:'nearest'});}
};
['dragover','drop'].forEach(k=>window.addEventListener(k,e=>e.preventDefault()));
lock(false);
window.addEventListener('pywebviewready',async()=>{
 try{await refresh();$('#ready').textContent='本地服务就绪';$('.status').classList.add('live');src.focus();}
 catch(e){$('#ready').textContent='启动异常';work.innerHTML=errorCard(e.message);}
});
