# LightDB Studio v4.6.0 里程碑验收与复盘（2026-12-31）

> 版本状态：本里程碑已随 **4.6.0** 于 2026-12-31 发布（功能代码提交 `77f5c75`
> 时版本仍为 4.5.0，发布阶段升版、打 tag `v4.6.0` 并发布）。本文记录 4.6.0
> 范围实现、测试与源码真实桌面复盘；发布候选三次全量、构建、安装/升级与
> 打包版真实桌面验收见
> [RELEASE_ACCEPTANCE_4.6.0_2026-12-31](RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md)。

## 1. 范围与结果

1. **对象浏览器搜索范围与当前上下文强调**：对象浏览器工具条新增始终可见的
   搜索范围 chip（`treeSearchScopeChip`），可直接切换“表名/列名”搜索，并在
   下拉菜单中勾选“搜索列名（较慢）”“仅搜索当前连接”；与“更多”菜单中的
   同名选项保持同步。当前连接根节点与当前活动数据库节点加粗并使用主题强调色，
   在连接/数据库切换、增删连接、刷新、展开与主题切换后自动刷新。
2. **结果区状态与导出入口统一**：结果区通过 `ResultStateMixin` 统一
   `empty | loading | ready | message | error` 五种状态；新增结果来源标签
   （连接/数据库）与状态标签；空态、加载态、消息态与错误态均有明确提示；
   原有 CSV/JSON/SQL 三个快速导出入口收口为单一“导出”菜单按钮，仅在 `ready`
   且有列时启用。执行/异步执行开始时固定来源并显示加载态，成功/失败/取消后
   更新状态但保留来源；加载更多不重置来源与结果。
3. **上下文栏数据库后台加载**：上下文栏的数据库列表改为后台线程加载，
   使用独立 `DBConnection` 会话，按连接键缓存结果并丢弃过期响应；加载中/失败
   有独立状态提示且不会误触发数据库切换；失败按连接键闩锁并在连接或对象树
   刷新后重试。普通测试替身与声明同步元数据的连接保留同步快路径。
4. **命令面板最近使用持久化**：`Settings.recent_commands` 持久化最近执行过的
   命令 ID（最新在前、去重、最多 5 条）；旧版仅内存 `_command_palette_recent_ids`
   或缺少该字段的 `settings.json` 仍可兼容加载；保存失败不影响命令执行与本次
   会话；未知/失效 ID 在构建时跳过，常用项提升的命令仍不会重复进入 Recent。

## 2. 关键实现与文件

- 对象浏览器：
  - 新增 `lightdb_studio/ui/object_tree_emphasis.py`（124 行）：连接根节点与
    活动库节点强调，保留用户自定义颜色，幂等刷新。
  - 修改 `object_tree.py`（1637 行，预算 1700）、`object_tree_toolbar.py`：
    chip 安装/菜单/文案刷新、两个搜索选项与“更多”菜单同步；
    `refresh_toolbar_texts()`、`refresh_scope_chip()`、`refresh_emphasis()`
    公共入口。
- 结果区：
  - 新增 `lightdb_studio/ui/result_state.py`（527 行）：`ResultStateMixin`
    提供 `show_empty()`、`show_loading()`、`show_message()`、`show_error()`、
    `show_result()`、`set_context()`、`retranslate_ui()`、`refresh_theme()` 等；
    状态标签 `resultStateLabel`、来源标签 `resultContextLabel`、导出按钮
    `resultExportButton`。
  - 修改 `result_table.py`（1480 行，预算 1700）：改为混入 `ResultStateMixin`；
    保留 `quick_export_btns`（格式→QAction）与既有导出逻辑，导出菜单包含
    CSV/JSON/SQL 三项；空/加载/消息/错误态禁用导出，加载与错误态清理过期行。
  - 修改 `main_window.py`（4475 行，预算 4500）：初始/新建/关闭全部标签使用
    空态；`_execute_sql()` 与 `_execute_sql_async()`（非加载更多）先固定
    `set_context()` 并显示加载态；异步成功/失败/取消后更新来源再显示终态；
    i18n 热切换与主题刷新分别调用结果区与对象树刷新钩子。
- 上下文栏：
  - 修改 `main_window_context.py`（489 行）：后台守护线程 + 独立数据库连接、
    `QObject` 排队信号、每连接键缓存与世代令牌；失败闩锁与重试；
    普通测试替身或 `supports_async_metadata` 连接走同步快路径；保留原
    `_context_db_cache*` 兼容字段。
  - 修改 `query_context_bar.py`（193 行）：`database_state` 支持
    `ready | loading | error`，loading/error 哨兵不会发出 `database_changed`，
    新增 `set_database_status()`。
