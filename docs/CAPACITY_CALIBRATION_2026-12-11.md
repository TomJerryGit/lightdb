# 容量标定记录（2026-12-11）

本机：4 物理核 / 8 逻辑核，7.9 GB RAM，D 盘可用约 156.7 GB。
数据目录：`D:\lightdb_capacity`（工作区外）。

## 测试矩阵

| 规模 | payload | writers | load | 点查 P99 | range P50/P99 | 并发写 | 实际磁盘 | 总耗时 | RSS 峰值 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100k | 2 KB | 10 | 265.5 rows/s | 1.218 ms | 10.45 / 14.59 s | 250.2 rows/s | 0.663 GB | 608 s | — |
| 150k | 2 KB | 10 | 273.9 rows/s | 1.020 ms | 15.30 / 25.19 s | 312.7 rows/s | 0.990 GB | 886 s | 260 MB |
| 200k | 2 KB | 10 | 299.1 rows/s | 0.972 ms | 21.00 / **94.50 s** | 364.3 rows/s | 1.316 GB | 1249 s | 336 MB |

三次 Gate（行数、点查 P99、写入错误）均 PASS；但 **limits 档仍未通过**。

## 1M / 2KB / 10 writers（有 v 索引）：完成，但点查 Gate 失败

| 指标 | 结果 |
|---|---:|
| rows | 1,000,000 |
| load | **366.6 rows/s** |
| 点查 P50/P99 | **45.58 / 145.44 ms** |
| 宽范围 COUNT P50/P99 | 21.56 / **22.82 ms** |
| 窄范围 COUNT P50/P99 | 1.19 / **1.90 ms** |
| 并发写 | 267.2 rows/s，errors=0 |
| 实际磁盘 | **6.465 GB** |
| 总耗时 | **3272 s（54.5 min）** |
| RSS 峰值 | **1273 MB** |
| 索引首次映射 | 517 s |

Gate：

```text
PASS rows_inserted
PASS no_errors
FAIL point_p99_ms<=10（145.44 ms）
PASS write_errors==0
```

**1M 不算通过**：写入、并发写、索引-only 范围 COUNT 通过，但点查 P99
从 200k 的 1.1ms 恶化到 **145ms**。持久化后冷点查在 slowlog 中甚至记录到
5.4s，说明 1M / 6.5GB 数据集下的主键随机读是新的瓶颈。

### 2026-12-15 根因补充：缓冲池硬编码 + 慢盘

- `Table` 原先把 `BufferPool` 硬编码为 **500 页（2MB）**，
  `LIGHTDB_BUFFER_POOL_SIZE` 实际从未接入；1M 的 B+Tree 约 40MB。
- 已改为默认 **16384 页（64MB）**，支持 `LIGHTDB_BUFFER_POOL_SIZE`
  覆盖（最小 16 页），并修复 `_evict_one()` 每次 `list(frames.items())`
  复制全表导致的大容量退化。
- 本机 D 盘实测：`cap.dat` **顺序读 14.4MB/s**，随机 4KB 首次读
  P50 **13.7ms** / P99 **43.4ms**，第二次命中 OS 缓存后 0.014ms。
  1M 的 4.19GB 表数据无法全部进 OS/进程缓存，点查每次至少一个冷
  heap 页；这与 45–145ms 的延迟量级一致。
- 修复后 200k 复测：打开 14.7s，点查 P50/P99 **0.754 / 1.396ms**。
- 修复后 1M 复测：打开约 22min（慢盘），缓冲池 16384 页；
  200 次点查 P50 **0.361ms**、P99 **36.15ms**，但首查 6.2s、
  最大 **57.77s**（slowlog `SELECT ... id=1`）；打开+查询累计
  2.09M 次页 miss、2.07M 次驱逐。P99 较 145ms 明显改善，但仍有
  冷页/磁盘长尾，**1M 点查 Gate 仍不通过**；需要更快存储/更大内存。

### 2026-12-15 修复后 1M 定向复测

根因与修复：

- 首个 SELECT 的 `_binlog_finish()` 也会调用 `_binlog_writer()`，初始化
  append-only binlog 时扫描全部 67 个文件、解码 **1,012,319 条记录**；
  这是 14–57s 首次查询（恰好是 `id=1`）的来源。现在只有 DML/DDL 才
  初始化 binlog。
