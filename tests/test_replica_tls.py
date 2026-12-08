"""复制通道 TLS 与主库身份校验（2026-12-01 审计 P1）。

覆盖：
* `BinlogDumpClient` 按 MySQL 协商顺序（SSLRequest → TLS → HandshakeResponse）
  完成复制拉取，`client.tls` 为真；
* CA 不匹配 → 显式 `ReplicaError`（不静默接受伪造主库）；
* 主库 `LIGHTDB_REPLICA_REQUIRE_TLS=1` 时明文 COM_BINLOG_DUMP 被 3159 拒绝；
* `ReplicaPrototype` 把同一个 SSLContext 传给 pymysql（两条拉取链路一致）；
* 环境变量默认关闭，`VERIFY=0` 才跳过校验。
"""
import datetime as _dt
import ipaddress
import os
import socket
import ssl
import sys
import threading
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

pymysql = pytest.importorskip('pymysql')
crypto = pytest.importorskip('cryptography')

from cryptography import x509  # noqa: I001
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from lightdb.net.replica_proto import (
    BinlogDumpClient, ReplicaError, ReplicaPrototype,
    ReplicaRetryableError)
from lightdb.net.replica_tls import make_ssl_context

PORT = 8898


def _free_port() -> int:
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _new_ca(directory):
    directory.mkdir(parents=True, exist_ok=True)
    now = _dt.datetime.now(_dt.timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'LightDB Test CA')])
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - _dt.timedelta(minutes=5))
            .not_valid_after(now + _dt.timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None),
                           critical=True)
            .sign(key, hashes.SHA256()))
    ca_file = directory / 'ca.pem'
    ca_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return ca_file, key, name


def _write_server_cert(directory):
    """CA 签发的服务器证书（CN=localhost，SAN 含 127.0.0.1）。"""
    ca_file, ca_key, ca_name = _new_ca(directory)
    now = _dt.datetime.now(_dt.timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(ca_name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - _dt.timedelta(minutes=5))
            .not_valid_after(now + _dt.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([
                x509.DNSName('localhost'),
                x509.IPAddress(ipaddress.ip_address('127.0.0.1')),
            ]), critical=False)
            .sign(ca_key, hashes.SHA256()))
    cert_file = directory / 'server.crt'
    key_file = directory / 'server.key'
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    return str(ca_file), str(cert_file), str(key_file)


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


def _ctx(ca_file, verify=True):
    return make_ssl_context({
        'enabled': True, 'ca': str(ca_file or ''), 'cert': '', 'key': '',
        'verify': verify, 'server_hostname': '',
    })


@pytest.fixture()
def tls_master(tmp_path):
    from lightdb.config import Config
    from lightdb.db.database import Database
    from lightdb.net.server import MySQLServer
    from lightdb.sql.executor import Executor

    ca, cert, key = _write_server_cert(tmp_path / 'pki')
    cfg = Config()
    port = _free_port()
    cfg.host = '127.0.0.1'
    cfg.port = port
    cfg.ssl_enabled = True
    cfg.ssl_cert = cert
    cfg.ssl_key = key
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    ex.execute_sql('CREATE TABLE rt (id INT PRIMARY KEY, v INT)', {})
    ex.execute_sql('INSERT INTO rt VALUES (1, 10)', {})
    srv = MySQLServer(cfg, db, ex)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    assert _wait_port(port), 'TLS master did not start'
    try:
        yield {'ca': ca, 'db': db, 'executor': ex, 'port': port}
    finally:
        try:
            srv.shutdown()
        except Exception:                    # noqa: BLE001, S110
            pass
        try:
            db.shutdown()
        except Exception:                    # noqa: BLE001, S110
            pass
        time.sleep(0.2)


def _binlog_file(ca, port):
    conn = pymysql.connect(
        host='127.0.0.1', port=port, user='root', password='',
        autocommit=True, connect_timeout=15, ssl=_ctx(ca))
    try:
        cur = conn.cursor()
        cur.execute('SHOW MASTER STATUS')
        row = cur.fetchone()
        assert row, 'SHOW MASTER STATUS 无结果'
        return str(row[0])
    finally:
        conn.close()


def test_binlog_dump_over_tls(tls_master):
    ctx = _ctx(tls_master['ca'])
    client = BinlogDumpClient('127.0.0.1', tls_master['port'], 'root', '',
                              ssl_context=ctx)
    try:
        assert client.connect().tls is True
        batch = client.dump(_binlog_file(tls_master['ca'], tls_master['port']),
                            16, max_events=10)
    finally:
        client.close()
    assert isinstance(batch, dict)
    assert 'events' in batch


def test_wrong_ca_is_rejected(tls_master, tmp_path):
    other_ca, _key, _name = _new_ca(tmp_path / 'evil')
    client = BinlogDumpClient('127.0.0.1', tls_master['port'], 'root', '',
                              ssl_context=_ctx(other_ca))
    try:
        with pytest.raises(ReplicaError) as excinfo:
            client.connect()
    finally:
        client.close()
    message = str(excinfo.value)
    assert 'TLS' in message or '证书' in message, message


def test_require_tls_rejects_plaintext(tls_master, monkeypatch):
    monkeypatch.setenv('LIGHTDB_REPLICA_REQUIRE_TLS', '1')
    file_name = _binlog_file(tls_master['ca'], tls_master['port'])
    plain = BinlogDumpClient('127.0.0.1', tls_master['port'], 'root', '')
    try:
        with pytest.raises(ReplicaError) as excinfo:
            plain.dump(file_name, 16)
    finally:
        plain.close()
    message = str(excinfo.value)
    assert '3159' in message or 'secure transport' in message, message

    # 同一主库上 TLS 客户端仍然可用
    client = BinlogDumpClient('127.0.0.1', tls_master['port'], 'root', '',
                              ssl_context=_ctx(tls_master['ca']))
    try:
        batch = client.dump(file_name, 16, max_events=10)
    finally:
        client.close()
    assert isinstance(batch, dict)


def test_prototype_passes_ssl_context_to_pymysql(tls_master, tmp_path,
                                                monkeypatch):
    from lightdb.db.database import Database

    captured = {}

    def fake_connect(**kwargs):
        captured.update(kwargs)
        raise RuntimeError('stop-after-capture')

    monkeypatch.setattr(pymysql, 'connect', fake_connect)
    ctx = _ctx(tls_master['ca'])
    target = Database(str(tmp_path / 'target'))
    try:
        proto = ReplicaPrototype('127.0.0.1', tls_master['port'], target,
                                 ssl_context=ctx)
        with pytest.raises(ReplicaRetryableError):
            proto._connect()
        assert captured.get('ssl') is ctx
    finally:
        target.shutdown()


def test_env_default_off_and_verify_switch(monkeypatch):
    monkeypatch.delenv('LIGHTDB_REPLICA_TLS', raising=False)
    assert make_ssl_context() is None
    monkeypatch.setenv('LIGHTDB_REPLICA_TLS', '1')
    monkeypatch.setenv('LIGHTDB_REPLICA_TLS_VERIFY', '0')
    ctx = make_ssl_context()
    assert ctx is not None
    assert ctx.check_hostname is False
    assert ctx.verify_mode == ssl.CERT_NONE
