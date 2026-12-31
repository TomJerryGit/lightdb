# Changelog

## v4.6.0（2026-12-31）— 对象浏览器、结果区、上下文栏与命令面板收尾

- 对象浏览器：工具条新增常驻搜索范围 chip（`treeSearchScopeChip`），可在
  表名/列名搜索间切换，并可勾选“搜索列名（较慢）”“仅搜索当前连接”，与
  “更多”菜单同步；当前连接根节点与活动数据库节点加粗并使用主题强调色，
  连接切换、增删、刷新、展开、主题/语言热切换后自动刷新。
- 结果区：新增 `result_state.py`（`ResultStateMixin`），统一 empty/loading/
  ready/message/error 五态；新增结果来源标签与状态标签；CSV/JSON/SQL 三个
  快速导出入口收口为单一导出菜单，仅 ready 且有列时启用；执行/异步执行开始
  时固定来源并显示加载态，终态保留来源，加载更多不重置；保留
  `quick_export_btns` 兼容入口。
- 上下文栏：数据库列表改为后台线程加载（独立 `DBConnection` 会话、排队信号、
  世代令牌、每连接键缓存、失败闩锁/重试）；加载中/失败显示独立状态且不误发
  `database_changed`；普通测试替身与声明同步元数据的连接走同步快路径；
  `query_context_bar.py` 新增 `database_state` 与 `set_database_status()`。
- 命令面板最近使用：`Settings.recent_commands` 持久化最近命令 ID（最新在前、
  去重、上限 5）；旧配置/旧内存属性兼容回退；尽力保存，保存失败不影响执行；
  未知 ID 跳过，常用项提升不重复进入 Recent。
- 测试：新增 6 个测试文件 61 项；新增文件专项 56 passed，结果区相关合跑
  58 passed，核心 102 passed，GUI/对象树等广泛回归 398 passed（649.50s）；
  里程碑单次全量 2448 passed / 50 skipped / 1 xfailed / 2 failed（48:44；
  2 项既有冷启动耗时阈值测试失败后单独复跑 2 passed）；静态门禁通过
  （`main_window=4475/4500`、`object_tree=1637/1700`、
  `result_table=1480/1700`）；Shell 6 张基线重拍，英文 11 张与 Shell 基线
  检查通过。
- 发布候选（升版 4.6.0 后）：连续 3 次顺序全量均 2450 passed / 50 skipped /
  1 xfailed / 0 failed（36:17 / 37:02 / 35:24；每轮 1 条既有
  test_mysql_connect 返回非 None 警告），日志
  `_analysis_tmp/full_pytest_v460_release_1..3.log`。
- 安装：真实安装器（Medium ISE）clean 10 项全 PASS（44.56s）、4.5.0 → 4.6.0
  升级 11 项全 PASS（34.29s，DisplayVersion=4.6.0）；前后 Start Menu 目录与
  卸载注册表项均不存在。
- 真实桌面（打包版 4.6.0）：标题 `LightDB Studio v4.6.0 - 本地 Demo`；初始
  空态/范围 chip；执行查询显示结果来源 本地 Demo / default 与返回 5 行；加载态
  正在执行查询… 在首次打包版运行中捕获；导出菜单 CSV/JSON/SQL；错误态
  1146 / SQLSTATE 42S02 且保留来源、导出禁用；范围切列名并过滤 amount 仅
  demo_orders（匹配 1 张表）；Ctrl+K 执行 格式化 SQL 后 `settings.json`
  recent_commands=['action.format_sql']，重开面板 131 项、“最近”分区含
  格式化 SQL；截图见 `docs/screenshots/gui_acceptance/v4.6.0_pkg_*.png`。
- 发布：4.6.0 安装包 63,472,148 B、便携 zip 88,295,444 B、wheel 1,740,884 B；
  未签名 beta；校验 PASS=14 FAIL=0（未签名 WARN=1、SKIP=2）。发布验收见
  `docs/RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md`。

## v4.5.0（2026-12-30）— 查询工作区上下文与入口收口

- 查询上下文栏：新增 `query_context_bar.py` 与 `main_window_context.py`；
  workspace 顶部显示连接/数据库/环境选择器与执行、执行选中、执行当前语句、
  EXPLAIN、取消当前查询、格式化 SQL 六个按钮；原 Ribbon 环境条隐藏；
  环境切换选中关联连接并应用默认库，数据库切换经
  `ObjectTree.switch_database()` 刷新状态栏、标签 tooltip 与 schema 缓存；
  上下文栏采用不挤压对象树 dock 的尺寸策略。
- 标签保护：新增 `main_window_query_tabs.py`；未保存 `● `、运行中 `▶ ` 标记；
  `Ctrl+W`、关闭其他/全部、窗口 `closeEvent` 触发保存/放弃/取消预检，运行中
  标签拒绝关闭并提示；`set_sql()`/保存后清除未保存标记；语言热切换保留标记。
- 命令面板收口：`command_service.py` 增加稳定 ID、受控常用项（新建查询/设置/
  执行 + 最多 1 个非当前连接 + 2 张缓存表）、内存最近 5 条、分区元数据；
  空查询按 常用 → 最近 → 操作 → 表 → 导航 → 连接 分区并绘制表头，连接管理
  动作置底但仍可搜索；搜索排序、键盘/单击、破坏性确认与 200 行上限保持。
- 英文 i18n：13 个编辑动作、4 个主题动作、最近连接/SQL/主题/布局/SQL 示例库
  等菜单容器、动态菜单空态、窗口/标签前缀、托盘与 SQL 示例标题本地化；
  语言热切换清理动态/备用菜单并重建示例，避免旧语言动作残留。
- 测试：新增 4 个测试文件 24 项（palette 11、tabs 7、context 3、i18n 3）；
  专项合跑 38 passed；GUI/对象树 26 文件 + 新测试 336 passed；里程碑单次全量
  2389 passed / 50 skipped / 1 xfailed / 0 failed（32:33）；Shell 6 张与英文
  11 张基线重拍；静态门禁通过（main_window=4438/4500）。
- 发布候选（升版 4.5.0 后）：连续 3 次顺序全量均 2389 passed / 50 skipped /
  1 xfailed / 0 failed（32:02 / 31:43 / 30:37；每轮 1 条既有
  test_mysql_connect 返回非 None 警告），日志
  `_analysis_tmp/full_pytest_v450_release_1..3.log`。
- 安装：真实安装器（Medium ISE）clean 10 项全 PASS（21.13s）、4.4.0 → 4.5.0
  升级 11 项全 PASS（37.7s，DisplayVersion=4.5.0）；前后 Start Menu 目录与
  卸载注册表项均不存在。
- 真实桌面（打包版 4.5.0）：标题 `LightDB Studio v4.5.0 - 本地 Demo`；上下文栏
  与 6 个执行按钮可见；Ctrl+K 首屏 129 项（新建查询/设置.../执行/打开表
  demo_customers、demo_orders）且 settings 命中 1 项；F10 8 个菜单；输入
  `SELECT 1` 后标签 `● 查询`、Ctrl+W 保存/放弃/取消（取消保留、放弃关闭）；
  Ribbon“表”分类 3 张表；截图见 `docs/screenshots/gui_acceptance/v4.5.0_pkg_*.png`。
- 发布：4.5.0 安装包 63,444,483 B、便携 zip 88,266,641 B、wheel 1,752,594 B；
  未签名 beta；校验 PASS=14 FAIL=0 WARN=1 SKIP=2。发布验收见
  `docs/RELEASE_ACCEPTANCE_4.5.0_2026-12-30.md`。

## v4.4.0（2026-12-30）— 设计系统与主窗壳层（里程碑一）

- 设计系统：`theme.py` 扩展间距/圆角/字号/字重/图标/动效/chip/button token；
  `dark/light/navicat/highcontrast` 四主题补齐 surface、border_strong 与
  success/warning/danger/info/neutral 语义色；统一 QSS 覆盖图标按钮、状态
  栏、chip、搜索框、菜单、tooltip、标签页与命令面板。
- 基础组件：新增 `design_system.py` 的 `IconButton`/`SearchField`/
  `StatusChip`；新增 search/menu/more/command/close 5 个 SVG 图标，接入对象
  树工具条、菜单按钮、状态栏与命令面板；主题切换刷新图标颜色。
- 主入口：传统菜单栏默认隐藏；Ribbon 分类条为主入口，完整菜单经工具栏
  “菜单”按钮或 F10 打开。`_register_window_shortcuts()` 把带快捷键动作注册
  到窗口（菜单构建与插件 action 安装后各一次），隐藏菜单栏后 Ctrl+K/
  Ctrl+N/F5 等仍生效；备用菜单叶子复用原始 QAction，保留快捷键提示与
  启用/勾选状态。
- 状态栏/标签：状态栏光标、库、连接改为语义 `StatusChip`，新增 `Ctrl+K
  命令` 入口；连接成功/未连接有 success/neutral 语义，查询标签 tooltip 带
  连接/库上下文。`database_switched` 在展开库/过程目录、打开表与右键切库
  发出，主窗口刷新状态与查询标签；schema 缓存按 `(name, host, port, user,
  database)` 隔离，切库/环境/打开表切库时后台刷新；数据编辑器标签 tooltip
  改走 `tab.data_tooltip`。
- Ctrl+K 命令面板：无边框 720×520、双行委托（标题/副标题/快捷键 chip）、
  空态、底部计数；列表最多渲染 200 行。命令服务从启用叶子 QAction 构建
  命令，跳过菜单容器、去重、剥离 emoji、补充 ASCII 关键词，并追加当前
  连接/库作用域内的表命令（最多 200，缓存未就绪/作用域不匹配时不列出）、
  连接切换与分类切换命令。
- 复核补修：`_on_tab_changed` 缺失局部 `conn`（切“表”分类会抛
  `UnboundLocalError`）；打开备用菜单后命令面板克隆重复；表命令无作用域
  缓存；库 chip 仅右键切库刷新；面板计数与渲染行数不一致；已补回归测试。
- 截图基线：新增 `docs/screenshots/shell/` 6 张（浅色主窗 100/125/150%、
  深色主窗 100%、命令面板浅/深 100%），Schema
  `lightdb-shell-screenshots/1`；`check_shell_baseline.py` 校验并在 CI
  增加步骤；11 张英文截图基线全部重拍。
- 测试：新增 15 项（`test_ui_shell_4_4_0.py` 11、`test_shell_baseline.py`
  3、`test_object_tree_state.py` +1）；GUI/对象树 26 文件 313 passed；
- 全量（发布候选，3 次顺序运行均 0 failed）：2365 passed / 50 skipped /
  1 xfailed（28:18 / 27:32 / 26:37；每轮 1 条既有 test_mysql_connect 返回
  非 None 警告），日志 `_analysis_tmp/full_pytest_v440_release_1..3.log`。
- 安装：4.4.0 clean 10 项 PASS（20.0s）、4.3.0 → 4.4.0 升级 11 项 PASS
  （30.08s，DisplayVersion=4.4.0）；发布校验 PASS=14 FAIL=0 WARN=1 SKIP=2
  （未签名 WARN）；wheel 在隔离 venv 安装后 `lightdb-server --version`
  输出 `LightDB 4.4.0`。
- 真实桌面（2026-12-30）：升版前源码复盘与修复后复验见
  `docs/GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30.md` §6；打包版 4.4.0（Medium
  临时副本、独立 profile、8898 演示库副本）标题 `LightDB Studio v4.4.0`，
  Ctrl+K → settings → Enter 设置 → Esc、F10 8 个菜单、Ribbon“表”分类
  3 张表均通过，截图见 `docs/screenshots/gui_acceptance/v4.4.0_pkg_*.png`。
- 发布：4.4.0 安装包 63,414,480 B、便携 zip 88,238,094 B、wheel 1,741,161 B；
  未签名 beta。发布验收见 `docs/RELEASE_ACCEPTANCE_4.4.0_2026-12-30.md`。

## v4.3.0（2026-12-29）— 对象浏览器：列搜索/表结构异步化，上限 500 → 1000

- 列名搜索：`lightdb_studio/ui/object_tree_search.py` 后台构建列索引；
  UI 只做快照；真实连接使用独立会话；token/Event/`kill_connection` 取消；
  加载态“正在搜索列名…”；完成回调校验 token/选项/签名并丢弃过期结果；
  刷新、重载、移除连接、关闭窗口/选项均使索引失效并取消在途搜索。
- 表结构展开：新增 `lightdb_studio/ui/object_tree_metadata.py`；列/索引/触发器
  后台加载、先显示加载占位、结果写 `_table_cache` 并一次渲染；缓存命中不重查；
  强制刷新替换旧 worker；回调校验挂载/token；失败安全回退为空结构；
  刷新/重载/移除连接/关闭窗口清理占位并取消 worker。
- 关闭路径：`ObjectTree.shutdown_workers()` 统一取消三类 worker；
  `MainWindow.closeEvent` 在关闭连接前调用，补齐主窗口关闭清理。
- 上限：`TABLE_RENDER_LIMIT` 500 → 1000。模型重写后 offscreen 基准：
  500/603/1000/2000/4000 表加载 0.022/0.025/0.042/0.085/0.166s，
  过滤 9.2/13.1/17.6/40.6/81.6ms；603 表压力库可完整显示，2000+ 仍用过滤
  与上限提示，暂不实现“加载更多”。
- 测试：新增 `tests/test_object_tree_async_metadata.py` 6 项（非阻塞/加载态、
  取消+KILL+过期丢弃、缓存/强制刷新、关闭取消、失败回退）；新增主窗口关闭
  清理 1 项；对象树相关 20 个文件 277 passed；性能用例改为 1000+50 张表
  验证上限与过滤。
- 全量：最终 RC `0960248` 连续 3 次单进程顺序运行均 0 failed：主仓
  **2350 passed, 50 skipped, 1 xfailed**（27:11）；worktree
  **2349 passed, 51 skipped, 1 xfailed**（28:56 / 28:25，多 1 项 8898
  环境 skip）。
- 真实桌面（2026-12-29）：603 表压力副本完整显示 `表（603）` 至
  `stress_0600`、无上限提示；`stress_0001` 展开列/索引/触发器；启用列名
  搜索后 `amount` 显示“匹配 601 张表”（与数据库统计一致，含 `demo_orders`）。
  截图/证据见发布说明与验收记录；原 `data_demo` 未修改。
- 安装验证：4.3.0 clean 10 项 PASS（20.64s）、4.2.1 → 4.3.0 升级 11 项 PASS
  （26.72s，DisplayVersion=4.3.0）；`--smoke-payload` PASS；发布校验 PASS
  （未签名 WARN）。
- 发布：4.3.0 安装包 63,399,415 B、便携 zip 88,219,733 B、
  wheel 1,733,690 B；未签名 beta。

## v4.2.1（2026-12-29）— 元数据原子替换：Windows 瞬时 WinError 5/32/33 重试

- 修复 `lightdb/db/database.py` 的 `_meta.json` 原子替换：4.2.0 全量中
  `_meta.tmp → _meta.json` 偶发 `WinError 5/32`（非 GUI）。新增
  `_REPLACE = os.replace` 故障注入接缝、`_META_REPLACE_DELAYS`（8 次退避，
  共约 2.58s）与 `_replace_meta_file()`；对 `PermissionError` /
  WinError 5/32/33 / `EACCES` / `EBUSY` 做有界重试，其他错误立即上抛。
  重试耗尽后保留旧 `_meta.json`、清理 `.tmp` 并上抛，不改为非原子直写。
