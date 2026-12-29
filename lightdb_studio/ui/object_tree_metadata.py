"""Async table metadata loading for the Object Browser.

Expanding a table loads columns, indexes and triggers in a background worker.
The UI thread only snapshots the table key and shows a loading placeholder;
real ``DBConnection`` sources use an independent session so the shared UI
connection is never blocked or protocol-interleaved.  Completed results are
validated against the item token/attachment, cached and then rendered.

Test doubles that are not ``DBConnection`` instances are reused directly so
the existing parser/failure tests can exercise the same rendering path.
"""
import copy
import os
import threading

from PySide6.QtCore import Qt

from ..db.connection import DBConnection
from ..db.metadata import MetadataLoader
from ..utils.i18n import i18n
from .object_tree_model import ObjectTreeItem


def async_table_metadata_enabled():
    return os.environ.get('LIGHTDB_SYNC_TREE') != '1'


def fetch_table_metadata(conn, table):
    """Read columns/indexes/triggers for one table (errors degrade safely)."""
    columns = MetadataLoader(conn).columns(table) or []
    indexes = []
    try:
        _cols, rows = conn.query(f"SHOW INDEX FROM `{table}`")
        for r in rows or []:
            # MySQL shape: Table, Non_unique, Key_name, Seq_in_index,
            #              Column_name, ...
            try:
                indexes.append({'name': str(r[2]),
                                'unique': int(r[1]) == 0,
                                'column': str(r[4]) if len(r) > 4 else ''})
            except Exception:
                continue
    except Exception:
        indexes = []
    triggers = []
    try:
        _cols, rows = conn.query("SHOW TRIGGERS")
        for r in rows or []:
            # (Trigger, Event, Table, Statement, Timing, ...)
            if len(r) >= 3 and str(r[2]) == str(table):
                triggers.append({'name': str(r[0]), 'event': str(r[1])})
    except Exception:
        triggers = []
    return {'columns': columns, 'indexes': indexes, 'triggers': triggers}


def populate_table_children(item, key, cached):
    """Render cached columns/indexes/triggers below a table node."""
    from .object_tree import (
        NODE_COLUMN, NODE_INDEX, NODE_INDEX_FOLDER, NODE_TRIGGER,
        NODE_TRIGGER_FOLDER, mono_tree_icon,
    )

    item.takeChildren()
    columns = cached.get('columns') or []
    if columns:
        for col in columns:
            name = str(col.get('name', ''))
            ctype = str(col.get('type', ''))
            key_mark = ('PK ' if str(col.get('key', '')).upper() == 'PRI'
                        else '')
            citem = ObjectTreeItem(item)
            citem.setText(0, f"{key_mark}{name}  {ctype}".strip())
            citem.setIcon(0, mono_tree_icon(NODE_COLUMN))
            citem.setData(0, Qt.UserRole, (NODE_COLUMN, name))
            citem.setData(0, Qt.UserRole + 1, {
                'conn': key[0], 'db': key[1], 'table': key[2],
                'type': ctype, 'null': col.get('null', 'YES'),
                'key': col.get('key', ''), 'default': col.get('default'),
                'extra': col.get('extra', ''),
            })
    else:
        empty = ObjectTreeItem(item)
        empty.setText(0, i18n.t('tree.no_columns'))

    index_folder = ObjectTreeItem(item)
    index_folder.setText(0, i18n.t('tree.indexes'))
    index_folder.setIcon(0, mono_tree_icon('folder'))
    index_folder.setData(0, Qt.UserRole, (NODE_INDEX_FOLDER, 'indexes'))
    index_folder.setData(0, Qt.UserRole + 1,
                         {'conn': key[0], 'db': key[1], 'table': key[2]})
    for idx in cached.get('indexes') or []:
        iitem = ObjectTreeItem(index_folder)
        mark = 'UNIQUE ' if idx.get('unique') else ''
        iitem.setText(0, f"{mark}{idx.get('name', '')}")
        iitem.setIcon(0, mono_tree_icon(NODE_INDEX))
        iitem.setData(0, Qt.UserRole, (NODE_INDEX, str(idx.get('name', ''))))
        iitem.setData(0, Qt.UserRole + 1,
                      {'conn': key[0], 'db': key[1], 'table': key[2],
                       'column': idx.get('column', ''),
                       'unique': bool(idx.get('unique'))})

    trg_folder = ObjectTreeItem(item)
    trg_folder.setText(0, i18n.t('tree.triggers'))
    trg_folder.setIcon(0, mono_tree_icon('folder'))
    trg_folder.setData(0, Qt.UserRole, (NODE_TRIGGER_FOLDER, 'triggers'))
    trg_folder.setData(0, Qt.UserRole + 1,
                       {'conn': key[0], 'db': key[1], 'table': key[2]})
    for trg in cached.get('triggers') or []:
        titem = ObjectTreeItem(trg_folder)
        titem.setText(0, trg.get('name', ''))
        titem.setData(0, Qt.UserRole,
                      (NODE_TRIGGER, str(trg.get('name', ''))))
        titem.setData(0, Qt.UserRole + 1,
                      {'conn': key[0], 'db': key[1], 'table': key[2],
                       'event': trg.get('event', '')})


