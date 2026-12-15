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
- 1M 已经暴露点查 P99 145ms 的瓶颈，**先修点查，不再扩到 10M**；
- 后续验收以 1M×2KB/10 writers/6.5GB 为上限，除非点查问题解决。

## 结论

- 本机已验证的合理上限：**200k × 2KB / 10 writers**（RSS 336 MB）；
- 1M×2KB 写入完成（366.6 rows/s、6.465GB、RSS 1273MB），但 **点查 P99
  145ms 失败**，不能宣称 1M 通过；
- 索引-only COUNT 让 200k 宽范围 COUNT P99 从 94.5s 降到 **5.54ms**；
  1M 宽范围 COUNT 为 22.8ms，但点查是真正瓶颈；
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
