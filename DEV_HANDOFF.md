# LinkDesk 1.1 本机恢复与开发交接

2026-12-26，main，基线 ccd1e64。完整克隆，远端当前主线只有一次提交。保留饰乐 AstrBot 万能解析 v2.2.1、桌面版署名、AGPL 和 app/NOTICE.md。未运行 port.py，未修改产品代码，未提交或推送。

## 本机重建

Windows x64，uv 管理的 Python 3.12.13，Node 24.16.0 x64，npm 11.13.0，WebView2 159.0.4402.78，.NET Framework Release 533325。默认 py 指向 3.14，py -3.12 找不到 Astral 注册项。首次安装后 pip check 通过，Windows PowerShell 合并重定向时因 pip 提示中止。重跑时用完整标签，避免 uv 自动选择已经存在的 .venv。

关闭正在运行的便携版，在仓库根目录用 PowerShell 执行。以下函数只在子作用域内适配当前 bootstrap.ps1 的 py -3.12 调用。若升级了 Python，先用 py -0p 核对标签。构建脚本会更新 dist 和压缩包，开发请编辑根目录 app。

~~~powershell
& {
    function py {
        if ($args[0] -ne '-3.12') { throw 'Check Python version' }
        & py.exe -V:Astral/CPython3.12.13 @($args[1..($args.Length-1)])
    }
    $PSDefaultParameterValues['Invoke-WebRequest:UseBasicParsing']=$true
    .\bootstrap.ps1
}
~~~

## 验收

- dist/LinkDesk-1.1/LinkDesk.exe 已启动且窗口响应正常。构建后 ZIP 的 SHA256 与生成的校验文件一致，值为 1f01b10eb013290c4ce24dea1fbf5cf82d5fca860036a269cec9f7529ce5ace0。
- README 中三个测试用便携 Python 运行均退出 0。tests.py 验证路由、回环 HTTP 生成的 MP4、PNG、预览、重复保存、文案、拒绝 HTML、历史和清理。account_tests.py 验证虚构凭据、DPAPI、模拟扫码、撤销、重启和损坏记录。gui_test.py 在临时 WebView2 窗口验证页面、解析展示和账号导入移除。
- 本机额外探针 build/probe.py 在 Git 忽略目录，使用临时状态。B 站仓库样例 BV1uukYzeEHo 返回 3 个条目，W3C 公开 PNG 下载 1848 字节且签名正确。未下载该 B 站视频，未登录真实账号，未逐站联网验证。不要将账号、带参数链接或本地状态加入仓库。

## 架构与待确认方向

Launcher.cs 启动随包 pythonw。app/main.py 用 pywebview 连接 ui.js、accounts.js 和后台 asyncio 循环。engine.py 提取去重并调用 core/service.py 按关键字和正则路由，未匹配时处理直链或调用 yt-dlp。媒体按需获取到临时目录，copy_verified 校验并以独占方式落盘，再写最近 150 条记录。accounts.py 管理会话和 DPAPI，账号切换清空结果。engine.describe 统一转换异常。

1. 解析与批量反馈。实测独立 BV 号混合 URL 只得到 URL。先补混合输入、去重和顺序测试，避免从完整网址重复提取 BV。inspect 的单许可信号量和 gather 使整批等到最后一条才显示。先逐条回显、可取消剩余项，再评估跨平台有限并发。保留账号切换隔离，不能直接移除 main.py 的共享锁。
2. 下载。ui.js 串行保存，失败详情依赖悬停。增加可见原因、字节进度和只重试失败项。底层 aiohttp 已校验长度并有重试，先测断流、磁盘不足和取消清理，避免重复重试。save 在写历史前已落盘，历史写入失败应独立提示，避免重复下载。
3. 长会话。连续三批相同直链后 results 仍有三条。评估过期结果和临时文件清理，保护正在预览或下载的内容。按平台和错误类别统计耗时与成功率，避免记录原始链接和凭据。

