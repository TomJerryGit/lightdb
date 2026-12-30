# LightDB Studio v4.4.0 里程碑一验收与复盘（2026-12-30）

> 版本状态：本里程碑随后按用户决定作为 **v4.4.0** 正式发布（2026-12-30）。
> 本文记录里程碑实现与升版前的真实桌面复盘；复盘时工作树版本仍为 4.3.0，
> 源码桌面截图标题因此为 `LightDB Studio v4.3.0`，属于历史证据。发布打包版
> 验收与最终产物见 [RELEASE_ACCEPTANCE_4.4.0_2026-12-30](RELEASE_ACCEPTANCE_4.4.0_2026-12-30.md)。

本期批准范围：设计 token + 图标/基础组件 + 去重主入口 + 标签/状态栏 +
Ctrl+K 命令面板 + 截图基线；完成后用真实桌面截图和键盘路径复盘，再确定
4.5.0 的具体范围。范围之外未做：结果区重做、对象浏览器交互改版、安装包
构建与发布。

## 1. 结论

- 统一 token/语义色、3 个基础组件和 5 个 SVG 图标已落地；对象树工具条、
  备用菜单入口、状态栏和命令面板开始复用同一套组件。
- 传统菜单栏默认隐藏，Ribbon 分类条 + 工具栏“菜单”按钮（F10）成为唯一
  可见主入口；窗口级快捷键注册保证隐藏菜单栏后快捷键仍生效。
- Ctrl+K 命令面板改为无边框、可搜索、带空态的双行列表；真实桌面演示库下
  加载 **136 项**动态命令，`settings` → `设置...` → Enter 打开设置、Esc 关闭
  的纯键盘路径已走通。
- 6 张 Shell 视觉基线与 11 张英文截图基线已更新；新增 15 项测试，门禁全部
  通过；全量回归结果见 §5。
- 只读复核发现并修复了 5 类真实问题：`_on_tab_changed` 的未定义 `conn`、
  打开备用菜单后命令面板重复、表命令跨连接/旧库、切库后库 chip 不刷新、
  面板计数与数据编辑器 tooltip；已补回归并做真实桌面复验（§5.1、§6.4）。
- 复盘结论：**4.5.0 建议聚焦“查询工作区上下文 + 查询标签安全 + 入口收口”**
  （单一上下文栏、未保存/运行标签、命令面板首屏与英文文案），对象浏览器和
  结果区继续留到 4.6.0。依据与验收要点见 §8，待确认后实施。

## 2. 实现

### 2.1 设计 token 与主题

- `lightdb_studio/ui/theme.py`：
  - `DESIGN_TOKENS` 增加 `spacing.2xl=24`；圆角补齐
    `xs/sm/md/lg/xl = 2/4/6/8/12`；字号增加 `xl=18`；新增字重、图标尺寸
    （可点击 `button=16`、内联 `inline=14`）、动效、`chip` 和 `button` token。
  - `dark/light/navicat/highcontrast` 四个主题都补齐语义色：`surface`、
    `surface_alt`、`border_strong`、`success_*`、`warning_*`、`danger_*`、
    `info_*`、`neutral_*`；Navicat 浅色主题的白底与 `#1677ff` 主色保持不变。
  - 新增/统一 QSS：图标按钮、状态栏与命令入口、状态 chip、搜索框、菜单、
    tooltip、标签页选中/悬停/关闭按钮、主要/次要/幽灵按钮、命令面板。
- 主题硬编码门禁通过：未发现深色样式字面量；`check_theme_hardcodes.py` 无报错。

### 2.2 图标与基础组件

- 新增 `lightdb_studio/ui/design_system.py`：
  - `IconButton(QToolButton)`：本地 SVG 图标、tooltip、可访问名称、
    `role=iconButton` 属性、`refresh_icon()`；带 text 时为图文按钮。
  - `SearchField(QLineEdit)`：前置搜索 SVG 图标、清空按钮、`searchField`
    属性与可访问名称。
  - `StatusChip(QLabel)`：`chip=true`、`chipTone` 五档语义
    （neutral/success/warning/danger/info），`setTone()` 重新 polish。
