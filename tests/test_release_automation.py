"""一键发布脚本（2026-12-01 审计 E-02）的行为测试。

覆盖前置校验（版本/干净工作区/tag）、便携 zip 生成、`--skip-build` 的产物检查、
以及 CLI 的 dry-run 与失败退出码。真实构建（PyInstaller/Inno）由 CI 执行。
"""
import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'release.py'


def _load():
    spec = importlib.util.spec_from_file_location('lightdb_release_script',
                                                  SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rel = _load()


def _git(root, *args):
    proc = subprocess.run(['git', *args], cwd=str(root), check=False,
                          capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    assert proc.returncode == 0, (args, proc.stderr)
    return proc


def _make_repo(tmp_path, version='4.0.1', dirty=False, tag=True):
    root = tmp_path / 'repo'
    (root / 'lightdb').mkdir(parents=True)
    (root / 'lightdb' / '__init__.py').write_text(
        f'__version__ = "{version}"\n', encoding='utf-8')
    _git(root, 'init')
    _git(root, 'config', 'user.email', 'release-test@example.com')
    _git(root, 'config', 'user.name', 'release-test')
    _git(root, 'add', '.')
    _git(root, 'commit', '-m', 'init')
    if tag:
        _git(root, 'tag', f'v{version}')
    if dirty:
        (root / 'untracked.txt').write_text('x', encoding='utf-8')
    return root


def test_validate_ok(tmp_path):
    root = _make_repo(tmp_path)
    rel.validate('4.0.1', root)


def test_version_mismatch_rejected(tmp_path):
    root = _make_repo(tmp_path)
    with pytest.raises(rel.ReleaseError):
        rel.validate('9.9.9', root)


def test_dirty_tree_rejected_unless_allowed(tmp_path):
    root = _make_repo(tmp_path, dirty=True)
    with pytest.raises(rel.ReleaseError):
        rel.validate('4.0.1', root)
    rel.validate('4.0.1', root, allow_dirty=True)


def test_missing_tag_rejected_unless_allowed(tmp_path):
    root = _make_repo(tmp_path, tag=False)
    with pytest.raises(rel.ReleaseError):
        rel.validate('4.0.1', root)
    rel.validate('4.0.1', root, require_tag=False)


def test_make_portable_zip_contents(tmp_path):
    src = tmp_path / 'studio' / 'LightDB-Studio'
    (src / 'sub').mkdir(parents=True)
    (src / 'LightDB-Studio.exe').write_bytes(b'exe')
    (src / 'sub' / 'lib.dll').write_bytes(b'dll')
    out = tmp_path / 'release' / 'LightDB-Studio-4.0.1-win64.zip'
    rel.make_portable_zip(src, out)
    assert out.is_file()
    with zipfile.ZipFile(out) as zf:
        names = set(zf.namelist())
    # 内容在 zip 根，不套外层目录
    assert 'LightDB-Studio.exe' in names
    assert 'sub/lib.dll' in names


def test_make_portable_zip_missing_source(tmp_path):
    with pytest.raises(rel.ReleaseError):
        rel.make_portable_zip(tmp_path / 'nope', tmp_path / 'x.zip')


def test_artifact_paths():
    installer, portable = rel.artifacts(ROOT, '4.0.1')
    assert installer.name == 'LightDB-Studio-Setup-4.0.1.exe'
    assert portable.name == 'LightDB-Studio-4.0.1-win64.zip'


def test_skip_build_requires_existing_artifacts(tmp_path):
    root = _make_repo(tmp_path)
    with pytest.raises(rel.ReleaseError):
        rel.release('4.0.1', root=root, skip_build=True, verify=False)


def test_cli_dry_run_ok(tmp_path):
    root = _make_repo(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), '--root', str(root),
         '--version', '4.0.1', '--dry-run'],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        check=False, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'make_release_manifest.py' in proc.stdout


def test_cli_version_mismatch_exit_2(tmp_path):
    root = _make_repo(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), '--root', str(root),
         '--version', '9.9.9', '--dry-run'],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        check=False, timeout=120)
    assert proc.returncode == 2
    assert '不一致' in (proc.stdout + proc.stderr)
