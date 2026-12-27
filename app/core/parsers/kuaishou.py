import re
from typing import ClassVar, TypeAlias
from urllib.parse import urljoin

import msgspec
from msgspec import Struct, field

from ..config import PluginConfig
from ..constants import IOS_HEADER
from ..downloaders import AiohttpDownloader
from ..models import Author, ImageContent, ParseResult, Platform, VideoContent
from ..utils.cookie import CookieJar
from ..utils.redirect import resolve_redirect
from ..utils.url import is_trusted_https_url
from .base import BaseParser, ParseException, handle


class KuaiShouParser(BaseParser):
    """快手解析器"""

    platform: ClassVar[Platform] = Platform(name="kuaishou", display_name="快手")
    PHOTO_URL = "https://m.gifshow.com/fw/photo/"
    PAGE_DOMAINS = ("kuaishou.com", "chenzhongtech.com", "gifshow.com")

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.ios_headers = {**IOS_HEADER, "Referer": "https://v.kuaishou.com/"}
        self.mycfg = config.parser.kuaishou
        self.cookiejar = CookieJar(config, self.mycfg, domain="kuaishou.com")
        self.downloader = AiohttpDownloader(
            config, headers=self.ios_headers, proxy=self.proxy
        )
        self._resources.push_async_callback(self.downloader.close)

    @handle("v.kuaishou", r"v\.kuaishou\.com/[A-Za-z\d._?%&+\-=/#]+")
    @handle("kuaishou", r"(?:www\.)?kuaishou\.com/[A-Za-z\d._?%&+\-=/#]+")
    @handle("chenzhongtech", r"(?:v\.m\.)?chenzhongtech\.com/fw/[A-Za-z\d._?%&+\-=/#]+")
    @handle(
        "m.gifshow.com",
        r"(?<![\w.@/-])(?:https?://)?m\.gifshow\.com/fw/photo/[A-Za-z0-9]+/?"
        r"(?:\?[A-Za-z\d._%&+\-=/]*)?(?=$|[\s#<>\])，。！？])",
    )
    async def _parse_v_kuaishou(self, searched: re.Match[str]) -> ParseResult:
        """Read a shared work and normalize its URL when the work ID is known."""
        url = "https://" + searched[0].removeprefix("https://").removeprefix("http://")
        real_url = await resolve_redirect(
            self.session,
            url,
            headers=self._page_headers(url),
            proxy=self.proxy,
            retries=self.cfg.network.download_retry_times,
        )
        real_url = urljoin(url, real_url)
        if not is_trusted_https_url(real_url, self.PAGE_DOMAINS):
            raise ParseException("Kuaishou redirected outside its share domains")

        # The photo endpoint exposes the same state for long and short videos.
        real_url = real_url.replace("/fw/long-video/", "/fw/photo/")

        async with self.session.get(
            real_url, headers=self._page_headers(real_url)
        ) as resp:
            if resp.status >= 400:
                raise ParseException(f"获取页面失败 {resp.status}")
            response_text = await resp.text()

        pattern = r"window\.INIT_STATE\s*=\s*(.*?)</script>"
        matched = re.search(pattern, response_text, flags=re.DOTALL)

        if not matched:
            raise ParseException("快手页面未返回作品数据，请检查完整分享链接和登录状态。")

        json_str = matched.group(1).strip().removesuffix(";")
        init_state = msgspec.json.decode(json_str, type=KuaishouInitState)
        photo = next(
            (d.photo for d in init_state.values() if d.photo is not None), None
        )
        if photo is None:
            raise ParseException("快手未返回可见的视频或图片，请检查作品权限。")

        contents = []

        if video_urls := photo.video_urls:
            contents.append(
                VideoContent(
                    self.downloader.download(video_urls[0], default_suffix=".mp4", backup_urls=video_urls[1:]),
                    cover=self.downloader.download(
                        photo.cover_url, default_suffix=".jpg"
                    )
                    if photo.cover_url
                    else None,
                    duration=(photo.duration or 0) / 1000,
                )
            )

        if (atlas := photo.ext_params and photo.ext_params.atlas) and (
            img_urls := atlas.img_urls
        ):
            sizes = atlas.size
            for index, url in enumerate(img_urls):
                image_size = sizes[index] if len(sizes) == len(img_urls) else {}
                width, height = image_size.get("width"), image_size.get("height")
                contents.append(
                    ImageContent(
                        self.downloader.download(url, default_suffix=".jpg", backup_urls=atlas.urls(index)[1:]),
                        dimensions=(width, height)
                        if isinstance(width, int)
                        and isinstance(height, int)
                        and min(width, height) > 0
                        else None,
                    )
                )

        author = Author(
            photo.name,
            avatar=self.downloader.download(photo.head_url, default_suffix=".jpg")
            if photo.head_url
            else None,
        )

        return self.result(
            url=f"{self.PHOTO_URL}{photo.photo_id}"
            if photo.photo_id and re.fullmatch(r"[A-Za-z0-9]+", photo.photo_id)
            else None,
            title=photo.caption,
            author=author,
            contents=contents,
            timestamp=photo.timestamp // 1000,
        )

    def _page_headers(self, url: str) -> dict[str, str]:
        if cookie := self.cookiejar.get_cookie_header_for_url(url):
            return {**self.ios_headers, "Cookie": cookie}
        return self.ios_headers


class CdnUrl(Struct):
    cdn: str
    url: str | None = None


class Atlas(Struct):
    music_cdn_list: list[CdnUrl] = field(name="musicCdnList", default_factory=list)
    cdn_list: list[CdnUrl] = field(name="cdnList", default_factory=list)
    size: list[dict] = field(name="size", default_factory=list)
    img_route_list: list[str] = field(name="list", default_factory=list)

    @property
    def img_urls(self):
        if len(self.cdn_list) == 0 or len(self.img_route_list) == 0:
            return []
        return [self.urls(i)[0] for i in range(len(self.img_route_list))]

    def urls(self, index):
        return tuple(dict.fromkeys(f'https://{entry.cdn}/{self.img_route_list[index]}'
                                   for entry in self.cdn_list))


class ExtParams(Struct):
    atlas: Atlas | None = None


class Photo(Struct):
    caption: str
    timestamp: int
    photo_id: str | None = field(default=None, name="photoId")
    duration: int | None = None
    user_name: str = field(default="未知用户", name="userName")
    head_url: str | None = field(default=None, name="headUrl")
    cover_urls: list[CdnUrl] = field(name="coverUrls", default_factory=list)
    main_mv_urls: list[CdnUrl] | None = field(name="mainMvUrls", default=None)
    ext_params: ExtParams | None = None

    @property
    def name(self) -> str:
        return self.user_name.replace("\u3164", "").strip()

    @property
    def cover_url(self):
        return next((item.url for item in self.cover_urls if item.url), None)

    @property
    def video_urls(self):
        return tuple(dict.fromkeys(item.url for item in self.main_mv_urls or () if item.url))

    @property
    def video_url(self):
        return next(iter(self.video_urls), None)


class TusjohData(Struct):
    result: int
    photo: Photo | None = None


KuaishouInitState: TypeAlias = dict[str, TusjohData]