- 新增 5 个 SVG：`lightdb_studio/assets/icons/` 下的 `search.svg`、
  `menu.svg`、`more.svg`、`command.svg`、`close.svg`；`tests/test_studio_icons.py`
  的必需图标清单同步扩展。
- 已接入位置：对象树过滤框（`SearchField`）、对象树新建/刷新按钮与“更多”
  按钮（`IconButton`）、工具栏“菜单”备用入口、状态栏 `Ctrl+K` 命令入口、
  命令面板关闭按钮；主题切换时刷新后代图标颜色。

### 2.3 去重主入口

- `lightdb_studio/ui/main_window_menu.py`：菜单栏构建完成后默认
  `setVisible(False)`；Ribbon 分类条继续承担主入口，完整菜单只通过工具栏
  右上角“菜单”按钮或 F10 打开（`_open_fallback_menu_for_keyboard`）。
- 新增 `_register_window_shortcuts()`：把带快捷键的叶子 `QAction` 注册到
  窗口，避免隐藏 QMenuBar 后 `Ctrl+K`、`Ctrl+N`、`F5` 等 WindowShortcut
  失效；`_build_menu()` 结束与 `_install_plugin_actions()` 之后各调用一次，
  覆盖插件后装的快捷键动作。
- QMenuBar 仍是动作/快捷键/F10 备用菜单的唯一数据源，没有另起一套菜单定义；
  `_fill_fallback_menu()`/`_copy_menu_actions()` 从 `main_window.py` 移入菜单
  mixin，`_open_command_palette()` 委托给命令服务。
- 备用菜单的叶子项直接复用原始 `QAction`（只重建分组子菜单），快捷键提示、
  启用/勾选状态与原动作一致；命令面板按对象遍历动作，因此打开备用菜单不会
  产生重复命令。分组标题沿用旧备用菜单行为去掉 `&` 助记符。
- `_menu_focus_action`（F10）从“聚焦隐藏菜单栏”改为触发备用菜单；工具栏
  “菜单”按钮改为 `IconButton('menu', ...)`。`main_window.py` 4425 行
  （架构预算 4500）。

### 2.4 标签与状态栏

- `lightdb_studio/ui/main_window_status.py`：`cursor_label`、`db_label`、
  `conn_label` 改用 `StatusChip`；状态栏最右新增带图标的
  `Ctrl+K 命令` 入口（`objectName=statusCommandHint`）。
- 新增 `_refresh_connection_status()` / `_refresh_status_context()`：
  连接成功时连接 chip 为 success、显示 `已连接: 名称 @ host:port`，数据库
  chip 显示当前库；未连接/未选库回到 neutral；查询标签 tooltip 同步连接名
  与库名。
- `object_tree.py` 新增 `database_switched = Signal(str)`，在展开数据库、
  展开过程/函数/触发器/事件目录、打开表及右键切换数据库这些会改动活动
  连接库的路径上发出；`MainWindow._on_database_switched()` 刷新连接/库 chip
  与查询标签 tooltip，并在 schema 缓存不属于当前连接/库时触发后台刷新。
- schema 缓存增加 `(name, host, port, user, database)` 作用域：后台写入前
  校验作用域未变，新增 `_schema_snapshot_for_current()` 只在缓存作用域与
  当前连接/库一致时返回；切换数据库、应用环境或打开表切换库后会失效/刷新，
  避免把 A 连接/旧库的表命令拿去 B 连接或新库上执行。
- `_on_tab_changed`、`_on_tree_current_changed` 也刷新状态；`_on_tab_changed`
  仍把当前连接传给表清单刷新。数据编辑器标签 tooltip 改用
  `tab.data_tooltip` i18n 键。
- 错误状态改用主题 `danger_fg`；`_retranslate_ui` 通过同一刷新函数更新
  状态栏、备用菜单按钮与命令入口，不再维护旧连接文案翻译分支。

### 2.5 Ctrl+K 命令面板

