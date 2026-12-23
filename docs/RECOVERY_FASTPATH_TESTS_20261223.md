# 恢复 BTree 快路径回退自动化测试（2026-12-23）

新增测试文件：`tests/test_recovery_fastpath_fallback.py`

每个用例用独立子进程写入 WAL 后 `os._exit(0)`（不经 clean shutdown），
父进程重新打开恢复并校验。覆盖：

1. **BTree 计数校验失败 → 回退完整重建**
   - 5 行基线 + WAL 写入 2 行；打开前 monkeypatch
     `Table._btstats_count_matches_btree` 返回 False；
   - 断言 `_rebuild_index_after_recovery` 被调用；
   - 恢复后 7 行、最后一行值正确。

2. **UPDATE 目标不在 BTree → 回退全堆索引**
   - 5 行基线，子进程 UPDATE id=3 后崩溃；
   - 父进程用低层 BTree 删掉 id=3 的索引项（保留堆行、btstats）；
   - 断言 `_build_recovery_heap_index` 被调用、`_build_recovery_heap_index_from_btree`
     未被调用；
   - 恢复后 id=3 新值生效，行数 5。

3. **同事务 INSERT + UPDATE**
   - `BEGIN → INSERT id=10 → UPDATE id=10 → COMMIT` 后崩溃；
   - 恢复后 id=10=200，COUNT=2。

4. **多表 WAL**
   - t1 插入/删除、t2 更新同批崩溃；
   - 恢复后 t1/t2 各自行与值正确。

运行：

```powershell
python -m pytest tests\test_recovery_fastpath_fallback.py -q
# 4 passed
```

这些测试覆盖快路径的失败回退与事务/多表组合；仍不覆盖断电语义和
物理介质损坏。
