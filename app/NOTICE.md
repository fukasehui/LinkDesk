# LinkDesk 1.5 · 2026-12-26

本地 Windows 改编，非官方发行。原作者为饰乐。

- 上游项目 [Zhalstar/astrbot_plugin_parser v2.2.1](https://github.com/Zhalstar/astrbot_plugin_parser/tree/96531a8f1c6c9488eda17c20276e3d2c4419d4b3)。
- 上游插件和 LinkDesk 改编代码按 GNU Affero General Public License v3.0 提供。完整协议见 LICENSE。软件按现状提供，不保证任一平台长期可用。
- 复用了 core 下的解析器、媒体模型、登录、搜索、下载等模块和配置模板。修改了配置、日志、媒体识别、视频格式、错误处理、临时文件和进程调用，去掉机器人消息、卡片渲染和 OneBot 依赖。具体迁移见 port.py。增加 Windows 启动器、本机窗口、链接队列、通用视频解析、缩略图预览、勾选保存与记录管理。
- 安装包中的 app 即可编辑源码，另附 Launcher.cs、依赖清单、测试和构建脚本。

1.5 调整 B 站、抖音、小红书、快手、YouTube 的画质与媒体处理，改进下载缓冲、备用地址、结果和实际尺寸显示。保留上游署名。

1.4 改进多平台链接匹配，增加加密恢复记录、HTTP 断点续传和下载完成校验。修改 core/downloaders/aiohttp.py 接入续传逻辑。

1.3 增加下载任务面板、队列暂停与跳过、主题切换、历史搜索和本次缓存管理。

1.2 增加批量任务、有限并发、逐项展示、取消与重试。修改 core/downloaders 的传输进度回调，为 core/models/media.py 增加无效缓存清理，并增加 core/transfer.py。

1.1.1 修复混合分享输入识别，释放旧面板结果，区分保存文件和写入记录的状态。

1.1 新增独立账号管理中心、按平台导入、扫码、主动检测、退出登录和 Windows 用户范围 DPAPI 存储。修改 core 的 CookieJar、yt-dlp 与 Instagram 对接，改为内存传递 Cookie。具体迁移见 port.py。

## 独立第三方组件

各组件按自己的许可提供。平台在线服务不属于本项目。若另行分发，请逐项核对第三方许可及相应源码提供义务。

- [CPython 3.12](https://www.python.org/) 见 runtime/LICENSE.txt。Python 第三方库版本见 requirements.lock，源码和随包许可见 runtime/Lib/site-packages 下各包及其 dist-info 目录。包括 [pywebview](https://github.com/r0x0r/pywebview)、[yt-dlp](https://github.com/yt-dlp/yt-dlp)、[gallery-dl](https://github.com/mikf/gallery-dl) 等。
- [Node.js](https://nodejs.org/) 的许可和组件声明见 tools/node-LICENSE.txt。
- [FFmpeg](https://ffmpeg.org/) 及 ffprobe 为独立调用的命令行工具，GPLv3 见 app/FFmpeg-LICENSE.txt。FFmpeg 9.0.2 来自 imageio-ffmpeg 0.8.2 Windows 包，ffprobe 来自 @ffprobe-installer/win32-x64 5.1.0，见 tools/ffprobe.json。构建方 [Gyan](https://www.gyan.dev/ffmpeg/builds/)，[FFmpeg 源码](https://github.com/FFmpeg/FFmpeg)。
- 系统 WebView2 和 .NET Framework 运行环境由 Microsoft 提供。
