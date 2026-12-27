# LinkDesk

Windows x64 多平台分享链接解析与下载工具。粘贴单条链接或整段分享文案，查看作品信息，再选择要保存的视频、图片、封面或文案。

基于饰乐的 [AstrBot 万能解析 v2.2.1](https://github.com/Zhalstar/astrbot_plugin_parser/tree/96531a8f1c6c9488eda17c20276e3d2c4419d4b3) 改编。程序独立运行，无需 AstrBot 或自建服务器。当前版本为 **1.5**。

Windows 桌面版由 AI 辅助开发，仓库所有者指定的 AI 开发署名为 **GPT-6.3**。

## 功能

- 加载 34 个平台解析器，涵盖哔哩哔哩、抖音、小红书、小黑盒、YouTube 等。其他公开网页会尝试使用 yt-dlp。
- 一次最多接收 20 个链接，去重后最多并发解析 3 条，同一解析器串行，支持取消和重试。缩略图默认按需加载。
- 下载时显示当前阶段、字节数及可用的百分比和估算速度，支持队列取消与失败项重试。
- 解析页可选择画质偏好，B 站视频支持按需查询可用尺寸，下载记录可用随包 ffprobe 检测本地视频分辨率。
- 支持重启后手动恢复未完成下载，为满足条件的 HTTP 媒体提供断点续传。详见使用说明。
- 下载任务页支持暂停后续任务、跳过、筛选与单项重试。设置支持跟随系统、浅色、深色和本窗口缓存管理。
- 支持选择保存目录、设置部分平台的画质偏好、重名自动编号和查询下载记录。
- 账号管理中心支持 17 个平台导入 Cookie、8 个平台扫码、7 个平台手动检测登录状态。可选仅本次使用，或使用当前 Windows 用户的 DPAPI 加密保存。

平台可用性取决于链接类型、登录状态、地区及站点限制。接入解析器不保证每个作品都可下载。请仅处理可信链接和有权保存的内容。

## 在 Windows 上构建

仓库提供源代码和构建脚本。GitHub 自动生成的源码压缩包不带 Python 运行环境和媒体工具。

1. 准备 Windows 10 或 11 x64、Microsoft Edge WebView2 Runtime、.NET Framework 4.8、Python 3.12 x64（含 py 启动器）、Node.js x64 和 npm。
2. 在项目根目录打开 PowerShell，运行以下命令。首次构建需联网获取依赖。

```powershell
.\bootstrap.ps1
# 如果 py -3.12 未识别 uv 管理的解释器，可改用
# .\bootstrap.ps1 -PythonExe (uv python find --system 3.12)
```

如果 Node 许可证站点暂时不可用，可在构建命令后加 `-PreviousTools .\dist\LinkDesk-1.2\tools` 指向可信的旧版本工具目录。脚本仅在 Node 可执行文件哈希相同时复用该目录的许可证。

3. 双击 `dist\LinkDesk-1.5\LinkDesk.exe`。移动程序时保留完整目录，也可解压使用生成的 `dist\LinkDesk-1.5-Windows-x64.zip`。

使用方法、平台限制和本机数据位置见 [使用说明](使用说明.md)。部分解析流程会访问其他服务，例如部分微信视频号分享链接需要腾讯元宝。

## 开发和离线测试

| 路径 | 内容 |
| --- | --- |
| `app/main.py`、`app/engine.py` | 桌面窗口、解析和下载 |
| `app/ui.*`、`app/accounts.*` | 界面和账号管理 |
| `app/core/` | 从上游移植的解析器与基础模块 |
| `Launcher.cs`、`build.py` | Windows 启动器与便携版构建 |
| `port.py` | 从指定上游提交重新生成移植文件，常规构建无需运行 |

构建后，在项目根目录运行以下命令。媒体测试使用本地回环服务器，账号和窗口测试使用虚构凭据，不需要真实账号。

```powershell
.\dist\LinkDesk-1.5\runtime\python.exe -I -B -X utf8 tests.py
.\dist\LinkDesk-1.5\runtime\python.exe -I -B -X utf8 account_tests.py
.\dist\LinkDesk-1.5\runtime\python.exe -I -B -X utf8 gui_test.py
.\dist\LinkDesk-1.5\runtime\python.exe -I -B -X utf8 restart_test.py
.\dist\LinkDesk-1.5\runtime\python.exe -I -B -X utf8 speed_test.py
```

## 许可

LinkDesk 为非官方改编，沿用 [GNU AGPL v3.0](LICENSE)。上游来源、修改说明和第三方组件许可见 [NOTICE](app/NOTICE.md)。