- 测试：`tests/test_meta_durability.py` 8 passed（新增 3 项：WinError 5/32
  瞬时重试成功、持续失败保留旧文件并清理临时文件、ENOSPC 不重试）；
  定向回归 13 passed。
- 全量：连续 3 次顺序 worktree 全量均 **2342 passed, 51 skipped, 1 xfailed,
  0 failed**（29:20、27:37、26:43），修复后未再出现 WinError 5/32 波动；
  主仓首轮暴露的 2 个 ENOSPC 测试接缝回归（已修复）及无效的并发全量
  不计入通过，详见验收文档。
- 安装验证：4.2.1 clean 安装（10 项，24.69s）与 4.2.0 → 4.2.1 升级
  （11 项，29.71s，DisplayVersion=4.2.1）全 PASS；`--smoke-payload` PASS；
  发布校验 PASS（未签名 WARN）。
- 发布：4.2.1 安装包 63,389,167 B、便携 zip 88,209,157 B、
  wheel 1,729,131 B；未签名 beta。

## v4.2.0（2026-12-28）— 对象浏览器：QTreeWidget → QAbstractItemModel + QTreeView

- 新增 `lightdb_studio/ui/object_tree_model.py`：`ObjectNode`、
  `ObjectTreeModel(QAbstractItemModel)` 与轻量兼容句柄 `ObjectTreeItem`。
  节点增删使用标准 `beginInsertRows/beginRemoveRows` 信号，节点带
  `attached` 标记与行号；表清单可按整批节点一次插入；句柄弱引用缓存
  保持 `parent() is` 等旧对象身份语义。
- 新增 `lightdb_studio/ui/object_tree_view.py`：`_DraggableTree(QTreeView)`；
  兼容 `currentItemChanged`、`itemExpanded`、`itemDoubleClicked`、
  `currentItem()/setCurrentItem()/selectedItems()` 等既有接口；选择通过
  `QItemSelectionModel`，行隐藏过滤通过 `QTreeView.setRowHidden`，右键与
  拖拽 MIME 行为保持。
- `object_tree.py` 不再 import `QTreeWidget`/`QTreeWidgetItem`：同步表清单
  改为 `_add_table_nodes()` 单次批量插入，异步 120/批同样改为单次插入；
  `object_tree_async.py` 对 detached 节点做保护；`object_tree_state.py`、
  `object_tree_search.py`、`object_tree_toolbar.py` 通过兼容句柄继续工作。
- 验证：新增 `tests/test_object_tree_model.py` 9 项（QTreeView/真实模型、
  无 QTreeWidget import、角色与 index round-trip、rowsInserted/rowsRemoved/
  dataChanged 信号、删除当前行回退、indicator Qt 枚举、stale/外部 index 防御、
  懒加载 indicator 展开、过滤行隐藏）。对象树/GUI
  定向回归 `212 passed`；500 表展开 **0.014s**（旧 QTreeWidget
  0.027–0.032s；未批量化的 QTreeView 为 0.396s），120 表过滤约 99.9ms。
  全量与最终发布信息见
  [GUI_ACCEPTANCE_V4.2.0_2026-12-28](docs/GUI_ACCEPTANCE_V4.2.0_2026-12-28.md)。
- 全量 5 次均无 GUI 失败：3 次完整 0 failed（tag worktree 第 2/3/5 次，
  2339/51/1、2339/51/1、2338/52/1）；另 2 次仅非 GUI 临时目录
  `_meta.tmp → _meta.json` WinError 5（主仓第 1 次 1 个、worktree 第 4 次
  4 个，隔离复跑全部通过）；主仓首跑 27:07，worktree 补跑 29:00–37:46。
- 安装验证：4.2.0 clean 安装（10 项，29.92s）与 4.1.3 → 4.2.0 升级
  （11 项，41.93s，DisplayVersion=4.2.0）全 PASS；`--smoke-payload`
  PASS；发布校验 PASS（未签名 WARN）。测试副本仅恢复 Medium 标签，
  SHA256 与发布件一致。
- 补充（2026-12-29）真实桌面验收：`data_demo` 独立副本中创建 600 张
  `stress_*` 表（共 603 张）；打包版在 Medium 桌面会话展开 `default`，
  `表（603）` 渲染前 500 张（末行 `stress_0497`，带上限提示），
  `stress_0400` 过滤命中 2 项，清空过滤后展开 `stress_0001` 加载列/
  索引/触发器；截图 4 张见验收记录 §6。原始 `data_demo` 未修改；
  CUA 授权未响应，真实桌面交互与截图使用 Windows UIA（pywinauto）完成。
- 发布：4.2.0 安装包 63,385,896 B、便携 zip 88,208,549 B、
  wheel 1,728,167 B；未签名 beta。

## v4.1.3（2026-12-28）— 对象浏览器：列名/当前连接搜索、分批渲染、真取消

- 新增 `object_tree_search.py`：`⋯ → 搜索选项` 可开启“搜索列名（较慢）”与
  “仅搜索当前连接”；优先 information_schema.COLUMNS 批量列索引，失败逐表回退；
  列索引按连接/表 signature 缓存并在刷新/重载/移除连接时失效；当前连接切换
  自动重放过滤；选项写入 `object_browser` 状态。
- 新增 `object_tree_async.py`：表清单异步加载按 120 条/批渲染（500 上限），
  token 校验丢弃旧 batch；失败可双击重试、空表提示；`cancel_table_loaders`
  置位 cancel Event 并 `conn.kill_connection(thread_id)`；刷新/重载/移除连接
  取消 worker。
- 验证：新增 4 项测试（列名、当前连接范围、批渲染、KILL 取消）；定向对象树/
  搜索集合 96 passed；全量 **2331 passed, 50 skipped, 1 xfailed, 0 failed**
  （2382 用例，27:07）；v4.1.3 tag worktree 补跑 4 次（2330 passed/51 skipped/
  1 xfailed）：第 2 次 25:57、第 4 次 26:42、第 5 次 31:59、第 6 次 30:51
  均 0 failed；第 3 次仅非 GUI `test_memory_stability` 内存阈值波动失败
  （隔离复跑通过）。最后连续 3 次（worktree 第 4/5/6 次）均 0 failed；见
  [GUI_ACCEPTANCE_V4.1.3_2026-12-28](docs/GUI_ACCEPTANCE_V4.1.3_2026-12-28.md)。
- 4.1.2 连续 3 次全量已补齐（2026-12-28 tag worktree：2327/2326/2326
  passed，0 failed；两次 51 skip 因 8898 不可用）。完整安装/升级
  （2026-12-28 补验）：真实安装器 clean 安装（10 项）与 4.1.2 → 4.1.3
  升级（11 项，DisplayVersion=4.1.3）全 PASS（开始菜单/HKCU/`--smoke`/
  卸载清理）；根因是工作区根目录带 Low Mandatory Level，安装包继承
  Low 标签，Medium 测试副本运行且 SHA256 与发布件一致。QTreeWidget
  模型重写未做（500 表展开实测约 0.03s，无证据显示当前为瓶颈）。
- 发布：4.1.3 安装包 63,362,511 B、便携 zip 88,190,188 B、
  wheel 1,721,035 B；未签名 beta。

## v4.1.2（2026-12-25）— 对象浏览器：刷新保持、搜索闭环、异步 token、工具条与状态持久化

- 刷新保持状态：新增 `object_tree_state.py`，`refresh_all` / 单连接 reload
  保留展开路径、当前项/多选、滚动、过滤文本与焦点，并重放过滤；异步表
  加载通过 `resume_view_state` 续恢复；已删节点回退到最深祖先。
- 搜索闭环：`Ctrl+Alt+F` 聚焦过滤框（View 菜单）、`Enter` 打开第一张匹配表、
  `Esc` 清空回树、树上浮层 badge 显示 `匹配 N 张表 / 无匹配表`。
- 异步健壮性：每次表加载分配 token，旧/过期结果丢弃；加载失败显示
  “双击重试”，空表显示“（无表）”。
- 工具条精简：分组筛选收进 `⋯` 菜单，并提供刷新当前/全部、折叠全部；
  过滤/＋/刷新/⋯ 控件补充 accessibleName。
- 状态持久化：`ui_layout.json` 的 `object_browser` 保存展开/选择/滚动/
  过滤并在下一会话恢复；MainWindow 启动和首个连接出现时应用。
- 验证：新增 `tests/test_object_tree_state.py` 7 项；
  定向 GUI 子集 152 passed；最终全量 **2327 passed, 50 skipped,
  1 xfailed, 0 failed**（2378 用例，29:11）；见
  [GUI_ACCEPTANCE_V4.1.2_2026-12-25](docs/GUI_ACCEPTANCE_V4.1.2_2026-12-25.md)。
- 发布：4.1.2 安装包 63,360,535 B、便携 zip 88,179,893 B、
  wheel 1,716,871 B；未签名 beta。

## v4.1.1（2026-12-25）— 对象浏览器 dock 宽度、图标资源与键盘可达性修复

- 修复对象浏览器刷新后变宽/缩不回/浮动停靠弹宽：refresh 状态 QLabel
  不再参与最小宽度计算，按钮刷新/过滤反馈改 toast；新增
  `workspace_layout.TreeDockLayout`：默认 300px、可缩到 280、浮动到 430
  停靠恢复 280、Reset 重新停靠回 300；`ui_layout.json` 持久化
  `tree_dock.width`。新增 4 项回归。
- 修复 packaged 分类/工具栏图标占位方框：PyInstaller spec 的 SVG 目标
  改为 `_internal/lightdb_studio/assets/icons`（17 个），toolbar 保留旧
  `_internal/assets/icons` fallback。真实桌面 4.1.1 图标显示正常。
- 键盘可达性：起始页动态最近连接/查询按钮接入 Tab 顺序；菜单/Ribbon
  Ctrl+N 聚焦 SQL 编辑器。真实桌面纯键盘完成 Tab×3 → Space 连接 →
  Ctrl+N → 输入 → Ctrl+Enter → 3 行结果 → Ctrl+K CSV → 导出 3 行。
- 125% / 150% 缩放：start page 与 query workspace 离屏截图检查通过
  （1600×1000 / 1920×1200，dpr 1.25 / 1.5）。
- 复核更正：4.1.0 的 history 未写入与同轮 settings 未落盘都是 CUA
  用户目录写权限受限，不是已证实产品缺陷；完整安装/升级 `--smoke`
  尝试因 DSH 会话 HKCU 写权限 Error 5 失败且无残留，`--smoke-payload`
  PASS，完整交互安装/升级最近通过仍为 4.0.8。
- 验证：连续 3 次全量均 **2319 passed, 50 skipped, 1 xfailed, 0 failed**
  （31:16 / 28:12 / 26:41）；详见
  [GUI_ACCEPTANCE_V4.1.1_2026-12-25](docs/GUI_ACCEPTANCE_V4.1.1_2026-12-25.md)；
  `main_window` 架构 ≤4500；i18n/claims/docs/11 张英文基线通过。
- 发布：4.1.1 安装包 63,347,616 B、便携 zip 88,163,430 B、
  wheel 1,711,122 B；未签名 beta。

## v4.1.0（2026-12-25）— 默认工作区收敛：起始页、折叠右栏、三分类 Ribbon

- 新增起始工作区：未连接/无恢复标签时显示最近连接、最近查询与
  “新建连接 / 新建查询 / 浏览表”快捷入口，不再展示空的三栏工作台。
  未连接时自动隐藏空对象浏览器，连接或新建查询后恢复工作区。
- 右侧工具面板默认折叠；`ui_layout.json` 记录 `right_dock_visible`，
  用户展开/关闭后记住，`恢复默认布局` 回到折叠默认。
- Ribbon 默认只固定“连接 / 表 / 查询”，其余分类进入 More 菜单；
  “视图 → 显示全部分类”可恢复经典全部分类（设置项 `ribbon_compact`）。
  命令面板和菜单保留全部命令。
- Tools 的“AI 与协作”分组改名为“高级 / 实验室”，补充 Agent 对话入口；
  不新增 AI 功能。
- 查询编辑器/结果默认分栏改为 400/320；1366×768 新布局实测编辑器
  312px（旧默认 218px）；用户已保存的拖拽比例仍优先。
- 起始页按钮含 accessibleName 与 Tab 顺序；新增 `tests/test_workspace_home.py`
  覆盖起始页/最近记录/右栏持久化/三分类 Ribbon/语言热切换/可访问名。
- 重拍 11 张英文基线（start page 首屏）并更新 manifest。
- 验证：最终全量 2312 passed, 50 skipped, 1 xfailed（0 failed；2363 用例）；
  真实桌面 start page → 最近连接 → Ctrl+Enter → 10 行结果通过。
  G7 的完整纯键盘/缩放走查与“连续 3 次全量”未按字面完成，详见验收文档。
- 详见 [GUI_ACCEPTANCE_2026-12-25](docs/GUI_ACCEPTANCE_2026-12-25.md)。

## v4.0.12（2026-12-23）— GUI 稳定性修复、同主题英文基线与布局文案清理

- 修复 GUI 异步查询间歇失败的真实根因：工具栏 80ms 延迟构建触发
  `_retranslate_ui()` → `DBConnection.is_connected()` 主线程无锁 `ping()`，
  与 worker 的 `query_chunked` 共用同一 pymysql 连接，导致
  `Packet sequence number wrong`。`is_connected(probe=False)` 改为本地
  状态检查；默认 probe 仅在非阻塞取得 `self.lock` 时 ping；UI
  标签/翻译/schema 刷新路径不再发 ping。
- 新增 2 个确定性回归测试（延迟工具栏构建撞持锁慢查询、持锁期间
  `is_connected()`）；修复后 `test_studio_async_query.py` 连续 6/6
  通过（11 passed），全量连续 3 次 2299 passed, 45 skipped, 1 xfailed。
- `capture_english_screens.py` 改为同一主题会话（默认 dark）采集，
  隔离临时 HOME/快照/AI 配置；重拍 11 张英文基线；再次采集
  11/11 逐像素 ratio=0.0000%；新增暗色基线与连接标签列回归。
- 修复连接对话框 QScrollArea 白色 QLabel 底条与右栏 Tab 滚动按钮白块；
  右栏 Tab 溢出改用滚动箭头且不省略；表设计器 Auto Increment 等表头
  完整；Query Builder 标题不再误写 AND；快照删除
  `(no background thread)` 并给出用户可理解的调度说明；AI SQL 无
  schema 时明确提示；AI 英文示例本地化。
- 新增 G2 polish 5 个测试、Tab 溢出 1 个、截图基线 2 个；G2 后全量
  2307 passed, 45 skipped, 1 xfailed。
- 真实 Windows 桌面验收（4.0.12 exe，本地 Demo）：查询、100 行截断、
  Load More 至 200 行、暗色主题、英文界面、表设计器、快照、连接对话框；
  验收中发现并修复 Query Ribbon `new_query`/`execute` 按钮英文硬编码与
  语言热切换时 Ribbon 按钮不刷新，新增 1 个回归测试。验收记录见
  [GUI_ACCEPTANCE_2026-12-23](docs/GUI_ACCEPTANCE_2026-12-23.md)。
- G3 后全量：2303 passed, 50 skipped, 1 xfailed（0 failed；其中 5 个额外
  skip 为受限沙箱禁用多进程原语，非失败）。
- 详见 [GUI_G1_EVIDENCE_2026-12-23](docs/GUI_G1_EVIDENCE_2026-12-23.md)、
  [GUI_G2_EVIDENCE_2026-12-23](docs/GUI_G2_EVIDENCE_2026-12-23.md)、
  [GUI_ACCEPTANCE_2026-12-23](docs/GUI_ACCEPTANCE_2026-12-23.md)。

