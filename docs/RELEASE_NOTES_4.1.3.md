# LightDB 4.1.3 发布说明（2026-12-28）

**类型**：beta 优化版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.1.3 继续对象浏览器优化，补齐 4.1.2 未做的搜索范围、分批渲染、真实取消；
不新增引擎/Web GUI/AI 功能。

## 亮点 1：列名搜索 + 仅当前连接范围

- 新增 `object_tree_search.py`。默认仍是表名包含匹配；`⋯ → 搜索选项` 可开启：
  - **搜索列名（较慢）**：表名不命中时查列名（缓存）。
  - **仅搜索当前连接**：过滤只保留当前选中项所属连接的匹配表；
    切换当前连接时自动重放过滤。
- 列索引来源：
  - 优先每连接一条 `SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME FROM
    information_schema.COLUMNS WHERE TABLE_SCHEMA IN (...)`（LightDB demo
    实测接受；返回 demo_customers 等 16 列）；
  - 查询/解析失败逐表回退 `MetadataLoader.columns()`；
  - `_column_index` 随连接/搜索选项、刷新/重载和表集合 signature 失效。
- 搜索选项写入 `object_browser` 状态并跨会话恢复；过滤 badge/Enter/Esc
  等 4.1.2 行为保留。

## 亮点 2：异步表清单 120/批渲染 + 真取消

- 表清单异步加载逻辑移到 `object_tree_async.py`：每批 120 条逐步插入
  （500 上限保留），完成后再重放过滤/恢复展开；批次 token 不匹配即丢弃。
- 每个 worker 有 token、cancel Event 与 thread_id：
  - 刷新/单连接重载/移除连接先 `cancel_table_loaders`：置位 cancel，
    对已连接的 worker 通过 `conn.kill_connection(thread_id)` 发 `KILL`；
  - 连接前/查询前的 worker 会检查 cancel；旧结果永不更新新树。
- 4.1.2 的 stale token 丢弃、失败双击重试、空表提示继续生效。

## 验证摘要

```text
v4.1.3 全量：主仓 2331 passed, 50 skipped, 1 xfailed, 0 failed（27:07）；
  tag worktree 补跑 4 次（2330 passed, 51 skipped, 1 xfailed）：第 2 次 25:57、
  第 4 次 26:42、第 5 次 31:59、第 6 次 30:51 均 0 failed；
  第 3 次仅 test_memory_stability 非 GUI 内存阈值失败（隔离复跑通过）。
  最后连续 3 次（worktree 第 4/5/6 次）均 0 failed
新增/更新 tests/test_object_tree_state.py：列名搜索、当前连接范围、
  分批渲染、cancel(Event+KILL) 等
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
完整安装（4.1.3 clean）：真实安装器 10 项全 PASS（21.99s）
完整升级（4.1.2 → 4.1.3）：真实安装器 11 项全 PASS（35.09s，
  升级后 DisplayVersion=4.1.3）
发布校验：PASS（未签名 WARN 1）
架构门禁：OK（main_window 4447/4500，object_tree ≤1700）
i18n 门禁：0 条硬编码 UI 中文
英文截图基线：11 张（无视觉基线变化）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.1.3.exe` | 63,362,511 B | `05A20CCD198C3C35A019317E14C038B1E0D6F6E00F3E670FA5350B3D1D407CA5` |
| `dist/release/LightDB-Studio-4.1.3-win64.zip` | 88,190,188 B | `474946B464D3A342232B9D392582D7A4A083631A782A2E41FFF2D0401C311D0F` |
| `dist/release/lightdb_studio-4.1.3-py3-none-any.whl` | 1,721,035 B | `4F99D5C3C1912E6360DCA5C99C87382FBCA57AC6382FE9475E601AE9D1FE2149` |

安装包仍为 **未签名 beta**；SHA256 以 `dist/release/SHA256SUMS` 与下载页为准。

## 仍未完成 / 边界

- **4.1.2 的连续 3 次全量已补齐**（2026-12-28）：第 1 次 2327 passed/50
  skipped；在 v4.1.2 tag worktree 补跑第 2/3 次各 2326 passed/51 skipped，
  均 0 failed（多 1 个 8898 服务不可用的环境 skip）。4.1.3 按实际结果另记。
- **4.1.3 全量**：共 6 次完整运行；5 次 0 failed（主仓 2331/50，tag
  worktree 4 次 2330/51，多 1 个 8898 不可用 skip），另 1 次仅非 GUI
  `test_memory_stability` 阈值波动失败（隔离复跑通过）。最后连续 3 次
  （worktree 第 4/5/6 次）均 0 failed；6 次均无 GUI 失败。
- **完整安装/升级（2026-12-28 补验通过）**：真实安装器 clean 安装与
  4.1.2 → 4.1.3 覆盖升级均 PASS（安装、开始菜单、HKCU 卸载项、
  `--smoke`、静默卸载及清理；升级后 DisplayVersion=4.1.3）。此前 Error 5
  的根因是工作区根目录带 Low Mandatory Level，安装包继承 Low 标签；
  将测试副本用 `icacls /setintegritylevel M` 恢复 Medium 后运行，副本
  SHA256 与发布件一致，未修改发布产物。详见验收记录。
- **QTreeWidget → QAbstractItemModel 重写未做**：当前 500 表上限、异步
  分批/token 取消、列索引缓存已缓解瓶颈；500 表展开实测约 0.03s，
  没有证据显示必须重写，先保留。
- 列索引同步查询 `information_schema`（每连接一条）；极端多连接/大列集
  首次搜索可能有延迟；如测量证明需要，后续再放后台线程。
- socket 级取消适用于表清单 metadata worker；普通查询的取消仍走既有
  QueryWorker + KILL 路径（4.1.1 已验收）。
- 4.1.3 的真实桌面截图未重拍；4.1.2 的对象浏览器截图与交互见
  [GUI_ACCEPTANCE_V4.1.2_2026-12-25](GUI_ACCEPTANCE_V4.1.2_2026-12-25.md)。
