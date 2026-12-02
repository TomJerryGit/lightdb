# LightDB 安全基线（2026-12-01）

> 面向部署者：**威胁模型 → 默认值 → 部署清单 → 残余风险**。
> 配套自检脚本：[`scripts/security_check.py`](../scripts/security_check.py)
> （`python scripts/security_check.py --config config.json --data-dir data`）。
>
> 本文件不包含漏洞利用细节；完整审计报告在修复窗口内由维护者保管。

---

## 1. 适用范围与前提

LightDB 的定位是**单机、本地优先、单人/小团队**的 MySQL 兼容数据库，
不是多租户、公网或高可用产品（见 [POSITIONING](POSITIONING.md)、[LIMITS](LIMITS.md)）。

本基线假设：

- 数据库进程运行在**受信任的主机**上，主机 root/Administrator 被视为可信；
- 操作者能控制网络边界（防火墙/安全组/反向代理）；
- 备份存放在**与数据目录分离**的位置；
- 不承诺抵抗主机级攻击者、内存取证、供应链投毒或网络层 DoS。

**不适用**：公网直连、多租户 SaaS、跨组织共享、合规审计场景（需另行评估）。

---

## 2. 威胁模型

### 2.1 资产

| 资产 | 位置 | 泄露/破坏后果 |
|---|---|---|
| 数据文件 | `<data_dir>/*.dat`、`*.btroot`、WAL/binlog | 业务数据泄露或丢失 |
| root 口令 | `<data_dir>/root.password` | 数据库完全控制 |
| Web JWT 密钥 | env / `~/.lightdb_studio/web_secret` | 伪造任意角色 token |
| Web 初始口令 | `~/.lightdb_studio/web_admin.txt` | 管理端接管 |
| 连接配置（含库口令） | `LIGHTDB_WEB_CONNECTIONS_FILE` 指向的 JSON | 横向访问上游数据库 |
| 备份/快照 | `backups/`、`dist/release` | 历史数据泄露 |

### 2.2 角色与信任边界

| 角色 | 能力 | 边界 |
|---|---|---|
| 本机未授权用户 | 读文件/进程 | OS 文件权限（**Windows 上 0600 语义有限**） |
| MySQL 网络客户端（已认证） | SQL 执行、按权限受限 | executor 鉴权 + 连接准入 |
| MySQL 网络客户端（未认证） | 仅握手 | 握手前拒绝（白名单/连接上限） |
| Web 用户（已认证） | HTTP API、按角色受限 | JWT + `web/sqlpolicy.py` 语句分类 |
| Web 匿名 | `/health`、`/login`、`/metrics`（可选 token）、`/docs`（默认关闭） | 无数据面 |
| 复制对端 | 推送 binlog 事件 | MySQL 认证 + **可选 TLS**（CA 校验主库证书；`LIGHTDB_REPLICA_REQUIRE_TLS=1` 可强制）；未启用 TLS 时为明文（见 §5） |
| 更新源 | 提供安装包 | **无签名锚点**（见 §5） |

### 2.3 典型攻击面

1. **公网暴露的 MySQL 端口**：口令爆破、协议层 DoS、未授权元数据；
2. **Web 管理端**：JWT 伪造、越权 SQL、SSRF、任意文件读取/导出；
3. **本机文件**：`root.password`、`web_admin.txt`、连接配置；
4. **复制通道**：中间人或恶意主库向从库注入 DML/DDL；
5. **发布链**：未签名安装包 + 同源哈希的更新校验。

---

## 3. 安全默认值

