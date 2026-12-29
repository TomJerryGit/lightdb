"""Object Browser search options: async column-name search and scope.

The filter stays table-name "contains" by default.  Options add column names
(one information_schema query per connection, falling back to per-table
metadata) and an optional current-connection restriction.  Column indexes are
built in a background worker with a token/cancel handle so typing, refresh and
option changes never block the GUI thread or apply stale results.
"""
import copy
import threading

from PySide6.QtCore import Qt

from ..db.connection import DBConnection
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


def _tables_by_connection(tree):
    out = {}
    for node in _table_nodes(tree):
        data = node.data(0, Qt.UserRole)
        if not data:
            continue
        meta = node.data(0, Qt.UserRole + 1) or {}
        conn_name = str(meta.get('conn') or '')
        if not conn_name:
            continue
        out.setdefault(conn_name, set()).add(
            (str(data[1]), str(meta.get('db') or '')))
    return {name: sorted(tables) for name, tables in out.items()}


def _quote(value):
    return "'" + str(value).replace('\\', '\\\\').replace("'", "''") + "'"


def _index_from_info_schema(conn, conn_name, dbs, index):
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


def _index_per_table(conn, conn_name, tables, index, cancel):
    for table_name, db_name in tables:
        if cancel.is_set():
            break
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


def _snapshot(tree):
    """Copy everything the column-index worker needs from the UI thread."""
    tables_by_conn = _tables_by_connection(tree)
    entries = []
    for conn_name, conn in list(tree.connections.items()):
        if conn is None:
            continue
        entries.append({
            'name': conn_name,
            'conn': conn,
            'dbs': [d for d in _db_names(tree, conn_name)
                    if d.lower() != 'information_schema'],
            'tables': tables_by_conn.get(conn_name, []),
        })
    return entries


def _worker_connection(source):
    """Use an independent session for real connections; reuse test doubles."""
    if isinstance(source, DBConnection):
        work = DBConnection(copy.copy(source.config))
        work.connect()
        return work, True
    return source, False


def _run_index_build(tree, state, entries):
    index = {}
    error = ''
    for entry in entries:
        if state['cancel'].is_set():
            break
        work = None
        owned = False
        try:
            work, owned = _worker_connection(entry['conn'])
            state['conn_name'] = entry['name']
            tid = getattr(work, 'thread_id', None)
            if callable(tid):
                try:
                    state['thread_id'] = tid()
                except Exception:
                    state['thread_id'] = None
            if state['cancel'].is_set():
                break
            try:
                ok = _index_from_info_schema(
                    work, entry['name'], entry['dbs'], index)
            except Exception:
                ok = False
            if not ok:
                _index_per_table(
                    work, entry['name'], entry['tables'], index,
                    state['cancel'])
        except Exception as exc:                  # noqa: BLE001
            error = str(exc)
        finally:
            if owned and work is not None:
                try:
                    work.close()
                except Exception:
                    pass
            state['thread_id'] = None
    if state['cancel'].is_set():
        return
    try:
        tree._tree_load_signals.column_index_ready.emit(
            state['token'], index, error)
    except RuntimeError:
        pass


def _cancel_column_search(tree):
    state = getattr(tree, '_column_search_state', None)
    if state is None:
        return False
    state['cancel'].set()
    tree._column_search_state = None
    thread_id = state.get('thread_id')
    conn = tree.connections.get(state.get('conn_name'))
    if thread_id and conn is not None:
        try:
            conn.kill_connection(thread_id)
        except Exception:
            pass
    return True


def prepare_search(tree):
    """Start a background column-index build when column search needs one."""
    if not (getattr(tree, '_filter_text', '') and _attr(tree, 'columns')):
        return
    signature = _signature(tree)
    state = getattr(tree, '_column_search_state', None)
    if state is not None and state.get('signature') == signature:
        return
    if (getattr(tree, '_column_index', None) is not None
            and getattr(tree, '_column_index_signature', None) == signature):
        return
    if state is not None:
        _cancel_column_search(tree)
    tree._column_index = None
    tree._column_index_signature = None
    tree._column_search_error = ''
    entries = _snapshot(tree)
    if not entries:
        tree._column_index = {}
        tree._column_index_signature = signature
        return
    tree._column_search_seq = getattr(tree, '_column_search_seq', 0) + 1
    token = tree._column_search_seq
    cancel = threading.Event()
    state = {
        'token': token,
        'cancel': cancel,
        'thread_id': None,
        'signature': signature,
        'conn_name': entries[0]['name'],
    }
    tree._column_search_state = state
    threading.Thread(
        target=_run_index_build, args=(tree, state, entries),
        daemon=True, name='tree-column-search').start()


def on_column_index_ready(tree, token, index, error):
    """Main-thread continuation; stale/cancelled results are discarded."""
    state = getattr(tree, '_column_search_state', None)
    if state is None or state.get('token') != token:
        return
    tree._column_search_state = None
    if not _attr(tree, 'columns'):
        return
    signature = _signature(tree)
    if signature == state.get('signature'):
        tree._column_index = index if isinstance(index, dict) else {}
        tree._column_index_signature = signature
        tree._column_search_error = str(error or '')
    else:
        tree._column_index = None
        tree._column_index_signature = None
        tree._column_search_error = ''
    if getattr(tree, '_filter_text', ''):
        try:
            tree._apply_filter_now()
        except RuntimeError:
            pass


def is_column_search_pending(tree):
    return bool(getattr(tree, '_column_search_state', None) is not None
                and _attr(tree, 'columns')
                and getattr(tree, '_filter_text', ''))


def invalidate_column_index(tree):
    _cancel_column_search(tree)
    tree._column_index = None
    tree._column_index_signature = None
    tree._column_search_error = ''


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
