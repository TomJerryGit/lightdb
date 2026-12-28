"""Object Browser search options: column-name search and connection scope.

The filter stays table-name "contains" by default.  Options add column names
(one information_schema query per connection, falling back to per-table
metadata) and an optional current-connection restriction.
"""
from PySide6.QtCore import Qt

from ..db.metadata import MetadataLoader


def _attr(tree, name, default=False):
    return bool(getattr(tree, '_search_' + name, default))


def current_connection_name(tree):
    item = tree.tree.currentItem()
    while item is not None:
        data = item.data(0, Qt.UserRole)
        if data and data[0] == 'conn':
            return str(data[1])
        item = item.parent()
    return ''


def _db_names(tree, conn_name):
    root = tree._find_connection_item(conn_name)
    names = []
    if root is None:
        return names
    for i in range(root.childCount()):
        data = root.child(i).data(0, Qt.UserRole)
        if data and data[0] == 'db':
            names.append(str(data[1]))
    return names


def _table_nodes(tree):
    out = []

    def walk(parent):
        for i in range(parent.childCount()):
            node = parent.child(i)
            data = node.data(0, Qt.UserRole)
            if data and data[0] == 'table':
                out.append(node)
            walk(node)

    walk(tree.tree.invisibleRootItem())
    return out


def _signature(tree):
    return tuple(sorted(
        (str((node.data(0, Qt.UserRole + 1) or {}).get('conn') or ''),
         str((node.data(0, Qt.UserRole + 1) or {}).get('db') or ''),
         str(data[1]))
        for node in _table_nodes(tree)
        for data in [node.data(0, Qt.UserRole)]
        if data))


def _quote(value):
    return "'" + str(value).replace('\\', '\\\\').replace("'", "''") + "'"


def _index_from_info_schema(tree, conn_name, conn, index):
    dbs = [d for d in _db_names(tree, conn_name)
           if d.lower() != 'information_schema']
    sql = ('SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME '
           'FROM information_schema.COLUMNS')
    if dbs:
        sql += ' WHERE TABLE_SCHEMA IN (%s)' % ','.join(
            _quote(d) for d in dbs)
    _cols, rows = conn.query(sql)
    if not rows:
        return False
    parsed = 0
    for row in rows:
        if not row or len(row) < 3:
            raise ValueError('unexpected information_schema row')
        schema, table, column = str(row[0]), str(row[1]), str(row[2])
        index.setdefault((conn_name, schema, table), set()).add(
            column.lower())
        parsed += 1
    return parsed > 0


def _index_per_table(tree, conn_name, conn, index):
    for table_name, db_name in sorted({
            (str((node.data(0, Qt.UserRole) or ('', 'x'))[1]),
             str((node.data(0, Qt.UserRole + 1) or {}).get('db') or ''))
            for node in _table_nodes(tree)
            if str((node.data(0, Qt.UserRole + 1) or {}).get('conn') or '') == conn_name}):
        try:
            if db_name:
                conn.switch_database(db_name)
            for col in MetadataLoader(conn).columns(table_name) or []:
                name = str(col.get('name') or '')
                if name:
                    index.setdefault(
                        (conn_name, db_name, table_name), set()).add(
                        name.lower())
        except Exception:
            continue
    return index


def prepare_search(tree):
    """Build/reuse the column index if column search is enabled."""
    if not (getattr(tree, '_filter_text', '') and _attr(tree, 'columns')):
        return
    signature = _signature(tree)
    if (getattr(tree, '_column_index', None) is not None
            and getattr(tree, '_column_index_signature', None) == signature):
        return
    index = {}
    for conn_name, conn in list(tree.connections.items()):
        try:
            try:
                ok = _index_from_info_schema(tree, conn_name, conn, index)
            except Exception:
                ok = False
            if not ok:
                _index_per_table(tree, conn_name, conn, index)
        except Exception:
            continue
    tree._column_index = index
    tree._column_index_signature = signature


def invalidate_column_index(tree):
    tree._column_index = None
    tree._column_index_signature = None


def table_matches(tree, item):
    """Visibility predicate for NODE_TABLE items under current options."""
    text = getattr(tree, '_filter_text', '')
    if not text:
        return True
    data = item.data(0, Qt.UserRole)
    meta = item.data(0, Qt.UserRole + 1) or {}
    if not data:
        return True
    name = str(data[1])
    if _attr(tree, 'current_connection'):
        current = current_connection_name(tree)
        if current and str(meta.get('conn') or '') != current:
            return False
    if text in name.lower():
        return True
    if _attr(tree, 'columns'):
        index = getattr(tree, '_column_index', None) or {}
        columns = index.get((str(meta.get('conn') or ''),
                             str(meta.get('db') or ''), name))
        if columns and any(text in col for col in columns):
            return True
    return False


def set_search_option(tree, name, enabled):
    attr = '_search_' + name
    old = _attr(tree, name)
    setattr(tree, attr, bool(enabled))
    if name == 'columns' and bool(enabled) != old:
        invalidate_column_index(tree)
    tree._apply_filter_now()
