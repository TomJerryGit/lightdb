# LightDB 4.6.0 发布说明（2026-12-31）

**类型**：beta 体验版本（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.6.0 聚焦“对象浏览器、结果区、上下文栏与命令面板收尾”：为对象浏览器补上
搜索范围 chip 与当前连接/活动数据库强调；统一结果区状态、结果来源与导出入口；
把上下文栏的数据库列表改为后台加载；让命令面板的最近使用跨重启保留。本版不
修改数据库引擎，不新增面板，也不改变现有连接、布局与安装方式。

## 1. 对象浏览器：搜索范围 chip 与当前上下文强调

- 对象浏览器工具条新增始终可见的搜索范围 chip（`treeSearchScopeChip`），
  可直接在“表名 / 列名”搜索之间切换；下拉菜单提供“搜索列名（较慢）”与
  “仅搜索当前连接”两个勾选项，并与工具条“更多”菜单中的同名选项保持同步。
- chip 使用 `范围: 表名/列名` 文案与可访问名称，切换后立即按当前条件重新
  过滤；语言切换会刷新 chip、菜单和更多按钮的文案与 tooltip。
- 当前连接根节点与当前活动数据库节点以加粗和主题强调色显示；切换连接、
  切换数据库、增删连接、刷新、展开节点，以及主题切换后自动刷新强调。
  强调状态幂等，并保留用户自定义的连接颜色。
- 既有异步搜索、表结构展开、过滤计数、搜索排序与渲染上限保持不变；列名
  搜索仍会比表名搜索慢，可在菜单中按需开启。

## 2. 结果区：五态、结果来源与单一导出入口

- 结果区新增 `ResultStateMixin`，统一 `empty / loading / ready / message /
  error` 五种状态。空态、加载态、消息态和错误态都有明确提示；加载态清理
  过期行与导出状态，错误态显示错误码、SQLSTATE、报文与 SQL，并可复制。
- 新增结果来源标签，显示 `结果来源：连接 / 数据库` 与结果行数。执行与异步
  执行开始时固定来源并显示加载态，成功、失败或取消后保留来源并更新终态；
  “加载更多”不重置来源与已有结果。
- 原 CSV / JSON / SQL 三个快速导出入口收口为单一“导出”菜单按钮，菜单内
  保留“导出全部结果（CSV/JSON/SQL）”；只有结果处于就绪状态且有列时才启用，
  空态、加载态、消息态和错误态禁用。原有导出动作与 `quick_export_btns`
  兼容入口保留。
- 结果状态、来源标签与导出按钮均接入主题与中英文切换；空态、加载态在语言
  热切换后按新语言重译，就绪结果保留行与信息栏内容。

## 3. 上下文栏数据库列表后台加载

- 上下文栏的数据库列表不再在 GUI 线程同步读取。真实连接由后台守护线程使用
  独立 `DBConnection` 会话读取 `get_databases()`，结果通过排队信号回到主线程；
  连接切换时旧请求会被标记过期并丢弃。
- 数据库列表按连接键缓存，切回已加载的连接无需重复查询；加载中显示
  “正在加载数据库…”；失败时显示错误状态且不会误触发数据库切换。
- 失败按连接键闩锁，连接或对象树刷新后重试；同一选择的树刷新也会重新尝试。
  普通测试替身与声明 `supports_async_metadata` 的连接保留同步快路径。
- 断开连接会丢弃在途结果；重连后的已缓存连接可即时显示列表。本次未改动
  `ObjectTree.add_connection` 的既有同步数据库名加载路径。

## 4. 命令面板最近使用持久化

- 最近执行成功的命令 ID 写入 `Settings.recent_commands`（`settings.json`），
  最新在前、去重、最多保留 5 条；重启 Studio 后重新打开命令面板仍会显示
  “最近”分区。
- 旧版 `settings.json` 无该字段或仅使用旧内存属性时保持兼容；保存失败不会
  影响命令执行与本次会话；失效/未知命令 ID 在构建面板时跳过。
- 常用项提升策略保持不变，被提升的命令不会重复进入“最近”；搜索排序、
  键盘语义、破坏性确认与 200 行渲染上限保持不变。

## 5. 验证摘要

```text
里程碑代码（4.5.0 版本号阶段）：
  新增测试：61 项（对象范围 6、对象强调 6、结果状态 16、结果集成 5、
    上下文异步 12、最近持久化 16）
  新增文件专项：56 passed（22.83s）；结果区相关合跑：58 passed（34.25s）
  核心回归：102 passed（72.12s）；GUI/对象树等广泛回归：398 passed（649.50s）
  单次全量：2448 passed / 50 skipped / 1 xfailed / 2 failed（48:44）；
    2 项失败均为既有冷启动子进程耗时阈值测试，单独复跑 2 passed（32.39s）
发布候选（升版 4.6.0 后）：
  连续 3 次全量均 2450 passed / 50 skipped / 1 xfailed / 0 failed
    （36:17 / 37:02 / 35:24；每轮 1 条既有 test_mysql_connect 返回非 None 警告）
  静态门禁：main_window=4475/4500；object_tree=1637/1700；
    result_table=1480/1700；0 条硬编码 UI 中文；无深色样式字面量；
    docs/claims/11 张英文基线/6 张 Shell 基线全部通过
  发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（未签名 WARN=1、SKIP=2）；
    另存复核 PASS=13 FAIL=0 WARN=1 SKIP=2
  wheel 隔离安装：lightdb-server --version → LightDB 4.6.0；
    lightdb-studio-web --help 正常；check_packaging PASS
  真实安装器（Medium ISE）：
    clean 安装 10 项全 PASS（44.56s，DisplayVersion=4.6.0）
    4.5.0 → 4.6.0 升级 11 项全 PASS（34.29s，DisplayVersion=4.6.0）
  打包版 4.6.0 真实桌面（Medium、独立 profile、8898 演示库副本）：
    标题 LightDB Studio v4.6.0 - 本地 Demo；初始 chip 范围: 表名；
    执行查询：结果来源 本地 Demo / default、返回 5 行，导出菜单 CSV/JSON/SQL；
    错误态：1146 / SQLSTATE 42S02，来源保留且导出禁用；
    列名搜索：范围切列名，过滤 amount 后仅 demo_orders（匹配 1 张表）；
    Ctrl+K 执行 格式化 SQL 后 settings.json recent_commands=['action.format_sql']，
    重开面板 131 项、“最近”分区含 格式化 SQL；首次运行时捕获加载态 正在执行查询…
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.6.0.exe` | 63,472,148 B | `41086F90C3686964FB956AA856D1932EC8A63A90B16B2DAB51463FBACFF0EFB5` |
| `dist/release/LightDB-Studio-4.6.0-win64.zip` | 88,295,444 B | `5CE7EB7288ABF5CDCADC59E4CCAFA5168A4380E736EF8735732C0E8B3F9F6CA0` |
| `dist/release/lightdb_studio-4.6.0-py3-none-any.whl` | 1,740,884 B | `A6E84AAC058081AA74A50E1DF6AFE2639139F195379867332BD4BFB1AF41CA5A` |

