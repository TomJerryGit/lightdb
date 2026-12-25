# LightDB Studio v4.1.1 验收记录（2026-12-25）

本版是 4.1.0 的 beta 修复版。除特别注明外，真实桌面操作均通过 CUA 读取
UIA 树并发送窗口键盘（无系统输入），使用真实 4.1.1 打包 exe。

## 1. 对象浏览器 dock 宽度（PASS）

**4.1.0 复现值（离线 Qt 实测，1200×800）**：

- `ObjectTree` 的 refresh QLabel 有文字时，最小宽度从 **292 → 448–462px**；
- dock 初始宽 442，长文案后宽度跟到 442–462，拖不回；
- 浮动后停靠回到 **611px**。

**4.1.1 实测（`tests/test_workspace_layout.py`，4 passed）**：

| 步骤 | 宽度 |
|---|---:|
| 默认查清工作区 dock | 300 |
| 写入“已刷新对象树（20 个连接）”后 | 300（min hint 276） |
| 拖到 280 | 280 |
| 浮动并把浮窗调到 430 | 430 |
| 重新停靠 | **280** |
| `恢复默认布局` | **300（左区，非浮动）** |
| 新窗口读取已保存宽度 | 280 |

实现：`ObjectTree.refresh_status_label` ignored/hidden（文字仍保留，按钮
刷新/过滤反馈改用 toast）；`workspace_layout.TreeDockLayout` 负责默认
宽度、浮动/停靠宽度守卫、Reset 重新停靠、`ui_layout.json` 的
`tree_dock.width` 持久化（不持久化 floating = 重启回停靠左区）。

## 2. 图标资源（PASS）

- 4.1.0 打包路径：`_internal/assets/icons`（17 SVG）；代码查找
  `_internal/lightdb_studio/assets/icons` → 缺 → Qt 标准方框图标。
- 4.1.1 spec 目标修正并保留旧路径 fallback；构建后
  `_internal/lightdb_studio/assets/icons` 存在 17 个 SVG，旧路径不存在。
- 真实桌面 4.1.1 截图已显示正常本地图标：
  [v4.1.1_connected.png](screenshots/gui_acceptance/v4.1.1_connected.png)

## 3. 纯键盘主链路（PASS，最终 4.1.1 exe）

起始页（英文/暗色、auto_connect=false、最近连接含“本地 Demo”）：

1. 初始焦点 New Connection；**Tab×3** 依次 New Query → Browse Tables →
   `本地 Demo · 127.0.0.1:8898`；UIA 读到 Button focused。
2. **Space** 激活 → 标题 `LightDB Studio v4.1.1 - 本地 Demo`，
   状态栏 `Connected`，对象浏览器出现 `本地 Demo` / `default` /
   `information_schema`。
3. **Ctrl+N** → 新 Query tab 且 UIA `Edit focused` 为 SQL 编辑器
   （修复前焦点停在 Tab 上）。
4. typeText `SELECT id, name FROM demo_customers ORDER BY id LIMIT 3`；**Ctrl+Enter**
   → 状态栏 `Done (339.5 ms) · 3 rows`，结果 `3 row(s) returned`。
5. **Ctrl+K** → Command Palette，typeText 精确命令
   `Export Current Result as CSV` → 选中 `Export Current Result as CSV...`
   → Enter → Export Result 对话框（CSV）→ Tab 到保存输入框 → Ctrl+A →
   输入路径 `_analysis_tmp/v411_keyboard_export_final.csv` → Enter →
   Done 对话框 `Exported 3 rows to: ...` → Enter 关闭。
6. 文件内容：`id,name` / `1,张伟` / `2,王芳` / `3,李娜`（42 B）。

`Tab` 顺序回归：`tests/test_workspace_home.py::test_tab_order_includes_dynamic_recent_connection_rows`；
`Ctrl+N` 焦点回归：`test_new_query_action_focuses_editor`（触发真实
`Ctrl+N` QAction，不是直接调方法）。

## 4. 125% / 150% 缩放（PASS，离屏视觉检查）

`python scripts/gui_screenshot.py --theme dark --scale S --width 1280
--height 800 [--new-query]`（已加 `--new-query` 及截图期间 ensure_on_screen
no-op，尺寸记录在输出 JSON）：

| scale | 输出像素 | dpr | start page | query workspace |
|---:|---:|---:|---|---|
| 1.25 | 1600×1000 | 1.25 | 正常 | 正常 |
| 1.50 | 1920×1200 | 1.5 | 正常 | 正常 |

