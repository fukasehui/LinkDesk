"""LinkDesk 1.1 · Windows adapter for astrbot_plugin_parser. AGPL-3.0."""
from __future__ import annotations
import os, asyncio, base64, io, json, re, shutil, uuid, datetime, tempfile, time, ipaddress
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageOps
from accounts import Accounts, DesktopConfig
from core.models import (ParseResult, Platform, Author, VideoContent, AudioContent,
    ImageContent, DynamicContent, GraphicsContent, MediaSource, TextContent)
from core.exception import ParseException, UnsupportedLinkError
from core.utils.media_files import detect_file_suffix
import yt_dlp

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get('LOCALAPPDATA',Path.home()))/'LinkDesk'
ALLOWED = set('.mp4 .m4v .mov .webm .mkv .avi .flv .mp3 .aac .ogg .m4a .wav .flac .opus .jpeg .jpg .png .gif .webp .avif .heic .bmp .webm .ts .mpg .mpeg .m4s .weba'.split())
CAPS = {'360':'_360P','480':'_480P','720':'_720P','1080':'_1080P','2160':'_4K'}
def config(run_dir,quality='1080'):
    schema=json.loads((HERE/'_conf_schema.json').read_text('utf8'))
    def defaults(v):
        return {k:e.get("default") for k,e in v['items'].items()}
    conf={k:defaults(v) for k,v in schema.items() if 'items' in v}
    conf["rules"].update(source_max_size=4096,source_max_minute=600)
    conf["network"].update(proxy='',download_timeout=1800,common_timeout=18)
    parsers=[]
    for key,item in schema['parsers_template']['templates'].items():
        if key in ('metube','qzone'): continue
        p=defaults(item)
        p.update(__template_key=key,enable=True,use_proxy=False)
        if key=='bilibili': p['video_quality']=CAPS[quality]
        parsers.append(p)
    conf['parsers_template']=parsers
    cfg=DesktopConfig(conf,run_dir)
    cfg.video_format = f'bv*[height<={quality}]+ba/b[height<={quality}]/b'
    return cfg

def links(text):
    urls=re.findall(r"""https?://[^\s<>"'，。；！？【】「」、（）\u200b]+""",text,re.I)
    if not urls and re.fullmatch(r'(?:BV[\w]{10}(?:\s+\d{1,3})?|av\d{6,})',text.strip()):
        urls=[text.strip()]
    return list(dict.fromkeys(u.rstrip('.,!?)】]。;') for u in urls))

def check_url(url):
    if re.fullmatch(r'(?:BV[\w]{10}(?:\s+\d{1,3})?|av\d{6,})',url): return
    p=urlsplit(url)
    host=(p.hostname or '').lower().rstrip('.')
    if p.scheme not in ('http','https') or not host or p.username is not None or '\\' in p.netloc:
        raise ValueError('请粘贴有效的网页链接')
    try: ip=ipaddress.ip_address(host)
    except ValueError:
        if '.' in host and not host.endswith(('.local','.localhost')) and not host.replace('.','').isdigit(): return
    else:
        if ip.is_global: return
    raise ValueError('仅接收公开网站的链接')

def read_json(path,default):
    try: return json.loads(path.read_text('utf-8'))
    except (ValueError,OSError): return default

def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
    tmp.replace(path)

def safe_name(s):
    return re.sub(r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]+','_',str(s)).strip(' .')[:58].strip(' .') or '无标题'

def thumbnail(path):
    if path.stat().st_size>30_000_000: return ''
    with Image.open(path) as im:
        if im.width*im.height>45_000_000: return ''
        im.thumbnail((560,360))
        buf=io.BytesIO()
        ImageOps.exif_transpose(im).convert('RGB').save(buf,'JPEG',quality=83)
        return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()

def describe(exc):
    if isinstance(exc,TimeoutError):return '连接超时，请检查网络或稍后重试。'
    if isinstance(exc,PermissionError):return '没有写入权限，请选择其他保存目录。'
    if isinstance(exc,OSError) and exc.errno==28:return '磁盘空间不足，请更改保存目录。'
    if isinstance(exc,UnsupportedLinkError):return '未识别此链接，请复制作品页的完整分享链接。'
    raw=str(exc).strip()
    if '403' in raw or '412' in raw or '429' in raw: return '站点限制了本次访问。可尝试登录或稍后重试。'
    if 'certificate' in raw.lower():return '证书验证失败，请检查网络和系统时间。'
    if 'sign in' in raw.lower() or '登录' in raw: return '网站要求登录或验证。请前往「账号管理」查看可用的登录方式。'
    if 'unsupported url' in raw.lower():return '暂不支持这个页面。请使用单个作品的分享链接。'
    if isinstance(exc,(ParseException,ValueError)) and re.search('[一-龥]',raw) and len(raw)<140:
        return re.sub(r'https?://\S+','[链接]',raw)
    return f'未能获取内容，请检查链接、访问权限和网络后重试。({type(exc).__name__})'

