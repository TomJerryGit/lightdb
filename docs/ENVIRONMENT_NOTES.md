# 运行环境记录

## 本机验证组合

| 组件 | 版本 |
|---|---|
| Python | 3.11.9 |
| PySide6 | 6.6.0 |
| shiboken6 | 6.6.0 |
| NumPy | 2.4.6 |

## GUI 启动

```powershell
cd D:\lightdb_project
python -m lightdb_studio.app
```

已验证：进程保持运行，主窗口标题为 `LightDB Studio v4.0.1`。

无显示环境或自动化测试使用：

```text
QT_QPA_PLATFORM=offscreen
```

## 已知非致命告警

启动/导入 Qt 时会打印：

```text
A module that was compiled using NumPy 1.x cannot be run in NumPy 2.4.6 ...
```

这是某个扩展的 NumPy ABI 告警；当前实测不阻止 QApplication 和 GUI
启动。不要把它误报成启动失败，也不要在未复现的情况下声称已完全修复。
后续若升级 PySide6/相关扩展，应复跑：

```powershell
python -c "from PySide6.QtWidgets import QApplication; a=QApplication([]); print(a.platformName())"
python -m lightdb_studio.app
```

## 边界

- 容量长跑需要独立大磁盘；当前环境未执行 10M 行 / 20GB。
- 2026-12-11：100k/150k/200k × 2KB 完成（200k RSS 336MB），
  1M 尝试在约 198.5k 行中止；结果与边界见
  [CAPACITY_CALIBRATION_2026-12-11](CAPACITY_CALIBRATION_2026-12-11.md)。
- 代码签名需要证书；当前安装包未签名。