def load_table_children(tree, item, force=False):
    """Load/cached-render table metadata; sync only for the test env flag."""
    key = tree._table_key(item)
    if key is None:
        return
    if async_table_metadata_enabled():
        if not force:
            cached = tree._table_cache.get(key)
            if cached is not None:
                populate_table_children(item, key, cached)
                return
        else:
            tree._table_cache.pop(key, None)
        return start_table_metadata_loader(tree, item, key, replace=force)

    cached = None if force else tree._table_cache.get(key)
    if cached is None:
        cached = tree._fetch_table_children(*key)
        tree._table_cache[key] = cached
    populate_table_children(item, key, cached)


def _loaders(tree):
    loaders = getattr(tree, '_table_meta_loaders', None)
    if loaders is None:
        loaders = {}
        tree._table_meta_loaders = loaders
    return loaders


def _cancel_state(tree, token, state, clear_placeholder=True):
    state['cancel'].set()
    thread_id = state.get('thread_id')
    conn = tree.connections.get(state.get('conn_name'))
    if thread_id and conn is not None:
        try:
            conn.kill_connection(thread_id)
        except Exception:
            pass
    item = state.get('item')
    if item is not None and clear_placeholder:
        try:
            if item.is_attached() and \
                    item.data(0, Qt.UserRole + 2) == token:
                item.setData(0, Qt.UserRole + 2, None)
                item.takeChildren()
        except RuntimeError:
            pass


def cancel_table_metadata_loaders(tree, conn_name=None):
    """Cancel in-flight table metadata workers (cooperative + KILL)."""
    loaders = getattr(tree, '_table_meta_loaders', None) or {}
    cancelled = 0
    for token, state in list(loaders.items()):
        if conn_name is not None and state.get('conn_name') != conn_name:
            continue
        cancelled += 1
        loaders.pop(token, None)
        _cancel_state(tree, token, state)
    return cancelled


def _run_metadata_loader(tree, item, token, key, source, state):
    payload = {'columns': [], 'indexes': [], 'triggers': []}
    error = ''
    work = None
    owned = False
    cancel = state['cancel']
    try:
        if cancel.is_set():
            return
        if source is None:
            error = 'connection not available'
        else:
            if isinstance(source, DBConnection):
                work = DBConnection(copy.copy(source.config))
                work.connect()
                owned = True
                try:
                    state['thread_id'] = work.thread_id()
                except Exception:
                    state['thread_id'] = None
            else:
                work = source
                tid = getattr(work, 'thread_id', None)
                if callable(tid):
                    try:
                        state['thread_id'] = tid()
                    except Exception:
                        pass
            if cancel.is_set():
                return
            if key[1]:
                work.switch_database(key[1])
            if cancel.is_set():
                return
            payload = fetch_table_metadata(work, key[2])
    except Exception as exc:                      # noqa: BLE001
        error = str(exc)
    finally:
        if owned and work is not None:
            try:
                work.close()
            except Exception:
                pass
    if cancel.is_set():
        return
    try:
        tree._tree_load_signals.table_meta_ready.emit(
            item, token, payload, error)
    except RuntimeError:
        pass


def start_table_metadata_loader(tree, item, key, replace=False):
    """Start one token-guarded worker after rendering a loading hint."""
    try:
        if not item.is_attached():
            return
    except RuntimeError:
        return
    token = item.data(0, Qt.UserRole + 2)
    loaders = _loaders(tree)
    if token in loaders:
        if not replace:
            return
        old_state = loaders.pop(token)
        _cancel_state(tree, token, old_state)
    # A force refresh replaces any previous token; older results are rejected
    # by on_table_meta_ready.
    tree._table_meta_seq = getattr(tree, '_table_meta_seq', 0) + 1
    token = tree._table_meta_seq
    state = {
        'cancel': threading.Event(),
        'thread_id': None,
        'conn_name': key[0],
        'token': token,
        'item': item,
        'key': key,
    }
    loaders[token] = state
    item.setData(0, Qt.UserRole + 2, token)
    item.takeChildren()
    loading = ObjectTreeItem(item)
    loading.setText(0, i18n.t('tree.loading'))
    source = tree.connections.get(key[0])
    threading.Thread(
        target=_run_metadata_loader,
        args=(tree, item, token, key, source, state),
        daemon=True, name='tree-table-metadata').start()


def on_table_meta_ready(tree, item, token, payload, error):
    """Main-thread continuation with token/attachment validation."""
    loaders = getattr(tree, '_table_meta_loaders', None) or {}
    state = loaders.get(token)
    if state is None or state.get('item') is not item:
        return
    loaders.pop(token, None)
    try:
        attached = item.is_attached()
    except RuntimeError:
        return
    if not attached or item.data(0, Qt.UserRole + 2) != token:
        return
    item.setData(0, Qt.UserRole + 2, None)
    key = state.get('key')
    if key is None:
        return
    data = payload if isinstance(payload, dict) else {}
    if error:
        # Preserve the old safe fallback: show empty metadata instead of
        # leaving a permanent loading row.  A force refresh retries.
        data = {'columns': [], 'indexes': [], 'triggers': []}
    tree._table_cache[key] = data
    populate_table_children(item, key, data)