上述优化尚未实施，待用户确认。每次重要改动后重建、运行 README 三套测试和新增用例，在此追加变更、结果和未覆盖项。

## 2026-12-26 · 1.1.1 本地修复完成

本节替代上面的 1.1 重建步骤及待确认状态。用户同意以修复和稳定性为先。原版仍在 dist/LinkDesk-1.1。新版本 dist/LinkDesk-1.1.1/LinkDesk.exe，文件版本 1.1.1.0。两版共用本机用户数据，避免同时修改设置或账号。工作区未提交，未推送。

- engine.links 先匹配完整 URL，识别混合 BV、av、分 P、中文引号与零宽分隔符，按首次出现去重。仅按规范化后的相同输入去重，完整作品 URL 与独立编号仍视作两项。
- 桌面 inspect 在新批次替换面板时清空旧结果引用，保留同批预览和重复下载。未主动删除会话中的临时媒体。设置与历史数据增加类型容错。
- 已保存文件与历史持久化分开处理。写历史遇到系统错误时保留内存记录并显示警告，真正下载失败时直接展示原因。写 JSON 后清理临时文件。
- 更新版本标识、说明和 NOTICE，保留原署名。bootstrap.ps1 可选传入基础解释器，原 py 启动器路径仍保留。关闭新版后在仓库根目录执行以下命令，随后执行 README 三条回归命令。

~~~powershell
.\bootstrap.ps1 -PythonExe (uv python find --system 3.12)
~~~

验证记录

- 新增混合输入断言在旧版失败，修复后 tests.py、account_tests.py、gui_test.py 均退出 0。新增分 P、边界、去重、批量上限、异常设置与记录、模拟历史写入失败、结果替换测试。node --check app/ui.js 和 git diff --check 通过。
- 本机忽略目录 build/probe111.py 使用临时状态。混合输入识别数由 1 变 2，连续三批各一条后结果数由 3 变 1。公开 BV 解析返回 3 项，W3C PNG 下载 1848 字节且签名正确。未测试真实账号或全部平台，视频下载使用回环 MP4。未测量跨平台成功率。
- 新版 EXE 启动响应正常。ZIP 校验通过，SHA256 为 44d2461b7e719d831206147d66be5eade1d38a0149a0af3d6c7b451ee9ce68ba。

后续候选包括按平台建立更多公开样例、批量逐项回显与取消、有限并发和断流恢复。未改动上游平台接口、账号隔离或并发机制。

## 2026-12-26 · 1.2 开发与验收

本节为当前交接起点。源码在根目录 app，产物为 dist/LinkDesk-1.2/LinkDesk.exe（1.2.0.0）和 dist/LinkDesk-1.2-Windows-x64.zip。保留 1.1 和 1.1.1。各版本共用本地数据，避免并行编辑账号、保存或清空历史。未提交或推送。后续提交需包含新增的 app/batch.py、app/core/transfer.py 和本文档，工作区也包含前一版未提交的修改。保留原作者、上游版本和许可，勿运行会覆盖 core 的 port.py。

### 实现与边界

- app/main.py 提供 startBatch、pollBatch、cancelBatch。app/batch.py 持有单个前台批次、任务 ID、增量事件及进度快照。整个批次沿用账号互斥锁，轮询与取消独立于该锁。app/ui.js 每 160 毫秒获取新结果，先按完成顺序展示，最终按输入顺序排列。重试保留成功条目和选择状态。
- engine.py 批量上限 20，同时最多 3 条。共享解析器实例串行，通用网页按主机名串行。单项超时 55 秒。按队列逐项下载，未启用并行保存。下载失败后可一键仅重试失败项。取消后保留已落盘文件，未完成项可重新勾选。已失效的媒体地址仍需重新解析。
- core/transfer.py 通过 ContextVar 接入 aiohttp、curl_cffi 和 yt-dlp，按阶段报告传输与本地保存。大小未知时不显示百分比，音视频分段独立计数，速度是估算值。部分阻塞操作需等当前步骤返回，取消不等于断点续传。拒绝无效网页后清除可重新获取的临时缓存，避免重复使用同一错误响应。
- 仍使用上一节 bootstrap.ps1 的 PythonExe 参数。在本次构建中，依赖安装完成后 Node 许可证 URL 两次返回 HTTP 503。确认 Node 可执行文件和 tooling/node-LICENSE.txt 的 SHA256 分别与 1.1.1 同版本产物一致，沿用本地文件，运行 .venv\Scripts\python.exe -X utf8 build.py --zip 完成构建。升级 Node 后需更新对应许可证。

