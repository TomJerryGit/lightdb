"""宣称登记表校验脚本（E-01）的行为测试。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'check_claims.py'


def _registry(claims):
    return {'schema': 'lightdb-claims/1', 'updated': '2026-12-01',
            'claims': claims}


def _claim(**kw):
    base = {'id': 'C-01', 'claim': 'demo', 'source': 'README.md',
            'marker': 'C-01',
            'checks': [{'kind': 'file', 'path': 'docs/a.md'}],
            'ci': True}
    base.update(kw)
    return base


def _make(tmp_path, claims, readme='- x <!-- claim:C-01 -->\n',
          files=('docs/a.md',)):
    root = tmp_path / 'repo'
    (root / 'docs').mkdir(parents=True)
    if readme is not None:
        (root / 'README.md').write_text(readme, encoding='utf-8')
    (root / 'docs' / 'claims.json').write_text(
        json.dumps(_registry(claims), ensure_ascii=False), encoding='utf-8')
    for rel in files:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('hello world\n', encoding='utf-8')
    return root


def _run(root, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), '--root', str(root), *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        check=False, timeout=60)


def test_valid_registry_passes(tmp_path):
    proc = _run(_make(tmp_path, [_claim()]))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_missing_evidence_file_fails(tmp_path):
    proc = _run(_make(tmp_path, [_claim()], files=()))
    assert proc.returncode == 1
    assert '文件不存在' in proc.stdout


def test_grep_mismatch_fails(tmp_path):
    claim = _claim(checks=[{'kind': 'grep', 'path': 'docs/a.md',
                            'pattern': 'not-there'}])
    proc = _run(_make(tmp_path, [claim]))
    assert proc.returncode == 1
    assert '找不到' in proc.stdout


def test_grep_match_passes(tmp_path):
    claim = _claim(checks=[{'kind': 'grep', 'path': 'docs/a.md',
                            'pattern': 'hello'}])
    proc = _run(_make(tmp_path, [claim]))
    assert proc.returncode == 0, proc.stdout


def test_command_check_registered_but_not_run(tmp_path):
    claim = _claim(checks=[{'kind': 'command', 'cmd': 'python -c "1"'}])
    proc = _run(_make(tmp_path, [claim]))
    assert proc.returncode == 0, proc.stdout


def test_unknown_marker_in_readme_fails(tmp_path):
    proc = _run(_make(tmp_path, [_claim()],
                      readme='- x <!-- claim:C-99 -->\n'))
    assert proc.returncode == 1
    assert 'C-99' in proc.stdout


def test_declared_marker_missing_from_readme_fails(tmp_path):
    root = _make(tmp_path, [_claim()], readme='no markers here\n')
    proc = _run(root)
    assert proc.returncode == 1
    assert 'README 中不存在' in proc.stdout


def test_duplicate_id_fails(tmp_path):
    claims = [_claim(), _claim(claim='again')]
    proc = _run(_make(tmp_path, claims))
    assert proc.returncode == 1
    assert '重复的 id' in proc.stdout


def test_bad_schema_fails(tmp_path):
    root = _make(tmp_path, [_claim()])
    (root / 'docs' / 'claims.json').write_text(
        json.dumps({'schema': 'nope', 'claims': []}), encoding='utf-8')
    proc = _run(root)
    assert proc.returncode == 1
    assert 'schema' in proc.stdout


def test_unknown_check_kind_fails(tmp_path):
    claim = _claim(checks=[{'kind': 'magic', 'path': 'docs/a.md'}])
    proc = _run(_make(tmp_path, [claim]))
    assert proc.returncode == 1
    assert '未知 kind' in proc.stdout
