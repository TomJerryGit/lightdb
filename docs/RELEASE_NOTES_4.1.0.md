# LightDB 4.1.0 发布说明（2026-12-25）

**类型**：beta 功能版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.1.0 是本轮 GUI 优化路线的第一个工作区版本：**默认工作区收敛**。
不新增数据库引擎功能，不改变 SQL 语义。

## 亮点 1：起始工作区

- 未连接 / 无恢复标签时，中央显示 **起始页**，不再出现三块空面板：
  - 最近连接（来自设置/连接列表，点击即可连接）；
  - 最近查询（来自查询历史，点击打开新查询页并填入 SQL）；
  - 快捷按钮：新建连接、新建查询、浏览表。
- 起始页展示期间隐藏空的左侧对象浏览器；连接成功或开始查询后自动
  切回查询/数据工作区并恢复对象浏览器。
- 已连接用户/恢复标签用户不经过起始页，原 tabs 与已有快捷键保持不变。

## 亮点 2：默认布局与导航收敛

- **右工具面板默认折叠**，把首屏空间让给查询/结果；`ui_layout.json`
  记住用户展开/关闭状态；View → Show/Hide Tools Panel 或命令面板可展开。
  `恢复默认布局` 回到折叠默认。
- **Ribbon 默认只保留 连接 / 表 / 查询 三个主分类**；用户/视图/报表/
  备份/计划/模型/工具进入 More 菜单。`View → Show All Categories`
  （设置项 `ribbon_compact`）可恢复经典全部分类；所有命令仍在菜单和
  命令面板中。
- Tools 的 “AI 与协作” 分组改名为 **高级 / 实验室**，并加入 Agent 对话
  入口；AI/Agent/协作仍按需打开工具面板（不新增 AI 功能）。
- 新查询默认编辑器/结果分栏 400/320；1366×768 新布局实测编辑器
  **312px**（旧默认 218px）。已保存的用户拖拽比例仍优先。

## 亮点 3：可访问性与起始页细节

- 起始页主按钮有显式 accessibleName、Tab 顺序；最近连接/查询按钮
  使用可读文本作 accessibleName；无连接/无历史时有引导空态。
- 英文界面下起始页、Ribbon 分类、Tools 分组与 Agent 入口均有英文；
  语言热切换执行 `_retranslate_ui()` 时同步刷新起始页。
- 英文截图基线重拍（11 张）并更新 manifest；`main_window.png` 现为
  默认起始页。

## 验证

```text
v4.0.12：G1/G2/G3 验收与发布记录见 docs/GUI_G1_EVIDENCE_2026-12-23.md、
  docs/GUI_G2_EVIDENCE_2026-12-23.md、docs/GUI_ACCEPTANCE_2026-12-23.md
v4.1.0 最终全量：2312 passed, 50 skipped, 1 xfailed, 0 failed
  （2363 用例，27:31；首次全量 2 个测试适配失败，修复后复跑通过）
安装载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
发布校验：PASS（未签名 WARN 1）
英文截图基线：11 张；manifest OK
架构门禁：OK（main_window ≤4500）
i18n 门禁：0 条硬编码 UI 中文
```

真实 Windows 桌面 v4.1.0 验收（英文/暗色起始页 → 最近连接 → Ctrl+Enter →
10 行结果 → View → Show All Categories；重启后的最近查询入口）见
[GUI_ACCEPTANCE_2026-12-25](GUI_ACCEPTANCE_2026-12-25.md)。
本轮没有在桌面逐项完成纯键盘全链、导出点击、125%/150% 缩放和 Reset Layout；
这些项（与右栏展开/记忆等自动断言）的现状见验收文档，G7 残余留待 v4.1.1。

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.1.0.exe` | 63,339,130 B | `BC9149CAA844B07EBAED8CACADB35674CB0EAC3EF3D3C9FF3C757FA2EB5DB6AD` |
| `dist/release/LightDB-Studio-4.1.0-win64.zip` | 88,160,137 B | `68E4EB7730EB5758857C474E00597E29CC975AB93807E0804031B88B01CD7A8B` |
| `dist/release/lightdb_studio-4.1.0-py3-none-any.whl` | 1,708,083 B | `2CE74DD5879E640DCA41FDA596B9C8B748DC119EB9899E481DC8DAE8E0409D10` |

安装包仍为 **未签名 beta**；SHA256 请以
`dist/release/SHA256SUMS` 与下载页为准。

4.1.0 安装载荷冒烟（`--smoke-payload`）PASS：silent_install /
installed_exe / exe_smoke 全部通过。完整安装/升级向导的最近通过记录仍是
4.0.8；4.1.0 未重新跑完整安装/升级向导。

## 已知限制与边界

- 未签名（Authenticode: NotSigned），SmartScreen 可能提示；不含代码签名证书。
- 本轮只改 Studio GUI 默认工作区；不新增引擎、Web GUI 或 AI 功能。
- 用户已保存的 `query_editor_result` 拖拽比例和 `ribbon_compact=false`
  会覆盖新的默认值；起始页首次显示依赖无连接/无恢复标签。
- 起始页未连接时隐藏对象浏览器是临时行为；连接/新建查询会恢复。
- 完整安装/升级向导、真实远程连接、导入导出、实际备份/恢复/清理、
  插件与 Web GUI 手工走查不在本次发布验收范围。
- G7-1 完整纯键盘连接→查询→结果→导出链、125%/150% 缩放桌面走查未完成；
  G7-2 的“连续 3 次全量”本轮只做了“1 次失败 + 1 次通过”，不宣称 G7 全项通过。
- 验收发现：packaged 进程退出后 `history.json` 未写入（单元测试覆盖历史
  持久化并通过，原因未定位）；真实桌面截图分类/工具栏部分图标为占位方框
  （离屏英文基线正常）。两项建议在 v4.1.1 定位。
- 最后一轮真实桌面验收与测试计数以
  [GUI_ACCEPTANCE_2026-12-25](GUI_ACCEPTANCE_2026-12-25.md) 为准。
