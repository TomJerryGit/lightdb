# 16 周执行复盘（2026-12-01 审计 → 第一轮收口）

> 范围：`D:\lightdb_project`（LightDB 4.0.1）。本文件回答三个问题：
> **做了什么、哪些没闭环、下一步按什么顺序做**。数字以仓库当前状态为准。

## 1. 起点（审计结论）

| 级别 | 数量 | 代表问题 |
|---|---|---|
| P0 | 1 | 显式 `COMMIT` 写盘/`fsync` 失败被静默忽略，客户端收到"提交成功" |
| P1 | 20 | Web 越权/SSRF/路径遍历；多进程绕过准入；WAL 无校验；binlog/元数据不 fsync；CI 门禁失效；发布不可复现 |
| P2 | 47 | 登录锁定/枚举/包长、审计日志脱敏、Windows 权限、文档与宣称不一致等 |

## 2. 已完成（按主题）

### 2.1 持久性

- 显式 `COMMIT` 失败上报（1105/HY000），abort 写 ABORT；autocommit COMMIT 失败同样上抛。
- **WAL 记录 CRC32**：非尾部损坏 `WalCorruptionError` 拒绝启动；尾部半写容忍；旧格式兼容。
- `_meta.json`：flush + fsync + 原子替换 + 目录 fsync；损坏默认拒绝启动（`MetaCorruptionError`）。
- **binlog**：显式 COMMIT 强制组 fsync；语句级 autocommit 与 WAL 档位一致。
- **语句级原子性**：autocommit 多行 `UPDATE`/`DELETE` 失败整条回滚（物理 undo + ABORT）。
- 故障注入套件：fsync EIO / 写失败 / 尾部半写 / 中段损坏 / 元数据损坏 / 锁超时。

### 2.2 安全

- Web：语句分类鉴权（query/write/ddl/dcl，未知/多语句 fail-closed）、state_file 白名单、SSRF 白名单、导出路径/文件名、慢查询按用户过滤。
- 引擎：多进程准入（白名单/总量/每 IP）+ worker 内置命令鉴权；Web/网络错误 fail-closed。
- 传输：`require_secure_transport`（3159 拒绝明文）；复制通道 TLS + 主库证书校验 + `REPLICA_REQUIRE_TLS`。
- 认证：失败锁定（`LoginGuard`）、用户名枚举消除（统一报文 + 等时哈希）、单包上限（1153）。
- Web 表面：`/docs` 默认关闭、`/metrics` 支持 Bearer token、`/history` 按用户隔离。
- 发布链：更新检查仅 https + `LIGHTDB_UPDATE_SHA256` 异源校验和（未签名=已接受风险）。
- 审计与文件：DCL 口令脱敏（含 `ALTER USER ... REPLACE`）；`root.password` POSIX/Windows ACL 自检。
- 部署：`SECURITY_BASELINE`（威胁模型/默认值/清单/残余风险）+ `security_check.py`。

### 2.3 工程与发布

- CI 门禁：JUnit 为唯一真相；`min-tests`/skip 比例/Qt 缺失显式失败；pytest 原始退出码不再放行。
- 测试基线：1921 → **2027** → **2100** 收集；分块全量曾达 **0 failed / 2048 passed / 50 skipped / 1 xfailed**（2026-12-02 最终轮，2099 例）。
- R1-02 测试隔离：HOME 重定向、benchmark 惰性 mkdir、release 测试不读 `dist/`。
- 仓库卫生：`_audit_notes/` 与完整审计报告**未入库**，只留一页摘要；`dashboards/` 恢复 HEAD。
- 发布：`scripts/release.py` 一键（校验 → build → zip → installer → manifest → verify）；`release.yml`。
- **工作流 YAML 修复**：`ci.yml` 的 step name 含未加引号冒号，导致整个 workflow 是
  "Invalid workflow file"（GitHub 上根本不触发）；已修复，并新增
  `scripts/check_workflows.py` + CI 步骤防回归。