- `lightdb_studio/ui/command_palette.py` 重写：
  - 无边框 Qt 对话框（720×520，`commandPalette`），标题 + 关闭按钮、
    `SearchField`、自定义 `_CommandDelegate`（标题/副标题/快捷键 chip）、
    空态标签、底部提示与条目数。
  - 支持中英文、副标题、关键词、快捷键、分类匹配；↑/↓/Enter/Esc 与单击
    执行；`visible_titles()` 语义保持；无结果时隐藏列表显示空态。
- 新增 `lightdb_studio/ui/command_service.py`：
  - 从启用的叶子 `QAction` 构建命令，跳过分隔符与**菜单容器**，按
    `(title, shortcut)` 去重，剥离 emoji；与标题相同的 tooltip 不再重复
    显示为副标题。
  - ASCII 关键词表让中文界面可用 `settings/preferences` 找到 `设置...`、
    用 `run execute` 找到执行类动作等。
  - 追加当前连接/当前库作用域内 schema 缓存中的表命令（缓存上限 200 张，
    非阻塞读取；作用域不匹配或缓存未就绪时不列出）、连接切换命令以及
    `用户/报表/备份/计划/模型` 分类切换命令。
  - 列表最多渲染 200 行，底部计数按实际渲染行数显示，避免筛选结果很多时
    “计数大于可点击条目”。
  - 真实桌面演示库下共 **136 项**；无连接的 Shell 截图基线为 **121 项**
    （数量随连接、表数量变化）。
- `i18n.py` 新增 `palette.*`、`status.database_context`、`status.no_database`、
  `status.command_hint*`、`tab.query_tooltip`、`tab.data_tooltip`、
  `menu.not_built` 等中英文键；
  工具栏菜单提示更新为“主菜单（F10）/Main menu (F10)”。

## 3. 截图基线

新增 `docs/screenshots/shell/`，Schema `lightdb-shell-screenshots/1`，
每张 PNG 记录 SHA256、宽高和字节数：

| 文件 | 主题 | 比例 | 尺寸 |
|---|---|---:|---:|
| `main_window_light_100.png` | Navicat 浅色 | 100% | 1440×900 |
| `main_window_light_125.png` | Navicat 浅色 | 125% | 1800×1125 |
| `main_window_light_150.png` | Navicat 浅色 | 150% | 2160×1350 |
| `main_window_dark_100.png` | 深色 | 100% | 1440×900 |
| `command_palette_light_100.png` | Navicat 浅色 | 100% | 720×520 |
| `command_palette_dark_100.png` | 深色 | 100% | 720×520 |

- 生成：`scripts/capture_shell_baselines.py`，每个用例独立进程启动
  `scripts/gui_screenshot.py`（`--workspace`/`--palette`/`--lang`/`--scale`），
  确保 `QT_SCALE_FACTOR` 在 QApplication 前生效；保存失败会显式抛错。
- 校验：`scripts/check_shell_baseline.py` 校验 schema、文件集合、SHA256、
  尺寸与字节数；`--pixel` 提供人工像素对比（未纳入 CI）。
- CI：`.github/workflows/ci.yml` 在英文截图基线步骤后新增
  `python scripts/check_shell_baseline.py`。本地已通过，CI 流水线待提交后运行。
- 原有 11 张英文截图基线因菜单栏隐藏、状态栏 chip 与主题样式变化全部重拍，
  `docs/screenshots/english/manifest.json` 已更新（Schema 不变）。
- 新增 `tests/test_shell_baseline.py` 3 项：manifest 与 PNG 一致、PNG 字节与
  manifest 一致、亮/暗与 100/125/150% 尺寸覆盖及背景亮度方向。

## 4. 静态门禁

最终改动后本地全部通过：

```text
[gui-arch] OK: main_window=4425 lines (budget 4500)
[ui-i18n] OK: 0 条硬编码 UI 中文 (baseline 0)
[docs] root=D:\lightdb_project version=4.3.0，版本/链接/发布说明一致
[claims] total=26 errors=0
check_theme_hardcodes：未发现深色样式字面量
[screenshots] OK: 11 English baselines
[shell-baseline] OK: 6 shell baselines
```

