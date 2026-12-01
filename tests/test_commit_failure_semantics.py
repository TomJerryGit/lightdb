"""COMMIT 失败语义：写盘 / fsync 失败时，客户端必须收到错误，不能"假成功"。

2026-12-01 审计 P0（见 docs/audit_2026-12-01/02_DURABILITY.md）：
`WAL._flush_locked` 曾对 `flush()+fsync()` 一律 `except: pass`，
`Database.commit` 再吞一层只记日志，客户端仍收到 "Committed"，
崩溃恢复时该事务被当作 loser 撤销 —— 已确认提交的数据丢失。

三个用例都通过子进程 + `os._exit(0)` 模拟硬杀，断言：
1) 客户端看到的是 error（而不是 ok）；
2) 重新打开数据目录后，该事务的数据不可见（未提交）。
"""
import os
import subprocess
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_ENV = {**os.environ, 'PYTHONPATH': ROOT,
        'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}


def _run_crash_script(tmp_path, body: str) -> str:
    """在子进程里跑 body，返回写出的 result（进程以 os._exit(0) 结束）。"""
    data = str(tmp_path / 'data')
    result = str(tmp_path / 'result.txt')
    script = textwrap.dedent(body).replace('__DATA__', data.replace('\\', '\\\\')) \
        .replace('__RESULT__', result.replace('\\', '\\\\')) \
        .replace('__ROOT__', ROOT.replace('\\', '\\\\'))
    proc = subprocess.run([sys.executable, '-c', script], cwd=ROOT,
                          env=_ENV, timeout=180, check=False,
                          capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    assert proc.returncode == 0, (
        f'子进程异常退出 {proc.returncode}\nSTDOUT:\n{proc.stdout}\n'
        f'STDERR:\n{proc.stderr}')
    with open(result, encoding='utf-8') as f:
        return f.read().strip()


def _reopen_count(tmp_path, table='t'):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor
    db = Database(str(tmp_path / 'data'))
    try:
        ex = Executor(db)
        res = ex.execute_sql(f'SELECT COUNT(*) FROM {table}', {})
        assert res['type'] in ('result', 'resultset'), res
        return res['rows'][0][0]
    finally:
        db.shutdown()


def test_commit_record_write_failure_reports_error_and_loses_data(tmp_path):
    """COMMIT 记录写失败（ENOSPC）：必须返回 error，且数据不被提交。"""
    body = '''
        import os, sys
        sys.path.insert(0, r"__ROOT__")
        import lightdb.storage.wal as W
        from lightdb.db.database import Database
        from lightdb.sql.executor import Executor

        _orig_log = W.WAL.log
        def failing_log(self, txn_id, rtype, data, sync=False):
            if rtype == 'COMMIT':
                raise OSError(28, 'ENOSPC (injected)')
            return _orig_log(self, txn_id, rtype, data, sync=sync)
        W.WAL.log = failing_log

        db = Database(r"__DATA__")
        ex = Executor(db)
        ex.execute_sql("CREATE TABLE t (id INT PRIMARY KEY, v INT)", {})
        s = {}
        ex.execute_sql("BEGIN", s)
        ex.execute_sql("INSERT INTO t VALUES (1, 1)", s)
        res = ex.execute_sql("COMMIT", s)
        open(r"__RESULT__", "w", encoding="utf-8").write(res.get("type", "?"))
        os._exit(0)
    '''
    result = _run_crash_script(tmp_path, body)
    assert result == 'error', f'COMMIT 失败却返回了 {result!r}（应为 error）'
    assert _reopen_count(tmp_path) == 0, 'COMMIT 失败的事务在崩溃后仍然可见'


def test_commit_fsync_failure_reports_error(tmp_path):
    """COMMIT 期间 fsync 抛 EIO：必须返回 error（不能静默成功）。"""
    body = '''
        import os, sys
        sys.path.insert(0, r"__ROOT__")
        import lightdb.storage.wal as W
        from lightdb.db.database import Database
        from lightdb.sql.executor import Executor

        def failing_fsync(fd):
            raise OSError(5, 'EIO (injected)')
        W.os.fsync = failing_fsync

        db = Database(r"__DATA__")
        ex = Executor(db)
        ex.execute_sql("CREATE TABLE t (id INT PRIMARY KEY, v INT)", {})
        s = {}
        ex.execute_sql("BEGIN", s)
        ex.execute_sql("INSERT INTO t VALUES (1, 1)", s)
        res = ex.execute_sql("COMMIT", s)
        open(r"__RESULT__", "w", encoding="utf-8").write(res.get("type", "?"))
        os._exit(0)
    '''
    result = _run_crash_script(tmp_path, body)
    assert result == 'error', f'fsync 失败却返回了 {result!r}（应为 error）'


def test_autocommit_commit_failure_reports_error_and_loses_row(tmp_path):
    """autocommit 语句的 COMMIT 落盘失败：语句必须报错，崩溃后该行不可见。"""
    body = '''
        import os, sys
        sys.path.insert(0, r"__ROOT__")
        import lightdb.storage.wal as W
        from lightdb.db.database import Database
        from lightdb.sql.executor import Executor

        def failing_commit_async(self, txn_id):
            raise OSError(28, 'ENOSPC (injected)')
        W.WAL.commit_async = failing_commit_async

        db = Database(r"__DATA__")
        ex = Executor(db)
        ex.execute_sql("CREATE TABLE t (id INT PRIMARY KEY, v INT)", {})
        res = ex.execute_sql("INSERT INTO t VALUES (1, 1)", {})
        open(r"__RESULT__", "w", encoding="utf-8").write(res.get("type", "?"))
        os._exit(0)
    '''
    result = _run_crash_script(tmp_path, body)
    assert result == 'error', f'autocommit COMMIT 失败却返回了 {result!r}'
    assert _reopen_count(tmp_path) == 0, '未提交成功的 autocommit 行崩溃后仍然可见'