- 宣称治理：`docs/CLAIMS.md` + `claims.json` **25 条**，CI 双向校验 README 标记与证据文件。

## 3. 未闭环（必须如实说明）

| 项 | 状态 | 原因/下一步 |
|---|---|---|
| 多进程端到端（准入/鉴权） | 本机**跳过**，验证未闭环 | 已加 CI 专用步骤，`--max-skip-ratio 0` + `--min-tests 3`；在 CI runner 上必须真跑 |
| `ci.yml` 曾是非法 YAML | 已修复（2026-12-01） | step name 含未加引号冒号 → GitHub "Invalid workflow file"，此前 CI 门禁实际从未运行；新增 `check_workflows.py` |
| 安装包签名 / 更新链签名锚点 | **已接受风险**（无证书/资金） | 发布说明列出 SHA256；更新链已收敛为仅 https + `LIGHTDB_UPDATE_SHA256` 异源校验；未来有证书再启用 `signtool` 分支 |
| 复制通道默认明文 | TLS 为可选，默认关闭 | 文档与基线已标注；高安全场景显式启用 + 双向 TLS |
| 本机全量套件 | 偶发进程被外部终止（`rc=-1`） | 已改为 4 块执行；CI 为权威验证 |
| D1 赛道决策 | 未收集用户反馈（用户明确不再收集） | 按路线图预设规则：默认小范围（嵌入式/测试替身方向）优先验证 |
| `@@have_ssl` 恒 DISABLED | 已知 | 客户端改用 `SHOW STATUS LIKE 'Ssl_cipher'`；后续修正变量 |

## 4. 经验

**有效**：

1. **先写红用例**（锁超时部分更新、WAL 损坏、fsync 失败）让修复有可验证的边界。
2. **宣称登记表**把 README 的每句"已修复"绑定到文件/命令，阻止"文档先行"。
3. **窄接缝**（`wal._FSYNC`、`database._FSYNC`）让故障注入不 patch 全局。
4. **失败必须显式**：WAL/元数据损坏拒绝启动、COMMIT 失败 1105、binlog fsync 对齐。

**需要注意**：

1. 本机沙箱的长跑稳定性差，**验证策略要按环境分层**（定向套件 → 分块 → CI）。
2. 文档与代码同源校验（版本单一来源、发布说明哈希）成本低、收益高。
3. 无资金的项（签名）应尽早**明确接受**，而不是在路线图里假装待办。

## 5. 下一阶段（60 天）

| 优先级 | 事项 | 验收 |
|---|---|---|
| P0 | CI 多进程 e2e 真跑（新步骤） | CI 绿且该步骤无 skip |
| P1 | CI 上全量 2027 例 0 failed | JUnit 门禁 |
| P1 | `@@have_ssl`/加密状态变量如实上报 | 新测试 + `SHOW STATUS` |
| P2 | 审计日志 DCL 口令脱敏；Web `/docs`、`/metrics` 访问控制 | 测试 + 基线更新 |
| P2 | Windows `root.password` ACL（专用账号） | 部署清单验证 |
| P2 | 自动更新链：仅 https + 独立哈希渠道（不做签名） | 文档 + updater 测试 |
| — | D1 小范围赛道验证（嵌入式/测试替身） | 10 个真实使用场景或 3 个试点项目 |

## 6. 复核命令

```powershell
python scripts/check_docs.py
python scripts/check_claims.py
python -m pytest tests/test_fault_injection.py tests/test_statement_atomicity.py `
  tests/test_meta_durability.py tests/test_login_hardening.py tests/test_replica_tls.py -q
python -m pytest tests -q -p no:cacheprovider --timeout=300 --junitxml=results.xml
python scripts/check_junit.py results.xml --min-tests 2000 --max-skip-ratio 0.08
```

> 逐项处置与证据见 [AUDIT_CLOSURE](AUDIT_CLOSURE.md)。
