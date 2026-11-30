# LightDB 备份计划任务安装/卸载（Windows）
#
# 推荐（管理员 PowerShell 最稳）：
#   powershell -ExecutionPolicy Bypass -File scripts\install_backup_task.ps1 `
#     -DataDir D:\lightdb\data -BackupDir D:\lightdb_backup -Keep 14 `
#     -DailyAt 02:00 -DrillDay Sunday -DrillAt 03:00
#
# 若本机策略禁止脚本创建任务，可先只生成 XML：
#   ... -WriteXmlOnly
# 再到「任务计划程序 → 导入任务」分别导入：
#   <BackupDir>\LightDBBackup-Daily.xml / LightDBBackup-Drill.xml
#
# 卸载：
#   powershell -ExecutionPolicy Bypass -File scripts\install_backup_task.ps1 -Uninstall

param(
    [string]$DataDir = '',
    [string]$BackupDir = '',
    [int]$Keep = 14,
    [string]$DailyAt = '02:00',
    [string]$DrillDay = 'Sunday',
    [string]$DrillAt = '03:00',
    [string]$Prefix = 'LightDBBackup',
    [string]$PythonExe = 'python',
    [switch]$Uninstall,
    [switch]$WriteXmlOnly
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
if (-not $DataDir) { $DataDir = Join-Path $repo 'data' }
if (-not $BackupDir) { $BackupDir = Join-Path $repo 'backups_auto' }

$dailyTask = "$Prefix-Daily"
$drillTask = "$Prefix-Drill"

if ($Uninstall) {
    foreach ($t in @($dailyTask, $drillTask)) {
        & schtasks /Delete /TN $t /F *> $null
        Write-Host "deleted task: $t (不存在则忽略)"
    }
    exit 0
}

New-Item -ItemType Directory -Force -Path $BackupDir, (Join-Path $BackupDir 'logs') | Out-Null
$dataAbs = (Resolve-Path -LiteralPath $DataDir -ErrorAction Stop).Path
$backupAbs = (Resolve-Path -LiteralPath $BackupDir).Path
$script = Join-Path $repo 'scripts\backup_automation.py'

# 计划任务实际调用的包装脚本：固定日志名 + UTF-8 环境（GBK 控制台友好）
$dailyCmd = Join-Path $BackupAbs 'run_backup.cmd'
$drillCmd = Join-Path $BackupAbs 'run_drill.cmd'
$cmdCommon = @"
@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set "LOG=$BackupAbs\logs\task-cmd.log"
"@
@"
$cmdCommon
"$PythonExe" "$script" run --data-dir "$dataAbs" --out "$backupAbs" --keep $Keep --drill >> "%LOG%" 2>&1
exit /b %ERRORLEVEL%
"@ | Set-Content -Path $dailyCmd -Encoding ASCII
@"
$cmdCommon
"$PythonExe" "$script" drill --out "$backupAbs" >> "%LOG%" 2>&1
exit /b %ERRORLEVEL%
"@ | Set-Content -Path $drillCmd -Encoding ASCII
Write-Host "包装脚本: $dailyCmd"
Write-Host "          $drillCmd"

function Write-TaskXml([string]$taskName, [string]$description,
                       [string]$cmdFile, [string]$triggerXml) {
    $userId = if ($env:USERDOMAIN) { "$env:USERDOMAIN\$env:USERNAME" } else { $env:USERNAME }
    $start = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss')
    $xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>$description</Description>
  </RegistrationInfo>
  <Triggers>
$triggerXml
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>$userId</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>cmd.exe</Command>
      <Arguments>/c "$cmdFile"</Arguments>
    </Exec>
  </Actions>
</Task>
"@
    $path = Join-Path $BackupAbs "$taskName.xml"
    [System.IO.File]::WriteAllText($path, $xml,
        (New-Object System.Text.UnicodeEncoding($false, $true)))
    Write-Host "已生成: $path"
    return $path
}

$dailyTrigger = @"
    <CalendarTrigger>
      <StartBoundary>$(Get-Date -Format 'yyyy-MM-dd')T${DailyAt}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
    </CalendarTrigger>
"@
$drillTrigger = @"
    <CalendarTrigger>
      <StartBoundary>$(Get-Date -Format 'yyyy-MM-dd')T${DrillAt}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek>
        <DaysOfWeek><$DrillDay /></DaysOfWeek>
        <WeeksInterval>1</WeeksInterval>
      </ScheduleByWeek>
    </CalendarTrigger>
"@

$dailyXml = Write-TaskXml $dailyTask 'LightDB 每日备份+恢复校验+保留策略' $dailyCmd $dailyTrigger
$drillXml = Write-TaskXml $drillTask 'LightDB 每周恢复演练' $drillCmd $drillTrigger
if ($WriteXmlOnly) {
    Write-Host ''
    Write-Host "已按 -WriteXmlOnly 只生成 XML。导入方法（二选一）："
    Write-Host "  A) 管理员 PowerShell: schtasks /Create /TN $dailyTask /XML `"$dailyXml`" /F"
    Write-Host "                       schtasks /Create /TN $drillTask /XML `"$drillXml`" /F"
    Write-Host "  B) 任务计划程序 → 操作 → 导入任务 → 选择上面的 XML"
    exit 0
}

function Install-OneTask([string]$name, [string]$xmlPath) {
    # 1) 优先用 Register-ScheduledTask（TaskScheduler 模块，对当前用户任务通常无需管理员）
    $registered = $false
    if (Get-Command Register-ScheduledTask -ErrorAction SilentlyContinue) {
        $prev = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            Register-ScheduledTask -TaskName $name -Xml (Get-Content $xmlPath -Raw) -Force *> $null
            if ($LASTEXITCODE -eq 0 -or $?) { $registered = $true }
        } catch { $registered = $false }
        $ErrorActionPreference = $prev
    }
    if ($registered) { Write-Host "[OK] 已注册任务: $name"; return $true }
    # 2) 回退 schtasks /Create /XML
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $out = & schtasks /Create /TN $name /XML $xmlPath /F 2>&1
    $rc = $LASTEXITCODE
    $ErrorActionPreference = $prev
    $out | Out-Host
    if ($rc -eq 0) { Write-Host "[OK] 已创建任务: $name"; return $true }
    return $false
}

