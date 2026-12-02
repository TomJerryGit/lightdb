"""Web 表面收敛：/docs 默认关闭、/metrics 支持 token（2026-12-01 P2）。"""
import pytest
from fastapi.testclient import TestClient

from web.server import create_app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv('LIGHTDB_WEB_DOCS', raising=False)
    monkeypatch.delenv('LIGHTDB_WEB_METRICS_TOKEN', raising=False)
    return TestClient(create_app())


def test_docs_disabled_by_default(client):
    assert client.get('/docs').status_code == 404
    assert client.get('/redoc').status_code == 404
    assert client.get('/openapi.json').status_code == 404


def test_docs_enabled_by_env(monkeypatch):
    monkeypatch.setenv('LIGHTDB_WEB_DOCS', '1')
    client = TestClient(create_app())
    assert client.get('/docs').status_code == 200
    assert client.get('/openapi.json').status_code == 200


def test_metrics_open_without_token(client):
    assert client.get('/metrics').status_code == 200
    assert client.get('/api/v1/metrics/json').status_code == 200


def test_metrics_requires_token_when_configured(monkeypatch):
    monkeypatch.setenv('LIGHTDB_WEB_METRICS_TOKEN', 's3cret-token')
    client = TestClient(create_app())

    assert client.get('/metrics').status_code == 401
    assert client.get('/metrics',
                      headers={'Authorization': 'Bearer wrong'}).status_code == 401
    assert client.get(
        '/metrics',
        headers={'Authorization': 'Bearer s3cret-token'}).status_code == 200
    assert client.get(
        '/metrics',
        headers={'X-Metrics-Token': 's3cret-token'}).status_code == 200
    assert client.get(
        '/api/v1/metrics/json',
        headers={'Authorization': 'Bearer s3cret-token'}).status_code == 200
