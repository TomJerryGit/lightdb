# 2.65M 混合 WAL / undo 崩溃恢复记录（2026-12-22）

## 对象

- 数据：`D:\lightdb_capacity\data_1m_v405`，`data_1m_v405` 此时
  **2,651,589** 个可见行（1h soak 后经两轮全规模测试）；
- 测试基于 `main` / 4.0.9 之后的恢复快路径补充优化（未包含在 4.0.9
  发布资产中）；
- 报告：`benchmarks/crash_mixed_full_20261222.json`
- 日志：`benchmarks/crash_mixed_full_20261222.log`
- 进度：`benchmarks/crash_mixed_full_20261222.progress.json`

## 用例

子进程在 2.65M 数据上执行：

- 已提交（autocommit）：INSERT 8 行、UPDATE 8 行、DELETE 8 行；
- 然后 `BEGIN` 开启未提交事务：INSERT 8 行、UPDATE 8 行、DELETE 8 行；
- 不 COMMIT，父进程 `TerminateProcess` 强杀；随后在同一数据目录打开并恢复。

这次 WAL 同时包含 INSERT/UPDATE/DELETE 和 loser 事务，不再走纯 INSERT
快路径。

## 2.65M 结果：功能 PASS，恢复 288.907s（约 4.8 分钟）

| 项目 | 结果 |
|---|---|
| WAL committed ops | 24（8 insert + 8 update + 8 delete） |
| WAL loser ops | 24（8 insert + 8 update + 8 delete） |
| 恢复 open | **288.907s** |
| 恢复后 BTree 索引项 | 2,651,597（含 DELETE 墓碑） |
| 可见行预期 | 2,651,589（base）+ 8 insert − 8 delete） |
| next_pk | 2,656,019 |
| 已提交 INSERT | 8/8 存在且值正确 |
| 已提交 UPDATE | 8/8 新值生效 |
| 已提交 DELETE | 8/8 不可见 |
| loser INSERT | 8/8 不存在（已 undo） |
| loser UPDATE | 8/8 恢复旧值 |
| loser DELETE | 8/8 恢复原行 |
| 恢复后 WAL | 0 |
| clean reopen | 0.084s，行数匹配 |
| gate | **PASS** |

`bt.count()` 统计 BTree 索引项；DELETE 保留墓碑索引项，因此恢复后
`bt.count()` 为 base + committed inserts，而可见行数按逐行校验为
base + inserts − deletes。测试报告的 `expected_rows` / `expected_visible_rows`
分别记录这两个口径。

## 200k 对照

同样用例在 `data_crash_200k` 副本上：

- 恢复 open **8.721s**（优化前同用例 81.2s）；
- WAL committed 24 / loser 24；
- 所有已提交与 loser 校验通过、next_pk 正确、clean reopen 0.075s；
- 报告：`benchmarks/crash_mixed_200k_20261222.json`

## 为混合 WAL 增加的恢复优化

1. `_build_recovery_heap_index(only_keys=...)`：只保留 WAL 涉及的
   `pk`/`old_pk` 的行索引，避免 2.65M 全表保存约 5GB row bytes。
2. `_kill_loser_successors(..., pk=...)`：loser UPDATE 的成功者标记改为
   通过上述按 pk 索引查找；不再每个 loser UPDATE 扫描一遍整张 11GB 堆表。
   200k 混合恢复因此从 81.2s 降到 8.721s。
3. `crash_recovery_test.py --mode mixed`：覆盖已提交 + loser 的
   INSERT/UPDATE/DELETE 组合及行级校验。

## 已知性能差距

- 纯 INSERT 2.65M 恢复约 5.6s（BTree 校验快路径）；
- 混合 WAL 2.65M 恢复约 **4.8 分钟**（仍走全堆扫描 + 整树批量重建）。
  功能正确，但比纯 INSERT 慢约 50 倍。若继续优化，方向是让混合 WAL
  也尽量使用 BTree 校验快路径，或避免全堆扫描。
- 额外发现：在 2.65M 上直接执行 `SELECT COUNT(*)` 超过 10 分钟仍未返回，
  该查询已中止，未计入本次恢复测试。列为后续性能调查项。

## 结果复现

```powershell
python scripts\crash_recovery_test.py `
  --work-dir D:\lightdb_capacity\data_1m_v405 `
  --iterations 1 --mode mixed --mixed-rows 8 --timeout 600 `
  --report benchmarks\crash_mixed_full_20261222.json
```

此测试仍是进程强制终止，不是断电/掉缓存测试；2.65M 数据在测试后已
完成恢复、clean reopen 和 WAL 清零。
