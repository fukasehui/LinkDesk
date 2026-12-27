"""LinkDesk per-user account storage and login lifecycle. AGPL-3.0."""
import asyncio
import base64
import ctypes as ct
import datetime
import os
import re
import uuid
from contextlib import aclosing, suppress
from pathlib import Path
from core.models.login import LoginCredential
from core.service import ParserService
from core.downloaders import AiohttpDownloader
from core.config import PluginConfig

# Only expose integrations whose parsers actually consume the configured cookies.
SITES = {
    'bilibili':'bilibili.com', 'douyin':'douyin.com', 'xiaohongshu':'xiaohongshu.com',
    'xiaoheihe':'xiaoheihe.cn', 'weibo':'weibo.com', 'zhihu':'zhihu.com',
    'tieba':'tieba.baidu.com', 'shipinhao':'yuanbao.tencent.com',
    'youtube':'youtube.com', 'instagram':'instagram.com', 'tiktok':'tiktok.com',
    'kuaishou':'kuaishou.com', 'acfun':'acfun.cn', 'allcpp':'allcpp.cn',
    'linuxdo':'linux.do', 'nga':'bbs.nga.cn', 'pixiv':'pixiv.net'
}

class Blob(ct.Structure):
    _fields_=[('size',ct.c_uint32),('data',ct.c_void_p)]

def protect(data: bytes, key: str, decrypt=False) -> bytes:
    """Windows DPAPI, user scope, no interactive prompts. Bind each blob to its site."""
    lib=ct.WinDLL('crypt32',use_last_error=True)
    fn=lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    ptr=ct.POINTER(Blob)
    fn.argtypes=[ptr,ct.c_void_p,ptr,ct.c_void_p,ct.c_void_p,ct.c_uint32,ptr]
    fn.restype=ct.c_int
    free=ct.WinDLL('kernel32').LocalFree
    free.argtypes=[ct.c_void_p]
    free.restype=ct.c_void_p
    src=ct.create_string_buffer(data)
    extra=ct.create_string_buffer(('LinkDesk/account/v1/'+key).encode())
    inp=Blob(len(data),ct.addressof(src))
    entropy=Blob(len(extra)-1,ct.addressof(extra))
    out=Blob()
    try:
        if not fn(ct.byref(inp),None,ct.byref(entropy),None,None,1,ct.byref(out)):
            raise OSError('Windows 无法处理此账号的加密数据。')
        return ct.string_at(out.data,out.size)
    finally:
        ct.memset(ct.addressof(src),0,len(src))
        if out.data:
            ct.memset(out.data,0,out.size)
            free(out.data)

def header(raw):
    if not isinstance(raw,str) or len(raw)>65536:
        raise ValueError('Cookie 过长或格式错误，最多 65536 个字符。')
    raw=re.sub(r'^cookie:[ \t]*','',raw.strip(),flags=re.I)
    if not raw or any(ord(c)<32 or ord(c)>126 for c in raw):
        raise ValueError('请粘贴一行 Cookie 请求头，不要粘贴整组请求头或文件。')
    pairs={}
    for piece in raw.split(';'):
        if not piece.strip():continue
        name,sep,value=piece.strip().partition('=')
        name,value=name.strip(),value.strip()
        if (not sep or not re.fullmatch(r"[a-zA-Z0-9!#$%&'*+.^_|~-]+",name)
            or name.casefold() in {'domain','expires','path','samesite','max-age','secure','httponly'}):
            raise ValueError('请使用 name=value; name2=value2 格式的 Cookie，不能使用 Set-Cookie 或单独的 Token。')
        if name in pairs:raise ValueError('Cookie 有重复字段，请仅粘贴所选网站的一条请求头。')
        pairs[name]=value
    if not any(pairs.values()):raise ValueError('请填写非空 Cookie。')
    return '; '.join(k+'='+v for k,v in pairs.items())

class Vault:
    def __init__(self,state):
        self.root=Path(state)/'accounts'
        self.saved=set()
        self.failed=set()

    def file(self,key):
        if key not in SITES:raise ValueError('此平台没有接入账号管理。')
        return self.root/(key+'.dpapi')

    def load(self):
        records={}
        for key in SITES:
            path=self.file(key)
            try:
                if not path.exists():continue
                if path.stat().st_size>512000:raise ValueError()
                value=protect(path.read_bytes(),key,True).decode('utf8')
                if not value:raise ValueError()
                records[key]=value
                self.saved.add(key)
            except (OSError,ValueError):
                self.failed.add(key)
        return records

    def put(self,key,value):
        path=self.file(key)
        if value:
            enc=protect(value.encode('utf8'),key)
            self.root.mkdir(exist_ok=True,parents=True)
            tmp=self.root/(uuid.uuid4().hex+'.tmp')
            try:
                with tmp.open('xb') as f:
                    f.write(enc)
                    f.flush()
                    os.fsync(f.fileno())
                tmp.replace(path)
            finally:tmp.unlink(missing_ok=True)
            self.saved.add(key)
        else:
            path.unlink(missing_ok=True)
            self.saved.discard(key)
        self.failed.discard(key)

