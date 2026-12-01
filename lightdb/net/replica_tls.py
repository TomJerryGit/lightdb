"""复制通道 TLS 配置（2026-12-01 审计 P1）。

主从拉取（`export` 的 pymysql 连接与 `protocol` 的 COM_BINLOG_DUMP）共用
同一份配置，保证两条链路不会一条加密、一条明文：

* `LIGHTDB_REPLICA_TLS=1`：启用 TLS；
* `LIGHTDB_REPLICA_TLS_CA`：主库证书的 CA（不设则用系统 CA）；
* `LIGHTDB_REPLICA_TLS_CERT` / `_KEY`：客户端证书（双向 TLS 时用）；
* `LIGHTDB_REPLICA_TLS_VERIFY=0`：**仅开发**，跳过证书与主机名校验（打 WARN）；
* `LIGHTDB_REPLICA_TLS_SERVER_NAME`：覆盖校验用的主机名（证书 CN/SAN 与
  连接地址不同时用）；
* 主库侧 `LIGHTDB_REPLICA_REQUIRE_TLS=1`：拒绝明文 `COM_BINLOG_DUMP`
  （MySQL 3159），防止客户端降级。
"""
from __future__ import annotations

import os
import ssl

from ..logger import logger


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return str(raw).strip().lower() not in ('', '0', 'false', 'off', 'no')


def tls_enabled() -> bool:
    """从库是否对主库启用 TLS。"""
    return _flag('LIGHTDB_REPLICA_TLS', False)


def require_tls() -> bool:
    """主库是否要求复制连接必须 TLS。"""
    return _flag('LIGHTDB_REPLICA_REQUIRE_TLS', False)


def tls_config() -> dict:
    """读取环境变量，返回一份显式配置（测试可直接传 dict 覆盖）。"""
    return {
        'enabled': tls_enabled(),
        'ca': (os.environ.get('LIGHTDB_REPLICA_TLS_CA') or '').strip(),
        'cert': (os.environ.get('LIGHTDB_REPLICA_TLS_CERT') or '').strip(),
        'key': (os.environ.get('LIGHTDB_REPLICA_TLS_KEY') or '').strip(),
        'verify': _flag('LIGHTDB_REPLICA_TLS_VERIFY', True),
        'server_hostname': (
            os.environ.get('LIGHTDB_REPLICA_TLS_SERVER_NAME') or '').strip(),
    }


def make_ssl_context(config: dict | None = None) -> ssl.SSLContext | None:
    """构造客户端 SSLContext；未启用 TLS 返回 None。"""
    cfg = dict(tls_config() if config is None else config)
    if not cfg.get('enabled'):
        return None
    ca = cfg.get('ca') or None
    ctx = ssl.create_default_context(cafile=ca)
    if not cfg.get('verify', True):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        logger.warn(
            '复制 TLS 已禁用证书校验（LIGHTDB_REPLICA_TLS_VERIFY=0），'
            '只允许在开发/排障环境使用')
    cert = cfg.get('cert')
    if cert:
        ctx.load_cert_chain(certfile=cert, keyfile=cfg.get('key') or None)
    return ctx
