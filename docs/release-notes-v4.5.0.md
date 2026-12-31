# LightDB 4.5.0 发布说明（2026-12-30）

**类型**：beta 体验版本（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.5.0 聚焦“查询工作区上下文与入口收口”：在查询区顶部集中连接/数据库/环境
与执行动作；为查询标签补上未保存/运行中状态和关闭保护；收口 `Ctrl+K` 命令
面板的常用、最近与分区；清理英文界面中残留的旧菜单动作与动态菜单文案。
本版不修改数据库引擎，不新增面板，也不改变现有连接、布局与安装方式。

## 1. 查询工作区上下文栏与执行组

- 新增 `lightdb_studio/ui/query_context_bar.py` 与 `main_window_context.py`；
  在 workspace 顶部显示“连接 / 数据库 / 环境”三个选择器。
- 右侧执行组提供 6 个按钮：执行、执行选中、执行当前语句、EXPLAIN、取消当前
  查询、格式化 SQL；复用既有 `_exec_current`/`_exec_selection`/`_exec_statement`/
  `_exec_explain`/`cancel_running_query`/`_format_sql` 与原有快捷键，不新增
  重复动作；按连接、SQL 文本/选区与运行中状态更新启用态。
- 原 Ribbon 环境条隐藏（`env_bar` 对象保留兼容引用）；环境切换会选中关联连接、
  应用默认数据库，并刷新状态栏、上下文栏与 schema 缓存。
- 对象树新增公开 `switch_database()`；上下文栏切换数据库时更新状态栏、查询
  标签 tooltip 与 schema 缓存。数据库列表按连接缓存 `get_databases()` 结果，
  无库时显示“未选择数据库/请选择数据库…”。
- 上下文栏使用不挤压布局的尺寸策略，保持对象浏览器 dock 的原宽度与浮动行为。

## 2. 查询标签状态与关闭保护

- 新增 `main_window_query_tabs.py`；查询标签标题以 `● ` 表示未保存、以 `▶ `
  表示运行中，运行结束/失败/取消后恢复；语言热切换保留标记。
- `Ctrl+W`、关闭其他标签、关闭全部标签与窗口 `closeEvent` 都会先对未保存查询
  做“保存 / 放弃 / 取消”预检；选择“取消”则保留标签，选择“放弃”才关闭，
  “保存”走原另存为流程并清除未保存标记。
- 运行中的查询标签拒绝直接关闭，并提示先取消或等待完成；最后一个查询标签
  关闭后仍按原规则自动补一个新查询标签。
- `set_sql()` 与保存成功后清除未保存标记；数据编辑器标签的既有行为不在本版
  扩大改动范围。

## 3. 命令面板收口

- `command_service.py` 为命令增加稳定 ID，并记录内存中的最近执行（最多 5 条，
  本次窗口会话内有效，不跨重启持久化）。
- 空查询首屏按“常用 → 最近 → 操作 → 表 → 导航 → 连接”分区，由委托绘制分区
  表头；受控常用项为新建查询、设置、执行，加上最多 1 个非当前连接与 2 张
  已校验缓存的表；连接管理动作归入“连接”分区末尾。
- 所有命令（含连接管理）仍可被搜索；搜索排序继续使用原 `_score` 与稳定顺序，
  不做模糊/拼音改写。↑/↓/Enter/Esc、单击执行、破坏性动作确认与 200 行渲染
  上限保持不变；被提升的常用/最近命令不会重复出现。
- 新增分区 i18n 键；命令面板在英文界面显示英文分区标题与动作名。

## 4. 英文 i18n 收口

- 13 个编辑动作（撤销、重做、剪切、复制、粘贴、全选、查找、替换、跳转到行、
  注释/取消注释、复制当前行、上移/下移一行）与 4 个主题动作（深色、浅色、
  Navicat 风格、高对比度）迁移到 i18n。
- 最近连接、最近 SQL、主题、布局、SQL 示例库等菜单容器，动态菜单空态，窗口/
  标签前缀，托盘菜单与 SQL 示例标题同步本地化；备用菜单分组图标匹配兼容
  英文标题。
- 语言热切换会清理动态菜单与备用菜单中的旧语言动作并重建 SQL 示例菜单，避免
  英文面板残留中文动作；新增回归确保英文命令面板标题/副标题无 CJK（动态
  连接名、库名、表名除外）。
- 中文界面用词保持不变；英文界面重拍 `docs/screenshots/english/` 11 张基线。

## 5. 验证摘要

