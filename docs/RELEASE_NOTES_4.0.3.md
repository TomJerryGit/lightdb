# LightDB 4.0.3 发布说明（2026-12-15）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

- 缓冲池不再硬编码 500 页（2MB）：默认 **16384 页（64MB）**，并接入
  `LIGHTDB_BUFFER_POOL_SIZE`（最小 16 页）。
- 修复 `BufferPool._evict_one()` 在大容量下复制整个 LRU 表的 O(n) 退化。
- 200k 点查 P50/P99 0.754/1.396ms。
- 1M 点查 P50/P99 从 45.58/145.44ms 改善到 **0.361/36.15ms**，但仍有
  首查 6.2s、最大 57.77s 的冷页长尾；**1M 点查 Gate 仍未通过**。

## 产物

| 产物 | 大小 | SHA256 | 状态 |
|---|---:|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.3.exe` | 63,299,345 B | `0A6736A1C56AC0E5F1716A40E4A9CAF3F5F123B517ECC990C58E5E222257C0CB` | 已构建；未签名；未做静默安装验收 |
| `dist/release/LightDB-Studio-4.0.3-win64.zip` | 88,130,539 B | `28F240E05E6EC1E44062FFFE46EA8B76463A1FAC2E98E4B0CEE53D8B13D97D9E` | 打包版 `--smoke` PASS |
| `dist/release/lightdb_studio-4.0.3-py3-none-any.whl` | 1,692,419 B | `DFD8005FA3FA24E9D8B3DC3D5F2FE8B5FD99F8E2C828476C547E424A7656700A` | 数据库 + GUI + web |

安装包**未签名**，SmartScreen 可能提示。

## 验证

```text
pytest: 2270 passed, 50 skipped, 1 xfailed
打包版 --smoke: PASS（工作区 HOME）
```

## 已知限制

- 1M×2KB 点查 P99 36ms，未达 10ms；首查 6.2s、最大 57.77s；1M 不算通过。
- 本机 D 盘顺序读 14.4MB/s、随机 4KB 首次读 P50 13.7ms，1M 点查主要受
  冷页 I/O 限制；需要更快磁盘或更大内存/OS 缓存。
- 1M 数据目录 6.465GB；10M 未验证，按外推约 64.7GB。
- 单机、≤10 并发写、无 HA/在线 DDL；关键数据请自行备份并演练恢复。

## 复验

```powershell
Get-FileHash .\dist\installer\LightDB-Studio-Setup-4.0.3.exe -Algorithm SHA256
Get-FileHash .\dist\release\LightDB-Studio-4.0.3-win64.zip -Algorithm SHA256
Get-FileHash .\dist\release\lightdb_studio-4.0.3-py3-none-any.whl -Algorithm SHA256
```
