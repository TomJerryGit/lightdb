# SELECT COUNT(*) 排查与优化（2026-12-22）

> v4.0.11 已进一步加入增量 visible_count 缓存并修复
> `LIGHTDB_OLAP_DISPATCH=0` 旧路径；见
> [COUNT_STAR_20261223](COUNT_STAR_20261223.md)。本文保留为 4.0.10 基线。

## 发现

在 `data_1m_v405`（2.65M 行、约 11.6GB）上：

- 优化前 `SELECT COUNT(*) FROM cap` **超过 10 分钟未返回**；
- 200k 数据上同一查询耗时 **22.57s**；
- 根因是 OLAP 分派路径为 `COUNT(*)` 仍通过 `_fetch_columns()`
  调用 `Table.select()`，把首列所有行（含 JSON 负载）取出来，再交给
  向量化聚合。除此之外，旧并行 COUNT 路径还会把 DELETE 墓碑索引项
  计入结果。

## 优化

1. 新增 `Table.count_visible(read_view, column=None)`：
   - 单遍遍历 BTree 索引项，只读取堆行头 `xmin/xmax`；
   - 头版本不可见时才沿 `prev` 链回溯；
   - `COUNT(*)` 不解码 JSON 负载；DELETE 墓碑被正确排除；
   - 结果与 OLAP/行存对该查询的可见性语义一致。
2. OLAP 的纯 `COUNT(*)` 分派在**无 WHERE、无 GROUP BY** 时直接调用
   `count_visible`，不再取首列；仍然走 OLAP 分派并保留列名/统计语义。
3. 持久化可见计数缓存：
   - `Table.count_visible` 在无活跃写事务时把结果缓存；
   - `.btstats` 新增可选字段 `visible_count`（clean shutdown/checkpoint 写入）；
   - 任意 INSERT/UPDATE/DELETE、回滚、TRUNCATE、VACUUM、恢复都会失效缓存；
   - 带活跃写事务时 COUNT 不使用缓存；
   - clean reopen 从 `.btstats` 读取缓存。

## 实测

### 200k（`data_crash_200k`，BTree 索引 205,429 项，含墓碑）

- 优化前：`SELECT COUNT(*)` **22.57s**，结果 205,405（旧 OLAP 路径）；
- 优化后：**3.334s**，结果 205,405（正确，排除 24 个墓碑索引项）。

### 2.65M（`data_1m_v405`，BTree 索引 2,651,613 项）

| 项目 | 结果 |
|---|---|
| 首次 `COUNT(*)`（无缓存） | **302.284s**，结果 **2,651,589** |
| shut down → clean reopen 后第二次 `COUNT(*)` | **0.059s**，结果 2,651,589 |
| 缓存字段 | `.btstats` 中 `visible_count` |

报告/日志：`benchmarks/count_star_265m_20261222.json`、`benchmarks/count_star_265m_20261222.log`

## 剩余限制

- 冷表首次 COUNT 仍需一次 BTree+堆页访问，2.65M 约 5 分钟；读取 11.6GB
  的慢盘随机页是瓶颈。缓存只让后续查询与 clean reopen 变成 O(1)。
- 要让首次 COUNT 也变快，需要持久化可见计数/墓碑计数的增量维护；
  这是下一步方向，当前不宣称已解决。
- 显式设置 `LIGHTDB_OLAP_DISPATCH=0` 的旧并行 COUNT 路径仍为旧语义
  （200k 上 16.35s、返回含墓碑的 205,429）；默认 OLAP 路径已修复。
- `SELECT COUNT(*)` 的 COUNT 缓存只在无活跃写事务时计算；写事务后
  缓存失效并重新走单遍扫描。