def copy_verified(src,folder,stem,kind):
    size=src.stat().st_size
    if not size or size>4096*1024**2: raise ValueError('文件为空或超过 4 GB 限制。')
    if kind=='文案': ext='.txt'
    else:
        with src.open('rb') as f: header=f.read(128)
        if header.lstrip().lower().startswith((b'<',b'{',b'[',b'#extm3u',b'mz')): raise ValueError('平台返回的不是有效媒体文件。')
        ext=detect_file_suffix(src) or src.suffix.lower()
        if header[4:8]==b'ftyp' and ext not in ALLOWED: ext='.mp4'
        if header.startswith(b'\x1aE\xdf\xa3') and ext not in ALLOWED: ext='.webm'
        if ext not in ALLOWED: raise ValueError('文件类型无法确认，已停止保存。')
    folder.mkdir(parents=True,exist_ok=True)
    for i in range(1,10000):
        target=folder/(stem+('' if i==1 else f' ({i})')+ext)
        try: opened=target.open('xb')
        except FileExistsError:continue
        try:
            with opened,src.open('rb') as data:shutil.copyfileobj(data,opened,1024*1024)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return target
    raise ValueError('同名文件太多，请更改保存位置。')

class Engine:
    def __init__(self, state=STATE):
        self.state=state
        self.state.mkdir(exist_ok=True,parents=True)
        self.temp=tempfile.TemporaryDirectory(prefix='linkdesk-',dir=state,ignore_cleanup_errors=True)
        self.run=Path(self.temp.name)
        self.prefs=read_json(state/'settings.json',{})
        self.folder=Path(self.prefs.get('folder') or Path.home()/'Downloads'/'LinkDesk')
        self.quality=self.prefs.get('quality','1080')
        if self.quality not in CAPS:self.quality='1080'
        self.history=read_json(state/'history.json',[])[:150]
        self.results={}
        self.accounts=Accounts(self,config)
        self.slots=asyncio.Semaphore(1)

    async def start(self):
        await self.accounts.init()
        return self

    def status(self):
        login={p.name for p in self.svc.find_login_platforms()}
        search={p.name for p in self.svc.searchable_platforms()}
        return dict(generation=self.accounts.generation,folder=str(self.folder),quality=self.quality,history=self.history,thumbnails=bool(self.prefs.get('thumbnails',False)),
            platforms=[dict(key=p.name,name={'youtube':'YouTube','x':'X / Twitter','bilibili':'哔哩哔哩'}.get(p.name,p.display_name),
              account=self.accounts.summary(p.name),login=p.name in login,search=p.name in search,connected=bool(self.cfg.get_cookies(p.name)))
              for p in self.svc.enabled_platforms()])

    def preferences(self,folder=None,quality=None,thumbnails=None):
        if quality in CAPS:
            from core.parsers.bilibili.parser import VideoQuality
            self.svc._parsers['bilibili'].video_quality=getattr(VideoQuality,CAPS[quality])
            self.quality=quality
            self.cfg.video_format=f'bv*[height<={quality}]+ba/b[height<={quality}]/b'
        if folder:self.folder=Path(folder)
        if thumbnails is not None:self.prefs['thumbnails']=bool(thumbnails)
        self.prefs.update(folder=str(self.folder),quality=self.quality)
        write_json(self.state/'settings.json',self.prefs)
        return self.status()

    async def close(self):
        await self.accounts.stop()
        await self.svc.terminate()
        await self.http.close()
        self.temp.cleanup()

    async def inspect(self,text):
        urls=links(text)
        if not urls:raise ValueError('没有找到链接。请粘贴完整的分享文案或 BV 号。')
        if len(urls)>20: raise ValueError('一次最多解析 20 个链接，请分批粘贴。')
        async def one(url):
            async with self.slots:
                try:
                    check_url(url)
                    async with asyncio.timeout(55):
                        if self.svc._match_text(url):
                            result=await self.svc.parse_url(url)
                        else:
                            result=await self.generic(url)
                        return self.register(result,url)
                except Exception as exc:return {'error':describe(exc),'url':url}
        return await asyncio.gather(*(one(u) for u in urls))

    async def generic(self,url):
        ext=Path(urlsplit(url).path).suffix.lower()
        if ext in ALLOWED:
            kind=ImageContent if ext in '.jpg .jpeg .webp .png .gif .bmp .heic .avif'.split() else AudioContent if ext in '.mp3 .aac .flac .m4a .wav .ogg .opus .weba'.split() else VideoContent
            return ParseResult(Platform('direct','媒体直链'),title=Path(urlsplit(url).path).stem,
                url=url,contents=[kind(self.http.download(url,default_suffix=ext))])
        fmt=self.cfg.video_format
        def get_info():
            with yt_dlp.YoutubeDL(dict(noplaylist=True,quiet=True,no_warnings=True,socket_timeout=14,retries=1,
                 extract_flat='in_playlist',format=fmt,js_runtimes={'node':{}},playlistend=1)) as ydl:
                return ydl.extract_info(url,download=False)
        raw=await asyncio.to_thread(get_info)
        if not raw or raw.get('entries') is not None or raw.get('is_live') or raw.get('has_drm'):
            raise ValueError('请使用单条公开的非直播作品链接。')
        async def download():
            prefix=self.run/uuid.uuid4().hex
            def save():
                with yt_dlp.YoutubeDL(dict(noplaylist=True,quiet=True,no_warnings=True,socket_timeout=25,retries=2,
                     max_filesize=self.cfg.max_size,outtmpl=str(prefix)+'.%(ext)s',format=fmt,merge_output_format='mp4',
                     js_runtimes={'node':{}},match_filter=lambda d,**kw:'不支持直播' if d.get('is_live') else None)) as ydl:
                    ydl.extract_info(url,download=True)
                return next(f for f in self.run.glob(prefix.name+'.*') if f.suffix in ALLOWED and f.stem==prefix.name)
            return await asyncio.to_thread(save)
        img=raw.get('thumbnail') or ''
        cover=self.http.download(img,default_suffix='.jpg') if img.startswith(('https://','http://')) else None
        return ParseResult(Platform('generic',raw.get('extractor_key','网页视频')),author=Author(raw.get('uploader') or ''),
            url=url,title=raw.get('title') or '',text=raw.get('description') or '',
            contents=[VideoContent(MediaSource(download),cover=cover,duration=raw.get('duration') or 0)])

    def register(self,result,url):
        uid=uuid.uuid4().hex
        items=[]; data=[]; seen=set(); paragraphs=[]
        def add(part,kind,preview=None):
            src=part.origin if isinstance(part,MediaSource) else part
            if id(src) in seen:return
            seen.add(id(src))
            seconds=int(getattr(part,'duration',0) or 0)
            if result.platform.name=='douyin' and kind=='视频':seconds//=1000
            items.append(dict(id=len(data),kind=kind,duration=seconds,
                size=int(getattr(part,'size',0) or 0),preview=preview is not None))
            data.append((src,kind,preview))
        post=result
        while post:
            if post.text:paragraphs.append(post.text)
            for contents in [post.contents]+[g.contents for g in post.send_groups]:
                for c in contents:
                    if isinstance(c,(TextContent,GraphicsContent)) and c.text:paragraphs.append(c.text)
                    if isinstance(c,(ImageContent,GraphicsContent)):add(c,'图片',c)
                    elif isinstance(c,(VideoContent,AudioContent)):
                        add(c,'视频' if isinstance(c,VideoContent) else '音频',c.cover)
                        if c.cover:add(c.cover,'封面',c.cover)
                    elif isinstance(c,DynamicContent):
                        add(c,'动态',c.preview)
                        if c.preview:add(c.preview,'图片',c.preview)
            post=post.repost
        body='\n\n'.join(dict.fromkeys(str(x).strip() for x in paragraphs if x))
        author=result.author.name if result.author else ''
        title=result.title or body[:64] or author or result.platform.display_name+' 作品'
        if body or result.title or author:
            add('\n\n'.join(dict.fromkeys(t for t in [result.title,author,body,result.url or url] if t)),'文案')
        if not items:raise ValueError('未找到可保存的内容，请检查访问权限。')
        meta=dict(uid=uid,title=title[:220],author=author,platform=result.platform.display_name,
            url=url,text=body[:4000],items=items)
        self.results[uid]=(meta,data)
        return meta

    async def preview(self,uid,index):
        source=self.results[uid][1][index][2]
        if source is None:return ''
        async with self.slots,asyncio.timeout(22):
            file=await source.get_path()
            return await asyncio.to_thread(thumbnail,file)

    async def save(self,uid,index):
        meta,data=self.results[uid]
        src,kind,_=data[index]
        if kind=='文案':
            path=self.run/(uid+'.txt')
            path.write_text(src,encoding='utf-8-sig')
        else:
            async with asyncio.timeout(1800):
                path=await src.get_path()
            if not path.resolve().is_relative_to(self.run.resolve()):raise ValueError('临时文件位置异常')
        stem=safe_name(meta['platform'])+'_'+safe_name(meta['title'])+'_'+kind+f'{index+1:02}'
        target=await asyncio.to_thread(copy_verified,path,self.folder,stem,kind)
        row=dict(name=target.name,path=str(target),size=target.stat().st_size,platform=meta['platform'],
            kind=kind,date=datetime.datetime.now().strftime('%m-%d %H:%M'))
        self.history=[row,*self.history][:150]
        write_json(self.state/'history.json',self.history)
        return row