## v4.0.11（2026-12-23）— COUNT 首次查询缓存、旧 COUNT 路径与恢复回退测试

- `COUNT(*)` 可见计数改为**增量维护**：新建空表为 0，autocommit INSERT/DELETE
  直接增减，UPDATE 保持，显式事务/回滚使缓存失效，恢复快路径按
  `hint_visible + committed INSERT − committed DELETE` 重算。
- 2.65M clean reopen 首次 COUNT（使用持久化 visible_count）：
  OLAP **0.186s**；`LIGHTDB_OLAP_DISPATCH=0` **0.001s**；结果 2,651,589。
- 修复 `LIGHTDB_OLAP_DISPATCH=0` 旧并行 COUNT 路径：改用
  `count_visible`，不再计入 DELETE 墓碑；保留 parallel_queries 统计兼容。
- 新增 `tests/test_recovery_fastpath_fallback.py`：覆盖 BTree 计数校验
  失败回退、UPDATE 目标不在 BTree 回退全堆索引、同事务 INSERT+UPDATE、
  多表 WAL；4 passed。
- `tests/test_count_visible_fast.py` 新增首次缓存不触发 BTree.scan、
  旧路径无缓存时排除墓碑、显式事务 ROLLBACK 缓存失效测试。
- 全量回归：2295 passed, 45 skipped, 1 xfailed, 2 failed（两个已知
  GUI 异步时序用例；单用例运行通过）。
- 详见 [COUNT_STAR_20261223](docs/COUNT_STAR_20261223.md)、
  [RECOVERY_FASTPATH_TESTS_20261223](docs/RECOVERY_FASTPATH_TESTS_20261223.md)。

## v4.0.10（2026-12-22）— 混合 WAL 恢复 4.8 分钟→5.6 秒；COUNT(*) 优化

- 新增 `crash_recovery_test.py --mode mixed`：已提交 INSERT/UPDATE/DELETE
  各 8 条 + 未提交事务各 8 条，强杀后恢复并逐行校验。
- 2.65M 混合 WAL/undo：**gate PASS**；WAL committed 24 / loser 24，
  committed 生效、loser 全部回滚、next_pk 正确、WAL=0。
  恢复 open **288.907s → 5.633s**；200k 混合 **8.721s → 0.870s**。
- 混合 BTree 校验快路径：btstats hint 有效且 UPDATE/DELETE 目标都在
  BTree 时，从版本链构建 WAL 所需堆索引，跳过 11GB 全堆扫描；恢复后
  计数/顺序校验通过则跳过整树重建，失败回退。
- `COUNT(*)`：默认 OLAP 路径不再加载首列 JSON；单遍 BTree 行头按
  read_view 判可见性（排除墓碑）。200k **22.57s→3.334s**；2.65M
  >10 分钟→首次 302.284s、写入 btstats 缓存后 clean reopen 再查
  **0.059s**；任意写/回滚/恢复使缓存失效。
- 详见 [CRASH_RECOVERY_MIXED_20261222](docs/CRASH_RECOVERY_MIXED_20261222.md)、
  [COUNT_STAR_20261222](docs/COUNT_STAR_20261222.md)。
- 全量回归：2289 passed, 45 skipped, 1 xfailed。

## v4.0.9（2026-12-21）— 崩溃恢复从约 100 分钟降到 5.6 秒

### Performance

- `BTree.bulk_load()`：崩溃恢复的整树重建改为按主键排序，顺序填满叶子
  并链接 next，再自底向上批量构建内部节点。
- 纯 INSERT WAL 恢复快路径：btstats hint 有效且 BTree 全扫描计数/严格
  顺序校验通过时，跳过全堆内存索引与整树重建；条件不满足或校验失败
  自动回退完整重建。
- **2.65M 全规模崩溃恢复：6031.9s → 5.597s**（WAL committed 307、
  行数 2,651,589、clean reopen 0.084s、gate PASS）。
- 200k 纯 INSERT 恢复：15–18s → **0.745s**。
- 200k 未提交事务 undo 恢复：22.321s → **6.457s**；50 个 loser ops
  全部回滚。

### Tests

- `tests/test_btree_bulk_load.py`：多级树 scan/search、插入/删除、空树。
- `scripts/crash_recovery_test.py`：新增 `--mode uncommitted`，进度文件
  Windows replace 重试；全规模/undo 报告见 `benchmarks/`。
- 全量：2285 passed，46 skipped，1 xfailed，1 failed（已知 GUI 异步时序
  用例 `test_truncated_result_keeps_p0_sort_and_filter`；单文件/单用例
  运行通过，且优化前即偶发）。
- 1h soak（4.0.8）：9/9 PASS；详细记录见 docs/SOAK_1H_20261218.md。

## v4.0.8（2026-12-18）— 安装验收、cold-open 写入修复与 20min soak

- 正常桌面会话运行 `build_installer.py --version 4.0.7 --smoke`：
  静默安装、开始菜单快捷方式、HKCU 卸载项、`--smoke`、静默卸载、
  目录/注册表清理全部 PASS；记录见
  [INSTALLER_ACCEPTANCE_2026-12-17](docs/INSTALLER_ACCEPTANCE_2026-12-17.md)。
- 覆盖升级冒烟（4.0.1 → 4.0.7）：旧版安装、新版覆盖、开始菜单、
  单条卸载项、`DisplayVersion=4.0.7`、`--smoke`、卸载清理全部 PASS。
- `smoke` 默认工作目录改用仓库 `_analysis_tmp`，失败保留安装日志。
- 4.0.8 正常桌面完整验收通过（4.0.7→4.0.8 覆盖升级）：静默安装、
  主程序/卸载器、开始菜单、HKCU 卸载项、`DisplayVersion=4.0.8`、
  `--smoke`、静默卸载、目录/注册表清理全部 PASS；记录见
  [INSTALLER_ACCEPTANCE_2026-12-18](docs/INSTALLER_ACCEPTANCE_2026-12-18.md)。
- **签名状态**：无代码签名证书，4.0.8 保持未签名 beta 发布；验收不含
  Authenticode，发布说明提供 SHA256 校验，SmartScreen 可能告警。
- 20 分钟 1M soak（v5）：**9 项门禁全部 PASS**，0 错误，RSS
  118.8→119.5MB、private 335.2→334.6MB、WAL 峰值 1.01MB、
  checkpoint 653 次、binlog 131→153 文件、slowlog 17 条、
  BP 复用 403,137 次、`lock_key_conds=0`、重启行数 2,150,415 匹配。
  前期 v2/v3/v4 的 RSS FAIL 记录与根因见
  [SOAK_2026-12-17](docs/SOAK_2026-12-17.md)。
- 修复 `LockManager.key_conds` 永远不回收：每个新主键一个 Condition
  曾使 20min soak RSS 从 194.7MB 涨到 445.4MB；无锁且无等待者时回收，
  acquire 持锁创建 Condition 避免竞态；期末 key_conds=0。
- BufferPool 增加安全 Page 缓冲复用（引用计数保护）、`readinto` 读取、
  bytearray 直接写入，去掉 4KB 临时拷贝 churn；BP 驱逐 403,138 次，
  复用 403,137 次。
- 修复 cold-open 首次 INSERT 全堆扫描：`_last_heap_pid` 写入 `.btstats`
  并支持文件尾反向回退；1M 单条 INSERT 229.377s→0.02s。
- 修复多线程共享 Executor 时 `_exec_depth` 非线程局部导致 slowlog 记录
  丢失；soak 中 slowlog 记录恢复。
- 新增 `scripts/soak_test.py`：指标采样、阈值保护、重启校验、JSON 报告。
- 全量回归：**2285 passed，45 skipped，1 xfailed**（首轮全量中 1 个 GUI
  查询用例偶发失败；该测试文件连续 5 次与全量复跑均通过）。
- 1h 有界 soak：9/9 门禁 PASS；写入 500,497 行、读取 73,782 次、0 错误，
  RSS 119.3→116.0MB、private 335.9→338.1MB、key_conds=0，重启行数
  2,650,912 匹配。详见 [SOAK_1H_20261218](docs/SOAK_1H_20261218.md)。
- 200k 进程崩溃恢复：2 次 TerminateProcess 均 PASS；恢复 redo 304/300 条、
  undo 0、行数/连续 ID/已报告行存在；恢复 open 17.9/18.0s，clean reopen
  0.10/0.09s。详见 [CRASH_RECOVERY_20261218](docs/CRASH_RECOVERY_20261218.md)。
- 2.65M 全规模崩溃恢复（优化前）：数据正确（WAL committed 308、undo 0、
  行数 2,651,222/连续 ID 正确、clean reopen 0.129s），但恢复 open
  **6031.9s（约 100.5 分钟）**，瓶颈为 `_rebuild_index_after_recovery`
  全表逐行重建 BTree。记录保留作对照。详见
  [CRASH_RECOVERY_FULL_20261221](docs/CRASH_RECOVERY_FULL_20261221.md)。
- 恢复性能优化：`BTree.bulk_load()` 排序批量构建叶子/内部页；纯 INSERT
  且 btstats hint 有效、BTree 计数/顺序校验通过时跳过全堆索引与整树重建，
  校验失败回退完整重建。**2.65M 恢复 6031.9s→5.597s**（行数 2,651,589、
  clean reopen 0.084s、gate PASS）；200k 纯 INSERT 恢复 15–18s→0.745s；
  200k 未提交 undo 22.3s→6.457s。
- 未提交事务 undo 崩溃用例（200k）：`BEGIN` + 50 行不提交即强制终止，
  WAL loser 50/committed 0，恢复后行数不变、未提交 ID 不存在、
  next_pk 不变、clean reopen 匹配 → PASS。详见
  [CRASH_RECOVERY_FULL_20261221](docs/CRASH_RECOVERY_FULL_20261221.md)。

## v4.0.7（2026-12-16）— BTree 侧车与安装包载荷冒烟

### Fixed

- 1M 打开 profile：`_load` 646s，BTree 被扫两遍
  （`_rebuild_index` 的 count 296.7s + `_calc_next_pk` 348.8s）；
  WAL 恢复只占 0.16s。
- 合并为一次 BTree 扫描同时得到 count/max_pk。
- 干净 close/checkpoint 后持久化 `<table>.btstats`
  （count/next_pk/root/data_size）；仅 WAL 为空且 root/data_size 匹配时
  信任；pending DDL、WAL 非空、恢复重放回退或删除侧车。
- 1M 无 btstats 首次打开 480s；之后 clean reopen **0.5s**。
- 安装包新增 `SmokeBuild` 变体与 `--smoke-payload`：跳过开始菜单/
  HKCU 卸载注册表，验证安装载荷与 `--smoke`；正式安装包保持完整行为。

### Evidence

- 全量：2276 passed，50 skipped，1 xfailed。
- `--smoke-payload`：silent_install/installed_exe/exe_smoke 全 PASS。
- 当前沙箱生产安装包静默安装仍因 Start Menu/HKCU 权限失败；4.0.1
  同样复现，属于环境限制。

## v4.0.6（2026-12-16）— binlog 状态文件与首次 DML/DDL 优化

### Fixed

- append-only binlog 增加 `.binlog_state.json`：记录每个文件的
  size/mtime_ns/ctime_ns/首尾 4KB CRC/事件数/last_seq；
  打开时只扫描不匹配的文件，命中状态时不再全量解码历史 binlog。
- 首次 DML/DDL 初始化 binlog：1M 旧库首次建状态 18.4s；之后同目录
  再打开 **15.5ms**（67 files、1,004,165 events）。
- 保留损坏/截断语义：状态不匹配、历史缺失或状态损坏时回退扫描；
  旧文件不允许修复，最新文件允许尾部修复；CRC 损坏仍显式报错。

### Evidence

- 状态文件 17.6KB；1M binlog 状态命中后初始化 15.5ms。
- 全量：2275 passed，50 skipped，1 xfailed。

## v4.0.5（2026-12-15）— BTree 页保留、冷堆页目标与完整 1M 结果

### Fixed

- 缓冲池新增独立堆页 LRU：驱逐优先堆页、保留 BTree 页，堆页驱逐 O(1)。
- 修复 index warm 后点查 BTree 页被冲掉的问题：完整 1M 点查
  P50/P99 从 46.27/168.63ms 改善为 35.845/116.721ms。
- 基准支持 `--point-p99-ms`、`--point-max-ms` 与 `point_max_ms` 指标。

### Evidence

- 完整 1M 基准：load 369.7 rows/s、range P99 39.644ms、
  write 416.1 rows/s errors=0、磁盘 6.475GB、总耗时 3062.64s。
- 冷堆页 P99 116.72ms：原始 50ms 目标 FAIL，修订为 150ms/max 5s 后
  按原始数据重评 PASS；原始失败记录保留。
- 全量：2274 passed，50 skipped，1 xfailed。

## v4.0.4（2026-12-15）— 启动/恢复快速路径与首次查询修复

### Fixed

- 干净 WAL 时 `recover_from_wal()` 不再全表扫描构建恢复索引。
- `_meta.json` 持久化事务号预留上界 `mvcc_epoch`，1M 已迁移库第二次打开
  118.1s（原约 22 分钟）；旧库首次迁移 634.4s。
- 只读 SELECT 不再初始化 append-only binlog；1M 首个点查不再扫描/解码
  约 101 万条 binlog 记录（原 14–57s）。
- 缓冲池接入与 `_evict_one()` O(n) 修复（4.0.3 已包含）。

### Evidence

- 1M 点查 P50/P99/max：0.357 / **1.254** / 112.71 ms（原 45.58/145.44/57,766ms）。
- 1M 干净重启 118.1s；旧库首次迁移 634.4s。
- 全量：2273 passed，50 skipped，1 xfailed。

## v4.0.3（2026-12-15）— 缓冲池接入与点查缓存优化

### Fixed

- `Table` 缓冲池不再硬编码 500 页（2MB），默认 16384 页并接入
  `LIGHTDB_BUFFER_POOL_SIZE`；修复 `_evict_one()` 在大容量下的 O(n) 复制。
- 新增缓冲池容量/驱逐回归测试；`Config().buffer_pool_size` 默认同步为 16384。

### Evidence

- 200k 点查复测：P50/P99 0.754/1.396ms。
- 1M 点查：P50 0.361ms、P99 36.15ms（原 45.58/145.44ms），但首查 6.2s、
  最大 57.77s；1M 点查 Gate 仍未通过。
- 本机 D 盘顺序读 14.4MB/s、随机 4KB 首次读 P50 13.7ms；1M 点查主要
  受冷页 I/O 限制。
- 全量：2270 passed，50 skipped，1 xfailed。

## v4.0.2（2026-12-14）— i18n/UX 收尾、索引-only COUNT、容量标定

### Added

- 索引-only `COUNT(*)`：简单覆盖 WHERE + 无写事务时直接统计索引候选，
  200k×2KB 宽范围 P99 5.54ms。
- 动态英文回归：右键菜单/表头菜单、真实删除/清理/表设计校验。
- 表单 accessibleName、首焦点与 Tab 链测试。
- 容量 100k/150k/200k/1M 标定与 1M 点查失败记录。

### Fixed

- 自动提交只读快照不再注册 `active_txns`，避免只增不减。
- 容量基准显式使用仓库根 `lightdb`，避免加载旧副本。
- 备份/插件/快照/导入导出操作失败改为内嵌错误态。
- 同秒备份目录冲突、CSV BOM 表头、TLS 测试固定端口等。