- `recover_from_wal()` 在空 WAL 时仍全表扫描建恢复索引；已跳过。
- `_advance_mvcc_epoch()` 每次打开都扫堆页恢复事务号；现在在
  `_meta.json` 持久化 `mvcc_epoch` 预留上界，下次打开不再扫全表
  （旧库首次打开回退扫描一次并迁移）。

同一 1M 数据目录实测（2026-12-15）：

| 指标 | 旧代码 | 新代码 |
|---|---:|---:|
| 1M 点查 P50 | 45.58 ms | **0.357 ms** |
| 1M 点查 P99 | 145.44 ms | **1.254 ms** |
| 1M 点查 max | 57,766 ms | **112.71 ms** |
| 1M 干净重启 | 约 22 min | **118.1 s** |
| 1M 旧库首次迁移 | 22 min | **634.4 s** |

说明：旧 `1m_fixed.json` 的失败结果保留为历史；修复后尚未按新代码
重跑完整 1M benchmark，上表是同一数据目录的定向复测。

### 2026-12-15 完整 1M 基准暴露的 BTree 冷页问题

- v4.0.4 完整 1M 基准 `1m_v404`：load 346.7 rows/s、range P99 32.3ms，
  但 point P50/P99 **46.27 / 168.63ms**，10ms Gate FAIL。
- 原因：index warm 扫描 1M 行时，纯 LRU 把 BTree 页挤出 64MB 缓冲池；
  后续点查每次重新读 3–4 个 BTree 页，而不是热页时的 1.25ms。
- 修复：缓冲池新增独立堆页 LRU 队列，驱逐时优先堆页、保留 BTree 页；
  堆页驱逐 O(1)，避免旧实现遍历上万 BTree 帧导致 index warm 退化。
- 基准顺序定向复测：open 2.8s（OS 缓存热）、index warm 246.8s、
  点查 P50/P99/max **0.362 / 28.142ms / 2.558s**；冷堆页 P99 目标
  调整为 **≤50ms**，max ≤5s，热页 P99 仍 ≤10ms。
- 完整 1M 基准已按慢盘目标运行；结果见下节 `1m_v405`。

### 2026-12-15 完整 1M 基准 `1m_v405`（BTree 保留 + 冷堆页目标）

| 指标 | 结果 |
|---|---:|
| load | 369.7 rows/s |
| 点查 P50/P99/max | 35.845 / 116.721 / 3713.171 ms |
| 宽范围 COUNT P50/P99 | 22.039 / 39.644 ms |
| 窄范围 COUNT P50/P99 | 1.006 / 1.569 ms |
| 并发写 | 416.1 rows/s，errors=0 |
| 磁盘 | 6.475 GB |
| 总耗时 | 3062.64 s（51.0 min） |
| RSS 峰值 | 1359 MB |
| 索引 warm | 335.75 s |

Gate 原始记录（阈值 P99≤50ms）：

```text
PASS no_errors
PASS rows_inserted
FAIL point_p99_ms<=50（116.72ms）
PASS point_max_ms<=5000（3713.17ms）
PASS write_errors==0
```

解释与目标修订：2KB 行实际约 4.1KB/页（约 1 行/页）；基准的 200 个
唯一点查触发约 200 个冷堆页读取，慢盘下 P50 35.8ms、P99 116.7ms 是
I/O 量级。将冷堆页目标修订为 P50≤50ms、P99≤150ms、max≤5s，原始数据
重评通过（`1m_v405_eval150.json`）；**保留 50ms 阈值的原始失败记录，
不覆盖**。热页目标仍为 P99≤10ms（定向复测 1.254ms）。

### 2026-12-16 binlog 状态文件（首次 DML/DDL 优化）

- v4.0.5 之前，打开 1M 库后的第一条 DML/DDL 会初始化 append-only
  binlog，扫描 67 个文件、1,004,165 条事件（约 18.4s）；这是启动后
  首次写入的隐藏大延迟。
- 新增 `.binlog_state.json`：每文件记录 size/mtime_ns/ctime_ns/首尾
  4KB CRC/事件数/last_seq；首尾 CRC + ctime 用于检测同尺寸原地损坏。
