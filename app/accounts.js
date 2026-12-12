// LinkDesk account center. The Python bridge never returns stored cookie values.
const accountLabels={missing:'未添加',locked:'无法解密',unverified:'未检测',signed:'扫码已确认',valid:'检测有效',invalid:'凭据无效',unavailable:'检测未确定'};
let mineOnly=false,accountBusy=false,qrOpen=false;
function renderAccounts(){
 const supported=state.platforms.filter(p=>p.account),mine=supported.filter(p=>p.connected||p.account.status==='locked');
 const q=$('#accountFilter').value.trim().toLowerCase();
 const rows=(mineOnly?mine:[...mine,...supported.filter(p=>!mine.includes(p))]).filter(p=>
  (p.name+p.key+p.account.domain+(p.key==='bilibili'?'b站':'')+(p.key==='shipinhao'?'腾讯元宝':'')).toLowerCase().includes(q));
 $('#savedCount').textContent=supported.filter(p=>p.account.stored).length;
 $('#caps').textContent=supported.length+' 个平台可导入 · '+supported.filter(p=>p.login).length+' 个可扫码 · '+supported.filter(p=>p.account.checkable).length+' 个可检测';
 $('#accountAll').classList.toggle('active',!mineOnly);
 $('#accountMine').classList.toggle('active',mineOnly);
 $('#accountMine').textContent='已添加 ('+mine.length+')';
 const list=$('#accountList');
 list.replaceChildren();
 for(const p of rows){
  const a=p.account,row=document.createElement('div');
  row.className='card account-row';
  const note=[a.domain,p.connected?(a.stored?'已加密':'仅本次'):null,a.at?'检测于 '+a.at:!a.checkable?'暂无独立检测':null].filter(Boolean).join(' · ');
  row.innerHTML=badge(p.key,p.name)+'<div class="spacer acct-info"><div class="acct-name"><b>'+esc(p.name)+'</b><span class="acct-state '+a.status+'">'+esc(accountLabels[a.status])+'</span></div><small>'+esc(note)+'</small></div><div class="acct-tools"></div>';
  function button(title,style,fn){
   const b=document.createElement('button');b.className=style;b.textContent=title;b.disabled=busy||accountBusy;
   b.onclick=()=>fn(b);row.lastElementChild.append(b);
  }
  if(p.connected&&a.checkable)button('检测有效性','soft',b=>checkOne(p,b));
  if(p.login)button(p.connected?'重新扫码':'扫码登录','plain',()=>accountDialog(p,'qr'));
  button('导入 Cookie',p.login?'soft':'plain',()=>accountDialog(p,'paste'));
  if(p.connected||a.status==='locked')button(a.status==='locked'?'清除':'退出','danger',()=>accountDialog(p,'out'));
  list.append(row);
 }
 if(!rows.length)list.innerHTML='<div class="empty">'+(q?'没有匹配的平台':'暂无已添加账号。请在「全部」中选择平台。')+'</div>';
}
$('#accountFilter').oninput=()=>state&&renderAccounts();
$('#accountAll').onclick=()=>{mineOnly=false;if(state)renderAccounts();};
$('#accountMine').onclick=()=>{mineOnly=true;if(state)renderAccounts();};
async function checkOne(p,b){
 if(accountBusy||busy)return;
 accountBusy=true;lock(busy);b.textContent='检测中…';
 try{
  const data=await call('checkAccount',p.key);
  await refresh(data);
  const status=data.platforms.find(x=>x.key===p.key).account.status;
  toast(p.name+' · '+({valid:'本次检测有效',invalid:'凭据不完整或已失效，请重新登录',unavailable:'暂时无法确认，请稍后重试。凭据已保留。'}[status]||'未检测'));
 }finally{accountBusy=false;renderAccounts();}
}
async function finishAccountDialog(){
 loginRun++;
 if(!qrOpen)return;
 qrOpen=false;
 accountBusy=true;lock(busy);
 try{await refresh(await call('stopLogin'));}
 finally{accountBusy=false;renderAccounts();}
}
function accountDialog(p,kind){
 if(busy||accountBusy)return;
 const out=kind==='out',qr=kind==='qr',existing=p.connected||p.account.status==='locked';
 const title=out?'退出本地账号':qr?'扫码登录':'导入 Cookie';
 const platform=p.key==='shipinhao'?'腾讯元宝（微信视频号）':p.name;
 const notes=out?'删除此平台在 LinkDesk 中的凭据，并清空当前解析结果。不会注销网站上的会话，也不会删除下载记录。':
  qr?'点击下方按钮向平台请求二维码，使用对应的官方应用扫码，确认手机上的登录信息。':
  '仅粘贴你本人在 '+p.account.domain+' 的单行 Cookie 请求头。内容已遮挡，请勿粘贴密码、完整请求或其他网站的凭据。';
 const field=kind==='paste'?'<textarea id="cookieValue" autocomplete="off" autocorrect="off" spellcheck="false" aria-label="Cookie 请求头" placeholder="Cookie: name=value; name2=value2"></textarea>':'';
 const remember=out?'':'<label class="remember"><input id="remember" type="checkbox" '+(!existing||p.account.stored?'checked':'')+'>使用当前 Windows 用户加密保存</label><small>不勾选则仅本次使用。'+(existing?'成功后会替换旧账号和旧的加密记录。':'')+'</small>';
 dialog.classList.add('account-modal');
 modal(platform+' · '+title,'<p>'+esc(notes)+'</p>'+field+remember+'<div class="formError" role="alert"></div><button id="accountConfirm" class="primary '+(out?'removeAcct':'')+'">'+(out?'确认退出':qr?'获取二维码':'确认导入')+'</button>');
 if(kind==='paste')$('#cookieValue').focus();
 const submit=$('#accountConfirm');
 submit.onclick=async()=>{
  const persist=!out&&$('#remember').checked;
  const error=$('.formError');error.textContent='';submit.disabled=true;
  try{
   if(qr){await showQR(p,persist);return;}
   const input=$('#cookieValue');
   if(input&&!input.value.trim()){error.textContent='请先填写 Cookie。';input.focus();return;}
   $('#close').disabled=true;
   dialog.oncancel=e=>e.preventDefault();
   const result=out?await call('logout',p.key):await call('importCookie',p.key,input.value,persist);
   if(input)input.value='';
   await refresh(result);dialog.close();
   toast(out?'已退出本地账号':(persist?'Cookie 已加密保存':'Cookie 仅本次使用')+(p.account.checkable?'，可点击检测有效性':'，尚未验证'));
  }catch(e){error.textContent=e.message;}
  finally{submit.disabled=false;$('#close').disabled=false;dialog.oncancel=null;}
 };
}
async function showQR(p,persist){
 const run=++loginRun;qrOpen=true;
 body.innerHTML='<div class="qr-pane"><span class="spinner"></span><p>正在请求二维码…</p></div>';
 const pane=$('.qr-pane');
 try{
  await call('login',p.key,persist);
  while(qrOpen&&run===loginRun){
   const q=await call('qr');
   if(!qrOpen||run!==loginRun||!dialog.open)return;
   const label={waiting:'正在请求二维码…',qr_ready:'请用官方应用扫码',scanned:'已扫码，请在手机上确认',success:persist?'扫码成功，账号已加密保存':'扫码成功，仅本次使用',expired:'二维码已过期，请关闭后重新获取',timeout:'登录超时',busy:'请稍后再试',verification_required:'平台要求进一步验证，请先在官方应用确认',browser_cookie_required:'平台要求浏览器登录，可使用导入 Cookie',save_failed:'账号保存失败，请检查 Windows 用户权限',credentials_rejected:'平台未接受本次凭据'}[q.status]||'登录未完成，请稍后重试。';
   const cont=['waiting','qr_ready','scanned'].includes(q.status);
   if(cont&&q.img?.startsWith('data:image/png;base64,')&&!pane.querySelector('img')){
    const img=new Image();img.src=q.img;img.alt='登录二维码';pane.replaceChildren(img);
   }
   if(!cont)pane.replaceChildren();
   pane.querySelector('p')?.remove();
   const msg=document.createElement('p');msg.textContent=label;pane.append(msg);
   if(!cont){await refresh();break;}
   await new Promise(r=>setTimeout(r,1000));
  }
 }catch(e){pane.textContent=e.message;}
}
