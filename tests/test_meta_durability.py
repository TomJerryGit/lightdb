"""`_meta.json` 持久性与损坏处理（2026-12-01 审计 P1）。

此前：`json.dump` + 原子替换但**不 fsync**，掉电可能留下空/半写元数据；
读取失败只记日志并按空库继续，下一次 `save_meta` 把空状态覆盖回去 →
"整库表消失"。

现在：写临时文件 → flush + fsync → 原子替换 → fsync 目录（Windows 跳过）；
损坏的 `_meta.json` 默认拒绝启动，可用 `LIGHTDB_META_TOLERATE_CORRUPTION=1`
显式跳过。
"""
import os
import sys
import errno
import json

import pytest

import lightdb.db.database as dbmod
from lightdb.db.database import Database
from lightdb.db.errors import MetaCorruptionError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tests.faults import meta_fsync_error


def _make(tmp_path):
    from lightdb.sql.executor import Executor
    db = Database(str(tmp_path / 'data'))
    return db, Executor(db)


def test_save_meta_fsyncs(tmp_path):
    db, _ex = _make(tmp_path)
    try:
        calls = {'n': 0}
        original = dbmod._FSYNC

        def counting(fd):
            calls['n'] += 1
            return original(fd)

        dbmod._FSYNC = counting
        try:
            db.save_meta()
        finally:
            dbmod._FSYNC = original
        assert calls['n'] >= 1, 'save_meta 没有 fsync 元数据'
    finally:
        db.shutdown()


def test_save_meta_failure_keeps_previous_meta(tmp_path):
    db, ex = _make(tmp_path)
    ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
    meta_path = db._meta_path()
    before = meta_path.read_bytes()
    db.shutdown()

    db2 = Database(str(tmp_path / 'data'))
    try:
        with meta_fsync_error(), pytest.raises(OSError):
            db2.save_meta()
    finally:
        db2.shutdown()

    assert meta_path.read_bytes() == before, 'fsync 失败后旧元数据被破坏'

    db3 = Database(str(tmp_path / 'data'))
    try:
        assert 't' in db3.tables
    finally:
        db3.shutdown()


def test_corrupted_meta_refuses_startup(tmp_path):
    db, ex = _make(tmp_path)
    ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
    meta_path = db._meta_path()
    db.shutdown()
    meta_path.write_text('{"tables": {', encoding='utf-8')

    with pytest.raises(MetaCorruptionError):
        Database(str(tmp_path / 'data'))


def test_tolerate_env_allows_startup(tmp_path, monkeypatch):
    db, ex = _make(tmp_path)
    ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
    meta_path = db._meta_path()
    db.shutdown()
    meta_path.write_text('{"tables": {', encoding='utf-8')
    monkeypatch.setenv('LIGHTDB_META_TOLERATE_CORRUPTION', '1')

    db2 = Database(str(tmp_path / 'data'))
    try:
        assert db2.tables == {}
    finally:
        db2.shutdown()


def test_missing_meta_is_new_database(tmp_path):
    db = Database(str(tmp_path / 'empty'))
    try:
        assert db.tables == {}
    finally:
        db.shutdown()


def test_save_meta_retries_transient_permission_errors(tmp_path, monkeypatch):
    """WinError 5/32 类瞬时文件占用不应让一次 DDL 偶然失败。"""
    db, ex = _make(tmp_path)
    ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
    meta_path = db._meta_path()
    original_replace = os.replace
    calls = {'n': 0}

    def flaky_replace(src, dst):
        calls['n'] += 1
        if calls['n'] == 1:
            raise PermissionError(13, 'injected WinError 5', None, 5, None)
        if calls['n'] == 2:
            raise PermissionError(13, 'injected WinError 32', None, 32, None)
        return original_replace(src, dst)

    monkeypatch.setattr(dbmod, '_REPLACE', flaky_replace)
    monkeypatch.setattr(dbmod, '_META_REPLACE_DELAYS', (0.0, 0.0, 0.0))
    try:
        db.save_meta()
        assert calls['n'] == 3, calls
        assert json.loads(meta_path.read_text(encoding='utf-8'))['tables']
        assert not meta_path.with_suffix('.tmp').exists()
    finally:
        dbmod._REPLACE = original_replace
        db.shutdown()


def test_save_meta_persistent_replace_failure_keeps_old_meta(tmp_path, monkeypatch):
    db, ex = _make(tmp_path)
    ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
    meta_path = db._meta_path()
    before = meta_path.read_bytes()
    db.shutdown()

    db2 = Database(str(tmp_path / 'data'))
    original_replace = dbmod._REPLACE
    calls = {'n': 0}

    def always_fail(src, dst):
        calls['n'] += 1
        raise PermissionError(13, 'injected persistent access denied',
                              None, 5, None)

    monkeypatch.setattr(dbmod, '_REPLACE', always_fail)
    monkeypatch.setattr(dbmod, '_META_REPLACE_DELAYS', (0.0, 0.0))
    try:
        with pytest.raises(PermissionError):
            db2.save_meta()
        assert calls['n'] == 3, calls
        assert meta_path.read_bytes() == before, '失败回退破坏了旧 _meta.json'
        assert not meta_path.with_suffix('.tmp').exists()
    finally:
        dbmod._REPLACE = original_replace
        db2.shutdown()


def test_save_meta_does_not_retry_non_transient_replace_error(tmp_path, monkeypatch):
    db, _ex = _make(tmp_path)
    meta_path = db._meta_path()
    original_replace = dbmod._REPLACE
    calls = {'n': 0}

    def disk_full(src, dst):
        calls['n'] += 1
        raise OSError(errno.ENOSPC, 'No space left on device')

    monkeypatch.setattr(dbmod, '_REPLACE', disk_full)
    monkeypatch.setattr(dbmod, '_META_REPLACE_DELAYS', (0.0, 0.0))
    try:
        with pytest.raises(OSError):
            db.save_meta()
        assert calls['n'] == 1, '非瞬态错误不应重试'
        assert not meta_path.with_suffix('.tmp').exists()
    finally:
        dbmod._REPLACE = original_replace
        db.shutdown()