| 项 | 默认值 | 说明 | 验证 |
|---|---|---|---|
| 监听地址 | `127.0.0.1` | 对外必须显式 `--host 0.0.0.0` | `python scripts/security_check.py` |
| root 口令 | 首次启动随机生成，写 `<data_dir>/root.password` | 旧空口令库自动迁移；日志不打明文 | 同上（`auth.root_password`） |
| 空口令 | 关闭；`--allow-empty-password` 显式降级 | 仅本地演示 | 同上（FAIL 项） |
| 连接上限 | `max_connections=100`、`max_conn_per_ip=20` | 单进程与多进程均生效（R0-03） | `tests/test_admission.py` |
| IP 白名单 | 关闭；启用后 fail-closed | 对外暴露时应启用 | `python scripts/security_check.py` |
| TLS | 关闭 | 对外暴露必须启用；启用时证书缺失即启动失败。**多进程 TLS 需显式 `ssl_cert`/`ssl_key`**（worker 自建上下文；自动生成证书仅单进程可用） | 同上（`tls.cert`） |
| 强制 TLS | 关闭（`require_secure_transport=false`） | 开启后明文连接在认证后返回 3159；需同时 `ssl_enabled=true` | `security_check.py`（`tls.required`）、`tests/test_wire_ssl.py` |
| 登录失败锁定 | 5 次/300s 窗口 → 锁 60s（`LIGHTDB_LOGIN_MAX_FAILURES` 等） | 多进程下每 worker 独立计数（近似）；0 可关闭 | `tests/test_login_hardening.py` |
| 单包上限 | 16MB（`LIGHTDB_MAX_PACKET` / 配置 `max_allowed_packet`，超限回 1153） | 不做 16MB 分包拼接 | 同上（`test_oversized_packet_is_rejected`） |
| Web 监听 | `127.0.0.1` | 对外需显式 `--host` + 反代/TLS | `web/start.py` |
| Web JWT 密钥 | env > `~/.lightdb_studio/web_secret`(0600) > 进程随机 | 不硬编码 | `tests/test_web_security.py` |
| Web 用户 | `LIGHTDB_WEB_USERS` / `--admin-password` / 自动随机 admin 文件 | 不内置默认账号 | 同上 |
| CORS | 显式白名单（默认本机两个源） | `*` 会被忽略 | 同上 |
| API 文档 | 默认关闭 | `LIGHTDB_WEB_DOCS=1` 开启（需反代/访问控制） | `tests/test_web_surface.py` |
| `/metrics` 鉴权 | 默认无 token | 设置 `LIGHTDB_WEB_METRICS_TOKEN` 后要求 Bearer / `X-Metrics-Token` | 同上 |
| 更新下载 | 远程仅 https（回环/显式放行例外） | 独立校验和 `LIGHTDB_UPDATE_SHA256` 设置后必须匹配 | `tests/test_updater_security.py` |
| 查询历史 | 按登录用户隔离（管理员全量） | 旧条目无 owner → 仅管理员可见 | `tests/test_web_history_isolation.py` |
| Web SQL 鉴权 | 按解析结果分类 query/write/ddl/dcl | 未知语句/多语句 fail-closed | `tests/test_web_authz.py` |
| 慢查询可见性 | 非 admin 仅本人 | 防跨用户 SQL 泄露 | `tests/test_web_hardening.py` |
| 复制状态文件 | 仅允许 `LIGHTDB_REPLICA_STATE` / `_DIR` | 防任意 JSON 读取 | 同上 |
| metrics 拉取 | 显式 URL 必须命中 `LIGHTDB_WEB_ALLOWED_HOSTS` | 禁重定向/代理 | 同上 |
| 审计日志 | 默认记录 DDL/DCL 等 | DCL 口令已脱敏（`IDENTIFIED BY` / `SET PASSWORD` / `PASSWORD()` → `***`） | `lightdb/security/audit.py`、`tests/test_audit_masking.py` |

---

## 4. 部署检查清单

### 4.1 部署前（必须全部通过）

```powershell
# 1) 自动自检：FAIL 必须为 0；--strict 时 WARN 也当作失败
python scripts/security_check.py --config config.json --data-dir data --strict

# 2) 配置与版本
python -m lightdb.main --check
python -m lightdb.main --version
```

- [ ] `net.host` 为 PASS（回环，或"对外 + TLS + 白名单"）；
- [ ] `auth.root_password` 为 PASS（未启用空口令）；
- [ ] `tls.cert` 为 PASS；
- [ ] `web.secret` / `web.users` 已显式配置（生产不要依赖自动生成文件）；
- [ ] 数据目录与备份目录**不在同一磁盘/同一账号可写范围**；
- [ ] 更新检查只走 https；如需独立校验，设置 `LIGHTDB_UPDATE_SHA256`（从发布说明/独立渠道核对）。

### 4.2 网络

- [ ] 默认只监听 `127.0.0.1`；确需对外时：
  - [ ] 启用 TLS（`ssl_enabled=true` + 证书/私钥）；
  - [ ] 启用 IP 白名单（`ip_whitelist_enabled=true` + 非空规则）；
  - [ ] 设置 `LIGHTDB_REQUIRE_SECURE_TRANSPORT=1`，拒绝明文客户端（3159）；
  - [ ] 防火墙仅放行必要来源；
  - [ ] 确认实际监听：`Get-NetTCPConnection -LocalPort 8888 -State Listen`。
