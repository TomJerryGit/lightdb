# LightDB Studio GUI 优化路线图（2026-12-23）

基线：v4.0.11；GUI 代码约 69 个模块 / 1.27MB，约 50 个对话框类；
GUI/Web GUI 相关测试可收集约 692 项；最后一次完整 GUI 验收为
2026-12-10，UI 最后改动约 2026-12-11。

> 原则：**不新增面板，先收敛默认工作区；不换技术栈，不做大爆炸重写。**
> 主流程固定为：**连接 → 浏览对象 → 写 SQL → 看结果 → 编辑/导出**。

## 1. 目标与边界

### 目标

1. 默认主窗从“功能控制台”变成清晰的主任务工作区。
2. 主题、字体、间距、对话框与文案表现一致。
3. GUI 异步测试、真实桌面验收与截图基线可重复。
4. 新用户的第一次成功查询和日常 SQL 工作流明显更短。
5. 高级能力保留，但不再和最高频任务竞争注意力。

### 本期不做

- 不更换 Qt / PySide6；
- 不重写全部 69 个 UI 模块；
- 不追求 Web 与 Desktop 全功能对齐；
- 不新增 AI/BI/运维大功能；先把已有能力收好；
- 不为了视觉验收删除可访问性/安全确认。

## 2. 工作流

| 工作流 | 内容 | 首版目标 |
|---|---|---|
| A 稳定性 | GUI 异步时序 flake、完整桌面验收 | 全量连续 3 次无 GUI 失败 |
| B 视觉一致性 | 主题、裁切、字体/间距、对话框 | 明暗主题 100% 一致 |
| C 信息架构 | 默认工作区、导航、入口、渐进披露 | 主路径 ≤3 步 |
| D 可用性/可访问性 | 键盘、焦点、对比度、缩放 | 主流程可纯键盘完成 |
| E 交付 | 截图基线、安装/升级、发布说明 | 每版都有真实桌面证据 |

## 3. 版本切分

### v4.0.12：P0「稳定 + 视觉清理」（预计 2–3 工程日）

先不改变用户熟悉的整体结构，只消除风险与明显瑕疵。

**A1 修复 GUI 异步测试 flake**

- 复现 `test_truncation_and_load_more`、
  `test_truncated_result_keeps_p0_sort_and_filter`；
- 用 Qt 信号/事件循环确定性等待替换不稳定等待；
- 不以简单增大 sleep/timeout 作为修复；
- 全量连续 3 次，GUI 相关失败数必须为 0；
- 记录单用例 vs 整文件用时的差异。

验收：全量 3/3 通过；新证据写入测试日志。

**B1 主题一致性**

- 确认并修复主窗（暗/亮）与连接、表设计、快照、设置等对话框的
  主题不一致；
- 主题 QSS 覆盖 QDialog 后，重拍明/暗基线；
- 截图 manifest/尺寸/SHA256 同步。

验收：同一主题会话中所有关键对话框色调、控件、文字对比一致。

**B2 布局与裁切**

- 右侧工具面板 Tab 溢出/“目录”被裁切：增加横向滚动或溢出菜单；
- 表设计器列头 `o Increm` 截断；
- Query Builder `WHERE conditions (AND)` 与 `AND/OR` 列语义统一；
- 快照 `(no background thread)` 等开发语改为用户语言，明确
  “手动/计划”能力边界；
- AI SQL 在无 schema 时明确提示，避免“仍然允许生成”的误解；
- 默认字体层级/行高/间距做一轮微调，不改变主题体系。

验收：1148×760、1366×768（125% 缩放）无裁切；截图复核通过。

**E1 刷新 GUI 验收**

- 用 v4.0.12 做一次真实桌面完整验收（连接/查询/结果/表设计/快照/
  主题切换/英文界面）；
- 记录与 2026-12-10 验收的差异；
- 载荷冒烟不能替代这次验收。

**v4.0.12 不做什么**：不改默认 Ribbon 顺序、不隐藏功能、不动主窗口
布局；避免把稳定性修复和信息架构变更混在一个版本。

### v4.1.0：P1「默认工作区收敛」（预计 4–6 工程日）

这是真正的产品化版本，建议单独发布。

**C1 起始页/任务入口**

- 断开连接时，不再只是大块空面板 + “未连接”文字；
- 增加「最近连接 / 最近查询 / 打开表 / 新建查询」入口；
- 首次启动可保留 first-run wizard，但主窗要有最短成功路径。

**C2 默认布局**

- 右工具面板默认折叠（历史/片段/AI/Agent/协作/目录收进“更多/工具”）；
- 对象浏览器与查询区保持主轴，中央查询编辑器至少获得更大的
  默认高度；
- 提供「简单 / 高级」布局或「SQL 开发 / 数据浏览 / 运维」模式；
- 保留停靠/恢复，用户手动展开后记住布局。

**C3 导航减法**

- 顶部 10 个 Ribbon 入口分主次：高频（连接/表/查询）保留；
  低频（用户/报表/备份/计划/模型/工具）收进 More 或命令面板；
- 消除重复入口（Ribbon 连接页、顶部“新建连接”等只保留一个
  主入口）；
- 命令面板继续承接低频命令，并补“最近使用”。

**C4 渐进披露**

- AI / Agent / 协作 / 数据地图 / 日程等放入「高级 / 实验室」；
- 带风险或非常驻能力要在入口处准确说明（如无后台线程的调度）；
- 无上下文（无连接/schema）的 AI 入口先引导选择上下文，而不是
  直接生成。

**验收指标**

- 从已有连接到看到第一条结果 ≤3 个动作（如：双击连接 → 新查询 →
  Ctrl+Enter）；
- 新用户从首次启动到第一条结果 ≤60 秒；
- 默认首屏仅保留一个主任务路径；高级功能可从“更多/命令面板”
  在 ≤2 次动作内到达；
- 默认窗口 1366×768 下查询编辑器高度不小于 300px（或可一键展开）。

### v4.1.x：P2「可用性与可访问性收口」（预计 1–2 工程日）

- 只用键盘走通 连接→查询→结果→导出；
- 焦点环、Tab 顺序、Enter/Esc、快捷键提示一致；
- 暗/亮主题文本对比度 AA 检查（次级文字、禁用态、Toast）；
- 100%/125%/150% 缩放与多显示器布局；
- 对话框首焦点、accessibleName、无鼠标完成危险操作确认；
- 评估屏幕阅读器实测（至少覆盖连接和主查询流程）。

### 后续（v4.2+，不阻塞以上）

- Web GUI 逐步补齐查询/表格/结果之外的常用能力；
- 快捷键自定义、更多结果导出格式；
- 正式桌面安装/升级全链路自动化；
- 继续修复 GUI 测试，清理旧截图/旧文档口径。

## 4. 验收门禁（每阶段统一）

