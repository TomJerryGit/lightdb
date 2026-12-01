"""CI 门禁脚本的行为测试（2026-12-01 审计 P1：0 用例也能绿）。

历史缺陷：
  * check_junit.py 只数 failure/error，不校验用例总数 —— `tests="0"` 也 exit 0；
  * CI 主动放行 pytest 原始非零退出码；
  * Qt 不可用时 GUI 测试"整文件不收集"，JUnit 里连 skipped 都没有。

本测试直接跑脚本 CLI（子进程），覆盖修复后的行为。
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'check_junit.py'


def _xml(cases):
    """cases: list of (name, status) status in {'pass','fail','skip'}"""
    rows = []
    for name, status in cases:
        if status == 'pass':
            rows.append(f'<testcase classname="m" name="{name}" />')
        elif status == 'fail':
            rows.append(
                f'<testcase classname="m" name="{name}">'
                f'<failure message="boom">trace</failure></testcase>')
        else:
            rows.append(
                f'<testcase classname="m" name="{name}">'
                f'<skipped message="skip" /></testcase>')
    return ('<?xml version="1.0" encoding="utf-8"?>'
            f'<testsuites><testsuite name="pytest" tests="{len(cases)}">'
            + ''.join(rows) + '</testsuite></testsuites>')


def _write(tmp_path, cases):
    path = tmp_path / 'results.xml'
    path.write_text(_xml(cases), encoding='utf-8')
    return path


def _run(path, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(path), *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        check=False, timeout=60)


def test_passing_suite_passes(tmp_path):
    path = _write(tmp_path, [('a', 'pass'), ('b', 'pass')])
    proc = _run(path, '--min-tests', '2')
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_failure_fails(tmp_path):
    path = _write(tmp_path, [('a', 'pass'), ('b', 'fail')])
    proc = _run(path, '--min-tests', '1')
    assert proc.returncode == 1
    assert 'FAILED' in proc.stdout


def test_zero_tests_fails_with_min_tests(tmp_path):
    """核心回归：0 条用例不能再被当成通过。"""
    path = _write(tmp_path, [])
    proc = _run(path, '--min-tests', '2')
    assert proc.returncode == 1, proc.stdout
    assert '低于下限' in proc.stdout


def test_zero_tests_passes_without_min_tests(tmp_path):
    """默认不设下限时保持旧行为（脚本可被其它调用方复用）。"""
    path = _write(tmp_path, [])
    proc = _run(path)
    assert proc.returncode == 0


def test_too_many_skips_fails(tmp_path):
    cases = [('a', 'pass'), ('b', 'pass'), ('c', 'skip'), ('d', 'skip')]
    path = _write(tmp_path, cases)
    proc = _run(path, '--max-skip-ratio', '0.4')
    assert proc.returncode == 1
    assert 'skip 比例' in proc.stdout


def test_skip_ratio_within_limit_passes(tmp_path):
    cases = [('a', 'pass')] * 9 + [('b', 'skip')]
    path = _write(tmp_path, cases)
    proc = _run(path, '--max-skip-ratio', '0.2')
    assert proc.returncode == 0, proc.stdout


def test_missing_file_fails(tmp_path):
    proc = _run(tmp_path / 'does-not-exist.xml')
    assert proc.returncode == 1


def test_malformed_xml_fails(tmp_path):
    path = tmp_path / 'bad.xml'
    path.write_text('<not-xml', encoding='utf-8')
    proc = _run(path)
    assert proc.returncode == 1