- [ ] 跨主机复制启用 TLS（`LIGHTDB_REPLICA_TLS=1` + `LIGHTDB_REPLICA_TLS_CA`），
  主库加 `LIGHTDB_REPLICA_REQUIRE_TLS=1` 防降级；双向 TLS 用客户端证书；
- [ ] Web 端通过反向代理暴露时，代理层加 TLS 与访问控制，并限制 `/docs`；
- [ ] 不需要 API 文档时保持默认关闭；开启则必须加访问控制；
- [ ] 对外暴露前设置 `LIGHTDB_WEB_METRICS_TOKEN`，Prometheus 抓取端带 Bearer；
- [ ] `/metrics` 若对外，确认只暴露给监控系统（无鉴权端点）。

### 4.3 身份与权限

- [ ] root 使用强口令，`root.password` 仅服务账号可读（POSIX 0600；Windows ACL
  不含 Everyone/Users/Authenticated Users；`security_check.py` 会检查）；
- [ ] 应用使用**最小权限账户**，不要用 root 连接；
- [ ] Web 用户按角色分配（admin/developer/analyst/viewer）；
- [ ] Web 连接配置中的库账户同样遵循最小权限。

### 4.4 Web 管理端

- [ ] `LIGHTDB_WEB_SECRET` 由密钥管理系统注入；
- [ ] `LIGHTDB_WEB_USERS` 显式配置，禁用自动生成；
- [ ] `LIGHTDB_WEB_ORIGINS` 为显式来源；
- [ ] `LIGHTDB_WEB_ALLOWED_HOSTS` 覆盖需要访问的 metrics/连接测试目标；
- [ ] `LIGHTDB_REPLICA_STATE_DIR` 指向受控目录（如需复制状态面板）。

### 4.5 数据保护

- [ ] 每日备份 + 校验 + 保留（`scripts/backup_automation.py`）；
- [ ] 每周恢复演练（`scripts/backup_automation.py` drill 或手动恢复）；
- [ ] 备份加密与异地保存（LightDB 不自带备份加密）；
- [ ] 升级前备份并演练回滚（[UPGRADE_ROLLBACK_GUIDE](UPGRADE_ROLLBACK_GUIDE.md)）。

### 4.6 监控与响应

- [ ] 采集 `/metrics` 与慢查询指标；
- [ ] 告警覆盖：连接被拒（1040/1130）、认证失败、磁盘空间、WAL/binlog 错误；
- [ ] 明确安全事件联系人与上报通道。

---

## 5. 残余风险（2026-12-01 审计后）

| 风险 | 级别 | 现状 | 缓解 |
|---|---|---|---|
| 复制通道默认明文、从库 DDL 以内部身份执行 | 中 | 已支持 TLS + 主库证书校验（`LIGHTDB_REPLICA_TLS*`）与 `REQUIRE_TLS` 强制；**默认未启用** | 复制只在受信网络；按 §4 启用 TLS；高安全场景用双向 TLS（客户端证书） |
| WAL / `_meta.json` 损坏导致数据不可恢复 | 中 | 已加 CRC32 与损坏拒绝启动（不再静默跳过/降级） | 坚持定期备份 + 恢复演练；检测不是备份 |
| binlog 掉电丢尾部导致从库缺行 | 中 | 显式 COMMIT 已强制 binlog fsync；autocommit 档仍可能丢尾部 | 复制只用于受信网络/非关键场景；从库定期校验行数 |
| 安装包未签名（Authenticode: NotSigned） | 中 | **已接受**（不实施签名：无证书/资金） | 用发布说明 SHA256 校验；只从官方渠道下载 |
| 更新链无签名锚点（哈希与包同源） | 中 | **已接受**（不实施签名）；已收敛为默认仅 https + 独立校验和 `LIGHTDB_UPDATE_SHA256` | 手动更新；用独立渠道核对 SHA256；http 仅回环/显式放行 |
| 多进程端到端准入/鉴权用例在受限沙箱被跳过 | 中 | 代码已修，**验证未闭环** | 必须在 CI runner 跑 `tests/test_multiproc_security_e2e.py` 与 `test_authz_matrix.py::test_multiproc_authz_matrix` |
| 登录失败锁定 | 中 | 已实现 `LoginGuard`（默认 5 次/300s → 锁 60s）；多进程每 worker 独立计数（近似） | 强口令 + 防火墙限速；单进程/连接池下精确 |
| 登录报文/时序可枚举用户名 | 低 | 已统一报文（均带 `using password: YES`）并做等时哈希 | 保持 `_auth_failure` 固定延迟 |
| 协议包长无上限、无 16MB 分包 | 低 | 已加单包上限（默认 16MB，超限 1153）；仍不做 16MB 分包拼接 | 受信网络使用；按需调小 `LIGHTDB_MAX_PACKET` |
| 审计日志可能记录 DCL 口令原文 | 低 | 已脱敏（文件与 `SHOW AUDIT LOG` 同源；含 `ALTER USER ... REPLACE '旧口令'`） | 仍需限制审计日志读取权限；未识别的非标准语法会保守保留原文 |
| `root.password` 在 Windows 上非严格 0600 | 低 | 已自检：POSIX 非 0600 → FAIL；Windows ACL 含 Everyone/Users/Authenticated Users → FAIL（读不到 ACL → WARN） | 仍建议专用服务账号 + 目录 ACL；`security_check.py --data-dir` |
| 客户端可主动降级为明文（TLS 可选） | 低 | 已支持 `require_secure_transport`（3159）；`@@have_ssl` 与 `Ssl_cipher/Ssl_version` 已如实上报 | 对外暴露时开启强制 TLS；客户端可查 `Ssl_cipher` 自检 |
| Web `/history`、`/docs`、`/metrics` 暴露面 | 低 | `/history` 已按 JWT `sub` 隔离（管理员全量，旧条目仅管理员）；`/docs` 默认关闭；`/metrics` 可配 token | 非回环部署设置 metrics token；不要对不可信网络开放 |
| 备份未加密 | 中 | 设计如此 | 依赖存储层加密与访问控制 |

