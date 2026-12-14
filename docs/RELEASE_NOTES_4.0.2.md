# LightDB 4.0.2 发布说明（2026-12-14）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

- 静态/动态 UI 中文硬编码 **0**；动态消息、错误态、Toast 分层完成。
- 表单 accessibleName、关键对话框首焦点与 Tab 链测试。
- 索引-only `COUNT(*)`：200k×2KB 宽范围 P99 **5.54ms**。
- 1M×2KB 写入完成：366.6 rows/s、6.465GB、RSS 1273MB。
- 修复自动提交只读快照泄漏；修复容量脚本误加载旧 `lightdb` 副本。

## 产物

| 产物 | 大小 | SHA256 | 状态 |
|---|---:|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.2.exe` | 63,311,225 B | `43E7552C7A5B6CD1C6EBC072F00515AB10C56E3B463AB4E70FF1617E9C9BF403` | 已构建；静默安装冒烟 FAIL；未签名 |
| `dist/release/LightDB-Studio-4.0.2-win64.zip` | 88,129,462 B | `2D7EB226C160B1A27F31945FD0921B7D6912278ECFC48CB18A303C1C11893047` | 打包版 `--smoke` PASS |
| `dist/release/lightdb_studio-4.0.2-py3-none-any.whl` | 1,692,014 B | `F9AD8BB0BCCAA78661DC7FD0B37480DB6F4DA902895992578C582839522510A6` | 数据库 + GUI + web wheel |

安装包**未签名**，SmartScreen 可能提示；本次静默安装冒烟返回 exit 1，
未定位为代码问题，因此不宣称安装包已验收。建议优先使用便携 zip 或 wheel。

## 验证

```text
pytest: 2268 passed, 50 skipped, 1 xfailed
GUI 打包 --smoke: PASS（工作区 HOME）
dynamic QMessageBox 中文: 0
静态 UI 中文: 0
```

## 已知限制

- 1M×2KB 点查 P99 **145ms**，未达 10ms；1M 不算容量通过。
- 10M×2KB 未执行；按 1M 外推目录约 64.7GB，20GB 不覆盖该场景。
- 单机、≤10 并发写、无 HA/在线 DDL；关键数据请自行备份并演练恢复。

## 复验

```powershell
Get-FileHash .\dist\installer\LightDB-Studio-Setup-4.0.2.exe -Algorithm SHA256
Get-FileHash .\dist\release\LightDB-Studio-4.0.2-win64.zip -Algorithm SHA256
Get-FileHash .\dist\release\lightdb_studio-4.0.2-py3-none-any.whl -Algorithm SHA256
```
