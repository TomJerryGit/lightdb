# LightDB 4.4.0 发布说明（2026-12-30）

**类型**：beta 视觉/体验版本（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.4.0 是 GUI 壳层与设计系统里程碑一：统一设计 token、图标与基础组件，隐藏
传统菜单栏并用 Ribbon + F10/菜单按钮保留完整菜单能力，状态栏与查询标签
改为语义化组件，重做 `Ctrl+K` 命令面板，并建立 Shell 截图基线。

## 1. 设计系统与基础组件

- `lightdb_studio/ui/theme.py`：扩展间距/圆角/字号/字重/图标/动效/chip/
  button token；`dark`、`light`、`navicat`、`highcontrast` 四个主题补齐
  `surface`、`border_strong` 与 success/warning/danger/info/neutral 语义色
  （Navicat 白底与 `#1677ff` 主色保持不变）。
- 新增 `lightdb_studio/ui/design_system.py`：`IconButton`（SVG 图标、tooltip、
  可访问名、`role=iconButton`）、`SearchField`（前置搜索图标、清空按钮）、
  `StatusChip`（五档语义色，QSS property 驱动）。
- 新增 `search.svg`、`menu.svg`、`more.svg`、`command.svg`、`close.svg`；
  对象树工具条、备用菜单入口、状态栏 `Ctrl+K` 入口与命令面板关闭按钮开始
  复用统一组件，主题切换时刷新图标颜色。
- QSS 统一图标按钮、状态 chip、搜索框、状态栏、菜单、tooltip、标签页选中/
  悬停/关闭按钮、按钮变体与命令面板样式。

## 2. 去重主入口与快捷键

- `main_window_menu.py`：菜单栏构建完成后默认隐藏；Ribbon 分类条继续作为
  主入口，完整菜单通过工具栏右上“菜单”按钮或 F10 打开。
- 新增 `_register_window_shortcuts()`，把带快捷键的叶子 `QAction` 注册到
  窗口，并在菜单构建后与插件 action 安装后调用，隐藏菜单栏后 `Ctrl+K`、
  `Ctrl+N`、`F5` 等仍按 WindowShortcut 生效。
- 备用菜单叶子项直接复用原始 `QAction`，保留快捷键提示、启用与勾选状态；
  命令面板不会因为打开过备用菜单而出现重复条目。
- 菜单仍以 `QMenuBar` 动作为唯一数据源；命令面板逻辑移入
  `command_service.py`，主窗 `main_window.py` 4425 行（预算 4500）。

## 3. 标签、状态栏与上下文

- 状态栏光标、数据库、连接改为 `StatusChip`；最右新增带图标的
  `Ctrl+K 命令` 入口。连接成功时连接 chip 为 success 语义，显示
  `已连接: 名称 @ host:port`；未连接/未选库为 neutral。
- 查询标签 tooltip 同步连接名与库名；数据编辑器标签 tooltip 改用
  `tab.data_tooltip` i18n 键。
- 对象树新增 `database_switched` 信号，在展开数据库、展开过程/函数/触发器/
  事件目录、打开表与右键切换数据库时发出；主窗口刷新状态与查询标签
  tooltip，并在需要时刷新 schema 缓存。
- schema 缓存按 `(name, host, port, user, database)` 作用域校验，避免把
  A 连接或旧库的表命令用于 B 连接/新库；新增 `_schema_snapshot_for_current()`。
- 错误状态使用主题 `danger_fg`；语言切换通过统一刷新函数更新状态栏、
  备用菜单按钮与命令入口。

## 4. Ctrl+K 命令面板

- 无边框对话框（720×520），标题 + 关闭按钮、`SearchField`、自定义委托
  双行列表（标题/副标题/快捷键 chip）、空态、底部提示与条目数。
- 支持中英文、副标题、关键词、快捷键与分类匹配；↑/↓/Enter/Esc 与单击执行；
  无结果时隐藏列表显示空态；列表最多渲染 200 行，计数与渲染结果一致。
- `command_service.py` 从启用的叶子 `QAction` 构建命令，跳过菜单容器、
  去重、剥离 emoji、合并与标题相同的 tooltip；ASCII 关键词让中文界面可用
  `settings/preferences` 命中“设置…”，`run execute` 命中执行类命令。
- 追加当前连接/当前库作用域内的 schema 表命令（最多 200 张表，非阻塞缓存
  读取；缓存未就绪或作用域不匹配时不列出）、连接切换与分类切换命令。
- 真实桌面演示库初始 136 项；“表”分类下 129 项（计数随启用动作与连接/
  表上下文变化）。

## 5. Shell 截图基线

- 新增 `docs/screenshots/shell/` 6 张：浅色主窗 100%/125%/150%、深色主窗
  100%、命令面板浅色/深色 100%，Schema `lightdb-shell-screenshots/1`。
- `scripts/capture_shell_baselines.py` 逐用例独立进程抓图；
  `scripts/check_shell_baseline.py` 校验 schema、文件集合、SHA256、宽高与
  字节数；CI 增加 Shell 基线步骤（`--pixel` 人工对比未纳入 CI）。
