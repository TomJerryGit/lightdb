"""只读查询不应触发 append-only binlog 全量初始化。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.db.database import Database
from lightdb.sql.executor import Executor


def test_select_does_not_initialize_binlog(tmp_path, monkeypatch):
    path = str(tmp_path / 'select_no_binlog')
    db = Database(path)
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        ex.execute_sql('INSERT INTO t VALUES (1, 10)', {})
        assert ex.execute_sql(
            'SELECT v FROM t WHERE id = 1', {}).get('rows') == [(10,)]
    finally:
        db.shutdown()

    # 重新打开后，只读查询不得调用 binlog_log（它会扫描全部历史 binlog）。
    monkeypatch.setattr(
        Database, 'binlog_log',
        property(lambda self: (_ for _ in ()).throw(
            AssertionError('SELECT must not initialize binlog'))))
    db2 = Database(path)
    try:
        ex2 = Executor(db2)
        assert ex2.execute_sql(
            'SELECT v FROM t WHERE id = 1', {}).get('rows') == [(10,)]
        assert ex2.execute_sql('SELECT COUNT(*) FROM t', {}).get('rows') == [(1,)]
    finally:
        db2.shutdown()
