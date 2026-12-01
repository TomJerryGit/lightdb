"""Web 攻击面收敛（2026-12-01 审计 P1，R1-01）。

覆盖：
  * `state_file` 必须在允许目录内，且响应不再回显原始 JSON；
  * `/metrics/summary?url=` 只允许 `LIGHTDB_WEB_ALLOWED_HOSTS` 中的主机，
    非 http/https 一律拒绝，抓取不跟随重定向；
  * 报表导出落盘路径使用 UUID 且必须位于临时目录内；
  * `__SLOW_QUERY_LOG__` 非 admin 只能看到自己的行。
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from lightdb_studio.config import ConnectionInfo

TEST_SECRET = 'unit-test-hardening-secret-1a2b3c'
USERS = {
    'admin': {'password': 'Adm1n-Hard-1a2b3c', 'role': 'admin'},
    'viewer': {'password': 'Viewer-Hard-1a2b3c', 'role': 'viewer'},
}
_ENV_KEYS = (
    'LIGHTDB_WEB_SECRET', 'LIGHTDB_WEB_USERS', 'LIGHTDB_WEB_ORIGINS',
    'LIGHTDB_WEB_CONNECTIONS_FILE', 'LIGHTDB_WEB_ALLOWED_HOSTS',
    'LIGHTDB_REPLICA_STATE_DIR', 'LIGHTDB_REPLICA_STATE',
    'LIGHTDB_METRICS_URL',
)


class FakeConn:
    def __init__(self, config):
        self.config = config

    def connect(self):
        return self

    def is_connected(self):
        return True

    def close(self):
        pass

    def switch_database(self, db):
        pass

    def query(self, sql, params=None):
        if sql.strip().upper().startswith('SHOW SLAVE STATUS'):
            return ['Master_Host'], []
        return ['x'], [(1,)]

    def execute(self, sql, params=None):
        return 1, None

    def get_databases(self):
        return ['default']

    def get_tables(self, db=None):
        return []

    def get_columns(self, table):
        return []


@pytest.fixture
def web_env(tmp_path, monkeypatch):
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('LIGHTDB_WEB_SECRET', TEST_SECRET)
    monkeypatch.setenv('LIGHTDB_WEB_USERS', json.dumps(USERS))
    from web import api, auth, server
    auth.reset_secret_cache()
    server.app_state.clear()
    api._session_conns.clear()
    yield tmp_path
    auth.reset_secret_cache()
    server.app_state.clear()
    api._session_conns.clear()


def _client(monkeypatch):
    from web import api, server
    monkeypatch.setattr(api, 'DBConnection', FakeConn)
    conn = ConnectionInfo(name='local', host='127.0.0.1', port=8888,
                          user='root', password='x')
    return TestClient(server.create_app(connections=[conn]))


def _headers(client, username='admin'):
    resp = client.post('/api/v1/login',
                       json={'username': username,
                             'password': USERS[username]['password']})
    assert resp.status_code == 200, resp.text
    return {'Authorization': 'Bearer ' + resp.json()['token']}


# ==================== 1. state_file ====================

def test_state_file_outside_allowlist_rejected(web_env, monkeypatch):
    allowed = web_env / 'allowed'
    allowed.mkdir()
    monkeypatch.setenv('LIGHTDB_REPLICA_STATE_DIR', str(allowed))
    secret = web_env / 'secret.json'
    secret.write_text(json.dumps({'password': 's3cr3t-value'}),
                      encoding='utf-8')

    client = _client(monkeypatch)
    resp = client.get('/api/v1/replication/status',
                      params={'state_file': str(secret)},
                      headers=_headers(client))
    assert resp.status_code == 400, resp.text
    assert resp.json()['detail']['code'] == 'state_file_rejected'
    assert 's3cr3t-value' not in resp.text


def test_state_file_inside_allowlist_ok_without_raw(web_env, monkeypatch):
    allowed = web_env / 'allowed'
    allowed.mkdir()
    monkeypatch.setenv('LIGHTDB_REPLICA_STATE_DIR', str(allowed))
    state = allowed / 'state.json'
    state.write_text(json.dumps({'master_host': 'm', 'last_seq': 9,
                                 'secret_key': 'do-not-echo'}),
                     encoding='utf-8')

    client = _client(monkeypatch)
    resp = client.get('/api/v1/replication/status',
                      params={'state_file': str(state)},
                      headers=_headers(client))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body['configured'] is True
    assert body['fields']['exec_pos'] == '9'
    assert 'state_raw' not in body
    assert 'do-not-echo' not in resp.text


def test_state_file_disabled_without_roots(web_env, monkeypatch):
    state = web_env / 'state.json'
    state.write_text(json.dumps({'master_host': 'm'}), encoding='utf-8')
    client = _client(monkeypatch)
    resp = client.get('/api/v1/replication/status',
                      params={'state_file': str(state)},
                      headers=_headers(client))
    assert resp.status_code == 400
    assert resp.json()['detail']['code'] == 'state_file_rejected'


# ==================== 2. metrics SSRF ====================

def test_metrics_url_without_allowlist_rejected(web_env, monkeypatch):
    client = _client(monkeypatch)
    resp = client.get('/api/v1/metrics/summary',
                      params={'url': 'http://169.254.169.254/latest/meta-data'},
                      headers=_headers(client, 'viewer'))
    assert resp.status_code == 403, resp.text
    assert resp.json()['detail']['code'] == 'metrics_url_not_allowed'


def test_metrics_url_not_in_allowlist_rejected(web_env, monkeypatch):
    monkeypatch.setenv('LIGHTDB_WEB_ALLOWED_HOSTS', 'metrics.local')
    client = _client(monkeypatch)
    resp = client.get('/api/v1/metrics/summary',
                      params={'url': 'http://127.0.0.1:1/metrics'},
                      headers=_headers(client, 'viewer'))
    assert resp.status_code == 403
    assert resp.json()['detail']['code'] == 'metrics_url_not_allowed'


def test_metrics_url_allowlisted_can_fetch(web_env, monkeypatch):
    monkeypatch.setenv('LIGHTDB_WEB_ALLOWED_HOSTS', 'metrics.local')
    from web import production as prod
    monkeypatch.setattr(prod, 'fetch_metrics',
                        lambda url, timeout=5.0:
                        'lightdb_queries_per_second 3.5\n')
    client = _client(monkeypatch)
    resp = client.get('/api/v1/metrics/summary',
                      params={'url': 'http://metrics.local/metrics'},
                      headers=_headers(client, 'viewer'))
    assert resp.status_code == 200, resp.text
    assert resp.json()['summary']['qps']['value'] == 3.5


@pytest.mark.parametrize('url', ['file:///etc/passwd',
                                 'ftp://metrics.local/x',
                                 'http:///no-host'])
def test_metrics_url_bad_scheme_or_host_rejected(web_env, monkeypatch, url):
    monkeypatch.setenv('LIGHTDB_WEB_ALLOWED_HOSTS', 'metrics.local')
    client = _client(monkeypatch)
    resp = client.get('/api/v1/metrics/summary', params={'url': url},
                      headers=_headers(client))
    assert resp.status_code == 400
    assert resp.json()['detail']['code'] == 'metrics_url_invalid'


def test_metrics_fetch_disables_redirects():
    from web import production as prod
    handler = prod._NoRedirect()
    assert handler.redirect_request(
        None, None, 302, 'Found', {}, 'http://evil/') is None


# ==================== 3. 报表导出路径 ====================

def test_report_tmp_path_inside_dir_and_unique(tmp_path):
    from web import api
    p1 = api._report_tmp_path(str(tmp_path), 'csv')
    p2 = api._report_tmp_path(str(tmp_path), 'csv')
    assert Path(p1).parent == tmp_path.resolve()
    assert p1 != p2
    assert Path(p1).suffix == '.csv'


@pytest.mark.parametrize('name', [
    r'..\..\target\victim', 'C:\\tmp\\x', 'a/b/c', 'bad\r\nname',
])
def test_safe_attachment_name_strips_path_and_control(name):
    from web import api
    out = api._safe_attachment_name(name, 'csv')
    assert '/' not in out and '\\' not in out
    assert '\r' not in out and '\n' not in out
    assert out.endswith('.csv')


def test_safe_attachment_name_empty_falls_back():
    from web import api
    assert api._safe_attachment_name('', 'xlsx') == 'report.xlsx'


# ==================== 4. 慢查询日志可见性 ====================

def test_slow_query_log_scoped_to_user(tmp_path):
    from lightdb.db.database import Database
    from lightdb.net.observability import SlowQueryLog
    from lightdb.sql.executor import Executor

    db = Database(str(tmp_path / 'data'))
    try:
        log = SlowQueryLog(data_dir=str(tmp_path / 'data'),
                           threshold_ms=0, enabled=False)
        ex = Executor(db)
        # Database.slowlog 是只读属性；Executor 侧是普通属性，直接注入
        ex.slowlog = log
        log.record('alice', 'SELECT 1', 600)
        log.record('bob', 'SELECT 2', 700)

        alice = ex._slow_query_relation(
            {'user': 'alice', 'host': '%', 'database': 'default'})
        assert {row[1] for row in alice.rows} == {'alice'}

        root = ex._slow_query_relation(
            {'user': 'root', 'host': '%', 'database': 'default'})
        assert {'alice', 'bob'} <= {row[1] for row in root.rows}
    finally:
        db.shutdown()
