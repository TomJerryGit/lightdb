"""binlog 状态文件：干净重启后的首次 DML 不应扫描全部历史文件。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.db.database import Database
from lightdb.replication.append_only_binlog import (
    AppendOnlyBinlog, STATE_FILE,
)
from lightdb.sql.executor import Executor


def test_first_dml_after_reopen_skips_binlog_scan(tmp_path, monkeypatch):
    path = str(tmp_path / 'state_fast')
    db = Database(path)
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        ex.execute_sql('INSERT INTO t VALUES (1, 10), (2, 20)', {})
    finally:
        db.shutdown()

    state = Path(path) / 'binlog' / STATE_FILE
    assert state.is_file(), 'clean shutdown should write binlog state'

    def forbidden(self, path_, repair_tail):
        raise AssertionError('state should avoid scanning unchanged binlog')

    monkeypatch.setattr(AppendOnlyBinlog, '_scan_file', forbidden)
    db2 = Database(path)
    try:
        ex2 = Executor(db2)
        # 首次 DML 会惰性打开 binlog writer；必须走状态文件，不触发全量扫描。
        r = ex2.execute_sql('INSERT INTO t VALUES (3, 30)', {})
        assert r.get('type') != 'error', r
        assert ex2.execute_sql(
            'SELECT COUNT(*) FROM t', {}).get('rows') == [(3,)]
    finally:
        db2.shutdown()
