# LightDB v4.3.0 验收记录（2026-12-29）

4.3.0 是对象浏览器性能/体验版本：列名搜索索引与表结构展开（列/索引/触发器）
改为后台线程，带加载态、token/取消、过期结果丢弃与缓存；并基于模型重写后的
基准把表渲染上限从 500 提高到 1000。

## 1. 实现检查

### 列名搜索

- 文件：`lightdb_studio/ui/object_tree_search.py`。
- UI 线程只做 `_signature`、`_tables_by_connection`、`_db_names` 快照；
  `_run_index_build` 在后台线程读取 information_schema 或逐表回退。
- 真实 `DBConnection`→新建独立会话；假连接复用原对象。每次连接更新
  `state['thread_id']`，取消时置 Event 并 `kill_connection(thread_id)`。
- `on_column_index_ready` 校验 token、选项、签名；有效结果写入
  `_column_index`/`_column_index_signature` 并重放 `_apply_filter_now`，
  过期结果丢弃。
- `is_column_search_pending` 驱动 `_show_filter_count` 的加载态；
  `invalidate_column_index` 用于选项关闭、刷新、重载、移除连接与关闭窗口。

### 表结构展开

- 新增文件：`lightdb_studio/ui/object_tree_metadata.py`。
- `load_table_children`：生产默认异步；缓存命中直接渲染；强制刷新弹出旧缓存
  并替换旧 worker。`LIGHTDB_SYNC_TREE=1` 时保留同步测试路径。
- `start_table_metadata_loader`：挂 loading 占位、表项 token、worker 状态；
  `_run_metadata_loader` 独立会话读取列/索引/触发器。
- `on_table_meta_ready` 校验 worker token、item 挂载与表项 token，再写缓存并
  渲染；异常安全回退为空元数据。
- `cancel_table_metadata_loaders` 支持按连接取消；`ObjectTree.closeEvent`、
  `clear_table_cache`、`refresh_preserving`、`reload_connection_preserving`、
  `remove_connection` 已接入取消/失效。
- 新增 `ObjectTree.shutdown_workers()`；`ObjectTree.closeEvent` 与
  `MainWindow.closeEvent` 均调用它，主窗口关闭时先取消三类对象树 worker
  再关闭连接；`test_gui_window_lifecycle.py` 新增主窗口关闭清理用例。

### 上限

- `TABLE_RENDER_LIMIT = 1000`；超过时仍按上限渲染并显示上限提示。

## 2. 自动化测试

- 新增 `tests/test_object_tree_async_metadata.py` **6 passed**：
  1. 列搜索非阻塞 + 加载态（gated 假连接）+ 完成后 2 张匹配；
  2. 列搜索取消：Event 置位、`kill_connection(4242)`、旧 token/取消结果丢弃；
  3. 表展开异步加载态、缓存命中不重查、强制刷新重新加载；
  4. 表展开取消：清理占位/token、KILL、显式迟到结果不写缓存；
  5. worker 失败安全回退并清理加载态；
  6. 关闭窗口取消在途 worker。
- `tests/test_object_tree_state.py` **11 passed**（列名搜索用例改为等待异步完成）。
- 对象树相关 20 个测试文件合计 **277 passed**
  （`_analysis_tmp/async_meta_broad_430.log`；较上轮 276 增加主窗口关闭清理
  1 项）。
- 性能用例更新为 `TABLE_RENDER_LIMIT + 50` 张表：验证恰好 1000 行、上限提示、
  过滤第 1000 张；`test_studio_performance_ux.py` 定向通过。
- 架构/i18n/宣称/截图/打包门禁均通过：
  `main_window=4452/4500`、UI 模块均 ≤1700 行、0 条硬编码 UI 中文、
  11 张英文截图基线、`check_packaging.py` 通过。
- 全量（三次有效顺序运行，RC 后单进程顺序执行，避免固定端口/共享状态互相污染）：
  - <!-- V430_FULL_RUNS -->

## 3. 表上限基准

方法：offscreen Qt；`LIGHTDB_SYNC_TREE=1`；单库单连接；临时把上限调高到覆盖
测试规模；测量 `_load_db_children` 构建节点、`processEvents`、以及过滤
`table_00499` 的耗时。脚本/日志：`_analysis_tmp/bench_tree_cap.py`、
`_analysis_tmp/bench_tree_cap.log`。该基准不包含真实网络/数据库等待，生产异步
表清单仍按 120 条/批渲染（`object_tree_async.py`，本次仅调整上限、未改批大小）。

| 表数 | 构图/加载 | 过滤 | RSS 增量 |
|---:|---:|---:|---:|
| 500 | 0.022s | 9.2ms | 5.7MB |
| 603 | 0.025s | 13.1ms | 1.8MB |
| 1000 | 0.042s | 17.6ms | 2.3MB |
| 2000 | 0.085s | 40.6ms | 4.4MB |
| 4000 | 0.166s | 81.6ms | 7.7MB |

结论：1000 表成本低于 0.05s 加载、20ms 过滤，603 表压力库可完整显示；将上限
从 500 提高到 1000。2000+ 仍保留上限与过滤入口，暂不实现“加载更多”
（需要额外的剩余表存储、分批 UI 操作与缓存失效规则；本次评估后未纳入）。

## 4. 安装/升级（4.3.0）

真实安装器（非 `--smoke-payload`）完成 clean 安装与 4.2.1 → 4.3.0 覆盖升级；
测试副本仅恢复 Medium 完整性标签（SHA256 与发布件一致，内容未改）：

```text
clean 安装：10 项 PASS，20.64s（silent_install / installed_exe / uninstaller /
  start_menu_shortcut / uninstall_registry / upgrade_version=4.3.0 / exe_smoke /
  silent_uninstall / cleanup_install_dir / cleanup_registry）
4.2.1 → 4.3.0 升级：11 项 PASS，26.72s（含旧版安装、升级后
  DisplayVersion=4.3.0、exe_smoke、静默卸载与清理）
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（仅未签名 WARN）
```

日志：`_analysis_tmp/installer_smoke_430_ise.log`、
`installer_smoke_430_clean.json`、`installer_smoke_430_upgrade.json`。

## 5. 真实桌面验收

<!-- V430_DESKTOP_ACCEPTANCE -->

## 6. 边界与未纳入项

- 上限仍为 1000，未实现“加载更多”；超过部分用过滤定位。
- 后台搜索/表元数据 worker 各使用独立数据库会话；取消依赖 `KILL <id>`
  终止目标会话（引擎既有语义）。
- 表元数据 worker 失败时安全回退为空结构并写空缓存，不区分错误原因；
  “刷新此表”可重试。
- 既有 `LIGHTDB_SYNC_TREE=1` 测试通道保留；生产默认异步，新用例覆盖异步路径。
- 安装包未签名（NotSigned）；代码签名需外部证书。
- 生产 backlog 未纳入本次：`connections.json` 明文凭据保护、Web SECRET
  env 注入、代码签名、onefile 复核、Web GUI 功能与剩余手工截图。
