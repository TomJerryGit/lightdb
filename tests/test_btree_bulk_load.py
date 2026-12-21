"""BTree 排序批量构建（崩溃恢复索引重建）回归。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lightdb.storage.buffer_pool import BufferPool
from lightdb.storage.btree import BTree


def test_bulk_load_multilevel_scan_and_search(tmp_path):
    bp = BufferPool(str(tmp_path / 'bulk.dat'), capacity=64)
    try:
        entries = [(i, 1, 0) for i in range(12000)]
        bt = BTree(bp)
        bt.bulk_load(entries)
        assert bt.count() == 12000
        assert list(bt.scan()) == entries
        for key in (0, 1, 99, 100, 9999, 11999):
            assert bt.search(key) == (1, 0)
        assert bt.search(12000) is None
        assert bt.search(-1) is None
        # 叶子链与内部层都经过批量构建；再插入/删除仍可正常工作。
        bt.insert(12000, 2, 3)
        assert bt.count() == 12001
        assert bt.search(12000) == (2, 3)
        assert bt.delete(12000)
        assert bt.search(12000) is None
        assert bt.count() == 12000
    finally:
        bp.close()


def test_bulk_load_empty_tree(tmp_path):
    bp = BufferPool(str(tmp_path / 'bulk_empty.dat'), capacity=16)
    try:
        bt = BTree(bp)
        bt.bulk_load([])
        assert bt.count() == 0
        assert list(bt.scan()) == []
        assert bt.search(1) is None
    finally:
        bp.close()
