# GUI 架构与增长护栏（P1）

## 1. MainWindow 拆分

`main_window.py` 从 5,017 行降到约 4,208 行，按关注点拆出：

| 模块 | 内容 |
|---|---|
| `main_window_menu.py` | 菜单栏、Ribbon、菜单图标（~732 行） |
| `main_window_status.py` | 状态栏、光标信息、toast、窗口标题（~105 行） |
| `main_window.py` | 启动、标签页、对象树、查询执行、业务编排 |

`MainWindow` 通过 mixin 组合，行为不变；后续可继续把“查询执行”“连接管理”
等步骤移成 controller，但每次都应先加回归护栏。

## 2. 增长预算

`python scripts/check_gui_architecture.py` 强制：

- `main_window.py` ≤ 4,500 行；
- 单个 UI 文件 ≤ 2,300 行；
- `_build_menu` / `_build_toolbar` / `_build_statusbar` 不得回流 MainWindow；
- 禁止静态 UI 再使用 `translate_widget_tree` 整树扫描；
- `app.py` 不得重新安装全局翻译器。

CI 已接入该步骤。

## 3. 统一状态组件

`lightdb_studio/ui/state_views.py` 提供：

- `EmptyStateLabel`
- `LoadingStateLabel`
- `ErrorStateLabel`
- `set_controls_enabled`

新面板优先复用；对象树空态已迁移。组件只负责显示语义，不持有业务逻辑。

## 4. 截图基线

- 脚本：`scripts/capture_english_screens.py`
- 断言：`scripts/check_screenshot_baseline.py`
- 清单：`docs/screenshots/english/manifest.json`
- 人工检查：`docs/screenshots/english/REVIEW.md`

CI 校验 11 张 PNG 的尺寸/SHA256，防止“改了图没更新清单”；
像素 diff 暂不做，因为 offscreen 渲染会随 Qt/字体版本变化。

## 5. i18n 运行时桥接层的边界

已移除：

- `app.py` 的 `install_ui_translator` / `install_dynamic_translator` 全局安装；
- `main_window` / `table_list` / `sql_editor` 里的 `translate_widget_tree` 整树扫描。

仍保留（最后收口项）：

- `main_window_status.py` 的 `translate_text`：动态状态/错误句子兜底；
- `settings_dialog.py` 的 `translate_text`：快捷键标签兜底。

下一步应把这些动态句子也改成 `i18n.t` 模板，然后删除 `utils/ui_i18n.py`。
