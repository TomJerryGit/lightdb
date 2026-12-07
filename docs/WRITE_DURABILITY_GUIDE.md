# 写入持久性指南（v4.0.1）

> 结论先行：**需要“掉电不丢”的关键写入，必须使用显式事务。**
> 单行 autocommit 只保证“进程崩溃不丢”，不保证“掉电不丢最后若干条”。

## 1. 三种提交档位

| 写法 | 进程硬杀 | 掉电 | 适用 |
|---|---|---|---|
| 单行 autocommit | 已提交行保留 | 可能丢尾部若干条 | 日志、缓存、可重建数据 |
| 多行 `INSERT ... VALUES (...),(...)` | 语句全成或全无 | 可能丢整条语句 | 批量导入可重跑场景 |
| `BEGIN ... COMMIT` | 已提交保留 | **COMMIT 已 fsync，不丢** | 资金、订单、配置等关键写入 |

依据：`lightdb/storage/wal.py`、`docs/DURABILITY_MATRIX.md`。

## 2. 推荐写法

```sql
BEGIN;
INSERT INTO orders (id, amount) VALUES (1, 100);
UPDATE account SET balance = balance - 100 WHERE id = 7;
COMMIT;
```

应用层伪代码：

```python
conn.begin()
try:
    cur.execute("INSERT ...")
    cur.execute("UPDATE ...")
    conn.commit()          # 只有 commit 成功才向用户报告成功
except Exception:
    conn.rollback()
    raise
```

**不要**把 `COMMIT` 失败当成成功；LightDB 会返回
`1105/HY000`，此时必须重试或告警，不能继续写下一批。

## 3. 批量导入

- 优先显式事务 + 分批提交（例如每 500–5000 行）；
- 每批 `COMMIT` 成功后再推进游标；
- 失败时记录当前批次并重跑；不要假设 autocommit 批等于原子批；
- 大批量前先做备份，参见 `docs/BACKUP_AUTOMATION.md`。

## 4. 备份与恢复演练

- 备份需要数据目录**静默窗口**，不是热备；
- 恢复走 staging + 校验后安装，失败不覆盖目标目录；
- 至少每季度做一次恢复演练，记录 RPO/RTO；
- 备份成功不等于可恢复，必须实际恢复到新目录并启动校验。

## 5. 明确不适用的承诺

- 不承诺多节点/HA/自动故障切换；
- 不承诺在线 DDL 期间业务持续可用；
- 不承诺任意 RPO/RTO；
- 不承诺 20 GB 以上或 >1000 万行/表的稳定性能。

超过上述边界时，请改用 MySQL/PostgreSQL 等成熟数据库，或先做容量验证。
