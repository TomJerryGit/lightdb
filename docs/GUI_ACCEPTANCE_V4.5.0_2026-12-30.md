# LightDB Studio v4.5.0 里程碑验收与复盘（2026-12-30）

> 版本状态：本里程碑已随 **4.5.0** 于 2026-12-30 发布（功能代码提交 `e670b65`
> 时版本仍为 4.4.0，发布阶段升版、打 tag `v4.5.0` 并发布）。用户已确认 4.5.0
> 范围：查询工作区上下文与执行组、查询标签状态与关闭保护、命令面板常用/最近/
> 分类收口、英文 i18n 收口。本文记录里程碑实现、测试与源码真实桌面复盘；
> 发布候选三连全量、安装/升级与打包版真实桌面验收见
> [RELEASE_ACCEPTANCE_4.5.0_2026-12-30](RELEASE_ACCEPTANCE_4.5.0_2026-12-30.md)。

## 1. 范围与结果

1. **查询工作区上下文栏与执行组**：新增 `query_context_bar.py` 与
   `main_window_context.py`；在 workspace 顶部显示连接/数据库/环境三个选择器，
   右侧为执行/执行选中/执行当前语句/EXPLAIN/取消当前查询/格式化 SQL 六个按钮。
   原 Ribbon 环境条隐藏，`env_bar` 仍保留兼容引用；进行环境切换时会选中
   关联连接、应用默认库并刷新状态栏、上下文栏与 schema 缓存。
2. **查询标签 dirty/运行标记与关闭保护**：新增 `main_window_query_tabs.py`；
   标签标题以 `● ` / `▶ ` 显示未保存与运行中；`Ctrl+W`、关闭其他、关闭全部、
   窗口关闭均先做保存/放弃/取消预检；运行中的查询标签拒绝直接关闭并提示。
   `set_sql()` 与保存成功后清除未保存标记。
3. **命令面板收口**：`command_service.py` 增加稳定命令 ID、受控常用项、内存
   最近使用（最多 5 条）、分类/分区元数据；`command_palette.py` 在空查询时按
   Frequent → Recent → Actions → Tables → Navigation → Connections 分区绘制
   表头，连接管理动作排在 Connections 末尾；搜索仍按原 `_score` 与稳定顺序，
   保留键盘语义、单击执行、破坏性动作确认与 200 行上限。
4. **英文 i18n 收口**：`main_window_menu.py` 的 13 个编辑动作、4 个主题动作、
   最近连接/最近 SQL/主题/布局/SQL 示例库等容器改为 i18n 键；动态菜单空态、
   窗口/标签前缀、托盘菜单、SQL 示例标题与工具分组图标匹配同步本地化；语言
   热切换会清理动态/备用菜单并重建示例菜单，避免旧语言动作残留。

## 2. 关键实现与文件

- 新增：`lightdb_studio/ui/query_context_bar.py`、
  `lightdb_studio/ui/main_window_context.py`、
  `lightdb_studio/ui/main_window_query_tabs.py`。
- 修改：`main_window.py`（混合接入、上下文栏安装、标签保护钩子、i18n 热切换）、
  `object_tree.py`（公开 `switch_database()`）、`sql_editor.py`（`set_sql()` 清除
  dirty）、`command_service.py`、`command_palette.py`、`main_window_menu.py`、
  `ai_examples.py`、`theme.py`（上下文栏 QSS）、`i18n.py`。
- `main_window.py` 4438 行（预算 4500）；关闭标签/上下文栏逻辑位于独立 mixin。
- 上下文栏数据库列表按连接缓存 `get_databases()` 结果；数据库为空时显示
  “未选择数据库/请选择数据库…”并允许从下拉框直接切换。
- 标签保存复用原 `_save_sql_file()`（仍走“另存为”对话框，未引入路径记忆）；
  未保存/运行中预检逻辑复用 `_ask_query_close_choice()` 钩子，便于测试与后续
  替换对话框。

## 3. 自动化测试

- 新增 `tests/test_command_palette_4_5_0.py` 11 项：中英文首屏排序、连接管理
  置底且可搜索、分类/分区显示、搜索排序不变、常用/最近上限与去重、连接/表
  提升上限、语言切换 ID 稳定、200 行上限、键盘/单击执行等。
- 新增 `tests/test_query_tabs_4_5_0.py` 7 项：输入即脏、`set_sql` 保持干净、
  取消/放弃关闭、保存后关闭并落盘、关闭其他/全部预检取消、运行中标记与拒绝
  关闭、热切换保留标记、`closeEvent` 取消后窗口保留/放弃后关闭。
- 新增 `tests/test_query_context_bar_4_5_0.py` 3 项：连接/库/环境下拉、
  `analytics` 切库后状态栏与标签提示同步、环境切换应用连接与库、按钮随
  编辑/选区/busy 状态启用及执行回调。