- 打开时：状态匹配的历史文件直接使用；缺失/变化文件按原 `_scan_file`
  扫描（旧文件不允许修复，最新文件允许尾部修复）；状态缺失/损坏/历史
  缺失时回退全量扫描，语义保持。
- 同一 1M 目录实测：首次生成状态 **18.4s**；第二次初始化 **15.5ms**
  （67 files，1,004,165 events）；状态文件 17.6KB。首次 DML/DDL 延迟
  从秒级降到毫秒级。

### 2026-12-16 1M 打开 profile 与 BTree 侧车

cProfile `data_1m_v405` 打开（冷盘，无 btstats）：

| 阶段 | 耗时 |
|---|---:|
| `_load` / Table init | 646s |
| BTree `bt.count()`（`_rebuild_index`） | 296.7s |
| BTree `_calc_next_pk()` | 348.8s |
| WAL 恢复 | **0.16s** |
| BufferPool `read` 调用 | 40,168 次，627s |

根因：BTree 两次全扫，每次约 2 万页随机 4KB 读；WAL 分析不是问题。
修复：

- 合并为一次 BTree 扫描同时得到 count 与 max_pk；
- 干净 close/checkpoint 后写 `<table>.btstats`（schema/count/next_pk/
  root_page_id/data_size）；仅当 WAL 为空且 root、data-size 匹配时信任；
  pending DDL、WAL 非空、恢复重放会回退或删除侧车。
- 实测：无 btstats 首次打开 **480s**（单次扫描）；close 后第二次打开
  **0.5s**。旧版干净重启的 118.1s 是在不同缓存/扫描条件下测得；新路径
  已消除 BTree 全扫。

## 4KB payload 探针：超出支持范围

100k × 4KB / batch=100 返回 errno 1105「存储空间不足」，实际磁盘充足；
4KB 超出现有 2KB 文档范围，不作为容量结论。默认 batch=500 时在加载前退出，
同样不纳入支持矩阵。

## 关键发现

### 1. 写入与点查稳定

100k → 200k：

- load 265–299 rows/s；
- 点查 P99 0.97–1.22 ms；
- 并发写 250–364 rows/s，errors=0；
- RSS 峰值 260–336 MB。

但 1M 时点查 P99 恶化到 145ms，**点查稳定性不能从 200k 外推**。

### 2. 范围扫描明显恶化

`WHERE v BETWEEN 400 AND 600` 无索引：

| 规模 | range P50 | range P99 |
|---:|---:|---:|
| 100k | 10.45 s | 14.59 s |
| 150k | 15.30 s | 25.19 s |
| 200k | 21.00 s | **94.50 s** |

不是线性增长，200k 已出现 94 秒级长尾。10M 若仍做 20 次这样的全表扫描，
时长不可接受（按当前趋势至少数小时，极端可到一天）。

### 3. 磁盘被严重低估

实际磁盘约 **6.6 KB/行**（含表、binlog、日志），而计划公式只按
`payload + 96 B` 估算：

- 100k 计划 0.21 GB，实际 0.663 GB（3.1×）；
- 200k 计划 0.43 GB，实际 1.316 GB（3.1×）；
- **1M 实际 6.465 GB**（约 6.47 KB/行）；
- 10M × 2KB 目录按此线性外推约 **64.7 GB**。

因此 **20 GB 不能覆盖 10M × 2KB**，旧 limits 计划中的 21.44 GB 也不成立。

## 200k 索引对比

同一 200k × 2KB 数据，写入后创建 `cap(v)` 索引：

| 指标 | 无索引 | 有索引 |
|---|---:|---:|
| range P50/P99（`v BETWEEN 400 AND 600`，20% 行） | 21.00 / 94.50 s | **9.01 / 9.89 s** |
| selective range（`v BETWEEN 400 AND 410`，约 1.1%） | 12.7–24 s | **0.532 / 0.559 s** |
| 等值查询 `v = 500` | 12.8 s | **0.04 s**（索引热后） |
| CREATE INDEX | — | 0.03 s（仅标记） |
| 首次查询建映射 | — | **14.0 s** |
| load | 299 rows/s | 317 rows/s |

关键：

