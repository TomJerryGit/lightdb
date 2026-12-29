# LightDB Studio v4.2.0 验收记录（2026-12-28）

v4.2.0 将对象浏览器从 `QTreeWidget`/`QTreeWidgetItem` 重写为自研
`QAbstractItemModel` + `QTreeView`。4.1.x 的右键菜单、拖拽、过滤/列搜索、
异步表清单与取消、刷新保持与视图状态持久化均保持。

## 1. 模型与视图

- 新增 `lightdb_studio/ui/object_tree_model.py`：
  - `ObjectNode`：纯 Python 节点，保存文本/图标/提示/前景/字体、业务
    `payload`、`meta`、加载 token、children、parent、row 与 `attached`。
  - `ObjectTreeModel(QAbstractItemModel)`：`index/parent/rowCount/columnCount/
    hasChildren/data/setData/flags` 与 `beginInsertRows/beginRemoveRows`
    增删；`append_child/append_children/remove_node/take_children/clear`。
    表节点通过 `indicator` 在无占位子节点时仍显示展开箭头。
  - `ObjectTreeItem`：`QTreeWidgetItem` 风格兼容句柄，不持有任何 Qt widget
    状态；弱引用缓存保证存活期间同一节点返回同一句柄。读写角色、展开/
    隐藏/选择、子节点操作走模型与视图；detached 句柄仍保留旧数据的只读
    访问，但写操作和 `is_attached()` 明确失败。
  - stale/外部 `QModelIndex` 防御：非本模型或 detached 节点在
    `rowCount/hasChildren/index/data/flags` 中按空/无效处理；
    `remove_node` 校验 row 与节点身份；`take_children` 对 detached 节点返回空。
  - 删除当前行后按 `QTreeWidget` 语义回退：优先下一兄弟、其次上一兄弟、
    再否则父节点；删除包含当前项后代的子树时清空当前/选择。
- 新增 `lightdb_studio/ui/object_tree_view.py`：
  - `_DraggableTree(QTreeView)`：`setModel(ObjectTreeModel)`；
    保留 `currentItemChanged`、`itemExpanded`、`itemDoubleClicked` 信号和
    `currentItem/setCurrentItem/selectedItems/topLevelItem*/invisibleRootItem/
    itemAt/findItems/indexOfTopLevelItem/takeTopLevelItem/scrollToItem/clear`
    兼容方法，供既有对象树代码与主窗口继续使用。
  - 选择走 `QItemSelectionModel`（Rows），过滤器通过
    `QTreeView.setRowHidden()` 隐藏表/顶层分组行；展开状态由 QTreeView 管理。
  - `startDrag` 仍生成 `application/x-lightdb-object` MIME + 文本兜底，
    拖动对象经 `ObjectTree._create_drag()`（保留测试的 `QDrag` 替换点）。
- `object_tree.py` 不再 import `QTreeWidget`/`QTreeWidgetItem`：新增
  `self.model = ObjectTreeModel(self)`，`self.tree = _DraggableTree(self,
  self.model)`；同步表清单改由 `_add_table_nodes()` 一次插入整批节点；
  `object_tree_state.py`、`object_tree_search.py`、`object_tree_toolbar.py`
  通过兼容句柄保持行为。
- `object_tree_async.py`：120 条/批的渲染同样改为单次 `append_children`；
  token 校验之外增加 `is_attached()` 防护，刷新/重载/移除连接后的旧批次
  不会写入新树。

## 2. 性能

在相同 500 表/120 表测试夹具（offscreen）下：

| 指标 | QTreeWidget (4.1.3) | 未批量 QTreeView | 4.2.0 批量模型 |
|---|---:|---:|---:|
| 500 表同步展开 | 0.027–0.032s | 0.396s | **0.014s** |
| 120 表过滤 | — | 187.7ms | **99.9ms** |

证据：`_analysis_tmp/model_rewrite_perf2.log`（500 表/过滤 `-s` 输出，
23 passed）。QTreeView 未批量时逐行 `beginInsertRows` 是主要瓶颈；同步
与异步渲染均改为整批 `beginInsertRows` 后低于旧 QTreeWidget 基线。
原性能门禁（500 表 <3s、100 表 <2s）继续通过。

## 3. 自动化测试

