"""登录加固：失败锁定、用户名枚举、协议包长上限（2026-12-01 P2）。

* 同一 `(user, ip)` 窗口内失败达到阈值 → 锁定一段时间，期间正确口令也拒绝；
  成功登录清零；`LIGHTDB_LOGIN_MAX_FAILURES=0` 可关闭。
* 不存在的用户与口令错误：**报文一致**（都带 `using password: YES`），并做
  等价哈希运算，避免用响应差异枚举用户名。
* `LIGHTDB_MAX_PACKET`（或配置 `max_allowed_packet`）限制单包大小，
  超限回 MySQL 1153 并断开。
"""
import socket
import struct
import threading
import time

import pytest

ROOT_PORT = 8893

pymysql = pytest.importorskip('pymysql')

from lightdb.net.login_guard import LoginGuard


def _wait_port(port, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            s = socket.create_connection(('127.0.0.1', port), timeout=1)
            s.close()
            return True
        except OSError:
            time.sleep(0.1)
    return False


@pytest.fixture()
def hardened_server(tmp_path, monkeypatch):
    from lightdb.config import Config
    from lightdb.db.database import Database
    from lightdb.net.server import MySQLServer
    from lightdb.sql.executor import Executor

    monkeypatch.setenv('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')
    monkeypatch.setenv('LIGHTDB_LOGIN_MAX_FAILURES', '2')
    monkeypatch.setenv('LIGHTDB_LOGIN_LOCKOUT_SECONDS', '1')
    monkeypatch.setenv('LIGHTDB_LOGIN_FAILURE_WINDOW', '60')
    monkeypatch.setenv('LIGHTDB_MAX_PACKET', '2048')
    cfg = Config()
    cfg.host = '127.0.0.1'
    cfg.port = ROOT_PORT
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    srv = MySQLServer(cfg, db, ex)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    assert _wait_port(ROOT_PORT), 'hardened server did not start'
    try:
        yield srv
    finally:
        try:
            srv.shutdown()
        except Exception:                    # noqa: BLE001, S110
            pass
        try:
            srv.server_close()
        except Exception:                    # noqa: BLE001, S110
            pass
        try:
            db.shutdown()
        except Exception:                    # noqa: BLE001, S110
            pass
        time.sleep(0.2)


def _connect(password, user='root'):
    return pymysql.connect(host='127.0.0.1', port=ROOT_PORT, user=user,
                           password=password, autocommit=True,
                           connect_timeout=10, ssl_disabled=True)


# ==================== 失败锁定 ====================

def test_login_guard_unit():
    guard = LoginGuard(max_failures=2, lockout_seconds=0.3,
                       window_seconds=5)
    key = ('u', '1.2.3.4')
    assert guard.check(key) == 0
    guard.failure(key)
    assert guard.check(key) == 0
    guard.failure(key)
    assert guard.check(key) > 0
    guard.success(key)
    assert guard.check(key) == 0
    guard.failure(key)
    guard.failure(key)
    time.sleep(0.35)
    assert guard.check(key) == 0


def test_failures_lock_out_even_correct_password(hardened_server):
    for _ in range(2):
        with pytest.raises(pymysql.err.OperationalError) as exc:
            _connect('wrong-password')
        assert int(exc.value.args[0]) == 1045
    # 正确口令（空）也被锁定
    with pytest.raises(pymysql.err.OperationalError) as exc:
        _connect('')
    assert 'locked' in str(exc.value).lower(), exc.value
    # 锁定到期后恢复
    time.sleep(1.2)
    conn = _connect('')
    try:
        cur = conn.cursor()
        cur.execute('SELECT 1')
        assert cur.fetchone() == (1,)
    finally:
        conn.close()


def test_success_resets_failure_counter(hardened_server):
    guard = hardened_server.login_guard
    key = ('root', '127.0.0.1')
    guard.failure(key)
    assert guard.check(key) == 0
    conn = _connect('')
    conn.close()
    assert guard.check(key) == 0
    assert guard._failures.get(key) is None


# ==================== 用户名枚举 ====================

def test_unknown_user_indistinguishable_from_wrong_password(hardened_server):
    with pytest.raises(pymysql.err.OperationalError) as missing:
        _connect('secret', user='no-such-user')
    with pytest.raises(pymysql.err.OperationalError) as wrong:
        _connect('wrong-password', user='root')
    assert int(missing.value.args[0]) == int(wrong.value.args[0]) == 1045
    missing_text = str(missing.value).replace('no-such-user', '<user>')
    wrong_text = str(wrong.value).replace('root', '<user>')
    assert missing_text == wrong_text, (missing_text, wrong_text)


def test_have_ssl_disabled_without_tls(hardened_server):
    conn = _connect('')
    try:
        cur = conn.cursor()
        cur.execute('SELECT @@have_ssl')
        assert cur.fetchone()[0] == 'DISABLED'
        cur.execute("SHOW STATUS")
        status = {r[0]: r[1] for r in cur.fetchall()}
        assert status.get('Ssl_cipher') == '', status.get('Ssl_cipher')
        assert status.get('Ssl_version') == '', status.get('Ssl_version')
    finally:
        conn.close()


# ==================== 协议包长上限 ====================

def test_oversized_packet_is_rejected(hardened_server):
    sock = socket.create_connection(('127.0.0.1', ROOT_PORT), timeout=5)
    try:
        # 先完整读掉服务端 handshake（header + body）
        header = sock.recv(4)
        assert len(header) == 4
        length = header[0] | (header[1] << 8) | (header[2] << 16)
        remaining = length
        while remaining > 0:
            chunk = sock.recv(min(remaining, 4096))
            assert chunk
            remaining -= len(chunk)
        # 发一个超过 2048 的包长（不发送包体，服务端应在读头后拒绝）
        sock.sendall(struct.pack('<I', 4096)[:3] + b'\x01')
        header = sock.recv(4)
        assert len(header) == 4
        length = header[0] | (header[1] << 8) | (header[2] << 16)
        payload = b''
        while len(payload) < length:
            payload += sock.recv(length - len(payload))
        assert payload[:1] == b'\xff'
        errno = struct.unpack('<H', payload[1:3])[0]
        assert errno == 1153, payload[:80]
    finally:
        sock.close()
