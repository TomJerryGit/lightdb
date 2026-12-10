# GUI 验收记录（2026-12-10）

## 截图

- 原生 Windows Qt 主窗口：[main_window_native.png](screenshots/gui_acceptance/main_window_native.png)
  （1115×760，navicat 主题，中文界面）；
- English 主窗口：[main_window_english.png](screenshots/gui_acceptance/main_window_english.png)；
- English 连接：[connection_english.png](screenshots/gui_acceptance/connection_english.png)；
- English 快照及其余 8 个关键对话框：`_analysis_tmp/gui_shots/`（未纳入仓库）。

重新生成：

```powershell
python scripts\gui_screenshot.py --out <png>
python scripts\capture_english_screens.py --out <dir>
```

## 人工检查结论

- 原生主窗口可绘制，菜单、Ribbon、对象树、查询区、工具面板布局正常；
- English 主窗口菜单/按钮/空态均为英文；
- 快照表中“本地 Demo”是用户连接数据，不是未翻译 UI；
- 连接对话框字段标签英文，密码输入/SSL/按钮正常。

## 自动化覆盖

- 11 个关键界面的 English 截图可重复生成；
- 15 个焦点/Tab 链测试；
- 点击级 QMessageBox 捕获：对象树删除/清空/删存储过程、快照清理、
  表设计空表单校验。

## 未覆盖

- 真实鼠标逐项点击与拖拽；
- 真实业务连接下的导入/备份/恢复完整链路；
- 关闭/重开、单实例、残留进程的完整生命周期。
