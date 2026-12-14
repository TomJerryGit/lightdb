"""索引-only COUNT(*) 的正确性与安全回退。"""
from pathlib import Path

from lightdb.db.database import Database
from lightdb.sql.executor import Executor


def _make_table(tmp_path: Path):
    db = Database(str(tmp_path / 'idx_count'))
    ex = Executor(db)
    r = ex.execute_sql(
        'CREATE TABLE t (id INT PRIMARY KEY, v INT, note VARCHAR(20))', {})
    assert r.get('type') != 'error', r
    for i in range(1, 1001):
        ex.execute_sql(
            f"INSERT INTO t VALUES ({i}, {i % 100}, 'n{i}')", {})
    r = ex.execute_sql('CREATE INDEX idx_t_v ON t (v)', {})
    assert r.get('type') != 'error', r
    return db, ex


def test_index_count_matches_full_count(tmp_path):
    db, ex = _make_table(tmp_path)
    try:
        r = ex.execute_sql(
            'SELECT COUNT(*) FROM t WHERE v BETWEEN 40 AND 60', {})
        assert r.get('type') == 'resultset', r
        # 21 个 v 值 × 每个 10 行
        assert r['rows'] == [(210,)]
        r2 = ex.execute_sql('SELECT COUNT(*) FROM t WHERE v = 50', {})
        assert r2['rows'] == [(10,)]
    finally:
        db.shutdown()


def test_index_count_falls_back_with_active_read_view(tmp_path):
    db, ex = _make_table(tmp_path)
    try:
        tbl = db.get_table('t')
        tbl._rebuild_secondary_maps()
        where = {'and': [
            {'column': 'v', 'op': '>=', 'value': 40},
            {'column': 'v', 'op': '<=', 'value': 60}]}
        assert tbl.count_index_only(where) == 210
        tbl._read_views[999] = object()
        try:
            assert tbl.count_index_only(where) is None
        finally:
            tbl._read_views.pop(999, None)
    finally:
        db.shutdown()


def test_index_count_rejects_uncovered_where(tmp_path):
    db, ex = _make_table(tmp_path)
    try:
        tbl = db.get_table('t')
        tbl._rebuild_secondary_maps()
        where = {'and': [
            {'column': 'v', 'op': '>=', 'value': 40},
            {'column': 'id', 'op': '>', 'value': 100}]}
        assert tbl.count_index_only(where) is None
    finally:
        db.shutdown()


def test_index_count_survives_implicit_read_views(tmp_path):
    """点查产生的 implicit read-view 不应禁用索引-only COUNT。"""
    db, ex = _make_table(tmp_path)
    try:
        for i in range(1, 6):
            ex.execute_sql(f'SELECT v FROM t WHERE id = {i}', {})
        r = ex.execute_sql(
            'SELECT COUNT(*) FROM t WHERE v BETWEEN 40 AND 60', {})
        assert r['rows'] == [(210,)]
        # 自动提交 SELECT 不应把只读快照永久塞进 active_txns
        assert len(db.mvcc.active_txns) == 0
    finally:
        db.shutdown()


def test_index_count_ignores_read_only_active_snapshot(tmp_path):
    """只读快照不应禁用索引 COUNT；有 physical_undo 的写事务必须回退。"""
    db, ex = _make_table(tmp_path)
    try:
        tbl = db.get_table('t')
        tbl._rebuild_secondary_maps()
        where = {'and': [
            {'column': 'v', 'op': '>=', 'value': 40},
            {'column': 'v', 'op': '<=', 'value': 60}]}
        db.mvcc.active_txns[999] = object()   # 只读快照，无 undo
        try:
            assert tbl.count_index_only(where) == 210
            db.mvcc.physical_undo[999] = [{'k': 'v'}]  # 标记真实写入
            assert tbl.count_index_only(where) is None
        finally:
            db.mvcc.active_txns.pop(999, None)
            db.mvcc.physical_undo.pop(999, None)
    finally:
        db.shutdown()


def test_index_count_after_delete_and_update(tmp_path):
    db, ex = _make_table(tmp_path)
    try:
        # 删除 v=50 的 10 行，再把 id=11 的 v 改成 50
        ex.execute_sql('DELETE FROM t WHERE v = 50', {})
        ex.execute_sql('UPDATE t SET v = 50 WHERE id = 11', {})
        r = ex.execute_sql('SELECT COUNT(*) FROM t WHERE v = 50', {})
        assert r['rows'] == [(1,)]
    finally:
        db.shutdown()