同一 Release 附 `release_manifest.json`（channel=beta、version=4.6.0）与
`SHA256SUMS`；安装包未签名（Authenticode: NotSigned），SmartScreen 可能提示。
`dist/studio/LightDB-Studio/LightDB-Studio.exe` 为 16,611,808 B（SHA256
`7898B59DFEBE3E5E918D92872ED56CF137561CD1A1D6A42A0BC1419EBA923C06`）。

## 真实桌面验收

使用打包版 4.6.0（`dist/studio/LightDB-Studio` 经 Medium 完整性 ISE worker
复制到 `%LOCALAPPDATA%\Temp\LightDB_Studio_460_gui`、独立 profile、8898 演示库
副本）在真实桌面验收：

- 实际窗口标题 `LightDB Studio v4.6.0 - 本地 Demo`，自动连接 8898 演示库成功；
  初始结果区显示 `就绪` 与空态占位，搜索范围 chip 为 `范围: 表名`。
- 执行 `SELECT id, name FROM demo_customers LIMIT 5` 后显示
  `结果来源：本地 Demo / default` 与 `返回 5 行`；首次打包版运行中 UIA 捕获到
  加载态 `正在执行查询…`（最终聚焦复跑未再命中该瞬时状态）；导出按钮打开
  CSV/JSON/SQL 三项菜单。
- 执行 `SELECT id FROM no_such_table` 后显示错误码 1146 / SQLSTATE 42S02，
  结果来源仍为 `本地 Demo / default`，错误态导出按钮禁用。
- 搜索范围切到 `范围: 列名` 并输入 `amount` 后仅保留 `demo_orders`
  （`匹配 1 张表`）；chip 菜单与“更多”菜单项文案正确。
- Ctrl+K 搜索并执行 `格式化 SQL` 后，profile 的 `settings.json` 写入
  `recent_commands: ['action.format_sql']`；重开命令面板共 `131 项`，
  “最近”分区显示 `格式化 SQL`。
- 证据日志：`_analysis_tmp/gui_460_review.txt`（`EXIT=0`）；验收 worker 结束时
  打包版进程已退出（`_analysis_tmp/gui_460_cleanup.txt`，remaining=[]）。
- 截图按窗口裁剪为 1850×1018；导出菜单是独立弹窗、向右超出窗口，因此该图保留
  1920 宽度（右侧约 70px 为背景 WPS 侧栏）；命令面板/列名搜索截图中被系统输入法
  浮条遮挡的状态栏小区域用同一会话干净主窗口截图的对应区域回填，其余未改动。

打包版桌面截图：[主窗口](screenshots/gui_acceptance/v4.6.0_pkg_main.png)、
[查询结果](screenshots/gui_acceptance/v4.6.0_pkg_result_context.png)、
[导出菜单](screenshots/gui_acceptance/v4.6.0_pkg_export_menu.png)、
[列名搜索](screenshots/gui_acceptance/v4.6.0_pkg_scope_columns.png)、
[范围菜单](screenshots/gui_acceptance/v4.6.0_pkg_scope_menu.png)、
[错误态](screenshots/gui_acceptance/v4.6.0_pkg_error_state.png)、
[最近使用](screenshots/gui_acceptance/v4.6.0_pkg_recents.png)。

## 已知边界

- 上下文栏数据库列表按连接缓存；断开重连后可直接复用缓存，但服务端在重连
  间新增/删除的数据库需要连接或对象树刷新才重取；失败闩锁同样在连接/对象树
  刷新后重试。`ObjectTree.add_connection` 仍同步读取数据库名。
- 列名搜索过滤会自动加载数据库子节点；既有行为下状态栏活动库可能随之改变，
  而结果区来源保持执行时的连接/数据库。上下文栏本身已随数据库切换信号同步。
- 加载态是瞬时状态；真实桌面复核未归档有效的加载态截图，加载/空/消息/错误
  状态与导出启用规则由结果区单测与集成测试覆盖。
- 命令面板最近使用在重启后的可视复核只由自动化 `MainWindow` 重启测试覆盖；
  真实桌面复核验证了执行后 `settings.json` 落盘与重新打开面板的“最近”分区。
- 上下文栏的数据库列表为后台线程读取；对象树自身仍按既有路径加载数据库名。
- 安装包仍未签名；代码签名需要外部证书。未签名 beta 的 SmartScreen 提示属预期。
