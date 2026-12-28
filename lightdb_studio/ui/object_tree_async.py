"""Object Browser async table loading: tokens, batching and real cancellation.

Each table-list load owns a token stored on its folder (UserRole+2) and a
worker state in tree._table_loaders.  Refreshing/reloading cancels outstanding
workers (setting a cooperative event and KILLing the worker session) and
clears pending render batches so stale results never touch a new tree.
"""
import threading

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor

from ..db.connection import DBConnection
from ..db.metadata import MetadataLoader
from ..utils.i18n import i18n
from .object_tree_model import ObjectTreeItem

TABLE_BATCH_SIZE = 120


def _loaders(tree):
    loaders = getattr(tree, '_table_loaders', None)
    if loaders is None:
        loaders = {}
        tree._table_loaders = loaders
    return loaders


def cancel_table_loaders(tree, conn_name=None, reason=''):
    """Cancel in-flight table-list workers (cooperative + KILL session)."""
    loaders = getattr(tree, '_table_loaders', None) or {}
    cancelled = 0
    for token, state in list(loaders.items()):
        if conn_name is not None and state.get('conn_name') != conn_name:
            continue
        cancelled += 1
        state.get('cancel').set()
        thread_id = state.get('thread_id')
        conn = tree.connections.get(state.get('conn_name'))
        if thread_id and conn is not None:
            try:
                conn.kill_connection(thread_id)
            except Exception:
                pass
        loaders.pop(token, None)
    batches = getattr(tree, '_table_batches', None)
    if batches is not None:
        for token in list(batches):
            if conn_name is None or batches[token].get('conn_name') == conn_name:
                batches.pop(token, None)
    return cancelled


def start_table_loader(tree, conn, conn_name, db_name, folder):
    config = conn.config
    tree._table_load_seq = getattr(tree, '_table_load_seq', 0) + 1
    token = tree._table_load_seq
    folder.setData(0, Qt.UserRole + 2, token)
    cancel = threading.Event()
    state = {'cancel': cancel, 'thread_id': None,
             'conn_name': conn_name, 'token': token}
    _loaders(tree)[token] = state

    def _run():
        tables = []
        error = ''
        work = None
        try:
            if cancel.is_set():
                return
            work = DBConnection(config)
            work.connect()
            state['thread_id'] = work.thread_id()
            if cancel.is_set():
                return
            work.switch_database(db_name)
            tables = list(MetadataLoader(work).tables())
        except Exception as exc:                  # noqa: BLE001
            error = str(exc)
        finally:
            if work is not None:
                try:
                    work.close()
                except Exception:
                    pass
            _loaders(tree).pop(token, None)
        if cancel.is_set():
            return
        try:
            tree._tree_load_signals.tables_ready.emit(
                folder, token, tables, error)
        except RuntimeError:
            pass

    threading.Thread(target=_run, daemon=True,
                     name='tree-tables').start()


def on_tables_ready(tree, folder, token, tables, error):
    """Main-thread continuation for a completed table-list load."""
    try:
        attached = getattr(folder, 'is_attached', None)
        if (attached is not None and not attached()) or \
                folder.data(0, Qt.UserRole + 2) != token:
            return
        from .object_tree import NODE_TABLES_RETRY, TABLE_RENDER_LIMIT
        if error:
            folder.setText(
                0, i18n.t('tree.tables_error').format(error=error))
            folder.setData(0, Qt.UserRole + 2, None)
            retry = ObjectTreeItem(folder)
            retry.setText(0, i18n.t('tree.tables_retry'))
            retry.setData(0, Qt.UserRole,
                          (NODE_TABLES_RETRY, 'tables_retry'))
            retry.setData(0, Qt.UserRole + 1,
                          folder.data(0, Qt.UserRole + 1))
            return
        folder.setText(
            0, i18n.t('tree.tables_count').format(count=len(tables)))
        if not tables:
            ObjectTreeItem(folder).setText(0, i18n.t('tree.no_tables'))
            folder.setData(0, Qt.UserRole + 2, None)
            _after_tables(tree, folder)
            return
        meta = folder.data(0, Qt.UserRole + 1) or {}
        batch = {
            'folder': folder, 'token': token,
            'conn_name': meta.get('conn') or '',
            'db_name': meta.get('db') or '',
            'tables': list(tables), 'index': 0,
            'limit': min(TABLE_RENDER_LIMIT, len(tables)),
        }
        batches = getattr(tree, '_table_batches', None)
        if batches is None:
            batches = {}
            tree._table_batches = batches
        batches[token] = batch
        _add_batch(tree, token)
    except RuntimeError:
        pass


def _add_batch(tree, token):
    batches = getattr(tree, '_table_batches', None) or {}
    batch = batches.get(token)
    if batch is None:
        return
    folder = batch['folder']
    try:
        attached = getattr(folder, 'is_attached', None)
        if (attached is not None and not attached()) or \
                folder.data(0, Qt.UserRole + 2) != token:
            batches.pop(token, None)
            return
    except RuntimeError:
        batches.pop(token, None)
        return
    start = batch['index']
    limit = batch['limit']
    stop = min(start + TABLE_BATCH_SIZE, limit)
    tables = batch['tables']
    tree._add_table_nodes(folder, batch['conn_name'],
                          batch['db_name'], tables[start:stop])
    tree._table_count += max(0, stop - start)
    batch['index'] = stop
    if stop < limit:
        QTimer.singleShot(0, lambda t=token: _add_batch(tree, t))
        return
    batches.pop(token, None)
    if len(tables) > limit:
        note = ObjectTreeItem(folder)
        note.setText(
            0, i18n.t('tree.limit_note').format(
                limit=limit, total=len(tables)))
        note.setForeground(0, QColor('#d7ba7d'))
    folder.setData(0, Qt.UserRole + 2, None)
    _after_tables(tree, folder)


def _after_tables(tree, folder):
    if getattr(tree, '_filter_text', ''):
        tree._filter_timer.stop()
        tree._apply_filter_now()
    from .object_tree_state import resume_view_state
    resume_view_state(tree)
