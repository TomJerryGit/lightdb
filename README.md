# LightDB Studio

**纯 Python 实现的 MySQL 兼容数据库引擎 · 桌面 Studio · Web 管理台**  
免费、轻量、本地优先，面向学习、个人项目和小团队内部工具。

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB.svg)]()
[![Version](https://img.shields.io/badge/version-4.6.0-blue.svg)]()
[![Status](https://img.shields.io/badge/status-beta-orange.svg)]()
[![License](https://img.shields.io/badge/license-MIT-green.svg)]()
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0078D4.svg)]()

**[最新发布](https://github.com/TomJerryGit/lightdb/releases/latest)** ·
[发布说明](docs/RELEASE_NOTES_4.6.0.md) ·
[发布验收](docs/RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md) ·
[更新日志](CHANGELOG.md) ·
[快速开始](#-快速开始) ·
[文档地图](#-文档地图)

![LightDB Studio 4.6.0 主窗口](docs/screenshots/gui_acceptance/v4.6.0_pkg_main.png)

## 📌 项目简介

LightDB 是一个**免费、轻量、本地优先**的 MySQL 兼容数据库与管理工具。整个项目用 Python
写就，一个仓库提供四种使用方式：

- **LightDB 引擎**：纯 Python 的 MySQL 兼容数据库，带 WAL 事务、索引、权限、审计、慢查询、
  备份与恢复。
- **LightDB Studio**：PySide6 桌面工作台，覆盖对象浏览、SQL 开发、数据编辑、表设计、备份与
  多种数据库工具。
- **Web 管理台**：FastAPI 后端 + 浏览器界面，与桌面端共用业务层。
- **Python 集成**：发布 wheel、`lightdb-server` / `lightdb-studio-web` 入口与可嵌入的最小示例。

数据、配置与备份都在本机；核心功能不依赖云服务，也没有遥测。

> ⚠️ **适用定位**：LightDB 是 **beta 级本地/单机工具**，适合学习、个人项目、内部小工具与
> 单机应用，**不适合资金、医疗、合规等关键业务**，也不承诺 HA、SLA、在线升级或热备份。
> 完整边界见 [LIMITS](docs/LIMITS.md) 与 [POSITIONING](docs/POSITIONING.md)。

## 🧭 为什么选择 LightDB

- **一个仓库体验完整链路**：引擎 + 桌面端 + Web + Python 包都在同一个项目里。
- **MySQL 线协议子集**：`pymysql`、SQLAlchemy、mysql-connector、JDBC Connector/J 的基础用法
  已经验证；现有客户端可以连接，学习 MySQL 时也无需另装 MySQL 服务。
- **桌面工作台不是“壳”**：对象浏览器、SQL 编辑与执行、结果处理、数据编辑、表设计、备份恢复
  与健康检查都是可操作的功能。
- **发布过程有据可查**：每个版本公开测试计数、安装/升级验收、真实桌面验收与产物 SHA256；
  不支持什么同样写在仓库里。

## ✨ 功能亮点

### 🖥 LightDB Studio 桌面工作台

- **对象浏览器**
  - 连接 / 分组 / 数据库 / 表 / 列 / 索引 / 触发器 / 存储过程 / 函数 / 事件分层浏览。
  - 表清单与表结构后台加载；刷新保持展开、选择、滚动与过滤状态；搜索范围 chip 可在
    表名 / 列名间切换，并可勾选“仅当前连接”；当前连接与活动数据库节点高亮。
  - 拖拽表或列生成 SQL；右键建表、设计、导入导出、删除等；支持按分组筛选、过滤计数与回车
    打开首匹配。
  - 单次最多渲染 1000 张表，更大的库使用过滤 / 搜索定位。
- **SQL 工作区**
  - 多标签 SQL 编辑器：语法高亮、自动补全（`Ctrl+Space`）、查找/替换、跳转行、注释、
    复制/移动行。
  - 查询上下文栏统一展示连接 / 数据库 / 环境，并提供执行、执行选中、执行当前语句、
    EXPLAIN、取消、格式化；数据库列表后台加载，加载中 / 失败有明确状态。
  - 查询标签显示 `●` 未保存 / `▶` 运行中；关闭前提供保存 / 放弃 / 取消，运行中的标签拒绝
    直接关闭。
  - 后台执行、超时与取消；错误分类、错误码 / SQLSTATE 与出错位置定位。
  - 查询历史、SQL 片段库、查询构建器。
- **结果区**
  - 统一空 / 加载 / 就绪 / 消息 / 错误五态；显示结果来源（连接 / 数据库）与结果行数。
  - 类型感知排序、列过滤、值详情、列可见性、整块复制。
  - 单一导出菜单提供 CSV / JSON / SQL 全部结果导出，仅就绪且有列时可用；大结果集自动
    切换虚拟化视图，并支持“加载更多”。
  - 错误页保留错误码、SQLSTATE、完整报文与 SQL 原文，可一键复制。
- **数据与表工具**
  - 数据编辑器：表格内编辑、新增 / 删除记录、分页、提交 / 回退、测试数据生成。
  - 表设计器，CSV / XLSX / JSON 导入，CSV / XLSX 导出，快照 / 备份中心。
  - 环境管理（开发 / 测试 / 预发 / 生产）与危险操作确认、只读保护。
- **效率与入口**
  - `Ctrl+K` 命令面板：按 常用 / 最近 / 操作 / 表 / 导航 / 连接 分区，支持中英文、关键词、
    快捷键与单击执行；最近使用跨重启保留（最多 5 条）。
  - 四套主题（深色 / 浅色 / Navicat 风格 / 高对比度）与中英文界面。
- **更多内置工具**（成熟度不一，部分为 beta / 实验功能，以界面与文档为准）
  - 历史、SQL 片段、开发者工具箱、AI 对话 / Agent（OpenAI / Claude / 本地 Ollama）、
    数据对比、数据质量、健康度 / 性能监控、图表 / ER 图 / 数据血缘、报表、计划任务、
    审计查看、迁移向导、数据脱敏、协作、目录与插件面板。

### 🗄️ LightDB 引擎

- **协议与 SQL**：MySQL 线协议；常用 DDL / DML、单机 ACID 事务、SAVEPOINT、视图、二级索引、
  CHECK、单列外键（RESTRICT）、基础触发器、`information_schema`、`SHOW`、
  `PREPARE / EXECUTE`。
- **存储与持久性**：WAL + 崩溃恢复；显式 `COMMIT` 做 fsync，autocommit 掉电可能丢失最后
  若干条（见 [DURABILITY_MATRIX](docs/DURABILITY_MATRIX.md)）。6 场景崩溃矩阵 18/18 PASS。
- **备份与恢复**：全量二进制快照、增量备份链、逻辑 dump；恢复先进入 staging 并逐表校验；
  每日备份 + 校验 + 保留、每周恢复演练（[BACKUP_AUTOMATION](docs/BACKUP_AUTOMATION.md)）。
- **安全**：默认只监听 `127.0.0.1`；新数据目录生成随机 root 口令；支持用户名 / 口令、权限
  矩阵、SSL、SSH 隧道、审计日志与慢查询日志。
- **复制**：beta、单向的 append-only binlog 复制（DML / DDL、位点续传、轮转、严格提交），
  详见下文“复制支持边界”。
- **规模边界**：≤ 20 GB、单表 ≤ 1000 万行 / 100 列、默认 100 连接、≤ 10 并发写；
  详见 [LIMITS](docs/LIMITS.md)。

### 🌐 Web 控制台与 Python 集成

- **Web 管理台**：FastAPI 后端、JWT 认证、浏览器界面，共享桌面端 core 业务层；能力对照见
  [WEB_GUI_PARITY](docs/WEB_GUI_PARITY.md)。
- **Python 包**：发布 wheel 包含引擎、Studio / Web 代码与 `lightdb-server`、
  `lightdb-studio`、`lightdb-studio-web` 入口；适合集成、自动化与二次开发。
- **嵌入示例**：[examples/embedded](examples/embedded/README.md) 展示如何把 LightDB 引擎
  加载进 Python 程序。
- **CLI**：`python -m lightdb.tools.cli`（MySQL 协议客户端），以及备份 / 恢复 / 诊断等脚本。

## 🖼️ 界面预览

| 结果区：来源、状态与单一导出菜单 | 对象浏览器：列名搜索与范围 chip |
|---|---|
| ![结果区](docs/screenshots/gui_acceptance/v4.6.0_pkg_result_context.png) | ![列名搜索](docs/screenshots/gui_acceptance/v4.6.0_pkg_scope_columns.png) |
| **错误态与结果来源** | **Ctrl+K 命令面板最近使用** |
| ![错误态](docs/screenshots/gui_acceptance/v4.6.0_pkg_error_state.png) | ![最近使用](docs/screenshots/gui_acceptance/v4.6.0_pkg_recents.png) |

以上为打包版 4.6.0 的真实桌面截图（Windows 10/11，浅色 Navicat 风格主题）。

## 🚀 快速开始

> 平台：**Windows 10/11 x64**；从源码运行需要 Python 3.8+（推荐 3.11）。

### 方式一：安装桌面端（推荐）

1. 打开 [最新 Release](https://github.com/TomJerryGit/lightdb/releases/latest)。
2. 下载并运行 `LightDB-Studio-Setup-4.6.0.exe`，或解压 `LightDB-Studio-4.6.0-win64.zip`
   后运行 `LightDB-Studio.exe`。
3. 启动 Studio，新建连接，填入 LightDB（或 MySQL 兼容）服务端的地址、端口、用户名和口令。

> 桌面端是客户端：如果还没有可连接的数据库，请按下面方式启动本地 LightDB 服务端，或连接已有的
> MySQL 服务。安装包为**未签名 beta**，SmartScreen 可能提示；请核对
> [发布说明](docs/RELEASE_NOTES_4.6.0.md) 中的 SHA256。

### 方式二：本地一键 Demo（从源码）

```powershell
git clone https://github.com/TomJerryGit/lightdb.git
cd lightdb
python -m pip install -e ".[all]"
.\run_studio.cmd
```

`run_studio.cmd` 会自动在 `127.0.0.1:8899` 启动单进程本地服务端（数据目录 `data_demo`），
并启动 Studio；关闭 Studio 不会自动停止后台服务，脚本会打印停止命令。

> 一键脚本使用 `--allow-empty-password`，**仅用于本机演示**；不要把该参数用于暴露到网络的
> 服务器。默认安全模式见下文“安全默认值”。

### 方式三：本地 LightDB 服务端（wheel / 源码）

从 Release 下载 wheel 后：

```powershell
python -m pip install lightdb_studio-4.6.0-py3-none-any.whl
lightdb-server --mode single --host 127.0.0.1 --port 8899 --data-dir data_demo
```

首次启动会生成随机 root 口令并写入 `<data_dir>/root.password`，使用该口令连接即可。
本地临时演示才可加 `--allow-empty-password`。源码方式将 `lightdb-server` 换成
`python -m lightdb.main`。

### 方式四：Web 控制台

源码安装 `[all]` 依赖后：

```powershell
python -m web.start
# 默认 http://127.0.0.1:8080
```

也可使用入口 `lightdb-studio-web`（需要 Web 可选依赖）。默认只监听回环地址。

### 常用快捷键

| 快捷键 | 动作 |
|---|---|
| `F5` | 执行当前 SQL |
| `Ctrl+E` | 对当前 SQL 执行 EXPLAIN |
| `Ctrl+K` | 打开命令面板 |
| `Ctrl+N` | 新建查询标签 |
| `Ctrl+W` | 关闭当前标签（未保存时弹出保存 / 放弃 / 取消） |
| `Ctrl+Shift+F` | 格式化 SQL |
| `Ctrl+Alt+F` | 聚焦对象浏览器过滤框 |
| `Ctrl+Space` | 手动触发 SQL 自动补全 |

更多快捷键与错误码对照见 [用户指南](docs/USER_GUIDE.md)；指南中部分章节成文于 4.0 阶段，
最新行为以 [4.6.0 发布说明](docs/RELEASE_NOTES_4.6.0.md) 与 [CHANGELOG](CHANGELOG.md) 为准。

## 🆕 当前版本：v4.6.0

4.6.0 聚焦“对象浏览器、结果区、上下文栏与命令面板收尾”：

- **对象浏览器**：搜索范围 chip 切换表名 / 列名与“仅当前连接”；当前连接与活动数据库
  节点加粗并显示强调色。
- **结果区**：统一空 / 加载 / 就绪 / 消息 / 错误状态，显示结果来源与行数；CSV / JSON /
  SQL 导出收口为单一菜单，仅就绪且有列时启用。
- **上下文栏**：数据库列表后台加载，加载中 / 失败有独立状态；按连接缓存，过期响应丢弃。
- **命令面板**：最近使用跨重启持久化（最新在前、去重、最多 5 条），旧配置兼容。

发布说明：[v4.6.0](docs/RELEASE_NOTES_4.6.0.md) ·
发布验收：[RELEASE_ACCEPTANCE_4.6.0](docs/RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md) ·
实现复盘：[GUI_ACCEPTANCE_V4.6.0](docs/GUI_ACCEPTANCE_V4.6.0_2026-12-31.md) ·
完整历史：[CHANGELOG](CHANGELOG.md)

| 版本 | 主题 |
|---|---|
| [v4.6.0](docs/RELEASE_NOTES_4.6.0.md) | 对象浏览器、结果区、上下文栏与命令面板收尾 |
| [v4.5.0](docs/RELEASE_NOTES_4.5.0.md) | 查询工作区上下文与入口收口 |
| [v4.4.0](docs/RELEASE_NOTES_4.4.0.md) | 设计系统与主窗壳层（里程碑一） |
| [v4.3.0](docs/RELEASE_NOTES_4.3.0.md) | 对象浏览器异步化与渲染上限 500 → 1000 |
| [v4.2.0](docs/RELEASE_NOTES_4.2.0.md) | 对象浏览器模型层重写（QTreeView + 模型） |

后续计划见 [GUI 路线图](docs/GUI_ROADMAP_2026-12-23.md)；下一版本尚未发布。

## ✅ 验证与质量

4.6.0 发布前（2026-12-31）在最终代码上完成：

- 连续 3 次全量测试：**2450 passed / 50 skipped / 1 xfailed / 0 failed**
  （36:17 / 37:02 / 35:24）。
- 真实安装器：clean 安装 10/10 PASS；4.5.0 → 4.6.0 升级 11/11 PASS。
- 打包版 4.6.0 真实桌面验收通过；日志与截图见
  [发布验收](docs/RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md)。
- 发布校验 PASS=14 FAIL=0（未签名 WARN=1、SKIP=2）；wheel 在隔离环境安装后入口可用。
- 对外宣称与复核入口：

  - **定位**：[LIMITS](docs/LIMITS.md) 与 [POSITIONING](docs/POSITIONING.md) 明确了适用与不适用范围；本项目是本地优先的 beta 工具，不用于关键业务。<!-- claim:C-00 -->
  - **持久性**：6 场景崩溃矩阵 18/18 PASS；显式 COMMIT fsync，autocommit 掉电可能丢尾部（[DURABILITY_MATRIX](docs/DURABILITY_MATRIX.md)）。<!-- claim:C-02 -->
  - **备份自动化**：每日备份 + 校验 + 保留、每周恢复演练；计划任务已实机验证（[BACKUP_AUTOMATION](docs/BACKUP_AUTOMATION.md)）。<!-- claim:C-12 -->
  - **客户端兼容**：pymysql / SQLAlchemy / mysql-connector / **JDBC Connector/J** 通过；Navicat 10 手工试用（未系统验收；[CLIENT_COMPATIBILITY](docs/CLIENT_COMPATIBILITY.md)）。<!-- claim:C-03 -->
  - **CI 门禁**：0 failed + 用例数下限 2000 + skip ≤ 8% + benchmark + GUI perf + packaging（自托管 runner；基线见 [CI_BASELINE](docs/CI_BASELINE.md)）。<!-- claim:C-01 -->
  - **发布**：安装包 `LightDB-Studio-Setup-4.6.0.exe`、便携 zip 与 wheel（未签名，SHA256 见 [发布说明](docs/RELEASE_NOTES_4.6.0.md)）。<!-- claim:C-05 -->

## ⚠️ 适用边界与安全

- **不是生产数据库**：不提供 HA、自动故障切换、多主 / 集群、分布式事务，也不承诺 SLA；
  不要用于资金、医疗、合规等关键业务数据。
- **规模上限**：单机 Windows x64；数据目录 ≤ 20 GB、单表 ≤ 1000 万行 / ≤ 100 列、默认
  100 连接、≤ 10 并发写；备份需要短暂静默，无在线 DDL / 热备份 / 在线升级。
- **复制是 beta、单向能力**：适合开发 / 测试与单主单从演练，不用于生产写入（见下文）。
- **MySQL 兼容的是子集**：不是 MySQL 的替代品，不保证复杂 ORM / 框架零改动迁移。
- **安装包未签名**：SmartScreen 可能提示，发布提供 SHA256 供核对。
- 详细限制与验证数据见 [LIMITS](docs/LIMITS.md)、[POSITIONING](docs/POSITIONING.md)、
  [ENGINE_CONSTRAINTS](docs/ENGINE_CONSTRAINTS.md)。

### 🔐 安全默认值

- 服务端默认只监听 `127.0.0.1`；新数据目录生成随机 root 口令并写入
  `<data_dir>/root.password`。
- `--allow-empty-password` 是显式的本地演示降级，**不要用于网络暴露的服务**。
- Web 默认只监听回环地址；JWT 密钥来自环境变量 / 持久化文件 / 进程随机值，不硬编码。
- 不要把 MySQL 端口或 `/metrics` 直接暴露到公网；对外部署请使用 TLS / 反向代理与强口令。
- 安全清单与威胁模型见 [SECURITY_BASELINE](docs/SECURITY_BASELINE.md)、
  [SECURITY_MATRIX](docs/SECURITY_MATRIX.md)。

### 🔁 复制支持边界（beta）

复制当前是 **beta、单向（主 → 从）** 能力：主库写入真正的 **append-only binlog**（带
**CRC32** 校验与真实字节位点），支持 DML / DDL 复制、跨文件 **轮转**、`START SLAVE` /
`STOP SLAVE` / `CHANGE MASTER TO` 与从库持久位点续传；默认采用严格提交，**binlog 写失败即
拒绝提交**。当前仍未实现 **GTID**、**半同步**、复制过滤 / 多通道与 `binlog.index`；仅建议用于
开发 / 测试、单主单从演练，不要承载生产写入。

## 📚 文档地图

| 主题 | 推荐阅读 |
|---|---|
| 最新发布 | [v4.6.0 发布说明](docs/RELEASE_NOTES_4.6.0.md) · [发布验收](docs/RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md) · [里程碑验收与复盘](docs/GUI_ACCEPTANCE_V4.6.0_2026-12-31.md) · [更新日志](CHANGELOG.md) |
| 开始使用 | [用户指南与快捷键](docs/USER_GUIDE.md) · [部署指南](docs/DEPLOYMENT.md) · [嵌入式最小示例](examples/embedded/README.md) |
| 定位与边界 | [POSITIONING](docs/POSITIONING.md) · [LIMITS](docs/LIMITS.md) · [ENGINE_CONSTRAINTS](docs/ENGINE_CONSTRAINTS.md) |
| 引擎与架构 | [ARCHITECTURE_v4](docs/ARCHITECTURE_v4.md) · [API_REFERENCE](docs/API_REFERENCE.md) |
| 备份与持久性 | [BACKUP_RESTORE_GUIDE](docs/BACKUP_RESTORE_GUIDE.md) · [BACKUP_AUTOMATION](docs/BACKUP_AUTOMATION.md) · [INCREMENTAL_BACKUP](docs/INCREMENTAL_BACKUP.md) · [DURABILITY_MATRIX](docs/DURABILITY_MATRIX.md) |
| 客户端与 Web | [CLIENT_COMPATIBILITY](docs/CLIENT_COMPATIBILITY.md) · [WEB_GUI_PARITY](docs/WEB_GUI_PARITY.md) |
| 安全 | [SECURITY_BASELINE](docs/SECURITY_BASELINE.md) · [SECURITY_MATRIX](docs/SECURITY_MATRIX.md) · [RELEASE_SIGNING](docs/RELEASE_SIGNING.md) |
| 质量与路线 | [CI_BASELINE](docs/CI_BASELINE.md) · [CLAIMS](docs/CLAIMS.md) · [AUDIT_CLOSURE](docs/AUDIT_CLOSURE.md) · [GUI 路线图](docs/GUI_ROADMAP_2026-12-23.md) |
| 历史记录 | [旧版 README 归档](docs/README_ARCHIVE.md) · [AUDIT_REPORT](docs/AUDIT_REPORT.md) |

> 部分深度文档成文于 4.0 / 4.3 阶段；当前版本的能力与边界以最新
> [发布说明](docs/RELEASE_NOTES_4.6.0.md) 和 [更新日志](CHANGELOG.md) 为准。

## 🤝 反馈与贡献

- 遇到 Bug 或有功能建议，请提交 [GitHub Issue](https://github.com/TomJerryGit/lightdb/issues)。
- 欢迎 Pull Request；提交前请运行相关测试与 README 中提到的门禁（`scripts/check_docs.py`、
  `scripts/check_claims.py` 等）。
- 本项目按 **MIT License** 发布（见 [LICENSE](LICENSE)），按“现状”提供、不附带担保；
  维护为 best-effort，无 SLA。**请自行定期备份并演练恢复。**

## English overview

LightDB is a free, local-first, pure-Python MySQL-compatible database engine packaged with
a desktop workbench (LightDB Studio, PySide6) and a Web console (FastAPI). It targets
learning, personal projects, internal tools, and single-machine applications; it is **not**
intended for business-critical production databases.

- **Desktop Studio**: object browser, multi-tab SQL editor with a query context bar,
  result grid, table designer / data editor, backup center, `Ctrl+K` command palette,
  and built-in tools.
- **Engine**: MySQL wire-protocol subset, WAL transactions, crash recovery, backups,
  privileges, audit and slow-query logs.
- **Web / Python**: browser console, `lightdb-server` / `lightdb-studio-web` entry points,
  a wheel, and an embedded example.
- Latest release: [v4.6.0](docs/RELEASE_NOTES_4.6.0.md); quality evidence:
  [release acceptance](docs/RELEASE_ACCEPTANCE_4.6.0_2026-12-31.md).
  Detailed documentation is currently mostly in Chinese; start at the [docs map](#-文档地图).