$okDaily = Install-OneTask $dailyTask $dailyXml
$okDrill = Install-OneTask $drillTask $drillXml

if ($okDaily -and $okDrill) {
    Write-Host ''
    Write-Host '两个计划任务安装成功：'
    & schtasks /Query /TN $dailyTask /FO LIST | Out-Host
    & schtasks /Query /TN $drillTask /FO LIST | Out-Host
    Write-Host ''
    Write-Host "立即触发一次: schtasks /Run /TN $dailyTask"
    Write-Host "日志: $backupAbs\logs\task-cmd.log ；状态: $backupAbs\status.json"
    exit 0
}

Write-Host ''
Write-Host '!! 计划任务创建被系统拒绝（Access is denied / 拒绝访问）。这通常是本机策略/权限限制。'
Write-Host '!! 请按以下顺序处理：'
Write-Host '   1) 用「管理员 PowerShell」重跑本脚本（右键开始菜单 → Windows PowerShell(管理员)）：'
Write-Host "      powershell -ExecutionPolicy Bypass -File `"$PSCommandPath`" -DataDir `"$dataAbs`" -BackupDir `"$backupAbs`" -Keep $Keep"
Write-Host '   2) 若仍被拒绝，打开「任务计划程序」→ 操作 → 导入任务，选择：'
Write-Host "      $dailyXml"
Write-Host "      $drillXml"
Write-Host '   3) 导入时如提示用户/凭据，选择当前用户并以"只在用户登录时运行"方式即可。'
exit 3
