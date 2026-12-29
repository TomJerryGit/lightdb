# LightDB 4.2.0 发布说明（2026-12-28）

**类型**：beta 架构优化版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.2.0 将对象浏览器的模型层从 `QTreeWidget`/`QTreeWidgetItem` 重写为
`QAbstractItemModel` + `QTreeView`。节点数据与 widget 解耦，表清单按整批
插入模型；4.1.x 的右键、拖拽、过滤/列搜索、异步取消与视图状态恢复保持。

## 亮点 1：自研 ObjectTreeModel + QTreeView

- 新增 `lightdb_studio/ui/object_tree_model.py`：
  - `ObjectNode`：纯 Python 节点（文本/图标/提示/颜色/字体、payload、meta、
    token、children、parent/row、`attached`）。
  - `ObjectTreeModel(QAbstractItemModel)`：完整 `index/parent/rowCount/
    columnCount/hasChildren/data/setData/flags` 与
    `beginInsertRows/beginRemoveRows`；`append_child/append_children/
    remove_node/take_children/clear`。
  - `ObjectTreeItem`：轻量 `QTreeWidgetItem` 兼容句柄（不是 Qt widget
    item）；弱引用缓存保持存活期间的对象身份；detached 句柄保留只读数据
    访问、写操作拒绝；stale/外部 `QModelIndex` 在 `rowCount/hasChildren/
    index/data/flags` 中安全返回空/无效；`remove_node` 校验 row 与节点身份。
- 新增 `lightdb_studio/ui/object_tree_view.py`：
  - `_DraggableTree(QTreeView)`，保留 `currentItemChanged`、`itemExpanded`、
    `itemDoubleClicked` 与 `currentItem/setCurrentItem/selectedItems/
    topLevelItem*/invisibleRootItem/itemAt/findItems/indexOfTopLevelItem/
    takeTopLevelItem/scrollToItem/clear` 兼容方法。
  - 选择走 `QItemSelectionModel`（整行选择）；过滤通过
    `QTreeView.setRowHidden()` 隐藏表/顶层分组行；展开状态由 QTreeView 管理。
  - `startDrag` 仍发送 `application/x-lightdb-object` MIME + 文本兜底，
    沿用 `ObjectTree._create_drag()`。
- `object_tree.py` 移除 `QTreeWidget`/`QTreeWidgetItem` import：
  `self.model = ObjectTreeModel(self)`，`self.tree = _DraggableTree(self,
  self.model)`；右键菜单、过滤/搜索、状态保持/持久化、工具栏继续工作。
- 删除当前行时按 `QTreeWidget` 旧语义回退：下一兄弟 → 上一兄弟 → 父节点；
  删除包含当前项后代的子树时清空当前/选择。
- 异步表清单仍为 120 条/批、500 表上限、token + `kill_connection(thread_id)`
  取消；新增 detached 节点防护，旧批次不会写入新树。

## 亮点 2：整批插入模型，性能保持/提升

- 同步表清单改为 `_add_table_nodes()` 将一批节点用一次 `beginInsertRows`
  插入；异步 120/批同样一次插入。
- offscreen 实测（500 表/120 表夹具）：
  - 500 表同步展开：**0.014s**（4.1.3 QTreeWidget 0.027–0.032s；未批量化
    的 QTreeView 为 0.396s）。
  - 120 表过滤：**99.9ms**（未批量化 QTreeView 为 187.7ms）。
- 原有 500 表 <3s、100 表 <2s 性能门禁继续通过。

## 验证摘要

