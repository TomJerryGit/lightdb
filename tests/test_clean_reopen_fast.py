"""干净重启不应为了空 WAL 全表扫描构建恢复索引。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.db.database import Database
from lightdb.db.table import Table
from lightdb.sql.executor import Executor


def test_clean_reopen_skips_recovery_heap_index(tmp_path, monkeypatch):
    path = str(tmp_path / 'clean_reopen')
    db = Database(path)
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        for i in range(1, 6):
            ex.execute_sql(f'INSERT INTO t VALUES ({i}, {i * 10})', {})
    finally:
        db.shutdown()

    called = []
    original = Table._build_recovery_heap_index

    def fail_if_scanned(self):
        called.append(True)
        return original(self)

    monkeypatch.setattr(Table, '_build_recovery_heap_index', fail_if_scanned)
    db2 = Database(path)
    try:
        assert called == [], 'clean reopen should not scan all heap pages'
        ex2 = Executor(db2)
        r = ex2.execute_sql('SELECT v FROM t WHERE id = 3', {})
        assert r.get('rows') == [(30,)]
    finally:
        db2.shutdown()


def test_btstats_sidecar_skips_btree_scan_on_clean_reopen(tmp_path, monkeypatch):
    """干净关闭写 .btstats；重开时不再扫描 BTree count/max PK。"""
    path = str(tmp_path / 'btstats_reopen')
    db = Database(path)
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        ex.execute_sql('INSERT INTO t VALUES (1, 10), (2, 20), (3, 30)', {})
    finally:
        db.shutdown()
    stats = tmp_path / 'btstats_reopen' / 't.btstats'
    assert stats.is_file()

    def forbidden(self):
        raise AssertionError('btstats should avoid BTree scan')

    monkeypatch.setattr(Table, '_scan_btree_stats', forbidden)
    db2 = Database(path)
    try:
        ex2 = Executor(db2)
        tbl = db2.get_table('t')
        assert tbl.bt._count == 3
        assert ex2.execute_sql(
            'SELECT v FROM t WHERE id = 2', {}).get('rows') == [(20,)]
        assert ex2.execute_sql(
            'INSERT INTO t VALUES (4, 40)', {}).get('type') != 'error'
    finally:
        db2.shutdown()


def test_reopen_uses_persisted_mvcc_epoch(tmp_path, monkeypatch):
    """有 mvcc_epoch 时，第二次打开不得再扫全表行头。"""
    path = str(tmp_path / 'epoch_reopen')
    db = Database(path)
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        ex.execute_sql('INSERT INTO t VALUES (1, 10), (2, 20)', {})
    finally:
        db.shutdown()

    meta_text = (tmp_path / 'epoch_reopen' / '_meta.json').read_text(
        encoding='utf-8')
    assert '"mvcc_epoch"' in meta_text

    def forbidden(self):
        raise AssertionError('persisted mvcc_epoch should avoid full scan')

    monkeypatch.setattr(Database, '_scan_persisted_max_tid', forbidden)
    db2 = Database(path)
    try:
        ex2 = Executor(db2)
        assert ex2.execute_sql(
            'SELECT v FROM t WHERE id = 1', {}).get('rows') == [(10,)]
        assert ex2.execute_sql(
            'INSERT INTO t VALUES (2, 20)', {}).get('rows') is None
        assert db2._mvcc_epoch and db2._mvcc_epoch >= 100000
    finally:
        db2.shutdown()
