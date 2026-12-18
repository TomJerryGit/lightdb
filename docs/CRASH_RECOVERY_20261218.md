# 200k 进程崩溃恢复测试记录（2026-12-18）

## 范围

- 版本：LightDB 4.0.8
- 源数据：`D:\lightdb_capacity\data_200k_2k_idx7`（复制到独立
  `D:\lightdb_capacity\data_crash_200k`，不改源目录）
- 脚本：`scripts/crash_recovery_test.py`
- 报告：`benchmarks/crash_recovery_200k_20261218.json`
- 日志：`benchmarks/crash_recovery_200k_20261218.log`
- 方式：子进程持续 **autocommit 单行 INSERT**，达到目标写入数后父进程
  `proc.kill()`（Windows TerminateProcess / POSIX SIGKILL）；父进程重新
  打开数据库验证 WAL 恢复，随后 clean shutdown + reopen。

**注意**：这是进程崩溃测试，不是断电/掉缓存测试；本环境不具备模拟断电条件。

## 结果：2 次迭代全部 PASS

| 迭代 | 报告成功行 | WAL 前 | 恢复 open | 恢复后行数 | 恢复后最大 ID | 连续/点存在 | WAL 后 | clean reopen | 结果 |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| 1 | 300 | 169,016 B | 17.933s | 204,195 | 204,281 | PASS | 0 | 0.096s | PASS |
| 2 | 300 | 159,880 B | 18.037s | 204,495 | 204,581 | PASS | 0 | 0.085s | PASS |

两轮恢复期间日志：

```text
崩溃恢复 cap: redo 304 条, undo 0 条
崩溃恢复 cap: redo 300 条, undo 0 条
```

- `base_rows`：203,891 → 204,195；`base_next`：203,978 → 204,282
  （源表存在历史 ID 间隙，因此用 base_next + 连续 ID 公式验证）；
- 所有已报告成功的行（报告 `rows_ok=300`）在恢复后都保留；
- 恢复后 `rows_after`、`last_id` 与连续公式一致；WAL 最终清零；
- 崩溃前 `.btstats` 存在但已过期，恢复后重新生成；clean reopen 无需全扫；
- 迭代 1 恢复比报告多 4 行（304 vs 300），迭代 2 多 0 行；
  说明崩溃时可能有已提交但进度文件尚未记录的尾部写入，验证按“至少报告行”；
- 恢复 open 约 18s（200k 数据，WAL 使 btstats 失效后走 BTree 扫描）；
  clean reopen 约 0.09s。

## 复现

```powershell
python scripts\crash_recovery_test.py `
  --source-dir D:\lightdb_capacity\data_200k_2k_idx7 `
  --work-dir D:\lightdb_capacity\data_crash_200k `
  --iterations 2 --kill-after-rows 300 `
  --report benchmarks\crash_recovery_200k_20261218.json
```

工作目录 `data_crash_200k` 保留用于复核；不用于正常 soak。
