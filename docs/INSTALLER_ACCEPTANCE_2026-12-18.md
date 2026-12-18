# v4.0.8 正式安装包桌面验收（2026-12-18）

正常交互式 Windows PowerShell 会话执行：

```powershell
Set-Location D:\lightdb_project

python scripts\build_installer.py --version 4.0.8 `
  --source D:\lightdb_project\dist\studio\LightDB-Studio `
  --out D:\lightdb_project\dist\installer `
  --smoke `
  --upgrade-from D:\lightdb_project\dist\installer\LightDB-Studio-Setup-4.0.7.exe `
  --json D:\lightdb_project\_analysis_tmp\installer_upgrade_407_to_408.json
```

结果：全部 PASS。

```text
[smoke] upgrade_from_install   PASS 旧版安装退出码 0
[smoke] silent_install         PASS 退出码 0
[smoke] installed_exe          PASS
[smoke] uninstaller            PASS
[smoke] start_menu_shortcut    PASS
[smoke] uninstall_registry     PASS 找到 1 条卸载项
[smoke] upgrade_version        PASS DisplayVersion=4.0.8 (期望 4.0.8)
[smoke] exe_smoke              PASS --smoke 退出码 0
[smoke] silent_uninstall       PASS 退出码 0
[smoke] cleanup_install_dir    PASS 主程序已删除
[smoke] cleanup_registry       PASS 卸载项已清理
[build-installer] 冒烟: ok
```

- 报告：`_analysis_tmp/installer_upgrade_407_to_408.json`，`status=ok`；
- 安装包：`LightDB-Studio-Setup-4.0.8.exe`，SHA256：
  `F938A3F090FB6B77A352CCB7833514F68544DD2198ACBE9F7C7DA461A672014E`；
- 验收后开始菜单目录与 HKCU Uninstall 项均已清理；
- 覆盖升级：4.0.7 → 4.0.8，`DisplayVersion=4.0.8`。

4.0.8 仍是**未签名 beta**；Authenticode 无证书，不在本次验收范围。
4.0.7 的安装/升级验收见
[INSTALLER_ACCEPTANCE_2026-12-17](INSTALLER_ACCEPTANCE_2026-12-17.md)。