### 验收

- 1.2 便携 Python 运行 README 三组测试均退出 0。tests.py 验证增量结果、峰值并发 3、同主机隔离、等待账号锁时取消、慢速 HTTP 在 64 KiB / 1 MiB 时取消、部分文件清理、取消磁盘复制、错误网页恢复后重试。account_tests.py 覆盖模拟账号、扫码及 DPAPI。
- gui_test.py 用临时 WebView2 和模拟慢任务验证首条先显示、取消后重试、25% 进度、两项中一项失败后只重试该项。额外本机探针 build/probe111.py 用 1.2 运行时验证 B 站公开 BV 返回 3 项和 W3C PNG 下载 1848 字节。未使用真实账号，未逐站验证或测试全部平台的音视频分段与合并取消。
- node --check app/ui.js、git diff --check、EXE 启动、ZIP CRC 和 SHA256 校验通过。包内相较 1.1.1 无文件缺失。ZIP SHA256 为 e6e3c96c132daad9029541c68ef463ee29b8a1e2113d28723d77fdbb5830d243。

## 2026-12-26 · 1.3 当前开发交接

当前可运行版本 dist/LinkDesk-1.3/LinkDesk.exe，文件版本 1.3.0.0。保留 1.1、1.1.1、1.2。多个版本共用设置、历史与账号，避免同时写入。本地工作区包含此前版本未提交的修改。新增 app/appearance.css 和 app/tasks.js 由 main.py 内联加载。保留上游署名、AGPL 和 NOTICE，未提交、未推送。

### 界面与任务

- 设置支持 system、light、dark，默认跟随系统，监听 Windows 主题变化。偏好写入 settings.json。下载记录支持文件名、平台、类型过滤。
- 任务页展示当前解析关联的下载项目、状态、进度和待处理数量。支持筛选、所在目录、单项或批量重试、跳过等待项、暂停后续任务、继续和取消。暂停只在文件之间生效，当前文件不中断。任务列表不跨重启保存，清空列表不删文件。新解析、重置输入、账号变更或清缓存会重置任务面板。
- batch.py 使用 Event 控制队列，取消时唤醒等待者。队列控制与轮询不等待账号锁。下载仍串行，解析仍最多并发 3 条。
- 设置可查看当前窗口临时文件数量和大小。确认清理后，engine.py 在账号互斥锁下通过 accounts.py 以现有内存账号重建服务，再清理旧 TemporaryDirectory。保留下载、历史和账号，不清扫其他实例或崩溃残留目录。清理会丢弃当前解析结果。运行任务、预览和扫码时拒绝清理。

### 构建与验证

Node 许可证站点返回 HTTP 503，bootstrap.ps1 新增可选 PreviousTools。已核对 1.2 与 1.1.1 许可证一致。脚本会校验 Node 二进制是否相同，旧工具目录须可信。关闭 1.3 后从根目录运行以下命令，随后执行 README 中三组回归。

~~~powershell
.\bootstrap.ps1 -PythonExe (uv python find --system 3.12) -PreviousTools .\dist\LinkDesk-1.2\tools
~~~

1.3 便携运行时三套测试退出码均为 0。覆盖暂停、继续、跳过、暂停时取消、缓存隔离、清理后账号与下载保留、WebView2 任务筛选与单项重试、深浅色样式、历史搜索和清理确认。GUI 测试用同步事件控制模拟下载时序，避免隐藏窗口计时器节流。未实际切换 Windows 系统配色。额外探针验证公开 BV 解析及 W3C PNG 下载，未逐站验证或使用真实账号。JS 语法、git diff --check、EXE 响应、ZIP CRC 和 SHA256 通过，较 1.2 无缺失文件。