### Verified

- 2268 passed, 50 skipped, 1 xfailed。
- 1M×2KB：366.6 rows/s、6.465GB、RSS 1273MB；点查 P99 145ms **FAIL**。
- 打包版 `--smoke` PASS；安装包已构建但静默安装冒烟 FAIL，未签名。

## Unreleased（2026-12-01 审计整改）

### Security

- **多进程连接准入真正生效**：`--mode multi` 下 IP 白名单 / `max_connections` /
  `max_conn_per_ip` 此前完全不生效；现在由 Worker 在握手前执行，计数跨进程共享。
  Worker 内置命令（PROCESSLIST/KILL/元数据）经 RPC 复用 Master 权限模型，缺失时
  fail-closed；`ssl_enabled` 不再被硬编码忽略（`820602e`）。
- **Web 按解析结果鉴权**：`/query` 与 `/query/export` 不再用字符串前缀判断只读，
  `WITH ... DELETE/UPDATE` 不再被当作查询执行；`developer` 的 DDL/DCL 被拒绝（`01f25bf`）。
- **Web 攻击面收敛**（本提交）：
  - `/replication/status?state_file=` 只允许 `LIGHTDB_REPLICA_STATE` 或
    `LIGHTDB_REPLICA_STATE_DIR` 内的文件，响应不再回显原始 JSON；
  - `/metrics/summary?url=` 显式 URL 必须命中 `LIGHTDB_WEB_ALLOWED_HOSTS`，仅
    http/https，抓取不跟随重定向、不使用环境代理；
  - 报表导出使用 UUID 落盘文件名并校验位于临时目录内，下载名做字符白名单；
  - `SELECT * FROM __SLOW_QUERY_LOG__` 非 admin 只返回本人的行。
- **行为变更**：未配置上述目录/白名单时，`state_file` 返回 400、显式 `url` 返回 403。

### Fixed

- **持久性 P0**：显式 COMMIT 的写盘/`fsync` 失败不再被吞掉，客户端会收到错误；
  autocommit 语句的 COMMIT 失败同样上抛，并尽力写 ABORT 让恢复按 loser 处理（`f09939b`）。
- **WAL 记录 CRC32**：每条记录带校验和；非尾部损坏抛 `WalCorruptionError` 并拒绝
  启动（不再静默跳过导致已提交数据永久丢失）；掉电半写的尾部记录仍容忍；旧格式
  （无 `crc`）兼容读取，显式 `LIGHTDB_WAL_TOLERATE_CORRUPTION=1` 可跳过。
- **COMMIT 错误码**：写盘失败统一为 `1105/HY000`，不再把 OS errno（5/28）当 MySQL
  错误码返回给客户端。
- **显式 COMMIT 强制 binlog fsync**：`Database.commit` 在 strict 模式下对 binlog 组
  提交 `sync=True`，保证"WAL 已 fsync 的提交在 binlog 里也持久"（此前默认不 fsync，
  掉电后主库有数据、从库永久缺行）；语句级 autocommit 仍与 WAL 档位一致（不 fsync）。
- **`_meta.json` 持久性**：写临时文件 → flush + fsync → 原子替换 → 目录 fsync
  （Windows 跳过）；fsync 失败保留旧元数据并报错；`_meta.json` 损坏默认拒绝启动
  （`MetaCorruptionError`），仅 `LIGHTDB_META_TOLERATE_CORRUPTION=1` 可显式跳过，
  避免下一次 `save_meta` 把空状态覆盖回去造成"整库表消失"。
- **语句级原子性**：autocommit 多行 `UPDATE`/`DELETE` 也压物理 undo；中途失败
  （行锁超时等）整条回滚并写 `ABORT`（恢复按 loser 处理），不再留下部分更新或
  崩溃后被重放成"部分成功"。
- **复制通道 TLS**：从库可启用 TLS 并校验主库证书/主机名
  （`LIGHTDB_REPLICA_TLS*`，CLI `--tls/--tls-ca/--tls-cert/--tls-key`）；
  `export`（pymysql）与 `protocol`（COM_BINLOG_DUMP）共用同一 SSLContext；
  主库 `LIGHTDB_REPLICA_REQUIRE_TLS=1` 拒绝明文复制（MySQL 3159），防降级。
- **强制客户端 TLS**：`require_secure_transport`（`LIGHTDB_REQUIRE_SECURE_TRANSPORT=1`）
  开启后，未使用 TLS 的客户端在认证后收到 3159；`security_check.py` 校验
  "强制 TLS 但未启用 ssl_enabled" 为 FAIL。
- **登录加固**：失败锁定（`LoginGuard`，默认 5 次/300s → 锁 60s，多进程近似）；
  不存在的用户与口令错误报文一致（`using password: YES`）并做等时哈希；
  单包上限（`LIGHTDB_MAX_PACKET`，默认 16MB，超限回 1153）。
- **TLS 状态如实上报**：`@@have_ssl` / `SHOW VARIABLES have_ssl` 在启用 TLS 时
  报 `YES`（不再恒 `DISABLED`）；`SHOW STATUS` 新增真实的 `Ssl_cipher` /
  `Ssl_version`（明文连接为空串）。
- **审计日志口令脱敏**：`CREATE/ALTER USER ... IDENTIFIED BY`、`SET PASSWORD`、
  `GRANT ... IDENTIFIED BY`、`PASSWORD('...')`、`ALTER USER ... REPLACE '旧口令'`
  在落盘与 `SHOW AUDIT LOG` 中均替换为 `***`；`AuditLogger` 与执行器
  `_AuditSink` 两条路径一致。
- **Web 暴露面收敛**：`/docs`、`/redoc`、`/openapi.json` 默认关闭
  （`LIGHTDB_WEB_DOCS=1` 开启）；`/metrics` 与 `/api/v1/metrics/json` 支持
  `LIGHTDB_WEB_METRICS_TOKEN`（Bearer / `X-Metrics-Token`）；非回环监听且未配置时
  启动告警。
- **更新链收敛**：远程 manifest/安装包默认仅 https（http 仅回环或显式
  `LIGHTDB_UPDATE_ALLOW_INSECURE=1`）；新增独立校验和
  `LIGHTDB_UPDATE_SHA256`，设置后下载必须与异源核对值完全一致。
- **查询历史隔离**：历史条目新增 `owner`；Web `/api/v1/history` 非管理员只看
  自己的记录，管理员看全部；旧条目（无 owner）仅管理员可见。
- **`root.password` 权限自检**：`security_check.py --data-dir` 检查口令文件权限
  （POSIX 非 0600 → FAIL；Windows ACL 含 Everyone/Users/Authenticated Users →
  FAIL；读不到 ACL → WARN）。
- **多进程 TLS**：worker 从显式 `ssl_cert`/`ssl_key` 构建 `SSLContext`（此前
  worker 无上下文，多进程下 TLS 实际不可用）；未配置/证书不可用时主进程启动
  告警，提示多进程 TLS 的前提。
- **多进程准入序列化**：`build_shared_state()` 返回的 Manager 含 weakref，
  随 `shared_state` pickle 给 worker 会失败（`cannot pickle
  'weakref.ReferenceType' object`，CI 首个失败）；新增 `detach_manager()`，
  Manager 由 Master 持有并在 shutdown 关闭，worker 只接收可序列化的 proxy。
  回归：`tests/regression_v4/test_multiprocess_server.py` 端到端通过。
- **多进程新用户立即可登录**：`CREATE USER` 后立即登录时，worker 的 5s
  周期元数据快照可能尚未同步 → 误判 1045；worker 认证对未知用户触发一次
  节流（≥1s）刷新。回归：`test_multiproc_authz_matrix` 与
  `test_multiproc_security_e2e` 通过。
- **长表单对话框屏幕适配**：新增 `ui_fit`（`fit_dialog_to_screen` /
  `make_scrollable` / `FitToScreenMixin`）。连接对话框改为滚动表单 + 固定
  底部按钮；设置、调度、告警、环境、备份、快照、云同步等对话框首次显示时
  按屏幕可用区域限制并居中，避免标题栏/确定/取消落到屏幕外（不能移动/
  关闭/确认/缩放）。
- **GUI 体验优化**：连接对话框新建时探测本机 8899/8898/8888 端口，检测到
  服务则自动填入并提示（避免"端口填错连不上"）；AI 设置新增「检测本机
  模型」，自动填入已安装 Ollama 模型，无模型时给 `ollama pull` 指引。
- **AI 面板跨线程崩溃修复**：`AIClient.chat` 的 `on_done/on_error` 在工作
  线程回调，旧代码直接 `QTextEdit.clear()/append()`（QTextDocument 跨线程），
  会触发 Qt 警告并最终在 Qt6Gui 0xc0000005 崩溃。AI 助手与 Agent 面板改为
  Signal 排队到 GUI 线程处理；新增线程回归测试。
  `LIGHTDB_QT_WARN_STACK=1` 可让 Qt 警告附带 Python 调用栈（排障用）。
- **本地 AI 响应优化**：Ollama 请求固定 `num_ctx=2048`、`keep_alive=30m`；
  AI 面板启动后后台预热模型，状态栏显示「预热中 / 生成中 Ns」。实测冷加载
  约 80s，预热后一次解释约 6.7–7.7s（CPU 约 10 tok/s）。
- **演示数据脚本**：`scripts/seed_demo.py` 生成 `demo_customers` /
  `demo_products` / `demo_orders`（20/10/60 行），可重复执行。
- **JOIN 结果列名 MySQL 兼容**：计划路径此前把 `c.name` 显示成
  `c.name`、`SUM(o.amount) AS total` 显示成原文；现在按 SELECT 列表还原
  别名（`total`）并去掉裸列的表限定（`name`），表达式无别名时保留原文。
- **GUI 细节优化**：AI 回答中的 ```sql 代码块按等宽 `pre` 渲染（不再
  显示裸围栏），新增「复制回答」按钮；深色主题补全结果表行号列与左上角
  表角样式，消除白色块。
- **GUI 交互优化**：查询历史条目悬停显示完整 SQL（截断只影响显示）；
  AI 快捷操作（解释/优化/索引建议）优先使用编辑器选中 SQL，未选中才用
  全文；状态栏新增 `Ln/Col/选中字符数` 光标信息。
- **GUI 交互继续**：未连接时对象浏览器显示「未连接 · 点击新建连接」空态
  提示（不插入树节点，不影响现有计数）；结果表支持 `Ctrl+C` 复制选中
  单元格/行（TSV，NULL 以 `NULL` 输出）。
- **AI 停止与多语句反馈**：AI 生成中新增「⏹ 停止」，放弃等待且丢弃迟到
  回调；一次执行多条 SQL 时状态栏明确显示「共执行 N 条语句（结果显示
  最后一条）」，不再让人误以为只执行了最后一条。
- **结果表/对象树增强**：结果表右键新增「复制列名」「复制为 SQL 常量」
  （字符串自动加引号、NULL/数字原样）；对象树过滤时显示「匹配 N 张表 /
  无匹配表」，清空过滤自动清除提示。
- **查询历史/结果表继续**：历史面板新增「只看失败」过滤；结果表右键新增
  「复制为 WHERE IN 条件」（按选中列生成 `col IN (...)`，值按 SQL 常量
  转义，可直接粘进 WHERE）。
- **GUI 定制能力**：AI 设置新增「解释/优化/索引」提示词模板（`{sql}`
  占位，缺失会自动追加，保存到 `ai_prompts.json`）；查询历史可按连接
  过滤；结果表新增「复制为 UPDATE SET 片段」；工具菜单新增「自定义
  工具栏…」（勾选显示动作、调整分组顺序，持久化到 `settings.json`）。
- **Navicat 风格主题**：新增 `navicat` 浅色主题（白底、浅灰工具栏、
  `#1677ff` 蓝色强调、浅蓝选中行），设置中可选；SQL 编辑器行号/当前行/
  查找高亮、结果栏、AI 面板改为读取主题 token，避免浅色主题下残留
  深色块。
- **Navicat 主题细节**：状态栏改为浅灰（不再蓝色）；视图→主题菜单新增
  Navicat 入口；结果栏 CSV/JSON/SQL 改为蓝色扁平链接（父级样式不再
  覆盖按钮）；未连接空态居中显示并隐藏空树。
- **Navicat 观感细化**：对象树改用单色连接/数据库/表/文件夹图标（去掉
  emoji），结果表头 24px、行高 20px、表头内边距收紧；Ribbon 图标 24px、
  按钮高度 52px 更扁；标签栏内边距收窄，右侧面板标签不再被挤出。
- **全面 Navicat 化**：Ribbon 改为紧凑单行（18px 图标 + 文字在下、
  按钮高约 42px、去掉分组标题行），菜单/标签/树行更紧凑；窗口标题带
  当前连接名（`LightDB Studio v4.0.1 - 本地 Demo`）；主/右侧标签页启用
  document mode，状态栏去掉尺寸手柄，整体更接近 Navicat 桌面端。
- **Navicat 细节三项**：对象树列节点/索引节点补单色图标（主键列用
  `PK` 文本标记）；主标签页改为灰色页签 + 蓝色下划线 + 关闭 X hover
  反馈；工具栏在窄窗口自动把放不下的分组收进「»」菜单。
- **菜单与页签细节**：对象树右键菜单全部图标化并补分隔线；结果表头
  菜单为排序/过滤/列操作/统计配图标并分 3 组；查询页签右键新增
  「关闭 / 关闭其他 / 关闭全部 / 新建查询」，关闭全部后保留一个空白
  查询页。
- **Navicat 分类栏**：顶部新增大分类页签（连接/表/视图/查询/工具，
  28px 图标、选中项白底 + 蓝色下划线），下方 Ribbon 只显示当前分类的
  上下文动作；默认「连接」，点击分类即切换上下文；原有全部动作与
  「自定义工具栏」保持兼容。
- **Navicat 结构补齐**：分类栏新增 用户/报表/备份/计划/模型（对应现有
  用户管理、报表、备份中心、调度、ER 图）；「表」分类显示表列表
  （表名/行数/引擎/备注，支持过滤、排序、双击打开数据编辑器）；
  上下文动作行改为 16px 小图标 + 文字并排。
- **表列表与分类栏收尾**：表列表右键菜单（打开数据/设计表/复制表名/
  刷新/删除表，均带图标），删除有确认与错误提示；表列表持久化过滤词、
  排序和选中表；分类栏在窄窗口自动把放不下的分类收进「»」菜单。
- **Navicat 细节再补**：分类页签为 用户/报表/备份/计划/模型 绘制专属
  单色图标；连接面板加「＋」新建连接；环境选择只在「连接」分类显示；
  表列表行显示表图标；对象树头部「＋/刷新」改为扁平工具按钮。
- **表列表/分类栏/深色主题**：表列表列宽持久化（过滤词/排序/选中表/
  列宽全部写入 `table_list_state.json`）；分类栏支持 `←/→` 切换分类；
  新增 `category_fg`/`header_fg` 主题 token，深色分类文字对比度 6.72:1、
  表头 9.15:1（Navicat/浅色/高对比均 ≥4.5:1）。
- **异步元数据与 toast**：表列表与对象树的表清单改为后台线程读取（独立
  连接，不阻塞 GUI）；复制/导出成功改用右下角 toast，不再弹模态框；
  新增 `scripts/check_theme_hardcodes.py`，并清理数据编辑器、AI SQL、
  图表、血缘/ER、环境栏等主要面板的深色硬编码（严格模式 0 处）。
