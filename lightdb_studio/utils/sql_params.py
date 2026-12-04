"""SQL 参数化执行辅助（纯函数，便于测试）。

- 界面统一使用 `?` 占位符；
- 执行前转换成 pymysql 的 `%s`，并转义 SQL 里原有的 `%`；
- 兼容单/双引号、反引号、注释里的 `?`（不替换）。
"""
from __future__ import annotations


def _walk_placeholders(sql):
    """返回 (占位符数量, 带 token 的 SQL)。"""
    text = str(sql or '')
    out = []
    count = 0
    i = 0
    quote = ''
    line_comment = False
    block_comment = False
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ''
        if line_comment:
            out.append(ch)
            if ch == '\n':
                line_comment = False
            i += 1
            continue
        if block_comment:
            out.append(ch)
            if ch == '*' and nxt == '/':
                out.append('/')
                i += 2
                block_comment = False
            else:
                i += 1
            continue
        if quote:
            out.append(ch)
            if ch == quote:
                if nxt == quote:                 # '' / "" 转义
                    out.append(nxt)
                    i += 2
                    continue
                quote = ''
            elif ch == '\\' and nxt:
                out.append(nxt)
                i += 2
                continue
            i += 1
            continue
        if ch in ("'", '"', '`'):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == '-' and nxt == '-':
            out.append('--')
            i += 2
            line_comment = True
            continue
        if ch == '#':
            out.append(ch)
            i += 1
            line_comment = True
            continue
        if ch == '/' and nxt == '*':
            out.append('/*')
            i += 2
            block_comment = True
            continue
        if ch == '?':
            out.append('\x00')
            count += 1
            i += 1
            continue
        out.append(ch)
        i += 1
    return count, ''.join(out)


def placeholder_count(sql):
    return _walk_placeholders(sql)[0]


def to_pymysql_sql(sql):
    """把界面 `?` 转成 pymysql `%s`，并转义原有 `%`。"""
    _count, marked = _walk_placeholders(sql)
    return marked.replace('%', '%%').replace('\x00', '%s')


def parse_param_line(line):
    """一行参数自动推断：NULL/布尔/整数/浮点/带引号字符串/普通字符串。"""
    text = str(line or '').strip()
    if text.upper() == 'NULL':
        return None
    if text.upper() in ('TRUE', 'FALSE'):
        return text.upper() == 'TRUE'
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1]
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def parse_params(text):
    return [parse_param_line(line)
            for line in str(text or '').splitlines() if line.strip()]


def validate_params(template, params):
    count = placeholder_count(template)
    if count != len(params):
        raise ValueError(
            f'占位符数量不匹配：SQL 有 {count} 个 ?，参数有 {len(params)} 个')
    return True
