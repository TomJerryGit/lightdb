# LightDB 4.0.4 发布说明（2026-12-15）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

### 启动/恢复

- 干净 WAL 时跳过 `recover_from_wal()` 的全表恢复索引扫描。
- `_meta.json` 持久化事务号预留上界 `mvcc_epoch`；1M 已迁移库第二次打开
  **118.1s**（原约 22 分钟），旧库首次迁移 634.4s（10.6 分钟）。
- 预留上界在首次发号前落盘，崩溃只跳号不复用，保留事务号单调性。

### 首次点查

- 只读 SELECT 不再初始化 append-only binlog；此前首个查询会扫描全部
  binlog 文件、解码约 101 万条记录，导致 1M 首查 14–57s。

### 实测（同一 1M 数据目录，慢盘）

| 指标 | 修复前 | 修复后 |
|---|---:|---:|
| 1M 点查 P50 | 45.58 ms | **0.357 ms** |
| 1M 点查 P99 | 145.44 ms | **1.254 ms** |
| 1M 点查 max | 57,766 ms | **112.71 ms** |
| 1M 干净重启 | 约 22 min | **118.1 s** |
| 1M 旧库首次迁移 | 22 min | **634.4 s** |

慢盘验收目标（详见 `docs/LIMITS.md` §2.1）：1M 点查 P50/P99 ≤5/≤10ms、
首次冷查询 ≤1s、干净重启 ≤180s，均已达到；**完整 1M benchmark 尚未按
新代码重跑**，上表是定向复测，旧 `1m_fixed.json` 保留为修复前历史。

## 产物

| 产物 | 大小 | SHA256 | 状态 |
|---|---:|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.4.exe` | 63,308,622 B | `3FAE45D5F096759E259E0FB059D43C24472E2EA0A0F7D9E3968D2502C26368CE` | 已构建；未签名；未做静默安装验收 |
| `dist/release/LightDB-Studio-4.0.4-win64.zip` | 88,130,699 B | `5D09EC9D5636792CC549A800E9722AEE9F80B0760E61ABC6B2B49610094192B0` | 打包版 `--smoke` PASS |
| `dist/release/lightdb_studio-4.0.4-py3-none-any.whl` | 1,693,336 B | `2E4D4587F2A9B58CF3EB9D2F7D1792ADCE0D898314E151C2E7AD74915C9C5749` | 数据库 + GUI + web |

安装包**未签名**，SmartScreen 可能提示。

## 验证

```text
pytest: 2273 passed, 50 skipped, 1 xfailed
打包版 --smoke: PASS（工作区 HOME）
check_docs / check_claims / repo hygiene: PASS
```

## 已知限制

- 完整 1M benchmark 未重跑；定向复测点查通过，但负载/索引 warm 仍以旧数据参考。
- 1M×2KB 目录 6.465GB；10M 未验证，按外推约 64.7GB。
- 单机、≤10 并发写、无 HA/在线 DDL；关键数据请自行备份并演练恢复。
- 安装包静默安装未验收。

## 复验

```powershell
Get-FileHash .\dist\installer\LightDB-Studio-Setup-4.0.4.exe -Algorithm SHA256
Get-FileHash .\dist\release\LightDB-Studio-4.0.4-win64.zip -Algorithm SHA256
Get-FileHash .\dist\release\lightdb_studio-4.0.4-py3-none-any.whl -Algorithm SHA256
```
