# 故障注入矩阵（2026-12-01 审计 B-04）

> 目的：把"磁盘/锁出故障时必须显式报错、不能静默成功或崩溃"变成**常驻测试**。
> 工具：[`tests/faults.py`](../tests/faults.py)　测试：[`tests/test_fault_injection.py`](../tests/test_fault_injection.py)

## 设计原则

| 原则 | 做法 |
|---|---|
| 窄接缝 | WAL 的 fsync 走 [`wal._FSYNC`](../lightdb/storage/wal.py)（模块级可替换点）；不 patch 全局 `os.fsync`，避免误伤同进程其它线程 |
| 可恢复 | 所有注入器是 context manager，`finally` 还原 |
| 真实字节 | 半写/损坏用真实文件截断/翻转，不模拟文件系统 |
| 崩溃用子进程 | 需要"重启后"语义的用例用子进程 + `os._exit(0)`，避免测试进程被污染 |

## 矩阵

| # | 故障 | 注入方式 | 期望 | 用例 |
|---|---|---|---|---|
| 1 | 显式 COMMIT 的 fsync 失败（EIO） | `fsync_error()` 替换 `wal._FSYNC` | 客户端收到 `1105`；重启后该事务不可见 | `test_commit_fsync_eio_reports_error_and_rolls_back` |
| 2 | COMMIT 记录写失败（ENOSPC） | `wal_log_error()` 替换 `WAL.log` | 客户端收到错误；重启后不可见 | `test_commit_wal_write_failure_reports_error` |
| 3 | WAL 尾部半写（掉电 torn write） | `truncate_tail()` 截掉最后 12 字节 | 重开不崩溃；已提交行保留；`integrity_scan` 一致；还能继续写 | `test_torn_wal_tail_is_tolerated` |
| 4 | WAL 非尾部损坏 | `flip_byte()` 破坏第一条记录 | **拒绝启动**（`WalCorruptionError`），不静默跳过 | `test_mid_wal_corruption_refuses_startup` |
| 5 | 行锁等待超时 | `short_lock_timeout(0.2)` | 返回错误（含"锁"字样）、3 秒内返回、事务可回滚 | `test_lock_timeout_surfaces_error` |
| 6 | 旧格式 WAL（无 crc 字段） | 删除记录中的 crc | 兼容读取，不因升级拒绝启动 | `test_legacy_wal_without_crc_is_accepted` |
| 7 | 显式逃生口 | `LIGHTDB_WAL_TOLERATE_CORRUPTION=1` | 跳过损坏记录并记 ERROR（默认不允许） | `test_corruption_tolerated_only_with_explicit_env` |
| 8 | 元数据 fsync 失败（EIO） | `meta_fsync_error()` 替换 `database._FSYNC` | `save_meta` 抛错；旧 `_meta.json` 不变；重启仍能见表 | `test_save_meta_failure_keeps_previous_meta` |
| 9 | `_meta.json` 损坏 | 写入半截 JSON | 拒绝启动（`MetaCorruptionError`）；仅 `LIGHTDB_META_TOLERATE_CORRUPTION=1` 可跳过 | `test_corrupted_meta_refuses_startup` |
| 10 | autocommit 多行 UPDATE 中途锁超时 | 占住行锁 + `short_lock_timeout` | **整条语句回滚**（行值不变，重启一致） | `test_autocommit_multirow_update_rolls_back_on_lock_timeout` |
| 11 | autocommit 多行 DELETE 中途锁超时 | 同上 | 整条语句回滚（行数不变） | `test_autocommit_multirow_delete_rolls_back_on_lock_timeout` |

补充：COMMIT 失败的**客户端语义**（子进程崩溃 + 重启断言）在
[`tests/test_commit_failure_semantics.py`](../tests/test_commit_failure_semantics.py) 单独覆盖。

## 已知缺口（不伪装通过）

1. **fsync 失败后的物理回滚是尽力而为**：`abort()` 自身也可能因磁盘故障失败，
   此时只保证客户端收到错误、事务在恢复时被判 loser。

> **已修复 2026-12-01**：
> - WAL 记录带 CRC32，非尾部损坏 `WalCorruptionError` 拒绝启动（尾部半写仍容忍）；
> - **autocommit 多行 UPDATE/DELETE 语句级原子性**：也压物理 undo，失败时
>   `abort_txn + wal.abort` 整条回滚（此前 `finally` 会写 COMMIT，留下部分更新）；
> - `_meta.json` 写后 fsync，损坏默认拒绝启动；
> - 显式 COMMIT 强制 binlog fsync，COMMIT 写失败统一 1105 且尽力回滚。

## 运行

```powershell
# 故障注入全集（约 15s）
python -m pytest tests/test_fault_injection.py -q

# 只看已知缺口
python -m pytest tests/test_fault_injection.py -q -rxX

# 崩溃语义（子进程）
python -m pytest tests/test_commit_failure_semantics.py -q
```

CI 中这些用例随全量测试执行；`xfail` 不计失败，但会出现在 `-rxX` 摘要里，
避免"静默通过"。
