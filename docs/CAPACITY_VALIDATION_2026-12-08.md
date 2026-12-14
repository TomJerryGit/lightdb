# LightDB 容量/并发验证报告

- profile: `standard`
- rows: **50,000** / payload: **1024 B**
- writers: **4** / write window: 3.0 s
- planned disk: **0.06 GB**
- actual disk: **0.138 GB**
- total wall: **247.25 s**

## 实测

- load: 327.7 rows/s, 0.34 MB/s
- point P50/P99: 0.940 / 3.695 ms (n=200)
- range P50/P99: 4477.147 / 5651.614 ms
- concurrent writes: 348.4 rows/s, errors=0

## Gate

- PASS `no_errors`: []
- PASS `rows_inserted`: 50000/50000
- PASS `point_p99_ms<=10`: 3.6952000082237646
- PASS `write_errors==0`: 0

## 边界

- 本报告只对当次 rows/payload/writers 负责；limits 档需实际长跑。
- 20 GB 是数据+索引+WAL 的总量级，不是单表 payload 承诺。
- P99 使用进程内点查样本；网络/客户端开销另计。

## 未执行的 limits 档（10M 行 / 2KB / 10 writers）

```powershell
python scripts/capacity_benchmark.py --profile limits --dry-run
```

计划：

| 项 | 值 |
|---|---:|
| rows | 10,000,000 |
| payload | 2,048 B |
| writers | 10 |
| 估算数据量 | 21.44 GB |
| 估算耗时 | 按本次 327 rows/s 外推约 8.5 小时（不含索引/WAL 膨胀） |

本次会话**未执行** limits 档：需要专门的大磁盘与长时窗口，且 50k 行的
range scan 已达 4.5–5.7 s，不能据此宣称 10M 行仍满足 LIMITS。
执行前必须确认剩余磁盘 ≥ 30 GB，并在独立数据目录运行。

2026-12-14 更新：1M×2KB 已完成写入（6.465GB、366.6 rows/s、RSS 1273MB），
但点查 P99 145ms 未达 10ms Gate，1M 不算通过；200k 索引-only COUNT P99
5.54ms。详见 [CAPACITY_CALIBRATION_2026-12-11](CAPACITY_CALIBRATION_2026-12-11.md)。
