"""部署前安全自检脚本（E-03）的行为测试。"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'security_check.py'


def _clean_env(extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith('LIGHTDB_')}
    env.update({'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8',
                # 子进程 cwd 是 tmp_path；显式指向仓库根，避免导入
                # site-packages 里的旧 lightdb（缺新配置字段）
                'PYTHONPATH': str(ROOT)})
    env.update(extra or {})
    return env


def _write_config(tmp_path, **kw):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(kw, ensure_ascii=False), encoding='utf-8')
    return path


def _run(tmp_path, *args, env_extra=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(tmp_path), env=_clean_env(env_extra),
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        check=False, timeout=120)


def test_default_loopback_has_no_fail(tmp_path):
    proc = _run(tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'FAIL=0' in proc.stdout


def test_public_bind_without_tls_fails(tmp_path):
    _write_config(tmp_path, host='0.0.0.0')
    proc = _run(tmp_path)
    assert proc.returncode == 1
    assert '[FAIL] net.host' in proc.stdout


def test_public_bind_with_tls_and_whitelist_passes(tmp_path):
    cert = tmp_path / 'server.crt'
    key = tmp_path / 'server.key'
    cert.write_text('cert', encoding='utf-8')
    key.write_text('key', encoding='utf-8')
    _write_config(tmp_path, host='0.0.0.0', ssl_enabled=True,
                  ssl_cert=str(cert), ssl_key=str(key),
                  ip_whitelist_enabled=True, ip_whitelist=['10.0.0.5'])
    proc = _run(tmp_path, '--config', str(tmp_path / 'config.json'))
    assert proc.returncode == 0, proc.stdout
    assert 'FAIL=0' in proc.stdout


def test_empty_password_fails(tmp_path):
    proc = _run(tmp_path, env_extra={'LIGHTDB_ALLOW_EMPTY_PASSWORD': '1'})
    assert proc.returncode == 1
    assert '[FAIL] auth.root_password' in proc.stdout


def test_whitelist_enabled_but_empty_fails(tmp_path):
    _write_config(tmp_path, ip_whitelist_enabled=True, ip_whitelist=[])
    proc = _run(tmp_path)
    assert proc.returncode == 1
    assert '[FAIL] net.whitelist' in proc.stdout


def test_ssl_enabled_without_cert_fails(tmp_path):
    _write_config(tmp_path, ssl_enabled=True)
    proc = _run(tmp_path)
    assert proc.returncode == 1
    assert '[FAIL] tls.cert' in proc.stdout


def test_require_secure_transport_without_tls_fails(tmp_path):
    _write_config(tmp_path, require_secure_transport=True)
    proc = _run(tmp_path)
    assert proc.returncode == 1
    assert '[FAIL] tls.required' in proc.stdout


def test_require_secure_transport_with_tls_passes(tmp_path):
    cert = tmp_path / 'server.crt'
    key = tmp_path / 'server.key'
    cert.write_text('cert', encoding='utf-8')
    key.write_text('key', encoding='utf-8')
    _write_config(tmp_path, ssl_enabled=True, require_secure_transport=True,
                  ssl_cert=str(cert), ssl_key=str(key))
    proc = _run(tmp_path)
    assert proc.returncode == 0, proc.stdout
    assert '[PASS] tls.required' in proc.stdout


def test_json_output_shape(tmp_path):
    proc = _run(tmp_path, '--json')
    assert proc.returncode == 0
    data = json.loads(proc.stdout)
    assert data['summary']['FAIL'] == 0
    ids = {c['id'] for c in data['checks']}
    assert {'net.host', 'auth.root_password', 'web.secret'} <= ids


def test_strict_treats_warn_as_failure(tmp_path):
    proc = _run(tmp_path, '--strict')
    assert proc.returncode == 1
    assert 'WARN=' in proc.stdout


def test_web_surface_defaults(tmp_path):
    proc = _run(tmp_path)
    assert '[PASS] web.docs' in proc.stdout
    assert '[WARN] web.metrics' in proc.stdout


def test_web_surface_hardened(tmp_path):
    proc = _run(tmp_path, env_extra={
        'LIGHTDB_WEB_DOCS': '1',
        'LIGHTDB_WEB_METRICS_TOKEN': 's3cret',
    })
    assert '[WARN] web.docs' in proc.stdout
    assert '[PASS] web.metrics' in proc.stdout


def test_root_password_file_acl_checked(tmp_path):
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'root.password').write_text('secret', encoding='utf-8')
    proc = _run(tmp_path, '--data-dir', str(data))
    assert 'auth.root_password' in proc.stdout
    # POSIX 默认 0644 → FAIL；Windows ACL 取决于 runner，至少不能崩
    assert proc.returncode in (0, 1), proc.stdout
