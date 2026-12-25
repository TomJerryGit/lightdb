# LightDB 4.0.12 发布说明（2026-12-23）

**类型**：beta 补丁版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.0.12 聚焦 GUI 稳定性、可重复的英文截图基线，以及一轮布局/文案清理。
没有新增 v4.1.0 的工作区改造。

## 亮点 1：修复 GUI 异步查询间歇失败

- 根因不是测试 sleep：查询时 80ms 延迟工具栏构建触发
  `_retranslate_ui()` → `DBConnection.is_connected()` → 主线程无锁 `ping()`，
  与 worker 的 `query_chunked` 共用同一 pymysql 连接，导致
  `Packet sequence number wrong - got N expected 1`。
- `is_connected(probe=False)` 只做本地状态检查；默认 `probe=True` 仅在
  非阻塞拿到连接锁时 ping；查询进行中直接返回本地状态。
- `_on_tab_changed` / `_refresh_schema_cache_async` / `_retranslate_ui`
  改用 UI 安全路径。
- 新增两个确定性回归测试：
  - 延迟工具栏构建撞上持锁慢查询；
  - 持锁期间直接 `is_connected()` 不阻塞、不发 ping。
- `tests/test_studio_async_query.py` 修复后整文件 **6/6 通过（11 passed）**；
  全量连续 **3 次 2299 passed, 45 skipped, 1 xfailed**（0 failed）。

## 亮点 2：英文截图基线与同主题采集

- `scripts/capture_english_screens.py` 先 `apply_theme`（默认 dark）再创建
  主窗与全部对话框；新增 `--theme`。
- 采集使用临时 HOME、空快照索引与未配置 AI，避免真实用户数据进入基线。
- 重拍 11 张英文截图并更新 manifest；再次采集 **11/11 逐像素 ratio=0.0000%**。
- 修复完整主题采集暴露的两处真实缺口：
  - 连接对话框 `QScrollArea` 内容导致 QLabel 白色底条；
  - 右栏 Tab 滚动按钮未主题化。
- 新增暗色基线与连接标签列像素回归测试。

## 亮点 3：布局与文案清理

- 右栏工具页溢出改用滚动箭头，不挤压、不省略标签。
- 表设计器 `Not Null` / `Unique` / `Auto Increment` 等表头完整可读。
- Query Builder 的 WHERE 分组不再误写固定 `AND`；`(无)` 走 i18n，
  英文为 `(None)`。
- 快照去掉 `(no background thread)`，新增“主窗口每 60 秒检查；关闭
  主窗口后不会运行”的说明；列表列宽压缩，`Created` 不再截断。
- AI SQL 无 schema 时明确提示“生成只依据需求描述，不含库表上下文”；
  英文示例标题/描述/警告全部本地化。

## 亮点 4：真实桌面验收与 Query Ribbon 英文修复

- 在真实 Windows 桌面用 4.0.12 exe 连接本地 Demo，验证查询、100 行截断、
  Load More 至 200 行、主题切换、英文界面、表设计器、快照与连接对话框。
- 验收中发现 Query Ribbon 的 `new_query` / `execute` 按钮文本仍硬编码中文；
  已改为 i18n，并让语言热切换同步刷新 Ribbon QToolButton 的文本/提示/
  accessibleName；新增回归测试。
- 完整记录见 [GUI_ACCEPTANCE_2026-12-23](GUI_ACCEPTANCE_2026-12-23.md)。

## 验证

```text
G1 修复后整文件：6/6 通过（11 passed）
G1 后全量连续 3 次：2299 passed, 45 skipped, 1 xfailed
G2 定向：64 passed
G2 后全量：2307 passed, 45 skipped, 1 xfailed
G3 后全量：2303 passed, 50 skipped, 1 xfailed（0 failed；多 5 个 skip 为
  受限沙箱禁用多进程原语，放宽权限时为 45 skipped）
截图基线：11 张；再次采集 11/11 pixel ratio=0.0000%
架构门禁：OK（main_window 4228 / 4500）
i18n 门禁：0 条硬编码 UI 中文
```

真实 Windows 桌面 GUI 验收（连接 → 查询 → 结果 → 主题/语言 → 表设计 →
快照）与安装载荷冒烟记录见
[GUI_ACCEPTANCE_2026-12-23](GUI_ACCEPTANCE_2026-12-23.md)。

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.0.12.exe` | 63,329,131 B | `D62129E5FEA01CE6436B05DA533A08AF484F0F40D440F757930861D48A14E7C2` |
| `dist/release/LightDB-Studio-4.0.12-win64.zip` | 88,148,880 B | `0EB912EFED2574650459D63A0A3D91B1CF3675A9A5EFA7A659D65CEEEE97D597` |
| `dist/release/lightdb_studio-4.0.12-py3-none-any.whl` | 1,703,650 B | `4490A0B5A970A0A3EEDF0A1A5EBD3C22729C5279AFB205247F213F011DC4C521` |

安装包仍为 **未签名 beta**；SHA256 请以
`dist/release/SHA256SUMS` 与下载页为准。安装包/升级验收细节见上方记录。

4.0.12 安装载荷冒烟（`--smoke-payload`）PASS：silent_install /
installed_exe / exe_smoke 全部通过。完整安装/升级向导的最近通过记录仍是
4.0.8；4.0.12 未重新跑完整安装/升级向导。

## 已知限制与边界

- 未签名（Authenticode: NotSigned），SmartScreen 可能提示；不含代码签名证书。
- 本轮没有修复或新增数据库引擎功能；v4.1.0 的默认工作区/导航重构尚未开始。
- 英文基线默认覆盖 dark 主题；light 主题有临时采集佐证但未作为第二套
  官方基线提交。
- 真实桌面验收覆盖本轮目标路径；没有宣称全功能/全数据量的人工验收。
