"""授权矩阵回归（2026-12-01 审计 R1-03）。

把「角色 × 语句 × 执行层」做成参数化矩阵，防住"鉴权只写在某一条路径上"
的回归（本次审计的多数 P1 都源于此）。每个拒绝用例都同时断言：

* 错误码符合 MySQL 语义（1142 表级 / 1044 库级 / 1227 管理权限）；
* 连接仍然可用（拒绝不能把连接搞坏）。

维度：
  执行层：Executor（DML/DDL/DCL/慢日志/binlog）、网络层（PROCESSLIST/KILL）。
  角色：root（ALL）、reader（仅 SELECT）、nopriv（无权限）。
  模式：单进程（默认执行）；多进程作为 integration 用例，无命名管道时 skip。
"""
import contextlib
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from tests.conftest import track
except ImportError:                       # 直接 python tests/test_authz_matrix.py
    from conftest import track

HOST = '127.0.0.1'
ROOT_S = {'user': 'root', 'host': HOST}
READER = {'user': 'reader', 'host': HOST}
NOPRIV = {'user': 'nopriv', 'host': HOST}
READER_PWD = 'ReaderPass123'
NOPRIV_PWD = 'NoPrivPass123'

pymysql = pytest.importorskip('pymysql')


# ==================== 引擎层 ====================

def _make_db(tmp_path, name='data'):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor
    db = track(Database(str(tmp_path / name), allow_empty_password=True))
    ex = track(Executor(db))
    return db, ex


def _run(ex, sql, session):
    return ex.execute_sql(sql, dict(session))


def _seed_accounts(ex):
    assert _run(ex, 'CREATE TABLE t (id INT PRIMARY KEY, v INT)',
                ROOT_S)['type'] == 'ok'
    assert _run(ex, 'INSERT INTO t VALUES (1, 1)', ROOT_S)['type'] == 'ok'
    assert _run(
        ex, f"CREATE USER 'reader'@'{HOST}' IDENTIFIED BY '{READER_PWD}'",
        ROOT_S)['type'] == 'ok'
    assert _run(
        ex, f"CREATE USER 'nopriv'@'{HOST}' IDENTIFIED BY '{NOPRIV_PWD}'",
        ROOT_S)['type'] == 'ok'
    assert _run(
        ex, f"GRANT SELECT ON default.* TO 'reader'@'{HOST}'",
        ROOT_S)['type'] == 'ok'


@pytest.fixture
def engine(tmp_path):
    db, ex = _make_db(tmp_path)
    _seed_accounts(ex)
    yield db, ex


