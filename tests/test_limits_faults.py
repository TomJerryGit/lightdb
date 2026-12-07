"""LIMITS 相关的故障注入：磁盘满时元数据保存、DDL 与写入并发。

目标是证明：
* 元数据保存失败必须显式报错，不能静默留下半套表；
* 并发 DDL/写入要么成功，要么显式报错；重启后数据必须一致。
"""
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _make_db(tmp_path):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor
    db = Database(str(tmp_path / 'data'))
    return db, Executor(db)


def test_meta_save_enospc_keeps_old_schema(tmp_path, monkeypatch):
    """CREATE TABLE 时 _meta.json 落盘 ENOSPC：报错，旧表仍可恢复。"""
    import lightdb.db.database as db_mod

    db, ex = _make_db(tmp_path)
    try:
        assert ex.execute_sql(
            'CREATE TABLE stable (id INT PRIMARY KEY)', {})['type'] == 'ok'
    finally:
        db.shutdown()

    db, ex = _make_db(tmp_path)
    try:
        real_replace = db_mod.os.replace

        def _enospc(src, dst):
            raise OSError(28, 'No space left on device (injected)')

        monkeypatch.setattr(db_mod.os, 'replace', _enospc)
        result = ex.execute_sql(
            'CREATE TABLE should_not_persist (id INT PRIMARY KEY)', {})
        monkeypatch.setattr(db_mod.os, 'replace', real_replace)
        assert result['type'] == 'error', result
        assert '28' in str(result) or 'space' in str(result).lower()
        assert not (tmp_path / 'data' / '_meta.json.tmp').exists()
    finally:
        db.shutdown()

    db2, ex2 = _make_db(tmp_path)
    try:
        names = {r[0] for r in ex2.execute_sql('SHOW TABLES', {})['rows']}
        assert 'stable' in names
        assert 'should_not_persist' not in names
        assert ex2.execute_sql(
            'SELECT COUNT(*) FROM stable', {})['rows'][0][0] == 0
    finally:
        db2.shutdown()


def test_meta_save_enospc_rolls_back_index(tmp_path, monkeypatch):
    """CREATE INDEX 元数据落盘 ENOSPC：报错后索引定义必须回滚。"""
    import lightdb.db.database as db_mod

    db, ex = _make_db(tmp_path)
    try:
        assert ex.execute_sql(
            'CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})['type'] == 'ok'
        assert ex.execute_sql('INSERT INTO t VALUES (1, 7)', {})['type'] == 'ok'
        real_replace = db_mod.os.replace

        def _enospc(src, dst):
            raise OSError(28, 'No space left on device (injected)')

        monkeypatch.setattr(db_mod.os, 'replace', _enospc)
        result = ex.execute_sql('CREATE INDEX idx_v ON t (v)', {})
        monkeypatch.setattr(db_mod.os, 'replace', real_replace)
        assert result['type'] == 'error', result
    finally:
        db.shutdown()

    db2, ex2 = _make_db(tmp_path)
    try:
        names = {str(r[2]).lower() for r in
                 ex2.execute_sql('SHOW INDEX FROM t', {})['rows']}
        assert 'idx_v' not in names, names
        assert ex2.execute_sql(
            'SELECT COUNT(*) FROM t', {})['rows'][0][0] == 1
    finally:
        db2.shutdown()


def test_concurrent_create_index_and_inserts_remain_consistent(tmp_path):
    """CREATE INDEX 与持续写入并发：允许串行化，但重启后行/索引必须一致。"""
    db, ex = _make_db(tmp_path)
    try:
        assert ex.execute_sql(
            'CREATE TABLE t (id INT PRIMARY KEY, v INT)', {})['type'] == 'ok'
        for i in range(80):
            assert ex.execute_sql(
                f'INSERT INTO t VALUES ({i}, {i})', {})['type'] == 'ok'

        errors = []
        started = threading.Event()
        done = threading.Event()

        def writer():
            started.set()
            try:
                for i in range(80, 160):
                    r = ex.execute_sql(
                        f'INSERT INTO t VALUES ({i}, {i})', {})
                    if r['type'] != 'ok':
                        errors.append(r)
            finally:
                done.set()

        thread = threading.Thread(target=writer, daemon=True)
        thread.start()
        assert started.wait(2)
        ddl = ex.execute_sql('CREATE INDEX idx_v ON t (v)', {})
        done.wait(10)
        thread.join(10)
        assert not thread.is_alive(), 'writer thread did not finish'
        assert ddl['type'] in ('ok', 'error'), ddl
        # 并发写入要么全部成功，要么显式失败；不能静默丢行
        assert not errors, errors[:2]
        count = ex.execute_sql('SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert count == 160, count
    finally:
        db.shutdown()

    db2, ex2 = _make_db(tmp_path)
    try:
        count = ex2.execute_sql('SELECT COUNT(*) FROM t', {})['rows'][0][0]
        assert count == 160, count
        scan = db2.tables['t'].integrity_scan(deep=True)
        assert scan['live_rows'] == 160, scan
        assert ex2.execute_sql(
            'SHOW INDEX FROM t', {})['type'] == 'resultset'
    finally:
        db2.shutdown()