ZIP SHA256 为 db9204c244a177214e92709d7d9bd9dc9b8cbca7a75516f82c0531c8ce733190。

## 2026-12-26 · 1.4 当前开发交接

当前产物 dist/LinkDesk-1.4/LinkDesk.exe（1.4.0.0）与 dist/LinkDesk-1.4-Windows-x64.zip。旧版本保留。所有修改仍在工作区，未提交、未推送。新增 app/recovery.py、app/resumable.py、restart_test.py。保留饰乐上游来源、桌面版署名、AGPL 和 NOTICE。不要将本机状态、恢复数据和 Cookie 加入仓库。

### 关键行为

- engine.py 增加常见白名单域名缺协议输入、B 站移动视频页、抖音 modal_id、YouTube 嵌入链接及 v 参数非首位的归一化。在原有 55 秒预算内，针对连接重置、服务端断开、响应不完整和超时增加一次短延时重试。没有放宽登录、验证或本地地址限制。
- batch.py 启动下载队列后，recovery.py 将每项的原始来源、媒体序号、类型、平台、标题及排序信息绑定当前 Windows 用户，用 DPAPI 加密，原子写入 %LOCALAPPDATA%\LinkDesk\recovery-v1。不保存解析器对象或 Cookie。单窗口写锁，第二个 1.4 实例会提示无法记录断点。完成、跳过和手动移除时清理，失败、取消和退出保留。恢复记录与普通临时缓存分离。媒体片段未加密，可能占用较大磁盘空间，用户可从下载任务页移除。
- 重启后手动选取最多 20 项恢复，重新联网解析并根据来源、平台、种类和序号预选，用户核对后点击下载。使用当前账号、质量和保存目录。过期链接、指向新内容的链接和媒体顺序变化仍需人工复核。未实现无提示自动下载。
- core/downloaders/aiohttp.py 和 resumable.py 支持具有强 ETag、稳定 URL、已知长度及 identity 编码的 HTTP 传输。Range 和 If-Range 结合最终地址、ETag、Content-Range 及长度校验，200 覆盖重下，错误的 206、412 或 416 重新请求。地址或签名变化不会拼接旧片段。yt-dlp、HLS、curl_cffi、转码合并不保证跨重启续传。目标文件先写同目录随机 .part，校验并刷盘后再以 Windows 非覆盖重命名发布。异常断电仍可能留下 .part，发布到移除任务之间异常退出可能导致重复任务。

### 构建与测试

关闭 1.4 后从根目录执行，沿用已核对的同版本 Node 许可证。

~~~powershell
.\bootstrap.ps1 -PythonExe (uv python find --system 3.12) -PreviousTools .\dist\LinkDesk-1.3\tools
~~~

最终便携 Python 运行 README 四套测试全部退出 0。restart_test.py 启动两个独立子进程，在 128 KiB 处异常退出后从准确偏移续传并验证文件字节。tests.py 覆盖 64 KiB 断点、资源变化、忽略 Range、无效 206、416、单窗口锁、平台路由与短暂断连。首次测试发现空锁文件阻止隐私扫描，调整到 EOF 以外加锁，保留原账号检查。account_tests.py 验证模拟账号与 DPAPI。gui_test.py 验证恢复按钮预选文案、成功移除记录和此前 UI 流程。额外联网探针验证公开 B 站 BV 返回 3 项，W3C PNG 下载 1848 字节。未登录真实账号或逐站联网，未测量全平台成功率。JS 语法、git diff --check、EXE 响应、ZIP CRC 和 SHA256 通过，相比 1.3 无缺失文件。

ZIP SHA256 为 7d32df55302e321a2910a93de39b871be50c09c66eeec8ce6473fc101c6ec930。

