"""真实 pymysql 网络导入链路：建表 → CSV 导出 → 分块导入 → 查询校验。"""
import socket
import threading
import time
from pathlib import Path

import pytest


def _free_port() -> int:
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]
    finally:
        s.close()


def _wait_port(port: int, timeout: float = 8.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        s = socket.socket()
        s.settimeout(0.3)
        try:
            s.connect(('127.0.0.1', port))
            return True
        except OSError:
            time.sleep(0.05)
        finally:
            s.close()
    return False


def test_pymysql_network_export_import(tmp_path):
    from lightdb.config import Config
    from lightdb.db.database import Database
    from lightdb.net.server import MySQLServer
    from lightdb.sql.executor import Executor
    from lightdb_studio.config import ConnectionInfo
    from lightdb_studio.db.connection import DBConnection
    from lightdb_studio.ui.import_export import (
        execute_chunked_import, load_import_file, normalize_import_params,
        write_export_chunked)

    port = _free_port()
    cfg = Config()
    cfg.host = '127.0.0.1'
    cfg.port = port
    db = Database(str(tmp_path / 'db'))
    ex = Executor(db)
    srv = MySQLServer(cfg, db, ex)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    assert _wait_port(port), 'server did not start'

    def _conn():
        c = DBConnection(ConnectionInfo(
            name='net', host='127.0.0.1', port=port,
            user='root', password='', database='default'))
        c.connect()
        return c

    src = _conn()
    dst = _conn()
    try:
        _n, err = src.execute(
            'CREATE TABLE net_orders (id INT PRIMARY KEY, '
            'customer VARCHAR(50), amount INT)')
        assert not err, err
        for i in range(1, 21):
            _n, err = src.execute(
                f"INSERT INTO net_orders VALUES ({i}, 'net-{i}', {i * 5})")
            assert not err, err
        cols, rows = src.query(
            'SELECT id, customer, amount FROM net_orders ORDER BY id')
        assert len(rows) == 20

        csv_path = tmp_path / 'net_orders.csv'
        write_export_chunked(csv_path, cols, rows, fmt='csv')
        loaded = load_import_file(csv_path)
        assert loaded['headers'] == ['id', 'customer', 'amount']

        _n, err = dst.execute(
            'CREATE TABLE net_orders_copy (id INT PRIMARY KEY, '
            'customer VARCHAR(50), amount INT)')
        assert not err, err
        params = normalize_import_params(loaded['rows'], 3)
        result = execute_chunked_import(
            dst, 'INSERT INTO net_orders_copy VALUES (%s, %s, %s)',
            params, batch_size=5)
        assert result['success'] == 20, result
        assert not result['failures']
        _cols, n_rows = dst.query('SELECT COUNT(*) FROM net_orders_copy')
        assert int(n_rows[0][0]) == 20
    finally:
        try:
            src.close()
        except Exception:
            pass
        try:
            dst.close()
        except Exception:
            pass
        try:
            srv.shutdown()
        except Exception:
            pass
        try:
            db.shutdown()
        except Exception:
            pass
