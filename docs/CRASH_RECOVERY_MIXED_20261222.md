# 2.65M 混合 WAL / undo 崩溃恢复记录（2026-12-22）

## 对象

- 数据：`D:\lightdb_capacity\data_1m_v405`，2.65M 数据；当前
  `bt.count()` 索引项 2,651,613，可见行 2,651,589；
- 测试基于 `main` / 4.0.9 之后的恢复优化（未包含在 4.0.9 发布资产中）；
- 报告：`benchmarks/crash_mixed_full_20261222.json`
- 日志：`benchmarks/crash_mixed_full_20261222.log`
- 进度：`benchmarks/crash_mixed_full_20261222.progress.json`

## 用例

子进程在 2.65M 数据上执行：

- 已提交（autocommit）：INSERT 8 行、UPDATE 8 行、DELETE 8 行；
- 然后 `BEGIN` 开启未提交事务：INSERT 8 行、UPDATE 8 行、DELETE 8 行；
- 不 COMMIT，父进程 `TerminateProcess` 强杀；随后在同一数据目录打开并恢复。

这次 WAL 同时包含 INSERT/UPDATE/DELETE 和 loser 事务，不走纯 INSERT
快路径。

## 最终结果：gate PASS，恢复 5.633s

| 项目 | 结果 |
|---|---|
| WAL committed ops | 24（8 insert + 8 update + 8 delete） |
| WAL loser ops | 24（8 insert + 8 update + 8 delete） |
| 恢复 open | **5.633s** |
| 恢复后 BTree 索引项 | 2,651,613（含历史 DELETE 墓碑） |
| 可见行变化 | 0（8 insert − 8 delete；当前 2,651,589） |
| next_pk | 2,656,035 |
| 已提交 INSERT | 8/8 存在且值正确 |
| 已提交 UPDATE | 8/8 新值生效 |
| 已提交 DELETE | 8/8 不可见 |
| loser INSERT | 8/8 不存在（已 undo） |
| loser UPDATE | 8/8 恢复旧值 |
| loser DELETE | 8/8 恢复原行 |
| 恢复后 WAL | 0 |
| clean reopen | 0.090s，行数匹配 |
| gate | **PASS** |

`bt.count()` 统计 BTree 索引项；DELETE 保留墓碑索引项，所以重复混合
测试会让 `bt.count()` 增加历史上每个 DELETE 的墓碑项，而可见行不变。
报告中的 `expected_rows` 是索引计数口径，`expected_visible_delta` 是
可变更口径；逐行校验验证了每个已提交/回滚变更。

## 优化过程

1. **首个混合版本（288.907s）**
   - `_build_recovery_heap_index(only_keys=...)`：只保留 WAL 涉及的
     `pk`/`old_pk` 的行索引，避免 2.65M 全表保存约 5GB row bytes；
   - `_kill_loser_successors(..., pk=...)`：loser UPDATE 后继标记改为
     按 pk 索引查找，不再每个 loser UPDATE 全堆扫描；
   - 200k 对照：81.2s → 8.721s。
2. **BTree 校验快路径（本报告 5.633s）**
   - 当 btstats hint 有效、WAL 中 UPDATE/DELETE 的目标都能在 BTree 中
     找到时，用 `_build_recovery_heap_index_from_btree()` 从版本链构建
     本次 WAL 需要的堆索引，跳过整张 11GB 堆扫描；
   - 恢复后校验 `BTree 计数 = hint_count + committed INSERT 数` 且
     全扫描严格有序；通过则跳过整树重建，否则回退原有完整重建；
   - 200k 对照：8.721s → **0.87s**；2.65M：288.907s → **5.633s**。
3. `crash_recovery_test.py --mode mixed`：覆盖已提交 + loser 的
   INSERT/UPDATE/DELETE 组合及行级校验；混合测试复用带历史墓碑的数据时
   不再用索引数推导可见行绝对值。

## 已知限制

- 5.633s 混合快路径依赖 BTree 的计数/顺序校验；校验失败、目标不在
  BTree、或缺少 btstats hint 时会回退完整堆扫描 + 整树重建（仍可用，
  但更慢，2.65M 历史实测约 4.8 分钟）。
- 测试仍为进程强制终止，不是断电测试。
- `DROP`/损坏 BTree 等更复杂场景未覆盖。

## 结果复现

```powershell
python scripts\crash_recovery_test.py `
  --work-dir D:\lightdb_capacity\data_1m_v405 `
  --iterations 1 --mode mixed --mixed-rows 8 --timeout 600 `
  --report benchmarks\crash_mixed_full_20261222.json
```

2.65M 数据在最终测试后已完成恢复、clean reopen 和 WAL 清零。
