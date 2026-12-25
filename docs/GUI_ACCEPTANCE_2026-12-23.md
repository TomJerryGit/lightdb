# GUI 验收记录（2026-12-23，v4.0.12）

本轮是 **v4.0.12** 的真实 Windows 桌面验收（非 offscreen）。使用构建产物
`dist/studio/LightDB-Studio/LightDB-Studio.exe`（4.0.12，PyInstaller onedir），
在正常桌面会话中连接本地 Demo 服务（`127.0.0.1:8898`，数据目录
`data_demo`，仅本机、显式允许空口令）。

## 真实桌面步骤与结果

| # | 操作 | 观察结果 | 证据 |
|---|---|---|---|
| 1 | 启动 4.0.12 exe | 标题 `LightDB Studio v4.0.12 - 本地 Demo`；已自动连接；对象浏览器列出 `本地 Demo` / `default` / `information_schema` | [English main](screenshots/gui_acceptance/v4.0.12_english_main.png) |
| 2 | 表页 | 显示 3 张表：`demo_customers` 20 行、`demo_orders` 60 行、`demo_products` 10 行 | 同上 |
| 3 | 执行 `SELECT * FROM demo_customers ORDER BY id` | 状态栏 `完成 (384.7 ms) · 20 行`；结果区 `返回 20 行`；结果表显示列与数据 | [中文查询结果](screenshots/gui_acceptance/v4.0.12_navicat_query_result.png) |
| 4 | 设置 `max_result_rows=100` 后执行 400 行 CROSS JOIN 查询 | 状态栏 `Done (219.6 ms) · 100 rows; result truncated: 100 rows / limit 100 (click Load More)`；结果区出现 `Load More` 按钮 | [English load more](screenshots/gui_acceptance/v4.0.12_english_loadmore.png) |
| 5 | 点击 `Load More` | 状态栏 `Loaded 200 rows (more available; click Load More)`；行计数变为 200 | 同上 |
| 6 | View → Theme → 深色 (Dark) | 状态栏 `主题已切换: dark`；主窗/设置/表设计/快照/连接对话框均为暗色 | [设置 dark](screenshots/gui_acceptance/v4.0.12_settings_dark.png) |
| 7 | 英文界面（`language=en_US`） | 菜单、Ribbon、对象浏览器、设置/表设计/快照/连接对话框均为英文；验收中发现并修复 Query Ribbon 的 “New Query / Execute” 硬编码 | [English main](screenshots/gui_acceptance/v4.0.12_english_main.png)、[English load more](screenshots/gui_acceptance/v4.0.12_english_loadmore.png) |
| 8 | Tables → New Table | 打开 `New Table - Table Designer`；`Column / Type / Length / PK / Not Null / Unique / Auto Increment / Default` 表头完整可读 | [Table Designer](screenshots/gui_acceptance/v4.0.12_table_designer.png) |
| 9 | Tables → Backup / Snapshot | 打开 `Snapshot / Clone`；快照列表可读；`Created` 表头完整；调度说明为 “Scheduled snapshots are checked by the main window every 60 seconds; they do not run after the main window closes.” | [Snapshot](screenshots/gui_acceptance/v4.0.12_snapshot.png) |
| 10 | Connect → New Connection… | 打开 `Connect to LightDB`；数据库类型默认 `LightDB (local)`；Host `127.0.0.1`、Port `8898`、User `root`、Password/Show 等字段英文；未保存，Esc 关闭 | [Connection](screenshots/gui_acceptance/v4.0.12_connection_dialog.png) |
| 11 | 关闭主窗口 | 窗口关闭，无阻塞提示；`getWindows()` 为空 | — |

### 验收中发现并修复

- **Query Ribbon 英文残留**：`new_query` / `execute` 的按钮 `clean_label` 被硬编码
  为“新建查询 / 执行”，英文启动时仍显示中文。改为 i18n 文本；并在
  `_retranslate_ui()` 中同步刷新 Ribbon `QToolButton` 的文本/提示/accessibleName
  （语言热切换时也能更新）。新增回归测试。
- 真实桌面验收确认了 G2 的三项可见修复：Query Builder 标题不再误写 `AND`；
  表设计器 `Auto Increment` 完整；快照调度说明与 `Created` 列正常。

## 自动化与打包结果

```text
G1 修复后整文件：6/6 通过（11 passed）
G1 后全量连续 3 次：2299 passed, 45 skipped, 1 xfailed
G2 定向：64 passed
G2 后全量：2307 passed, 45 skipped, 1 xfailed
G3 后全量（workspace-write 沙箱）：2303 passed, 50 skipped, 1 xfailed,
  0 failed；额外 5 个 skip 来自 `test_v4_batch2.py` 的多进程原语（沙箱禁用），
  放宽权限的 G2 全量为 2307 passed, 45 skipped
安装载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke 全部 PASS
发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2 -> PASS（未签名）
check_gui_architecture：OK（main_window 4228 / 4500）
check_ui_i18n：0 条硬编码 UI 中文
```

## 验收环境与限制

- 真实桌面会话为 Windows 桌面（非 offscreen）；CUA 的窗口截图接口对该 Qt
  大窗口持续报 `WINDOW_CHANGED`，因此最终截图使用 `PIL.ImageGrab.grab(window=HWND)`
  仅抓取 Studio 窗口区域；UIA 文本用于逐项确认控件和结果。
- **设置写入限制**：本次由 CUA 启动的进程对 `%USERPROFILE%\.lightdb_studio`
  写入被环境拒绝（`Settings` 页能显示/选择值，但无法落盘）。验收前已备份
  `settings.json / connections.json / history.json / ui_layout.json`，临时改为
  en_US / dark / page_size=50 / max_result_rows=100 后重启验证，结束后原样还原。
  因此“设置保存”UI 链路本身未在此环境完成验证；这是环境写入限制，未计为产品
  回归。
- 4.0.12 只重做了安装**载荷冒烟**（silent_install/installed_exe/exe_smoke PASS），
  未重新跑完整安装/升级向导；完整安装/升级验收的最近通过记录仍是 4.0.8。
- 未覆盖：真实远程网络连接、导入/导出大文件、实际备份/恢复/清理、插件、
  Web GUI、多显示器/缩放的手工走查。
- 非阻塞观察：英文 200 行截断提示在结果信息栏宽度不足时会被截断（状态栏完整），
  不影响功能；最终发布说明可保留为已知小问题。

## 与上一轮验收的差异

- 上一轮 `GUI_ACCEPTANCE_2026-12-10` 明确未覆盖真实鼠标逐项点击、完整生命周期；
  本轮使用真实 exe、真实本地服务、真实 UIA 点击/菜单/按钮、重启与关闭。
- 上一轮英文基线的对话框是浅色；本轮已改为同主题暗色并重拍（见 G2）。
