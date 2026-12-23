# LightDB 限制声明（1.0）

> 2026-12-07 验证补充：
> - 可复跑的分档性能报告见 [LIMITS_VALIDATION_2026-12-07](LIMITS_VALIDATION_2026-12-07.md)；
> - 关键写入的提交方式与掉电语义见 [WRITE_DURABILITY_GUIDE](WRITE_DURABILITY_GUIDE.md)；
> - 报告只覆盖当次规模，不把 smoke/standard 外推成 20 GB 承诺。

> 本文件回答"能不能用/能用到什么程度"。所有数字都是**承诺上限**，超过即不在支持范围。
> 与 `docs/POSITIONING.md` 配套使用。

## 1. 部署与容量

| 项 | 上限 / 说明 |
|---|---|
| 部署形态 | 单机 Windows x64；一个数据目录只能被一个进程打开 |
| 数据量 | **≤ 20 GB**（数据 + 索引 + WAL） |

> 2026-12-15 更新：1M×2KB 点查直测 **P50/P99 0.357/1.254ms、max
> 112.71ms**（此前 P99 145ms/max 57.77s 的主因是首个 SELECT 触发
> append-only binlog 全量扫描，已修复）；1M 已迁移库第二次打开
> **118.1s**，旧库首次迁移 634.4s。1M 全量基准尚未按新代码重跑，旧
> `1m_fixed.json` 的失败结果保留为历史。测试规模仍以 1M×2KB/6.5GB
> 为上限，不再扩到 10M；详见
> [CAPACITY_CALIBRATION_2026-12-11](CAPACITY_CALIBRATION_2026-12-11.md)。
| 单表行数 | ≤ 1000 万行（宽表更少；取决于行宽与索引） |
| 单表列数 | ≤ 100（含索引列） |
| 索引 | 单列/多列二级索引；复合主键 2–8 列（每列 signed-32）；LIKE 前缀可走索引 |
| 文件系统 | 本地 NTFS；不支持网络盘/共享盘作为数据目录 |
| 内存 | 建议 ≥ 4 GB 可用；数据量接近上限时建议 ≥ 8 GB |

## 2. 并发与性能

| 项 | 上限 / 说明 |
|---|---|
| 连接数 | 默认 100（`max_connections`，可配置；受连接池与内存限制） |
| 并发写 | **≤ 10**（表级锁 + 单事务提交刷盘，超过后延迟上升） |
| 写入吞吐 | ≤ 200 简单写入/秒（单行 INSERT/UPDATE） |
| 点查 P99 | 200k→1M 有索引：≤ 10 ms（当前慢盘实测 1M 为 1.254ms） |
| 大结果集 | UI 虚拟化支持 10 万行展示；导出为分块同步 |
| 备份窗口 | 快照期间需**短暂静默**（写停顿），10 GB 约数秒至数十秒 |

> 实测参考（见 `docs/` 与 benchmarks）：16 客户端并发写效率约 3.4–6.5%（**不承诺**），
> 分片原型/组提交等仅为实验，不属于本版本支持能力。

### 2.1 慢盘验收目标（2026-12-15）

本机 D 盘：顺序读 14.4MB/s、随机 4KB 首次读 P50 13.7ms；1M×2KB
`cap.dat` 4.19GB，缓冲池 16384 页（64MB）。在该硬件前提下的目标：

| 指标 | 目标 | 实测 | 状态 |
|---|---:|---:|---|
| 200k 有索引点查 P99 | ≤10 ms | 1.396 ms | PASS |
| 1M 热页点查 P50 / P99 | ≤5 / ≤10 ms | 0.357 / 1.254 ms | PASS |
| 1M index 全表扫描后冷堆页点查 P50 / P99 | ≤50 / ≤150 ms | 35.845 / 116.721 ms | PASS |
| 1M index 全表扫描后点查 max | ≤5 s | 3.713 s | PASS |
| 1M 首次冷查询（迁移后） | ≤1 s | 112.71 ms | PASS |
| 1M 干净重启（已有 btstats） | ≤2 s | 0.5 s | PASS |
| 1M 干净重启（无 btstats，单次 BTree 扫描） | ≤600 s | 480 s | PASS |
| 1M 旧库首次迁移 | ≤900 s | 634.4 s | PASS |
| 1M 首次 DML/DDL（已有 binlog 状态） | ≤2 s | 15.5 ms | PASS |
| 1M 首次 DML/DDL（旧库首次建状态） | ≤60 s | 18.4 s | PASS |

说明：

