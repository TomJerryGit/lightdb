"""Web SQL 语句分类与角色授权。

2026-12-01 审计 P1-2.1 / P1-2.2：此前 Web 端用 SQL 字符串前缀判断"是否
只读"，`WITH x AS (SELECT 1) DELETE FROM t` 以 ``WITH`` 开头被当成读语句，
viewer/analyst 可越权写删；写分支也只查 ``write`` 不查 ``ddl``，developer
可执行 DDL/DCL。

本模块用**引擎自己的解析器**判定语句类型（而不是看前缀），未知语句一律
拒绝（fail-closed）；角色 → 允许集合集中在这里，api/parity/报表共用。
"""
QUERY = 'query'
WRITE = 'write'
DDL = 'ddl'
DCL = 'dcl'
UNKNOWN = 'unknown'

#: 解析器返回的只读命令
_QUERY_COMMANDS = frozenset({'SELECT', 'SHOW', 'DESC', 'DESCRIBE',
                             'EXPLAIN', 'VALUES'})
#: 解析器返回的写命令
_WRITE_COMMANDS = frozenset({'INSERT', 'UPDATE', 'DELETE', 'REPLACE'})
#: DCL（账户/授权）命令：必须优先于 DDL 前缀判断
_DCL_COMMANDS = frozenset({'GRANT', 'REVOKE', 'CREATE USER', 'DROP USER',
                           'ALTER USER', 'SET PASSWORD'})
#: DDL 命令前缀
_DDL_PREFIXES = ('CREATE', 'DROP', 'ALTER', 'TRUNCATE', 'RENAME',
                 'COMPACT', 'VACUUM', 'OPTIMIZE')

#: 角色 → 允许的语句类别。未知角色为空集合（与旧 `_has_perm` 行为一致）。
ROLE_PERMISSIONS = {
    'admin': frozenset({QUERY, WRITE, DDL, DCL}),
    'developer': frozenset({QUERY, WRITE}),
    'analyst': frozenset({QUERY}),
    'viewer': frozenset({QUERY}),
}


def role_allowed(role: str, command: str) -> bool:
    """该角色是否允许执行该类语句。未知角色/未知类别一律拒绝。"""
    if command in ('', UNKNOWN):
        return False
    return command in ROLE_PERMISSIONS.get(str(role or '').lower(),
                                           frozenset())


def has_multiple_statements(sql: str) -> bool:
    """是否包含多条语句（分号后仍有非空白内容，忽略引号与注释里的分号）。

    引擎按单语句解析，多语句会被"静默只执行第一条"——在 Web 端这会让
    权限判断与实际执行产生歧义，因此直接拒绝。
    """
    s = str(sql or '')
    i, n = 0, len(s)
    quote = None
    in_line_comment = False
    in_block_comment = False
    while i < n:
        ch = s[i]
        if in_line_comment:
            if ch == '\n':
                in_line_comment = False
        elif in_block_comment:
            if s.startswith('*/', i):
                in_block_comment = False
                i += 2
                continue
        elif quote:
            if ch == quote:
                if i + 1 < n and s[i + 1] == quote:   # '' 转义
                    i += 2
                    continue
                quote = None
            elif ch == '\\' and quote in ("'", '"'):
                i += 2
                continue
        else:
            if ch in ("'", '"', '`'):
                quote = ch
            elif s.startswith('--', i):
                in_line_comment = True
                i += 2
                continue
            elif ch == '#':
                in_line_comment = True
            elif s.startswith('/*', i):
                in_block_comment = True
                i += 2
                continue
            elif ch == ';':
                rest = s[i + 1:].strip()
                if rest:
                    return True
        i += 1
    return False


def classify(sql: str) -> str:
    """把一条 SQL 归类为 query / write / ddl / dcl / unknown。

    未知（解析器无法识别、多语句、空语句）返回 ``unknown``；调用方必须
    按拒绝处理，不能放行。
    """
    text = str(sql or '').strip()
    if not text:
        return UNKNOWN
    if has_multiple_statements(text):
        return UNKNOWN
    try:
        from lightdb.sql.parser import Parser
        parsed = Parser().parse(text)
    except Exception:                      # 解析失败 = 不可识别
        return UNKNOWN
    if not isinstance(parsed, dict):
        return UNKNOWN
    command = str(parsed.get('command') or '').strip().upper()
    if not command:
        return UNKNOWN
    if command in _DCL_COMMANDS:
        return DCL
    if command in _QUERY_COMMANDS:
        return QUERY
    if command in _WRITE_COMMANDS:
        return WRITE
    if command.startswith(_DDL_PREFIXES):
        return DDL
    return UNKNOWN