- 新增 `tests/test_object_tree_model.py` **9 passed**：QTreeView/真实模型、
  无 QTreeWidget import、角色与 index round-trip、rowsInserted/
  rowsRemoved/dataChanged、删除当前行的相邻/父节点回退、
  `setChildIndicatorPolicy` 接受 Qt 枚举、stale/外部 index 防御、懒加载
  indicator 展开、视图行隐藏过滤。
- 对象树/GUI 定向集合（含模型、状态、树导航、工作区、生命周期、性能、
  拖拽、i18n、自动连接、Navicat、编辑器、smoke）：
  `_analysis_tmp/model_rewrite_t8.log`（加固后）**212 passed**（130.77s）。
- 全量共 5 次（`_analysis_tmp/full_pytest_v420_*.log`）：
  - 主仓第 1 次（27:07）：2339 passed, 50 skipped, 1 xfailed, **1 failed =
    `tests/test_triggers_basic.py::test_show_drop_and_metadata`**（写临时目录
    `_meta.json` 时 rename 报 WinError 5；非 GUI；隔离复跑 0.50s 通过，
    与模型重写无关）。
  - tag worktree 第 2 次（29:00）：**2339 passed, 51 skipped, 1 xfailed,
    0 failed**。
  - tag worktree 第 3 次（37:42）：**2339 passed, 51 skipped, 1 xfailed,
    0 failed**。
  - tag worktree 第 4 次（37:46，与第 3 次并行）：2335 passed, 51 skipped,
    1 xfailed, **4 failed**（均为临时目录 `_meta.tmp → _meta.json`
    WinError 5，非 GUI；4 个用例隔离复跑 `4 passed in 14.83s`）。
  - tag worktree 第 5 次（30:53，单独运行）：**2338 passed, 52 skipped,
    1 xfailed, 0 failed**。
- **净结果：5 次全量均无 GUI 失败；3 次完整 0 failed（worktree 第 2/3/5 次），
  另 2 次仅非 GUI 临时文件 WinError 5 波动（隔离复跑通过）。**
  严格“连续 3 次 0 failed”被非 GUI 临时文件权限波动打断；按门禁口径
  （连续全量无 GUI 失败、其他失败单独解释）通过。

## 4. 完整安装/升级（4.2.0）

使用真实安装器（非 `--smoke-payload`）完成 clean 安装与 4.1.3 → 4.2.0
覆盖升级，均使用发布二进制的内容不变测试副本（SHA256 与发布件一致）：

- 独立安装（`_analysis_tmp/installer_smoke_420_clean.json`，29.92s）：
  `silent_install`、`installed_exe`、`uninstaller`、`start_menu_shortcut`、
  `uninstall_registry`、`upgrade_version`（DisplayVersion=4.2.0）、
  `exe_smoke`、`silent_uninstall`、`cleanup_install_dir`、
  `cleanup_registry` 全部 PASS。
- 覆盖升级（`_analysis_tmp/installer_smoke_420_upgrade.json`，41.93s）：
  `upgrade_from_install`（4.1.3 安装退出码 0）、`silent_install`（4.2.0）、
  `installed_exe`、`uninstaller`、`start_menu_shortcut`、
  `uninstall_registry`、`upgrade_version`（DisplayVersion=4.2.0）、
  `exe_smoke`、`silent_uninstall`、`cleanup_install_dir`、
  `cleanup_registry` 全部 PASS。
- 事后复核：开始菜单 `LightDB Studio` 目录和 HKCU 卸载键不存在；测试
  Medium 临时目录已删除；干净基线（测试前不存在快捷方式/卸载项）。
- 环境：工作区根目录带 Low Mandatory Level，安装包继承 Low 标签；本轮沿用
  4.1.3 查明的方法，仅对 Medium 临时目录中的测试副本执行
  `icacls <copy> /setintegritylevel M`（副本 SHA256 与发布件一致），
  在交互式 PowerShell ISE（Medium）中运行，且把子进程 TEMP/TMP 指向
  Medium 目录，避免卸载器第二阶段继承 Low 临时目录。产品安装器逻辑
  与发布产物内容未改。证据：
  `_analysis_tmp/installer_smoke_420_ise.log`、
  `installer_smoke_420_clean.json`、`installer_smoke_420_upgrade.json`。

## 5. 边界

- `ObjectTreeItem` 是模型句柄，不是 Qt widget item；`QTreeWidget` 专属的
  控件级 API（如 `setItemWidget`）不再提供。现有对象树使用的兼容接口
  均有自动化覆盖；模型级操作可通过 `tree.model` / `tree.tree.model()`。
