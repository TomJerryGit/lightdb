# LightDB 4.1.1 发布说明（2026-12-25）

**类型**：beta 修复版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.1.1 是 4.1.0 默认工作区的修复版，不新增引擎/Web GUI/AI 功能。

## 修复 1：对象浏览器 dock 宽度失控

4.1.0 的 “已刷新对象树（N 个连接）” 状态 QLabel 参与布局最小宽度计算
（292 → 436–462px），刷新后把左 dock 撑宽、无法拖回；浮动再停靠时
QDockWidget 又按 sizeHint 把它弹到 611px。

4.1.1 修复：

- `ObjectTree.refresh_status_label` 不再参与最小宽度计算，默认隐藏；刷新
  按钮和过滤结果的文字反馈改为 toast（状态文本仍保留，测试可读）。
- 新增 `lightdb_studio/ui/workspace_layout.py`：对象浏览器默认 300px、
  最小 260px，捕获停靠宽度；浮动后停靠恢复原宽度；Reset 重新停靠到
  左侧并回到默认宽度；`ui_layout.json` 保存 `tree_dock.width`。
- 实测（离线/Qt）：刷新长文案后 dock 宽度保持 300；可缩到 280；
  浮动调整到 430 再停靠恢复 280；Reset 后回到 300；新窗口沿用 280。

## 修复 2：packaged 图标占位方框

4.1.0 的 PyInstaller onedir 把 17 个 SVG 放在 `_internal/assets/icons`，
而 toolbar 按 `_internal/lightdb_studio/assets/icons` 查找，packaged
进程全部回退到 Qt 标准占位图标。4.1.1 的 spec 目标改为包路径并保留
旧路径 fallback；重新打包后 17 个 SVG 在正确路径，真实桌面截图已显示
本地绘制的分类/工具栏图标。

## 修复 3：键盘可达性

- 起始页动态生成的最近连接/最近查询按钮未接入 Tab 链（Tab 从“浏览表”
  跳到无焦点控件）。已补动态 Tab 顺序，Tab 可到最近连接并循环前序列。
- 菜单/Ribbon 的 Ctrl+N 原先不聚焦编辑器；现统一调用
  `_new_query_tab_focused()`，Ctrl+N 后编辑器获得焦点。
- **真实桌面纯键盘链路已走通**（最终 4.1.1 exe）：
  Tab×3 → 最近连接按钮 → Space 连接 → Ctrl+N → 编辑器焦点 →
  输入 SQL → Ctrl+Enter → 3 行结果 339.5 ms → Ctrl+K 输入
  “Export Current Result as CSV” → Enter → Tab 到文件名 → 输入路径 →
  Enter → Done 对话框 → **CSV 3 行已写出**（id,name / 张伟 / 王芳 / 李娜）。
- 125% / 150% 缩放的 start page 与 query workspace 已离屏截图检查；
  未见按钮/表头截断。截图与记录见 [GUI_ACCEPTANCE_V4.1.1_2026-12-25](GUI_ACCEPTANCE_V4.1.1_2026-12-25.md)。

## 4.1.0 验收记录更正

- **history.json 未写入**：不是已证实的产品缺陷。4.1.0 验收时由 CUA 启动的
  Studio 连 `settings.save()`（Show All Categories 的 `ribbon_compact`）
  也未落盘，与 4.0.12 已记录的“CUA 进程对用户目录写受限”一致；本轮
  `test_studio_async_query.py` 的 history 持久化断言通过。仍未在可写
  packaged 桌面环境单独复核 history 写入。
- **图标方框**已定性并修复（见“修复 2”）。
- **完整安装/升级烟测**：4.1.1 尝试了
  `build_installer.py --smoke --upgrade-from 4.1.0`；旧版安装因 DSH 会话
  拒绝写 HKCU Uninstall / 开始菜单（`RegCreateKeyEx failed; code 5`）失败，
  安装目录已自动卸载清理，开始菜单和 HKCU 项均无残留。这是会话权限
  限制，不是安装包逻辑失败；`--smoke-payload`（安装载荷 + 启动）PASS。
  完整交互安装/升级的最近通过记录仍是 4.0.8，此项未宣称通过。
- **全量连续 3 次**：4.1.1 连续 3 次均通过（每次 2319 passed, 50 skipped,
  1 xfailed, 0 failed；31:16 / 28:12 / 26:41），G7-2 的“连续 3 次全量”
  门禁 4.1.1 按字面满足。4.1.0 当时只有“一次失败 + 一次通过”的历史记录
  保留在 4.1.0 验收文档，不追溯改变。

## 验证摘要

```text
v4.1.1 全量：连续 3 次均 2319 passed, 50 skipped, 1 xfailed, 0 failed
  （31:16 / 28:12 / 26:41）
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
发布校验：PASS（未签名 WARN 1）
架构门禁：OK（main_window ≤4500）
i18n 门禁：0 条硬编码 UI 中文
英文截图基线：11 张（manifest 与 4.1.0 相同；本版无视觉基线变化）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.1.1.exe` | 63,347,616 B | `4E05EEDCFBFEB23D820ACFA4D6E7A639B7230538351A27EC94CDECA3DF56D427` |
| `dist/release/LightDB-Studio-4.1.1-win64.zip` | 88,163,430 B | `C320D70022801BD3F3D62CCA478B125A4C21245E7E5A83F64AB235EEE2875534` |
| `dist/release/lightdb_studio-4.1.1-py3-none-any.whl` | 1,711,122 B | `70BBA3D3FA5DEAD56D0CE7F43E7892A7F08CCE9670B3EF067499B1CBDF4083B0` |

安装包仍为 **未签名 beta**；SHA256 以 `dist/release/SHA256SUMS` 与下载页为准。

## 已知限制与边界

- 未签名（Authenticode: NotSigned），SmartScreen 可能提示；不含代码签名证书。
- 本轮只修 Studio GUI；不新增引擎、Web GUI 或 AI 功能。
- 用户已保存的 `query_editor_result` 拖拽比例和 `ribbon_compact=false`
  会覆盖 4.1.0 的新默认值；起始页首次显示依赖无连接/无恢复标签。
- 4.1.1 的完整安装/升级向导未通过（DSH HKCU 写权限 Error 5；无残留）；
  `--smoke-payload` PASS。完整安装/升级的最近通过记录仍是 4.0.8。
- G7-1 纯键盘连接→查询→结果→导出已通过；G7-2 “连续 3 次全量”4.1.1
  已通过。完整交互安装/升级仍是未通过项（见上方 HKCU Error 5 说明）。
- 4.1.1 的真实桌面验收截图在 1850×980 窗口与 125%/150% 离屏尺寸下完成；
  未做真实多显示器/系统字体缩放极值测试。
