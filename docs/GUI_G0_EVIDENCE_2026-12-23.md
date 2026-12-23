# GUI G0-1 / G0-2 证据（2026-12-23）

范围：只做 G0-1（复现 GUI 异步 flake）与 G0-2（同一主题会话验证对话框），
未修改生产代码、测试断言或主题 QSS。

## G0-1：`test_studio_async_query.py` 可稳定复现

环境：

```powershell
$env:QT_QPA_PLATFORM='offscreen'
python -B -m pytest tests\test_studio_async_query.py -q -p no:cacheprovider --timeout=300
```

连续 6 次整文件运行结果：

| run | 结果 |
|---|---|
| 1 | 9 passed |
| 2 | `test_truncation_and_load_more` 失败 |
| 3 | `test_truncated_result_keeps_p0_sort_and_filter` 失败 |
| 4 | 两个用例都失败 |
| 5 | `test_truncated_result_keeps_p0_sort_and_filter` 失败 |
| 6 | `test_truncation_and_load_more` 失败 |

**失败率 5/6**。失败表现：

- `result.table.rowCount()` 为 0（应为 100）；
- `result.apply_filter(...)` 返回 0；
- 许多失败实际是异步 `failed` 信号：`Packet sequence number wrong -
  got 116 / 134 / 200 / 206 / 207 / 211 expected 1`。

### 根因（调用栈证据）

临时插件在 worker 的 `query_chunked` 尚未结束时捕获到主线程调用：

```text
wait_until -> app.processEvents
  -> MainWindow._ensure_toolbar       (80ms 延迟 QTimer)
  -> MainWindow._retranslate_ui       (main_window.py:3536)
  -> DBConnection.is_connected()
  -> pymysql Connection.ping()
```

同上时 worker 线程正在 `SELECT id, name FROM async_items ORDER BY id` 的
`DBConnection.query_chunked`（持有 `DBConnection.lock`）中读取结果。
`DBConnection.is_connected()` 实现为：

```python
def is_connected(self):
    ...
    self.conn.ping(reconnect=False)   # 未获取 self.lock
```

主线程 ping 和 worker 查询共用同一 pymysql 连接，协议包交错：
worker 读到主线程 ping 响应/残留包，报
`Packet sequence number wrong - got N expected 1`；UI 最终看到错误面板和
空结果表，因此两个用例分别以 rowCount=0 / filter=0 失败。

**不是 worker 信号顺序问题**：`[G0]` 轨迹显示正常时 result 先于 finished；
失败时 result/failed 回调本身正常，只是 `DBException` 报文已是协议错乱信息。

**触发路径**：`MainWindow()` 初始化时启动 `_toolbar_timer`（80ms 单次）；
fixture 建窗口后立即发起查询，若 worker 执行超过约 80ms，工具栏延迟构建
在 `wait_until` 的 `processEvents()` 中执行，触发同一连接的 `ping`。
负载/调度变化决定是否撞上，因此表现为 5/6 而不是稳定失败。

### 修复方向（G1，尚未实施）

不是给测试加 sleep；至少要做：

1. UI 的“显示连接名/刷新标题/翻译刷新”**不要用网络 ping 判断连接**；
   使用本地连接状态或 `is_connected(probe=False)` 之类的非网络检查；
2. `DBConnection` 层面保护：正在 query 时禁止/隔离 `is_connected`
   的 ping（锁或明确状态检查），防止其它调用路径复现；
3. 回归覆盖：让 toolbar 延迟构建在慢查询期间触发，验证不再报协议错误；
4. 修后 `test_studio_async_query.py` 整文件连续 5 次，且全量连续 3 次
   GUI 失败数为 0。

临时证据：`benchmarks/gui_g0_async_flake_20261223.log`、
`benchmarks/gui_g0_async_trace_20261223.log`。

## G0-2：暗主窗/浅对话框是截图基线假象，不是产品主题缺陷

同一 `QApplication`，先 `apply_theme(app, 'dark')` 再创建全部 10 个关键
对话框（连接/表设计/设置/快照/AI SQL/工具箱/查询构建器/图表/审计/健康）：

- `app.styleSheet()` 应用前 0，应用后 7330 字节；
- 所有对话框四角背景像素均为 **`#1e1e1e`**（暗色）；
- 例：connection `#1e1e1e`、table_designer `#1e1e1e`、
  settings `#1e1e1e`、snapshot `#1e1e1e`、ai_sql `#1e1e1e`。

现有 `docs/screenshots/english/*.png` 基线：

- `main_window.png` 四角 `#252526`（暗色）；
- 其余 10 个对话框四角均为 **`#efefef`（浅色）**。

原因：`scripts/capture_english_screens.py` 在创建对话框前**没有调用
`apply_theme`**（代码中也不存在 `apply_theme`），只有
`scripts/gui_screenshot.py` 为独立主窗截图调用了主题。于是英文基线
把“暗主窗 + 浅色默认主题对话框”拼在一套基线里；`docs/screenshots/gui_acceptance`
和 `_analysis_tmp/gui_shots` 也沿用了这套截图。

**结论**：产品主题本身一致，不需要改 QSS/对话框主题。G2 应改为：

- 修 `capture_english_screens.py`：同一主题会话内生成主窗+对话框截图；
- 英文基线重拍并更新 manifest/SHA256；
- 验收要求明确“同一主题会话”，同时可增加 light 主题基线；
- 不建议按原计划修改 `theme.py` QSS。

证据：`benchmarks/gui_g0_theme_probe_20261223.json`。

## Go / No-Go

- **G0-1**：已复现、已定位根因；进入 G1，但 G1 的修复对象是
  “UI 主线程无锁 ping / 延迟工具栏构建”，不是测试等待逻辑。
- **G0-2**：原来怀疑的“深色主窗+浅色对话框”是截图脚本问题；
  **主题 QSS 不需要改**；G2 改为修截图采集与基线，避免无谓改主题。
- 在 G1 的慢查询回归通过前，不进入 v4.1.0 工作区改造。

## 后续补正（G2，2026-12-23）

G0-2 只抽查了对话框四角。G2 在真实同主题会话里完整截图后发现：
连接对话框滚动区内容导致 QLabel 白底条，右栏 Tab 滚动按钮也未主题化，
两处已在 G2 修复（见 [GUI_G2_EVIDENCE_2026-12-23](GUI_G2_EVIDENCE_2026-12-23.md)）。
原结论“暗主窗+浅对话框是截图脚本假象”仍成立，但“产品主题完全无缺口”
表述过于绝对，特此补正。