- 命令面板：
  - 修改 `config.py`（206 行）：`Settings.recent_commands: list` 默认空列表。
  - 修改 `command_service.py`（622 行）：最近 ID 清洗/去重/上限 5；Settings
    列表优先、旧内存属性回退；尽力保存 `settings.save()`（异常吞掉）；未知 ID
    跳过、常用项去重逻辑保持。
- 公共/i18n/主题：
  - `lightdb_studio/utils/i18n.py` 新增对象树范围、上下文栏数据库加载/失败、
    结果来源/状态/导出菜单的中英文成对文案。
  - `lightdb_studio/ui/theme.py` 新增 `treeSearchScopeChip`、
    `resultContextLabel`、`resultExportButton`、`resultStateLabel` 的 QSS 选择器。
  - 修改 `main_window_query_tabs.py`、`main_window_status.py` 接入空态与
    主题刷新（对象树强调、结果状态/来源）。

## 3. 自动化测试与静态门禁

- 新增 6 个测试文件，共 **61 项**：
  - `tests/test_object_tree_scope_4_6_0.py` 6 项：chip 可见与默认范围、勾选
    切换与列索引失效、与“更多”菜单同步、i18n 刷新、chip 切换重过滤/仅当前
    连接、列名搜索。
  - `tests/test_object_tree_emphasis_4_6_0.py` 6 项：连接根与活动库强调、
    主题重读、切库/展开后迁移、幂等且保留用户颜色、刷新/增删后重算、
    无连接 API 安全。
  - `tests/test_result_states_4_6_0.py` 16 项：五态初始/转换、过期行与导出
    禁用、导出菜单动作与文件导出、来源标签覆盖/清空、虚拟结果与 i18n/主题
    重绘、过滤无匹配不误用状态标签。
  - `tests/test_result_context_integration_4_6_0.py` 5 项：初始空态与语言
    切换、异步执行加载态与来源固定、失败保留来源且禁用导出、主题刷新钩子、
    4.6.0 QSS 选择器存在。
  - `tests/test_context_bar_async_4_6_0.py` 12 项：非阻塞刷新、过期响应丢弃、
    缓存复用、失败态与重试、树刷新/断线重连重试、断线丢弃在途结果、重连
    缓存即时可见、同步替身与同步失败快路径、真实 `DBConnection` 使用独立
    工作会话、旧状态 API 兼容。
  - `tests/test_command_recents_persist_4_6_0.py` 16 项（12 个函数，含参数化）：
    Settings 往返、旧配置兼容、写入后新窗口显示最近分区、持久化优先于旧内存
    属性、真实 `MainWindow` 重启保留、保存失败、脏/未知 ID 清洗、非法类型、
    无 Settings 的内存回退等。
- 专项与回归证据（均为 offscreen）：
  - 新增子代理测试文件 5 个：**56 passed**（22.83s，`_analysis_tmp/v460_new1.log`）。
  - 集成文件首轮 **4 passed**（5.40s，`_analysis_tmp/v460_integration1.log`），
    最终版本为 5 项并在后续合跑/全量中覆盖。
  - 结果区相关合跑：**58 passed**（34.25s，`_analysis_tmp/v460_result2.log`）。
  - 核心回归：**102 passed**（72.12s，`_analysis_tmp/v460_core1.log`）。
  - GUI/对象树等广泛回归：**398 passed**（649.50s，`_analysis_tmp/v460_broad1.log`）。
  - 全量：**2448 passed, 50 skipped, 1 xfailed, 2 failed**（2924.44s / 48:44，
    `_analysis_tmp/full_pytest_v460_1.log`）；新增 61 项全部通过。2 个失败均为
    既有的冷启动子进程耗时阈值测试，非功能断言失败：
    - `tests/test_studio_first_run.py::test_app_smoke_subprocess_exit_zero`：
      `--smoke` 耗时 54.0s（阈值 <30s），进程退出码为 0；
    - `tests/test_studio_performance_ux.py::test_startup_timing_marks`：
      首事件绝对耗时 102.06s（阈值 <30s），其中可控的 MainWindow 构造段
      4.552s（阈值 <5s）。
    随后立即单独复跑这两项：**2 passed**（32.39s，
    `_analysis_tmp/v460_fail_rerun1.log`），确认是全量运行环境下冷启动/磁盘
    负载导致的时间阈值波动（同轮全量整体耗时也明显高于 4.5.0 的 30–32 分钟）；
    未修改这两个既有测试，也未放宽阈值。
