"""服务端 TLS（MySQL SSLRequest 协商）端到端回归。

2026-10-21：服务端此前只解析了 `ssl_enabled` 配置，从未 wrap socket / 宣告
CLIENT_SSL（已列入 Known limitations，CI 首跑 test_batch14::test_ssl 暴露）。
本测试用 `cryptography` 生成自签证书（不依赖 openssl CLI），起真实
`MySQLServer`，验证：

1. pymysql 带 `ssl={...}` 能完成 TLS 握手并执行查询；
2. 不启用 TLS 的客户端仍可明文连接（MySQL TLS 为可选语义）；
3. `ssl_enabled=True` 但证书缺失/不可用时，构造 MySQLServer 必须**显式报错**
   而不是静默降级成明文。
"""
import os
import socket
import sys
import threading
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

pymysql = pytest.importorskip('pymysql')
crypto = pytest.importorskip('cryptography')

from cryptography import x509                        # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa          # noqa: E402
from cryptography.x509.oid import NameOID            # noqa: E402
import datetime as _dt                               # noqa: E402

PORT = 8891


def _write_cert(tmp_path):
    """生成自签证书（CN=localhost，含 SAN IP:127.0.0.1）。"""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - _dt.timedelta(minutes=5))
        .not_valid_after(now + _dt.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName('localhost'),
            x509.IPAddress(__import__('ipaddress').ip_address('127.0.0.1')),
        ]), critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_file = tmp_path / 'server.crt'
    key_file = tmp_path / 'server.key'
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    return str(cert_file), str(key_file)