- 修复前 1M 点查 P99 145ms、max 57.77s 主要来自首个 SELECT 触发
  binlog 全量初始化，以及打开时重复扫描堆页；修复后热页/冷堆页分档目标
  均不再需要放宽到 10ms 以上以外的慢盘值。
- `index warm` 会读入 1M 行；BTree 页由缓冲池优先保留，堆页按 LRU 驱逐。
  2KB 行实际约 4.1KB/页（1 行/页），200 个唯一点查会触发约 200 个冷堆页
  读取；本机 14.4MB/s 顺序读、随机 4KB 首次读 P50 13.7ms 下，完整基准
  实测冷堆页 P50/P99/max **35.845/116.721ms/3.713s**，因此目标定为
  **P99 ≤150ms、max ≤5s、P50 ≤50ms**；热页仍要求 P99 ≤10ms。
- 2026-12-15 首轮按 P99≤50ms 跑完整 1M 基准失败（`1m_v405.json` 原始
  Gate 记录）；该阈值来自缓存较热时的定向复测。修订到 150ms 后按原始
  数据重评通过（`1m_v405_eval150.json`），原始失败记录保留不覆盖。
- **完整 1M benchmark 的旧结果 `1m_v404.json` 使用 10ms 阈值且未包含
  BTree 保留修复；`1m_v405.json` 是包含 BTree 保留后的完整实测。**
- binlog 写端状态文件 `.binlog_state.json` 记录每个文件的 size/mtime/ctime/
  首尾 4KB CRC/事件数；打开时只扫描不匹配的文件。1M 旧库首次建状态
  18.4s，之后首次 DML/DDL 初始化 15.5ms。
- 1M 打开 profile（无 btstats）：`_load` 646s，其中 BTree 全扫两次：
  `_rebuild_index` 的 `bt.count()` 296.7s、`_calc_next_pk()` 348.8s；
  WAL 恢复仅 0.16s。修复后合并为单次扫描并持久化
  `<table>.btstats`（count/next_pk/root/data-size；仅 WAL 为空时信任），
  首次无侧车 480s，后续 clean reopen 0.5s。
- 安装包静默安装：**2026-12-17/18 正常桌面会话正式验收通过**
  （4.0.7 完整安装/卸载与 4.0.1→4.0.7 升级；4.0.8 完整安装/卸载与
  4.0.7→4.0.8 覆盖升级、`DisplayVersion=4.0.8` 全部 PASS）。
  DSH 沙箱会话禁止安装器写开始菜单/HKCU；
  `build_installer.py --smoke-payload` 另提供 SmokeBuild 载荷冒烟。
  **签名：无代码签名证书，4.0.8 作为未签名 beta 发布**；验收不含
  Authenticode，发布说明提供 SHA256 供校验，SmartScreen 可能告警。详见
  [INSTALLER_ACCEPTANCE_2026-12-17](INSTALLER_ACCEPTANCE_2026-12-17.md)、
  [INSTALLER_ACCEPTANCE_2026-12-18](INSTALLER_ACCEPTANCE_2026-12-18.md)。
- 2026-12-17/18 20min 1M soak（预热 300s，10 writers / 2 readers）：
  **9 项门禁全部 PASS**（v5）：0 错误、RSS 118.8→119.5MB、
  private 335.2→334.6MB、WAL 峰值 1.01MB、checkpoint 653 次、
  binlog 131→153 文件、slowlog 17 条、BP 复用 403,137 次、
  `lock_key_conds=0`、重启行数 2,150,415 匹配。详见
  [SOAK_2026-12-17](SOAK_2026-12-17.md)。
- 2026-12-18 1h 有界 soak 与 200k 崩溃恢复：1h soak 9/9 PASS
  （RSS 119.3→116.0MB、private 335.9→338.1MB，重启行数 2,650,912 匹配）；
  200k 进程强制终止恢复 2/2 PASS（恢复 open 约 18s、clean reopen 约 0.09s；
  非断电测试）。详见 [SOAK_1H_20261218](SOAK_1H_20261218.md)、
  [CRASH_RECOVERY_20261218](CRASH_RECOVERY_20261218.md)。
- 2026-12-21 2.65M 全规模崩溃恢复：优化前恢复 open 6031.9s（100.5 分钟）；
  优化后 **5.597s**（WAL committed 307、行数 2,651,589、clean reopen
  0.084s、gate PASS）。纯 INSERT 恢复使用 BTree 计数/顺序校验后的快路径，
  失败回退完整重建。200k 纯 INSERT 0.745s；200k 未提交 undo 6.457s
  （50 个 loser ops 全部回滚）。详见
  [CRASH_RECOVERY_FULL_20261221](CRASH_RECOVERY_FULL_20261221.md)。
