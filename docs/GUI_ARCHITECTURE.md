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

## 1.1 ResultTable 拆分

`result_table.py` 从 2,224 行降到约 1,628 行：

| 模块 | 内容 |
|---|---|
| `result_table_model.py` | 错误分类、类型化排序 key、列宽、`ResultTableModel` |
| `result_table_copy.py` | 复制、右键菜单、导出选中行 |
| `result_table.py` | 表格 UI、虚拟化、过滤、错误面板、详情 |

复制菜单中的动态文案也改为 `result.copy.*` / `result.export.*` key。

## 2. 增长预算

`python scripts/check_gui_architecture.py` 强制：

- `main_window.py` ≤ 4,500 行；
- 单个 UI 文件 ≤ 1,700 行；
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
像素 diff 作为本地/发布前可选门禁：

```powershell
python scripts/capture_english_screens.py --out _analysis_tmp/shots
python scripts/check_screenshot_baseline.py --pixel `
  --baseline docs/screenshots/english --shots _analysis_tmp/shots `
  --max-diff-ratio 0.005 --diff-dir _analysis_tmp/shot_diff
```

当前同机验证为 11/11 完全一致（ratio=0）；跨机器/字体环境可调大阈值或只做人工 review。

## 5. i18n 运行时桥接层已删除

已移除：

- `utils/ui_i18n.py` 模块本身；
- `app.py` 的 `install_ui_translator` / `install_dynamic_translator` 全局安装；
- `main_window` / `table_list` / `sql_editor` 的 `translate_widget_tree` 整树扫描；
- 状态栏/快捷键/工具箱/快照/连接类型提示的 `translate_text` 兜底。

现在英文界面完全依赖 `i18n.t(key)`；`scripts/check_gui_architecture.py`
会阻止桥接层或相关符号回流。