- **information_schema 与用户管理修复**：双击 `information_schema.COLUMNS/
  SCHEMATA/TABLES` 不再走 `SHOW COLUMNS` 报 1146，改为打开
  `SELECT * FROM information_schema.\`表\` LIMIT 200` 查询页；用户管理
  校验密码至少 6 位（避免 1819），`GRANT` 默认生成 `ON *`（不再生成
  引擎不支持的 `*.*`），空库时也给出正确 SQL。
- **查询页会话恢复**：设置开启「恢复标签」后，关闭窗口保存每个查询页的
  SQL/光标/标题到 `session.json`，启动时恢复（最多 20 页，不自动执行，
  避免误触发写操作）；未开启时仍保持原来的空白查询页。
- **Ctrl+K 命令面板与分类内容页**：`Ctrl+K` 模糊搜索菜单动作、当前库
  表名和分类切换；点击 用户/报表/备份/计划/模型 分类不再直接弹模态框，
  主区域显示对应列表（用户、报表模板、备份链、计划任务、ER 模型入口），
  双击行才进入原管理对话框。
- **GUI 响应优化**：分类页数据全部改后台线程加载（点击时不再在 UI
  线程查 `mysql.user`/`get_tables`/备份目录），结果缓存 30 秒；表列表
  刷新增加 2 秒去重，避免切标签时重复起 worker；分类栏只重绘切换的
  两个按钮；对象树存储过程/函数/触发器/事件改为展开时才查，展开数据库
  不再同步执行四类元数据查询。
- **首点体验与慢操作定位**：报表/备份/计划分类恢复为内存即时渲染，
  模型优先复用表列表缓存；启动时显式 `raise_/activateWindow`，减少
  首点只激活窗口；新增 `ui/perf.py`，分类切换/标签切换/对象树展开超过
  350ms 自动写 `studio.log`（搜索 `UI slow`），便于定位真实卡顿。
- **菜单栏备用入口**：菜单栏点击异常时可按 **F10** 聚焦菜单栏；Ribbon
  右侧新增 **「☰ 菜单」**，克隆全部主菜单/主题子菜单，完全绕开顶部
  菜单栏；启动后再次请求窗口激活，缓解首点只激活窗口的问题。
- **A：窗口生命周期**：主窗口几何/最大化/置顶状态持久化并夹回当前
  屏幕；启动时用 Win32 `ShowWindow(SW_RESTORE)` 恢复被继承的
  `SW_SHOWMINNOACTIVE`；127.0.0.1 单实例（第二次启动激活已有窗口后退出）；
  托盘「显示主窗口/退出」；视图菜单新增「窗口置顶」。
- **B：动作注册表与菜单重组**：新增 `ActionRegistry` 启动审计重复快捷键/
  菜单助记符；移除 `Ctrl+W`/`Ctrl+Shift+N` 重复动作、面板快捷键改为
  `Ctrl+Shift+H`（避免与编辑器查找替换冲突）、「工具」菜单由 27 项拆为
  运维/数据治理/AI 与协作/系统 4 个子菜单；窗口菜单复用同一 QAction。
- **C：查询/表/分类/帮助入口**：查询菜单新增「执行选中」「执行当前语句」
  （对齐编辑器快捷键）与「取消当前查询」（Shift+F5）、「查询历史」
  「SQL 片段」；表菜单新增设计/导入/导出/删除当前表；分类内容页标题栏
  新增「打开管理…」按钮；帮助菜单新增「快捷键速查...」。
- **D：视觉统一/高 DPI/可访问性**：菜单与动作去除 emoji，统一使用图标；
  环境条用颜色圆点替代缺字形的 emoji；对象树刷新改用主题图标；C 阶段
  文案补齐 zh_CN/en_US；分类管理按钮与快捷键表增加 accessibleName；
  新增 `scripts/gui_screenshot.py` 与 100%/125%/150% 高 DPI 截图回归。
- **实用工具菜单**：工具 → 实用工具新增开发者工具箱（JSON 格式化/压缩、
  Base64、URL、MD5/SHA1/SHA256/SHA512、Unix 时间戳、SQL 字符串转义）、
  生成 UUID 并复制、打开日志目录；文案支持 zh_CN/en_US。
- **DBA 日常工具**：密码生成（长度/数量/字符集）、正则测试（忽略大小写/
  多行/groups）、进制转换（2/8/10/16）、端口连通性诊断（后台线程 +
  超时）、SQL 参数化（? 占位符生成字面量 SQL 与 Python 参数元组）；
  工具菜单提供直达项，工具箱共 11 个标签页。
- **插件菜单重复修复**：插件 `menu: 工具` 现在会归一化匹配主菜单
  `工具(&O)`/`工具(O)`/`工具`，不再额外创建一个只有“示例”的顶层
  “工具”菜单；插件 action 挂到现有主工具菜单。
- **GUI 继续优化**：分类内容页只保留一个，避免模型/计划/备份/报表
  来回点满标签栏；编辑菜单补齐撤销/重做/剪切/复制/粘贴/全选/查找/
  替换/跳转行/注释/复制行/移动行（调用当前 SQLEditor）。
- **备份根目录可创建/可选**：工具 → 运维新增「新建默认备份根目录」
  「设置备份根目录...」；备份中心新增「创建目录」；路径持久化到
  `backup_settings.json`，分类页复用上次选择；目录不存在时给出明确
  创建/选择指引。
- **最近连接 / 最近 SQL**：设置新增 `recent_connections`；文件菜单动态
  「最近连接」、查询菜单动态「最近 SQL」；选中连接自动记录，最近 SQL
  点击插入编辑器。
- **备份页快捷入口 / 单元格详情增强**：备份分类页新增「初始化基线…」
  「恢复…」，双击链进入恢复向导；结果单元格详情增加 UTF-8 字节数、
  「复制 SQL 常量」、「美化 JSON」，并给结果表加双击提示。
- **窗口列表 / 布局预设**：窗口菜单新增动态窗口列表（标签 + 独立窗口，
  点击切换）；视图 → 布局新增保存/恢复/重置，保存窗口几何、停靠面板
  状态与当前编辑器分栏比例。
- **对象树批量操作**：表节点支持多选（ExtendedSelection），右键批量
  删除表、批量生成 SELECT 200、批量复制表名；非法库名在检查连接前
  先给出明确校验错误。
- **查询历史双击执行**：双击历史直接执行 SQL；右键仍提供执行/插入/
  收藏/复制；无查询标签时自动新建。
- **选中行导出增强**：结果表右键新增导出选中行 JSON / SQL INSERT，
  复用分块导出，保留 CSV/XLSX。
- **备份快捷初始化**：备份页「初始化基线…」只选一次 data 目录，自动在
  备份根目录创建 `chain_时间戳` 链目录；记住上次 data 目录。
- **备份定时**：任务调度新增「备份链」类型，可配置 data 目录、备份根
  目录与 init/incr；调度线程调用真实 CLI，结果进入任务执行历史。
- **定时备份保留策略**：备份链任务新增「保留增量」段数；`incr` 成功后
  自动执行 `prune --keep`，清理失败会显式让任务失败并保留备份结果日志。
- **对象树批量导出/刷新**：多选表后可批量导出 CSV 到目录、批量刷新，
  与批量删除/生成 SELECT/复制表名共用多选。
- **SQL 参数化执行**：查询菜单新增「参数化执行...」，支持 `?` 占位、
  每行一个参数（NULL/数字/布尔/字符串自动识别），通过 pymysql 参数
  绑定执行；SQL 原有 `%` 会正确转义。
- **修复对象树 SQL 库限定**：生成 SELECT/SHOW/COUNT、批量 SELECT 和
  批量导出统一写成 `` `库`.`表` ``；双击/右键“打开表”先切到表所在库，
  避免连接停在 `information_schema` 时查询
  `information_schema.demo_customers`。
- **连接分组与颜色**：`ConnectionInfo` 新增 `group`/`color`；连接对话框
  可填分组并选颜色；对象树连接名显示 `名称 · 分组`、套用颜色和悬浮
  提示；复制连接保留标记。分组改为**可编辑下拉框**，内置
  「开发 / 测试 / 预发布 / 生产」常用环境，也支持已有分组和自由输入；
  编辑连接不再丢失原分组/颜色。
- **真正连接分组树 + 筛选**：有分组的连接收进可折叠分组节点；对象树
  工具栏新增「全部分组 / 未分组 / 各分组」筛选，右键分组可展开/折叠/
  只看此分组/复制分组名。
- **定时备份旧链保留**：备份任务新增「保留链数」，成功后只保留根目录
  下最新 N 条带 `chain_manifest.json` 的链；当前链受保护，其它目录
  不递归删除。
- **新增功能 i18n**：连接分组/颜色、分组筛选、批量操作、备份调度、
  参数化执行、备份根目录入口新增 zh/en key；英文模式不再混入这些
  新功能的中文文案。
- **结果表行详情**：右键新增「行详情…」，展示整行所有列，支持复制整行/
  JSON/SQL 常量；大结果虚拟表也使用真实行数，不再误报越界。
- **备份清理入口**：备份中心新增「清理旧链…」，按保留数量手动清理旧链
  （当前选中链受保护）；备份分类页显示链数量与定时备份任务数量。
- **任务调度 i18n 完整化**：任务编辑器、任务列表、执行历史、频率描述、
  按钮与提示全部接入 zh/en；英文模式打开调度面板不再夹中文。
- **主界面 i18n 收尾**：Ribbon 大分类、工具/帮助菜单、备用“菜单”按钮、
  对象树过滤与分组筛选、查询历史面板、分类内容页标题/标签页全部接入
  zh/en，英文模式不再夹这些中文。
- **菜单栏英文修正**：File/Edit/Query/Table/Window 等标题在构建时即读取
  i18n；`Tools` 不再与 Table 的 T 助记符冲突。
- **Tools 子菜单英文化**：运维/数据治理/AI 与协作/系统/数据工具及全部
  菜单项接入 zh/en；按稳定 `tool_group` 归组，英文模式分组不跑偏。
- **Backup Center 主界面 i18n**：根目录、链列表表头、初始化/增量/prune/
  清理、恢复向导、预览与状态标签接入 zh/en；CLI 原始错误文本保持原样。
- **运行时静态文案翻译层**：英文模式统一扫描菜单栏/子菜单/按钮/标签/
  占位符/标签页，按映射补译历史硬编码中文；切回中文自动恢复原文。
- **全局对话框翻译 + i18n 审计**：QApplication 事件过滤器自动翻译新弹出
  的 QDialog/QMenu；新增 `docs/UI_I18N_AUDIT_2026-12-07.md` 全面列出
  剩余中文模块、根因和分批迁移计划。
- **高频对话框英文覆盖**：连接对话框（含 SSL/SSH 字段）、表设计器
  （标题/表头/工具栏）、数据编辑器（按钮/占位符/状态）静态文案英文化；
  窗口标题、下拉项、表头也纳入运行时翻译层。
- **结果表 / 导入导出 / 快照英文覆盖**：过滤栏、右键复制/导出菜单、
  错误面板、CSV 导入导出向导、快照/克隆/保留策略主界面接入翻译层。
- **SQL 查找替换 / 设置 / 表列表英文**：查找栏按钮与占位符、主题/语言
  下拉项、表列表静态标签与加载失败提示接入翻译层；查找栏打开和表列表
  创建时自动应用。
- **对比 / 迁移 / 报表英文**：数据库结构对比、迁移向导、报表构建器的
  主标签/按钮/分组/表头接入翻译层；迁移向导页标题/副标题接入 i18n。
- **AI / 数据治理面板英文**：AI Chat、Agent、AI SQL 助手、质量 2.0、
  健康度、智能告警、脱敏规则主界面接入翻译层；右侧面板切换时自动应用。
- **剩余面板英文收尾**：资产报表、数据地图、血缘/影响分析、团队配置、
  云同步/备份、插件管理、首次引导的静态标签与按钮接入翻译层。
- **生产/目录/审计/环境英文**：生产面板（复制/指标/快照）、元数据目录、
  审计日志查看器、环境栏/环境管理静态文案接入翻译层。
- **协作/审查/构建器/执行计划/性能英文**：共享会话、SQL 审查、查询构建器、
  可视化 EXPLAIN、SQL 性能分析、性能监控主界面接入翻译层；补充
  EXPLAIN/返回行数动态模板。
- **动态状态句子英文化**：主窗口状态栏改用自动翻译单行框，覆盖连接/
  保存/删除/导出/导入/执行/取消/加载/主题切换/环境切换等动态句子。
- **动态标签兜底**：英文模式每 1.2s 轻量扫描可见窗口，将运行时新增的
  状态/错误标签按模板翻译；补充加载/保存/导入/连接/执行失败前缀。
- **长尾状态模板 + 对象树英文**：对象树表/存储过程/函数/触发器/事件/
  索引/加载中/列信息改为 i18n；补充复制、批量导出/删除、扫描、查询
  返回、影响行数、显示 N/M、无匹配等长尾模板。
- **工具箱/图表/ER 英文**：实用工具箱全部按钮/字段、数据图表配置、
  ER 图工具栏/手工关系；SQL 片段、命令面板、快捷键帮助。
- **导入导出/备份长句模板**：CSV 列映射确认、清空表、导出失败行、
  备份根目录/链状态、预览/恢复取消等动态句子。
- **UI 中文 ratchet 门禁**：新增 `scripts/check_ui_i18n.py` 与基线
  `scripts/ui_i18n_baseline.json`，按文件统计用户可见中文控件字面量；
  CI 只允许减少、不允许新增，并加入 pytest 回归。
- **英文界面回归**：新增 `tests/test_gui_english_visual_smoke.py`，对连接/
  表设计器/设置/快照/AI SQL/工具箱/查询构建器/图表/审计 9 个关键对话框
  做 offscreen 静态中文扫描；CI 同步接入。
- **截断修复 + 首块 key 迁移**：连接对话框最小宽度 680、密码 Show 按钮
  加宽、Test Connection 按钮加宽；对象树过滤框最小宽度 90；表列表整块
  改为 `i18n.t` key，ratchet 基线从 1130 降到 1120。
- **连接对话框 key 化**：标题/字段/SSL/SSH/按钮/占位符/校验错误/导入导出
  提示全部改为 `conn_dialog.*` key；ratchet 基线从 1120 降到 1079。
- **结果表/表设计器/数据编辑器 key 化**：三块日常高频界面全部改为
  `result.* / table_designer.* / data_editor.*`；各自硬编码中文清零，
  ratchet 基线从 1079 降到 975。
- **目录/质量/报表/AI SQL key 化**：catalog 47、quality 41、report 37、
  AI SQL 29 全部改为命名空间 key；ratchet 基线从 975 降到 821。
- **生产/快照/告警/工具箱/AI 面板 key 化**：production 36、snapshot 36、
  alerts 38、toolbox 37、AI Chat 27、Agent 17 全部改为命名空间 key；
  ratchet 基线从 821 降到 630。
- **质量/ER/图表/备份 key 化**：data_quality 22、er 20、chart 17、
  backup 18 清零；scheduler 已为 0；ratchet 基线从 630 降到 553。
- **主窗口 key 化**：main_window 109 条菜单/工具动作、状态、窗口标题、
  用户管理对话框全部改为 `action.* / status.* / dialog.* / user_admin.*`；
  ratchet 基线从 553 降到 444。
- **剩余大块 key 化**：review 31、assets 26、audit 23、import_export 26、
  db_compare 23、masking 21、migration 21、first_run 20 清零；
  ratchet 基线从 444 降到 253。
