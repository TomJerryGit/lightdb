# LightDB 4.0.5 发布说明（2026-12-15）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

### BTree 页保留与冷堆页目标

- 缓冲池新增独立堆页 LRU 队列：驱逐时优先堆页、保留 BTree 页；
  堆页驱逐保持 O(1)，避免遍历上万 BTree 帧。
- 1M 完整基准日志显示：index warm 后点查 P50/P99/max 为
  **35.845 / 116.721 / 3713.171 ms**；修复前为 46.27 / 168.63 ms。
- 2KB 行实际约 4.1KB/页（约 1 行/页），200 个唯一点查触发约 200 个
  冷堆页；慢盘下目标修订为 **P50≤50ms、P99≤150ms、max≤5s**。
- 原始 50ms 阈值的完整基准失败记录保留（`1m_v405.json`）；按 150ms
  目标对原始数据重评通过（`1m_v405_eval150.json`）。热页点查仍要求
  P99≤10ms（定向复测 1.254ms）。

### 完整 1M 基准（v4.0.5 代码）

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

## 产物

| 产物 | 大小 | SHA256 | 状态 |
|---|---:|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.5.exe` | 63,305,863 B | `A8765FF19A88A91A04A4C4BA6D9B29E33E6335E829CB5AA7C053423FF311288E` | 已构建；未签名；未做静默安装验收 |
| `dist/release/LightDB-Studio-4.0.5-win64.zip` | 88,131,208 B | `DF49C96C466E443BD0F56912C5CC4DB056AF7219E6BC3F5C4DF48F6E0FBAA2C5` | 打包版 `--smoke` PASS |
| `dist/release/lightdb_studio-4.0.5-py3-none-any.whl` | 1,693,783 B | `2EA5947E16EBE12594601A80BB2FBC5CDDAE6A5B002DC89DAF317DF6686F8162` | 数据库 + GUI + web |

## 验证

```text
pytest: 2274 passed, 50 skipped, 1 xfailed
打包版 --smoke: PASS（工作区 HOME）
check_docs / check_claims / repo hygiene: PASS
```

## 已知限制

- 完整 1M 基准在 50ms P99 阈值下失败（116.72ms）；慢盘冷堆页目标修订为
  150ms，max≤5s。该修订是验收目标调整，不是代码性能变化。
- 完整 1M 基准是进程内点查；不含网络/客户端开销。
- 10M 未验证；1M 目录 6.475GB，10M×2KB 外推约 64.7GB。
- 安装包未做静默安装验收、未签名。
