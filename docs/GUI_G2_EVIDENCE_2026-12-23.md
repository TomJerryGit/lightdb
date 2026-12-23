# GUI G2 证据：英文基线同主题 + 布局/文案清理（2026-12-23）

范围：G2。未进入 G3（真实桌面验收/发布），未进入 v4.1.0 工作区改造，
未发布新版本。

## 1. 截图采集修复

`scripts/capture_english_screens.py`：

- 新增 `--theme`（默认 `dark`），在创建对话框**之前**调用
  `apply_theme(app, theme)`；
- 所有 11 张截图使用同一主题会话；
- 主窗按现有基线尺寸 `1148×760`，并确保工具栏已构建；
- 采集期间使用临时 HOME / USERPROFILE 和空 SnapshotManager，
  AI 为未配置、快照列表为空，避免真实用户数据进入基线；
- 重拍 `docs/screenshots/english` 全部 11 张并更新 manifest；
- `README.md` / `REVIEW.md` 补充同主题与隔离说明。

验证：

- `check_screenshot_baseline.py --update`：11 张；
- `check_screenshot_baseline.py`：OK；
- 再次采集到 `_analysis_tmp/g2_verify` 后逐像素 diff：
  **11/11 ratio=0.0000%**；
- light 主题临时采集成功（未替换官方 dark 基线）；
- `gui_screenshot.py --theme dark --scale 1.25 --width 1366 --height 768`
  产出 1394×750 主窗，右栏六个 Tab 均可见（无溢出截断）；
- 新增 `test_english_baselines_are_dark_themed` 与
  `test_connection_baseline_label_column_is_dark` 保护。

## 2. G0-2 结论的补正（重要）

G0-2 只抽查了对话框四角，结论“产品主题一致、无需改 QSS”**不完整**。
真正在主题会话中采集全部对话框后，发现两处实际主题/布局缺口：

1. **连接对话框 QLabel 白色底条**：`QScrollArea` 内容/视口默认
   `autoFillBackground=True`，露出浅色 Window；由
   `lightdb_studio/ui/ui_fit.py::make_scrollable()` 修复（`setWidget` 后
   关闭 scroll / viewport / content 的 autoFill）。
2. **右栏 Tab 滚动按钮白块**：`QTabBar QToolButton` 未被主题覆盖；
   在 `theme.py` 增加主题 token 化 QSS 规则。

因此最终 G2 结论：

- “暗色主窗 + 浅色对话框”确实主要是**截图脚本未 apply_theme**；
- 但完整主题采集后又暴露了 **scroll-area 标签底条** 与 **Tab 滚动按钮**
  两处真实主题缺口，已在本轮修复；
- 不存在需要为“对话框背景发白”而整体重写主题的情况。

## 3. 布局/文案修复

| 项 | 改动 |
|---|---|
| 右栏工具页溢出 | `right_tabs` 启用滚动按钮、禁止 tab 挤压、禁止省略；截图显示完整标签 + 暗色箭头 |
| 表设计器表头 | `Not Null` 82 / `Unique` 72 / `Auto Increment` 132；全英文表头完整可读 |
| Query Builder | 分组标题改为 `WHERE conditions` / `WHERE 条件`；`(无)` 改走 i18n，英文为 `(None)`；保留 `AND/OR` 列 |
| 快照 | 去掉 `(no background thread)`；新增提示“主窗口每 60 秒检查；关闭主窗口后不运行”；压缩列表列宽，`Created` 不再截断 |
| AI SQL | 无 schema 时明确说明“生成只依据需求描述，不含库表上下文”，黄字提示，不再显示“仍可生成”；英文示例标题/说明/警告全部本地化 |
| 截图数据隔离 | 快照不再显示真实本机记录；AI 不再显示真实“AI configured”状态 |

## 4. 新增/更新测试

- `tests/test_gui_g2_polish.py`（5 项）：Query Builder 标题与 `(None)`、
  AI 示例无中文、表设计器 Auto Increment 宽度、快照提示/列宽、
  `make_scrollable` 不绘制不透明底。
- `tests/test_screenshot_baseline.py`：暗色基线、连接标签列无白条。
- `tests/test_studio_startup_lazy.py`：右栏 Tab 溢出控制。
- 既有英文视觉测试、AI SQL 测试、连接对话框布局、fit、G1 async 测试。

验证结果（本轮）：

```text
64 passed  （G2 相关 8 个测试文件/定向集合）
check_gui_architecture: OK（main_window 4228 / 4500）
check_ui_i18n: OK（0 硬编码）
check_claims: OK
check_screenshot_baseline: OK（11）
pixel diff re-capture: 11/11 ratio 0.0000%
```

### G2 后全量回归

```text
2307 passed, 45 skipped, 1 xfailed  （1 warning；0 failed）
```

较 G1 的 2299 增加 8 个测试（G2 Polish 5、右栏 Tab 1、截图基线与
连接标签底 2）。G1 的三个全量通过记录仍在
[GUI_G1_EVIDENCE_2026-12-23](GUI_G1_EVIDENCE_2026-12-23.md)。

## 5. 环境备注

写入 `docs/screenshots/english` 时受限 PowerShell 被沙箱拦截。按环境技能
诊断后（`_analysis_tmp/acl-recovery`，未跟踪）补全了 `docs` 及子目录的
当前用户写所有者权限，仍无法在受限会话创建文件；最终通过一次经批准的
完全权限操作写入 11 张 PNG 与 manifest。文件内容与所有者未改，回滚命令
在 ACL 报告中。

## 6. Go / No-Go

- **G2：PASS**（功能与视觉范围）。
- 全量回归（G2 后）见随后记录；通过后下一阶段是 G3：
  Windows 真实桌面 GUI 验收 + v4.0.12 发布。
- v4.1.0 工作区改造仍不开始。
