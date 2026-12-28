# LightDB 4.1.2 发布说明（2026-12-25）

**类型**：beta 优化版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.1.2 是对象浏览器（Object Browser）优化版；不新增引擎/Web GUI/AI 功能。

## 亮点 1：刷新保持原状态，并重放过滤

- `ObjectTree.refresh_all()` / 单连接 reload 之前是整树重建，只恢复 DB 展开。
  现在新增 `object_tree_state.py`，按稳定路径（类型+连接+库+表+名称）保存并恢复：
  - 展开的 DB、Tables/Procedures/… 文件夹、表节点（列节点）；
  - 当前项、多选、滚动锚点、过滤文本和焦点；
  - 异步表加载晚到的节点通过 `_on_tables_ready → resume_view_state()` 继续恢复；
  - 刷新后显式重放过滤；用户已有的当前项不存在时回退到最深的仍存在祖先。
- 同步/异步加载路径都覆盖；刷新时暂停重绘/动画减少闪烁。

## 亮点 2：搜索闭环

- 过滤输入：`Enter` 打开第一张可见匹配表（触发打开数据编辑器），`Esc` 清空
  过滤并回到树；`Ctrl+Alt+F` 聚焦并全选过滤框（View 菜单 + 命令面板有
  “聚焦对象浏览器搜索”）。
- 过滤结果 badge 浮在树上（不参与工具栏最小宽度）：`匹配 N 张表` /
  `无匹配表`；i18n 支持中英文。
- 清空按钮、过滤防抖（>200 表）保留；`refresh_status_label` 文本仍保留供
  测试/无障碍读取（按钮刷新 toast 不变）。

## 亮点 3：异步健壮性

- 每次表清单加载获得递增 token 并写入文件夹节点；`_on_tables_ready` 忽略
  token 不匹配的旧结果（刷新/重载/断开后旧线程结果不会污染新树）。
- 加载失败：文件夹保留错误文本并插入“⚠ 加载失败，双击重试”行；双击重试
  该连接。空表：显示 `(无表)`。
- 保留 `TABLE_RENDER_LIMIT=500` 上限与 200+ 表过滤防抖。

## 亮点 4：工具条精简与状态持久化

- 顶部默认只留“过滤框 + ＋ + 刷新 + ⋯”；分组下拉收进 `⋯ → 按分组筛选`，
  菜单还提供“刷新当前连接 / 刷新全部连接 / 折叠全部”。
- `⋯`、＋、刷新按钮有 `accessibleName`（中英文）。
- 对象浏览器展开/当前项/选择/滚动/过滤写入 `ui_layout.json` 的
  `object_browser`（version=1）；窗口关闭保存，启动后首个连接出现时恢复，
  后续连接/异步加载继续恢复；`object_tree_state.load_persisted_view()` 对
  旧/损坏数据安全降级。
- 4.1.1 的 dock 宽度固定/浮动恢复/Reset 与 4.1.0 起始页/三分类 Ribbon 保持。

## 验证摘要

```text
v4.1.2 全量：2327 passed, 50 skipped, 1 xfailed, 0 failed
  （2378 用例，29:11；较 4.1.1 +8）
新增 tests/test_object_tree_state.py：状态保持/过滤重放/异步迟到/Enter-badge/
  stale token+重试/⋯菜单/跨会话 round-trip
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
发布校验：PASS（未签名 WARN 1）
架构门禁：OK（main_window ≤4500）
i18n 门禁：0 条硬编码 UI 中文
英文截图基线：11 张（本版无视觉基线变化）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.1.2.exe` | 63,360,535 B | `645D1BCF7079818A1F33352E66D64DEC93B92A03200303AB2D188416C555BD03` |
| `dist/release/LightDB-Studio-4.1.2-win64.zip` | 88,179,893 B | `90BB0CFACE883E814FBF14B3C6C536C41028894674B56DCF53E66A13B8975DBA` |
| `dist/release/lightdb_studio-4.1.2-py3-none-any.whl` | 1,716,871 B | `4ADC639717D84E59CCD98130B00EA346C3D65B114C285A981085B5386A941DC6` |

安装包仍为 **未签名 beta**；SHA256 以 `dist/release/SHA256SUMS` 与下载页为准。

## 已知限制与边界

- 未签名（Authenticode: NotSigned），SmartScreen 可能提示。
- 本轮只做对象浏览器；过滤增强的**列名搜索 / 仅当前连接范围**未实现（仅表名
  包含匹配）；仍未把 QTreeWidget 换成模型/视图（按建议不先重写）。
- 异步 token 是“丢弃过期结果 + 重试/空态”，不是底层 socket 级强制取消；旧
  线程仍在后台结束但不更新 UI。
- 状态持久化写入 `object_browser` 段；滚动恢复依赖锚点，锚点被异步裁剪时
  退化为数值滚动。多选仅恢复仍然存在的节点。
- 4.1.1 的完整安装/升级未通过（DSH 会话 HKCU Error 5；无残留）；
  最近成功完整安装/升级仍为 4.0.8，4.1.2 只做 `--smoke-payload`。
- 3 次连续全量（2026-12-28 补齐）：第 1 次 2327 passed/50 skipped；
  v4.1.2 tag worktree 第 2/3 次各 2326 passed/51 skipped（多 1 个
  “8898 服务不可用”环境 skip，0 failed）。详见
  [GUI_ACCEPTANCE_V4.1.2_2026-12-25](GUI_ACCEPTANCE_V4.1.2_2026-12-25.md)。
