"""COUNT(*) 可见性快路径回归（含 DELETE 墓碑 / UPDATE 版本）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.db.database import Database
from lightdb.sql.executor import Executor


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
