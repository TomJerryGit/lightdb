"""更新链收敛：仅 https + 独立校验和（2026-12-01 P2，不做签名）。"""
import hashlib

import pytest

from lightdb_studio.utils.updater import (
    Artifact,
    UpdateError,
    _require_secure_url,
    download_update,
)


def test_remote_http_rejected_by_default(monkeypatch):
    monkeypatch.delenv('LIGHTDB_UPDATE_ALLOW_INSECURE', raising=False)
    with pytest.raises(UpdateError) as exc:
        _require_secure_url('http://example.com/pkg.zip', '安装包')
    assert 'https' in str(exc.value)


def test_https_file_and_loopback_allowed(monkeypatch):
    monkeypatch.delenv('LIGHTDB_UPDATE_ALLOW_INSECURE', raising=False)
    _require_secure_url('https://example.com/pkg.zip', '安装包')
    _require_secure_url('file:///tmp/pkg.zip', '安装包')
    _require_secure_url('C:/tmp/pkg.zip', '安装包')
    _require_secure_url('http://127.0.0.1:8080/pkg.zip', '安装包')
    _require_secure_url('http://localhost:8080/pkg.zip', '安装包')


def test_explicit_insecure_flag_allows_http(monkeypatch):
    monkeypatch.setenv('LIGHTDB_UPDATE_ALLOW_INSECURE', '1')
    _require_secure_url('http://10.0.0.5/pkg.zip', '安装包')


def _local_artifact(tmp_path):
    payload = b'lightdb-update-payload'
    src = tmp_path / 'pkg.zip'
    src.write_bytes(payload)
    sha = hashlib.sha256(payload).hexdigest()
    artifact = Artifact(platform='windows-x64', name='pkg.zip',
                        url=str(src), sha256=sha, size=len(payload))
    return payload, sha, artifact


def test_pinned_sha256_mismatch_rejects(tmp_path, monkeypatch):
    _payload, _sha, artifact = _local_artifact(tmp_path)
    monkeypatch.setenv('LIGHTDB_UPDATE_SHA256', '0' * 64)
    with pytest.raises(UpdateError) as exc:
        download_update(artifact, tmp_path / 'out')
    assert '独立校验和' in str(exc.value)
    assert not (tmp_path / 'out' / 'pkg.zip').exists()


def test_pinned_sha256_match_allows(tmp_path, monkeypatch):
    payload, sha, artifact = _local_artifact(tmp_path)
    monkeypatch.setenv('LIGHTDB_UPDATE_SHA256', sha)
    target = download_update(artifact, tmp_path / 'out')
    assert target.read_bytes() == payload


def test_pinned_sha256_bad_format_rejects(tmp_path, monkeypatch):
    _payload, _sha, artifact = _local_artifact(tmp_path)
    monkeypatch.setenv('LIGHTDB_UPDATE_SHA256', 'not-a-hash')
    with pytest.raises(UpdateError) as exc:
        download_update(artifact, tmp_path / 'out')
    assert '格式非法' in str(exc.value)


def test_manifest_http_remote_rejected(monkeypatch):
    from lightdb_studio.utils.updater import check_for_update
    monkeypatch.delenv('LIGHTDB_UPDATE_ALLOW_INSECURE', raising=False)
    with pytest.raises(UpdateError):
        check_for_update('http://example.com/manifest.json', '4.0.1')
