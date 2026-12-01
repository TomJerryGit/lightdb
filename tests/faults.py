"""故障注入工具（2026-12-01 审计 B-04）。

只给测试用；生产代码不 import 本模块。设计原则：

* **窄接缝**：WAL 的 fsync 走 `wal._FSYNC`（模块级可替换点），不 patch 全局
  `os.fsync`，避免误伤同进程其它线程；
* **可恢复**：所有 context manager 在 finally 里还原；
* **文件级故障**用真实字节操作（截断/翻转），不模拟。

覆盖的故障类型：fsync EIO、WAL 写 ENOSPC、WAL 尾部半写、WAL 中段损坏、
锁等待超时。
"""
import contextlib
from pathlib import Path


@contextlib.contextmanager
def fsync_error(message='EIO (injected)'):
    """让 WAL 的 fsync 抛 OSError。"""
    from lightdb.storage import wal as wal_mod

    original = wal_mod._FSYNC

    def boom(fd):
        raise OSError(5, message)

    wal_mod._FSYNC = boom
    try:
        yield
    finally:
        wal_mod._FSYNC = original


@contextlib.contextmanager
def wal_log_error(message='ENOSPC (injected)', rtypes=('COMMIT',)):
    """让 WAL 写指定类型的记录时抛 OSError（默认 COMMIT）。"""
    from lightdb.storage import wal as wal_mod

    original = wal_mod.WAL.log

    def boom(self, txn_id, rtype, data, sync=False):
        if rtype in rtypes:
            raise OSError(28, message)
        return original(self, txn_id, rtype, data, sync=sync)

    wal_mod.WAL.log = boom
    try:
        yield
    finally:
        wal_mod.WAL.log = original


@contextlib.contextmanager
def short_lock_timeout(seconds=0.2):
    """把 LockManager.acquire 的超时缩短到 `seconds`（默认 5s 太慢）。"""
    from lightdb.storage.lock_manager import LockManager

    original = LockManager.acquire

    def patched(self, txn_id, key, lock_type, timeout=5.0):
        return original(self, txn_id, key, lock_type, timeout=seconds)

    LockManager.acquire = patched
    try:
        yield
    finally:
        LockManager.acquire = original


@contextlib.contextmanager
def meta_fsync_error(message='EIO (injected)'):
    """让 `_meta.json` 的 fsync 抛 OSError（元数据持久化故障）。"""
    from lightdb.db import database as dbmod

    original = dbmod._FSYNC

    def boom(fd):
        raise OSError(5, message)

    dbmod._FSYNC = boom
    try:
        yield
    finally:
        dbmod._FSYNC = original


def wal_files(data_dir):
    """数据目录下所有 WAL 文件（含归档段）。"""
    root = Path(data_dir)
    files = sorted(root.rglob('*.wal'))
    files += sorted(root.rglob('*.wal.[0-9]*'))
    return files


def truncate_tail(path, drop_bytes):
    """从文件尾部去掉 N 字节（模拟掉电导致的半写记录）。"""
    path = Path(path)
    data = path.read_bytes()
    if drop_bytes <= 0 or drop_bytes >= len(data):
        raise ValueError(f'drop_bytes 越界: {drop_bytes} vs {len(data)}')
    path.write_bytes(data[:-drop_bytes])
    return len(data) - drop_bytes


def flip_byte(path, offset):
    """翻转指定偏移的一个字节（模拟非尾部损坏）。"""
    path = Path(path)
    data = bytearray(path.read_bytes())
    if offset < 0 or offset >= len(data):
        raise ValueError(f'offset 越界: {offset} vs {len(data)}')
    data[offset] ^= 0xFF
    path.write_bytes(bytes(data))
