"""Prometheus 指标端点（2026-12-01 P2：支持 token 鉴权）"""
import hmac
import os

from fastapi import APIRouter, HTTPException, Request, Response
from lightdb_studio.core.metrics import get_registry


router = APIRouter(tags=["metrics"])


def _metrics_token() -> str:
    return (os.environ.get('LIGHTDB_WEB_METRICS_TOKEN') or '').strip()


def _require_metrics_token(request: Request) -> None:
    """设置了 token 时要求 `Authorization: Bearer` 或 `X-Metrics-Token`。

    未设置时保持开放（本地回环默认；对外部署应设置 token 或由反代鉴权）。
    """
    token = _metrics_token()
    if not token:
        return
    supplied = ''
    auth = request.headers.get('authorization') or ''
    if auth.lower().startswith('bearer '):
        supplied = auth[7:].strip()
    if not supplied:
        supplied = (request.headers.get('x-metrics-token') or '').strip()
    if not hmac.compare_digest(supplied, token):
        raise HTTPException(
            status_code=401, detail='metrics token required',
            headers={'WWW-Authenticate': 'Bearer'})


@router.get("/metrics")
async def prometheus_metrics(request: Request):
    """Prometheus 抓取端点"""
    _require_metrics_token(request)
    registry = get_registry()
    text = registry.export_prometheus()
    return Response(content=text, media_type="text/plain; version=0.0.4")


@router.get("/api/v1/metrics/json")
async def json_metrics(request: Request):
    """JSON 格式指标（便于调试）"""
    _require_metrics_token(request)
    registry = get_registry()
    return {
        'counters': {
            f"{k[0]}{{{k[1]}}}": v
            for k, v in registry.counters.items()
        },
        'gauges': {
            f"{k[0]}{{{k[1]}}}": v
            for k, v in registry.gauges.items()
        },
    }