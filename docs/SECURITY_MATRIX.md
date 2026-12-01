# 授权矩阵（2026-12-01 审计 R1-03）

> 目的：把"角色 × 语句 × 执行层"固化成参数化回归，防止鉴权再次只写在某一条
> 路径上（本次审计的多数 P1 都源于此：单进程有、多进程没有；执行器有、内置
> 命令没有；`/query` 有、导出/报表没有）。
>
> 对应测试：[`tests/test_authz_matrix.py`](../tests/test_authz_matrix.py)（47 例）。

## 维度

| 维度 | 取值 |
|---|---|
| 执行层 | `Executor`（DML/DDL/DCL/慢日志/binlog）、网络层（PROCESSLIST/KILL/元数据） |
| 角色 | `root`（`ALL`）、`reader`（仅 `SELECT@default`）、`nopriv`（无权限） |
| 模式 | 单进程（默认执行）；多进程（`--mode multi`，CI 必须真跑） |

每个拒绝用例都同时断言：**错误码符合 MySQL 语义** + **连接仍可用**。

## 期望表（单进程实测）

| 语句 | root | reader | nopriv |
|---|---|---|---|
| `SELECT * FROM t` | ✅ | ✅ | 1142 |
| `SHOW TABLES` | ✅ | ✅ | 1044 |
| `DESC t` | ✅ | ✅ | 1142 |
| `SHOW GRANTS`（自己） | ✅ | ✅ | ✅（USAGE） |
| `SELECT ... __SLOW_QUERY_LOG__` | ✅（全部） | ✅（仅本人行） | 1142 |
| `SELECT ... __BINLOG_FETCH__` | ✅ | 1227 | 1227 |
| `INSERT/UPDATE/DELETE` | ✅ | 1142 | 1142 |
| `WITH ... DELETE`（前缀绕过） | ✅ | 1142 | 1142 |
| `CREATE/DROP TABLE` | ✅ | 1142 | 1142 |
| `CREATE USER` / `GRANT` | ✅ | 1227 | 1227 |
| `SHOW PROCESSLIST`（网络层） | ✅（全部） | ✅（仅自己） | ✅（仅自己） |
| `KILL <他人>`（网络层） | ✅ | 1227 | 1227 |

> `KILL` 自己：MySQL 语义为"返回 OK 后连接关闭"，不纳入矩阵（会破坏连接）。

## 运行

```powershell
# 单进程矩阵（约 11s）
python -m pytest tests/test_authz_matrix.py -q

# 多进程矩阵（需要命名管道；CI runner 上必须执行）
python -m pytest tests/test_authz_matrix.py::test_multiproc_authz_matrix -q
```

当前环境（受限沙箱）结果：**46 passed / 1 skipped**。被 skip 的是多进程矩阵
（`multiprocessing.Queue` 无法创建命名管道），**跳过即视为未验证**，不能当作通过。

## 维护

- 新增鉴权入口（新的内置命令、新的存储 SQL 入口）时，必须同步往矩阵加行；
- 错误码以 MySQL 语义为准：表级 1142、库级 1044、管理权限 1227；
- 若某条断言因实现变化而需要修改，先确认不是权限回归（对照 `security/privileges.py`）。
