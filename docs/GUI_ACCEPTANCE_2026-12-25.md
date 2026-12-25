# LightDB Studio v4.1.0 真实桌面验收（2026-12-25）

**结论**：4.1.0 的“默认工作区收敛”在真实 Windows 桌面上通过主流程验收：
unconnected start page → 最近连接 → 连接 → Query → Ctrl+Enter → 10 行结果；
以及重启后的 start page 最近查询入口。v4.1.0 为 **未签名 beta**。

## 环境与方法

- 可执行文件：`dist/studio/LightDB-Studio/LightDB-Studio.exe`（v4.1.0，真实桌面窗口
  1852×1019，Windows 交互桌面，通过 CUA 读取 UIA 树并操作）。
- 数据服务：本地 `python -m lightdb.main --mode single --host 127.0.0.1 --port 8898
  --data-dir data_demo --allow-empty-password`（验收后停止，端口已确认未监听）。
- 用户配置先备份到 `_analysis_tmp/g4_cfg_backup/`（settings.json、ui_layout.json、
  history.json），验收期间临时设置 `auto_connect=false`、`language=en_US`、
  `theme=dark`。验收后逐字节恢复并核对 SHA256：
  - settings.json `D6D46C19107CBCF8AC2864F8EE2432649747330F4E96ABC4E5B48D5AFD1015B3`
  - ui_layout.json `577855590A568B6C0AB6FA63BC49BBBA4441170207C7D58AC4687B5DEA1ABDDA`
  - history.json `BCA562BBE311BA161D20F1DF4FD7551E7313A0D38EE6572A1A344ED7323248C5`
- 说明：验收最初用 PowerShell `Set-Content -Encoding UTF8` 写设置，产生 UTF-8 BOM，
  Studio 的 `json.load` 回退默认并弹出首次向导；已改用 Python 写无 BOM JSON 后重试，
  不属于产品缺陷。

## 实测步骤（均以 UIA 状态/截图为据）

### 1. 未连接首屏 = 起始页（PASS）

- Title `LightDB Studio v4.1.0`，状态 `Ready` / `Ln 1, Col 1` / `Disconnected`。
- UIA 出现 `Start page`、标题、说明、`New Connection...`、`New Query`、`Browse Tables`
  三个按钮；Recent connections 列出 `本地 Demo · 127.0.0.1:8898` 与
  `生产 · 127.0.0.1:8898`；Recent queries 为空态文案。
- 此时没有 Object Browser、没有右侧工具面板；Ribbon 的 NavicatCategoryBar 仅有
  `Connect`、`Tables`、`Query` 三个可见分类，加暴露 `»` 的 More 按钮。
- 截图：[v4.1.0_start.png](screenshots/gui_acceptance/v4.1.0_start.png)

### 2. 点击“本地 Demo”最近连接 → 工作区（PASS）

- 一次 UIA Invoke 后：窗口标题带 `- 本地 Demo`，状态栏 `Connected`；
  Object Browser 恢复并出现连接 `本地 Demo`、`default`、`information_schema`；
  Query tabs 出现，编辑器就绪。
- 右侧工具面板仍未出现（默认折叠）；Ribbon 仍只有三个主分类 + `»`。
- 截图：[v4.1.0_connected.png](screenshots/gui_acceptance/v4.1.0_connected.png)

### 3. 查询与结果（PASS）

- 在 SQL 编辑器写入
  `SELECT id, name, city FROM demo_customers ORDER BY id LIMIT 10`，
  焦点回到编辑器后按 **Ctrl+Enter**。
- 状态栏：`Done (497.9 ms) · 10 rows`；结果区出现
  `10 row(s) returned`、`497.92 ms`、CSV / JSON / SQL 三个导出入口，
  表格列 `id`、`name`、`city`，首行 `1 / 张伟 / 北京`。
- 截图：[v4.1.0_result.png](screenshots/gui_acceptance/v4.1.0_result.png)
  （此截图的编辑器/结果高度比例来自用户原有 `query_editor_result` 拖拽比例
  0.842832 / 0.157168；新用户的默认分栏另见“指标”）。

### 4. 经典分类开关（PASS）

- View → Show All Categories 在真实桌面切换后，UIA 立即读到 10 个分类按钮：
  Connect / Users / Tables / Views / Query / Reports / Backup / Schedule / Model / Tools。
- 该开关会写入设置 `ribbon_compact=false`（验收后已还原为原 settings 文件）。
- 未在真实桌面单独截图；UIA 树证据如上。

### 5. 重启后的最近查询（PASS，带说明）

- 查询后 packaged 进程结束时，用户目录 `history.json` **没有**写入
  （原文件 mtime 未变、条目仍为空）。该现象不在本轮 GUI 布局改动范围；
  `tests/test_studio_async_query.py` 等历史持久化断言仍通过，未在本轮定位原因。
- 为验证 start page 的最近查询渲染/点击，按刚执行的 SQL 手工写入一条符合
  `QueryHistory` 结构的记录后重启（已从备份还原原 history.json）：
  - UIA 的 Recent queries 出现 `SELECT id, name, city FROM demo_customers
    ORDER BY id LIMIT 10` 按钮；
  - 点击后 Query tab 打开，编辑器文本即该 SQL，之后可执行。
- 截图：[v4.1.0_recent_query.png](screenshots/gui_acceptance/v4.1.0_recent_query.png)