| 门禁 | 要求 |
|---|---|
| 全量测试 | 连续 3 次无 GUI 失败；其他既有失败须单独解释 |
| 真实桌面 | 至少一次 Windows 正常桌面完整流程（不只 offscreen） |
| 主题 | 明/暗 × 主窗/关键对话框均有一致的截图与对比度检查 |
| 布局 | 1148×760、1366×768 125%、1920×1080 150% 无裁切 |
| 可访问性 | 主流程键盘走通；焦点可见；accessibleName 覆盖新增控件 |
| 截图基线 | 旧图按 theme/版本更新，manifest/SHA 同步 |
| 架构 | `check_gui_architecture.py` 通过；不突破文件预算 |
| i18n | 0 硬编码 UI 中文；中英切换主流程一致 |
| 发布 | 载荷冒烟 + 真实桌面验收 + docs/claims 通过；未签名要明示 |

## 5. 风险与边界

- **主窗口预算紧**：`main_window.py` 4,202 / 4,500 行。做起始页/布局前，
  先抽出独立 `workspace_home`/controller，不把新逻辑塞回 MainWindow。
- **截图基线会变动**：主题和布局改动后必须统一重拍，不能边改边修补；
  验收前不宣称像素一致。
- **测试 flake 不能靠 sleep 掩盖**：否则全量仍会随机失败，发布不可信。
- **默认布局变更影响老用户**：提供重置布局/恢复上次布局，并保留
  “高级模式”。
- **功能蔓延**：本路线图期间不增加新的大面板/新 AI 能力；新需求进
  v4.2 候选池，先完成 P0/P1。
- **验证边界**：offscreen、截图、单用例通过都不等于真实桌面验收；
  最后发布必须由实际会话证据闭环。

## 6. 最小启动方案

如果资源有限，只做：

1. 用 0.5–1 天定位并修掉两个 GUI 异步 flake；
2. 用 1–2 天做主题/裁切/文案 P0 清理；
3. 出 v4.0.12 并做一次真实桌面验收；
4. v4.1.0 的默认工作区改造作为下一阶段，不强行塞进补丁版。

**先做稳定性和一致性，再做信息架构重排；每一步都要有真实桌面证据。**

## 7. 具体执行安排

工期按单人工程日估算，不含 CI/等待；每个任务都要求“代码 + 自动测试 +
真实桌面/截图证据”。默认按 v4.0.12 → v4.1.0 两个版本推进。

### 阶段 0（0.5–1 天）：基线与根因

| ID | 任务 | 主要触点 | 交付 / 通过条件 |
|---|---|---|---|
| G0-1 | 复现两个 GUI 异步 flake，记录最小失败序列 | `tests/test_studio_async_query.py`、相关等待 helper | 连续运行结果；区分测试时序/产品竞态；不先改断言 |
| G0-2 | 主题基线：暗/亮主题下实际打开主窗 + 6 个关键对话框 | `theme.py`、`app.py`、连接/表设计/快照/设置/Query Builder/AI SQL | 同会话截图；确认“暗主窗+浅对话框”是产品问题还是截图/采集混用 |
| G0-3 | 建立当前版本 GUI 验收矩阵和截图清单 | `docs/screenshots/`、`scripts/gui_screenshot.py`、`scripts/capture_english_screens.py` | 1148×760、1366×768/125%、1920×1080/150% 的基线记录 |

**Go/No-Go**：G0-1 找不到可复现的根因，就先不重写 GUI 测试；G0-2 确认主题
不一致后才改 QSS，避免“为了截图”掩盖真实主题问题。

### v4.0.12「稳定 + 视觉清理」：约 3 天

#### 第 1 天：GUI 异步测试 + 主题根因

1. **G1-1（0.5–1 天）GUI 测试时序修复**
   - 目标文件：`tests/test_studio_async_query.py`；
   - 用 Qt 事件循环（`QSignalSpy`/`QEventLoop`/显式等待信号）替代
     固定 `sleep` 和宽泛 `wait_until`；等待“查询完成信号”而不是轮询状态；
   - 每个失败用例保留单用例可运行，并增加整文件运行覆盖；
   - 交付：目标文件连续 5 次通过；记录每次失败的最小复现。
2. **G1-2（0.25–0.5 天）主题审计**
   - 同一 `LIGHTDB_STUDIO_THEME=dark` 会话下，依次打开
     连接、表设计、快照、设置、Query Builder、AI SQL；
   - 逐张截图对比主窗和对话框背景/文字/按钮；
   - 确认顶层 `QDialog` 是否继承 `theme.py` QSS；记录需要修复的
     控件/对话框清单。

**第 1 天验收**：`tests/test_studio_async_query.py` 连续 5 次通过（或
根因已隔离为环境问题）；主题基线结论落盘。

#### 第 2 天：主题 + 布局/文案清理

1. **G2-1（0.5 天）主题一致性**
   - 修复对话框主题/控件状态；补“切换主题后新开对话框”测试；
   - 关键对话框：`connection_dialog`、`table_designer`、`snapshot_dialog`、
     `settings_dialog`、`query_builder`、`ai_sql_dialog`。
2. **G2-2（0.5–1 天）布局与文案**
   - 右侧工具面板 Tab 溢出/“目录”被裁切 → 横向滚动或溢出菜单；
   - 表设计器 `o Increm` 列头 → 调整列宽/缩写；
   - Query Builder 的 `(AND)` 与 `AND/OR` 列统一；
   - 快照 `(no background thread)` 改为用户可理解的“仅手动保留策略”
     或明确标注后台能力边界；
   - AI SQL 无 schema 时，先提示/要求选择上下文，不显示“仍允许生成”
     的误导状态。
3. **G2-3（0.25 天）截图基线**
   - 统一重拍明/暗主题和英文基线；
   - 更新 `docs/screenshots/english/manifest.json`、SHA256/尺寸记录；
   - 禁止同一版本混用旧主题截图。

**第 2 天验收**：暗/亮下主窗 + 6 个对话框一致；1148×760 与
1366×768/125% 无可见裁切；截图基线校验通过。

#### 第 3 天：验收 + v4.0.12 发布

1. **G3-1（0.5 天）全量回归**
   - GUI 相关文件连续 3 次全量（至少 1 次完整 `pytest tests`）；
   - GUI 异步失败数必须为 0；其他失败逐条登记，不带病发布。
2. **G3-2（0.5 天）真实桌面验收**
   - Windows 正常桌面会话（非 offscreen）走：
     新建/编辑连接 → 打开对象 → 执行查询 → 截断/加载更多 → 主题切换 →
     英文界面 → 表设计 → 快照；
   - 记录截图和结果，输出 `docs/GUI_ACCEPTANCE_<date>.md`；
   - 载荷冒烟只作为补充，不替代此项。
