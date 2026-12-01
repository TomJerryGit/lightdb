# 语句级原子性实施计划（autocommit 多行 DML）

> 状态：**未实施**（设计稿）。对应 2026-12-01 审计 P1、`docs/FAULT_INJECTION.md`
> "已知缺口 1"。工作量估计 **2–3 人日**（含测试与回归）。

## 1. 问题

autocommit（无显式事务）下，一条多行 `UPDATE`/`DELETE` 中途失败时，
**前面的行已经提交并落盘**，客户端却收到整条语句失败：

```
-- 占住 pk=2 的行锁，然后：
UPDATE t SET v = 99;        -- 返回"获取锁超时"
-- 实际结果：pk=1 已是 99；硬杀重启后仍然是 99
```

MySQL 语义是**语句级原子**：要么整条生效，要么整条不生效。当前实现不满足。

## 2. 现状与根因

| 位置 | 行为 |
|---|---|
| `lightdb/db/table.py::update/delete` | autocommit 路径 `owned=False`：**不压物理 undo 镜像** |
| `Table._acquire_row_lock` | 5s 超时 → `RuntimeError("获取锁超时")`，在循环中途抛出 |
| `Table._cleanup_stmt` | 在 `finally` 里写 `commit_async`（COMMIT 记录）→ 已处理的行落盘 |
| `Database.commit_statement` | 只覆盖"多值 INSERT"的语句级事务，不含 UPDATE/DELETE |

## 3. 方案比较

| 方案 | 做法 | 结论 |
|---|---|---|
| **A. 语句级事务 + 物理 undo**（推荐） | autocommit 多行 DML 也压 undo；失败时物理回滚 + 写 ABORT | 复用现有 `abort_txn`/`mvcc` 机制，崩溃一致 |
| B. 先预检所有行锁再执行 | 执行前 try-lock 全部目标行 | 无法覆盖类型错误/唯一冲突/CHECK 等中途失败 |
| C. 逐行补偿写 | 失败时按相反操作回写 | 非崩溃安全，长语句代价高，不推荐 |

## 4. 推荐方案（A）的实施步骤

1. **开启 undo**：`Table.update/delete` 在 `txn_id == 0`（autocommit）时也压物理
   undo（`owned=True` 语义），但**不改变** WAL 档位（仍是 `commit_async`，不 fsync）。
2. **失败即回滚**：把行处理循环包进 `try/except`：
   - `abort_txn(tid)` 按 LIFO 撤销本语句已改的行；
   - `wal.abort(tid)` 写 ABORT 记录（合成事务号 + ABORT 会被 `WAL.analyze`
     判为 loser，见 `wal.py` 的 `has_abort` 分支）；
   - 释放锁/读视图，再向上抛错（执行器转成客户端错误）。
3. **成功路径**：`mvcc.purge_undo(tid)` + `commit_async`（与现在一致），
   避免 undo 常驻内存。
4. **显式事务不受影响**：`txn_id != 0` 仍走原路径（undo 在 COMMIT/ROLLBACK 统一处理）。
5. **可观测**：语句回滚时记一条 `logger.warn`（表名、撤销行数、原因）。

## 5. 测试与验收

| 用例 | 期望 |
|---|---|
| 占锁后多行 UPDATE 中途超时 | 返回错误；**所有行保持原值**；重启后仍原值 |
| 多行 UPDATE 中途触发唯一冲突 | 同上（不得留下部分更新） |
| 多行 DELETE 中途失败 | 同上 |
| 显式事务内多行 UPDATE 失败 | 用户仍可 ROLLBACK；与现状一致 |
| 单行 autocommit UPDATE | 行为不变（无额外 undo 开销） |
| 崩溃注入（写入中途 `os._exit`） | 恢复后语句要么全有要么全无 |

回归：`tests/test_txn_atomicity.py`、`tests/test_insert_atomicity.py`、
`tests/test_fault_injection.py`、`tests/test_privileges.py`、全量套件。

## 6. 风险与取舍

- **内存**：大表全表 `UPDATE` 的 undo 镜像会显著增长；需在文档标注
  （或对超大语句分批，由用户显式事务处理）。
- **性能**：undo 压栈有开销；单行/短语句影响可忽略，万行级语句需基准对比。
- **锁生命周期**：失败路径必须保证锁与读视图释放（否则连接泄漏）。
- **回滚本身失败**：与 COMMIT 失败一样，只能保证"客户端收到错误"；
  恢复期按 loser 处理（WAL 已有 ABORT/undo 语义）。

## 7. 备选：只做 UPDATE/DELETE，不做 INSERT

`INSERT` 的单行失败天然无副作用；多值 `INSERT` 已有 `commit_statement` 语句级事务。
因此本计划只覆盖 `UPDATE`/`DELETE`，范围可控。

## 8. 实施顺序

1. 先写失败用例（红）：锁超时/唯一冲突 → 断言部分更新不存在；
2. 改 `Table.update/delete` + `_cleanup_stmt`；
3. 跑定向回归（txn/insert/fault/privileges）；
4. 更新 `docs/FAULT_INJECTION.md` 与 CHANGELOG（移除"已知缺口 1"）；
5. 全量回归（CI 为准）。