> 表中"未修复"均为**已登记、有明确缓解**的已知项；不要把它们当作"可用生产"的依据。

---

## 6. 回归测试与宣称索引

| 主题 | 测试/脚本 | 宣称登记 |
|---|---|---|
| 安全默认值（root 口令/监听） | `tests/test_auth_defaults.py` | C-06、C-07 |
| Web JWT/CORS/默认口令 | `tests/test_web_security.py` | C-08 |
| Web 语句鉴权 | `tests/test_web_authz.py` | — |
| Web 攻击面（state_file/SSRF/导出/慢日志） | `tests/test_web_hardening.py` | C-11 |
| 多进程准入与 worker 鉴权 | `tests/test_admission.py`、`test_multiproc_authz.py`、`test_multiproc_security_e2e.py` | C-09 |
| 授权矩阵 | `tests/test_authz_matrix.py`、[SECURITY_MATRIX](SECURITY_MATRIX.md) | C-10 |
| 部署自检 | `scripts/security_check.py`、`tests/test_security_check.py` | C-13 |

宣称与证据的完整登记见 [CLAIMS.md](CLAIMS.md) / [claims.json](claims.json)。

---

## 7. 安全事件处理

1. **隔离**：停止对外监听（改回 `127.0.0.1` 或停服），保留现场（日志/数据目录副本）；
2. **轮换**：root 口令、Web JWT 密钥（`LIGHTDB_WEB_SECRET`）、Web 用户口令、
   连接配置中的上游库口令；删除 `web_secret`/`web_admin.txt` 后重启会重新生成；
3. **恢复**：从最近一次校验通过的备份恢复，并跑 `scripts/crash_matrix.py --quick` 验证；
4. **复盘**：记录时间线、影响面、根因；更新本基线与 `claims.json`；
5. **上报**：通过维护者私密渠道报告，修复窗口内不公开细节。

---

## 8. 参考

- [LIMITS](LIMITS.md) / [POSITIONING](POSITIONING.md)：能力边界
- [DURABILITY_MATRIX](DURABILITY_MATRIX.md)：持久性档位
- [SECURITY_MATRIX](SECURITY_MATRIX.md)：授权矩阵
- [FAULT_INJECTION](FAULT_INJECTION.md)：故障注入矩阵与已知缺口
- [CI_BASELINE](CI_BASELINE.md)：测试基线与已知环境性失败
- [AUDIT_CLOSURE](AUDIT_CLOSURE.md)：2026-12-01 审计逐项处置与接受风险
- [BACKUP_AUTOMATION](BACKUP_AUTOMATION.md) / [UPGRADE_ROLLBACK_GUIDE](UPGRADE_ROLLBACK_GUIDE.md)
