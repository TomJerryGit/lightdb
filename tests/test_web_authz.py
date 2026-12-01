"""Web 端语句分类与角色授权的回归测试（2026-12-01 审计 P1-2.1 / P1-2.2）。

核心断言：
  * viewer/analyst 发 ``WITH ... DELETE/UPDATE`` 必须 403（旧实现会执行）；
  * developer 发 ``DROP TABLE`` / ``CREATE USER`` 必须 403（旧实现只查 write）；
  * admin 可以执行；未知/多语句一律拒绝；
  * ``/query/export`` 与报表执行入口同样走分类器而不是字符串前缀。
"""
import json
import os

import pytest
from fastapi.testclient import TestClient

from lightdb_studio.config import ConnectionInfo

TEST_SECRET = 'unit-test-authz-jwt-secret-7c6b5a'
USERS = {
    'admin': {'password': 'Adm1n-Pass-7c6b5a', 'role': 'admin'},
    'dev': {'password': 'Dev-Pass-7c6b5a', 'role': 'developer'},
    'viewer': {'password': 'Viewer-Pass-7c6b5a', 'role': 'viewer'},
}

_ENV_KEYS = ('LIGHTDB_WEB_SECRET', 'LIGHTDB_WEB_USERS', 'LIGHTDB_WEB_ORIGINS',
             'LIGHTDB_WEB_CONNECTIONS_FILE', 'LIGHTDB_WEB_ALLOWED_HOSTS')


class FakeDBConnection:
    instances = []

    def __init__(self, config):
        self.config = config
        self.queries = []
        FakeDBConnection.instances.append(self)

    def connect(self):
        return self

    def is_connected(self):
        return True

    def close(self):
        pass

    def switch_database(self, db):
        self.database = db

    def query(self, sql, params=None):
        self.queries.append(('query', sql))
        if 'COUNT(*)' in sql.upper():
            return ['COUNT(*)'], [(0,)]
        return ['id'], [(1,)]

    def execute(self, sql, params=None):
        self.queries.append(('execute', sql))
        return 1, None

    def get_databases(self):
        return ['main']

    def get_tables(self, db=None):
        return []

    def get_columns(self, table):
        return []


@pytest.fixture
def web_env(tmp_path, monkeypatch):
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    monkeypatch.setenv('HOME', str(tmp_path))
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('LIGHTDB_WEB_SECRET', TEST_SECRET)
    monkeypatch.setenv('LIGHTDB_WEB_USERS', json.dumps(USERS))

    from web import api, auth, server
    auth.reset_secret_cache()
    server.app_state.clear()
    api._session_conns.clear()
    FakeDBConnection.instances.clear()

    yield tmp_path

    auth.reset_secret_cache()
    server.app_state.clear()
    api._session_conns.clear()


def _client(monkeypatch):
    from web import api, server
    monkeypatch.setattr(api, 'DBConnection', FakeDBConnection)
    conn = ConnectionInfo(name='local', host='127.0.0.1', port=8888,
                          user='root', password='x')
    return TestClient(server.create_app(connections=[conn]))


def _headers(client, username):
    resp = client.post('/api/v1/login',
                       json={'username': username,
                             'password': USERS[username]['password']})
    assert resp.status_code == 200, resp.text
    return {'Authorization': 'Bearer ' + resp.json()['token']}


def _post(client, user, sql):
    return client.post('/api/v1/query',
                       json={'sql': sql, 'connection': 'local'},
                       headers=_headers(client, user))


# ==================== 只读角色不能写 ====================

@pytest.mark.parametrize('sql', [
    'WITH x AS (SELECT 1) DELETE FROM t',
    'WITH x AS (SELECT 1) UPDATE t SET v = 1',
    'DELETE FROM t',
    'UPDATE t SET v = 1',
    "INSERT INTO t VALUES (1)",
])
def test_viewer_write_is_forbidden(web_env, monkeypatch, sql):
    client = _client(monkeypatch)
    resp = _post(client, 'viewer', sql)
    assert resp.status_code == 403, resp.text
    # 关键：被拒绝的 SQL 不能真的到达连接层执行
    assert not [q for q in FakeDBConnection.instances[-1].queries
                if q[1].strip().upper().startswith(sql.split()[0].upper())]


def test_viewer_select_is_allowed(web_env, monkeypatch):
    client = _client(monkeypatch)
    resp = _post(client, 'viewer', 'WITH x AS (SELECT 1) SELECT * FROM x')
    assert resp.status_code == 200, resp.text
    assert resp.json()['ok'] is True


# ==================== developer 不能 DDL / DCL ====================

@pytest.mark.parametrize('sql', [
    'DROP TABLE t',
    'ALTER TABLE t ADD COLUMN c INT',
    "CREATE USER 'x'@'%' IDENTIFIED BY 'y'",
    "GRANT ALL ON *.* TO 'x'@'%'",
])
def test_developer_ddl_dcl_forbidden(web_env, monkeypatch, sql):
    client = _client(monkeypatch)
    resp = _post(client, 'dev', sql)
    assert resp.status_code == 403, resp.text


def test_developer_dml_allowed(web_env, monkeypatch):
    client = _client(monkeypatch)
    resp = _post(client, 'dev', 'UPDATE t SET v = 1')
    assert resp.status_code == 200, resp.text
    assert resp.json()['ok'] is True


# ==================== admin 可以，多语句/未知拒绝 ====================

def test_admin_ddl_allowed(web_env, monkeypatch):
    client = _client(monkeypatch)
    resp = _post(client, 'admin', 'DROP TABLE t')
    assert resp.status_code == 200, resp.text


@pytest.mark.parametrize('sql', [
    'SELECT 1; DROP TABLE t',
    'KILL 12345',                      # 解析器不识别 → fail-closed
    'SET GLOBAL max_connections = 1',
])
def test_multiple_or_unknown_statements_rejected(web_env, monkeypatch, sql):
    client = _client(monkeypatch)
    resp = _post(client, 'admin', sql)
    assert resp.status_code == 400, resp.text


# ==================== 导出端点同样走分类器 ====================

def test_export_query_rejects_cte_dml(web_env, monkeypatch):
    client = _client(monkeypatch)
    resp = client.post('/api/v1/query/export',
                       json={'sql': 'WITH x AS (SELECT 1) DELETE FROM t'},
                       headers=_headers(client, 'admin'))
    assert resp.status_code == 400, resp.text
    assert 'unsupported_export_sql' in resp.text


def test_export_query_allows_select(web_env, monkeypatch):
    client = _client(monkeypatch)
    resp = client.post('/api/v1/query/export',
                       json={'sql': 'SELECT 1'},
                       headers=_headers(client, 'viewer'))
    assert resp.status_code == 200, resp.text
