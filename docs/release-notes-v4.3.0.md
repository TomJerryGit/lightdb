# LightDB 4.3.0 发布说明（2026-12-29）

**类型**：beta 性能/体验版本（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.3.0 是对象浏览器性能第二轮：把列名搜索索引与表结构展开（列/索引/触发器）
移到后台线程，补齐加载态、取消和过期结果丢弃；并基于模型重写后的基准把
表渲染上限从 500 提高到 1000。

## 1. 列名搜索异步化

- `lightdb_studio/ui/object_tree_search.py`：
  - 列索引构建移到后台线程；UI 线程只做签名/连接/库表快照，不再同步执行
    information_schema 或逐表元数据查询。
  - 真实 `DBConnection` 在 worker 内新建独立会话（`copy` 配置），避免与 UI
    共用连接锁/协议包；测试用非 `DBConnection` 假连接复用原对象。
  - 搜索请求带 token、`threading.Event` 取消标记和 worker `thread_id`；
    取消时置位 Event，并尽力 `kill_connection(thread_id)`。
  - 过滤结果 badge/状态显示“正在搜索列名…”（英文 “Searching column names…”）；
    后台完成后重放过滤并显示匹配数。
  - 刷新、重载连接、移除连接、关闭窗口、关闭列名搜索选项都会使旧索引失效并
    取消在途搜索；完成回调校验 token、选项与签名，过期/取消结果直接丢弃。
  - 无连接时直接得到空索引；有连接但无表时仍按原逻辑查询并回退逐表读取。
- 现有“仅搜索当前连接”范围过滤、`object_browser` 状态持久化保持不变。

## 2. 表结构展开异步化

- 新增 `lightdb_studio/ui/object_tree_metadata.py`：
  - 展开表时先插入“加载中...”占位，后台读取列、索引、触发器；完成后一次
    渲染并写入 `tree._table_cache`。
  - 缓存命中立即渲染、不重查；右键“刷新此表”强制重查，并在已有 worker
    运行时先取消旧 worker。
  - 真实连接使用独立后台会话；假连接复用原对象以覆盖测试解析路径。
  - 每个表项保存 token；回调校验 worker 状态、item 是否仍挂载及 token，
    刷新/重建/连接移除后的迟到结果不会污染新树或缓存。
  - 刷新全部/当前连接、移除连接、切换缓存清理和窗口关闭都会取消在途 worker
    （Event + `kill_connection`）；取消时清理加载占位，避免永久“加载中”。
  - worker 失败走安全回退：写入空元数据并渲染“（无列信息）”、索引/触发器
    文件夹，不留加载占位；可用“刷新此表”重试。
- 主窗口 `closeEvent` 现调用 `object_tree.shutdown_workers()`，在关闭连接前
  取消表清单/表元数据/列搜索三类 worker（`ObjectTree.closeEvent` 同样调用）。
- 旧的 `LIGHTDB_SYNC_TREE=1` 同步通道保留给既有测试；新异步用例显式关闭该
  环境变量，覆盖非阻塞、加载态、缓存、强制刷新、取消与过期结果。

## 3. 500 → 1000 表上限（附基准）

offscreen Qt、同步节点构建路径（不含网络），单库单连接：

| 表数 | 构图/加载 | 过滤 `table_00499` | RSS 增量（进程粗测） |
|---:|---:|---:|---:|
| 500 | 0.022s | 9.2ms | 5.7MB |
| 603 | 0.025s | 13.1ms | 1.8MB |
| 1000 | 0.042s | 17.6ms | 2.3MB |
| 2000 | 0.085s | 40.6ms | 4.4MB |
| 4000 | 0.166s | 81.6ms | 7.7MB |

- 1000 表加载与过滤成本仍很低，而 603 表的既有压力库可完整显示，因此将
  `TABLE_RENDER_LIMIT` 从 500 提高到 **1000**。
