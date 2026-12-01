# LightDB 4.0.1 发布说明（2026-12-01）

**类型**：修复版（免费 / 轻量 / 单机）
**下载**：安装包与便携 zip 见 `dist/installer`、`dist/release`（SHA256 见下）
**定位**：免费、本地优先的 MySQL 兼容轻量数据库 + Studio/Web 管理工具；适合学习、
个人项目、内部小工具与单机应用；**不适合关键业务数据库**（见 `docs/LIMITS.md`）。

## 亮点

- **崩溃一致性修复**：checkpoint 中断窗口（数据页已落盘、根指针未落盘）被硬杀后
  不再出现重复行；新增 6 场景持久性矩阵（18/18 PASS）与确定性回归测试。
- **备份/恢复正常自动化**：每日备份+恢复校验+保留策略、每周恢复演练；Windows
  计划任务安装/卸载脚本已实机验证（Register-ScheduledTask 回退路径），Daily 与
  Drill 均实际触发并 PASS。
- **客户端兼容扩展**：pymysql / SQLAlchemy / mysql-connector-python / **JDBC
  Connector/J 8.4** 通过基础用例；修复 5 个协议兼容问题（认证 salt、前导注释、
  多变量 `@@`、PREPARE/EXECUTE 二进制、标准 session 变量）。

## 修复

- 崩溃恢复：checkpoint 中断后的重复可见行（详见 `docs/DURABILITY_MATRIX.md` §3）
- 认证 salt 可打印化（JDBC 1045）
- SQL 前导注释 / 多变量 `SELECT @@` / 预处理元数据
- metrics HTTP 405 在 Windows 的 RST
- GUI 测试在 Qt 损坏时的整套件崩溃（收集期跳过 + 预检修复）

## 升级说明

1. **先备份数据目录并演练恢复**（`docs/BACKUP_RESTORE_GUIDE.md`）。
2. 卸载旧版本 → 安装 4.0.1 → 指向原数据目录。
3. 回滚步骤见 `docs/UPGRADE_ROLLBACK_GUIDE.md`（30 分钟内可回滚）。

## 校验

| 产物 | 大小 | SHA256 |
|---|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.1.exe` | 63,005,124 B | `53B3A98617B30BA55A8AA1D5A7C94911872A5F034E61C012915C5B93231C0D81` |
| `dist/release/LightDB-Studio-4.0.1-win64.zip` | 87,809,696 B | `20D34BA54A8F9A65B7BC28B029DED888FF9E0FD81F54B289C68D4401E3167FF0` |

本地复算：

```powershell
Get-FileHash .\dist\installer\LightDB-Studio-Setup-4.0.1.exe -Algorithm SHA256
Get-FileHash .\dist\release\LightDB-Studio-4.0.1-win64.zip -Algorithm SHA256
```

哈希同时写入 `dist/release/SHA256SUMS` 与 `dist/release/release_manifest.json`
（`dist/` 不入库）；可用 `python scripts/verify_release.py --release-dir dist/release --version 4.0.1 --no-authenticode` 复验。
安装包**未签名**（Authenticode: NotSigned），SmartScreen 可能提示。

## 已知限制（节选）

- 单机、≤20 GB、≤10 并发写、无 HA/在线 DDL；安装包未签名（SmartScreen 可能提示）
- autocommit 掉电可能丢尾部未 fsync 记录；需要掉电不丢请用显式 `COMMIT`
- mysql CLI 5.0 认证包不兼容（建议 5.6+ 或 GUI 客户端）；DBeaver 未系统验证
- 完整限制见 `docs/LIMITS.md`；免责声明见 `docs/POSITIONING.md`

## 免责声明

免费软件、按现状提供、不附带担保；**请勿用于无法承受数据丢失的场景**，并自行
定期备份与演练恢复。
