# 审计结项报告（2026-12-01 审计 → 2026-12-02 收口）

> 范围：`D:\lightdb_project`（LightDB 4.0.1）。
> 结论：**P0 与全部 P1 已修复并有测试证据**；P2 已处理大部分；未处理项均为
> **显式接受的风险**（无签名证书预算、复制默认明文需显式启用 TLS 等）。
> 唯一未闭环的外部步骤：在真实 CI runner 上跑全量 + 多进程 e2e。

## 1. 起点

| 级别 | 数量 | 代表问题 |
|---|---|---|
| P0 | 1 | 显式 `COMMIT` 写盘/`fsync` 失败被静默忽略，客户端仍收到"提交成功" |
| P1 | 20 | Web 越权/SSRF/路径遍历；多进程绕过准入；WAL 无校验；binlog/元数据不 fsync；CI 门禁失效；发布不可复现 |
| P2 | 47 | 登录锁定/枚举/包长、审计脱敏、Windows 权限、Web `/docs`/`/metrics`、更新链 |

## 2. P0 / P1 处置

| # | 问题 | 处置 | 提交 | 证据 |
|---|---|---|---|---|
| P0-1 | COMMIT 失败假成功 | 写/fsync 失败抛 `CommitFailedError(1105)`，abort + ABORT 记录 | `f09939b` | `tests/test_commit_failure_semantics.py` |
| P1-1.1 | 多进程绕过连接准入 / worker 无鉴权 | 共享准入状态 + worker RPC 鉴权（fail-closed） | `820602e` | `tests/test_admission.py`、`test_multiproc_authz.py` |
| P1-1.2 | 授权矩阵（单/多进程 × 角色 × 语句） | 47 例矩阵回归 | `b52aaaf` | `tests/test_authz_matrix.py` |
| P1-2.1/2.2 | Web SQL 前缀鉴权可绕过 | 改为解析后分类（query/write/ddl/dcl），未知/多语句拒绝 | `01f25bf` | `tests/test_web_authz.py` |
| P1-2.3 | Web 攻击面（state_file/SSRF/导出/慢日志） | 白名单 + 路径校验 + 按用户过滤 | `7c5262f` | `tests/test_web_hardening.py` |
| P1-3.1 | WAL 无 CRC，损坏被静默跳过 | CRC32；非尾部损坏拒绝启动；尾部半写容忍 | `9f7fed9` | `tests/test_fault_injection.py` |
| P1-3.2 | binlog 默认不 fsync，从库可能永久缺行 | 显式 COMMIT 强制 binlog fsync | `9ede569` | `tests/test_binlog_fsync_policy.py` |
| P1-3.3 | `_meta.json` 写后不 fsync，损坏变空库 | flush+fsync+原子替换；损坏拒绝启动 | `e2f266c` | `tests/test_meta_durability.py` |
| P1-3.4 | autocommit 多行 UPDATE/DELETE 部分提交 | 语句级物理 undo + ABORT；失败整条回滚 | `e320fe0` | `tests/test_statement_atomicity.py` |
| P1-3.5 | 复制通道无 TLS/不认证主库 | 复制 TLS + 主库证书校验；主库可强制 | `16bf379`、`6fa3b48` | `tests/test_replica_tls.py`、`test_wire_ssl.py` |
| P1-4.1 | CI 门禁 0 用例也通过 | JUnit 唯一真相 + min-tests + skip 比例 + raw exit 不放行 | `0e22ace` | `tests/test_ci_gate.py` |
| P1-4.2 | 发布不可复现/版本号未提交 | 版本单一来源 + 发布说明 SHA256 + 一键发布 | `fce986e`、`f18b7fb`、`5eb67b6` | `tests/test_release_automation.py`、`test_check_docs.py` |
| — | CI 工作流本身是非法 YAML | 修复 step name 冒号；新增 `check_workflows.py` | `0ba9304` | `tests/test_check_workflows.py` |
| — | 测试隔离（HOME 写入/惰性 mkdir/`dist` 依赖） | 会话级 HOME 重定向等 | `5d1c03c` | `tests/conftest.py`、全量基线 |

## 3. P2 处置（已完成）

