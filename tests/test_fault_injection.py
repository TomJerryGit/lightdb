"""故障注入回归（2026-12-01 审计 B-04）。

把"磁盘/锁出故障时系统必须显式报错、不能静默成功或崩溃"固化成常驻测试。
与 `test_commit_failure_semantics.py` 的分工：那边验证 COMMIT 失败的**客户端
语义**，这里验证**故障类型覆盖**（fsync/写/半写/损坏/锁超时）。

已知缺口（用 xfail 记录，不伪装通过）：
* autocommit 多条 DML 没有语句级原子性（审计 P1，单行锁超时后前几行可能已提交）。

WAL 中段损坏已有 CRC 保护：非尾部损坏会拒绝启动（见
`test_mid_wal_corruption_refuses_startup`）。
"""
import os
import re
import subprocess
import sys
import textwrap
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tests.faults import (
    flip_byte,
    fsync_error,
    short_lock_timeout,
    truncate_tail,
    wal_files,
    wal_log_error,
)

_ENV = {**os.environ, 'PYTHONPATH': ROOT, 'PYTHONUTF8': '1',
        'PYTHONIOENCODING': 'utf-8',
        'LIGHTDB_ALLOW_EMPTY_PASSWORD': '1'}


def _make_db(tmp_path, name='data'):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor
    db = Database(str(tmp_path / name))
    ex = Executor(db)
    return db, ex