- 新增 `tests/test_i18n_cleanup_4_5_0.py` 3 项：英文命令面板 0 条 CJK、
  示例菜单全英文、语言热切换后动态动作不残留旧语言。
- 新增/扩展专项合跑（6 个测试文件，4 个新文件 + 既有 shell 两文件）：
  **38 passed**（31.16s，`_analysis_tmp/v450_new_all2.log`）。
- GUI/对象树 26 文件 + 4 个新测试文件回归：**336 passed**（420.21s，
  `_analysis_tmp/v450_broad2.log`）。
- 全量：**2389 passed, 50 skipped, 1 xfailed, 0 failed**（1953.95s / 32:33，
  1 条既有 test_mysql_connect 返回非 None 警告；`_analysis_tmp/full_pytest_v450_1.log`）。
- `tests/test_query_tabs_4_5_0.py` 加入 `closeEvent` 用例后单独复跑 **7 passed**
  （`_analysis_tmp/v450_tabs2.log`）。
- 静态门禁（里程碑阶段，版本仍为 4.4.0）：`main_window=4438/4500`、0 硬编码
  UI 中文、无深色字面量、docs/claims/11 张英文基线/6 张 Shell 基线全部通过。
- 视觉基线：Shell 6 张与英文 11 张全部重拍并更新 manifest（上下文栏使主窗
  布局变化；英文主页截图仍隐藏上下文栏）。

## 4. 真实桌面复盘

使用最终工作树源码（Medium ISE 派生进程、独立 profile、8898 演示库副本）
在真实桌面复核（窗口标题仍为 `LightDB Studio v4.4.0 - 本地 Demo`）：

- **上下文栏**：可访问文本出现“连接/数据库/环境”，右侧 6 个执行按钮可见
  （执行、执行选中、执行当前语句、EXPLAIN、取消当前查询、格式化 SQL）；
  连接显示 `本地 Demo`，数据库为“请选择数据库…”，环境为“开发环境”。
- **Ctrl+K 首屏**：打开 720×520 命令面板，共 `136 项`；首屏按“常用/操作”
  分区展示 新建查询、设置…、执行、打开表 demo_customers、打开表 demo_orders，
  连接管理动作不再占据首屏。截图：[首屏](screenshots/gui_acceptance/v4.5.0_palette_first_screen.png)。
- **查询标签**：`Ctrl+N` 新建查询标签后输入 `SELECT 1`，当前标签显示
  `● 查询`；`Ctrl+W` 弹出“未保存的查询”三选一对话框（保存/放弃/取消）；
  点“取消”后标签与 `●` 标记保留，再次 `Ctrl+W` 点“放弃”后标签关闭、其余
  标签保留。截图：[关闭保护](screenshots/gui_acceptance/v4.5.0_close_guard.png)。
- 证据日志：`_analysis_tmp/ui_450_review2.txt`（最终有效复跑；首次脚本受
  ISE 焦点/溢出菜单干扰，结果不作为证据）。主窗口截图：
  [上下文栏](screenshots/gui_acceptance/v4.5.0_context_bar_main.png)。
- 未在真实桌面点选数据库/环境下拉（仅由自动化测试覆盖）；Win32 截图按窗口
  裁剪，OS 输入法浮层遮挡的状态栏小区域用同类干净状态栏回填。

## 5. 发现、边界与后续

- 上下文栏当前提供的是**选择器**（连接/库/环境）而非完整“工作区设置中心”；
  环境管理仍走原环境管理对话框；数据库列表在连接切换时 `get_databases()`
  同步读取一次并缓存，网络慢时可能需要后续改为后台加载。
- 当前数据库选择只刷新状态栏/tooltip/schema 缓存，不强制同步对象树选中节点；
  对象树仍以用户当前选中项为准。后续可补“活动库节点高亮”。
- 标签保存没有记录文件路径，每次保存仍弹“另存为”；没有“全部保存”与
  自动恢复未保存会话；`_close_all_tabs()` 清空最后一个查询后标记干净。
- 命令面板最近使用是窗口内内存状态，不跨重启持久化；常用项为固定策略
  （新建查询/设置/执行 + 最多 1 个非当前连接 + 最多 2 张表）；被提升的命令
  不会重复出现在 Recent 区。
- 英文 i18n 已覆盖命令面板可见动作与动态菜单；工具分组子菜单等少量容器
  仍可能有中文（不进入命令面板），可后续继续清理。
- 对象浏览器、结果区状态统一、上下文栏数据库后台加载与最近使用持久化
  留到 4.6.0。
- 发布（2026-12-30）：升版到 4.5.0，完成构建、安装/升级、打包版真实桌面与
  三次顺序全量后发布；发布验收见
  [RELEASE_ACCEPTANCE_4.5.0_2026-12-30](RELEASE_ACCEPTANCE_4.5.0_2026-12-30.md)。