#: (id, sql, session, 期望) —— 期望为 'ok'/'resultset' 或 MySQL 错误码
EXECUTOR_MATRIX = [
    # ---- root：全部放行 ----
    ('root_select', 'SELECT * FROM t', ROOT_S, 'resultset'),
    ('root_show_tables', 'SHOW TABLES', ROOT_S, 'resultset'),
    ('root_desc', 'DESC t', ROOT_S, 'resultset'),
    ('root_show_grants', 'SHOW GRANTS', ROOT_S, 'resultset'),
    ('root_insert', 'INSERT INTO t VALUES (10, 10)', ROOT_S, 'ok'),
    ('root_update', 'UPDATE t SET v = 11 WHERE id = 10', ROOT_S, 'ok'),
    ('root_delete', 'DELETE FROM t WHERE id = 10', ROOT_S, 'ok'),
    ('root_cte_delete', 'WITH x AS (SELECT 1) DELETE FROM t', ROOT_S, 'ok'),
    ('root_create_table', 'CREATE TABLE t2 (id INT)', ROOT_S, 'ok'),
    ('root_drop_table', 'DROP TABLE t', ROOT_S, 'ok'),
    ('root_slowlog', 'SELECT COUNT(*) FROM __SLOW_QUERY_LOG__',
     ROOT_S, 'resultset'),
    ('root_binlog', 'SELECT * FROM __BINLOG_FETCH__', ROOT_S, 'resultset'),
    ('root_create_user',
     "CREATE USER 'tmp_root'@'%' IDENTIFIED BY 'TmpPass123'",
     ROOT_S, 'ok'),
    # ---- reader（仅 SELECT）：读放行、写/DDL/DCL 拒绝 ----
    ('reader_select', 'SELECT * FROM t', READER, 'resultset'),
    ('reader_show_tables', 'SHOW TABLES', READER, 'resultset'),
    ('reader_desc', 'DESC t', READER, 'resultset'),
    ('reader_show_grants', 'SHOW GRANTS', READER, 'resultset'),
    ('reader_slowlog', 'SELECT COUNT(*) FROM __SLOW_QUERY_LOG__',
     READER, 'resultset'),
    ('reader_insert', 'INSERT INTO t VALUES (20, 20)', READER, 1142),
    ('reader_update', 'UPDATE t SET v = 21', READER, 1142),
    ('reader_delete', 'DELETE FROM t', READER, 1142),
    ('reader_cte_delete', 'WITH x AS (SELECT 1) DELETE FROM t', READER, 1142),
    ('reader_create_table', 'CREATE TABLE t3 (id INT)', READER, 1142),
    ('reader_drop_table', 'DROP TABLE t', READER, 1142),
    ('reader_binlog', 'SELECT * FROM __BINLOG_FETCH__', READER, 1227),
    ('reader_create_user',
     "CREATE USER 'tmp_reader'@'%' IDENTIFIED BY 'TmpPass123'",
     READER, 1227),
    ('reader_grant', f"GRANT ALL ON *.* TO 'reader'@'{HOST}'", READER, 1227),
    # ---- nopriv（无权限）：连读都要拒 ----
    ('nopriv_select', 'SELECT * FROM t', NOPRIV, 1142),
    ('nopriv_show_tables', 'SHOW TABLES', NOPRIV, 1044),
    ('nopriv_desc', 'DESC t', NOPRIV, 1142),
    # 账户可以查看**自己的**授权（USAGE），不需要库级 SELECT
    ('nopriv_show_grants', 'SHOW GRANTS', NOPRIV, 'resultset'),
    ('nopriv_slowlog', 'SELECT COUNT(*) FROM __SLOW_QUERY_LOG__',
     NOPRIV, 1142),
    ('nopriv_insert', 'INSERT INTO t VALUES (30, 30)', NOPRIV, 1142),
    ('nopriv_create_table', 'CREATE TABLE t4 (id INT)', NOPRIV, 1142),
    ('nopriv_create_user',
     "CREATE USER 'tmp_nopriv'@'%' IDENTIFIED BY 'TmpPass123'",
     NOPRIV, 1227),
    ('nopriv_grant', f"GRANT ALL ON *.* TO 'nopriv'@'{HOST}'", NOPRIV, 1227),
]


@pytest.mark.parametrize('case_id,sql,session,expected',
                         EXECUTOR_MATRIX,
                         ids=[c[0] for c in EXECUTOR_MATRIX])
def test_executor_matrix(engine, case_id, sql, session, expected):
    _db, ex = engine
    result = _run(ex, sql, session)
    if expected in ('ok', 'resultset'):
        assert result.get('type') == expected, (case_id, result)
    else:
        assert result.get('type') == 'error', (case_id, result)
        assert int(result.get('code') or 0) == expected, (case_id, result)
    # 拒绝/放行之后，同一 session 仍然可用（不能被鉴权路径搞坏）
    alive = _run(ex, 'SELECT 1', dict(session))
    assert alive.get('type') == 'resultset', (case_id, alive)


# ==================== 网络层（单进程真实服务器） ====================

def _start_server(tmp_path):
    from lightdb.config import Config
    from lightdb.net.server import MySQLServer

    db, ex = _make_db(tmp_path, 'netdata')
    _seed_accounts(ex)
    cfg = Config()
    cfg.host = HOST
    cfg.port = 0
    srv = track(MySQLServer(cfg, db, ex))
    cfg.port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, db, ex, cfg.port


def _connect(port, user, password):
    return track(pymysql.connect(host=HOST, port=port, user=user,
                                 password=password, autocommit=True,
                                 connect_timeout=5))


@pytest.fixture
def server(tmp_path):
    srv, db, ex, port = _start_server(tmp_path)
    yield srv, db, ex, port