3. **G3-3（0.25 天）发布**
   - 版本号、CHANGELOG、release notes、安装包/zip/wheel、manifest/verify；
   - 发布后更新 GUI 截图基线/验收文档。

**v4.0.12 硬门禁**：全量连续 3 次无 GUI 失败；真实桌面主流程 PASS；
主题一致性 PASS；架构/i18n/截图门禁 PASS。**未通过就不启动 v4.1.0。**

### v4.1.0「默认工作区收敛」：约 5–7 天

#### 第 4 天：架构准备 + 起始页/最近记录

1. **G4-1（0.5 天）先抽模块再加 UI**
   - 新增 `lightdb_studio/ui/workspace_home.py`（主窗起始页）、
     `workspace_layout.py`（模式/默认布局/布局迁移）；
   - 从 `main_window.py` 抽离辅助逻辑，保持其 ≤4,500 行架构预算；
   - 先加 `check_gui_architecture.py` 覆盖新模块。
2. **G4-2（0.5–1 天）起始页**
   - 内容：最近连接、最近查询、打开表、新建查询；
   - 仅在无连接/无打开标签页时展示；连接后主界面仍是查询工作区；
   - 空状态有引导文案，不出现“三块空白面板”。

#### 第 5 天：默认布局 + 导航减法

1. **G5-1（0.5–1 天）右工具面板默认折叠**
   - 历史/片段保留为低频入口；AI/Agent/协作/目录进“更多/高级”；
   - 用户手动展开后记住状态；默认首屏中央编辑区可用高度显著增加；
   - 提供“恢复默认布局”。
2. **G5-2（0.5–1 天）Ribbon/菜单收敛**
   - 默认首屏保留高频主路径：连接、表、查询；
   - 用户、视图、报表、备份、计划、模型、工具收进 More/命令面板；
   - 去掉重复的“新建连接”入口，只保留一个主入口；
   - 命令面板保留全部命令（不删功能，只降入口权重）。

#### 第 6 天：渐进披露 + 高级能力

1. **G6-1（0.5–1 天）AI/Agent/协作/调度重排**
   - 高级功能统一进入“高级 / 实验室”区域；
   - AI 无上下文时先引导选择连接/schema；错误/缺上下文显式提示；
   - 快照调度文案与真实能力一致（无后台线程就明确说明手动/保留规则）；
   - 不删除已有能力，不新增 AI 功能。
2. **G6-2（0.25–0.5 天）查询 Builder / 表设计器补缀**
   - 列头完整可读；AND/OR 语义与界面一致；
   - 对话框默认按钮/取消/返回路径统一。

#### 第 7 天：键盘/可访问性 + 全量验收

1. **G7-1（0.5 天）键盘与可访问性**
   - 纯键盘走通 连接→查询→结果→导出；
   - Tab 顺序、焦点环、Esc/Enter、accessibleName 覆盖新增控件；
   - 暗/亮对比度和 125%/150% 缩放检查。
2. **G7-2（0.5 天）全量 + 真实桌面 + v4.1.0**
   - 全量连续 3 次无 GUI 失败；
   - 真实桌面验收（含中/英文、明/暗主题、新默认布局与恢复布局）；
   - 性能目标：已有连接→第一条结果 ≤3 动作；首次启动→第一条结果
     ≤60 秒；高级功能 ≤2 次动作可达；
   - 版本 v4.1.0 发布 + 更新截图/路线图完成记录。

**v4.1.0 硬门禁**：G3 的同样全量/桌面/主题/截图/架构/i18n/发布门禁 +
主路径动作数/编辑器高度指标。若排期紧，优先保 G5/G6，G7 可顺延到
v4.1.1，但不能把未验收的默认布局带进正式版本。

### 决策默认值（减少来回）

- 默认主题继续 **dark**；同一会话所有关键对话框跟随主题。
- 右侧工具面板默认 **折叠**；历史/片段仍是一键可达，AI/Agent/协作
  默认收进“更多/高级”。
- 默认 Ribbon 只保留 **连接 / 表 / 查询** 为主入口，其余进 More；
  若用户反馈不适应，再提供“经典布局”开关。
- 起始页只在 **未连接/无标签页** 时出现，不阻挡已连接用户。
- 所有改动保留旧入口的命令和快捷键；仅改变默认权重/显示层级。

### 第一件事（如果现在开始）

1. 只做 G0-1 + G0-2：复现 GUI 异步 flake，同会话确认暗色主窗+浅色
   对话框问题；
2. 拿到证据后，先修测试稳定性，再进入主题/文案清理；
3. 不在 G1 稳定前进入 v4.1.0 的信息架构改造。

## 8. G0 结果与计划修正（2026-12-23）

证据见 [GUI_G0_EVIDENCE_2026-12-23](GUI_G0_EVIDENCE_2026-12-23.md)。

1. **G0-1 已定位真实根因**：`test_studio_async_query.py` 连续 6 次中 5 次
   失败；不是 worker 信号顺序，而是 `MainWindow._ensure_toolbar` 的 80ms
   延迟 QTimer 在查询进行中触发 `_retranslate_ui()` →
   `DBConnection.is_connected()` → 无锁 `ping()`，与 worker 的
   `query_chunked` 共用同一 pymysql 连接，导致
   `Packet sequence number wrong - got N expected 1`。
   - **G1 修订**：先修 UI 不应用网络 ping 判断连接、给 `is_connected`
     增加并发保护，再用“延迟工具栏构建撞上慢查询”的回归覆盖；
     不要只改测试 sleep/断言。
2. **G0-2 结论修订**：同一 `apply_theme('dark')` 会话下，全部关键对话框
   背景均为 `#1e1e1e`，产品主题一致；浅色对话框只存在于
   `capture_english_screens.py` 生成的英文基线中，因为该脚本从未调用
   `apply_theme`。
   - **G2-1 修订**：不改主题 QSS/对话框主题；修截图脚本为同一主题会话，
     重拍英文基线并更新 manifest/SHA256；可另增 light 主题基线。

## 9. G1 完成记录（2026-12-23）

证据见 [GUI_G1_EVIDENCE_2026-12-23](GUI_G1_EVIDENCE_2026-12-23.md)。

- 修复 `DBConnection.is_connected()`：新增 `probe=False` 本地检查；默认
  probe 仅在非阻塞获得 `self.lock` 时 ping；查询进行中直接返回本地状态。
- `MainWindow._on_tab_changed`、`_refresh_schema_cache_async`、
  `_retranslate_ui` 改用 `_conn_ui_connected()`（`probe=False`，兼容 fake）。
- 新增确定性回归：延迟工具栏构建撞上持锁慢查询、持锁期间直接
  `is_connected()`；均验证结果完整、无协议包错乱。
- 验证：`test_studio_async_query.py` 整文件 **6/6 通过（11 passed）**；
  全量连续 **3 次 2299 passed, 45 skipped, 1 xfailed**；0 GUI 失败。