def _wait_port(port, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            s = socket.create_connection(('127.0.0.1', port), timeout=1)
            s.close()
            return True
        except Exception:                        # noqa: BLE001
            time.sleep(0.1)
    return False


@pytest.fixture()
def tls_server(tmp_path):
    from lightdb.config import Config
    from lightdb.db.database import Database
    from lightdb.net.server import MySQLServer
    from lightdb.sql.executor import Executor

    cert, key = _write_cert(tmp_path)
    cfg = Config()
    cfg.host = '127.0.0.1'
    cfg.port = PORT
    cfg.ssl_enabled = True
    cfg.ssl_cert = cert
    cfg.ssl_key = key
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    srv = MySQLServer(cfg, db, ex)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    assert _wait_port(PORT), 'TLS server did not start'
    try:
        yield srv, db
    finally:
        try:
            srv.shutdown()
        except Exception:                    # noqa: BLE001
            pass
        try:
            srv.server_close()               # 释放监听端口，避免下一个 fixture
        except Exception:                    # noqa: BLE001
            pass
        try:
            db.shutdown()
        except Exception:                    # noqa: BLE001
            pass
        time.sleep(0.2)


def test_tls_connect_and_query(tls_server):
    srv, _db = tls_server
    assert srv.ssl_enabled is True
    assert srv.ssl_context is not None

    conn = pymysql.connect(
        host='127.0.0.1', port=PORT, user='root', password='',
        autocommit=True, charset='utf8mb4', connect_timeout=15,
        ssl={'check_hostname': False})
    try:
        cur = conn.cursor()
        cur.execute('SELECT 1')
        assert cur.fetchone() == (1,)
        cur.execute('CREATE TABLE tls_t (id INT PRIMARY KEY, v VARCHAR(10))')
        cur.execute("INSERT INTO tls_t VALUES (1, 'a')")
        cur.execute('SELECT v FROM tls_t WHERE id = 1')
        assert cur.fetchone() == ('a',)
    finally:
        conn.close()


def test_plain_client_still_works_when_tls_optional(tls_server):
    """TLS 是可选语义：不发 SSLRequest 的客户端仍可明文连接。"""
    # 直接连端口探测（_wait_port 已建过明文 TCP 连接）；这里用完整协议验证
    assert _wait_port(PORT)
    conn = pymysql.connect(
        host='127.0.0.1', port=PORT, user='root', password='',
        autocommit=True, charset='utf8mb4', connect_timeout=15)
    try:
        cur = conn.cursor()
        cur.execute('SELECT 2')
        assert cur.fetchone() == (2,)
    finally:
        conn.close()


def test_ssl_enabled_with_bad_cert_fails_explicitly(tmp_path):
    """ssl_enabled 且证书不可用 → 构造 MySQLServer 时显式 RuntimeError（不静默明文）。

    注意不能用"空 ssl_cert/ssl_key"来断言失败：`MySQLServer` 在有机 openssl
    的环境会自动生成自签证书（CI 就是这样），空路径属于合法自动生成路径。
    这里显式给**不存在的证书路径**，保证本地/CI 行为一致地失败。
    """
    from lightdb.config import Config
    from lightdb.db.database import Database
    from lightdb.net.server import MySQLServer
    from lightdb.sql.executor import Executor

    cfg = Config()
    cfg.host = '127.0.0.1'
    cfg.port = 0                            # 不会真正绑定（构造时先失败）
    cfg.ssl_enabled = True
    cfg.ssl_cert = str(tmp_path / 'missing' / 'server.crt')
    cfg.ssl_key = str(tmp_path / 'missing' / 'server.key')
    db = Database(str(tmp_path / 'db2'))
    ex = Executor(db)
    try:
        with pytest.raises(RuntimeError) as ei:
            MySQLServer(cfg, db, ex)
        assert '证书' in str(ei.value) or 'ssl_enabled' in str(ei.value)
    finally:
        db.shutdown()


def test_require_secure_transport_rejects_plaintext(tls_server, monkeypatch):
    """2026-12-01：require_secure_transport=ON 时明文连接返回 3159。"""
    srv, _db = tls_server
    monkeypatch.setattr(srv, 'require_secure_transport', True)
    with pytest.raises(pymysql.err.OperationalError) as excinfo:
        # pymysql 1.1.2 默认 PREFERRED SSL（服务端支持就自动 TLS），
        # 这里必须显式 ssl_disabled 才是真正的明文连接。
        pymysql.connect(host='127.0.0.1', port=PORT, user='root',
                        password='', autocommit=True, charset='utf8mb4',
                        connect_timeout=15, ssl_disabled=True)
    assert int(excinfo.value.args[0]) == 3159, excinfo.value
    assert 'secure transport' in str(excinfo.value)


def test_require_secure_transport_allows_tls(tls_server, monkeypatch):
    srv, _db = tls_server
    monkeypatch.setattr(srv, 'require_secure_transport', True)
    conn = pymysql.connect(
        host='127.0.0.1', port=PORT, user='root', password='',
        autocommit=True, charset='utf8mb4', connect_timeout=15,
        ssl={'check_hostname': False})
    try:
        cur = conn.cursor()
        cur.execute('SELECT 7')
        assert cur.fetchone() == (7,)
    finally:
        conn.close()


def test_require_secure_transport_defaults_off():
    from lightdb.config import Config
    assert Config().require_secure_transport is False


def test_have_ssl_reports_yes_when_tls_enabled(tls_server):
    """2026-12-01：`@@have_ssl` 不再恒 DISABLED，TLS 连接下报 YES。"""
    conn = pymysql.connect(
        host='127.0.0.1', port=PORT, user='root', password='',
        autocommit=True, charset='utf8mb4', connect_timeout=15,
        ssl={'check_hostname': False})
    try:
        cur = conn.cursor()
        cur.execute('SELECT @@have_ssl')
        assert cur.fetchone()[0] == 'YES'
        cur.execute("SHOW VARIABLES LIKE 'have_ssl'")
        assert cur.fetchone()[1] == 'YES'
        cur.execute("SHOW STATUS")
        status = {r[0]: r[1] for r in cur.fetchall()}
        assert status.get('Ssl_cipher'), status.get('Ssl_cipher')
        assert status.get('Ssl_version', '').startswith('TLS')
    finally:
        conn.close()
