"""多进程 worker 的 TLS 上下文（2026-12-02）。

多进程下 worker 自行 wrap socket；证书必须显式配置且存在，否则返回 None
（主进程启动时会告警）。这里验证：禁用/缺路径/坏证书 → None，有效证书 →
可用的 SSLContext。
"""
import datetime as _dt
import ssl

import pytest

crypto = pytest.importorskip('cryptography')

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from lightdb.net.worker import build_worker_ssl_context


def _write_cert(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - _dt.timedelta(minutes=5))
            .not_valid_after(now + _dt.timedelta(days=1))
            .sign(key, hashes.SHA256()))
    cert_file = tmp_path / 'server.crt'
    key_file = tmp_path / 'server.key'
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    return str(cert_file), str(key_file)


def test_disabled_returns_none():
    assert build_worker_ssl_context({}) is None
    assert build_worker_ssl_context({'ssl_enabled': False}) is None


def test_missing_or_bad_paths_return_none(tmp_path):
    assert build_worker_ssl_context({'ssl_enabled': True}) is None
    assert build_worker_ssl_context({
        'ssl_enabled': True,
        'ssl_cert': str(tmp_path / 'missing.crt'),
        'ssl_key': str(tmp_path / 'missing.key'),
    }) is None
    bad = tmp_path / 'bad.crt'
    bad.write_text('not a certificate', encoding='utf-8')
    assert build_worker_ssl_context({
        'ssl_enabled': True,
        'ssl_cert': str(bad),
        'ssl_key': str(bad),
    }) is None


def test_valid_cert_builds_server_context(tmp_path):
    cert, key = _write_cert(tmp_path)
    ctx = build_worker_ssl_context({
        'ssl_enabled': True, 'ssl_cert': cert, 'ssl_key': key})
    assert isinstance(ctx, ssl.SSLContext)
