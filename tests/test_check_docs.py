"""`scripts/check_docs.py` 的行为测试（2026-12-01 审计 R0-06）。

覆盖：版本号不一致（README 徽章 / 安装包路径 / installer.iss）、README 死链、
发布说明缺少产物哈希或文件。
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'check_docs.py'


def _make_repo(tmp_path, *, badge='4.0.1', setup='4.0.1', iss='4.0.1',
               link='docs/LIMITS.md', notes_hashes=2, notes=True):
    root = tmp_path / 'repo'
    (root / 'lightdb').mkdir(parents=True)
    (root / 'lightdb' / '__init__.py').write_text(
        '__version__ = "4.0.1"\n', encoding='utf-8')
    (root / 'packaging').mkdir()
    (root / 'docs').mkdir()
    (root / 'docs' / 'LIMITS.md').write_text('# limits\n', encoding='utf-8')
    (root / 'README.md').write_text(
        f'[![Version](https://img.shields.io/badge/version-{badge}-blue.svg)]()\n'
        f'> 安装包 `dist/installer/LightDB-Studio-Setup-{setup}.exe`\n'
        f'[限制]({link})\n', encoding='utf-8')
    (root / 'packaging' / 'installer.iss').write_text(
        f'#define AppVersion "{iss}"\n', encoding='utf-8')
    if notes:
        hashes = ['a' * 64, 'b' * 64][:notes_hashes]
        body = ['# 发布说明', 'LightDB-Studio-Setup-4.0.1.exe',
                'LightDB-Studio-4.0.1-win64.zip'] + hashes
        (root / 'docs' / 'RELEASE_NOTES_4.0.1.md').write_text(
            '\n'.join(body) + '\n', encoding='utf-8')
    return root


def _run(root):
    return subprocess.run(
        [sys.executable, str(SCRIPT), '--root', str(root)],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        check=False, timeout=60)


def test_consistent_repo_passes(tmp_path):
    proc = _run(_make_repo(tmp_path))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_badge_version_mismatch_fails(tmp_path):
    proc = _run(_make_repo(tmp_path, badge='4.0.0'))
    assert proc.returncode == 1
    assert '徽章版本' in proc.stdout


def test_installer_path_mismatch_fails(tmp_path):
    proc = _run(_make_repo(tmp_path, setup='4.0.0'))
    assert proc.returncode == 1
    assert '安装包路径版本' in proc.stdout


def test_installer_iss_mismatch_fails(tmp_path):
    proc = _run(_make_repo(tmp_path, iss='4.0.0'))
    assert proc.returncode == 1
    assert 'installer.iss' in proc.stdout


def test_broken_readme_link_fails(tmp_path):
    proc = _run(_make_repo(tmp_path, link='docs/NOT_EXIST.md'))
    assert proc.returncode == 1
    assert '链接目标不存在' in proc.stdout


def test_release_notes_missing_hashes_fails(tmp_path):
    proc = _run(_make_repo(tmp_path, notes_hashes=1))
    assert proc.returncode == 1
    assert 'SHA256' in proc.stdout


def test_release_notes_missing_file_fails(tmp_path):
    proc = _run(_make_repo(tmp_path, notes=False))
    assert proc.returncode == 1
    assert '缺少发布说明' in proc.stdout