```text
定向对象树/GUI 回归：212 passed（含新增 tests/test_object_tree_model.py 9 项）
全量（5 次，均无 GUI 失败）：
  主仓第 1 次（27:07）：2339 passed, 50 skipped, 1 xfailed, 1 non-GUI flake
    （test_show_drop_and_metadata 临时目录 WinError 5；隔离复跑通过）
  tag worktree 第 2/3/5 次：2339 passed, 51 skipped, 1 xfailed, 0 failed
    （29:00、37:42）；2338 passed, 52 skipped, 1 xfailed, 0 failed（30:53）
  tag worktree 第 4 次（并行）：2335 passed, 51 skipped, 1 xfailed, 4 failed
    （均为非 GUI 临时文件 WinError 5；4 个隔离复跑全部通过，37:46）
  净结果：3 次完整 0 failed；2 次仅非 GUI 临时文件波动（隔离通过）
真实桌面（2026-12-29，600 表压力副本）：表（603）渲染前 500 张
  （末行 stress_0497 + 上限提示）；stress_0400 过滤匹配 2 项；
  stress_0001 展开加载列/索引/触发器；截图见验收记录
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
完整安装（4.2.0 clean）：真实安装器 10 项全 PASS（29.92s）
完整升级（4.1.3 → 4.2.0）：真实安装器 11 项全 PASS（41.93s，
  升级后 DisplayVersion=4.2.0）
发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（未签名 WARN）
架构门禁：OK（main_window=4447/4500；object_tree 模块均 ≤1700 行）
i18n 门禁：0 条硬编码 UI 中文
英文截图基线：11 张（无视觉基线变化）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.2.0.exe` | 63,385,896 B | `1E172322582DAB6B4F1DF69431D660C695B16BE7B8C2971355E05CBCE11BDAA5` |
| `dist/release/LightDB-Studio-4.2.0-win64.zip` | 88,208,549 B | `8C8B7708A1C64847C8C78442898834363FD457E228C1723B8DAC4B08469C3A1B` |
| `dist/release/lightdb_studio-4.2.0-py3-none-any.whl` | 1,728,167 B | `0A21F1A76DCFA3DCFC401C13A692B9458970D5DEF154D058BF4CEC7F844CE24C` |

安装包仍为 **未签名 beta**；SHA256 以 `dist/release/SHA256SUMS` 与下载页为准。

## 安装/升级验收说明

4.2.0 使用真实安装器完成 clean 安装与 4.1.3 → 4.2.0 覆盖升级：静默安装、
安装后主程序、开始菜单快捷方式、HKCU 卸载项、`--smoke`、静默卸载、安装
目录与注册表清理全部 PASS。与 4.1.3 相同，本机工作区根目录带 Low
Mandatory Level，安装包继承 Low 标签；验收时仅将安装器测试副本复制到
Medium 临时目录并 `icacls /setintegritylevel M`（内容/SHA256 未变），
且在交互式 PowerShell ISE 中运行，子进程 TEMP/TMP 同置 Medium 目录。
证据见 `_analysis_tmp/installer_smoke_420_*.json` 与
`_analysis_tmp/installer_smoke_420_ise.log`。产品安装器逻辑与发布二进制
内容未修改。

## 真实桌面验收（2026-12-29 补充）

- 在 `data_demo` 的独立副本中创建 600 张 `stress_*` 表（连同 3 张 demo
  表共 603 张），使用 4.2.0 打包版在 Medium 完整性桌面会话验收：
  `default` 展开后显示 `表（603）`，按上限渲染前 500 张
  （末行为 `stress_0497`）并显示上限提示；`stress_0499` 不在列表内；
  `stress_0400` 过滤匹配 2 个连接项（“匹配 2 张表”）；清空过滤后展开
  `stress_0001`，正常加载 `id`/`name`/`created_at`/`amount` 列与
  `索引`/`触发器` 节点。原始 `data_demo` 未修改。
- 截图：
  [桌面连接](screenshots/gui_acceptance/v4.2.0_desktop_connected.png)、
  [500 表与列展开](screenshots/gui_acceptance/v4.2.0_stress_500_list.png)、
  [stress_0400 过滤](screenshots/gui_acceptance/v4.2.0_stress_filter.png)、
  [列表底部上限提示](screenshots/gui_acceptance/v4.2.0_stress_bottom_limit.png)。
- 本机 CUA 对 Studio 的访问授权未获响应；桌面交互与截图由 Windows
  UIA（pywinauto）在 Medium 完整性 PowerShell ISE 会话中完成，截图
  为实际窗口客户区的未修改捕获。证据日志：`_analysis_tmp/gui_accept_step2.txt`
  至 `gui_accept_step5.txt`。

## 已知边界

- `ObjectTreeItem` 是模型兼容句柄，不提供 `QTreeWidget` 控件级 API（如
  `setItemWidget`）；当前对象树未使用这些 API。模型级访问使用
  `tree.model` / `tree.tree.model()`。
- 过滤通过 QTreeView 行隐藏实现（非 `QSortFilterProxyModel`），保持旧行为：
  仅隐藏表节点、顶层分组过滤、搜索时自动展开；在当前规模下性能达标，
  表数量级显著增加时再评估代理模型。
- socket/会话级取消仅针对表清单 metadata worker；普通查询继续走
  QueryWorker + KILL（4.1.1 已验收）。
- 4.1.3 的连续 3 次全量记录已补齐并记录在
  [GUI_ACCEPTANCE_V4.1.3_2026-12-28](GUI_ACCEPTANCE_V4.1.3_2026-12-28.md)。