- **G1：PASS**。下一步是 G2（按 G0-2 修正：修截图采集、不改主题 QSS），
  仍不进入 v4.1.0 工作区改造。

## 10. G2 完成记录（2026-12-23）

证据见 [GUI_G2_EVIDENCE_2026-12-23](GUI_G2_EVIDENCE_2026-12-23.md)。

- 截图脚本：`--theme` 默认 dark，先 apply_theme 再建对话框；同一主题
  会话重拍 11 张英文基线；临时 HOME + 空快照索引隔离真实用户数据；
  第二次采集与基线逐像素 11/11 ratio=0%。
- 补正 G0-2：完整主题采集后发现并修复连接对话框 QScrollArea 的白色
  QLabel 底条（`ui_fit.make_scrollable`）与右栏 Tab 滚动按钮白块
  （主题 QSS）。
- 布局/文案：右栏 Tab 溢出滚动、不省略；表设计器 Auto Increment 等表头
  完整；Query Builder WHERE 标题与 AND/OR 一致、`(无)`/`(None)` 走
  i18n；快照去掉 `(no background thread)` 并加可理解的调度说明；
  AI SQL 无 schema 明确提示，英文示例本地化。
- 验证：G2 定向集合 64 passed；G2 后全量 **2307 passed, 45 skipped,
  1 xfailed**；架构 / i18n / claims / 截图基线通过。
- **G2：PASS**。下一步 G3：Windows 真实桌面 GUI 验收 + v4.0.12 发布；
  仍不进入 v4.1.0。

## 11. G3 完成记录（2026-12-23）

证据见 [GUI_ACCEPTANCE_2026-12-23](GUI_ACCEPTANCE_2026-12-23.md)。

- 真实 Windows 桌面验收（4.0.12 exe）：连接本地 Demo → 查询 →
  100 行截断 → Load More 200 行 → 暗色主题 → 英文界面 → 表设计器 →
  快照 → 连接对话框；最终关闭/重启（验收配置经备份后还原）。
- 验收中发现并修复 Query Ribbon 英文硬编码（New Query / Execute）及
  语言热切换 Ribbon 按钮不刷新；新增回归测试。
- 自动化：G3 后全量 2303 passed, 50 skipped, 1 xfailed（0 failed；
  5 个额外 skip 为沙箱多进程限制）；定向 23 passed。
- 发布：4.0.12 安装包 63,329,131 B、便携 zip 88,148,880 B、
  wheel 1,703,650 B；安装载荷冒烟 PASS；发布校验 PASS（未签名）。
- **G3：PASS；v4.0.12 发布。** v4.1.0 工作区改造见第 12 节。

## 12. v4.1.0 完成记录（2026-12-25）

证据见 [GUI_ACCEPTANCE_2026-12-25](GUI_ACCEPTANCE_2026-12-25.md)。

- **G4 起始页**：新增 `lightdb_studio/ui/workspace_home.py`，`QStackedWidget`
  包住原 tabs（API 不变）。未连接/无恢复标签时显示最近连接、最近查询、
  新建连接/新建查询/浏览表；连接或新建查询后切回工作区。起始页期间
  暂时隐藏空对象浏览器。语言切换/空态/按钮 accessibleName 均覆盖。
- **G5 默认布局**：右工具面板默认折叠，`ui_layout.json`
  `main_window.right_dock_visible` 记忆展开状态，Reset 回默认；
  `NavicatCategoryBar` 支持 pinned 分类，默认只显示连接/表/查询，
  其余进 More；View → Show All Categories 切回经典布局；
  `Settings.ribbon_compact` 持久化。全部菜单/命令/快捷键保留。
- **G6 高级能力**：Tools 的“AI 与协作”分组改名“高级 / 实验室”
  （英文 Advanced / Lab），新增 Agent 对话入口（复用既有面板）；
  右栏/历史/片段/AI 等默认折叠或进 More；不新增 AI 功能。
  G2 的表设计器/Query Builder/snapshot 文案修正继续生效。
- **G7 键盘/可访问性**：起始页 accessibleName、Tab 顺序、首焦点；
  桌面实测编辑器内 Ctrl+Enter 执行成功；`test_gui_focus_order.py` 通过。
  默认查询分栏 400/320，1366×768 新布局实测编辑器 312px（旧 218px）。
- **自动化**：`tests/test_workspace_home.py` 新增 9 项；全量最终结果
  **2312 passed, 50 skipped, 1 xfailed, 0 failed**（首次 2 个测试适配失败
  修复后复跑；未按字面连续 3 次）；`check_gui_architecture` OK（main_window 4412/4500）；
  i18n/claims/docs/11 张英文截图基线均通过。
- **发布**：4.1.0 安装包 63,339,130 B、便携 zip 88,160,137 B、
  wheel 1,708,083 B；Studio `--smoke` OK；安装载荷冒烟 PASS；
  发布校验 PASS（未签名 WARN 1）。未签名 beta。
- **G4–G6：PASS；G7-2：真实桌面主流程 PASS**（start page → 连接 →
  Ctrl+Enter → 10 行结果；最近查询入口）。**G7-1 完整纯键盘
  连接→查询→结果→导出链、125%/150% 缩放逐项走查未在桌面完成，
  留待 v4.1.1；4.1.0 以 beta 发布，不宣称 G7 全项通过。**
- 遗留：4.1.0 packaged 进程退出后 `history.json` 未写入（自动测试通过、
  原因未定位）；真实桌面截图中部分图标为占位方框（离屏基线正常）；
  4.1.0 未重跑完整安装/升级向导（最近通过仍为 4.0.8）。

## 13. v4.1.1 修复记录（2026-12-25）

证据见 [GUI_ACCEPTANCE_V4.1.1_2026-12-25](GUI_ACCEPTANCE_V4.1.1_2026-12-25.md)，
发布说明见 [RELEASE_NOTES_4.1.1](RELEASE_NOTES_4.1.1.md)。

- **对象浏览器 dock 宽度**：refresh 状态 QLabel 不再驱动最小宽度
  （292 → 436–462px），刷新后 300px 稳定、可缩到 280，浮动到 430 再停靠
  恢复 280，Reset 重新停靠并回 300；新增 `workspace_layout.py` 与
  `tests/test_workspace_layout.py`（4 passed）。
- **packaged 图标**：spec SVG 目标路径修正为
  `_internal/lightdb_studio/assets/icons`（17 SVG），toolbar 加旧路径
  fallback；真实桌面 4.1.1 图标正常。
- **键盘可达性**：起始页动态最近连接/查询按钮补 Tab 顺序；Ctrl+N 走
  “新建并聚焦编辑器”；真实桌面纯键盘走通 Tab×3 → Space 连接 →
  Ctrl+N → 输入 → Ctrl+Enter → 3 行结果 → Ctrl+K CSV → 导出 3 行。
