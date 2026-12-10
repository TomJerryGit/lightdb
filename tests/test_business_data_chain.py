"""真实业务数据链路：建表写入 → CSV 导出/导入 → 备份 → 恢复校验。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import backup_automation as auto  # noqa: E402


def _create_orders(data_dir: Path, rows: int = 50):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor

    db = Database(str(data_dir))
    ex = Executor(db)
    ex.execute_sql(
        'CREATE TABLE orders (id INT PRIMARY KEY, customer VARCHAR(50), '
        'amount INT)', {})
    for i in range(1, rows + 1):
        ex.execute_sql(
            f"INSERT INTO orders VALUES ({i}, 'customer-{i}', {i * 10})", {})
    out = ex.execute_sql(
        'SELECT id, customer, amount FROM orders ORDER BY id', {})
    assert out.get('type') == 'resultset', out
    db.shutdown()
    return out['columns'], out['rows']


def _count_orders(data_dir: Path):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor

    db = Database(str(data_dir))
    ex = Executor(db)
    result = ex.execute_sql('SELECT COUNT(*), SUM(amount) FROM orders', {})
    assert result.get('type') == 'resultset', result
    db.shutdown()
    rows = result['rows']
    return int(rows[0][0]), int(rows[0][1])


class _ExecutorConn:
    """把进程内 Executor 适配成 import worker 需要的 conn 接口。"""

    def __init__(self, executor):
        from lightdb_studio.ui.import_export import _sql_literal
        self.ex = executor
        self._lit = _sql_literal

    def _run(self, sql, params):
        stmt = sql % tuple(self._lit(v) for v in params)
        result = self.ex.execute_sql(stmt, {})
        if result.get('type') == 'error':
            return 0, result.get('message') or 'error'
        return int(result.get('affected', 0)), None

    def execute(self, sql, params=()):
        return self._run(sql, params)

    def execute_many(self, sql, rows):
        n = 0
        for params in rows:
            affected, err = self._run(sql, params)
            if err:
                return n, err
            n += affected
        return n, None



def test_business_data_export_import_backup_restore(tmp_path):
    from lightdb_studio.ui.import_export import (
        execute_chunked_import, load_import_file, normalize_import_params,
        write_export_chunked)

    main_data = tmp_path / 'main_data'
    cols, rows = _create_orders(main_data, rows=50)
    assert len(rows) == 50

    csv_path = tmp_path / 'orders.csv'
    write_export_chunked(csv_path, cols, rows, fmt='csv')
    loaded = load_import_file(csv_path)
    assert loaded['headers'] == ['id', 'customer', 'amount']
    assert len(loaded['rows']) == 50

    # 真实导入到第二个库
    copy_data = tmp_path / 'copy_data'
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor

    copy_db = Database(str(copy_data))
    copy_ex = Executor(copy_db)
    copy_ex.execute_sql(
        'CREATE TABLE orders_copy (id INT PRIMARY KEY, customer VARCHAR(50), '
        'amount INT)', {})
    params = normalize_import_params(loaded['rows'], 3)
    result = execute_chunked_import(
        _ExecutorConn(copy_ex),
        'INSERT INTO orders_copy VALUES (%s, %s, %s)', params,
        batch_size=10)
    assert result['success'] == 50, result
    assert not result['failures']
    _copy_res = copy_ex.execute_sql(
        'SELECT COUNT(*) FROM orders_copy', {})
    assert _copy_res.get('type') == 'resultset'
    assert int(_copy_res['rows'][0][0]) == 50
    copy_db.shutdown()

    # 备份 + 真实恢复
    backup_root = tmp_path / 'backup'
    assert auto.main([
        'run', '--data-dir', str(main_data), '--out', str(backup_root),
        '--drill']) == 0
    status = json.loads((backup_root / 'status.json').read_text(encoding='utf-8'))
    assert status['ok'] is True
    assert status['verify']['ok'] is True
    backups = auto.list_backups(backup_root)
    assert backups

    restore_data = tmp_path / 'restored_data'
    rc = subprocess.call([
        sys.executable, str(ROOT / 'scripts' / 'snapshot_restore.py'),
        '--snapshot', str(backups[-1]),
        '--data-dir', str(restore_data),
        '--no-server-check', '--force'], cwd=str(ROOT))
    assert rc == 0
    count, total = _count_orders(restore_data)
    assert count == 50
    assert total == sum(i * 10 for i in range(1, 51))
