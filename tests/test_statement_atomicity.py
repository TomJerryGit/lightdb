"""autocommit 多行 DML 的语句级原子性（2026-12-01 审计 P1）。

MySQL 语义：一条 `UPDATE`/`DELETE` 要么整条生效，要么整条不生效。
此前 autocommit 路径不压物理 undo，且 `finally` 无条件写 COMMIT ——
行锁超时等中途失败时，前面已处理的行被当成"已提交"落盘。

修复后：autocommit 的 UPDATE/DELETE 也压 undo；失败时 `abort_txn` +
`wal.abort`（ABORT 让恢复按 loser 处理），成功时丢弃 undo。
"""
from lightdb.db.database import Database
from lightdb.sql.executor import Executor
from tests.faults import short_lock_timeout


def _make(tmp_path):
    db = Database(str(tmp_path / 'data'))
    ex = Executor(db)
    ex.execute_sql('CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})
    for i in range(1, 4):
        ex.execute_sql(f'INSERT INTO t VALUES ({i}, 0)', {})
    return db, ex


def _values(ex):
    result = ex.execute_sql('SELECT id, v FROM t ORDER BY id', {})
    assert result['type'] == 'resultset', result
    return {int(r[0]): int(r[1]) for r in result['rows']}


def _hold_lock(ex, holder):
    ex.execute_sql('BEGIN', holder)
    assert ex.execute_sql(
        'UPDATE t SET v = 7 WHERE id = 2', holder)['type'] == 'ok'


def test_autocommit_multirow_update_rolls_back_on_lock_timeout(tmp_path):
    db, ex = _make(tmp_path)
    holder = {}
    try:
        _hold_lock(ex, holder)
        with short_lock_timeout(0.2):
            result = ex.execute_sql('UPDATE t SET v = 99', {})
        assert result['type'] == 'error', result
        assert '锁' in str(result.get('message') or ''), result

        # 关键：id=1/3 不能被部分更新（id=2 被 holder 锁住，值未定）
        vals = _values(ex)
        assert vals[1] == 0, f'部分更新未回滚: {vals}'
        assert vals[3] == 0, f'部分更新未回滚: {vals}'
    finally:
        ex.execute_sql('ROLLBACK', holder)
        db.shutdown()

    # 重启后也不能出现部分更新
    db2 = Database(str(tmp_path / 'data'))
    ex2 = Executor(db2)
    try:
        vals = _values(ex2)
        assert vals == {1: 0, 2: 0, 3: 0}, vals
    finally:
        db2.shutdown()


def test_autocommit_multirow_delete_rolls_back_on_lock_timeout(tmp_path):
    db, ex = _make(tmp_path)
    holder = {}
    try:
        _hold_lock(ex, holder)
        with short_lock_timeout(0.2):
            result = ex.execute_sql('DELETE FROM t', {})
        assert result['type'] == 'error', result
        count = ex.execute_sql(
            'SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert count == 3, f'部分删除未回滚: {count}'
    finally:
        ex.execute_sql('ROLLBACK', holder)
        db.shutdown()


def test_autocommit_multirow_update_success_applies_all(tmp_path):
    db, ex = _make(tmp_path)
    try:
        result = ex.execute_sql('UPDATE t SET v = 5', {})
        assert result['type'] == 'ok', result
        assert _values(ex) == {1: 5, 2: 5, 3: 5}
        # 后续语句仍正常（undo 已清理、锁已释放）
        assert ex.execute_sql(
            'UPDATE t SET v = 6 WHERE id = 1', {})['type'] == 'ok'
        assert ex.execute_sql(
            'DELETE FROM t WHERE id = 3', {})['type'] == 'ok'
        assert ex.execute_sql(
            'SELECT COUNT(*) FROM t', {})['rows'][0][0] == 2
    finally:
        db.shutdown()


def test_explicit_transaction_partial_then_rollback(tmp_path):
    """显式事务保持原语义：语句失败后事务仍可继续/回滚，整体撤销。"""
    db, ex = _make(tmp_path)
    holder, waiter = {}, {}
    try:
        _hold_lock(ex, holder)
        ex.execute_sql('BEGIN', waiter)
        with short_lock_timeout(0.2):
            result = ex.execute_sql('UPDATE t SET v = 99', waiter)
        assert result['type'] == 'error', result
        # 显式事务里不允许隐式回滚已处理的语句部分：由用户 ROLLBACK 统一撤销
        assert ex.execute_sql('ROLLBACK', waiter)['type'] == 'ok'
    finally:
        ex.execute_sql('ROLLBACK', holder)
        db.shutdown()

    db2 = Database(str(tmp_path / 'data'))
    ex2 = Executor(db2)
    try:
        assert _values(ex2) == {1: 0, 2: 0, 3: 0}
    finally:
        db2.shutdown()


def test_autocommit_single_row_update_still_works(tmp_path):
    db, ex = _make(tmp_path)
    try:
        result = ex.execute_sql('UPDATE t SET v = 3 WHERE id = 2', {})
        assert result['type'] == 'ok', result
        assert _values(ex) == {1: 0, 2: 3, 3: 0}
    finally:
        db.shutdown()
