"""COUNT(*) 可见性快路径回归（含 DELETE 墓碑 / UPDATE 版本）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.db.database import Database
from lightdb.sql.executor import Executor
from lightdb.storage.btree import BTree


def test_count_visible_excludes_deleted_and_uses_latest_version(tmp_path):
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    try:
        assert ex.execute_sql(
            'CREATE TABLE t (id INT PRIMARY KEY, v INT)', {}).get('type') \
            not in ('error', None)
        for i in range(10):
            ex.execute_sql(
                'INSERT INTO t VALUES (%d, %d)' % (i, i * 10), {})
        for pk in (1, 3, 5):
            r = ex.execute_sql('DELETE FROM t WHERE id = %d' % pk, {})
            assert r.get('type') == 'ok', r
        ex.execute_sql('UPDATE t SET v = 999 WHERE id = 2', {})
        tbl = db.get_table('t')
        assert tbl.bt.count() == 10
        assert tbl.count_visible() == 7
        # 默认 OLAP 与单遍快路径结果一致（仍应走 OLAP 分派）。
        r = ex.execute_sql('SELECT COUNT(*) FROM t', {})
        assert r.get('type') == 'resultset'
        assert r['rows'] == [(7,)]
        # 显式关闭 OLAP 走行存路径，小表也必须一致。
        ex.olap_dispatch = False
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(7,)]
    finally:
        db.shutdown()


def test_visible_count_cache_persists_and_invalidates(tmp_path):
    path = str(tmp_path / 'db')
    db = Database(path)
    ex = Executor(db)
    assert ex.execute_sql(
        'CREATE TABLE t (id INT PRIMARY KEY, v INT)', {}).get('type') \
        not in ('error', None)
    for i in range(5):
        assert ex.execute_sql(
            'INSERT INTO t VALUES (%d, %d)' % (i, i), {}).get('type') == 'ok'
    tbl = db.get_table('t')
    assert tbl.count_visible() == 5
    assert tbl._visible_count_cache == 5
    assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(5,)]
    db.shutdown()

    db2 = Database(path)
    ex2 = Executor(db2)
    try:
        assert db2.get_table('t').count_visible() == 5
        assert ex2.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(5,)]
        assert ex2.execute_sql('DELETE FROM t WHERE id = 1', {}).get('type') == 'ok'
        assert db2.get_table('t').count_visible() == 4
        assert ex2.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(4,)]
        assert db2.get_table('t').count_visible() == 4
        assert ex2.execute_sql('INSERT INTO t VALUES (9, 9)', {}).get('type') == 'ok'
        assert db2.get_table('t').count_visible() == 5
    finally:
        db2.shutdown()


def test_first_count_uses_incremental_cache_without_btree_scan(
        tmp_path, monkeypatch):
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        for i in range(2100):
            assert ex.execute_sql(
                'INSERT INTO t VALUES (%d, %d)' % (i, i), {})['type'] == 'ok'
        tbl = db.get_table('t')
        assert tbl._visible_count_cache == 2100

        def forbidden_scan(*args, **kwargs):
            raise AssertionError('COUNT(*) should use the maintained cache')

        monkeypatch.setattr(BTree, 'scan', forbidden_scan)
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(2100,)]
        ex.olap_dispatch = False
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(2100,)]
    finally:
        db.shutdown()


def test_old_parallel_path_excludes_tombstones(tmp_path):
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        for i in range(2100):
            ex.execute_sql('INSERT INTO t VALUES (%d, %d)' % (i, i), {})
        for i in range(10):
            assert ex.execute_sql(
                'DELETE FROM t WHERE id = %d' % i, {})['type'] == 'ok'
        ex.olap_dispatch = False
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(2090,)]
        # 无缓存时也必须走单遍可见计数，不能把墓碑算进去。
        db.get_table('t')._visible_count_cache = None
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(2090,)]
    finally:
        db.shutdown()


def test_visible_count_cache_invalidated_by_explicit_txn(tmp_path):
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        for i in range(3):
            ex.execute_sql('INSERT INTO t VALUES (%d, %d)' % (i, i), {})
        assert db.get_table('t')._visible_count_cache == 3
        s = {}
        assert ex.execute_sql('BEGIN', s).get('type') != 'error'
        assert ex.execute_sql('INSERT INTO t VALUES (9, 9)', s).get('type') == 'ok'
        assert ex.execute_sql('SELECT COUNT(*) FROM t', s)['rows'] == [(4,)]
        assert db.get_table('t')._visible_count_cache is None
        assert ex.execute_sql('ROLLBACK', s).get('type') != 'error'
        assert ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'] == [(3,)]
    finally:
        db.shutdown()


def test_visible_count_cache_not_used_for_old_snapshot(tmp_path):
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        for i in range(3):
            ex.execute_sql('INSERT INTO t VALUES (%d, %d)' % (i, i), {})
        tbl = db.get_table('t')
        assert tbl._visible_count_cache == 3
        a = {}
        assert ex.execute_sql('BEGIN', a).get('type') != 'error'
        rv_a = a['txn']['read_view']
        b = {}
        assert ex.execute_sql('BEGIN', b).get('type') != 'error'
        assert ex.execute_sql('INSERT INTO t VALUES (9, 9)', b)['type'] == 'ok'
        assert ex.execute_sql('COMMIT', b)['type'] != 'error'
        # A 的旧快照仍应看到 3 行；先让当前提交态查询把缓存置为 4。
        assert tbl.count_visible() == 4
        assert tbl.count_visible(rv_a) == 3
    finally:
        db.shutdown()
