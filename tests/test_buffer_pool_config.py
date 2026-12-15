"""缓冲池容量接入回归：默认 16384 页，环境变量可覆盖，不能退回硬编码 500。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.config import Config
from lightdb.db.database import Database
from lightdb.db.table import Table
from lightdb.sql.executor import Executor
from lightdb.storage.buffer_pool import BufferPool


def test_eviction_respects_capacity(tmp_path):
    bp = BufferPool(str(tmp_path / 'evict.dat'), capacity=8)
    try:
        for _ in range(40):
            bp.new_page()
        for pid in range(1, 40):
            assert bp.get_page(pid) is not None
        assert len(bp.frames) <= 8
        assert bp.evictions > 0
    finally:
        bp.close()


def test_table_buffer_pool_default_and_env(tmp_path, monkeypatch):
    monkeypatch.delenv('LIGHTDB_BUFFER_POOL_SIZE', raising=False)
    db = Database(str(tmp_path / 'buf_default'))
    ex = Executor(db)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        assert db.get_table('t').bp.capacity == 16384
        assert Table.buffer_pool_pages_default == 16384
        assert Config().buffer_pool_size == 16384
    finally:
        db.shutdown()

    monkeypatch.setenv('LIGHTDB_BUFFER_POOL_SIZE', '64')
    db2 = Database(str(tmp_path / 'buf_env'))
    ex2 = Executor(db2)
    try:
        ex2.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        assert db2.get_table('t').bp.capacity == 64
    finally:
        db2.shutdown()