class DesktopConfig(PluginConfig):
    """Keep refreshed credentials in sync without persisting the whole configuration."""
    vault=None
    def set_cookies(self,platform,cookies,*,expected=None):
        old=self.get_cookies(platform)
        if expected is not None and expected!=old:return False
        if self.vault and platform in self.vault.saved:
            self.vault.put(platform,cookies)
        return super().set_cookies(platform,cookies,expected=expected)

class Accounts:
    def __init__(self,engine,factory):
        self.engine=engine
        self.factory=factory
        self.vault=Vault(engine.state)
        self.checks={}
        self.generation=0
        self.gate=asyncio.Lock()
        self.task=None
        self.qr={}
        self.committing=False

    async def init(self):
        await self._install(self.vault.load())

    async def reset_cache(self,run):
        records={k:self.engine.cfg.get_cookies(k) for k in SITES}
        await self._install(records,run=run)

    async def _install(self,records,change=None,run=None):
        e=self.engine
        # Some parsers capture headers at construction. Replace them together with
        # cached media callbacks so a logged-out account cannot be reused.
        cache=(run or e.run)/uuid.uuid4().hex
        cache.mkdir()
        cfg=self.factory(cache,e.quality)
        for key,value in records.items():cfg.set_cookies(key,value)
        cfg.vault=self.vault
        service=ParserService(cfg)
        await service.initialize()
        http=AiohttpDownloader(cfg)
        try:
            if change:self.vault.put(*change)
        except Exception:
            await service.terminate()
            await http.close()
            raise
        old=getattr(e,'svc',None)
        previous=getattr(e,'http',None)
        e.cfg,e.svc,e.http=cfg,service,http
        e.results.clear()
        self.generation+=1
        if old:
            with suppress(Exception):await old.terminate()
            with suppress(Exception):await previous.close()

    def summary(self,key):
        if key not in SITES:return None
        e=self.engine
        current=bool(e.cfg.get_cookies(key))
        status,at=self.checks.get(key,('unverified',''))
        if not current:status='locked' if key in self.vault.failed else 'missing'
        return dict(domain=SITES[key],stored=key in self.vault.saved,checkable=e.svc.can_check_login(key),
                    status=status,at=at)

    async def replace(self,key,value,remember,qr=False):
        self.vault.file(key)
        records={k:self.engine.cfg.get_cookies(k) for k in SITES}
        records[key]=value
        try:
            await self._install(records,(key,value if remember else ''))
        except OSError:
            raise ValueError('Windows 无法更新账号存储，原账号未替换。请检查当前用户权限。') from None
        self.checks.pop(key,None)
        if qr:self.checks[key]=('signed','')
        return self.engine.status()

    async def check(self,key):
        self.vault.file(key)
        if not self.engine.cfg.get_cookies(key):raise ValueError('请先登录或导入 Cookie。')
        if not self.engine.svc.can_check_login(key):raise ValueError('此平台没有独立的登录检测接口。')
        result=await self.engine.svc.check_login(key)
        self.checks[key]=(result,datetime.datetime.now().strftime('%m-%d %H:%M'))
        return self.engine.status()

    async def stop(self):
        if self.task:
            if not self.committing:self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
            self.task=None
        self.qr={}

    async def begin(self,key,remember):
        self.vault.file(key)
        if key not in self.engine.svc._login_flows:raise ValueError('该平台没有扫码入口。')
        await self.stop()
        self.qr={'status':'waiting'}
        self.task=asyncio.create_task(self._scan(key,remember))
        return self.qr.copy()

    async def _scan(self,key,remember):
        try:
            _,flow=self.engine.svc._login_flows[key]
            credential=None
            async with aclosing(flow()) as updates:
                async for update in updates:
                    if isinstance(update,LoginCredential):
                        credential=update.cookies
                        break
                    self.qr['status']=update.status.value
                    if update.qr_code:
                        self.qr['img']='data:image/png;base64,'+base64.b64encode(update.qr_code).decode()
            if credential:
                self.committing=True
                try:
                    await self.replace(key,credential,remember,qr=True)
                except Exception:
                    self.qr={'status':'save_failed'}
                else:self.qr={'status':'success'}
                finally:self.committing=False
            elif self.qr['status'] in ('waiting','qr_ready','scanned'):
                self.qr={'status':'failed'}
        except Exception:self.qr={'status':'failed'}