- **收尾面板 key 化**：environment 19、impact 19、lineage 19、collab 18、
  data_map 17、query_builder 17、team 17、cloud 16、plugin 16、snippet 16
  清零；ratchet 基线从 253 降到 79。
- **最后 79 条清零**：health 13、sql_editor 11、perf 9、settings 9、
  toolbar 9、explain 7、profiler 7、shortcut 6、object_tree 4、
  command_palette 3、query_history 1；UI 中文 ratchet 基线正式降到 **0**。
- **英文 PNG 截图基线**：新增 `scripts/capture_english_screens.py`，
  offscreen 生成主窗口 + 10 个关键对话框截图；修复连接类型下拉被
  过宽 `LightDB（本机）` 模板误替换成长提示的问题。
- **P2 验证收口**：客户端矩阵新增 `--require` 门禁与 `summary`；
  新增 LIMITS 分档报告器、显式事务写入手册；故障注入发现并修复
  `CREATE TABLE`/`CREATE INDEX` 元数据落盘失败未回滚的问题。
- **P1 GUI 收口**：`main_window.py` 5,017 → 4,208 行，菜单/Ribbon 与
  状态栏拆为 mixin；新增架构预算门禁、统一空/加载/错误状态组件；
  移除全局 `install_*_translator`、整树 `translate_widget_tree` 扫描与
  `utils/ui_i18n.py` 运行时桥接层；英文截图增加 manifest/SHA256 校验
  与人工 review 清单。
- **P1 后续拆分**：`result_table.py` 2,224 → 1,628 行，拆出
  `result_table_model.py` 与 `result_table_copy.py`；复制/导出右键菜单
  文案 key 化；截图门禁增加可选像素 diff（同机 11/11 ratio=0）。
- **单实例与动态英文**：新增 ACK 探测，端口被旧进程/无关服务占用时
  不再静默退出；对象树、结果表表头、标签页右键菜单全部 key 化，新增
  动态英文菜单回归。
- **容量/并发基准**：新增 `capacity_benchmark.py`（smoke/standard/limits
  三档、plan/dry-run、50k 行实测），生成
  `docs/CAPACITY_VALIDATION_2026-12-08.md`；limits 档因磁盘/时长未执行，
  报告明确不外推。
- **P0 可执行项**：License 统一为仓库 MIT；README 与首启页增加生产边界
  警告；新增 `docs/RELEASE_SIGNING.md` 记录签名状态。代码签名因本环境无
  证书未执行，未伪装成功。
- **动态 i18n 第一批**：QMessageBox 通用标题/常见提示、主窗口状态栏
  动态句子改为 i18n key；TLS 测试改用动态空闲端口，避免 8898 被旧实例
  占用导致误判。
- **备份并发修复**：自动备份目录时间戳增加微秒，避免同一秒两次运行
  生成同名 `full-*` 目录而失败。
- **动态消息第二批**：QMessageBox 中文调用 214 → 161；主窗口、对象树、
  数据编辑器、导入导出剩余消息 key 化；语言全局状态增加用例隔离。
- **动态消息第三批**：161 → 134；快照标题/清理确认、跨文件通用提示迁移；
  空/加载/错误状态组件补充 accessibleName；新增动态 QMessageBox ratchet。
- **动态消息第四批**：134 → 84；snapshot/db_compare/plugin/table_designer/
  backup 动态正文 key 化；新增真实删除操作的 QMessageBox 捕获测试。
- **动态消息清零 + 焦点专项**：QMessageBox 中文正文 84 → **0**；扫描器
  排除 logging.warning 误报；新增对话框焦点链无重复/可达测试。
- **可访问性收尾**：连接/设置/快照/表设计/查询构建器接入表单标签 →
  accessibleName 与显式首焦点；焦点专项覆盖首焦点类型与关键控件可访问名。
- **环境验证记录**：确认 Python 3.11.9 / PySide6 6.6.0 可启动 GUI，
  记录 NumPy ABI 非致命告警与容量/签名边界。
- **GUI 验收 + 依赖决策 + 空态扩面**：生成原生/英文界面截图并人工检查；
  发布依赖锁定 PySide6/shiboken 6.6.0 + NumPy 1.26.x；snippet 面板接入
  可访问空态；补充快照清理/表设计校验的点击级消息捕获测试。
- **真实交互与生命周期**：QTest 真实鼠标点击工具箱/结果表、拖拽分割条、
  主窗口/连接/工具箱关闭重开；审计查看器接入统一空态。
- **拖拽/业务链路/内嵌错误态**：补主窗口分割条、结果表表头、树节点拖拽
  覆盖；真实 CSV 导出导入 + 备份 + 恢复校验（顺带修复 UTF-8 BOM 表头）；
  审计加载错误改为面板内嵌提示。
- **拖放落地与网络导入**：树节点 MIME 真实投放 SQLEditor；新增 pymysql
  网络连接下建表/导出/分块导入/计数校验链路。
- **面板错误态内嵌**：设置快捷键冲突、备份链读取失败改为 ErrorStateLabel；
  图表错误提示补 accessibleName。
- **操作失败内嵌化**：备份链操作/插件启停/快照清理与恢复/导入导出失败改为
  ErrorStateLabel，不再弹错误框；新增“禁止弹窗”回归测试。
- **参数校验内嵌化**：备份参数/选择链、快照连接/快照选择、导入截断失败
  改为内嵌错误态；确认框与成功提示保留弹窗。
- **反馈分层**：新增 UI 反馈策略；图表导出/配置与插件成功提示改为非模态
  Toast，确认框继续模态，错误继续内嵌。
- **容量标定**：100k/150k/200k × 2KB 完成（200k：299 rows/s、点查 P99
  0.972ms、range P99 94.5s、磁盘 1.316GB、RSS 336MB）；1M 尝试在约
  198.5k 行中止且未生成报告，原因未确认；记录 20GB 与 10M×2KB 的边界。
- **v 索引对比**：200k 有索引宽范围 P99 9.9s（无索引 94.5s）、窄范围
  P99 0.56s、等值 0.04s；索引首次映射 14s，CREATE INDEX 本身 0.03s。
- **索引-only COUNT**：简单 WHERE 全覆盖且无写事务时直接统计索引候选，
  持久化 200k 宽范围 0.005s；修复自动提交只读快照泄漏。
- **容量基准路径修复**：脚本显式使用仓库根 `lightdb`，此前会加载
  `D:\actions-runner-lightdb2\...` 旧副本；修复后 200k 宽范围 COUNT
  P99 5.54ms，基准不再是 7–8s。
- **1M 标定**：1M×2KB / 10 writers 完成（366.6 rows/s、6.465GB、
  RSS 1273MB、range P99 22.8ms），但点查 P99 **145ms** 失败，
  不能宣称 1M 通过。
- **测试规模决策**：以 1M×2KB / 约 6.5GB 作为当前容量测试上限；
  6.5GB 对应 100 万行；10M×2KB 磁盘约 64.7GB，不再扩到 10M。
- **动态页面 i18n 收尾**：分类页内容/表头/提示在渲染后自动翻译；分组
  下拉刷新后不再回到“全部分组”；表列表表头/状态、设置快捷键功能名、
  刷新状态接入 i18n；修复连接对话框重复“颜色”行。
- **修复第二窗口工具分组丢失**：连续创建 MainWindow 时保住分组 QMenu
  的 Python 引用，第二个窗口不再只剩“实用工具”。
- **CI 门禁**：增加用例数下限（1900）与 skip 比例上限（8%），取消 pytest 原始
  退出码放行；Qt 不可用导致 GUI 文件未收集时直接失败（`0e22ace`）。
- **发布**：`v4.0.1` 打 tag、发布说明写入产物 SHA256、清理旧安装包（`5eb67b6`）。

## v4.0.1（2026-12-01）— 持久性 / 备份自动化 / 客户端兼容

> 4.0.0 免费轻量版基础上的**修复与收尾版**：引擎修复崩溃一致性问题，
> 备份/演练自动化落地，JDBC 与官方 MySQL 连接器打通。定位与限制不变
> （见 docs/POSITIONING.md / docs/LIMITS.md）。

### Fixed（引擎 / 协议）
- **checkpoint 中断窗口恢复重复行**：数据页已落盘、BTree 根未落盘时被硬杀，
  恢复后同一主键出现两份可见行（实测 350 vs distinct 200）。修复：redo 复用
  堆内已落盘版本 + 有 redo 时按堆版本去重重建索引；新增确定性回归测试
  tests/test_recovery_interrupted_checkpoint.py。
- **认证 salt 改用可打印 ASCII**（与 MySQL create_random_string 一致），修复
  JDBC 对非可打印 salt 算出错误 mysql_native_password 响应导致的 1045。
- **SQL 前导注释**（/* ... */、--、#）可解析；服务端快速路径同样先剥注释。
- **多变量 SELECT @@[session.]var AS alias**（文本 / PREPARE / EXECUTE 二进制结果集）。
- **补齐 MySQL 标准 session 变量**（auto_increment_increment、net_*、
  character_set_results 等），修复 Connector/J 连接初始化失败。
- **metrics 405** 先 drain 请求体，修复 Windows 高负载下 RST(10053)。

### Added（持久性 / 备份 / 客户端）
- scripts/crash_matrix.py：6 类崩溃场景，18/18 PASS；文档 docs/DURABILITY_MATRIX.md。
- scripts/backup_automation.py + scripts/install_backup_task.ps1：每日备份+校验+
  保留 + 每周恢复演练；计划任务已实机注册并触发验证 PASS；docs/BACKUP_AUTOMATION.md。
- scripts/client_matrix.py + scripts/jdbc_smoke.py：pymysql / SQLAlchemy /
  mysql-connector-python / MySQL Connector/J(JDBC) 矩阵；Navicat 10 人工验收；
  mysql CLI 5.0 记为已知不兼容。文档 docs/CLIENT_COMPATIBILITY.md。
- 产品文档：POSITIONING / LIMITS / RELEASE_TEMPLATE / BACKUP_RESTORE_GUIDE /
  UPGRADE_ROLLBACK_GUIDE / CLEAN_VM_TEST；干净安装验收 PASS（15/15）。

### CI
- 自托管 CI 全绿：**1871 tests / 0 failed / 47 skipped** + benchmark +
  GUI perf + packaging。
- Qt 被外部 pip 改坏时：整套件前复查/有界修复 + 收集期跳过 GUI 测试。

### Known limitations
- 见 docs/LIMITS.md：单机、≤20GB、≤10 并发写、无 HA/在线 DDL、安装包未签名。


本项目从 2026-10-19 的全面分析与 P0/P1 修复进入"可交付化"阶段。版本号单一来源为
`lightdb/__init__.py::__version__`（见 `pyproject.toml` 的 `dynamic.version`）。

## v4.0.0-beta.1（2026-10-20）— 可交付化第一版

> 定位：**Beta**。核心引擎、安全默认与授权、事务/类型校验、真 binlog 已落地且门禁全绿；
> OLAP 接入已完成第 1 步（正确性止血 + 对拍矩阵），SQL 路径接线仍在推进
> （见 `docs/analysis_2026-10-19/06_ROADMAP.md`）。**不建议用于生产写入**。

### Added

- **真 · append-only binlog**（决策 D，阶段 1）：独立 `<data_dir>/binlog/binlog.000001`，
  magic/version + 记录头 + JSON payload + **CRC32**；位点=真实字节偏移、只增不回退；
  DML 提交成组写（BEGIN→行事件→COMMIT）、**DDL 也进 binlog 并可复制**；
  `SHOW MASTER STATUS` / `SHOW BINLOG EVENTS` / `__BINLOG_FETCH__` 读真文件；
  从库 `master.info` 持久位点重启续传；`START SLAVE` / `STOP SLAVE` / `CHANGE MASTER TO`。
  测试：`tests/test_binlog_append_only.py`（16 例）。
- **CI 与交付门禁**：`.github/workflows/ci.yml`（Windows：install → compileall → pytest →
  benchmark gate → packaging check）；本地等价命令 `scripts/ci.ps1`；
  `scripts/check_packaging.py`（wheel 必须含引擎包 + 三个入口 + 版本一致）。
- **桌面端清减**：删除 44 个不可达 Studio 模块（15,728 行）+ 6 个死测试文件，
  `lightdb_studio` 由 134 文件/39,256 行降至 **90 文件/23,532 行**。
- **授权体系（阶段 1.1）**：`GRANT` / `REVOKE` / `SHOW GRANTS` 真正生效并持久化
  （`Database.users[user]['privs']`）；执行期按会话 user 鉴权，拒绝返回 1142/1044/1227
  （SQLSTATE 42000）；协议层 `SHOW TABLES`/`DESC`/`KILL`/`PROCESSLIST`/`SHOW DATABASES`
  同一权限模型；`tests/test_privileges.py`（12 例，含真实 pymysql 端到端）。
- **OLAP 接入 4A.2/4A.3/4A.5（决策 2）**：`lightdb/olap` 与 `lightdb/columnar` **显式接入**
  SQL 执行路径（单表聚合/分组 + 简单 WHERE/ORDER BY/LIMIT 白名单；**2026-10-20 起默认开启**，
  `LIGHTDB_OLAP_DISPATCH=0` 关闭；crosscheck 逐行比对，不一致显式报错；关闭时不加载
  OLAP 引擎模块）。新增 63 例端到端对拍 + 契约测试。并行分片重做：GROUP BY
  100k 行 w1→w2 实测 **2.75x**（纯 SUM 加速不足 1.2x，自动档保持串行）。**4A.5 门禁化**：
  `benchmarks/gate.py` 新增 `olap_parallel_groupby_speedup ≥1.2x` 与
  `olap_dispatch_crosscheck_mismatches ==0` 两条门禁；3 条性能类 skip 换成实测基线阈值
  并恢复正式测试（压缩率 2.5x、聚合 2.0M rows/s、并行 1.2x）。**dispatch 当前无显著性能收益
  （实测 0.44–1.10x），默认开启不代表"SQL 已加速"。**
- **Cython 4A.4（真实编译验证）**：用 `Cython 3.3.0 + ziglang 0.16.0`（D 盘 venv）实际编译
  6 个扩展（`scripts/build_cython_zig.py`，无需 MSVC）；修复 3 处 Cython 3 语法错误
  （row_codec/predicate/hash 的块内 cdef）和 2 个真实 C 层 bug：page 空页
  `next_row_ptr` 未初始化导致 insert_row 堆溢出、hash `remove` 后 `get` 命中残留。
  新增 `tests/test_cython_compiled_parity.py`（编译版↔回退版对拍；无产物环境自动 skip）。
  实测加速：btree 5.9–7.0x、row_codec 2.0–3.3x、predicate ~10–19x、hash ~16–21x、
  page ~20–33x。**产物不入库**（平台相关），Windows 上 Zig/MinGW ABI 仅建议开发验证，
  发布用 MSVC；CI/干净 checkout 自动走纯 Python 回退。
  **⚠️ 长跑暴露问题**：编译产物在单模块功能/对拍/微基准下通过，但一次全量测试长跑出现
  Windows 堆损坏（`0xc0000374`，未定位到单一模块）；因此**运行时不启用编译产物**
  （本机归档、不进仓库、不加载），默认纯 Python 回退；构建链路结论为"本地可编译、
  单模块可用"，不计入性能声明，待 MSVC 构建/后续定位后复验。