人工检查：起始页三按钮、最近两栏中文标题/空态无截断；查询页对象浏览器
（约 300 逻辑 px）、Ribbon 三分类、编辑器/结果区、CSV/JSON/SQL 按钮
无重叠或截断。状态栏“未连接”贴右边但完整（裁切放大确认）。

证据截图：
[v4.1.1_scale_125.png](screenshots/gui_acceptance/v4.1.1_scale_125.png)、
[v4.1.1_scale_150.png](screenshots/gui_acceptance/v4.1.1_scale_150.png)、
[v4.1.1_scale_125_query.png](screenshots/gui_acceptance/v4.1.1_scale_125_query.png)、
[v4.1.1_scale_150_query.png](screenshots/gui_acceptance/v4.1.1_scale_150_query.png)。

说明：这是 QT_SCALE_FACTOR 离屏缩放检查，不等同真实多显示器系统 DPI 切换。

## 5. 4.1.0 遗留复核与更正

- **history.json 未写入**：复核为验收环境写权限问题，不是已证实的产品缺陷：
  同轮 CUA 启动的 Studio 也未落盘 `settings.save()`（Show All 的
  `ribbon_compact`）；4.0.12 验收已记录 CUA 进程对用户目录写入受限。
  `tests/test_studio_async_query.py` 的 history 持久化断言通过。
  本轮未在可写 packaged 环境单独复核，故不宣称“packaged history 写入已修复”。
- **图标方框**：已在 4.1.1 修复，见第 2 节。
- **完整安装/升级**：4.1.1 执行了
  `build_installer.py --version 4.1.1 --smoke --upgrade-from LightDB-Studio-Setup-4.1.0.exe`。
  旧版 4.1.0 安装器在 DSH 会话中失败：
  `RegCreateKeyEx failed; code 5`（HKCU Uninstall 键 + 开始菜单链接
  `Error 5: 拒绝访问`），安装目录随后被 Inno 回滚卸载；运行后检查
  `startmenu_exists=False`、HKCU `*LightDB*` 卸载键=0、无 Studio 进程残留。
  这是 DSH 会话权限限制，不是安装包逻辑证据；`--smoke-payload` 另行 PASS
  （silent_install / installed_exe / exe_smoke）。完整交互安装/升级的
  最近通过记录仍为 4.0.8；4.1.1 未宣称通过完整安装/升级向导。
- **G7-2 连续 3 次全量**：4.1.1 第 1/2/3 次全量均通过（见第 6 节）。

## 6. 全量回归与门禁

- v4.1.1 全量第 1 次（2026-12-25 14:26–14:57，`_analysis_tmp/full_pytest_v411_1.log`）：
  **2319 passed, 50 skipped, 1 xfailed, 1 warning, 0 failed**（2370 用例，31:16）。
- 全量第 2 次（同一代码/`worktree`，`_analysis_tmp/full_pytest_v411_2.log`）：
  **2319 passed, 50 skipped, 1 xfailed, 1 warning, 0 failed**（28:12）。
- 全量第 3 次（同一代码/`worktree`，`_analysis_tmp/full_pytest_v411_3.log`）：
  **2319 passed, 50 skipped, 1 xfailed, 1 warning, 0 failed**（26:41）。
- **连续 3 次全量均 0 failed**，本轮 G7-2 的“连续 3 次全量”门禁按字面满足
  （4.1.0 当时只做了“一次失败 + 一次通过”，该历史记录保留在 4.1.0
  验收文档中，不追溯改变）。

门禁：`check_gui_architecture` OK（main_window ≤4500）；`check_ui_i18n` 0 条；
`check_docs`、`check_claims`、`check_screenshot_baseline`（11 张英文基线）
通过。英文基线本版未变（图标修复只影响 packaged 资源路径；离屏源码路径
仍从 source SVG 加载）。

## 7. 待保留 / 未宣称通过

- 4.1.1 完整交互安装/升级向导未通过（DSH 权限限制；无残留）；
  `--smoke-payload` PASS。
- G7-1 纯键盘连接→查询→结果→导出已通过；G7-2 “连续 3 次全量”4.1.1 已通过。
- 真实桌面多显示器/系统 DPI 切换未走查（125%/150% 为离屏 QT_SCALE_FACTOR）。
- 4.1.1 packaged history 写入未单独复核（自动测试覆盖 history.add；4.1.0
  的“未写入”复查为 CUA 写权限环境限制）。
