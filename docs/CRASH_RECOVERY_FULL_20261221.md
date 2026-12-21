# 全规模崩溃恢复与未提交事务 undo 记录（2026-12-21）

## 1. 2.65M 全规模崩溃恢复

- 数据：`D:\lightdb_capacity\data_1m_v405`（原 2,650,912 行，原地测试）
- 方式：子进程 autocommit 写入 300 行后 `TerminateProcess` 强制终止；
  崩溃时 WAL **178,308 B**，`.btstats` 存在但已过期。
- 父进程在恢复期间被会话中断，之后用
  `_analysis_tmp/recover_full_manual.py` 对同一崩溃状态执行恢复并验证。
- 报告：`benchmarks/crash_full_265m_20261221.json`
- 日志：`benchmarks/crash_full_265m_20261221.log`
- 进度：`benchmarks/crash_full_265m_20261221.progress.json`

### 结果：恢复正确，但耗时极长

| 项目 | 结果 |
|---|---|
| WAL 分析 | committed_ops=308，loser_ops=0 |
| 恢复 open | **6031.933s（约 100.5 分钟）** |
| 恢复后行数 | **2,651,222** |
| 恢复后最大 ID | 2,655,643 |
| 已报告最后 ID 2,655,633 | 存在（点查返回） |
| 行数/最大 ID 连续校验 | PASS |
| 恢复后 WAL | 0 |
| clean reopen | 0.129s |
| clean reopen 行数 | 2,651,222（匹配） |
| 结果 | 数据正确；但恢复性能 **不可接受** |

`py-spy` 线程栈显示恢复瓶颈在
`Table._rebuild_index_after_recovery()`：遍历约 11GB 堆页并逐行向新
BTree 插入，2.65M 行耗时约 100 分钟。200k 数据同类恢复约 18s，
但规模放大后不可线性接受。

**这是本次全规模测试发现的主要性能问题，下一步应优化**：
批量按主键排序后构造 BTree，或避免每次 WAL 恢复都重建整棵索引。
在优化前，不应把 2.65M 数据下的崩溃恢复时间作为可接受指标。

## 2. 未提交事务 undo 崩溃用例

- 数据：`D:\lightdb_capacity\data_crash_200k`（副本，初始 204,495 行）
- 方式：子进程 `BEGIN` 后 INSERT **50 行**，不 COMMIT，保持连接存活，
  父进程 `TerminateProcess`；随后重新打开。
- 报告：`benchmarks/crash_undo_200k_20261221.json`
- 日志：`benchmarks/crash_undo_200k_20261221.log`

结果：**PASS**

```text
WAL committed_ops=0
WAL loser_ops=50
崩溃前 WAL=109,741 B
恢复后行数=204,495（未增加）
恢复后 next_pk=204,582（未变）
未提交最后 ID 204,631：不存在（已回滚）
恢复后 WAL=0
恢复 open=22.321s
clean reopen=0.143s
```

这说明未提交事务的 50 条 INSERT 在恢复时被 undo，没有变成幽灵行；
锁/Condition 与元数据在 clean reopen 后保持一致。

## 复现

```powershell
# 未提交事务 undo（200k）
python scripts\crash_recovery_test.py `
  --work-dir D:\lightdb_capacity\data_crash_200k `
  --iterations 1 --mode uncommitted --uncommitted-rows 50 `
  --report benchmarks\crash_undo_200k_20261221.json

# 全规模 autocommit 崩溃
python scripts\crash_recovery_test.py `
  --work-dir D:\lightdb_capacity\data_1m_v405 `
  --iterations 1 --kill-after-rows 300 `
  --report benchmarks\crash_full_265m_20261221.json
```

说明：全规模用例的父进程被会话中断，`crash_full_265m_20261221.json` 是
对同一崩溃状态独立执行恢复后的报告；崩溃本身、WAL 和恢复结果均来自真实
数据。此测试仍是进程强制终止，不是断电测试。
