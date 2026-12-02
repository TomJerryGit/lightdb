"""审计日志口令脱敏（2026-12-01 P2）。

DCL 语句（CREATE/ALTER USER、SET PASSWORD、GRANT ... IDENTIFIED BY、
PASSWORD() 函数）里的口令/认证串必须替换成 `***`，文件与 `SHOW AUDIT LOG`
的内存环形缓冲同源，不能一处脱敏一处原文。
"""
import json
from pathlib import Path

import pytest

from lightdb.security.audit import AuditLogger, mask_secrets


@pytest.mark.parametrize('sql,secret', [
    ("CREATE USER 'u'@'%' IDENTIFIED BY 'topsecret'", 'topsecret'),
    ("ALTER USER 'u'@'%' IDENTIFIED BY 'topsecret'", 'topsecret'),
    ("CREATE USER 'u'@'%' IDENTIFIED WITH mysql_native_password BY 'topsecret'",
     'topsecret'),
    ("CREATE USER 'u'@'%' IDENTIFIED WITH caching_sha2_password AS 'topsecret'",
     'topsecret'),
    ("SET PASSWORD FOR 'u'@'%' = 'topsecret'", 'topsecret'),
    ("GRANT ALL ON *.* TO 'u'@'%' IDENTIFIED BY 'topsecret'", 'topsecret'),
    ("SELECT PASSWORD('topsecret')", 'topsecret'),
])
def test_mask_secrets(sql, secret):
    masked = mask_secrets(sql)
    assert secret not in masked, masked
    assert '***' in masked, masked
    # 幂等：已脱敏的文本再次处理不变
    assert mask_secrets(masked) == masked


def test_mask_escaped_quote_in_password():
    sql = r"CREATE USER 'u'@'%' IDENTIFIED BY 'p\'w'"
    masked = mask_secrets(sql)
    assert "p\\'w" not in masked, masked
    assert '***' in masked
    assert masked.endswith("'")


def test_mask_alter_user_replace_old_password():
    sql = ("ALTER USER 'u'@'%' IDENTIFIED BY 'newpass' "
           "REPLACE 'oldpass'")
    masked = mask_secrets(sql)
    assert 'newpass' not in masked, masked
    assert 'oldpass' not in masked, masked
    assert masked.count('***') == 2, masked


def test_mask_does_not_touch_replace_function():
    sql = "SELECT REPLACE(name, 'a', 'b') FROM t"
    assert mask_secrets(sql) == sql


def test_mask_keeps_unrelated_sql():
    for sql in ("SELECT 1", "CREATE TABLE t (id INT)",
                "INSERT INTO t VALUES (1, 'a')"):
        assert mask_secrets(sql) == sql


def test_audit_logger_writes_masked_sql(tmp_path):
    logger = AuditLogger(str(tmp_path), level='DCL')
    try:
        logger.record('root', 'CREATE USER',
                      "CREATE USER 'u'@'h' IDENTIFIED BY 'topsecret'", True)
    finally:
        logger.close()
    text = (tmp_path / 'audit.log').read_text(encoding='utf-8')
    assert 'topsecret' not in text
    last = json.loads(text.strip().splitlines()[-1])
    assert '***' in last['sql']


def test_executor_audit_sink_masks_and_flushes(tmp_path):
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor

    db = Database(str(tmp_path / 'data'))
    ex = Executor(db)
    try:
        result = ex.execute_sql(
            "CREATE USER 'alice'@'%' IDENTIFIED BY 'pw123456'", {})
        assert result['type'] == 'ok', result
        ex.audit.flush()
    finally:
        db.shutdown()

    audit_file = Path(db.data_dir) / 'audit.log'
    assert audit_file.exists()
    text = audit_file.read_text(encoding='utf-8')
    assert 'pw123456' not in text
    assert '***' in text