## 2026-12-26 · 1.5 当前交接

发行目录 dist/LinkDesk-1.5，启动器 1.5.0.0，旧版本保留。README、使用说明、app/NOTICE.md 已更新，保留饰乐 AstrBot 万能解析 v2.2.1、原桌面署名与 AGPL。此前各版与本次修改均为本机未提交工作区，未推送。新测试 speed_test.py 已随包提供。重新生成 core 会覆盖多个解析器的本地修改，常规构建不要运行 port.py。

### 变更

- 解析页画质选择与设置同步，重新解析后生效。作品卡标记偏好，B 站源视频尺寸单独标注，可按需查询 DASH 可用尺寸。下载记录中的「检测画质」用本地 ffprobe 读取视频像素并写回记录，避免每次保存启动子进程。
- B 站在解析时固定偏好，缓存名区分分 P 和画质。抖音按上限降序，命中可用档位停止探测。小红书兼容无查询串、个人页笔记地址、多行初始状态，保留 JSON 字符串中的 undefined，按短边和编码选流，接入可信备用地址。快手支持无协议 www 链接，媒体地址过滤空值并使用备用 CDN，画质由平台决定。YouTube 统一解析与下载格式，纠正无网页地址时的重复协议。登录验证不绕过。
- yt-dlp 常规分片并发 3，专用 HLS 流程原先已为 3。调整 aiohttp 接收缓冲和小块写入聚合，保留首段进度、断点校验与任务串行。普通直链暂未验证提速。

### 实测范围

本机 build/live15.py 和 build/bmeta15.py 为忽略目录下的临时公开样例探针，用独立临时目录，不读取用户账号。五个平台各一个样例，仅作定位，不构成全平台成功率统计。联网测试仅取元数据、封面或图集首图，没有下载完整平台视频。

| 平台 | 1.4 解析 | 1.5 解析 | 实测说明 |
|---|---|---|---|
| B 站 | 0.50 秒 | 0.28 秒 | 封面 132823 字节，公开 DASH 可见 640×360 与 852×480，360p 命中前者，720p 和 1080p 回退后者 |
| 抖音 | 2.75 秒 | 1.47 秒 | 封面 24822 字节，单次计时受缓存与网络影响 |
| 快手 | 1.39 秒 | 1.11 秒 | 图集，首图 258714 字节，未实测快手视频多档 |
| 小红书 | 内容不可用 | 登录或验证 | 新版识别受限响应后停止，未获取作品 |
| YouTube | 登录或验证 | 仅离线选流验证 | 已停止该样例联网请求 |

speed_test.py 用 FFmpeg 生成无音轨短片，回环服务器分 12 段，每段延时 80 ms。预热一次，随后 3 轮中位数从 1.082 秒到 0.375 秒，输出逐字节一致。此结果仅代表该分片场景。另用 build/speed15.py 在 32 MiB 普通回环文件上按 1.4、1.5、1.5、1.4 顺序交叉复测，每轮 5 次中位数分别为 258.07、254.01、246.12、249.54 MiB/s，没有稳定提升。后续应扩大授权样本，对公网传输和本地落盘分段计时。

### 重建与验收

关闭 1.5 后在源码根目录运行，复用经 Node 二进制哈希匹配的上一版本许可证。

~~~powershell
.\bootstrap.ps1 -PythonExe (uv python find --system 3.12) -PreviousTools .\dist\LinkDesk-1.4\tools
~~~

README 五组测试用 1.5 运行时执行均退出 0。覆盖五平台路由及模拟选流、B 站画质缓存隔离和尺寸列表、ffprobe 检测 96×64、下载恢复、异常退出跨进程续传、账号隐私、界面同步、分片速度。JS 语法与 git diff --check 通过。EXE 已启动并响应，ZIP CRC 和 SHA256 校验通过，较 1.4 无文件缺失。

ZIP SHA256 为 690f269a7f8d77b85f05342f8f2a74f41864ff136b318a1800b2d21d6ff3febc。
