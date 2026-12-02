"""Web `/history` 按用户隔离（2026-12-01 P2）。

规则：条目带 owner；非管理员只看到自己的；管理员看全部；旧条目（无 owner）
只有管理员可见。
"""
import json

import pytest
from fastapi.testclient import TestClient

TEST_SECRET = 'unit-test-history-secret-9a8b7c'
USERS = {
    'admin': {'password': 'Adm1n-History-9a8b7c', 'role': 'admin'},
    'alice': {'password': 'Alice-History-9a8b7c', 'role': 'developer'},
    'bob': {'password': 'Bob-History-9a8b7c', 'role': 'developer'},
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    monkeypatch.setenv('LIGHTDB_WEB_SECRET', TEST_SECRET)
    monkeypatch.setenv('LIGHTDB_WEB_USERS', json.dumps(USERS))
    monkeypatch.delenv('LIGHTDB_WEB_CONNECTIONS_FILE', raising=False)
    from lightdb_studio.utils import history as hist_mod
    monkeypatch.setattr(hist_mod, 'HISTORY_FILE', tmp_path / 'history.json')
    from web import auth, server
    auth.reset_secret_cache()
    server.app_state.clear()
    return TestClient(server.create_app())


def _headers(client, user):
    resp = client.post('/api/v1/login',
                       json={'username': user,
                             'password': USERS[user]['password']})
    assert resp.status_code == 200, resp.text
    return {'Authorization': 'Bearer ' + resp.json()['token']}


def _sqls(client, user):
    resp = client.get('/api/v1/history', headers=_headers(client, user))
    assert resp.status_code == 200, resp.text
    return [entry['sql'] for entry in resp.json()['entries']]


def test_history_is_isolated_by_user(client):
    from lightdb_studio.utils.history import QueryHistory

    history = QueryHistory()
    history.add("SELECT 'alice-only'", owner='alice')
    history.add("SELECT 'bob-only'", owner='bob')
    history.add("SELECT 'legacy-entry'")          # 旧条目：没有 owner

    assert _sqls(client, 'alice') == ["SELECT 'alice-only'"]
    assert _sqls(client, 'bob') == ["SELECT 'bob-only'"]
    assert set(_sqls(client, 'admin')) == {
        "SELECT 'alice-only'", "SELECT 'bob-only'", "SELECT 'legacy-entry'"}


def test_history_requires_login(client):
    assert client.get('/api/v1/history').status_code == 401


def test_history_owner_persisted(client):
    from lightdb_studio.utils.history import QueryHistory

    QueryHistory().add('SELECT 42', owner='alice')
    stored = QueryHistory().recent()
    assert stored[0]['owner'] == 'alice'