以上是里程碑结束时（升版前）的门禁输出；4.4.0 升版后的门禁与发布校验见
发布验收文档。

## 5. 自动化测试

- 新增 `tests/test_ui_shell_4_4_0.py` **11 项**：四主题语义 token 与 Shell
  QSS、组件属性/可访问名、隐藏菜单栏与 F10/窗口动作注册、切换“表”分类时
  表清单刷新、状态 chip 与标签 tooltip、`database_switched` 刷新状态与
  schema、命令服务跳过菜单容器且 `settings` 命中设置、备用菜单复用动作
  不产生重复命令、schema 缓存作用域匹配时才生成表命令、旧连接/旧库缓存
  被忽略、无边框面板/空态与 200 行计数。
- 新增 `tests/test_shell_baseline.py` **3 项**（见 §3）。
- `tests/test_studio_icons.py` 的必需图标清单扩展 5 个新图标。
- `tests/test_object_tree_state.py` 新增 **1 项**：展开库与右键切库均发出
  `database_switched`。
- GUI/对象树相关 26 个文件回归：**313 passed**（393.88s，
  `_analysis_tmp/ui_shell_broad2.log`）。
- 定向组合（shell、对象树状态、schema、编辑器树）：**57 passed**（15.23s，
  `_analysis_tmp/ui_shell_t6.log`）。
- 全量：**2365 passed, 50 skipped, 1 xfailed, 0 failed**（1636.23s / 27:16，
  含既有 `test_mysql_connect` 返回非 None 的 pytest 警告 1 条；主仓单进程
  顺序运行，日志 `_analysis_tmp/full_pytest_v440_m1_3.log`）。里程碑不是
  正式发布，因此未做发布要求的三次连续全量。

### 5.1 复核后补修的缺陷

- `_on_tab_changed` 在状态栏重构时删除了局部 `conn`，但仍调用
  `_table_list_widget.refresh(conn)`；切到 Ribbon“表”分类会抛
  `UnboundLocalError`。已恢复 `conn = self._get_current_conn()`，新增
  `FakeTableList` 回归用例，并在真实桌面复验（§6.4）。
- 备用菜单原实现克隆叶子动作；打开过一次 F10/菜单按钮后，命令面板会把
  克隆动作再次收集，导致 `settings` 命中 2 项。改为备用菜单叶子直接复用
  原始 `QAction`；回归验证反复重建备用菜单后命令列表不变，真实桌面 F10
  后搜索 `settings` 仍为 1 项（§6.4）。
- 命令面板的表命令原先读取无作用域的 schema 缓存，切换连接/数据库后可能
  列出并打开错误库的表。schema 缓存写入时校验作用域，
  `_schema_snapshot_for_current()` 只在连接与当前库匹配时返回；切库、应用
  环境或打开表切换库后后台刷新。新增跨连接/旧库不得生成表命令的回归。
- 数据库 chip 原先只在右键“切换数据库”时刷新；补齐展开库、展开过程/函数/
  触发器/事件目录、打开表与双击表等路径的 `database_switched` 发出，
  `MainWindow._on_database_switched()` 统一刷新状态，并在缓存作用域不匹配时
  刷新 schema。
- 面板底部计数改为按实际渲染行数（最多 200）显示；数据编辑器标签 tooltip
  改用 i18n 键 `tab.data_tooltip`。

## 6. 真实桌面复盘

### 6.1 环境与方法

- 运行 **工作树源码**（`pythonw -m lightdb_studio.app`），不是打包版；
  通过 PowerShell ISE 派生的 Medium 完整性后台进程启动，独立 Profile
  `LightDB_440_profile_084854`，只保留一条 `本地 Demo` 连接
  （127.0.0.1:8898）。服务端数据为 `data_demo` 的副本
  `_analysis_tmp/ui_review_data`（3 张表），原 `data_demo` 未修改。
- 键盘/截图脚本：`_analysis_tmp/ui_440_review.py`；最终证据日志
  `_analysis_tmp/ui_440_review.txt`。原始全屏抓图在 `_analysis_tmp/`（未入库）。
