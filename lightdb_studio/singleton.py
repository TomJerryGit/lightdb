"""单实例探测：只有真正响应 ACK 的 LightDB 才让新进程退出。

旧实现只要 TCP 端口可连接就认为"已有实例"。操作系统/旧进程/无关服务
占用 45987 时，新 GUI 会静默退出（本机曾出现旧监听 PID 不可访问）。
现在必须收到 `LIGHTDB_ACTIVE` 才判定已有实例；无 ACK 则继续启动，
端口仍被占时退化为多实例模式，而不是打不开。
"""
from __future__ import annotations

import os
import socket

DEFAULT_PORT = 45987
HELLO = b'LIGHTDB_SHOW\n'
ACK = b'LIGHTDB_ACTIVE\n'


def singleton_port() -> int:
    raw = os.environ.get('LIGHTDB_STUDIO_SINGLETON_PORT', '')
    try:
        value = int(raw) if raw else DEFAULT_PORT
    except ValueError:
        return DEFAULT_PORT
    return value if 1 <= value <= 65535 else DEFAULT_PORT


def probe_existing_instance(port: int = None, timeout: float = 0.6) -> bool:
    """连接并发送 HELLO；仅收到 ACK 才返回 True。"""
    port = DEFAULT_PORT if port is None else int(port)
    try:
        with socket.create_connection(('127.0.0.1', port),
                                      timeout=timeout) as sock:
            sock.sendall(HELLO)
            sock.settimeout(timeout)
            chunks = []
            total = 0
            while total < 256:
                try:
                    data = sock.recv(128)
                except socket.timeout:
                    break
                if not data:
                    break
                chunks.append(data)
                total += len(data)
                if ACK in b''.join(chunks):
                    return True
            return ACK in b''.join(chunks)
    except OSError:
        return False
