"""恢复 BTree 快路径的回退自动化测试。

每个崩溃场景在独立子进程中真实写入 WAL 后 os._exit（不落 btstats、不
truncate WAL），父进程重新打开并验证；必要时先破坏磁盘 BTree 再恢复。
"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, ROOT)

from lightdb.db.database import Database
from lightdb.db.table import Table
from lightdb.sql.executor import Executor
from lightdb.storage.btree import BTree
from lightdb.storage.buffer_pool import BufferPool


def _new_clean_db(tmp_path, name, setup_sql):
    path = str(tmp_path / name)
    db = Database(path)
    ex = Executor(db)
    try:
        for sql in setup_sql:
            r = ex.execute_sql(sql, {})
            assert r.get('type') != 'error', (sql, r)
    finally:
        db.shutdown()
    return path


def _crash_child(data, body):
    script = textwrap.dedent('''
        import os, sys
        sys.path.insert(0, {root!r})
        from lightdb.db.database import Database
        from lightdb.sql.executor import Executor
        db = Database({data!r})
        ex = Executor(db)
    ''').format(root=ROOT, data=data)
    script += textwrap.dedent(body)
    script += '\nos._exit(0)\n'
    env = {**os.environ, 'PYTHONPATH': ROOT, 'PYTHONUTF8': '1',
           'PYTHONIOENCODING': 'utf-8'}
    proc = subprocess.run([sys.executable, '-c', script], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]


def _delete_btree_key(data, table, pk):
    """低层直接从磁盘 BTree 删一个索引项（不改堆、不改 btstats）。"""
    root = int((Path(data) / f'{table}.btroot').read_text().strip())
    bp = BufferPool(str(Path(data) / f'{table}.dat'), capacity=64)
    try:
        bt = BTree(bp, root_page_id=root)
        assert bt.delete(pk)
        bp.flush()
        (Path(data) / f'{table}.btroot').write_text(
            str(bt.root_page_id), encoding='utf-8')
    finally:
        bp.close()


def test_btree_count_validation_failure_falls_back(tmp_path, monkeypatch):
    path = _new_clean_db(tmp_path, 'count_fail', [
        'CREATE TABLE t (id INT PRIMARY KEY, v INT)',
        'INSERT INTO t VALUES (1, 10), (2, 20), (3, 30), (4, 40), (5, 50)',
    ])
    _crash_child(path, '''
        for i in (6, 7):
            ex.execute_sql("INSERT INTO t VALUES (%d, %d)" % (i, i * 10), {})
    ''')

    calls = []
    original = Table._rebuild_index_after_recovery

    def spy(self):
        calls.append(self.name)
        return original(self)

    monkeypatch.setattr(Table, '_btstats_count_matches_btree',
                        lambda self, *a: False)
    monkeypatch.setattr(Table, '_rebuild_index_after_recovery', spy)
    db = Database(path)
    try:
        assert calls == ['t'], calls
        ex = Executor(db)
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(7,)]
        assert ex.execute_sql(
            'SELECT v FROM t WHERE id = 7', {})['rows'] == [(70,)]
    finally:
        db.shutdown()


def test_missing_update_target_falls_back_to_heap_index(tmp_path, monkeypatch):
    path = _new_clean_db(tmp_path, 'target_missing', [
        'CREATE TABLE t (id INT PRIMARY KEY, v INT)',
        'INSERT INTO t VALUES (1, 10), (2, 20), (3, 30), (4, 40), (5, 50)',
    ])
    _crash_child(path, '''
        ex.execute_sql("UPDATE t SET v = 999 WHERE id = 3", {})
    ''')
    _delete_btree_key(path, 't', 3)       # 模拟崩溃后目标索引项丢失

    full_calls = []
    btree_calls = []
    orig_full = Table._build_recovery_heap_index
    orig_btree = Table._build_recovery_heap_index_from_btree

    def spy_full(self, only_keys=None):
        full_calls.append(only_keys)
        return orig_full(self, only_keys)

    def spy_btree(self, keys):
        btree_calls.append(set(keys))
        return orig_btree(self, keys)

    monkeypatch.setattr(Table, '_build_recovery_heap_index', spy_full)
    monkeypatch.setattr(Table, '_build_recovery_heap_index_from_btree',
                        spy_btree)
    db = Database(path)
    try:
        assert full_calls, 'target missing must use full heap index fallback'
        assert not btree_calls, 'target missing must not use BTree index path'
        ex = Executor(db)
        assert ex.execute_sql(
            'SELECT v FROM t WHERE id = 3', {})['rows'] == [(999,)]
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(5,)]
    finally:
        db.shutdown()


def test_same_txn_insert_update_committed_recovery(tmp_path):
    path = _new_clean_db(tmp_path, 'same_txn', [
        'CREATE TABLE t (id INT PRIMARY KEY, v INT)',
        'INSERT INTO t VALUES (1, 10)',
    ])
    _crash_child(path, '''
        s = {}
        assert ex.execute_sql('BEGIN', s).get('type') != 'error'
        assert ex.execute_sql("INSERT INTO t VALUES (10, 100)", s).get('type') == 'ok'
        assert ex.execute_sql("UPDATE t SET v = 200 WHERE id = 10", s).get('type') == 'ok'
        assert ex.execute_sql('COMMIT', s).get('type') == 'ok'
    ''')
    db = Database(path)
    try:
        ex = Executor(db)
        assert ex.execute_sql(
            'SELECT id, v FROM t ORDER BY id', {})['rows'] == [(1, 10), (10, 200)]
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(2,)]
    finally:
        db.shutdown()


def test_multi_table_wal_recovery(tmp_path):
    path = _new_clean_db(tmp_path, 'multi_table', [
        'CREATE TABLE t1 (id INT PRIMARY KEY, v INT)',
        'CREATE TABLE t2 (id INT PRIMARY KEY, v INT)',
        'INSERT INTO t1 VALUES (1, 10), (2, 20)',
        'INSERT INTO t2 VALUES (1, 30), (2, 40)',
    ])
    _crash_child(path, '''
        assert ex.execute_sql("INSERT INTO t1 VALUES (3, 30)", {}).get('type') == 'ok'
        assert ex.execute_sql("DELETE FROM t1 WHERE id = 1", {}).get('type') == 'ok'
        assert ex.execute_sql("UPDATE t2 SET v = 400 WHERE id = 2", {}).get('type') == 'ok'
    ''')
    db = Database(path)
    try:
        ex = Executor(db)
        assert ex.execute_sql(
            'SELECT id, v FROM t1 ORDER BY id', {})['rows'] == [(2, 20), (3, 30)]
        assert ex.execute_sql(
            'SELECT id, v FROM t2 ORDER BY id', {})['rows'] == [(1, 30), (2, 400)]
        assert ex.execute_sql('SELECT COUNT(*) FROM t1', {})['rows'] == [(2,)]
        assert ex.execute_sql('SELECT COUNT(*) FROM t2', {})['rows'] == [(2,)]
    finally:
        db.shutdown()