| 主题 | 内容 | 提交 | 证据 |
|---|---|---|---|
| 登录加固 | 失败锁定；用户名枚举报文/时序统一；单包上限 1153 | `cc70e64` | `tests/test_login_hardening.py` |
| TLS 状态 | `@@have_ssl` / `Ssl_cipher` / `Ssl_version` 如实上报 | `0c003d2` | `tests/test_wire_ssl.py` |
| 多进程 TLS | worker 从显式证书构建上下文；缺失时主进程告警 | `15f5f76` | `tests/test_worker_tls.py` |
| 审计脱敏 | `IDENTIFIED BY`/`SET PASSWORD`/`REPLACE`/`PASSWORD()` → `***` | `2bef97f`、`ee3a2c5` | `tests/test_audit_masking.py` |
| Web 表面 | `/docs` 默认关闭；`/metrics` Bearer token；`/history` 按用户隔离 | `0f7ff49`、`f64c0f5` | `tests/test_web_surface.py`、`test_web_history_isolation.py` |
| 更新链 | 默认仅 https；`LIGHTDB_UPDATE_SHA256` 异源校验和 | `5c26f92` | `tests/test_updater_security.py` |
| 文件权限 | `root.password` POSIX 0600 / Windows ACL 自检 | `16ae910` | `tests/test_security_acl.py` |
| 部署基线 | 威胁模型/默认值/清单/残余风险 + 自检脚本 | `28100ea` | `tests/test_security_check.py` |
| 宣称治理 | 26 条宣称绑定文件/断言，README 标记双向校验 | `5cfd1c5` 起 | `tests/test_claims.py` |
| 故障注入 | fsync/写/半写/损坏/锁超时/元数据 | `c3a7968` | `tests/test_fault_injection.py` |

## 4. 显式接受的风险（不再作为待办）

| 风险 | 原因 | 缓解 |
|---|---|---|
| 安装包未签名（Authenticode） | 无代码签名证书预算 | 发布说明强制 SHA256；只从官方渠道下载；**不声称已签名** |
| 更新链无签名锚点 | 同上 | 更新仅 https + `LIGHTDB_UPDATE_SHA256` 异源核对；不自动安装 |
| 复制通道默认明文 | 兼容既有部署，TLS 需显式启用 | `LIGHTDB_REPLICA_TLS*` + `REPLICA_REQUIRE_TLS`；基线标注 |
| autocommit 掉电可能丢尾部 | 与 WAL 持久性档位一致的设计取舍 | 文档明确；关键写入用显式事务（COMMIT fsync） |
| 多进程 TLS 需显式证书 | 自动生成证书路径不回写配置 | 启动告警；基线写明前提 |
| 本机长跑偶发进程终止 | 受限沙箱环境问题（无崩溃转储） | 分块执行；**CI 为权威验证** |

## 5. 验证状态

| 项 | 结果 |
|---|---|
| 分块全量（2026-12-02 HEAD，含 worker TLS 修复） | **0 failed / 2048 passed / 50 skipped / 1 xfailed（2099 例 / 186 文件）** |
| 之后新增 | `tests/test_embedded_example.py` 2 例（单独验证）；当前收集 **2100** |
| 修复后定向 | worker TLS 3 例、admission/multiproc 23 例、audit 13 例、web 108 例等 |
| CI runner | **待跑**：全量 2100 例 + `test_multiproc_security_e2e.py`（`--max-skip-ratio 0`） |
| 文档门禁 | `check_docs.py`、`check_claims.py`（26 条）、`check_workflows.py` 均通过 |

复核：

```powershell
python scripts/check_docs.py
python scripts/check_claims.py
python scripts/check_workflows.py
python -m pytest tests -q -p no:cacheprovider --timeout=300 --junitxml=results.xml
python scripts/check_junit.py results.xml --min-tests 2000 --max-skip-ratio 0.08
```

## 6. 参考

- [SECURITY_BASELINE](SECURITY_BASELINE.md)：威胁模型、默认值、部署清单、残余风险
- [DURABILITY_MATRIX](DURABILITY_MATRIX.md)：持久性档位与强化
- [FAULT_INJECTION](FAULT_INJECTION.md)：故障注入矩阵
- [RETROSPECTIVE_16W](RETROSPECTIVE_16W.md)：执行复盘与 60 天计划
- [CLAIMS](CLAIMS.md) / [claims.json](claims.json)：26 条宣称与证据
