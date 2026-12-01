"""多进程连接准入的端到端测试（2026-12-01 审计 P1-1.1）。

需要真实的多进程原语（`multiprocessing.Queue` 用命名管道）。受限沙箱通常
禁止创建命名管道（`WinError 5`），此时整文件 skip；CI runner 必须真实执行。
因此本文件标记为 integration 语义：**跳过即视为未验证**，不能当作通过。

覆盖：
  * `ip_whitelist_enabled` + 不含本机地址 → 连接得到 1130；
  * 白名单包含 127.0.0.1 → 正常连接；
  * `max_connections=1` → 第二条并发连接得到 1040。
"""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mp_ipc_available() -> bool:
    """能否创建 multiprocessing.Queue（命名管道）。"""
    try:
        import multiprocessing as mp
        q = mp.Queue()
        q.close()
        q.join_thread()
        return True
    except Exception:
        return False


_MP_OK = _mp_ipc_available()

pytestmark = [
    pytest.mark.skipif(
        not _MP_OK,
        reason='当前环境禁止创建命名管道（multiprocessing.Queue），'
               '多进程端到端无法验证；必须在 CI runner 执行'),
]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def _wait_port(port, timeout=60) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            s.settimeout(0.5)
            if s.connect_ex(('127.0.0.1', port)) == 0:
                return True
        time.sleep(0.3)
    return False


class _Server:
    def __init__(self, tmp_path, extra_cfg):
        self.port = _free_port()
        self.data_dir = Path(tmp_path) / 'data'
        self.data_dir.mkdir(parents=True, exist_ok=True)
        cfg = {
            'host': '127.0.0.1', 'port': self.port,
            'data_dir': str(self.data_dir), 'workers': 2,
            'log_level': 'INFO', 'allow_empty_password': True,
        }
        cfg.update(extra_cfg)
        self.cfg_path = self.data_dir / 'config.json'
        self.cfg_path.write_text(json.dumps(cfg), encoding='utf-8')
        self.log_path = self.data_dir / 'server.log'
        self._log = None
        self.proc = None

    def start(self):
        self._log = open(self.log_path, 'w', encoding='utf-8')
        env = {**os.environ, 'PYTHONUTF8': '1',
               'PYTHONIOENCODING': 'utf-8',
               'LIGHTDB_ALLOW_EMPTY_PASSWORD': '1'}
        self.proc = subprocess.Popen(
            [sys.executable, '-m', 'lightdb.main', '--mode', 'multi',
             '--config', str(self.cfg_path),
             '--data-dir', str(self.data_dir),
             '--allow-empty-password'],
            cwd=str(ROOT), env=env, stdout=self._log,
            stderr=subprocess.STDOUT)
        if not _wait_port(self.port, timeout=60):
            tail = self.log_path.read_text(encoding='utf-8',
                                           errors='replace')[-2000:]
            raise AssertionError(f'多进程服务未监听端口，日志尾部:\n{tail}')

    def stop(self):
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
        if self._log is not None:
            self._log.close()
            self._log = None

    def connect(self, timeout=5):
        import pymysql
        return pymysql.connect(host='127.0.0.1', port=self.port,
                               user='root', password='',
                               connect_timeout=timeout)


def _error_code(exc) -> int:
    return int(getattr(exc, 'args', [0])[0])


def test_whitelist_rejects_loopback(tmp_path):
    srv = _Server(tmp_path, {'ip_whitelist_enabled': True,
                             'ip_whitelist': ['10.99.99.99']})
    srv.start()
    try:
        with pytest.raises(Exception) as ei:
            srv.connect()
        assert _error_code(ei.value) == 1130, str(ei.value)
    finally:
        srv.stop()


def test_whitelist_allows_loopback(tmp_path):
    srv = _Server(tmp_path, {'ip_whitelist_enabled': True,
                             'ip_whitelist': ['127.0.0.1']})
    srv.start()
    try:
        conn = srv.connect()
        conn.close()
    finally:
        srv.stop()


def test_max_connections_rejects_second_connection(tmp_path):
    srv = _Server(tmp_path, {'max_connections': 1})
    srv.start()
    try:
        first = srv.connect()
        try:
            with pytest.raises(Exception) as ei:
                srv.connect()
            assert _error_code(ei.value) == 1040, str(ei.value)
        finally:
            first.close()
    finally:
        srv.stop()