- 静态门禁（里程碑阶段，版本仍为 4.5.0）：
  - `check_gui_architecture.py` 通过（`main_window=4475/4500`；
    `object_tree=1637/1700`、`result_table=1480/1700` 均在 1700 行上限内）。
  - `check_ui_i18n.py` 通过（0 条硬编码 UI 中文）；`check_theme_hardcodes.py`
    通过；`check_docs.py` 通过（当前版本 4.5.0）；`check_claims.py` 通过。
- 视觉基线：
  - Shell 6 张（`docs/screenshots/shell/*`）与 manifest 因主窗出现 chip、
    结果区空态变化而重拍更新；Shell 基线检查通过。
  - 英文 11 张基线已按 4.6.0 工作树复核，截图基线检查通过（无待提交的
    英文基线变化）。

## 4. 真实桌面复盘

使用最终工作树源码、Medium 派生进程、独立 profile（演示库副本，
`127.0.0.1:8898`）在真实桌面复核；窗口标题仍为
`LightDB Studio v4.5.0 - 本地 Demo`（版本尚未升到 4.6.0）。最终有效证据：
`_analysis_tmp/ui_460_review2.txt`（初始、查询、导出菜单、最近）与
`_analysis_tmp/ui_460_followup.txt`（F5 错误、chip 菜单、列名搜索）。
首轮 `_analysis_tmp/ui_460_review.txt` 捕获了加载态与 chip 菜单，但当时 WPS
抢到前台且键盘输入不可靠，仅作加载态/菜单的辅助 UIA 证据，截图不归档。

- **初始与强调**：自动连接成功后状态栏为 `库: default`；结果区显示 `就绪`
  （状态标签）与 `执行查询后，结果显示在这里`（空态占位）；搜索范围 chip
  可访问名为 `范围: 表名\n点击可切换列名搜索与“仅当前连接”范围。`；
  截图中连接根节点 `本地 Demo` 与活动库节点 `default` 为加粗强调色。
- **执行与结果区**：经 UIA 设置编辑器文本并调用“执行”执行
  `SELECT id, name FROM demo_customers LIMIT 5`，结果区显示
  `结果来源：本地 Demo / default`、`返回 5 行`，导出按钮可访问名为
  `导出当前全部结果（CSV / JSON / SQL）`；打开后菜单项为
  `导出全部结果（CSV）…`、`导出全部结果（JSON）…`、`导出全部结果（SQL）…`。
- **加载态**：首轮 UIA 捕获到 `正在执行查询…` 与
  `正在执行查询…\n查询完成后，结果会显示在这里`；最终聚焦复跑未再次捕获到
  这个瞬时状态（查询过快）。加载态与加载期间导出禁用的行为由结果区 16 项
  单测及集成测试断言；没有归档有效的加载态截图。
- **错误态**：编辑器输入 `SELECT id FROM no_such_table` 后 F5 执行，UIA
  可见 `错误 [错误码: 1146    SQLSTATE: 42S02] 错误码  : 1146`、
  `查询错误  （错误码 1146，SQLSTATE 42S02）`，错误详情含
  `表 no_such_table 不存在`；结果来源仍为 `结果来源：本地 Demo / default`。
  截图为 `screenshots/gui_acceptance/v4.6.0_error_state.png`。
- **搜索范围 chip**：打开 chip 菜单可见 `搜索列名（较慢）`、`仅搜索当前连接`
  两项；调用“搜索列名（较慢）”后 chip 可访问名变为 `范围: 列名`；在过滤框
  输入 `amount` 后对象树过滤出 `demo_orders`（列名搜索生效），并显示
  `匹配 1 张表`。UIA 未暴露过滤框的 `value`，过滤文本 `amount` 由截图为证。
- **命令面板最近**：Ctrl+K 搜索“格式化 SQL”并执行后，profile 的
  `settings.json` 落盘 `recent_commands: ['action.format_sql']`；关闭后再次
  打开命令面板（共 `138 项`），列表出现“最近”分区与 `格式化 SQL`。重启后
  保留由 `test_real_main_window_persists_recents_across_restart` 真实
  `MainWindow` 用例覆盖；真实桌面未再重复一次重启后的可视化复核。