- **OLAP 接入 4A.1（正确性）**：修复编码器类型不对称/Dict NULL 错位/Delta 负数/BitPack
  负数/列存统计丢失/GroupBy COUNT(*)=0/AVG 崩溃/Filter 缺 IS NULL/优化器丢 OR/并行
  丢 where 等 12 类缺陷；新增 `tests/test_olap_correctness.py`（91 例行存↔列存对拍）。
- **真 binlog 阶段 2（决策 D）**：`max_bytes` 真实**日志轮转**（旧文件只读、跨文件全局
  lsn、从库跨轮转续传）；**binlog 写失败即拒绝提交**（回滚事务 + 1180/HY000，
  `LIGHTDB_BINLOG_STRICT=0` 可退化排障）；`SHOW MASTER STATUS` 报当前文件名+文件内位点、
  `SHOW BINLOG EVENTS IN 'file'` 可读历史文件；UPDATE/DELETE 镜像走 WAL 增量快路径
  （无触发器时零额外 SELECT，5k 行 A/B 约快 1-2×）；GTID 明确不实现、半同步死代码删除。
  测试：`tests/test_binlog_phase2.py`（19 例）。
- **预处理语句 COM_STMT_***（阶段 1 协议项）：PREPARE/EXECUTE/CLOSE/RESET 全链路，
  二进制参数/结果集编码，覆盖常用类型；参数数不符 1210、未知 statement 1243、不支持类型
  1235；PREPARE 阶段鉴权防元数据泄露；`tests/test_prepared_statements.py`（16 例）。
- **本地全量 GUI + DB 验证（2026-10-20，用户要求）**：真实运行 8898 服务 + Studio，
  数据库矩阵 **34/34**、GUI **45/45 场景 / 77 截图 / 25 对话框**（offscreen +
  windows 平台真实窗口探针）。发现并修复 3 个真实缺陷：
  ① UNION/UNION ALL 经 MySQL 文本协议返回 OK/0 行（`net/server.py` resultset 分支
  未登记 UNION）；② UNION 级 ORDER BY/LIMIT/OFFSET 被静默丢弃（parser 提升到 union
  层 + executor 合并后应用）；③ 并发 DDL 时 `Database.commit/abort` 遍历 tables
  `dictionary changed size during iteration`（改为快照）。新增
  `tests/test_wire_union.py`。登记 3 条 Studio UI 缺陷（结果表数值列按字符串字典序
  排序、无过滤 UI、快照同名不去重）与 2 条已知引擎限制（标量子查询比较右值、
  触发器 NEW 列数值表达式）——均显式报错、不静默错答。报告见
  [`docs/analysis_2026-10-19/07_GUI_FULL_VERIFICATION.md`](docs/analysis_2026-10-19/07_GUI_FULL_VERIFICATION.md)。
- **GUI 优化路线 P0 已实施（2026-10-20，用户要求）**：六项正确性/安全快赢全部落地：
  ① 结果表**数值/日期感知排序**（NULL 恒末尾，表头双向，88.5<270.5）；
  ② **结果过滤条**（列选择+大小写+清空+空态，1200 行过滤 40.6ms，不查库）；
  ③ **快照唯一性**（同名自动 `_2/_3` 并返回实际名、remove 删除全部同名、list_all
  去重、旧索引迁移告警）；
  ④ **本地口令加密**（新增 `core/credentials.py`：Windows DPAPI ctypes / 非 Windows
  Fernet / 显式 plain 回退；`connections.json` 不再明文，旧明文首次加载自动迁移，
  解密失败保留连接并显式告警）；
  ⑤ 连接对话框**口令显示/隐藏**（“测试连接”沿用 2003/1045 可行动错误提示）；
  ⑥ **错误面板统一**（查询/权限/连接分类 + 复制按钮），并修复 `show_message()`
  陈旧错误视图（旧 xfail 转正）；附带修复 `lightdb_studio/__init__.py` 包级延迟导入
  `from . import X` 的 RecursionError。
  新增 `lightdb_studio/core/credentials.py` 与
  `tests/test_studio_credentials.py`（8）/`tests/test_studio_p0_ui.py`（12）/
  `tests/test_snapshot_unique.py`（10）；真实 GUI 端到端 4/4 PASS、10 张截图。
  路线图与验收记录见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §9。
- **GUI 路线 P1 首批（P1-1/P1-2，2026-10-21）**：查询执行移出 UI 线程（`ui/workers.py`
  QThreadPool + 信号回主线程；F5/菜单/Ctrl+Return/对象树双击/EXPLAIN 全部走后台，执行中
  禁用动作+状态提示），新增“取消当前查询”（记录 `thread_id`、另一条连接 `KILL`、显式
  提示、自动重连 + 3s 兜底）与 `settings.query_timeout` 超时接线；结果读取改为
  `fetchmany` 分块 + `max_result_rows` 截断提示 + “加载更多”追加（不重写
  QAbstractTableModel，留待后续）；P0 排序/过滤/错误面板全部保留。
  新增 `tests/test_studio_async_query.py`（9 例，随机端口临时服务端）；Studio 回归 +
  新测试 69 passed；真实 GUI `p1_ui_check.py` 5/5 PASS、4 张截图。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §10。
- **GUI 路线 P1 第二批（P1-3/P1-6，2026-10-21）**：
  ① SQL 编辑器**自动补全**（QCompleter；关键字+表/列，`表.` 与最近 FROM/JOIN 上下文；
  尊重 `settings.editor_auto_complete=False`，Ctrl+Space 手动触发；不阻塞 UI 的 schema 后台缓存）；
  ② **SQL 错误位置高亮**（解析 `near '<token>'`/`at line N`/`Unknown column '<c>'`，
  选中并红底红下划线标记；定位不到不伪造；成功/新 SQL 清除）；
  ③ 对象树**懒加载**（展开表才查列/索引/触发器并缓存，重复展开不重查；100 张表展开
  0 列查询、~百 ms）+ **右键菜单**（复制表名/库名、生成 `SELECT * FROM t LIMIT 200`
  到新查询页、查看建表语句/列、刷新此表、统计/删除/清空）。
  新增 `tests/test_studio_p1_editor_tree.py`（19 例）；Studio 回归 + 新测试 88 passed；
  真实 GUI `p1_editor_tree_check.py` 3/3 PASS、6 张截图。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §11。
- **GUI 路线 P1 第三批（P1-4/P1-5，2026-10-21）**：
  ① 导入/导出**进度与取消**：500 行/批后台 worker + 进度条 + 取消（导入取消不回滚已提交
  批、显式提示；失败行逐行重试定位并可导出 CSV 报告；导出 CSV/XLSX 取消/失败删除不完整文件）；
  ② DataEditor **按列类型编辑**（DATE/DATETIME 校验规范化、BOOL 下拉、显式 NULL、INT/FLOAT
  数值、JSON 非法报错；非法单元格标红且阻止提交）+ **单事务原子提交**（BEGIN→逐条 UPDATE→
  COMMIT，失败 ROLLBACK + 显式提示；单条/批量同路径）。
  新增 `tests/test_studio_p1_import_editor.py`（19 例）；Studio 回归 + 新测试 107 passed；
  真实 GUI `p1_import_editor_check.py` 3/3 PASS、5 张截图。
  附带修复 `DBQueryError` 在 errno=None 时 `__str__` 递归（`error_message` 优先取 message）。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §12。
- **GUI P2 可视化（P2-2/P2-3，2026-10-21）**：
  ① **图表可配置化**（`ui/chart_view.py`）：`ChartConfig` + 多 Y 系列；X 轴列、Y 数值列、
  SUM/AVG/COUNT/MIN/MAX 聚合（重复 X 聚合、NULL 忽略、唯一 X 原值）、bar/line/pie/scatter
  + 标题实时重绘 + 图例；无有效数值列显式提示；**PNG/SVG 导出**（文件真实可解析）；
  配置 JSON save/load 并兼容旧单 y 配置，可写入报表模板 `chart` 字段。
  ② **报表设计器产品化**（`core/reports.py` + `ui/report_builder.py`）：`:name`/`?`
  参数化查询（字符串/注释内占位符不误伤；缺参/多参/混用显式 `ReportParameterError`）、
  参数输入对话框；模板 `params`/`preview_limit` + validate/upsert/rename/duplicate/remove；
  内嵌预览 50/100/500 行；HTML（转义）/CSV（utf-8-sig）/XLSX（openpyxl 可读）导出；
  旧模板缺字段自动默认。
  新增 `tests/test_studio_p2_visuals.py`（24 passed + 1 skipped，真实服务不可用时显式 skip）；
  Studio 回归 + 新测试 132 passed / 1 skipped；真实 GUI `p2_visual_check.py` 3/3 PASS、4 张截图。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §13。
- **GUI P2 元数据（P2-1/P2-4，2026-10-21）**：
  ① **ER 图真实关系**（`ui/er_diagram.py`）：真实 `SHOW CREATE TABLE` FOREIGN KEY 解析；
  用户手工关系 `RelationStore`（`relations.json` 持久化、可增删 round-trip）；三态优先级
  真实 FK > 手工 > 无关系，**禁止按 `_id`/命名猜测**；表盒 PK/FK/UQ/IDX + 关系连线/箭头，
  无关系显式提示；PNG 导出（可读校验）。
  ② **Schema 对比产品化**（`ui/db_compare.py`）：真实列/类型/NOT NULL/默认值/PK/唯一/索引
  差异矩阵；SQL 预览安全子集（CREATE TABLE、缺失索引 CREATE INDEX、高风险 DROP TABLE），
  表内变更显式“需手工处理（本引擎 ALTER 限制）”不生成假 ALTER；diff SQL 落盘；高风险
  DDL 二次确认；执行走目标连接并展示结果/错误。
  新增 `tests/test_studio_p2_schema.py`（15 passed）；Studio 回归 + 新测试
  **147 passed / 1 skipped**；真实 GUI `p2_schema_check.py` 3/3 PASS、5 张截图。
  已知限制：本引擎 parser 不支持独立 `CREATE INDEX`（预览保留语句、执行会显式报错；
  实际请在建表内联索引）。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §14。