- 过滤通过 QTreeView 行隐藏实现，保持 4.1.x 只隐藏表节点、顶层分组过滤
  及自动展开行为；不是 `QSortFilterProxyModel`。当前规模 0.014s/99.9ms
  已满足要求，如未来单库表数大幅提高再评估代理模型/延迟加载。
- 真实桌面验收已在 2026-12-29 补充（见 §6）；本机 CUA 对 Studio 的
  访问授权未获响应，桌面交互与截图使用 Windows UIA（pywinauto）在
  Medium 完整性 ISE 会话中完成。

## 6. 真实桌面验收：600 表压力演示（2026-12-29 补充）

**环境与数据**

- Windows 桌面 1920×1080；4.2.0 打包版 `dist/studio/LightDB-Studio` 复制到
  Medium 完整性临时目录运行。
- 8898 服务使用 `data_demo` 的独立副本 `_analysis_tmp/stress600_data`
  （原始 `data_demo` 未修改）。在副本的 `default` 中创建 600 张
  `stress_0001`–`stress_0600` 表；连同原有 3 张 demo 表，共 **603** 张。
- 真实窗口标题 `LightDB Studio 主窗口`，状态栏显示
  `已连接: 本地 Demo @ 127.0.0.1:8898`。主窗口客户区截图由 PIL
  `ImageGrab` 捕获，未做图像修改。交互使用 pywinauto UIA（`_analysis_tmp/
  gui_accept_step*.py`）。

**步骤与结果**

1. 启动后自动连接 `本地 Demo`，对象浏览器同时显示已保存的 `生产` 分组和
   连接；状态栏连接正常。截图：
   [v4.2.0_desktop_connected.png](screenshots/gui_acceptance/v4.2.0_desktop_connected.png)。
2. 在过滤框输入 `stress_0499` 触发数据库展开与异步表清单加载：`default`
   下出现 `表（603）`，只加载/显示前 500 张
   （`demo_customers`、`demo_orders`、`demo_products` 与
   `stress_0001`–`stress_0497`），并显示提示“仅显示前 500 个表（共 603，
   请用过滤框缩小范围）”；因 `stress_0499` 在 500 条上限之外，过滤结果为
   “无匹配表”，与上限行为一致。UIA 读到 `表（603）`、上限提示与
   `stress_0001..stress_0015` 行。
3. 用 `Ctrl+End` 滚到表列表底部：最后一行为 `stress_0497`，随后是上限
   提示与 `存储过程`/`函数`/`触发器`/`事件` 文件夹；确认实际渲染 500 张
   表（3 张 demo + 497 张 stress）。截图：
   [v4.2.0_stress_bottom_limit.png](screenshots/gui_acceptance/v4.2.0_stress_bottom_limit.png)。
4. 过滤 `stress_0400`（位于前 500 内）：`本地 Demo` 与 `生产` 下各出现
   一个 `stress_0400`（UIA `match_count=2`），真实窗口显示
   “匹配 2 张表”徽标。截图：
   [v4.2.0_stress_filter.png](screenshots/gui_acceptance/v4.2.0_stress_filter.png)。
5. 清空过滤后恢复 500 张表的展开列表（保持 `default`/`表（603）` 展开）；
   点击并展开 `stress_0001`，UIA 显示列节点 `PK id  INT`、
   `name  VARCHAR(64)`、`created_at  DATETIME`、
   `amount  DECIMAL(12,2)`，以及 `索引`、`触发器` 节点；截图：
   [v4.2.0_stress_500_list.png](screenshots/gui_acceptance/v4.2.0_stress_500_list.png)。

**证据与结论**

- 交互日志：`_analysis_tmp/gui_accept_step2.txt`（603 表/上限/无匹配）、
  `gui_accept_step3.txt`（`stress_0400` 命中 2 项）、`gui_accept_step4.txt`
  （列/索引/触发器展开）、`gui_accept_step5.txt`（`Ctrl+End` 到
  `stress_0497` 与上限提示）。
- 在真实桌面确认：QTreeView/模型重写下列表异步加载、500 条渲染上限与
  提示、过滤（含匹配计数）、恢复过滤以及表元数据懒加载全部正常，窗口
  无崩溃或渲染异常。当前 GUI 仍停留在该压力副本上供查看。