- 验收结束时已关闭 Studio 与 ISE、停止 8898 服务，端口释放，无残留进程。

### 6.2 键盘路径（真实桌面）

| 步骤 | 操作 | 结果 |
|---|---|---|
| 1 | 自动连接后按 `Ctrl+K` | 打开无边框命令面板；可访问树出现可见 Edit“命令面板” |
| 2 | 输入 `settings` | `136 项`过滤为 `1 项`，唯一结果“设置…”带 `Ctrl+,` 快捷键 chip |
| 3 | 按 `Enter` | 打开“设置”对话框，面板关闭 |
| 4 | 按 `Esc` | 设置对话框关闭，返回主窗口 |
| 5 | 按 `F10` | 打开完整备用菜单，8 个顶级菜单：文件/编辑/视图/查询/表/工具/窗口/帮助 |
| 6 | 按 `Ctrl+N`（快捷键探针） | 标签从 `['查询']` 变为 `['查询', '查询']`，隐藏菜单栏未影响快捷键 |

最终日志摘要：

```text
connected True
captured D:\lightdb_project\_analysis_tmp\ui_440_final_main.png (1850, 980)
ctrl_k_palette_visible True
settings_dialog_visible True
settings_dialog_closed True
captured D:\lightdb_project\_analysis_tmp\ui_440_final_after.png (1850, 980)
f10_menu_found True
f10_menu_items ['文件(F)', '编辑(E)', '视图(V)', '查询(Q)', '表(T)', '工具(O)', '窗口(W)', '帮助(H)']
captured D:\lightdb_project\_analysis_tmp\ui_440_final_f10_menu.png (115, 302)
DONE
```

备注：无边框命令面板与设置对话框不会出现在 UIA 的 Desktop 顶层窗口列表，
因此用可见子控件（Edit“命令面板”、设置对话框的“确定”按钮）与全屏抓图
确认；Enter 发到面板搜索框而不是主窗口。

### 6.3 桌面截图

以下图片来自真实桌面窗口；叠加层截图为全屏抓图后按窗口矩形裁剪，去掉
任务栏/桌面。两张命令面板截图的右下角被系统输入法浮条的 218×31px 状态栏
区域用同一会话、同一布局的主窗口抓图回填（对话框区域未改动）；设置对话框
截图未做回填。原始全屏抓图保留在 `_analysis_tmp/`。

![真实桌面：自动连接后主窗口](screenshots/gui_acceptance/v4.4.0_m1_desktop_connected.png)

![真实桌面：Ctrl+K 命令面板](screenshots/gui_acceptance/v4.4.0_m1_command_palette.png)

![真实桌面：搜索 settings 命中设置](screenshots/gui_acceptance/v4.4.0_m1_command_palette_search.png)

![真实桌面：Enter 打开设置对话框](screenshots/gui_acceptance/v4.4.0_m1_settings_via_keyboard.png)

![真实桌面：F10 备用菜单](screenshots/gui_acceptance/v4.4.0_m1_f10_menu.png)

### 6.4 修复后真实桌面复验（最终代码）

完成 §5.1 的修复后，重新启动工作树源码（新 Profile
`LightDB_440_profile_093524`，PID 20092，使用同一 8898 演示库副本）复验
受影响的路径：

- **Ribbon“表”分类（原 `UnboundLocalError` 回归）**：通过 UIA 调用“表”
  分类按钮后，标签页为 `['查询', '表']`，表清单显示 `demo_customers`（20 行）、
  `demo_orders`（60 行）、`demo_products`（10 行），应用无异常。截图：
  [修复后表清单](screenshots/gui_acceptance/v4.4.0_m1_postfix_table_list.png)。
  证据日志：`_analysis_tmp/ui_440_review_postfix.txt`。
- **备用菜单后命令面板去重**：先按 F10 打开再关闭备用菜单，再按 Ctrl+K；
  面板显示 `129 项`（当前停在“表”分类，启用动作数较查询页的 136 项少），
  输入 `settings` 过滤为 `1 项`。证据同上（`visible_texts_after_palette`、
  `visible_texts_after_settings`、`tabs_after_table_category`）。