- **125%/150% 缩放**：离屏 QT_SCALE_FACTOR 截图检查 start/query 工作区通过
  （1600×1000 / 1920×1200，dpr 1.25/1.5），未做真实多显示器 DPI 切换。
- **4.1.0 遗留复核**：history 未写入归因为 CUA 写权限（同轮 settings
  也未落盘）；图标已修；完整 `--smoke --upgrade-from 4.1.0` 在 DSH 会话
  因 HKCU/开始菜单 Error 5 失败、Inno 自动卸载且无残留；`--smoke-payload`
  PASS，完整安装/升级最近通过仍为 4.0.8。
- **验证**：**连续 3 次全量均通过**（每次 2319 passed, 50 skipped,
  1 xfailed, 0 failed；31:16 / 28:12 / 26:41，日志分别在
  `_analysis_tmp/full_pytest_v411_1/2/3.log`）；新增 home Tab 顺序/焦点
  回归共 +2、workspace_layout +4、icons +1。
- **发布**：4.1.1 安装包 63,347,616 B、便携 zip 88,163,430 B、
  wheel 1,711,122 B；未签名 beta。

## 14. 对象浏览器优化记录（v4.1.2，2026-12-25）

证据见 [GUI_ACCEPTANCE_V4.1.2_2026-12-25](GUI_ACCEPTANCE_V4.1.2_2026-12-25.md)，
发布说明见 [RELEASE_NOTES_4.1.2](RELEASE_NOTES_4.1.2.md)。
按批准的顺序落地：刷新保持状态+重放过滤 → 搜索闭环+快捷聚焦 →
异步 token/加载态 → 工具条精简/状态持久化 → 可访问性/测试。

- 新增 `object_tree_state.py`：稳定路径 state、refresh/reload 保持展开/
  当前/多选/滚动/过滤/焦点；异步 `resume_view_state`；已删节点回退祖先。
- 搜索：Ctrl+Alt+F（View action）、Enter 打开首匹配、Esc 清空、树上浮层
  badge（匹配 N 张表 / 无匹配表，不占工具栏宽度）；i18n 中英文。
- 异步：表加载 token 丢弃旧结果；失败行“双击重试”、空表提示；
  `_on_tables_ready` 签名/调用更新。
- 工具条：分组筛选收进 ⋯ 菜单，加刷新当前/全部、折叠全部；按钮
  accessibleName；状态持久化到 `ui_layout.json#object_browser`。
- 真实桌面 4.1.2：Ctrl+Alt+F 聚焦、输入 demo_customers、badge
  “匹配 2 张表”、⋯ 菜单截图通过；CUA Enter/F9 结果不可靠（Enter
  未打开数据编辑 Tab、F9 页签跳“计划”），未计入验收；CUA 用户目录
  写入受限，object_browser 桌面落盘未宣称，round-trip 测试通过。
- 自动化：新增 `tests/test_object_tree_state.py` 7 项；GUI 子集 152 passed；
  最终全量 **2327 passed, 50 skipped, 1 xfailed, 0 failed**（29:11）；
  未实现列名/仅当前连接搜索、QTreeWidget 重写、
  socket 级强制取消；完整安装/升级仍仅 `--smoke-payload` PASS。
- 发布：4.1.2 安装包 63,360,535 B、便携 zip 88,179,893 B、
  wheel 1,716,871 B；未签名 beta。

## 15. 对象浏览器补齐搜索/分批/取消（v4.1.3，2026-12-28）

证据见 [GUI_ACCEPTANCE_V4.1.3_2026-12-28](GUI_ACCEPTANCE_V4.1.3_2026-12-28.md)，
发布说明见 [RELEASE_NOTES_4.1.3](RELEASE_NOTES_4.1.3.md)。

- 列名搜索：`object_tree_search.py`，`⋯ → 搜索选项` 可开“搜索列名（较慢）”
  与“仅搜索当前连接”；information_schema.COLUMNS 批量列索引（demo 实测 16
  列），失败逐表回退；列索引/签名缓存，刷新/重载/移除连接失效；当前连接
  切换重放过滤；选项进入 object_browser 持久化。
- 异步：`object_tree_async.py`，120 表/批渲染、500 上限、token 校验旧 batch；
  `cancel_table_loaders` 置位 Event + `kill_connection(thread_id)`；刷新/
  重载/移除连接先取消 worker。
- 测试：`test_object_tree_state.py` 11 passed（+4 列名/范围/分批/KILL）；
  对象树/搜索定向 96 passed；全量 **2331 passed, 50 skipped, 1 xfailed,
  0 failed**（27:07，主仓）；v4.1.3 tag worktree 补跑 4 次：第 2 次
  2330/51/1 0 failed（25:57），第 3 次 2329 passed + 1 failed
  （test_memory_stability 内存阈值 112.9MB，非 GUI；隔离复跑通过），
  第 4 次 26:42、第 5 次 31:59、第 6 次 30:51 均 2330/51/1 0 failed。
  共 6 次全量，5 次完整 0 failed，1 次仅非 GUI 波动；最后连续 3 次
  （第 4/5/6 次）0 failed，6 次均无 GUI 失败。
- 4.1.2 连续 3 次全量已补齐（2026-12-28，tag worktree：2327/2326/2326
  passed，0 failed，两次 51 skip 因 8898 不可用）。
- 完整安装/升级（2026-12-28 补验 PASS）：真实安装器 clean 安装（10 项
  PASS，21.99s）与 4.1.2 → 4.1.3 升级（11 项 PASS，35.09s，
  DisplayVersion=4.1.3）均通过；根因是工作区根目录带 Low Mandatory Level，
  安装包继承 Low 标签；测试副本用 `icacls /setintegritylevel M` 恢复 Medium
  后运行，SHA256 与发布件一致，未改发布产物。详见验收文档 §4。
- 原“QTreeWidget 模型重写未做”已在 §16 v4.2.0 完成；4.1.3 未重拍真实
  桌面截图。
- 发布：4.1.3 安装包 63,362,511 B、便携 zip 88,190,188 B、
  wheel 1,721,035 B；未签名 beta。

## 16. 对象浏览器模型层重写（v4.2.0，2026-12-28）

证据见 [GUI_ACCEPTANCE_V4.2.0_2026-12-28](GUI_ACCEPTANCE_V4.2.0_2026-12-28.md)，
发布说明见 [RELEASE_NOTES_4.2.0](RELEASE_NOTES_4.2.0.md)。

- 模型：新增 `object_tree_model.py` 的 `ObjectNode`、`ObjectTreeModel`（继承
  `QAbstractItemModel`）与兼容句柄 `ObjectTreeItem`；节点增删使用模型信号，
  表清单通过 `append_children` 单次批量插入，节点带 `attached` 标记与稳定句柄
  弱引用缓存。
