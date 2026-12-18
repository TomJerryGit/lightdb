"""缓冲池容量接入回归：默认 16384 页，环境变量可覆盖，不能退回硬编码 500。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.config import Config
from lightdb.db.database import Database
from lightdb.db.table import Table
from lightdb.sql.executor import Executor
from lightdb.storage.buffer_pool import BufferPool
from lightdb.storage.page import PAGE_TYPE_BTREE_LEAF, PAGE_TYPE_HEAP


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


def test_eviction_prefers_heap_pages(tmp_path):
    """全表扫描读入堆页时，BTree 页应保留在缓冲池中。"""
    bp = BufferPool(str(tmp_path / 'btree_keep.dat'), capacity=4)
    try:
        btree_pids = [bp.new_page(PAGE_TYPE_BTREE_LEAF).page_id
                      for _ in range(3)]
        for _ in range(4):
            bp.new_page(PAGE_TYPE_HEAP)
        assert all(pid in bp.frames for pid in btree_pids)
        assert len(bp.frames) <= 4
    finally:
        bp.close()


def test_evicted_page_buffer_reuse_preserves_rows(tmp_path):
    """复用 Page 缓冲不能串页；读回内容必须与写入一致。"""
    bp = BufferPool(str(tmp_path / 'reuse.dat'), capacity=8)
    try:
        rows = {}
        for i in range(20):
            page = bp.new_page(PAGE_TYPE_HEAP)
            sid = page.insert_row(('row-%d' % i).encode('ascii'))
            assert sid is not None
            rows[page.page_id] = ('row-%d' % i).encode('ascii')
        for pid, row in rows.items():
            page = bp.get_page(pid)
            assert page is not None
            assert page.get_row(0) == row
        assert bp.evictions > 0
        assert bp.reused > 0
        assert len(bp.frames) <= 8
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