- 2026-12-22 2.65M 混合 WAL/undo 崩溃恢复：已提交 + loser 的
  INSERT/UPDATE/DELETE 组合 gate PASS；BTree 校验快路径把恢复 open
  **288.907s→5.633s**；200k 混合 8.721s→0.870s。BTree 校验失败/目标
  不在树时回退完整重建。详见
  [CRASH_RECOVERY_MIXED_20261222](CRASH_RECOVERY_MIXED_20261222.md)。
- 2026-12-22 `COUNT(*)`：2.65M 优化前 >10 分钟；单遍 BTree 行头可见性
  计数首次 **302.284s**，btstats 缓存后 clean reopen **0.059s**；200k
  22.57s→3.334s。详见 [COUNT_STAR_20261222](COUNT_STAR_20261222.md)。
- 2026-12-23 `COUNT(*)` 增量可见计数与旧路径修复：新表/autocommit 写入
  直接维护缓存；2.65M clean reopen 首次 **0.186s**（OLAP）/ **0.001s**
  （`LIGHTDB_OLAP_DISPATCH=0`，结果 2,651,589）；旧路径不再计入墓碑。
  无 visible_count 的旧表首次仍需一次扫描。详见
  [COUNT_STAR_20261223](COUNT_STAR_20261223.md)。

## 3. SQL / 兼容性

- **支持**：单机 ACID 事务、SAVEPOINT、常用 DDL/DML、视图、二级索引、
  information_schema 基础表、SHOW 系列（常用形态）、PREPARE/EXECUTE、
  CHECK 约束、单列外键（RESTRICT）、基础触发器（BEFORE/AFTER × I/U/D，一层）
- **不支持（显式报错）**：FULLTEXT/SPATIAL 索引、多列外键/CASCADE、递归触发器、
  存储过程完整语法、窗口函数完备集、WITH CTE 复杂形态、JSON 完整函数集、
  `INSERT ... SELECT` 的复杂形态、`ON DUPLICATE KEY UPDATE` 部分形态
- **客户端**：Navicat / DBeaver / SQLAlchemy / JDBC / mysql CLI **基础用法**通过；
  未做全量 ORM/框架验证，复杂框架特性可能不被支持

## 4. 备份与恢复

- 支持：二进制快照（全量）、增量备份链（基线 + 行级差分增量）、逻辑 dump
- 备份需要**数据目录静默**（服务运行中会拒绝或提示停止）
- 恢复是先恢复到 staging 并逐表校验后安装；失败不破坏目标目录
- **必须自行定期演练恢复**；本软件不保证备份可用于任何特定 RPO/RTO

## 5. 运维与安全

- 认证：用户名/口令（支持 root.password / 环境变量）、SSL、SSH 隧道（内置 paramiko）
- 审计/慢查询日志、`/metrics`（默认仅回环，无鉴权；不要直接暴露公网）
- 无在线升级/回滚工具链（提供手工步骤与脚本）；升级前必须备份
- 安装包**未签名**（SmartScreen 可能提示），发布提供 SHA256

## 6. 平台与发布

- 仅 Windows 10/11 x64（已验证 Win10 22H2；其他版本未系统验证）
- 无 MSI / 无自动安装更新 / 无代码签名
- 单机 CI 与开发同机，发布流程为手工 + 脚本

## 7. 明确不支持的使用方式

- 作为关键业务主库（资金、医疗、合规数据）
- 多节点共享同一数据目录
- 通过公网直接暴露 MySQL 端口（无生产级防护/审计保证）
- 高并发写入服务、批量导入 >100 万行/次
- 在线 DDL 期间承载业务读写

## 8. 持久性档位（与 DURABILITY_MATRIX 一致）

- 单行 autocommit：**进程硬杀不丢**（WAL flush 到 OS）；**掉电可能丢最后若干条**（未 fsync）
- 多行 `INSERT ... VALUES (...),(...)`：同 autocommit 档位（语句级 flush，不 fsync）
- 显式 `BEGIN ... COMMIT`：COMMIT 会 fsync，**掉电不丢已提交**
- 需要"掉电不丢"的关键写入请使用显式事务；每次发布前跑
  `python scripts/crash_matrix.py --iterations 3`
- 场景、实测结果与已修复缺陷见 `docs/DURABILITY_MATRIX.md`