- **未能完成的桌面复核**：尝试用 UIA ExpandCollapse 与元素双击展开对象树
  `default` 节点，脚本结束时该节点仍为折叠状态，未取得“展开库 → 状态栏
  库 chip 更新”的桌面证据（`_analysis_tmp/ui_440_review_expand.txt` 中
  `expanded_after_uia False`、`expanded_after_double_click False`）。该路径由
  §5 的 `database_switched` 状态刷新与对象树信号测试覆盖。复验期间还出现
  其他应用覆盖拍摄窗口的情况，因此只归档了干净的“表”分类截图；命令面板
  的干净桌面截图仍是修复前那一组（可见 UI 未变）。
- 复验后已关闭 Studio 与 ISE、停止 8898 服务，检查无残留进程与占用端口。

## 7. 复盘发现

### 7.1 已验证有效的部分

- 菜单栏隐藏后，Ribbon 分类条 + 右上“菜单”按钮的层级清楚；F10 与鼠标
  备用菜单入口保留完整菜单结构，真实桌面 8 个顶级菜单齐全。备用菜单叶子项
  复用原始 `QAction`，快捷键提示与启用/勾选状态随原动作，不再克隆。
- 隐藏菜单栏没有破坏窗口级快捷键：`Ctrl+K`、`Ctrl+N` 与 F10 均实际生效；
  菜单动作审计与 26 文件 313 项 GUI/对象树回归通过。
- 状态栏由“纯文本”变成可扫描的 chip（光标/库/连接）+ 显式 `Ctrl+K 命令`
  入口；连接状态有 success/neutral 语义，查询标签 tooltip 带上下文。
- 命令面板可纯键盘完成“打开 → 搜索 → 执行 → 返回”，空态与计数正确；
  搜索 `settings` 能跨语言命中中文“设置…”，中英混合关键词可用。
- 主题与 125%/150% 基线截图确认布局未溢出，浅/深色背景与 chip 语义色
  在四个主题中都有定义。

### 7.2 需要下一版处理的问题

1. **上下文入口分散，“库: 未选择”没有直接的选择入口。** 真实桌面自动连接
   （连接配置未指定默认库）后，对象树列出 `default`、`information_schema`，
   状态栏显示 `库: 未选择`。这在 MySQL 语义上并不错误（会话确实未选库），
   但用户没有一处可直接“选库/看当前库”的上下文入口，只能去对象树展开或
   右键切换；连接/库上下文只作为状态栏被动回显。同时 Ribbon 中的环境条显示
   `未选择环境`（Shell 基线无连接场景则显示 `开发环境`），与状态栏的库/连接
   上下文没有形成一条统一上下文。证据：`_analysis_tmp/ui_440_review.txt` 中
   `status_texts ['Ln 1, Col 1', '库: 未选择']`，以及主窗口截图；Shell 基线
   `main_window_light_100.png` 显示 `开发环境`。
2. **命令面板 136 项平铺，首屏被连接管理占据。** 未搜索时前 7 项为新建连接、
   编辑连接、复制连接、删除连接、导出连接、导入连接、新建查询；删除等低频/
   高风险动作在高频动作之前，设置、运行、打开表都在后面滚动才能看到。
   没有“常用/最近”或分类分组；`Command.category` 已有字段但列表未按分类展示。
3. **英文界面的命令面板暴露旧中文菜单动作。** 从源码核对，
   `main_window_menu.py` 中至少 17 个叶子 QAction 的标签仍直接写死为中文、
   未走 i18n：编辑菜单的撤销/重做/剪切/复制/粘贴/全选/查找/替换/跳转到行/
   注释/取消注释、复制当前行、上移一行、下移一行（13 项），以及主题子菜单
   的深色/浅色/Navicat 风格/高对比度（4 项）。命令面板收集所有启用的叶子
   动作，因此英文界面会看到中英混杂；`check_ui_i18n` 现有规则仍报 0，需要
   专门收口并加回归。