- 因菜单栏隐藏、状态栏 chip 与主题样式变化，原有 11 张英文截图基线全部
  重拍并更新 manifest。

## 6. 复核后补修的缺陷

- `_on_tab_changed` 在状态栏重构时误删局部 `conn`，切换到 Ribbon“表”
  分类会抛 `UnboundLocalError`；已恢复取当前连接并补回归。
- 备用菜单克隆动作导致打开 F10 后命令面板重复；改为复用原始动作。
- 命令面板表命令原先读取无作用域 schema 缓存；已改为连接/库作用域匹配
  才返回，并在切库/环境/打开表切库时刷新。
- 数据库 chip 原先只在右键切库时刷新；补齐展开库与打开表等路径的统一
  刷新。
- 面板计数与实际渲染行数不一致、数据编辑器标签 tooltip 硬编码中文；已修。

## 验证摘要

```text
全量（发布候选，3 次顺序运行均 0 failed）：
  2365 passed / 50 skipped / 1 xfailed（28:18 / 27:32 / 26:37；
  每轮 1 条既有 test_mysql_connect 返回非 None 警告）
GUI/对象树相关 26 个文件：313 passed（393.88s）
新增测试：15 项（test_ui_shell_4_4_0.py 11、test_shell_baseline.py 3、
  test_object_tree_state.py +1）
Shell 截图基线：6 张；英文截图基线：11 张
架构门禁：OK（main_window=4425/4500）
i18n 门禁：0 条硬编码 UI 中文；主题硬编码：无深色样式字面量
发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（未签名 WARN）
完整安装（4.4.0 clean）：真实安装器 10 项全 PASS（20.0s，
  DisplayVersion=4.4.0）
完整升级（4.3.0 → 4.4.0）：真实安装器 11 项全 PASS（30.08s，
  DisplayVersion=4.4.0）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.4.0.exe` | 63,414,480 B | `7E961869F4D4CF49422468721F7D76D82BCD2E218A7456FC7FF5380DA30AAB8A` |
| `dist/release/LightDB-Studio-4.4.0-win64.zip` | 88,238,094 B | `9E676554369B560DED3CCBEAD74A79F67BC9DFF9181B6209839413D69F26AF78` |
| `dist/release/lightdb_studio-4.4.0-py3-none-any.whl` | 1,741,161 B | `9DF9E780A8F24F1BEB4D9C22446200165BA3CC6621D5DF231B34306BC503BB02` |

同一 Release 附 `release_manifest.json` 与 `SHA256SUMS`；安装包未签名
（Authenticode: NotSigned），SmartScreen 可能提示。

## 真实桌面验收

真实桌面复盘（升版前工作树源码）与修复后复验见
[GUI 验收与复盘](GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30.md) §6。

发布打包版（4.4.0，Medium 临时副本 + 独立 profile，8898 演示库副本）真实
桌面验收：

- 窗口实际标题为 `LightDB Studio v4.4.0 - 本地 Demo`，自动连接成功，对象树
  显示 `本地 Demo`、`default`、`information_schema`；
- `Ctrl+K` 打开命令面板，输入 `settings` 过滤为 `1 项`，`Enter` 打开设置，
  `Esc` 关闭；
- `F10` 打开 8 个顶级菜单；
- 点击 Ribbon“表”分类后标签为 `['查询', '表']`，表清单显示
  `demo_customers`、`demo_orders`、`demo_products`（3 张表）。

打包版桌面截图（窗口裁剪；命令面板截图右下角被系统输入法浮条遮挡的状态栏
区域用同一会话主窗口抓图回填）：[主窗口](screenshots/gui_acceptance/v4.4.0_pkg_main.png)、
[命令面板](screenshots/gui_acceptance/v4.4.0_pkg_command_palette.png)、
[搜索 settings](screenshots/gui_acceptance/v4.4.0_pkg_command_palette_search.png)、
[设置对话框](screenshots/gui_acceptance/v4.4.0_pkg_settings.png)、
[表清单](screenshots/gui_acceptance/v4.4.0_pkg_table_list.png)。
验收日志：`_analysis_tmp/gui_440_review.txt`。

## 已知边界

- 本版只完成 v4.4.0 里程碑一；查询工作区上下文栏、查询标签 dirty/运行状态
  与关闭保护、命令面板常用/最近排序与分类显示、英文界面旧菜单动作 i18n
  已列入 4.5.0（范围已确认）。
- 传统菜单栏默认隐藏；F10/“菜单”按钮打开的备用菜单保留完整动作与快捷键
  提示，但分组标题沿用旧行为去掉 `&` 助记符。
- 命令面板表命令来自异步 schema 缓存，外部会话的 DDL 不会立即反映；需
  重连/应用内 DDL/切库刷新。
- 对象浏览器信息架构与结果区状态未在本版改动。
- 安装包仍未签名；代码签名需外部证书。
