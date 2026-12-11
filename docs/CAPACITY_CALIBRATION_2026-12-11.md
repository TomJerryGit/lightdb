# 容量标定记录（2026-12-11）

本机：4 物理核 / 8 逻辑核，7.9 GB RAM，D 盘可用约 156.7 GB。
数据目录：`D:\lightdb_capacity`（工作区外）。

## 1M / 2KB 尝试：未完成

命令：

```powershell
python scripts\capacity_benchmark.py --profile limits --rows 1000000 `
  --payload-bytes 2048 --writers 10 `
  --data-dir D:\lightdb_capacity\data_1m `
  --out D:\lightdb_capacity\results\1m.json --yes
```

结果：

- 进程在约 **198,500 行** 后消失；
- 没有生成 `1m.json`，也没有 Python traceback；
- 已写入数据约 **1.34 GB**；
- 当前环境只有约 2.2 GB 可用内存，最可能是内存压力，但**不能仅凭现象断言 OOM**；
- 不把这次尝试算作 1M 通过。

## 100k / 2KB 标定：完成

| 指标 | 值 |
|---|---:|
| rows | 100,000 |
| payload | 2,048 B |
| writers | 10 |
| 计划磁盘 | 0.21 GB |
| 实际磁盘 | **0.663 GB** |
| 总耗时 | 608.29 s |
| load | **265.5 rows/s**（0.54 MB/s） |
| point P50/P99 | **0.479 / 1.218 ms**（n=200） |
| range P50/P99 | **10.447 / 14.587 s** |
| concurrent writes | **250.2 rows/s**，errors=0 |

Gate：`no_errors` / `rows_inserted` / `point_p99_ms<=10` / `write_errors==0` 全部 PASS。
但这不是 limits 档通过。

磁盘组成：

```text
cap.dat        428,388,352 B   (4.28 KB/row)
binlog/*       约 266 MB
其他             约 5 MB
```

## 对 10M / 20GB 的含义

按 100k 实测线性外推（只作规划，不是承诺）：

| 项 | 100k 实测 | 10M 线性外推 |
|---|---:|---:|
| 表数据 | 0.428 GB | **约 42.8 GB** |
| binlog（当前默认保留） | 0.266 GB | 约 26.6 GB |
| 合计 | 0.663 GB | **约 69 GB** |
| load | 265.5 rows/s | 约 10.5 h |
| 单次 range | 10–15 s | 约 17–24 min |
| 20 次 range | — | 约 6–8 h |
| 总时长（不含备份） | 608 s | **约 16–19 h** |

结论：

1. **20 GB 不能覆盖 10M × 2KB 的实际表数据**（表数据外推已约 42.8 GB）；
2. binlog 若保留，实际目录可达约 69 GB；
3. 本机 D 盘空间足够 100k 与一次 1M 尝试，但 **8 GB 内存不足**；
4. 10M 全量在当前机器上不具备现实可执行性，需 16–32 GB 内存并接受 1–2 天窗口；
5. 范围扫描是长跑的主要时间风险，20 次扫描可能占 6–8 小时。

## 可继续的做法

- 在有 16 GB+ 内存的机器上先跑 **200k / 2KB**，确认进程稳定；
- 再跑 **1M / 2KB**，记录 RSS 峰值与磁盘增长；
- 只有 1M 稳定后，才讨论 10M；
- 若要验证 20 GB 上限，应把 payload/行数降到与 20 GB 表数据匹配的规模，
  不能继续用 10M × 2KB 作为 20 GB 的证明。
