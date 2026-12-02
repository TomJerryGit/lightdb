"""`root.password` 权限检查（2026-12-01 P2）。

POSIX：0600 之外（group/other 任意位）→ FAIL。
Windows：icacls 显示 Everyone / Users / Authenticated Users 有权限 → FAIL；
读不到 ACL → WARN（要求人工确认）。
"""
import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    'security_check_acl', ROOT / 'scripts' / 'security_check.py')
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def test_acl_parser_flags_broad_principals():
    text = (
        'C:\\data\\root.password S-1-5-18:(F)\n'
        '  S-1-1-0:(R)\n'
        '  S-1-5-32-545:(RX)\n'
    )
    problems = mod.acl_problems(text)
    assert len(problems) == 2
    assert any('S-1-1-0' in line for line in problems)


def test_acl_parser_allows_system_and_admin_only():
    text = (
        'C:\\data\\root.password S-1-5-18:(F)\n'
        '  S-1-5-32-544:(F)\n'
    )
    assert mod.acl_problems(text) == []


@pytest.mark.skipif(os.name == 'nt', reason='POSIX 权限位在 Windows 上无意义')
def test_posix_permissions(tmp_path):
    path = tmp_path / 'root.password'
    path.write_text('secret', encoding='utf-8')

    os.chmod(path, 0o644)
    status, message = mod.check_password_file_acl(path)
    assert status == 'FAIL', message

    os.chmod(path, 0o600)
    status, message = mod.check_password_file_acl(path)
    assert status == 'PASS', message


@pytest.mark.skipif(os.name != 'nt', reason='Windows ACL 路径')
def test_windows_acl_check_returns_status(tmp_path):
    path = tmp_path / 'root.password'
    path.write_text('secret', encoding='utf-8')
    status, message = mod.check_password_file_acl(path)
    assert status in ('PASS', 'WARN', 'FAIL')
    assert isinstance(message, str) and message
