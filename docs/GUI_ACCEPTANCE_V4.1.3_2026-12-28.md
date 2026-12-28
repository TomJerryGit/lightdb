# LightDB Studio v4.1.3 验收记录（2026-12-28）

4.1.3 补齐对象浏览器搜索范围、分批渲染与真正取消。以下为实际结果与未完成边界。

## 1. 列名搜索 / 仅当前连接范围

- 新增 `lightdb_studio/ui/object_tree_search.py`：
  - `prepare_search()`：当过滤词非空且 `_search_columns` 打开时构建/复用
    `_column_index`（key = conn, schema, table → 小写列集合）。
  - 优先每连接一条 `SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME FROM
    information_schema.COLUMNS WHERE TABLE_SCHEMA IN (...)`；
    结果行异常/查询失败时回退 `MetadataLoader.columns()` 逐表读取。
  - `table_matches()` 判定表节点可见性：表名包含 → 匹配；列名包含 → 匹配；
    `_search_current_connection` 时只留当前选中项所属连接；无过滤词时不筛。
  - `set_search_option()` 更新属性、列索引失效并重放 `_apply_filter_now()`。
  - 当前项变化时（工具栏安装的 currentItemChanged 钩子）若仅当前连接开启
    且有过滤词，则重新过滤。
- `⋯ → 搜索选项` 菜单有两项 checkable：`搜索列名（较慢）`、`仅搜索当前连接`；
  状态写入 `capture_view_state` / `object_browser` 持久化并在恢复时设置。
- LightDB demo 实测：`information_schema.COLUMNS` 的 WHERE 语法接受，返回 16 列
  （demo_customers.id/name/city/level/created_at 等）。
- 测试：
  `test_column_name_search_finds_tables_by_column`（过滤 `id` 时无选项 0 表，
  开列名搜索后 24 表命中）、
  `test_current_connection_only_search_scope`（两连接共 40 可见表 → c2 20 表）
  通过；搜索选项菜单项及 toggled 状态在 `test_object_browser_more_menu_...`
  中断言。

## 2. 异步 120/批渲染 + 真取消

- 新增 `lightdb_studio/ui/object_tree_async.py`：
  - `start_table_loader()`：递增 token 写到 folder(role+2)，worker 状态记录
    `thread_id`/`cancel` Event/`conn_name`；DBConnection.connect 后检查 cancel。
  - `on_tables_ready()`：校验 token；错误显示 retry 行；空表提示；
    `_add_batch()` 以 `TABLE_BATCH_SIZE=120` 逐批 `_add_table_node`；
    上限 `min(TABLE_RENDER_LIMIT, len(tables))`；完成时 `_after_tables()`
    重放过滤 + `resume_view_state`。
  - 每次 batch 前复验 folder token；切换/刷新后旧 batch 无法写新树。
  - `cancel_table_loaders()`：置位 cancel；对已有 thread_id 的 worker 用
    `conn.kill_connection(thread_id)` 发 KILL；清空 `_table_batches`，返回取消数。
  - `refresh_preserving`、`reload_connection_preserving`、`remove_connection`
    调用取消；frame token 与列索引在 refresh/reload 失效。
- 测试：
  `test_table_batches_render_progressively_and_finish`（240 表分批，完成
  token 清空、count=240、batch 字典清空）、
  `test_cancel_table_loaders_sets_event_and_kills_session`（Event set、
  kill_connection 收到 4242、loaders 清空）通过。
- 边界：取消是 metadata worker 的 socket/session 级 KILL + 合作式 event；
  不是对任意查询的取消（普通查询走既有 QueryWorker + KILL）。

## 3. 自动化

**4.1.3 全量（`_analysis_tmp/full_pytest_v413_1.log`，27:07）：
2331 passed, 50 skipped, 1 xfailed, 1 warning, 0 failed（2382 用例）**。
较 4.1.2 的 2327 passed 增加 4 项（列名搜索、当前连接范围、分批渲染、
KILL 取消）。4.1.3 只跑了 1 次完整全量；4.1.2 的 3 次门禁仍按实际记录
（1 次通过 + 2 次中断）不计作通过。

- 定向：`test_object_tree_state.py` 11 passed；对象树/搜索/工作区/生命周期
  集合 96 passed（4.1.2 时）；4.1.3 改动后的完整全量见上。

## 4. 仍未完成 / 未宣称通过

- **4.1.2 连续 3 次全量**：4.1.2 只完整通过 1 次（2327 passed, 29:11）；
  后续 2 次尝试分别在会话切换时被 Job runner 中断（`full_pytest_v412_2.log`
  57%、`full_pytest_v412_2b.log` 30%，无测试失败迹象）。不补记为通过。
- **完整安装/升级**：4.1.1 `--smoke --upgrade-from 4.1.0` 在 DSH 会话因
  HKCU/开始菜单 Error 5 失败（Inno 自动回滚、无残留）；4.1.3 尝试用 CUA
  启动 cmd，传统控制台不支持后台键盘注入，`useSystemInput:true` 等待超时，
  未运行安装器。最近完整安装/升级仍为 4.0.8；4.1.3 `--smoke-payload` PASS。
- **QTreeWidget 模型重写**：未做。按之前建议，当前 500 表上限、异步分批、
  token 取消、列索引缓存已缓解瓶颈；无测量证据表明必须重写。
- 列索引同步查询；极端多连接/大列集首次搜索可能卡顿（未做后台化）。
- 4.1.3 未重拍真实桌面截图；真实桌面交互证据为 4.1.2 的
  [v4.1.2_object_filter.png](screenshots/gui_acceptance/v4.1.2_object_filter.png)。
