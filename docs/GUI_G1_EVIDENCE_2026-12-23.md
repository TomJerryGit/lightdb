# GUI G1 修复与证据（2026-12-23）

范围：修复 G0 定位的 GUI 异步 flake 根因与并发保护；不进入 G2（截图重拍）、
不进入 v4.1.0 工作区改造、未发布新版本。

## 根因回顾

`MainWindow._ensure_toolbar` 的 80ms 延迟 QTimer 在查询进行中触发
`_retranslate_ui()` → `DBConnection.is_connected()` → `ping()`。
`is_connected()` 未持有 `DBConnection.lock`；worker 的 `query_chunked`
持有该锁并使用同一个 pymysql 连接，导致包交错：
`Packet sequence number wrong - got N expected 1`。

## 修复内容

### `lightdb_studio/db/connection.py`

- `is_connected(self, probe: bool = True)`:
  - `probe=False`：只读本地状态（`conn.open`/连接对象存在），**绝不发网络包**；
  - 默认 `probe=True`：只有非阻塞拿到 `self.lock` 才执行 `ping()`；
    锁被 worker 持有（查询进行中）时直接返回本地状态，不阻塞 UI、
    也不发 ping；
  - lock 释放保证在 `finally`。

### `lightdb_studio/ui/main_window.py`

新增 `_conn_ui_connected(conn)`：优先调用 `is_connected(probe=False)`，
对测试 fake connection（不接受 `probe` 参数）回退旧调用。修改 3 个被动
UI 路径：

- `_on_tab_changed()`：连接标签/窗口标题；
- `_refresh_schema_cache_async()`：后台 schema 刷新；
- `_retranslate_ui()`：语言/主题/工具栏刷新时的窗口标题（G0 实际触发点）。

其它真正发起查询前的连接可用性检查保留默认 probe（未持锁时可安全 ping）。

### 回归测试（`tests/test_studio_async_query.py`）

新增 2 个确定性测试：

1. `test_delayed_toolbar_build_during_slow_query`
   - monkeypatch `conn.query_chunked`，在持有 `conn.lock` 时 sleep 0.7s；
   - QTimer 延迟 40ms 在查询持锁期间触发 `_ensure_toolbar()` /
     `_retranslate_ui()`；
   - 断言延迟刷新确实发生、结果 250 行完整、无协议错误。
2. `test_is_connected_does_not_ping_while_query_holds_lock`
   - 确认 worker 已持有 conn.lock 后，主线程直接调用
     `conn.is_connected()`；
   - 必须 0.4s 内返回 True（非阻塞），不得阻塞整条 0.7s 查询；
   - 查询仍返回 250 行。

## 验证结果

### 定向

```text
test_studio_async_query.py 整文件修复前：5/6 失败
test_studio_async_query.py 整文件修复后：6/6 通过（每次 11 passed）
两个新增测试单独：2 passed
```

### 全量（连续 3 次）

| 运行 | 结果 | 用时 |
|---|---|---:|
| 1 | 2299 passed, 45 skipped, 1 xfailed | 25:11 |
| 2 | 2299 passed, 45 skipped, 1 xfailed | 27:39 |
| 3 | 2299 passed, 45 skipped, 1 xfailed | 24:51 |

**三次均 0 failed / 0 GUI 失败。**

### 架构 / i18n

- `check_gui_architecture.py`：OK（main_window 4223 / 4500）
- `check_ui_i18n.py`：0 条硬编码 UI 中文
- docs/claims：通过

## 证据文件

- [GUI_G0_EVIDENCE_2026-12-23](GUI_G0_EVIDENCE_2026-12-23.md)
- [gui_g1_async_after_fix_20261223.log](../benchmarks/gui_g1_async_after_fix_20261223.log)
- [gui_g1_full_pytest_1.log](../benchmarks/gui_g1_full_pytest_1.log)
- [gui_g1_full_pytest_2.log](../benchmarks/gui_g1_full_pytest_2.log)
- [gui_g1_full_pytest_3.log](../benchmarks/gui_g1_full_pytest_3.log)

## Go / No-Go

- **G1：PASS**。异步 flake 根因已修复，并满足“全量连续 3 次 GUI 失败 0”。
- G2 可以开始，但 G2 的主题任务应按 G0-2 修正：
  **不改 QSS/对话框主题**，改 `capture_english_screens.py` 让主窗+对话框在
  同一主题会话中截图，重拍英文基线并更新 manifest/SHA256。
- v4.1.0 仍不开始；先完成 v4.0.12 的 G2/G3 与真实桌面验收。