4. **查询标签缺状态与关闭保护。** 本轮只给标签补了 tooltip；代码中未发现
   编辑器 modified/dirty 跟踪，`_close_tab` 直接移除标签（仅保留“最后一个
   标签不可关闭”规则），`关闭其他/关闭全部`同样没有未保存提示。SQL 编辑器
   内容被关闭时存在静默丢失风险；运行中状态也只体现在全局状态栏，标签
   本身不可见。
5. **对象浏览器与结果区仍是旧交互。** 本轮未改动其信息架构：可见入口只有
   “过滤表名…”，列名搜索/仅当前连接搜索仍在 `⋯` 菜单；结果区空态/执行态/
   错误态未统一。属于下一阶段工作，不算回归。
6. **里程碑阶段版本标题为 v4.3.0。** 升版前真实桌面标题为
   `LightDB Studio v4.3.0 - 本地 Demo`；Shell 截图是源码 offscreen 渲染，
   不含标题栏版本。正式发布 v4.4.0 后由打包版复验（见发布验收文档 §5）。

### 7.3 本次限制

- 只运行了源码应用；未构建安装包、未跑安装/升级与发布校验。
- 全量只跑一轮（结果见 §5），未做发布要求的三次连续全量。
- 无边框面板与设置对话框的 UIA 顶层窗口不可见，验收依赖可见子控件 +
  全屏抓图 + 键盘输入；未对大表、断网/重连、多显示器做专项验收。
- 修复后复验时 UIA 未能驱动对象树 `default` 节点实际展开，因此“展开库后
  库 chip 更新”只有自动化测试证据；复验期间其他应用覆盖拍摄窗口，相关
  全屏抓图未归档。
- 命令面板的表命令来自异步 schema 缓存而非实时查询；外部会话执行 DDL 后
  不会立即反映，需重连/应用内 DDL/切库刷新缓存。
- 命令面板与状态栏在 125%/150% 下只做了 offscreen 基线截图，未在真实桌面
  高 DPI 显示器复核。

## 8. 建议的 4.5.0 范围（待确认）

建议把 4.5.0 定为 **“查询工作区上下文与入口收口”**，优先解决真实桌面复盘
中直接影响主流程的 4 件事；对象浏览器和结果区改造留到 4.6.0。

### 8.1 建议纳入 4.5.0

1. **查询工作区上下文栏（单一上下文）**
   - 在查询区提供一处可交互上下文：当前连接 / 当前数据库 / 当前环境，
     并把现有“环境条”和状态栏上下文合并为同一状态源；状态栏保留精简
     chip 作为回显，不再各自计算。
   - 连接配置或环境指定了默认库时，自动连接后显示实际生效的库；未指定默认库
     时，上下文栏明确显示“未选择数据库”并提供直接选择入口（可配置是否自动
     选中同名库/默认库），不再依赖去对象树里找库。切换库时，对象树、状态栏、
     查询标签 tooltip 与 schema 缓存（补全/表命令）同步更新。
   - 上下文栏右侧放执行组：运行全部 / 当前语句 / 选中、EXPLAIN、取消、
     格式化；复用现有 `_exec_current`、`_exec_statement`、`_exec_selection`、
     `_exec_explain`、`_cancel_action` 与快捷键（F5、Ctrl+E、Shift+F5 等），
     不新增重复动作；按连接/选区/运行状态显示禁用态与 tooltip。
   - 验收：真实桌面自动连接后，上下文栏明确显示当前库或直接提供选库入口；
     切换库四处（上下文栏、状态栏、标签 tooltip、对象树）一致；有选区/无选区
     分别执行正确；无连接或未选中时给出明确提示；F10 备用菜单和命令面板中的
     同名动作仍可用。