- 暂不引入“加载更多”：超过 1000 仍只渲染前 1000 并显示上限提示，继续用
  过滤框缩小范围；基准显示 2000/4000 成本可接受，但保留上限作为大树防护。
- 性能测试同时改为 `TABLE_RENDER_LIMIT + 50` 张表，验证恰好渲染 1000 张、
  上限提示存在、过滤仍可命中第 1000 张。

## 验证摘要

```text
tests/test_object_tree_async_metadata.py：6 passed（新增）
tests/test_object_tree_state.py：11 passed
对象树相关测试文件：277 passed（另新增主窗口关闭清理 1 项）
全量（RC 0960248，3 次顺序运行均 0 failed）：
  主仓 2350 passed / 50 skipped / 1 xfailed（27:11）
  worktree 2349 passed / 51 skipped / 1 xfailed（28:56）
  worktree 2349 passed / 51 skipped / 1 xfailed（28:25）
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
完整安装（4.3.0 clean）：真实安装器 10 项全 PASS（20.64s）
完整升级（4.2.1 → 4.3.0）：真实安装器 11 项全 PASS（26.72s，
  升级后 DisplayVersion=4.3.0）
发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（未签名 WARN）
架构门禁：OK（main_window=4452/4500；object_tree 模块均 ≤1700 行）
i18n 门禁：0 条硬编码 UI 中文
英文截图基线：11 张（无视觉基线变化）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.3.0.exe` | 63,399,415 B | `ADE6A4C8A7F98B5A78B8A7B8EE85B0F696AE640A7DB2C31A46EF7C4A3969246C` |
| `dist/release/LightDB-Studio-4.3.0-win64.zip` | 88,219,733 B | `C0BABA22596FEBECBD357C440787E38AC497B625184FDB0884FE2C713830CF69` |
| `dist/release/lightdb_studio-4.3.0-py3-none-any.whl` | 1,733,690 B | `9D637866A7CF171872B4BCE0D9556476716A40C03C5CDA03F768059F8AFA2A6E` |

同一 Release 附 `release_manifest.json` 与 `SHA256SUMS`；安装包未签名
（Authenticode: NotSigned），SmartScreen 可能提示。

## 真实桌面验收（2026-12-29）

4.3.0 打包版（Medium 临时副本、隔离配置）连接 8898 上的独立 603 表压力副本
（原始 `data_demo` 未修改）：

- `表（603）` 完整展开，`Ctrl+End` 可见 `stress_0600`，无“仅显示前 1000”提示；
- `stress_0001` 展开显示 4 列与“索引/触发器”；
- 通过 `⋯ → 搜索选项 → 搜索列名（较慢）` 启用列搜索后过滤 `amount`，显示
  “匹配 601 张表”，与数据库统计（600 张 stress 表 + `demo_orders`）一致。

截图：[603 顶部](screenshots/gui_acceptance/v4.3.0_desktop_603_top.png)、
[603 底部](screenshots/gui_acceptance/v4.3.0_desktop_603_bottom.png)、
[表结构展开](screenshots/gui_acceptance/v4.3.0_table_async_expanded.png)、
[列名搜索](screenshots/gui_acceptance/v4.3.0_column_search_amount.png)、
[搜索选项菜单](screenshots/gui_acceptance/v4.3.0_search_options_menu.png)。
加载占位/取消/过期丢弃由 gated 自动化测试覆盖；真实桌面确认端到端结果。

## 已知边界

- 上限仍为 1000，未实现“加载更多”；超过部分请用过滤框定位。
- 每个后台搜索/表元数据 worker 使用独立数据库会话，会多占用一条连接；
  取消依赖既有引擎的 `KILL <id>`（终止目标会话）语义。
- 表元数据 worker 失败时安全显示空结构并写入空缓存，不区分错误原因；
  需手动“刷新此表”重试。
- 本次未改数据库引擎、schema、连接配置或安装器流程。
- 安装包仍未签名；代码签名需外部证书。