- **预存行为**：列名搜索过滤会自动加载数据库子节点，首轮 UIA 中状态栏活动库
  曾变为 `information_schema`，而结果来源仍固定为 `default`；offscreen 下
  已确认上下文栏会随 `database_switched` 正确更新。该差异来自对象树过滤时
  的既有自动展开/加载逻辑，4.6.0 未改动此行为，记录为后续可收敛项。

## 5. 截图归档与清理说明

归档目录：`docs/screenshots/gui_acceptance/`。以下 7 张均为 2026-12-31 最终
工作树源码的真实桌面截图，按 Studio 窗口裁剪（不缩放）：

| 文件 | 尺寸 | 内容 |
| --- | --- | --- |
| `v4.6.0_scope_chip_emphasis.png` | 1850×1009 | 初始连接、搜索范围 chip、连接根/活动库强调、结果区空态 |
| `v4.6.0_result_context.png` | 1850×1009 | 查询成功后的结果来源、行数与单一导出按钮 |
| `v4.6.0_export_menu.png` | 1920×1009 | 导出菜单展开（CSV/JSON/SQL） |
| `v4.6.0_scope_columns.png` | 1850×989 | 范围切到列名、过滤 `amount` 后仅 `demo_orders`、匹配 1 张表 |
| `v4.6.0_scope_menu.png` | 1850×989 | 搜索范围 chip 下拉菜单两项 |
| `v4.6.0_error_state.png` | 1850×989 | 错误码 1146 错误态、保留结果来源、错误详情 |
| `v4.6.0_recents.png` | 1850×989 | 重开命令面板，“最近”分区含 `格式化 SQL` |

清理与取舍（不改动任何产品内容）：

- 桌面捕获按 Studio 窗口区域裁剪，去掉任务栏、WPS 状态栏与无关窗口；v2 轮
  （初始/结果/导出/最近）窗口底边约 1010，v3 轮（错误/范围菜单/范围列名）
  取到 989 以避开底部浮层。`v4.6.0_export_menu.png` 例外：导出菜单是独立
  弹出窗口，向右超出 Studio 窗口，因此保留 1920 桌面宽度以完整显示菜单，
  最右侧约 70px 是背景 WPS 侧栏，不属于 Studio UI。
- v3 轮底部中央的 “DeepSeek Harness 正在操作” 自动化提示条覆盖在状态栏
  空白处，按同一行相邻干净背景回填；底部右侧搜狗输入法工具条与底部状态栏
  后半部分通过裁剪避开（因此这 4 张 989 高的截图不包含完整底部状态栏）。
- 首轮受 WPS 前台影响的截图（`ui_460_*_full.png`）未归档；此处只保留
  `ui_460v2_*` 与 `ui_460v3_*` 的最终有效截图。

## 6. 发现、边界与后续

- **发布**（2026-12-31）：发布候选连续 3 次顺序全量均 2450 passed / 50 skipped /
  1 xfailed / 0 failed（36:17 / 37:02 / 35:24）；安装包 63,472,148 B、便携 zip
  88,295,444 B、wheel 1,740,884 B；真实安装器 clean 10/10、4.5.0 → 4.6.0
  升级 11/11 全 PASS；打包版 4.6.0 真实桌面验收通过。发布验收见
  [RELEASE_ACCEPTANCE_4.6.0_2026-12-31](RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md)。
- **上下文栏缓存**：数据库列表按连接键缓存；断开重连后可直接复用已缓存列表
  （有测试覆盖），但若服务端在重连间新增/删除数据库，需连接/对象树刷新触发
  重取；失败闩锁在同一连接键下不会自动重试，直到连接或对象树刷新。
- **对象树同步加载**：`ObjectTree.add_connection` 仍同步查询数据库名（既有
  行为）；本次只把上下文栏的数据库列表改为后台加载，未改对象树自身加载路径。
- **状态栏活动库差异**：列名搜索触发自动加载时，状态栏活动库可能与结果来源
  不一致（见 §4 预存行为）；上下文栏本身已通过信号同步测试，后续可统一对象树
  过滤时的库切换与状态栏展示。
- **加载态与重启复核**：加载态只在本轮首轮 UIA 中观测到（无有效截图），由
  单测/集成测试覆盖；命令面板最近使用的真实桌面重启仅由自动化重启用例覆盖，
  未做第二次手动重启可视化复核。
- 4.6.0 范围之外未新增设置项/快捷键，也未改动既有执行组、标签保护与命令
  面板排序/搜索语义。