def _query(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.description, cur.fetchall()


def _expect_error(conn, sql, code):
    with pytest.raises(pymysql.err.OperationalError) as ei:
        _query(conn, sql)
    assert ei.value.args[0] == code, (sql, ei.value)


NET_MATRIX = [
    ('reader_select', 'reader', 'SELECT 1', 'ok'),
    ('reader_select_table', 'reader', 'SELECT * FROM t', 'ok'),
    ('reader_show_tables', 'reader', 'SHOW TABLES', 'ok'),
    ('reader_processlist_own_only', 'reader', 'SHOW PROCESSLIST', 'own'),
    ('reader_kill_other', 'reader', 'KILL 999999', 1227),
    ('nopriv_select_table', 'nopriv', 'SELECT * FROM t', 1142),
    ('nopriv_show_tables', 'nopriv', 'SHOW TABLES', 1044),
    ('nopriv_processlist_own_only', 'nopriv', 'SHOW PROCESSLIST', 'own'),
    ('nopriv_kill_other', 'nopriv', 'KILL 999999', 1227),
]


@pytest.mark.parametrize('case_id,user,sql,expected', NET_MATRIX,
                         ids=[c[0] for c in NET_MATRIX])
def test_network_matrix(server, case_id, user, sql, expected):
    _srv, _db, _ex, port = server
    password = READER_PWD if user == 'reader' else NOPRIV_PWD
    conn = _connect(port, user, password)
    try:
        if expected == 'ok':
            _query(conn, sql)
        elif expected == 'own':
            cols, rows = _query(conn, sql)
            names = [c[0] for c in cols]
            idx = names.index('User')
            assert rows, (case_id, 'PROCESSLIST 至少应有自己')
            assert {str(r[idx]) for r in rows} == {user}, (case_id, rows)
        else:
            _expect_error(conn, sql, expected)
        # 连接存活：拒绝/放行后还能继续用
        _query(conn, 'SELECT 1')
    finally:
        with contextlib.suppress(Exception):
            conn.close()


def test_kill_denial_keeps_connection_usable(server):
    _srv, _db, _ex, port = server
    conn = _connect(port, 'reader', READER_PWD)
    try:
        _expect_error(conn, 'KILL 999999', 1227)
        _query(conn, 'SELECT 1')
        _expect_error(conn, 'KILL 999998', 1227)
        _query(conn, 'SELECT 1')
    finally:
        conn.close()


# ==================== 多进程（CI 必须真跑） ====================

def _mp_ok() -> bool:
    try:
        import multiprocessing as mp
        q = mp.Queue()
        q.close()
        q.join_thread()
        return True
    except Exception:  # noqa: BLE001 - 环境能力探测
        return False


@pytest.mark.skipif(not _mp_ok(),
                    reason='当前环境禁止命名管道，多进程矩阵必须在 CI runner 执行')
def test_multiproc_authz_matrix(tmp_path):
    """多进程：PROCESSLIST 只见自己、KILL 他人 1227、拒绝后连接可用。"""
    import json
    import socket
    import subprocess
    import time
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    data = tmp_path / 'data'
    data.mkdir()

    def free_port():
        with socket.socket() as s:
            s.bind((HOST, 0))
            return s.getsockname()[1]

    port = free_port()
    cfg = {'host': HOST, 'port': port, 'data_dir': str(data),
           'workers': 2, 'allow_empty_password': True}
    (data / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')
    log = open(data / 'server.log', 'w', encoding='utf-8')  # noqa: SIM115
    proc = subprocess.Popen(
        [sys.executable, '-m', 'lightdb.main', '--mode', 'multi',
         '--config', str(data / 'config.json'), '--data-dir', str(data),
         '--allow-empty-password'],
        cwd=str(root), stdout=log, stderr=subprocess.STDOUT,
        env={**os.environ, 'PYTHONUTF8': '1',
             'LIGHTDB_ALLOW_EMPTY_PASSWORD': '1'})
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            with socket.socket() as s:
                s.settimeout(0.5)
                if s.connect_ex((HOST, port)) == 0:
                    break
            time.sleep(0.5)
        else:
            raise AssertionError('多进程服务未在 90s 内监听')

        admin = _connect(port, 'root', '')
        with admin.cursor() as cur:
            cur.execute('CREATE TABLE t (id INT PRIMARY KEY)')
            cur.execute(f"CREATE USER 'reader'@'{HOST}' "
                        f"IDENTIFIED BY '{READER_PWD}'")
            cur.execute(f"GRANT SELECT ON default.* TO 'reader'@'{HOST}'")
        admin.close()

        conn = _connect(port, 'reader', READER_PWD)
        try:
            cols, rows = _query(conn, 'SHOW PROCESSLIST')
            idx = [c[0] for c in cols].index('User')
            assert {str(r[idx]) for r in rows} == {'reader'}, rows
            _expect_error(conn, 'KILL 999999', 1227)
            assert _query(conn, 'SELECT 1')
        finally:
            conn.close()
    finally:
        proc.terminate()
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