- 视图：新增 `object_tree_view.py` 的 `_DraggableTree(QTreeView)`；保留
  `currentItemChanged`、`itemExpanded`、`itemDoubleClicked`、`currentItem`、
  `selectedItems` 等兼容接口；过滤用 `QTreeView.setRowHidden`，选择用
  `QItemSelectionModel`，拖拽 MIME、右键菜单、状态恢复行为保持。
- `object_tree.py` 移除 `QTreeWidget`/`QTreeWidgetItem` 依赖；`object_tree_async.py`
  的 120/批渲染改为单次模型插入并对 detached 节点做保护。
- 性能：500 表展开 0.014s（旧 QTreeWidget 0.027–0.032s；未批量 QTreeView
  0.396s），120 表过滤约 99.9ms。
- 测试：新增 `tests/test_object_tree_model.py` 9 项；对象树/GUI 定向
  `212 passed`（加固后）；全量 5 次均无 GUI 失败：主仓第 1 次 2339 passed
  + 1 个非 GUI 临时目录 WinError 5 波动（`test_show_drop_and_metadata`，
  隔离复跑通过）；worktree 第 2/3/5 次 0 failed（2339/51、2339/51、
  2338/52）；worktree 第 4 次并行运行有 4 个非 GUI 临时文件 WinError 5
  波动（隔离复跑全部通过）。3 次完整 0 failed，2 次仅非 GUI 临时文件
  波动（隔离通过）。
- 安装验证：4.2.0 clean 安装（10 项，29.92s）与 4.1.3 → 4.2.0 升级
  （11 项，41.93s，DisplayVersion=4.2.0）全 PASS；`--smoke-payload` PASS。
- 真实桌面（2026-12-29 补充）：`data_demo` 独立副本建 600 张 stress 表
  （共 603 张）；真实桌面展开 `default`，`表（603）` 按上限渲染前 500 张
  （末行 `stress_0497` + 上限提示，`stress_0499` 不在列表内）；
  `stress_0400` 过滤命中 2 项（两个连接），清空过滤后展开 `stress_0001`
  正常加载 4 列与索引/触发器；截图见
  [GUI_ACCEPTANCE_V4.2.0_2026-12-28](GUI_ACCEPTANCE_V4.2.0_2026-12-28.md) §6。
- 发布：4.2.0 安装包 63,385,896 B、便携 zip 88,208,549 B、
  wheel 1,728,167 B；未签名 beta。

## 17. 元数据原子替换可靠性修复（v4.2.1，2026-12-29）

证据见 [RELEASE_ACCEPTANCE_4.2.1_2026-12-29](RELEASE_ACCEPTANCE_4.2.1_2026-12-29.md)，
发布说明见 [RELEASE_NOTES_4.2.1](RELEASE_NOTES_4.2.1.md)。

- 4.2.0 的 5 次全量中 2 次出现非 GUI 临时目录 `_meta.tmp → _meta.json`
  `WinError 5/32`；所有受影响用例隔离复跑通过。无 GUI 失败。
- `database.py` 新增 `_REPLACE` 接缝与 `_replace_meta_file()`：对
  PermissionError/WinError 5/32/33/EACCES/EBUSY 以 8 次退避（约 2.58s）
  重试；非瞬态错误立即上抛；持续失败保留旧 `_meta.json`、清理 `.tmp`
  并上抛，不改为非原子直写。
- 测试：`test_meta_durability.py` 8 passed（+3 故障注入）；定向回归
  13 passed；连续 3 次顺序 worktree 全量均为 2342 passed, 51 skipped,
  1 xfailed, 0 failed（29:20、27:37、26:43）；修复后未再出现 WinError 5/32；
  主仓首轮暴露的 2 个 ENOSPC 接缝回归已修复，不计入通过。
- 安装：4.2.1 clean 安装 10 项 PASS（24.69s），4.2.0 → 4.2.1 升级 11 项
  PASS（29.71s，DisplayVersion=4.2.1）；`--smoke-payload` PASS。
- 发布：4.2.1 安装包 63,389,167 B、便携 zip 88,209,157 B、
  wheel 1,729,131 B；未签名 beta。

## 18. 对象浏览器异步搜索/表结构展开与上限评估（v4.3.0，2026-12-29）

证据见 [RELEASE_ACCEPTANCE_4.3.0_2026-12-29](RELEASE_ACCEPTANCE_4.3.0_2026-12-29.md)，
发布说明见 [RELEASE_NOTES_4.3.0](RELEASE_NOTES_4.3.0.md)。

- 列搜索：`object_tree_search.py` 后台构建列索引；token/Event/KILL 取消；
  加载态与过期结果丢弃；刷新/重载/移除连接/关闭窗口失效并取消。
- 表结构：新增 `object_tree_metadata.py`；列/索引/触发器后台加载、加载占位、
  `_table_cache` 命中不重查、强制刷新替换 worker、取消清理占位、失败安全回退。
- 关闭：`ObjectTree.shutdown_workers()` 统一取消三类 worker；
  `MainWindow.closeEvent` 在关闭连接前调用。
- 上限：模型重写后基准 500/603/1000/2000/4000 表加载 0.022/0.025/0.042/
  0.085/0.166s，过滤 9.2/13.1/17.6/40.6/81.6ms；`TABLE_RENDER_LIMIT`
  500 → 1000；603 表压力库完整显示，2000+ 仍用过滤/上限提示，未做加载更多。
- 测试：新增 `test_object_tree_async_metadata.py` 6 项与主窗口关闭清理 1 项；
  对象树相关 20 文件 277 passed；性能用例 1000+50 表验证上限/提示/过滤；
  全量与安装验证见验收文档。
- 安装：4.3.0 clean 10 项 PASS（20.64s），4.2.1 → 4.3.0 升级 11 项 PASS
  （26.72s，DisplayVersion=4.3.0）；`--smoke-payload` PASS。
- 真实桌面（2026-12-29）：Medium 临时副本连接 603 表压力副本，`表（603）`
  完整显示到 `stress_0600`（无上限提示）；`stress_0001` 展开 4 列/索引/
  触发器；启用列名搜索后 `amount` 匹配 601 张表（与数据库统计一致），
  截图见验收记录 §5。
- 全量：最终 RC `0960248` 连续 3 次顺序运行均 0 failed（主仓 2350/50/1，
  27:11；worktree 2349/51/1，28:56 / 28:25）。
- 发布：4.3.0 安装包 63,399,415 B、便携 zip 88,219,733 B、
  wheel 1,733,690 B；未签名 beta。

## 19. 设计系统与主窗壳层（v4.4.0 里程碑一，2026-12-30）