2. **查询标签状态与关闭保护**
   - 编辑器内容变化显示脏标记（dirty），执行中显示运行标记，结束后恢复；
     保存成功后清除脏标记。
   - 关闭当前/其他/全部标签、Ctrl+W 和退出应用时，对未保存标签提供
     保存 / 放弃 / 取消；保留“最后一个查询标签不可关闭”的既有规则；数据
     编辑器标签行为不扩大改动。
   - 验收：编辑后关闭弹三选一；放弃会关闭、取消会保留、保存后关闭；关闭
     其他/全部与退出路径一致；自动化覆盖上述分支。
3. **命令面板收口**
   - 首屏优先级：常用/最近命令（新建查询、设置、运行、切换连接、打开表等）
     排在前；新建/编辑/复制/删除连接等管理命令不再占据首屏首位，但仍可被
     搜索到；`Command.category` 参与显示（分类标题/标签）与匹配。
   - 保留全部命令的可检索性与现有键盘语义（↑/↓/Enter/Esc、单击）；不改写
     模糊匹配算法、不做拼音搜索；最近使用条目数设上限并持久化（若实现成本
     高可只做线程内最近使用，验收前明确）。
   - 破坏性命令（如删除连接/表）仍必须经过现有确认框，不因单击执行或键盘
     Enter 而跳过确认。
   - 验收：真实桌面首屏能直接找到新建查询与设置；搜索 `settings`/`设置`/
     表名/“运行”均正确；空态、计数、单条执行不回归。
4. **英文 i18n 收口（与 3 配套）**
   - 将命令面板暴露的旧硬编码叶子动作（编辑类 13 项：撤销、重做、剪切、
     复制、粘贴、全选、查找、替换、跳转到行、注释/取消注释、复制当前行、
     上移一行、下移一行；主题 4 项：深色、浅色、Navicat 风格、高对比度）
     迁移到 i18n 键；并顺带核对其他动态生成的子项（布局预设、最近 SQL、
     SQL 示例库等）。中文界面标签保持不变。
   - 新增回归测试：英文界面的命令面板标题/副标题中不得出现 CJK（过滤用户
     连接名、库名、表名等动态数据）；中文界面 `settings` 关键词仍命中设置。
   - 若英文菜单可见文字变化，同步重拍 11 张英文截图基线并更新 manifest。
5. **验证与交付**
   - 更新 `docs/screenshots/shell/` 6 张基线；跑架构/i18n/docs/claims/主题/
     截图门禁；完成全量回归；在真实桌面复核上下文栏、运行组、脏标记与关闭
     保护、命令面板首屏和英文面板。
   - 4.5.0 是否作为正式版本发布，待范围确认后按发布流程统一处理升版、打包、
     安装/升级验收与 tag；本文档不预先宣称 4.5.0。

### 8.2 建议推迟到 4.6.0

- 对象浏览器：可见的“列名/仅当前连接”搜索范围 chip、当前连接/数据库强调、
  行密度/缩进/图标精修、高频动作前移。
- 结果区：空/加载/错误态统一、结果上下文与执行上下文对齐、导出入口整理。
- 对话框级视觉迁移：把其余对话框/表格的魔法数与散落样式全面迁到 token
  （本轮只做 Shell 层）。
- 命令面板的模糊/拼音搜索、全量命令频率统计与个性化排序（先验证固定
  “常用/最近”是否足够）。
- 更深层的历史硬编码文案清理（本轮只清理命令面板和菜单可见动作）。
- 备用菜单分组标题的助记键（叶子动作已保留快捷键提示与启用/勾选状态；
  分组标题沿用旧实现去掉 `&`）。

### 8.3 不建议放进 4.5.0

- 新增大功能/新面板（AI、BI、运维等）或 Web/Desktop 功能对齐。
- 全量重写对象树模型、结果表模型或主题系统。
- 在没有打包与安装验证的情况下直接发布 4.5.0。

### 8.4 需要确认的问题

1. 是否认可上述 4 项作为 4.5.0 范围？还是希望缩小为“上下文栏 + 标签安全”
   两项，把命令面板/i18n 留到 4.6.0？
2. 4.4.0 是否以里程碑一当前状态作为正式版本发布（需要升版、打包、重拍
   标题相关证据并按发布流程验证），还是 4.4.0 继续做里程碑二？
