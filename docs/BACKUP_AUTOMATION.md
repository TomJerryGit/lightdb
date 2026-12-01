# 备份自动化（计划任务 + 每周恢复演练）

> 目标：让"每日备份 + 定期恢复演练"不依赖人记得——用 Windows 计划任务
> 调用 `scripts/backup_automation.py`，并把结果写入 `status.json` 与日志。

## 1. 一次手工验证（装任务前必须做）

```powershell
# 先停掉 LightDB 服务（备份要求数据目录静默）
python scripts\backup_automation.py run `
  --data-dir D:\lightdb\data --out D:\lightdb_backup --keep 14 --drill
# 期望：退出码 0，D:\lightdb_backup\status.json 中 ok=true、verify.ok=true
python scripts\backup_automation.py status --out D:\lightdb_backup
```

- 退出码 `2` = 检测到运行中的服务，备份拒绝执行（先停服）
- 退出码 `1` = 备份/校验失败，看 `<out>\logs\auto-YYYYMMDD.log`
- 每次备份目录：`full-YYYYmmdd-HHMMSS`（含 `manifest.json`）
- `--drill` 会立刻恢复到临时目录并做行数/关键值/WAL=0 自检
- 保留策略：只保留最新 `--keep` 份（`full-*` 且带 manifest），其余删除

## 2. 安装计划任务（当前用户，无需管理员）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_backup_task.ps1 `
  -DataDir D:\lightdb\data -BackupDir D:\lightdb_backup -Keep 14 `
  -DailyAt 02:00 -DrillDay Sunday -DrillAt 03:00
```

会创建两个任务（当前用户交互令牌 `/IT`，无需保存密码/管理员）：

| 任务 | 触发 | 动作 |
|---|---|---|
| `LightDBBackup-Daily` | 每天 `-DailyAt` | `backup_automation.py run --drill --keep N`（备份+校验+保留） |
| `LightDBBackup-Drill` | 每周 `-DrillDay -DrillAt` | `backup_automation.py drill`（对最新备份恢复演练） |

任务实际调用 `<BackupDir>\run_backup.cmd` / `run_drill.cmd`，输出追加到
`<BackupDir>\logs\task-YYYYMMDD.log`。

查看/卸载：

```powershell
schtasks /Query /TN LightDBBackup-Daily /FO LIST
schtasks /Query /TN LightDBBackup-Drill /FO LIST
powershell -ExecutionPolicy Bypass -File scripts\install_backup_task.ps1 -Uninstall
```

## 3. 状态与告警（零依赖）

- `status.json`（每次运行覆盖）：`ok` / `backup` / `verify` / `kept` / `deleted`
  / `error` / `at`
- 日志：`<out>\logs\auto-YYYYMMDD.log` 与 `task-YYYYMMDD.log`
- 告警：计划任务退出码非 0（可在"任务计划程序 → 历史记录"看到，或用一个
  包装脚本把日志转发到邮件/webhook——本项目不内置外部通知，保持零依赖）

## 4. 已知限制（如实）

- **备份需要数据目录静默**：任务运行时会话内若数据库在跑，`run` 返回 2 并
  不产生备份。建议把每日任务安排在维护窗口，或先停止服务；不要用"在线热备"
  描述本功能。
- 计划任务用 `/IT`（当前用户登录时运行）；机器重启后需用户登录才会触发。
  若需"开机即跑"，请改用服务账户并自行评估权限（未内置）。
- 没有自动清理旧备份之外的归档策略（如异地拷贝/对象存储），需要用户自行
  在 `BackupDir` 之上做同步。
- `drill` 验证的是"备份可恢复且逐表校验通过"，不验证业务层数据语义。

## 5. 相关文档

- 手工备份/恢复细节：`docs/BACKUP_RESTORE_GUIDE.md`
- 持久性档位：`docs/DURABILITY_MATRIX.md`
- 发布前检查：`docs/DURABILITY_MATRIX.md` §6.2

> 实测补充：计划任务实际执行的包装命令（
un_backup.cmd / 
un_drill.cmd）已用
> D:\lightdb\data（2 表 / 250 行）实测：备份 1.2s、恢复校验 0.9s、演练 PASS。
> **创建计划任务需要在普通（非 DSH 沙箱）PowerShell 中运行**：沙箱会话对 Task
> Scheduler 无权限（schtasks 报 Access is denied），脚本会给出提示并以 exit 3 结束。

## 6. 计划任务创建失败的排查（2026-11-30 实测）

本机实测：即使普通用户会话，`schtasks /Create` 也可能报 **Access is denied /
拒绝访问**（Task Scheduler 服务在运行、任务查询正常，但创建被限制）。
安装脚本已改为三级回退：

1. 优先 `Register-ScheduledTask`（TaskScheduler 模块，当前用户任务通常无需管理员）
2. 回退 `schtasks /Create /XML`（脚本自动生成带完整 StartBoundary/Principal 的 XML）
3. 仍被拒绝 → 打印明确指引并以 **exit 3** 结束（不再抛异常堆栈）

手动兜底（推荐管理员 PowerShell，或用图形界面导入）：

```powershell
# 只生成 XML（不创建任务）
powershell -ExecutionPolicy Bypass -File scripts\install_backup_task.ps1 `
  -DataDir D:\lightdb\data -BackupDir D:\lightdb_backup -Keep 14 -WriteXmlOnly
# 管理员 PowerShell 导入：
schtasks /Create /TN LightDBBackup-Daily /XML D:\lightdb_backup\LightDBBackup-Daily.xml /F
schtasks /Create /TN LightDBBackup-Drill /XML D:\lightdb_backup\LightDBBackup-Drill.xml /F
# 或：任务计划程序 → 操作 → 导入任务 → 选择上述 XML
```

已实测：生成的 XML 可被 `[xml]` 解析、StartBoundary 正确
（`2026-11-30T02:00:00` / `03:00:00`）；包装命令 `run_backup.cmd` / `run_drill.cmd`
直接执行 rc=0、备份+演练 PASS（日志 `logs\task-cmd.log`）。

## 7. 实机安装与运行验证（2026-12-01）

- 安装方式：普通 PowerShell 运行 install_backup_task.ps1；schtasks /Create
  仍被系统拒绝（Access is denied），脚本自动回退 **Register-ScheduledTask**
  并成功注册（说明该机策略允许 TaskScheduler 模块、不允许 schtasks 创建）。
- 任务状态（schtasks /Query）：
  - LightDBBackup-Daily 下次 2026/12/1 02:00，模式=就绪，登录=仅交互
  - LightDBBackup-Drill 下次 2026/12/6 03:00，模式=就绪，登录=仅交互
- 立即触发实测：
  - schtasks /Run /TN LightDBBackup-Daily → 新备份
    ull-20261201-082636（2 表/250 行/10 文件/47.2 KB，1.6s）→ 恢复自检
    2 表行数/关键值/SHOW CREATE/自增/WAL=0 一致 → 日志 [done] backup ok
  - schtasks /Run /TN LightDBBackup-Drill → [drill] PASS（恢复 3.45s，
    自检一致）
- 当前备份保留 5 份（keep 14），status.json ok=true。
