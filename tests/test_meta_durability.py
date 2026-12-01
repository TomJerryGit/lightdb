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