```text
里程碑代码（4.4.0 版本号阶段）：
  新增测试：24 项（palette 11、tabs 7、context 3、i18n 3）
  专项合跑（6 文件）：38 passed（31.16s）
  GUI/对象树 26 文件 + 新测试：336 passed（420.21s）
  单次全量：2389 passed / 50 skipped / 1 xfailed / 0 failed（32:33）
发布候选（升版 4.5.0 后）：
  连续 3 次全量均 2389 passed / 50 skipped / 1 xfailed / 0 failed
    （32:02 / 31:43 / 30:37；每轮 1 条既有 test_mysql_connect 返回非 None 警告）
  静态门禁：main_window=4438/4500；0 条硬编码 UI 中文；无深色样式字面量；
    docs/claims/主题/11 张英文基线/6 张 Shell 基线全部通过
  发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（未签名 WARN）
  wheel 隔离安装：lightdb-server --version → LightDB 4.5.0；
    lightdb-studio-web --help 正常；check_packaging PASS
  真实安装器（Medium ISE）：
    clean 安装 10 项全 PASS（21.13s，DisplayVersion=4.5.0）
    4.4.0 → 4.5.0 升级 11 项全 PASS（37.7s，DisplayVersion=4.5.0）
  打包版 4.5.0 真实桌面（Medium、独立 profile、8898 演示库副本）：
    标题 LightDB Studio v4.5.0 - 本地 Demo；上下文栏与 6 个执行按钮可见；
    Ctrl+K 首屏 129 项（新建查询/设置.../执行/打开表 demo_customers、demo_orders）；
    settings 命中 1 项打开设置；F10 8 个菜单；输入 SELECT 1 后标签 ● 查询，
    Ctrl+W 三选一，取消保留、放弃关闭；表分类 3 张表
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.5.0.exe` | 63,444,483 B | `19670E76B7F954643C6E45C2B95768390644C4CB497B01F37548898EBD037973` |
| `dist/release/LightDB-Studio-4.5.0-win64.zip` | 88,266,641 B | `6C57EE9206EA3E654C491687C51579FC9A7C0A2DE3FFC53BAAE20CC7973F60A3` |
| `dist/release/lightdb_studio-4.5.0-py3-none-any.whl` | 1,752,594 B | `692F5DD180FF26B8633C51F1F314179D2ADFD3D188D2297FDC86D51CF2A64E12` |

同一 Release 附 `release_manifest.json`（channel=beta、version=4.5.0）与
`SHA256SUMS`；安装包未签名（Authenticode: NotSigned），SmartScreen 可能提示。
`dist/studio/LightDB-Studio/LightDB-Studio.exe` 为 16,583,038 B（SHA256
`BE4AA4455603542BA5385E23B46318B3A5011AE3A143C14BAC726A0E827FE51A`）。

## 真实桌面验收

使用打包版 4.5.0（`dist/studio/LightDB-Studio` 经 Medium 完整性 ISE worker
复制到 `%LOCALAPPDATA%\Temp\LightDB_Studio_450_gui`、独立 profile、8898 演示库
副本）在真实桌面验收：

- 实际窗口标题 `LightDB Studio v4.5.0 - 本地 Demo`，自动连接成功；
- 查询上下文栏显示“连接/本地 Demo、数据库/请选择数据库…、环境/开发环境”，
  执行/执行选中/执行当前语句/EXPLAIN/取消当前查询/格式化 SQL 六个按钮可见；
- `Ctrl+K` 命令面板共 129 项，首屏常用区为新建查询、设置...、执行、打开表
  demo_customers、打开表 demo_orders，随后进入操作区；输入 `settings` 后命中
  1 项，Enter 打开设置、Esc 关闭；F10 打开 8 个顶级菜单；
- `Ctrl+N` 新建查询并输入 `SELECT 1` 后标签显示 `● 查询`；`Ctrl+W` 弹出
  “未保存的查询”保存/放弃/取消对话框；点取消保留标签与标记，再按 `Ctrl+W`
  点放弃后标签关闭；点击 Ribbon“表”分类后显示 3 张表；
- 打包版桌面截图：[主窗口](screenshots/gui_acceptance/v4.5.0_pkg_main.png)、
  [命令面板](screenshots/gui_acceptance/v4.5.0_pkg_command_palette.png)、
  [搜索 settings](screenshots/gui_acceptance/v4.5.0_pkg_palette_search.png)、
  [设置](screenshots/gui_acceptance/v4.5.0_pkg_settings.png)、
  [关闭保护](screenshots/gui_acceptance/v4.5.0_pkg_close_guard.png)、
  [表清单](screenshots/gui_acceptance/v4.5.0_pkg_table_list.png)。
  验收日志：`_analysis_tmp/gui_450_review.txt`。截图按窗口裁剪；命令面板与
  搜索 settings 截图中被系统输入法浮条遮挡的状态栏小区域用同一会话干净
  主窗口截图的对应区域回填，其余区域未改动。

## 已知边界

- 上下文栏的数据库列表在切换连接时同步读取并缓存，网络较慢的服务器可能造成
  一次可感知的停顿；后台加载留待后续版本。
- 当前数据库选择只刷新状态栏、查询标签 tooltip 与 schema 缓存，不强制改变
  对象树选中节点；对象树仍以用户当前选中项为准。
- 标签保存没有路径记忆，仍走“另存为”；没有“全部保存”或重启后恢复未保存
  查询；运行中的查询标签关闭保护依赖当前活动 worker 标记。
- 命令面板的常用项是固定策略；最近使用仅为窗口内内存状态，不跨重启持久化；
  未实现模糊/拼音搜索、全量命令频率统计与个性化排序。
- 英文 i18n 已覆盖命令面板可见动作与动态菜单；工具分组子菜单等少数容器仍
  可能保留中文，不进入命令面板。
- 对象浏览器信息架构（搜索范围 chip、当前连接/库强调）与结果区状态统一留到
  4.6.0。
- 安装包仍未签名；代码签名需要外部证书。未签名 beta 的 SmartScreen 提示属预期。
