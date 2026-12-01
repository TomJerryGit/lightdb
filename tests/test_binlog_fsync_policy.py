"""binlog fsync 策略（2026-12-01 审计 P1）。

不变量：**WAL 已 fsync 的提交，其 binlog 组也必须 fsync**
（否则掉电后主库有数据、binlog 没有 → 从库永久缺行）。

策略：
* 显式 `COMMIT` → `commit_group(sync=True)`；
* 语句级 autocommit（多值 INSERT）→ `commit_group(sync=False)`，
  与 WAL "只 flush 不 fsync" 的档位一致，允许一起丢尾部；
* 全局开关 `LIGHTDB_BINLOG_FSYNC` 只影响未显式传 sync 的调用（DDL/兼容）。
"""
from lightdb.db.database import Database
from lightdb.replication.append_only_binlog import AppendOnlyBinlog
from lightdb.sql.executor import Executor


def _make(tmp_path):
    db = Database(str(tmp_path / 'data'), allow_empty_password=True)
    return db, Executor(db)


def _count_syncs(log):
    calls = {'n': 0}
    original = log._sync

    def counting():
        calls['n'] += 1
        return original()

    log._sync = counting
    return calls


def test_commit_group_sync_flag_is_honored(tmp_path):
    log = AppendOnlyBinlog(str(tmp_path))
    try:
        calls = _count_syncs(log)
        gid = log.new_group_id()
        log.record(gid, 'INSERT', 't', {'pk': 1})
        log.commit_group(gid, sync=True)
        assert calls['n'] == 1

        gid2 = log.new_group_id()
        log.record(gid2, 'INSERT', 't', {'pk': 2})
        log.commit_group(gid2, sync=False)
        assert calls['n'] == 1, 'sync=False 不能触发 fsync'
    finally:
        log.close()


def test_explicit_commit_forces_binlog_fsync(tmp_path):
    db, ex = _make(tmp_path)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
        log = db.binlog_log
        assert log is not None
        calls = _count_syncs(log)

        session = {}
        ex.execute_sql('BEGIN', session)
        ex.execute_sql('INSERT INTO t VALUES (1)', session)
        result = ex.execute_sql('COMMIT', session)
        assert result['type'] == 'ok', result
        assert calls['n'] >= 1, '显式 COMMIT 未 fsync binlog'
    finally:
        db.shutdown()


def test_autocommit_statement_does_not_force_binlog_fsync(tmp_path):
    db, ex = _make(tmp_path)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
        log = db.binlog_log
        calls = _count_syncs(log)
        # 多值 INSERT 走语句级 commit_statement（autocommit 档）
        result = ex.execute_sql('INSERT INTO t VALUES (1), (2)', {})
        assert result['type'] == 'ok', result
        assert calls['n'] == 0, 'autocommit 语句不应强制 binlog fsync'
    finally:
        db.shutdown()


def test_env_flag_still_controls_default(tmp_path, monkeypatch):
    """未显式传 sync 时，LIGHTDB_BINLOG_FSYNC 决定是否 fsync。"""
    monkeypatch.setenv('LIGHTDB_BINLOG_FSYNC', '1')
    log = AppendOnlyBinlog(str(tmp_path))
    try:
        calls = _count_syncs(log)
        gid = log.new_group_id()
        log.record(gid, 'INSERT', 't', {'pk': 1})
        log.commit_group(gid)                    # sync=None → 用实例默认
        assert calls['n'] == 1
    finally:
        log.close()