## 指标与门禁（本轮实际值）

| 项 | 结果 |
|---|---|
| 1366×768 / 全新 `query_editor_result` 默认分栏 | 编辑器高度 **312px**（旧默认 218px，目标 ≥300px） |
| 起始页快捷入口 | New Connection / New Query / Browse Tables；最近连接、最近查询、空态引导 |
| 右栏默认 | 折叠；`right_dock_visible` 默认 false，可展开并记忆，Reset 回默认（自动测试） |
| Ribbon 默认 | 连接 / 表 / 查询 + More；经典全部分类开关实测可展开 |
| 高级入口 | Tools → `高级 / 实验室`（英文 `Advanced / Lab`），Agent 对话入口；不新增 AI 功能 |
| 架构 | `check_gui_architecture.py`：main_window=4412/4500，OK |
| i18n | `check_ui_i18n.py`：0 条硬编码 UI 中文，OK |
| docs / claims | OK |
| 英文截图基线 | 11 张；`check_screenshot_baseline.py` 通过（main_window 现为起始页） |
| 安装载荷冒烟 | silent_install / installed_exe / exe_smoke PASS |
| 发布校验 | PASS（未签名 WARN 1） |

**动作数/耗时（不夸大）**：已启动且自动连接时，键入 SQL + Ctrl+Enter 即出结果（2 个
主动动作）；从未连接起始页点最近连接后键入 + 执行（3 个主动动作）。真实桌面观感
远低于 60 秒，但没有用秒表做正式 SLA 计时；高级功能 `More → 分类 → 动作` 的
逐项动作数没有做穷举计数。

## 全量回归

- 首次 v4.1.0 全量（2026-12-25 10:xx）：**2309 passed, 50 skipped,
  1 xfailed, 2 failed**。失败为测试未适配新默认：
  `test_gui_mouse_lifecycle.py::test_main_window_internal_splitter_drag_changes_sizes`
  （起始页隐藏 tabs，需先新建查询）与
  `test_workspace_home.py::test_recent_connections_and_queries_are_rendered`
  （共享测试 HOME 的历史记录未清空导致 count=3）。两者均已修测试适配。
- 修复后最终全量（2026-12-25 10:30–11:10，`_analysis_tmp/full_pytest_v410_final.log`）：
  **2312 passed, 50 skipped, 1 xfailed, 1 warning, 0 failed（2363 用例，
  27:31）**。50 个 skip = 45 个环境/依赖 skip + 5 个多进程原语 skip
  （workspace-write 沙箱无法用 multiprocessing）。1 xfailed 为原有。
- 本轮实际完整全量跑了 2 次（一次失败后修复、一次通过）；**没有**按
  G7-2 字面要求连续 3 次全部通过，不宣称 G7 全项通过。
- 定向：`tests/test_workspace_home.py` 9 passed；G4–G6 相关 GUI 集合多轮
  （100 / 122 / 97 passed 等）；G7 门禁：架构 4412/4500、i18n 0 条、
  claims/docs/11 张英文截图基线均通过。

## 未在真实桌面逐项完成 / 遗留

- G7-1 的“纯键盘连接→查询→结果→导出”整链未在真实桌面逐键走完：本轮键盘实测
  为编辑器内 Ctrl+Enter 执行成功；起始页/Tab 顺序/accessibleName 已由
  `tests/test_workspace_home.py` 与 `test_gui_focus_order.py` 覆盖，
  CSV/JSON/SQL 导出按钮已出现在结果区但未逐个点击保存。
- 125% / 150% 缩放的桌面逐项检查未完成；本轮有默认 1852×1019 与 1366×768
  offscreen 尺寸/高度测量。
- 右栏展开/记忆、Reset Layout、Show All Categories 的自动断言已通过；
  真实桌面只单独点了 Show All Categories，未逐个点击 Reset/Hide panel。
- 4.1.0 没有重新跑完整安装/升级向导；最近通过记录仍是 4.0.8。
- 真实桌面截图中分类/工具栏图标显示为白色占位方框（英文离屏基线图标正常），
  未在本轮定位；文本、UIA 与功能不受影响。
- 上述未走查项与 packaged history.json 写入疑点建议在 v4.1.1 补充；
  4.1.0 以未签名 beta 发布。

## v4.1.1 复核更正（2026-12-25）

- `history.json` 未写入复查为验收环境写权限问题：同轮 CUA 启动的
  Studio 的 `settings.save()`（Show All Categories 的 `ribbon_compact`）
  也未落盘；`test_studio_async_query.py` 的 history 持久化断言通过。
  不再将它列为已证实的产品缺陷；仍未在可写 packaged 环境单独复核。
- 图标占位方框已定位（spec 放错 SVG 目标路径）并在 4.1.1 修复；真实桌面
  4.1.1 已显示正常图标。
- 4.1.1 已对 125%/150% 缩放、纯键盘连接→查询→结果→导出做实际走查，
  见 [GUI_ACCEPTANCE_V4.1.1_2026-12-25](GUI_ACCEPTANCE_V4.1.1_2026-12-25.md)。
- 4.1.1 的完整安装/升级烟测被 DSH 会话 HKCU 写权限 Error 5 阻止
  （无残留），`--smoke-payload` PASS；完整交互安装/升级最近通过仍是 4.0.8。
