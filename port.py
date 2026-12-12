"""Recreate the desktop port from an unmodified pinned AGPL source checkout."""
import shutil, subprocess
from pathlib import Path
root = Path(__file__).resolve().parent
src = root/'upstream'
out = root/'app'
pin='96531a8f1c6c9488eda17c20276e3d2c4419d4b3'
assert subprocess.check_output(['git','-C',src,'rev-parse','HEAD'],text=True).strip()==pin
out.mkdir(exist_ok=True)
for filename in ['LICENSE','_conf_schema.json','default_template.json']:
    shutil.copy2(src / filename, out / filename)
for p in (src/'core').rglob('*.py'):
    rel = p.relative_to(src)
    if rel.parts[1] in ('renderer','sender.py','web_controller.py','public_api.py') or p.name=='selection.py' or 'qzone' in rel.parts:
        continue
    dest=out/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    t=p.read_text(encoding='utf-8-sig')
    before=t
    t=t.replace('from astrbot.api import logger','import logging\nlogger = logging.getLogger("linkdesk")')
    t=t.replace('from .qzone import QZoneParser\n','').replace('    "QZoneParser",\n','')
    if rel.as_posix()=='core/config.py':
        t=t[:t.index('from astrbot.core.config')] + t[t.index('class ConfigNode:'):]
        t=t[:t.index('        if not isinstance(self._data, AstrBotConfig)')] + '        pass  # DesktopConfig handles account persistence\n\n\n' + t[t.index('class ConfigNodeContainer:'):]
        t=t.replace('config: AstrBotConfig, context: Context','config: dict, run_dir: Path')
        t=t.replace('        self.context = context\n        self.admins_id = self.context.get_config().get("admins_id", [])','        self.admins_id = []')
        t=t.replace('tz = context.get_config().get("timezone")','tz = "Asia/Shanghai"')
        t=t[:t.index('        self.data_dir = ')] + '''        self.data_dir = self.temp_dir = run_dir
        self.plugin_dir = Path(__file__).resolve().parents[1]
''' + t[t.index('        self.cookie_dir ='):]
    if rel.as_posix()=='core/service.py':
        t=t.replace('from .renderer import Renderer\n','').replace('        self.renderer = Renderer(config, self._load_card_media)\n','').replace('        await asyncio.to_thread(self.renderer.load_resources)\n','')
    if rel.as_posix()=='core/utils/media_files.py':
        t=t.replace('from astrbot.core.utils import media_utils','from .. import desktop_mime as media_utils')
    if rel.as_posix()=='core/parsers/youtube.py':
        t=t.replace('url = searched.group(0)','url = "https://" + searched.group(0)').replace('        author = await self._fetch_author_info(video_info.channel_id)','        author = Author(getattr(video_info, "uploader", "") or "YouTube")')
        t=t.replace('format=_VIDEO_FORMAT,','format=self.cfg.video_format,')
    if rel.as_posix()=='core/downloaders/ytdlp.py':
        t=t.replace('        info = convert({**raw, "url": media_url, "size": size}, YtDlpVideoInfo)', '''        if not raw.get('formats') and not media_url:
            raise ParseException("网站未提供可下载的视频流，可能需要登录、验证或更换网络。")
        if raw.get('is_live') or raw.get('has_drm'):
            raise ParseException("不支持直播或受保护的视频。")
        safe = {k: str(raw.get(k) or '') for k in ('title','channel','channel_id','uploader','description','thumbnail')}
        safe.update({k: int(raw.get(k) or 0) for k in ('timestamp','duration')})
        info = convert({**raw, **safe, "url": media_url, "size": size}, YtDlpVideoInfo)''')
        t=t.replace('        return yt_dlp.YoutubeDL(opts)', '''        opts.update(noplaylist=True, quiet=True, socket_timeout=20, retries=2, playlistend=1)
        return yt_dlp.YoutubeDL(opts)''')
        t=t.replace('file_name or generate_file_name(url, ".mp4")','file_name or generate_file_name(url + "#" + download_format, ".mp4")')
    if rel.as_posix()=='core/utils/transcode.py':
        t=t.replace('stdout=asyncio.subprocess.PIPE','creationflags=0x08000000, stdout=asyncio.subprocess.PIPE')
    if rel.as_posix()=='core/utils/cookie.py':
        # Never create a plaintext cookie file. yt-dlp is given fresh StringIO objects.
        t=t[:t.index('    def cookie_file(self)')]+"""    def cookie_file(self) -> str | None:
        rows = ["# Netscape HTTP Cookie File"]
        for c in self.cookies:
            if not c.is_expired():
                rows.append("\\t".join((c.domain, str(c.domain.startswith('.')).upper(),
                              c.path, str(c.secure).upper(), str(c.expires or 0), c.name, c.value)))
        return "\\n".join(rows)+"\\n" if len(rows)>1 else None

"""+t[t.index('    def get(\n'):]
        t=t[:t.index('    def _save_to_file')]+t[t.index('    def update_from_response'):]
    if rel.as_posix()=='core/downloaders/ytdlp.py':
        t=t[:t.index('            try:\n                # yt-dlp saves')]+"""            opts["cookiefile"] = StringIO(cookiefile)
"""+t[t.index('        opts.update(noplaylist=True'):]
        t=t.replace('cookiefile: Path | None','cookiefile: str | None').replace('if cookiefile and cookiefile.is_file():','if cookiefile:').replace('Path to a Netscape-format cookie file.','Netscape cookies in memory.')
    if rel.as_posix()=='core/parsers/instagram.py':
        t=t[:t.index('        cmd = [sys.executable')]+"""        code = ("import gallery_dl,json,sys;from gallery_dl import config;"
                "config.set(('extractor','instagram'),'cookies',json.load(sys.stdin));"
                "sys.exit(gallery_dl.main())")
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", "-c", code, "--config-ignore", "-j"]
        if self.proxy:
            cmd += ["--proxy", self.proxy]
        cmd.append(url)
        process = await asyncio.create_subprocess_exec(
            *cmd, creationflags=0x08000000, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        payload = json.dumps(self.cookiejar.get()).encode()
        stdout, stderr = await process.communicate(payload)
        if process.returncode != 0:
            raise ParseException("Instagram 图片解析失败，请检查链接或登录状态。")

"""+t[t.index('        text = stdout.decode'):]
        t=t.replace('        if cookie_header:\n            headers["Cookie"] = cookie_header','        if cookie_header and (urlparse(url).hostname or "") in {"instagram.com","www.instagram.com","m.instagram.com"}:\n            headers["Cookie"] = cookie_header')
    if before!=t:
        t='# LinkDesk Windows port, modified 2026-12-13. See NOTICE.md (AGPL-3.0).\n'+t
    dest.write_text(t,encoding='utf-8')