证据见 [GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30](GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30.md)。
本条已按用户决定以里程碑一状态作为 **v4.4.0** 正式发布（2026-12-30）；
发布说明见 [RELEASE_NOTES_4.4.0](RELEASE_NOTES_4.4.0.md)，发布验收与
产物见 [RELEASE_ACCEPTANCE_4.4.0_2026-12-30](RELEASE_ACCEPTANCE_4.4.0_2026-12-30.md)。
以下保留里程碑阶段（升版前）的实现与复盘记录。

- 令牌/组件：token 扩展间距/圆角/字号/字重/图标/动效/chip/button；四个
  主题补齐 surface/border_strong 与 success/warning/danger/info/neutral
  语义色；新增 `design_system.py` 的 IconButton/SearchField/StatusChip 与
  5 个 SVG 图标，接入对象树、菜单入口、状态栏和命令面板。
- 主入口：菜单栏默认隐藏，Ribbon 分类条 + “菜单”按钮/F10 备用菜单；
  `_register_window_shortcuts` 把带快捷键动作注册到窗口，隐藏菜单栏后
  Ctrl+K/Ctrl+N/F5 等仍生效；备用菜单叶子复用原始 QAction（快捷键提示、
  启用/勾选状态保留）；主窗 4425/4500 行。
- 状态栏：光标/库/连接改为语义 StatusChip，新增 `Ctrl+K 命令` 入口；
  展开库/过程目录、打开表与右键切库都会发出 `database_switched` 并刷新
  状态与缓存；schema 缓存按连接身份+当前库作用域校验；查询/数据编辑器
  标签 tooltip 走 i18n。
- 命令面板：无边框 720×520 + 双行委托 + 空态；命令服务跳过菜单容器、去重、
  补充 ASCII 关键词，并追加当前连接/库作用域内的 schema 表（最多 200）、
  连接切换、分类切换命令；列表最多渲染 200 行且计数一致。真实桌面演示库
  136 项（“表”分类下 129 项）；`settings` → 设置… → Enter 打开设置、
  Esc 返回，Ctrl+K/Ctrl+N/F10 均通过；无连接 Shell 基线 121 项。
- 基线：新增 `docs/screenshots/shell/` 6 张（浅色 100/125/150%、深色 100%、
  命令面板浅/深 100%），manifest `lightdb-shell-screenshots/1`；CI 增加
  `check_shell_baseline.py`；11 张英文基线因壳层变化重拍。
- 只读复核补修：`_on_tab_changed` 删除 `conn` 后切“表”分类会
  `UnboundLocalError`；备用菜单克隆动作导致打开 F10 后命令面板重复；表命令
  跨连接/旧库；库 chip 仅右键切库时刷新；面板计数与数据编辑器 tooltip。
  均已修复并测试。
- 测试：新增 15 项（`test_ui_shell_4_4_0.py` 11、`test_shell_baseline.py` 3、
  `test_object_tree_state.py` +1）；GUI/对象树 26 文件 **313 passed**
  （393.88s，`ui_shell_broad2.log`）；发布前连续 3 次顺序全量均
  **2365 passed, 50 skipped, 1 xfailed, 0 failed**（28:18 / 27:32 / 26:37）；
  静态门禁全过；详见发布验收文档 §2。
- 真实桌面（2026-12-30，工作树源码、Medium、独立 profile、8898 演示库副本
  3 张表，原 `data_demo` 未改）：截图见验收文档 §6。初轮验证 Ctrl+K/
  settings/Enter/Esc/F10/Ctrl+N；修复后复验“表”分类可打开（3 张表）且
  F10 后搜索 settings 仍为 1 项；对象树展开的库 chip 桌面更新因 UIA 未能
  实际展开节点而只有测试证据。初轮观察：自动连接后 `库: 未选择` 缺少直接
  选库入口、136 项首屏被连接管理占据、英文面板暴露旧中文菜单动作、查询
  标签缺 dirty/运行标记与关闭保护。
- 4.5.0 建议（待确认）：“查询工作区上下文与入口收口”——单一连接/库/环境
  上下文栏与执行组、查询标签 dirty/运行与关闭保护、命令面板常用/最近与
  分类、英文动作 i18n 收口；对象浏览器/结果区留到 4.6.0。详见验收文档 §8。
- 发布（2026-12-30）：用户确认以里程碑一状态升版发布，4.5.0 按上述四项
  范围推进。已发布 4.4.0 安装包 63,414,480 B、便携 zip 88,238,094 B、wheel
  1,741,161 B；全量 3 次均 2365/50/1/0；安装 clean 10 项 PASS、4.3.0 →
  4.4.0 升级 11 项 PASS；打包版 4.4.0 真实桌面验证通过。发布验收见
  [RELEASE_ACCEPTANCE_4.4.0_2026-12-30](RELEASE_ACCEPTANCE_4.4.0_2026-12-30.md)。

## 20. 查询工作区上下文与入口收口（v4.5.0 里程碑，2026-12-30）

证据见 [GUI_ACCEPTANCE_V4.5.0_2026-12-30](GUI_ACCEPTANCE_V4.5.0_2026-12-30.md)。
条目已随 **4.5.0** 于 2026-12-30 发布（功能提交 `e670b65` 时版本仍为 4.4.0，
发布阶段升版、打 tag `v4.5.0` 并发布；验收见
[RELEASE_ACCEPTANCE_4.5.0_2026-12-30](RELEASE_ACCEPTANCE_4.5.0_2026-12-30.md)）。

- 上下文栏：新增 `query_context_bar.py` 与 `main_window_context.py`；
  workspace 顶部显示连接/数据库/环境选择器与执行/执行选中/当前语句/EXPLAIN/
  取消/格式化按钮；原 Ribbon 环境条隐藏；环境切换选中关联连接并应用默认库，
  数据库切换经 `ObjectTree.switch_database()` 刷新状态、tooltip 与 schema。
- 标签保护：新增 `main_window_query_tabs.py`；`● ` 未保存、`▶ ` 运行中标记；
  Ctrl+W/关闭其他/关闭全部/closeEvent 预检保存-放弃-取消；运行中标签拒绝
  关闭并提示；保存/`set_sql` 清除 dirty。
- 命令面板：稳定命令 ID + 受控常用项 + 内存最近 5 条 + 分区元数据；空查询按
  Frequent → Recent → Actions → Tables → Navigation → Connections 排序并在
  委托内画分区表头；连接管理动作置底但仍可搜索；搜索/键盘/单击/确认与 200 行
  上限保持。
- 英文 i18n：13 个编辑动作、4 个主题动作、动态菜单空态/窗口标签前缀/托盘/
  SQL 示例与菜单容器本地化；语言热切换清理动态/备用菜单并重建示例菜单；
  测试确保英文命令面板无 CJK。
- 测试：新增 4 个测试文件（palette 11、tabs 7、context 3、i18n 3）；专项合跑
  38 passed；GUI/对象树 26 文件 + 新测试回归 **336 passed**（420.21s）；
  全量 **2389 passed, 50 skipped, 1 xfailed, 0 failed**（32:33）；Shell 6 张与
  英文 11 张基线重拍；静态门禁通过（main_window=4438/4500）。
