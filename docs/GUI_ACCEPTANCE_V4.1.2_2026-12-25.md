# LightDB Studio v4.1.2 验收记录（2026-12-25）

4.1.2 是对象浏览器优化版。本文件记录本轮实际完成的改动、自动化结果、
真实桌面检查与仍未宣称通过的边界。

## 1. 刷新保持状态与过滤重放（PASS）

新增 `lightdb_studio/ui/object_tree_state.py`，`refresh_all` /
`_reload_connection` 改用它。对 4.1.1 的整树重建行为，新增保留：

- 所有展开路径（连接组/连接/DB/Tables 等文件夹/表节点）；
- 当前项、多选（仍存在的节点）、滚动锚点/数值、过滤文本与焦点；
- 刷新后显式重放过滤（之前仅恢复 DB 展开与当前项）；
- 异步 `_on_tables_ready` 调用 `resume_view_state` 恢复晚到的展开节点；
- 当前项不存在时按 `current_chain` 回退到最深的仍存在祖先。

测试 `tests/test_object_tree_state.py`：
`test_refresh_preserves_expansion_selection_and_filter`、
`test_filter_result_survives_refresh`、
`test_late_async_table_expands_when_resumed` 通过。

## 2. 搜索闭环（PASS，离线；真实桌面部分）

- 过滤框：`Enter` 打开第一张可见匹配表（`_open_first_filter_match` →
  `_open_table_item`），`Esc` 清空并回到树（QShortcut，仅过滤框上下文），
  `Ctrl+Alt+F` 聚焦/全选过滤框（View 菜单 action，命令面板可取）。
- 过滤结果 badge：`filter_count_label` 作为 QTreeWidget 子控件浮在树上，
  不参与工具栏最小宽度；`匹配 N 张表` / `无匹配表` 中英 i18n。
- 新增回归：`test_filter_enter_opens_first_match_and_badge_clears`、
  `test_workspace_home.py::test_focus_tree_filter_action_shortcut` 通过。
- 真实桌面 4.1.2（1850×980，用户原配置 navicat/中文、demo server）：
  `Ctrl+Alt+F` 后 UIA 显示过滤 Edit focused；设置 `demo_customers` 后
  badge 显示 **匹配 2 张表**，对象树仅剩两个匹配的 `demo_customers`，
  顶栏只剩过滤/＋/刷新/⋯ 与右侧 badge；截图：
  [v4.1.2_object_filter.png](screenshots/gui_acceptance/v4.1.2_object_filter.png)。
  真实桌面 CUA 的 Enter 没有打开可辨识的数据编辑 Tab（焦点丢失），
  因此不以该桌面按键结果作通过；Enter 行为由上面的信号路径测试覆盖。

## 3. 异步 token / 加载态（PASS，自动化）

- `_TreeLoadSignals.tables_ready` 增加 token；每次 `_start_table_loader`
  生成递增 token 写入 `Qt.UserRole + 2`；`_on_tables_ready` 对旧 token
  直接丢弃；成功/失败后清空 token。
- 失败：文件夹保留错误文本，并加一条“⚠ 加载失败，双击重试”行；
  `_on_double_click` 双击调用 `_load_db_children` 重试；空表显示“（无表）”。
- 测试 `test_stale_table_result_ignored_and_error_has_retry` 通过。
- 边界：这是逻辑丢弃旧结果，不是底层连接强制取消；批次插入（500 行内
  分批渲染）本轮未实现，保留 500 上限/异步线程。

## 4. 工具条精简 / 状态持久化（PASS 自动化；持久化桌面未宣称）

- 新增 `object_tree_toolbar.py`：隐藏 toolbar 里的分组下拉，改为 `⋯` QMenu：
  刷新当前连接、刷新全部连接、折叠全部、按分组筛选（不可见 group_filter
  仍保留以兼容旧测试/内部 API）。
- 过滤/＋/刷新/⋯ 控件有 accessibleName。
- `object_browser` section（version=1）写入返回状态：expanded/selected/
  current_chain/anchor/scroll/filter_text；`load_persisted_view` 安全降级。
  MainWindow 初始化读取；`_on_tab_changed` 在首个连接出现时应用并
  `resume_view_state`；`closeEvent` 保存。
- 测试 `test_object_browser_more_menu_exposes_deferred_actions`、
  `test_persisted_view_roundtrip` 通过。
- 真实桌面限制：CUA 启动的 4.1.2 进程退出后用户目录 `ui_layout.json` 未
  写入（同 4.1.0 验收的 CUA 写权限限制）；因此 `object_browser` 持久化
  只算 round-trip 测试通过，不宣称真实桌面落盘。
- 真实桌面 F9 的自动按键导致页面切到“计划”分类（不可靠的 CUA 组合键
  行为），未将它计入验收；过滤保留由自动化测试断言（`refresh_all`
  重放过滤）。

## 5. 自动化结果

**4.1.2 全量（`_analysis_tmp/full_pytest_v412_1.log`，29:11）：
2327 passed, 50 skipped, 1 xfailed, 1 warning, 0 failed（2378 用例）**。
较 4.1.1 的 2319 passed 增加 8 项（object_tree_state 7 + workspace_home
过滤快捷键 1）；50 skip / 1 xfailed 与 4.1.1 相同。发布时只跑了 1 次全量；
2026-12-28 又在 v4.1.2 tag (a591005) 的独立 detached worktree 补跑 2 次
（同规则）：第 2 次 **2326 passed, 51 skipped, 1 xfailed, 0 failed**
（27:22，`full_pytest_v412_wt_2.log`）；第 3 次 **2326 passed, 51 skipped,
1 xfailed, 0 failed**（26:13，`full_pytest_v412_wt_3.log`）。
多出的 1 个 skip 为 `test_studio_p2_visuals` 的“8898 服务端不可用”
（worktree 未起 demo server），不是失败。**同一 commit 连续 3 次全量
0 failed**（两次 51 skip 为环境差异）。

- 定向 GUI 子集（`test_gui_smoke_ci`、`test_studio_smoke`、
  `test_studio_startup_lazy`、`test_studio_p1_editor_tree`、
  `test_studio_performance_ux`、`test_gui_window_lifecycle`、
  `test_gui_ux_optimizations`、`test_gui_mouse_lifecycle`、
  `test_studio_theme_ribbon`、workspace/object-tree 新测试）：**152 passed**。

## 6. 未完成 / 边界

- 列名搜索、仅当前连接范围搜索未实现（本轮仍是表名 contains）。
- 未做 QTreeWidget → QAbstractItemModel 重写（按建议不先做）。
- 异步 token 不是 socket 级强制取消；旧线程可能在后台自然结束。
- 过滤 badge 采用浮层，不占宽度；badge 位置随 resize 调整。
- 完整安装/升级仍受 DSH HKCU 写权限 Error 5 限制（4.1.1/4.1.2 均只做
  `--smoke-payload` PASS；最近成功完整安装/升级为 4.0.8）。
- 3 次连续全量见第 5 节：第 1 次 2327/50 skip，第 2/3 次 2326/51 skip，
  均 0 failed；不把 4.1.1 的 3× 计作 4.1.2 成绩。
