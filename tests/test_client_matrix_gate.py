"""客户端兼容矩阵门禁摘要的纯函数测试（不启动服务）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.client_matrix import summarize_matrix  # noqa: E402


def test_summary_requires_selected_clients():
    results = [
        {'client': 'probe_pymysql', 'ok': True},
        {'client': 'probe_sqlalchemy', 'ok': True},
        {'client': 'probe_mysql_connector', 'ok': True},
    ]
    summary = summarize_matrix(
        results, require=['pymysql', 'sqlalchemy', 'mysql-connector'])
    assert summary['ok'] is True
    assert summary['missing'] == []
    assert summary['failed'] == []
    assert summary['clients'] == ['mysql-connector', 'pymysql', 'sqlalchemy']


def test_summary_fails_on_missing_required_or_real_failure():
    results = [
        {'client': 'probe_pymysql', 'ok': True},
        {'client': 'probe_sqlalchemy', 'ok': None, 'skipped': True},
        {'client': 'probe_jdbc', 'ok': False, 'error': 'no jar'},
    ]
    summary = summarize_matrix(results, require=['pymysql', 'sqlalchemy'])
    assert summary['ok'] is False
    assert summary['required_ok'] is False
    assert summary['missing'] == ['sqlalchemy']
    assert summary['failed'] == ['jdbc']


def test_known_incompatible_client_does_not_fail_matrix():
    results = [
        {'client': 'probe_pymysql', 'ok': True},
        {'client': 'probe_mysql_cli', 'ok': False,
         'known_incompatible': True},
    ]
    summary = summarize_matrix(results, require=['pymysql'])
    assert summary['ok'] is True
    assert summary['failed'] == []