def _crash_insert(tmp_path, rows=2, script_extra=''):
    """子进程建表插数据后 os._exit(0)（不 flush/不 close/不 truncate）。"""
    data = str(tmp_path / 'data')
    script = textwrap.dedent(f'''
        import os, sys
        sys.path.insert(0, r"{ROOT}")
        from lightdb.db.database import Database
        from lightdb.sql.executor import Executor
        db = Database(r"{data}")
        ex = Executor(db)
        ex.execute_sql("CREATE TABLE t (id INT PRIMARY KEY, v INT)", {{}})
        for i in range({rows}):
            ex.execute_sql(f"INSERT INTO t VALUES ({{i}}, {{i}})", {{}})
        {script_extra}
        os._exit(0)
    ''')
    proc = subprocess.run([sys.executable, '-c', script], cwd=ROOT,
                          env=_ENV, check=False, timeout=180,
                          capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    assert proc.returncode == 0, proc.stderr


# ==================== 1. fsync EIO（显式 COMMIT） ====================

def test_commit_fsync_eio_reports_error_and_rolls_back(tmp_path):
    db, ex = _make_db(tmp_path)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
        session = {}
        ex.execute_sql('BEGIN', session)
        ex.execute_sql('INSERT INTO t VALUES (1)', session)
        with fsync_error():
            result = ex.execute_sql('COMMIT', session)
        assert result['type'] == 'error', result
        assert result.get('code') in (1105, 1180), result
    finally:
        db.shutdown()

    db2, ex2 = _make_db(tmp_path)
    try:
        count = ex2.execute_sql('SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert count == 0, f'fsync 失败的事务在重启后仍可见: {count}'
    finally:
        db2.shutdown()


# ==================== 2. WAL 写失败（ENOSPC） ====================

def test_commit_wal_write_failure_reports_error(tmp_path):
    db, ex = _make_db(tmp_path)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
        session = {}
        ex.execute_sql('BEGIN', session)
        ex.execute_sql('INSERT INTO t VALUES (7)', session)
        with wal_log_error():
            result = ex.execute_sql('COMMIT', session)
        assert result['type'] == 'error', result
    finally:
        db.shutdown()

    db2, ex2 = _make_db(tmp_path)
    try:
        count = ex2.execute_sql('SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert count == 0, f'COMMIT 写失败的事务在重启后仍可见: {count}'
    finally:
        db2.shutdown()


# ==================== 3. WAL 尾部半写（掉电 torn write） ====================

def test_torn_wal_tail_is_tolerated(tmp_path):
    _crash_insert(tmp_path, rows=2)
    wals = [p for p in wal_files(tmp_path / 'data')
            if p.name.startswith('t.')]
    assert wals, '未找到 WAL 文件'
    wal = max(wals, key=lambda p: p.stat().st_size)
    assert wal.stat().st_size > 20
    truncate_tail(wal, 12)                 # 最后一条记录只写了一半

    db, ex = _make_db(tmp_path)
    try:
        result = ex.execute_sql('SELECT COUNT(*) FROM t', {})
        assert result['type'] == 'resultset', result
        count = result['rows'][0][0]
        assert 0 <= count <= 2, count
        ints = db.tables['t'].integrity_scan(deep=True)
        assert ints['live_rows'] == count, ints
        # 恢复后还能继续写（WAL 没有被半写弄坏）
        ex.execute_sql('INSERT INTO t VALUES (99, 99)', {})
        assert ex.execute_sql(
            'SELECT COUNT(*) FROM t', {})['rows'][0][0] == count + 1
    finally:
        db.shutdown()


# ==================== 4. WAL 中段损坏：拒绝启动 ====================

def test_mid_wal_corruption_refuses_startup(tmp_path):
    """非尾部损坏必须显式拒绝启动，不能静默跳过（审计 P1 已用 CRC 修复）。"""
    from lightdb.storage.wal import WalCorruptionError

    _crash_insert(tmp_path, rows=2)
    wals = [p for p in wal_files(tmp_path / 'data')
            if p.name.startswith('t.')]
    wal = max(wals, key=lambda p: p.stat().st_size)
    flip_byte(wal, 8)                      # 破坏第一条记录（非尾部）

    with pytest.raises(WalCorruptionError):
        _make_db(tmp_path)


def test_legacy_wal_without_crc_is_accepted(tmp_path):
    """升级兼容：没有 crc 字段的旧 WAL 记录仍可读（不因升级而拒绝启动）。"""
    _crash_insert(tmp_path, rows=2)
    wals = [p for p in wal_files(tmp_path / 'data')
            if p.name.startswith('t.')]
    wal = max(wals, key=lambda p: p.stat().st_size)
    text = wal.read_text(encoding='utf-8')
    legacy = re.sub(r',\s*"crc":\s*"[0-9a-f]{8}"', '', text)
    assert legacy != text
    wal.write_text(legacy, encoding='utf-8')

    db, ex = _make_db(tmp_path)
    try:
        count = ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert count == 2, f'旧格式 WAL 未被接受: count={count}'
    finally:
        db.shutdown()


def test_corruption_tolerated_only_with_explicit_env(tmp_path, monkeypatch):
    """逃生口：显式设置 env 才跳过损坏记录（默认拒绝启动）。"""
    _crash_insert(tmp_path, rows=2)
    wals = [p for p in wal_files(tmp_path / 'data')
            if p.name.startswith('t.')]
    wal = max(wals, key=lambda p: p.stat().st_size)
    flip_byte(wal, 8)
    monkeypatch.setenv('LIGHTDB_WAL_TOLERATE_CORRUPTION', '1')

    db, ex = _make_db(tmp_path)
    try:
        count = ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert 0 <= count <= 2
    finally:
        db.shutdown()


# ==================== 5. 锁等待超时必须报错 ====================

def test_lock_timeout_surfaces_error(tmp_path):
    db, ex = _make_db(tmp_path)
    try:
        ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
        ex.execute_sql('INSERT INTO t VALUES (1, 0)', {})
        holder = {}
        ex.execute_sql('BEGIN', holder)
        assert ex.execute_sql('UPDATE t SET v = 1 WHERE id = 1',
                              holder)['type'] == 'ok'
        waiter = {}
        ex.execute_sql('BEGIN', waiter)
        started = time.time()
        with short_lock_timeout(0.2):
            result = ex.execute_sql('UPDATE t SET v = 2 WHERE id = 1', waiter)
        elapsed = time.time() - started
        assert result['type'] == 'error', result
        assert '锁' in str(result.get('message') or ''), result
        assert elapsed < 3.0, f'锁超时没有生效（等待 {elapsed:.1f}s）'
        ex.execute_sql('ROLLBACK', waiter)
        ex.execute_sql('ROLLBACK', holder)
    finally:
        db.shutdown()
