# 正式安装包桌面验收记录（2026-12-17）

## 环境

- Windows 10 x64
- 正常交互式 Windows PowerShell 会话（非 DSH 沙箱）
- 安装包：`dist/installer/LightDB-Studio-Setup-4.0.7.exe`
- 安装包 SHA256：`903211b46b435628f554a03eb8c73bcdc2b54683370c65a134c9e05589460c7a`
- 命令：

```powershell
Set-Location D:\lightdb_project

python scripts\build_installer.py --version 4.0.7 `
  --source D:\lightdb_project\dist\studio\LightDB-Studio `
  --out D:\lightdb_project\dist\installer `
  --smoke `
  --json D:\lightdb_project\_analysis_tmp\installer_smoke_407.json
```

## 结果：通过

```text
[smoke] silent_install         PASS 退出码 0
[smoke] installed_exe          PASS
[smoke] uninstaller            PASS
[smoke] start_menu_shortcut    PASS
[smoke] uninstall_registry     PASS 找到 1 条卸载项
[smoke] exe_smoke              PASS --smoke 退出码 0
[smoke] silent_uninstall       PASS 退出码 0
[smoke] cleanup_install_dir    PASS 主程序已删除
[smoke] cleanup_registry       PASS 卸载项已清理
[build-installer] 冒烟: ok
```

JSON 报告状态 `smoke.status=ok`、`exit_code=0`；验收结束后开始菜单目录
和 HKCU Uninstall 项均已清理。

## 覆盖升级：通过（4.0.1 → 4.0.7）

同一正常桌面会话执行：

```powershell
python scripts\build_installer.py --version 4.0.7 `
  --source D:\lightdb_project\dist\studio\LightDB-Studio `
  --out D:\lightdb_project\dist\installer `
  --smoke `
  --upgrade-from D:\lightdb_project\dist\installer\LightDB-Studio-Setup-4.0.1.exe `
  --json D:\lightdb_project\_analysis_tmp\installer_upgrade_401_to_407.json
```

结果：

```text
[smoke] upgrade_from_install   PASS 旧版安装退出码 0
[smoke] silent_install         PASS 退出码 0
[smoke] installed_exe          PASS
[smoke] uninstaller            PASS
[smoke] start_menu_shortcut    PASS
[smoke] uninstall_registry     PASS 找到 1 条卸载项
[smoke] upgrade_version        PASS DisplayVersion=4.0.7 (期望 4.0.7)
[smoke] exe_smoke              PASS --smoke 退出码 0
[smoke] silent_uninstall       PASS 退出码 0
[smoke] cleanup_install_dir    PASS 主程序已删除
[smoke] cleanup_registry       PASS 卸载项已清理
[build-installer] 冒烟: ok
```

## 覆盖范围

- 静默安装到自定义目录；
- 主程序与卸载器存在；
- 开始菜单快捷方式创建；
- HKCU 卸载注册表项创建；
- 4.0.1 覆盖升级到 4.0.7，`DisplayVersion=4.0.7`；
- 安装后程序 `--smoke` 启动；
- 静默卸载；
- 安装目录与卸载注册表项清理。

## 代码签名：无证书，按未签名 beta 验收

本项目没有代码签名证书，也无签名资源可提供。验收范围因此明确为：
安装、升级、启动、卸载与清理；**不包含 Authenticode 签名**。

4.0.7 安装包与可执行文件保持 **未签名（NotSigned）**：
`verify_release.py` 如实报告未签名，SmartScreen 可能告警；发布说明提供
SHA256 供下载后校验，不宣称“已签名”。

## 备注

DSH 沙箱会话内安装器无法访问 `%TEMP%`、开始菜单与 HKCU；同一 4.0.1
旧安装包也失败。正式验收必须在正常桌面会话执行。smoke 脚本默认工作目录
已改为仓库 `_analysis_tmp`，失败时保留 `install.log`。
