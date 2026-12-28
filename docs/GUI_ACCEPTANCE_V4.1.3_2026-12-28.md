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
KILL 取消）。

后续（2026-12-28）在 v4.1.3 tag `4864dc6` 的独立 worktree 补跑：
- 第 2 次（`full_pytest_v413_wt_2.log`，25:57）：**2330 passed, 51 skipped,
  1 xfailed, 0 failed**（多 1 个 8898 服务不可用 skip）。
- 第 3 次（`full_pytest_v413_wt_3.log`，26:56）：2329 passed, 51 skipped,
  1 xfailed, **1 failed = `tests/regression/test_performance.py::test_memory_stability`**
  （长跑内存增长 112.9MB > 50MB；非 GUI）；该测试在 worktree 隔离复跑
  0.68s 通过，主仓隔离也通过。不是 GUI 失败，但严格“连续 3 次 0 failed”
  被这一次非 GUI 波动打断。
- 重跑第 4 次（`full_pytest_v413_wt_4.log`，26:42）：**2330 passed,
  51 skipped, 1 xfailed, 0 failed**。
- 第 5 次（`full_pytest_v413_wt_5.log`，31:59）：**2330 passed, 51 skipped,
  1 xfailed, 0 failed**（并发执行其他验证时耗时较长）。
- 第 6 次（`full_pytest_v413_wt_6.log`，30:51）：**2330 passed, 51 skipped,
  1 xfailed, 0 failed**。

**净结果：4.1.3 共 6 次完整全量，5 次 0 failed（1 主仓 + 4 worktree），
另 1 次仅有非 GUI 内存阈值波动（隔离复跑通过）；6 次均无 GUI 失败。
最后连续 3 次（worktree 第 4/5/6 次）均为 0 failed，连续门禁补齐。**
不把 4.1.2 的 3 次计作 4.1.3 的成绩。

- 定向：`test_object_tree_state.py` 11 passed；对象树/搜索/工作区/生命周期
  集合 96 passed（4.1.2 时）；4.1.3 改动后的完整全量见上。

## 4. 完整安装/升级验收（2026-12-28，PASS）

**结果**（运行真实安装器，非 `--smoke-payload`）：

- 独立安装（`_analysis_tmp/installer_smoke_413_clean.json`，21.99s）：
  `silent_install`、`installed_exe`、`uninstaller`、`start_menu_shortcut`、
  `uninstall_registry`、`upgrade_version`（DisplayVersion=4.1.3）、
  `exe_smoke`、`silent_uninstall`、`cleanup_install_dir`、
  `cleanup_registry` 全部 PASS。
- 覆盖升级（`_analysis_tmp/installer_smoke_413_upgrade.json`，35.09s）：
  `upgrade_from_install`（4.1.2 安装退出码 0）、`silent_install`（4.1.3）、
  `installed_exe`、`uninstaller`、`start_menu_shortcut`、
  `uninstall_registry`、`upgrade_version`（DisplayVersion=4.1.3）、
  `exe_smoke`、`silent_uninstall`、`cleanup_install_dir`、
  `cleanup_registry` 全部 PASS。
- 事后复核：开始菜单 `LightDB Studio` 目录和 HKCU
  `...\Uninstall\{8E0D...}_is1` 均不存在；无 LightDB-Studio 残留进程；
  未安装到系统默认目录。证据：`_analysis_tmp/installer_smoke_413_ise.log`、
  `installer_smoke_413_clean.json`、`installer_smoke_413_upgrade.json`、
  `ise_token_probe.txt`、`ise_uninstall_probe.txt`。

**根因与复测环境**：

- 之前写的“DSH 会话 HKCU 写权限限制”不够准确。实际是工作区根
  `D:\lightdb_project` 带 `Mandatory Label\Low Mandatory Level:(OI)(CI)(NW)`，
  安装包从该目录继承 Low 标签；Windows 对带低完整性标签的 EXE 以 Low
  Integrity 运行。进程令牌探针显示安装器主进程及其 `.tmp` 引擎为
  `IntegrityRID=0x1000`，而 PowerShell ISE / Python 子进程为 `0x2000`。
  因此 Inno 创建 `Start Menu\Programs\LightDB Studio` 和
  `HKCU\...\Uninstall\{8E0D...}_is1` 时得到 `Error 5` 并回滚。
- 复测未修改发布产物内容：将 4.1.3/4.1.2 安装包复制到 Medium 临时目录，
  用 `icacls <copy> /setintegritylevel M` 将**副本**标签改为 Medium；
  `icacls` 显示 `Mandatory Label\Medium Mandatory Level:(NW)`，副本与源文件
  SHA256 一致（4.1.3 `05A20CCD198C3C35A019317E14C038B1E0D6F6E00F3E670FA5350B3D1D407CA5`，
  4.1.2 `645D1BCF7079818A1F33352E66D64DEC93B92A03200303AB2D188416C555BD03`）。
  在交互式 PowerShell ISE（Medium）中运行 smoke；同时把子进程 TEMP/TMP
  指向 Medium 测试目录，否则卸载器第二阶段会继承 Low 临时目录并以退出码
  1 失败（`ise_uninstall_probe.txt` 中单次 Medium-TEMP 卸载成功可复现）。
  这是本机工作区文件标签导致的环境差异，产品安装器逻辑未改。
- 历史记录中的“最近成功完整安装/升级仍为 4.0.8”应更正为：
  **4.1.3 已通过完整 clean 安装与 4.1.2 → 4.1.3 升级 smoke。**

## 5. 仍未完成 / 边界

- **4.1.2 连续 3 次全量**已补齐（见 4.1.2 验收文档：2327/2326/2326 三连，
  两次 51 skip 因 8898 不可用）。
- **QTreeWidget → QAbstractItemModel 重写**：未做。当前 500 表上限、
  120/批渲染、token/KILL 取消和列索引缓存已生效；500 表展开性能用例实测
  约 0.03s（两次 0.027s / 0.032s，`_analysis_tmp/perf_tree_413.log`），
  未发现 QTreeWidget 在当前规模下是瓶颈。大规模模型迁移会触及右键、拖拽、
  展开状态和大量测试，在没有性能证据前不纳入 4.1.x。
- 列索引同步查询；极端多连接/大列集首次搜索可能卡顿（未做后台化）。
- 4.1.3 未重拍真实桌面截图；真实桌面交互证据为 4.1.2 的
  [v4.1.2_object_filter.png](screenshots/gui_acceptance/v4.1.2_object_filter.png)。
