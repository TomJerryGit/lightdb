# LightDB 4.0.6 发布说明（2026-12-16）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

### binlog 状态文件与首次 DML/DDL

- 新增 `.binlog_state.json`（17.6KB）：记录每个 binlog 文件的
  size/mtime_ns/ctime_ns/首尾 4KB CRC/事件数/last_seq。
- 打开时只扫描状态不匹配的文件；命中状态时不再全量解码历史 binlog。
- 1M 旧库首次建状态 **18.4s**；之后同一目录初始化 **15.5ms**
  （67 个文件、1,004,165 条事件）。首次 DML/DDL 延迟从秒级降到毫秒级。
- 保留损坏语义：状态不匹配/历史缺失/状态损坏时回退扫描；旧文件不允许
  修复，最新文件仍只修复尾部；CRC 损坏显式报错。

### 沿用 4.0.5 的性能与目标

- 1M 热页点查 P50/P99：0.357/1.254ms；
- 1M index warm 后冷堆页点查：P50/P99/max 35.845/116.721/3713.171ms；
- 慢盘目标：冷堆页 P99≤150ms、max≤5s；原始 50ms 阈值失败记录保留；
- 1M 干净重启定向 118.1s；旧库首次迁移 634.4s。

## 产物

| 产物 | 大小 | SHA256 | 状态 |
|---|---:|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.6.exe` | 63,311,688 B | `0C0EAA71A56A34348121D5925AA0018BCC154F183C1D5A1E824384042EE25E34` | 已构建；未签名；未做静默安装验收 |
| `dist/release/LightDB-Studio-4.0.6-win64.zip` | 88,135,352 B | `8709C3CB04A692FD13A650788E7ED100DD4D54E8A9EA19FF59983865E005F64D` | 打包版 `--smoke` PASS |
| `dist/release/lightdb_studio-4.0.6-py3-none-any.whl` | 1,695,270 B | `D81E2BB150F7424F03E629965964A3BD51B1D7A528A85F0981BF1DA59B1D2C78` | 数据库 + GUI + web |

## 验证

```text
pytest: 2275 passed, 50 skipped, 1 xfailed
打包版 --smoke: PASS（工作区 HOME）
check_docs / check_claims / repo hygiene: PASS
```

## 已知限制

- 完整 1M benchmark 是进程内结果；慢盘冷堆页 P99 116.7ms，已按 150ms
  目标重评；10M 未验证。
- 安装包未签名、静默安装未验收。
- 首个 binlog 状态缺失的旧库仍需一次性扫描（1M 实测 18.4s）。
