# LightDB LIMITS 验证报告

- profile: `standard`
- suite: `quick` / scale `1.0`
- generated: `2026-12-07 16:53:17`
- git: `446efe0`
- wall: `26.9012255000016 s`

| 指标 | median | 单位 |
|---|---:|---|
| `insert_rowwise` | 3613.214021985924 | rows/s |
| `insert_batch` | 2488.3325650413108 | rows/s |
| `point_inproc` | 1595.3360086629762 | q/s |
| `range_scan` | 43471.753028040795 | rows/s |
| `aggregate` | 23523.291473155732 | rows/s |
| `pagination` | 21.922978875800773 | q/s |
| `concurrency_point_8` | 1414.4728566730187 | q/s |
| `concurrency_errors` | 0.0 | errors |

## LIMITS 对照

- 本报告 profile = `standard`；suite = `quick`，只覆盖当前数据规模，不自动外推。
- 简单写入：文档口径 ≥200 行/秒；smoke 档仅证明路径可跑，
  standard/full 才用于容量判断。
- 并发写：文档口径 ≤10；`concurrency_errors` 必须为 0。
- 20 GB / 1000 万行 / P99 需另跑长时容量测试，本报告不伪造。