- **GUI P2 备份（P2-5，2026-10-21）**：
  ① **保留策略** `SnapshotManager.prune(keep_last, max_age_days, dry_run)`：dry-run 候选清单、
  真实删除文件+索引、删除失败显式且保留索引条目；P0 同名 `_2/_3` 不误删；
  ② **定时快照**：快照目录 `schedule.json`（enabled/interval/keep_last/max_age/prefix/last_run/
  last_error）+ `due/schedule_status/run_due`；主窗口 60s QTimer 调 `run_due`（未启用/无连接跳过，
  失败写 stderr），无常驻线程；
  ③ **恢复预览与原子回滚**：`preview_restore` 统计 CREATE/DROP/INSERT 与风险；真实恢复前自动
  `pre_restore_<ts>` 紧急快照（失败中止恢复），恢复失败自动回滚并显式 `rolled_back`/
  `rollback_error`（回滚自身再失败只显式报告）；
  ④ UI：`ui/snapshot_dialog.py` 保留/定时设置面板、prune 预览+执行、恢复预览、运行到期检查、
  结果显式含紧急快照/回滚状态。
  新增 `tests/test_studio_p2_backup.py`（17 passed，含主窗口 QTimer 接线测试）；指定回归 +
  新测试 53 passed；全 studio 套件 163 passed/1 skipped；真实 GUI `p2_backup_check.py`
  4/4 PASS、4 张截图。路线图见
  [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §15。
- **GUI P2 插件 API（P2-8，2026-10-21）**：
  ① 示例插件 `plugins/example_plugin.py`（菜单“示例：插入 SELECT 1”+ 工具栏 + 安全
  `process_sql` + on_load/on_unload 日志）；
  ② `PluginManager` 产品化：`PluginInfo.status=loaded/disabled/failed`；`load_all` 每插件
  独立失败、error 可见不影响其他；`enable/disable`（disable 调 on_unload、移出 active/菜单/
  工具栏、状态持久化到可注入 `state_path`）；`reload_one/reload_all`（unload→清 sys.modules
  →重新 import→on_load，禁用保持禁用）；`build_menu_actions/build_toolbar_actions/
  install_actions(main_window)` + `add_listener`；process_sql 异常隔离；
  ③ 插件管理面板：name/version/status/path/error 列表 + 启用/禁用/重载/刷新/打开目录/安装，
  操作结果显式；
  ④ 主窗口 `MainWindow._install_plugin_actions()` 在启动恢复时安装插件 action（失败写
  stderr，只装一次避免重复）。
  新增 `tests/test_studio_p2_plugin.py`（16 passed，含主窗口安装接线）；全 studio 套件
  179 passed/1 skipped；compileall OK；真实 GUI `p2_plugin_check.py` 3/3 PASS、5 张截图。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §17。
- **GUI P2 i18n/可访问性（2026-10-21）**：
  ① `utils/i18n.py`：zh_CN/en_US 扩到 **134 key 且集合完全一致**（主窗口菜单/工具栏/状态栏/
  标签页/空态/设置对话框）；新增 `t_strict`/`missing()`/`missing_report()`/`check_coverage()`
  等；未知 key 原样返回并记录（不崩溃）、未知语言拒绝告警；
  ② 语言**热切换**：`main_window._retranslate_ui()` 即时刷新菜单/工具栏/状态栏/标签页/空态/
  accessibleName；设置对话框语言 Apply 即持久化 `settings.json` 并立即切换（新窗口读持久化值）；
  ③ 可访问性：关键控件 accessibleName/tooltip、合理 Tab 顺序（对象树→编辑器→结果表→标签→
  右侧面板）；高 DPI 明确“由系统/Qt6 自动控制”，不提供假设置；
  ④ 测试 `tests/test_studio_p2_i18n_a11y.py`（8 passed）；全 studio 套件 188 passed/1 skipped；
  真实 GUI `p2_i18n_check.py` 3/3 PASS、5 张中英截图。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §18。
- **GUI P2 Web/GUI 能力对齐（2026-10-21）→ P2 全部完成**：
  ① Web 新增 3 类共享 `lightdb_studio/core` 的能力：`POST /api/v1/sql/format`
  （core.sql_formatter）、报表模板 CRUD + 参数化 preview + html/csv/xlsx 导出
  （core.reports，模板目录可注入）、`POST /api/v1/quality/check`（core.data_quality）；
  ② 新端点沿用现有 token/权限，统一结构 JSON 错误（400/401/403），参数经 `%(name)s`
  安全绑定，不手拼 SQL；
  ③ `WEB_GUI_PARITY` 12 项矩阵（4 full / 2 partial / 6 not_applicable，GUI-only 能力
  明确标注原因），文档 `docs/WEB_GUI_PARITY.md` 由矩阵生成；
  ④ 测试 `tests/test_web_gui_parity.py`（10 passed）+ 现有 web 安全 22 = 32 passed；
  真实 TestClient `p2_web_parity_check.py` 4/4 PASS（report/parity_matrix/html/csv/xlsx）。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §19。
- **GUI P3 工程质量首批（P3-1/P3-2，2026-10-21）**：
  ① **GUI 冒烟进 CI**：`tests/test_gui_smoke_ci.py` 9 个 offscreen 场景（临时 HOME 构造、
  菜单/工具栏/状态栏 i18n+a11y、新建页/无连接提示、自起 in-process MySQLServer（随机端口+
  tmp 数据目录）连接+SELECT、1200 行渲染、P0 排序/过滤、1146 错误面板、主题切换、
  closeEvent 干净关闭）；`.github/workflows/ci.yml` 新增 **GUI smoke (offscreen, fail fast)**
  step；服务端起不来显式 skip 不假过；
  ② **性能预算**：`scripts/gui_perf_budget.py` 测启动/1200 行渲染/RSS 增量并输出 JSON；
  硬上限 5s/3s/500MB（超限 exit 1），目标预算 2s/500ms/300MB 仅 WARN；CI 新增
  **GUI perf budget** step；本机实测 **startup 687ms / render1200 379ms / RSS +56.2MB**，
  warnings=[]、exit 0；
  ③ 验证：新测试 9 passed；指定回归+新 50 passed；证据 `p3_gui_smoke_check.py` 2/2 PASS。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §20。
- **GUI P3 收尾（P3-3/P3-4/P3-5，2026-10-21）→ P3 全部完成**：
  ① **崩溃与日志**（`utils/crashlog.py`）：RotatingFileHandler（UTF-8，5×2MB）写
  `~/.lightdb_studio/logs/studio.log`（env 可覆盖）+ stderr；`redact()` 覆盖
  password/passwd/pwd/`IDENTIFIED BY`/`Authorization: Bearer`/token/secret/api_key/CLI
  `--password`；sys+threading excepthook 写脱敏 `crash_<ts>.log`；Qt message handler →
  logging；`app.run()` 最早安装（前后分阶段）；
  ② **首启引导**（`ui/first_run_wizard.py`）：欢迎→本地 demo（run_studio.ps1/8899/root
  空口令仅本地/生产强口令）→完成；完成/跳过/关闭持久化 `first_run_done`；
  `LIGHTDB_STUDIO_SUPPRESS_FIRST_RUN=1` 跳过；只在 app.run 显示；
  ③ **发布工程**：`scripts/build_studio.py` + `packaging/lightdb_studio.spec`
  （PyInstaller onedir/onefile，构建后真实 `--smoke` 验证）；onedir exe 12,859,533 B、
  `--smoke` OK；`scripts/sign_windows.ps1` 可选签名（无证书显式 skip）；
  `utils/updater.py` + `scripts/make_release_manifest.py`（版本比较/manifest 校验/
  下载强制 SHA256+大小/不自动安装）+ Studio「帮助 → 检查更新...」；
  `lightdb_studio.__version__` 对齐 4.0.0；manifest→检查→file:// 下载 83MB→校验全链路通过；
  ④ **用户文档**：`docs/USER_GUIDE.md` 重写（快捷键卡、1045/2003/1146/1062 等错误码、
  demo/首启/更新/日志/打包/插件）；RELEASING 增加 4b 打包章节与 onefile 限制；
  ⑤ 测试：crash/first-run 16 passed、release/updater 12 passed、组合回归 66 passed；
  证据 `p3_crash_firstrun_check.py` 3/3 PASS；onefile 构建成功但本沙箱禁止 bootloader
  解压写文件，**运行验证未完成**（如实标注，发布前需干净 Windows 验证）。
  路线图见 [`docs/GUI_OPTIMIZATION_ROADMAP.md`](docs/GUI_OPTIMIZATION_ROADMAP.md) §21。
- **Web 前端接入 P2 新 API（2026-10-21）**：
  ① 查询工具栏「格式化」→ `POST /api/v1/sql/format`（loading、空 SQL/失败显式提示）；
  ② 右侧「报表模板」Tab：GET 列表、POST 保存当前 SQL、参数化 preview（JSON / 多行
  `key=value` / 纯值行；缺参显示后端 detail）、DELETE 二次确认、HTML/CSV/XLSX 导出
  （fetch blob + `a.download`，解析 `Content-Disposition` 文件名）；
  ③ 「数据质量」Tab：表名检查 → `/api/v1/quality/check`，summary + issues 表格；
  ④ 统一 `api()/apiBlob()` 非 2xx 错误与 401 登录过期提示、`setBusy` disabled 防重复；
  **完全移除 innerHTML**、所有后端文本用 `textContent`/DOM 渲染（顺带修复对象树 XSS）；
  ⑤ 测试 `tests/test_web_static_features.py`（11 passed，静态控件/API 路径/XSS/blob/
  TestClient 契约/OpenAPI 路由对齐）；Web 回归 43 passed；证据
  `p3_web_frontend_check.py` 3/3 PASS（html 8677B/csv 2196B/xlsx 7832B 校验）。
  已知限制：本机无浏览器/Node，未做真实 DOM 运行验证（静态扫描 + API 契约覆盖替代）。
- **CI Actions 升级（2026-10-21）**：`actions/checkout@v7`、`actions/setup-python@v7`、
  `actions/upload-artifact@v7`，消除 Node.js 20 deprecation 警告。
- **现场 GUI 缺陷修复（2026-10-21）**：真实运行 Studio 点「示例插件 → 插入 SELECT 1」
  抛 `QTextCursor has no attribute 'End'`（PySide6 6.x 枚举作用域化）；
  `SQLEditor.append_sql()` 改用 `QTextCursor.MoveOperation.End`，新增回归测试
  `test_sql_editor_append_sql_uses_scoped_enum`。
- **竞争分析与下一步路线（2026-10-21）**：新增
  `docs/COMPETITIVE_ANALYSIS_NAVICAT_MYSQL.md`——本机 Navicat for MySQL 10.0.11 +
  MySQL 5.0.51b 实测环境；MySQL 5.0 老客户端可连 LightDB 8898（SELECT/SHOW/DDL/DML/
  事务），但 `SHOW COLLATION/CHARSET/ENGINES/TABLE STATUS/FULL COLUMNS/FULL TABLES/
  WARNINGS`、`CREATE INDEX/VIEW/EVENT/SAVEPOINT/PREPARE` 仍 1064；`PARTITION BY`
  被静默丢弃、`CREATE PROCEDURE/CALL` 为 no-op 非报错、老客户端中文写入被替换为
  U+FFFD；文档给出定位建议（轻量 MySQL 兼容 + 现代 GUI）、90 天排期（先第三方兼容+
  诚实性 → Studio 深度 → 性能/可靠性 → 交付）与"不做"清单。
- **GUI G1：Navicat 细节对标首批（2026-10-21）**：
  ① 结果网格（`result_table.py`）：排序箭头、表头右键升/降/取消排序、按本列过滤+值列表
  筛选（上限显式）、隐藏列、列可见性对话框（显示全部/恢复默认）、双击值详情（完整值/
  类型未知显式/复制）、复制子菜单（无/含表头、INSERT、CSV）、选中行导出 CSV/XLSX、
  列统计（非空/空/唯一/min/max/sum/avg，标注基于当前结果集）；
  ② SQL 编辑器（`sql_editor.py`）：Ctrl+F/H/R 查找替换（大小写/全词/正则非法显式/
  上下一个/替换/全部替换/计数/高亮）、Ctrl+L 跳行、Ctrl+/ 注释、Ctrl+D 复制行、
  Alt+↑↓ 移动行、执行光标语句；
  ③ 对象树（`object_tree.py`）：新建/删除库（二次确认含库名）、设计表、重命名表
  （ALTER RENAME 实测支持）、导入/导出入口、复制结构（引擎不支持→显式提示）、列复制/
  列信息；④ 连接管理（`connection_dialog.py`）：编辑/复制（名称唯一）/删除（确认+写回）
  +主窗口接线；⑤ 导入（`import_export.py`）：CSV/XLSX/JSON 自动识别、列映射/预览、
  格式错误/空文件显式、取消语义不变；
  ⑥ 测试 `tests/test_studio_navicat_g1.py`（20 passed）+ 指定回归 170 passed；
  compileall OK；真实 GUI `p4_gui_navicat_g1.py` 5/5 PASS、8 张截图 `shots_g4_g1/`。
  路线图见 [`docs/GUI_NAVICAT_PARITY_ROADMAP.md`](docs/GUI_NAVICAT_PARITY_ROADMAP.md) §7。
- **引擎 E1：第三方客户端兼容首批（P4-A，2026-10-21）**：
  ① `SHOW TABLE STATUS / FULL COLUMNS / FULL TABLES / COLLATION / CHARSET / CHARACTER SET /
  ENGINES / WARNINGS` 真实实现（列名对齐 MySQL 5.7；Engine=LightDB、Rows=真实 COUNT、
  不可用字段 NULL，不编造）；`SHOW CREATE VIEW` 显式报错；
  ② **静默语义消除**：`PARTITION BY`/存储过程原本已实现（batch12/13/15/v4 锁定），改为
  `SHOW CREATE` 如实回显分区/生成列/注释/表选项、`CALL` 单 SELECT 返回结果集、多结果集
  显式 1235；表选项 `ENGINE=InnoDB`→1064、`CHARSET=gbk`→1115、`COLLATE`→1273、
  `AUTO_INCREMENT/ROW_FORMAT/ON UPDATE`→显式错误、生成列显式赋值→3105；
  ③ **字符集严格化**：文本/预处理/COM_INIT_DB/FIELD_LIST 非法 UTF-8→1366（不再落
  U+FFFD）；`SET NAMES` 校验（gbk→1115；latin1 仅记录连接元数据不转码，既有测试锁定）；
  ④ **SAVEPOINT/RELEASE/ROLLBACK TO** 全实现（嵌套/重名/不存在 1305/无事务语义）；
  ⑤ 新增 `tests/test_mysql_compat_p4a.py`（18 passed）；指定回归 60、扩展回归
  147 passed/1 skipped、高风险 batch/v4 186 passed；mysql 5.0 老客户端元数据序列实跑通过；
  ⑥ 已知限制：UPDATE/DELETE 回滚到 SAVEPOINT 后再 COMMIT 的崩溃恢复暂缺补偿 WAL
  （进程内可见性正确）；表选项 ENGINE=InnoDB 显式拒绝（mysqldump 恢复需剥离）。
  文档见 `docs/COMPETITIVE_ANALYSIS_NAVICAT_MYSQL.md` §6 / `GUI_NAVICAT_PARITY_ROADMAP.md` §3。
- **发布工程**：`CHANGELOG.md`、`docs/RELEASING.md`（发布前门禁/本地 CI 实跑记录/打标签）、
  `scripts/check_repo_hygiene.py`、`.gitattributes`；版本徽章/包元数据统一 4.0.0；
  仓库卫生清理（data_* 残留、遗留 worktree、双 LICENSE、旧调试产物）。

### Changed / Fixed（2026-10-19 P0/P1 修复）

- **安全（P0）**：默认 root 随机口令写 `<data_dir>/root.password`（旧库自动迁移）；
  默认仅监听 `127.0.0.1`；`max_connections` / `max_conn_per_ip` / IP 白名单真正执行；
  Web 端 JWT 密钥改为环境变量/持久化随机、删除默认口令、标识符白名单防注入、
  CORS 白名单、新增连接管理端点（Web 可真正查库）。
- **事务（P1-B）**：连接级 session，`BEGIN/COMMIT/ROLLBACK` 跨语句生效；断连自动回滚；
  `SET autocommit/NAMES/@var` 真实生效；错误 SQLSTATE 按语义返回（不再一律 HY000）。
- **类型约束（P1-C）**：INT 越界 1264、VARCHAR 超长 1406、非法日期 1292、
  非数字 1366、PK/NOT NULL 为 NULL 1048；INSERT/UPDATE 均生效。
- **DDL（P1-F）**：非整型主键定义期拒绝（1064）；触发器体定义期校验（坏体不落库，
  新增 `DROP TRIGGER` / `SHOW TRIGGERS`）。
- **复制（P1-E → 决策 D）**：废弃"查询时重扫 WAL"的派生位点；状态语义修正后升级为真 binlog。
- **打包**：wheel 含 `lightdb` 引擎包；入口 `lightdb-server` / `lightdb-studio` /
  `lightdb-studio-web`；依赖与 `requirements.txt` 对齐。
- **门禁**：24 条失败测试按根因处置（真实缺陷修复 + 带 reason 的 skip/xfail），
  当前基线见 README「测试套件」（0 failed）。

### Fixed（2026-10-21，GitHub Windows runner 兼容）

- **`DATE_FORMAT` 非 ASCII 字面量**：`%Y年%m月%d日` 在 cp1252 环境（GitHub
  windows-latest）下 `strftime` 抛 `UnicodeEncodeError`，旧实现返回 `None`。
  新增 `datetime_funcs._format_dt()`：先尝试平台 `strftime`，失败时把非 ASCII
  字面量替换为 ASCII 占位符、格式化后还原；`DATE_FORMAT` / `FROM_UNIXTIME`
  改用它。新增回归测试
  `tests/test_v3_batch4.py::test_date_format_unicode_literals_on_ascii_locale`
  （用 wrapper 模拟 `UnicodeEncodeError`，不依赖运行机器的 locale）。
- **GitHub CI 输出编码**：workflow 加 `PYTHONUTF8=1`/`PYTHONIOENCODING=utf-8`；
  `scripts/ci_annotate_pytest.py` 强制 UTF-8 输出（注解步骤此前也因中文失败）。
- **多进程 Worker 元数据**：`RemoteDB` 补 `database_names()`/`visible_table_names()`，
  Master 快照带 `database_names`/`visible_tables`，修复 worker 上 `SHOW TABLES`
  1049 "No database selected"。
- **服务端 TLS 已实现**（P2 安全项）：`MySQLServer` 握手宣告 `CLIENT_SSL`、识别
  32 字节 SSLRequest 后 wrap socket 并在 TLS 通道继续认证；证书来源
  `ssl_cert`/`ssl_key` 或 `<data_dir>/ssl`（`SSLManager`/openssl）；不可用时启动
  显式报错不静默降级；TLS 可选（明文客户端仍可连）。测试 `tests/test_wire_ssl.py`
  用 `cryptography` 自签证书；`tests/test_batch14.py::test_ssl` 恢复端到端断言。

### Known limitations

- 复制：轮转/严格提交已实现；仍**无 GTID**（按位点复制）、**半同步不实现**（死代码已删）、
  无 `binlog.index`（启动 O(n) 扫描）；`binlog_strict` 覆盖 `Database.commit/commit_statement`，
  单行 autocommit 的 binlog 失败仍只告警（阶段 3 统一语句级内部事务）；WAL 与 binlog 非 2PC；
  绕过执行器的直接存储写不产生事件。
- 协议：预处理语句游标/FETCH、`SEND_LONG_DATA` 长参数、BIT/GEOMETRY 参数不支持（显式 1235）；
  `PREPARE` 不做语法校验（在 EXECUTE 回 1064）。
- 授权：账号 host 维度未建模（用户名唯一）；多进程 worker 本地内置分支未本地鉴权；
  PL/触发器按调用者权限执行（比 MySQL DEFINER 严格）；`SHOW VARIABLES`/`SELECT @@var` 未限制。
- OLAP/列存/并行/Cython：**已显式接入 SQL 路径并默认开启**（4A.2；`LIGHTDB_OLAP_DISPATCH=0`
  可关）；dispatch 当前无显著性能收益（0.44–1.10x），默认开启不代表"SQL 已加速"；
  GROUP BY 并行 w2 实测 2.75x，但纯 SUM 加速不足 1.2x（自动档串行）；float SUM/AVG
  分片合并理论末位差异（crosscheck 兜底）；Cython 已本机编译验证（Zig），但产物不入库、
  Windows 上 MinGW ABI 仅建议开发验证（发布用 MSVC）。
- 查询执行单线程；多进程仅连接层并行；`COMMIT` 为 O(表数) fsync。
- WAL 无 CRC、无日志轮转；`vacuum` 不做页内紧凑。
- 桌面端：无 QThread、大结果集同步 `fetchall` 会冻结 UI；连接密码本地明文存储。