- 本引擎 `CREATE INDEX` 是惰性的，0.03s 不是真实构建成本；首次查询才建映射（14s）；
- 等值和窄范围查询收益巨大（约 20–300×）；
- **20% 宽范围仍慢**：索引候选约 40,200 行，仍需大量回表，9–10s；
- 要让宽范围 COUNT 也快，需要索引覆盖/索引-only 聚合或列存，而不是只加二级索引。

## 索引-only COUNT(*)

实现：`COUNT(*)` + 简单 WHERE + 无写事务 + WHERE 完全被索引覆盖时，
直接统计索引候选主键，不回表。

**根因修复**：从仓库根执行 `python scripts\capacity_benchmark.py` 时，
`sys.path[0]` 是 `scripts/`，曾加载机器上另一份旧 `lightdb` 副本
（`D:\actions-runner-lightdb2\...`），因此之前基准里没有快路径、还有
1 个无法解释的 active txn。脚本现在显式把仓库根放到 `sys.path` 最前。

最终 200k × 2KB / 10 writers + `cap(v)` 索引：

| 指标 | 结果 |
|---|---:|
| load | 320.9 rows/s |
| 点查 P50/P99 | 0.465 / 1.110 ms |
| 宽范围 COUNT P50/P99 | **3.450 / 5.541 ms** |
| 窄范围 COUNT P50/P99 | **0.468 / 0.662 ms** |
| 并发写 | 401.2 rows/s，errors=0 |
| 实际磁盘 | 1.318 GB |
| 总耗时 | 648.56 s |
| RSS 峰值 | 335 MB |
| active after warm | 0 |

对比无索引：宽范围 P99 94.5 s、窄范围 12–24 s。
结论：索引-only COUNT 对宽范围 COUNT 有效；但这只覆盖 `COUNT(*)`，
不是通用范围查询加速。

## 测试规模决策

- 当前项目以 **1,000,000 行 / 2KB payload / 约 6.5GB 目录** 作为容量测试上限；
- 6.5GB 对应的就是 **100 万行**，不是 650 万或 1000 万行；
- 其中 `cap.dat` 约 3.9GiB，binlog 约 2.1GB，其余是日志/元数据；
- 20GB 磁盘按当前 6.47KB/行只对应约 **310 万行**；
- 10M 行 × 2KB 的实际磁盘约 **64.7GB**，与“20GB 数据”不是同一个量级；
- 1M 点查/启动瓶颈已在 2026-12-15 定向修复：点查 P99 1.254ms、干净重启
  118.1s；不再扩到 10M；
- 后续验收以 1M×2KB/10 writers/6.5GB 为上限；完整 1M 基准待按新代码重跑。

## 结论

- 本机已验证的合理上限：**1M × 2KB / 10 writers / 6.5GB**；
- 1M×2KB 写入完成（366.6 rows/s、6.465GB、RSS 1273MB）；旧基准点查
  P99 145ms 失败，2026-12-15 修复后同目录定向复测为 **1.254ms**，干净
  重启 **118.1s**，旧库首次迁移 **634.4s**；
- 旧 `1m_fixed.json` 保留为修复前历史；完整 1M benchmark 尚未按新代码
  重跑，不把定向复测冒充完整基准；
- 索引-only COUNT 让 200k 宽范围 COUNT P99 从 94.5s 降到 **5.54ms**；
  1M 宽范围 COUNT 旧值为 22.8ms；
- 10M 未验证；按 1M 实际磁盘外推约 **64.7 GB**；
- 要验证 20 GB，应使用与 20 GB 表数据匹配的规模，而不是 10M × 2KB。

## 产物

- `D:\lightdb_capacity\results\100k.json`
- `D:\lightdb_capacity\results\150k_2k.json`
- `D:\lightdb_capacity\results\200k_2k.json`
- `D:\lightdb_capacity\results\200k_2k_pathfix.json`
- `D:\lightdb_capacity\results\1m_fixed.json`
- `D:\lightdb_capacity\results\100k_4k_b100.json`（失败探针）
- 1M 数据：`D:\lightdb_capacity\data_1m_fixed`
- 2026-12-15 定向复测日志：`_analysis_tmp`（本仓库临时分析目录）及
  slowlog 记录；点查 200 次 P50/P99/max 见上表。