- 真实桌面复盘（2026-12-30，工作树源码、Medium、8898 演示库副本）：上下文栏
  连接/数据库/环境与 6 个执行按钮可见；Ctrl+K 首屏 136 项按常用/操作分区，
  首屏为新建查询/设置/执行/打开表 demo_customers、demo_orders；新建查询输入
  SELECT 1 后标签显示 `● 查询`，Ctrl+W 弹出“未保存的查询”保存/放弃/取消，
  取消保留标签与标记、放弃后关闭。截图见验收文档 §4。
- 发布（2026-12-30）：安装包 63,444,483 B、便携 zip 88,266,641 B、wheel
  1,752,594 B；发布候选连续 3 次全量均 2389 passed / 50 skipped / 1 xfailed /
  0 failed（32:02 / 31:43 / 30:37）；真实安装器 clean 10 项 PASS（21.13s）、
  4.4.0 → 4.5.0 升级 11 项 PASS（37.7s，DisplayVersion=4.5.0）；打包版 4.5.0
  真实桌面验收通过（标题 `LightDB Studio v4.5.0 - 本地 Demo`、上下文栏与 6 个
  执行按钮、Ctrl+K 首屏 129 项与 settings 1 项、`● 查询` 与关闭保护、F10 与
  表分类 3 张表）。未签名 beta。发布验收见
  [RELEASE_ACCEPTANCE_4.5.0_2026-12-30](RELEASE_ACCEPTANCE_4.5.0_2026-12-30.md)。
- 后续：对象浏览器搜索范围 chip、结果区状态统一、数据库列表后台加载与最近
  使用持久化留到 4.6.0（已完成于 §21）。

## 21. 对象浏览器、结果区、上下文栏与命令面板收尾（v4.6.0，2026-12-31）

证据见 [GUI_ACCEPTANCE_V4.6.0_2026-12-31](GUI_ACCEPTANCE_V4.6.0_2026-12-31.md)。
条目已随 **4.6.0** 于 2026-12-31 发布（功能提交 `77f5c75` 时版本仍为 4.5.0，
发布阶段升版、打 tag `v4.6.0` 并发布；验收见
[RELEASE_ACCEPTANCE_4.6.0_2026-12-31](RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md)）。

- 对象浏览器：新增 `object_tree_emphasis.py`，当前连接根节点与活动数据库节点
  加粗并应用主题强调色；工具条新增始终可见的搜索范围 chip
  （`treeSearchScopeChip`），可直接切换表名/列名搜索，下拉菜单中的
  “搜索列名（较慢）”“仅搜索当前连接”与“更多”菜单同步；切换/刷新/增删连接/
  主题/语言后自动刷新；`refresh_toolbar_texts/refresh_scope_chip/
  refresh_emphasis` 作为公共刷新入口。
- 结果区：新增 `result_state.py`（`ResultStateMixin`），统一
  empty/loading/ready/message/error 五态；新增结果来源标签与状态标签；
  CSV/JSON/SQL 三个快速导出入口收口为单一导出菜单，仅 ready 且有列时启用；
  执行/异步执行开始时固定来源并显示加载态，终态更新来源；加载更多不重置来源；
  `quick_export_btns` 与既有导出逻辑保持兼容。
- 上下文栏：数据库列表改为后台线程加载（独立 `DBConnection` 会话、排队信号、
  世代令牌、每连接键缓存、失败闩锁/重试）；loading/error 哨兵不会触发数据库
  切换；普通测试替身与声明同步元数据的连接保留同步快路径；
  `query_context_bar.py` 新增 `database_state` 与 `set_database_status()`。
- 命令面板最近使用：`Settings.recent_commands` 持久化最近命令 ID（最新在前、
  去重、上限 5），旧配置/旧内存属性兼容回退；尽力保存、保存失败不影响执行；
  未知 ID 构建时跳过，常用项提升不重复进入 Recent。
- 测试：新增 6 个测试文件共 61 项；新增文件专项 56 passed，结果区相关合跑
  58 passed，核心 102 passed，GUI/对象树等广泛回归 **398 passed**（649.50s）；
  全量 **2448 passed / 50 skipped / 1 xfailed / 2 failed**（48:44；新增 61 项
  全部通过；2 项既有冷启动耗时阈值测试失败后单独复跑 **2 passed**，属全量
  环境下的时间阈值波动，非功能失败）。
  静态门禁通过（`main_window=4475/4500`、`object_tree=1637/1700`、
  `result_table=1480/1700`，ui-i18n 0 硬编码、theme/docs/claims 通过）；
  Shell 6 张基线重拍并更新 manifest，英文 11 张与 Shell 基线检查通过。
- 真实桌面复盘（2026-12-31，最终工作树源码、Medium、独立 profile、8898 演示
  库副本，窗口标题仍为 `LightDB Studio v4.5.0 - 本地 Demo`）：初始空态与
  `就绪`、chip `范围: 表名`；执行查询显示
  `结果来源：本地 Demo / default` 与 `返回 5 行`；打开导出菜单三项；
  F5 错误显示错误码 1146 且保留来源；chip 切到 `范围: 列名` 后输入
  `amount` 仅保留 `demo_orders`；Ctrl+K 执行“格式化 SQL”后
  `settings.json` 记录 `recent_commands: ['action.format_sql']`，重开面板
  出现“最近”分区。首轮捕获加载态 `正在执行查询…`；最终聚焦轮未再捕获瞬时
  加载态。截图与清理说明见验收文档 §5。
- 边界：上下文栏数据库缓存不在重连时主动失效；失败闩锁需连接或对象树刷新
  重试；`ObjectTree.add_connection` 仍同步加载数据库名；列名过滤自动展开时
  状态栏活动库可能变为 `information_schema`（既有行为，上下文栏信号同步已
  由测试覆盖）；最近使用重启留存由真实 `MainWindow` 测试覆盖，未做二次桌面
  重启可视化复核。
- 发布（2026-12-31）：发布候选连续 3 次顺序全量均 **2450 passed / 50 skipped /
  1 xfailed / 0 failed**（36:17 / 37:02 / 35:24）；安装包 63,472,148 B、便携 zip
  88,295,444 B、wheel 1,740,884 B；真实安装器 clean 10 项全 PASS（44.56s）、
  4.5.0 → 4.6.0 升级 11 项全 PASS（34.29s，DisplayVersion=4.6.0）；打包版
  4.6.0 真实桌面验收通过（标题 `LightDB Studio v4.6.0 - 本地 Demo`，chip/来源/
  导出/错误态/列名搜索/最近使用见验收文档）。未签名 beta。发布验收见
  [RELEASE_ACCEPTANCE_4.6.0_2026-12-31](RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md)。
