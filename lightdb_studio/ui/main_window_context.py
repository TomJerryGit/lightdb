"""Query workspace context bar integration (v4.5.0).

v4.6.0: the database list is no longer fetched on the GUI thread for real
connections.  A daemon worker opens an independent DBConnection, reads the
databases, and delivers the result through a queued QObject signal stored on
the window.  A per-(name, host, port) cache makes returning to a connection
instant; a generation token discards results that belong to an old request.
"""
import copy
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..db.connection import DBConnection
from ..utils.i18n import i18n
from .query_context_bar import (
    DATABASE_STATE_ERROR, DATABASE_STATE_LOADING, DATABASE_STATE_READY,
    QueryContextBar,
)


def _worker_connection(source):
    """Use an independent session for real connections; reuse test doubles.

    Mirrors ``object_tree_search._worker_connection``.  Called only from the
    database-list worker thread; the returned session must be closed there
    when ``owned`` is true.
    """
    if isinstance(source, DBConnection):
        work = DBConnection(copy.copy(source.config))
        work.connect()
        return work, True
    return source, False


class _ContextDbLoadSignals(QObject):
    """Main-thread delivery point for background database-list workers."""

    databases_ready = Signal(int, object, object, str)
    # token, cache_key, databases, error


def _run_context_db_load(signals, token, cache_key, conn):
    """Worker-thread body.  It never touches widgets, only a QObject signal."""
    work = None
    owned = False
    databases = []
    error = ''
    try:
        work, owned = _worker_connection(conn)
        databases = [str(db) for db in (work.get_databases() or [])]
    except Exception as exc:                      # noqa: BLE001
        error = str(exc) or exc.__class__.__name__
    finally:
        if owned and work is not None:
            try:
                work.close()
            except Exception:
                pass
    try:
        signals.databases_ready.emit(token, cache_key, databases, error)
    except RuntimeError:
        # The window (and its signal QObject) was already destroyed.
        pass


class MainWindowContextMixin:
    def _install_context_bar(self):
        old_signals = getattr(self, '_context_db_signals', None)
        if old_signals is not None:
            try:
                old_signals.databases_ready.disconnect()
            except Exception:
                pass
            try:
                old_signals.deleteLater()
            except Exception:
                pass
        self.context_bar = QueryContextBar(self)
        self.context_bar.connection_changed.connect(
            self._on_context_connection)
        self.context_bar.database_changed.connect(self._on_context_database)
        self.context_bar.environment_changed.connect(
            self._on_context_environment)
        self.context_bar.action_requested.connect(self._on_context_action)
        wrap = QWidget(self)
        wrap.setObjectName('contextWorkspace')
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.context_bar)
        layout.addWidget(self.workspace, 1)
        self._context_wrap = wrap

        # v4.5.0 compatibility mirrors for the currently displayed connection.
        self._context_db_cache_key = None
        self._context_db_cache = []
        # v4.6.0 state: persistent per-connection cache, one in-flight request,
        # one latched failure.  The token is a generation; only the request
        # matching both pending token and key may update the bar.
        self._context_db_store = {}
        self._context_db_seq = 0
        self._context_db_pending_token = None
        self._context_db_pending_key = None
        self._context_db_pending_latch = None
        self._context_db_failed_key = None
        self._context_db_failed_latch = None
        self._context_db_failed_item = None
        self._context_db_signals = _ContextDbLoadSignals(self)
        self._context_db_signals.databases_ready.connect(
            self._on_context_databases_ready,
            Qt.ConnectionType.QueuedConnection)

        self.setCentralWidget(wrap)
        try:
            self.workspace.currentChanged.connect(
                lambda _i: self._refresh_context_bar())
            self.object_tree.tree.currentItemChanged.connect(
                lambda *_a: self._refresh_context_bar())
            self.object_tree.database_switched.connect(
                lambda _db: self._refresh_context_bar())
        except Exception:
            pass
        self._refresh_context_bar()

    def _bind_context_editor(self, editor):
        if editor is None:
            return
        try:
            editor.textChanged.connect(self._update_context_actions)
            editor.selectionChanged.connect(self._update_context_actions)
        except Exception:
            pass

    # ---------- v4.6.0: background database-list loading ----------

    def _ensure_context_db_state(self):
        """Create missing fields; tolerates mixin use outside _install."""
        if not hasattr(self, '_context_db_cache_key'):
            self._context_db_cache_key = None
        if not hasattr(self, '_context_db_cache'):
            self._context_db_cache = []
        if not hasattr(self, '_context_db_store'):
            self._context_db_store = {}
        if not hasattr(self, '_context_db_seq'):
            self._context_db_seq = 0
        if not hasattr(self, '_context_db_pending_token'):
            self._context_db_pending_token = None
        if not hasattr(self, '_context_db_pending_key'):
            self._context_db_pending_key = None
        if not hasattr(self, '_context_db_pending_latch'):
            self._context_db_pending_latch = None
        if not hasattr(self, '_context_db_failed_key'):
            self._context_db_failed_key = None
        if not hasattr(self, '_context_db_failed_latch'):
            self._context_db_failed_latch = None
        if not hasattr(self, '_context_db_failed_item'):
            self._context_db_failed_item = None
        if getattr(self, '_context_db_signals', None) is None:
            signals = _ContextDbLoadSignals(
                self if isinstance(self, QObject) else None)
            signals.databases_ready.connect(
                self._on_context_databases_ready,
                Qt.ConnectionType.QueuedConnection)
            self._context_db_signals = signals

    @staticmethod
    def _context_db_latch(conn):
        """Identify a connection attempt: the object plus its live session.

        A replacement connection object, or an in-place reconnect that opens a
        new session, changes the latch so a latched failure is retried instead
        of sticking forever for the same cache key.
        """
        try:
            session = getattr(conn, 'conn', None)
        except Exception:
            session = None
        return (conn, session)

    def _context_db_failure_matches(self, conn, cache_key):
        latch = getattr(self, '_context_db_failed_latch', None)
        if getattr(self, '_context_db_failed_key', None) != cache_key or \
                latch is None:
            return False
        try:
            current = self._context_db_latch(conn)
        except Exception:
            return False
        return latch[0] is current[0] and latch[1] is current[1]

    def _context_current_tree_item(self):
        """Current object-tree item, or None when unavailable."""
        tree = getattr(getattr(self, 'object_tree', None), 'tree', None)
        if tree is None:
            return None
        try:
            return tree.currentItem()
        except Exception:
            return None

    @staticmethod
    def _context_db_supports_async(conn):
        """Real sessions never call get_databases() on the GUI thread.

        Plain test doubles keep the historical synchronous read (existing
        tests assert database items right after _refresh_context_bar) unless
        they opt in with ``supports_async_metadata = True``.
        """
        return isinstance(conn, DBConnection) or bool(
            getattr(conn, 'supports_async_metadata', False))

    def _invalidate_context_db_request(self):
        self._ensure_context_db_state()
        if self._context_db_pending_token is not None:
            # Bump the generation so a late result can never match a future
            # request token.
            self._context_db_seq += 1
        self._context_db_pending_token = None
        self._context_db_pending_key = None
        self._context_db_pending_latch = None

    def _start_context_db_load(self, conn, cache_key):
        self._ensure_context_db_state()
        self._context_db_seq += 1
        token = self._context_db_seq
        self._context_db_pending_token = token
        self._context_db_pending_key = cache_key
        self._context_db_pending_latch = self._context_db_latch(conn)
        self._context_db_failed_key = None
        self._context_db_failed_latch = None
        self._context_db_failed_item = None
        signals = self._context_db_signals

        def _run():
            _run_context_db_load(signals, token, cache_key, conn)

        try:
            threading.Thread(target=_run, daemon=True,
                             name='context-db-load').start()
        except Exception:                         # noqa: BLE001
            # Never let a thread-start failure break the GUI refresh; report
            # it as a latched load failure so the bar shows the error state.
            self._context_db_pending_token = None
            self._context_db_pending_key = None
            self._context_db_pending_latch = None
            self._context_db_failed_key = cache_key
            self._context_db_failed_latch = self._context_db_latch(conn)
            self._context_db_failed_item = self._context_current_tree_item()
            self._context_db_cache_key = cache_key
            self._context_db_cache = []
            return False
        return True

    def _on_context_databases_ready(self, token, cache_key, databases, error):
        """Main-thread continuation for a completed database-list worker."""
        try:
            self._ensure_context_db_state()
            if token != self._context_db_pending_token or \
                    cache_key != self._context_db_pending_key:
                # Stale (connection switched, disconnected, or superseded).
                return
            pending_latch = self._context_db_pending_latch
            self._context_db_pending_token = None
            self._context_db_pending_key = None
            self._context_db_pending_latch = None
            if error:
                self._context_db_failed_key = cache_key
                self._context_db_failed_latch = pending_latch
                self._context_db_failed_item = None
                self._context_db_cache_key = cache_key
                self._context_db_cache = []
            else:
                values = [str(db) for db in (databases or [])]
                self._context_db_store[cache_key] = values
                self._context_db_cache_key = cache_key
                self._context_db_cache = list(values)
                self._context_db_failed_key = None
                self._context_db_failed_latch = None
                self._context_db_failed_item = None
        except Exception:                         # noqa: BLE001
            return
        if getattr(self, 'context_bar', None) is None:
            return
        try:
            self._refresh_context_bar()
        except RuntimeError:
            # Widgets were destroyed while the worker was running.
            pass

    # ---------- v4.5.0 context bar behaviour ----------

    def _refresh_context_bar(self):
        bar = getattr(self, 'context_bar', None)
        if bar is None:
            return
        self._ensure_context_db_state()
        conn = self._get_current_conn()
        connected = bool(conn is not None and self._conn_ui_connected(conn))
        info = getattr(conn, 'config', None) if conn is not None else None
        conn_name = str(getattr(info, 'name', '') or '') if info else ''
        active_db = str(getattr(info, 'database', '') or '') if connected else ''
        names = list(getattr(self.object_tree, 'connections', {}) or {})
        db_items = []
        db_state = DATABASE_STATE_READY
        if connected:
            key = (conn_name, str(getattr(info, 'host', '') or ''),
                   getattr(info, 'port', ''),
                   str(getattr(info, 'database', '') or ''))
            cache_key = key[:3]
            # A request started for another connection becomes stale as soon
            # as the current connection changes.
            if (self._context_db_pending_token is not None and
                    self._context_db_pending_key != cache_key):
                self._invalidate_context_db_request()
            failed = self._context_db_failure_matches(conn, cache_key)
            if failed:
                item = self._context_current_tree_item()
                if (self._context_db_failed_item is not None and
                        item is not self._context_db_failed_item):
                    # The tree was rebuilt or the selection moved since the
                    # failure (e.g. "refresh connection"): retry below.
                    failed = False
            if not failed:
                # Key or connection identity changed: allow a retry.
                self._context_db_failed_key = None
                self._context_db_failed_latch = None
                self._context_db_failed_item = None
            cached = self._context_db_store.get(cache_key)
            if cached is not None:
                self._context_db_cache_key = cache_key
                self._context_db_cache = list(cached)
                if not active_db:
                    db_items.append((i18n.t('context.select_database'), ''))
                for db in cached:
                    db_items.append((str(db), str(db)))
                if active_db and active_db not in cached:
                    db_items.insert(0, (active_db, active_db))
                db_state = DATABASE_STATE_READY
            elif (self._context_db_pending_token is not None and
                  self._context_db_pending_key == cache_key):
                self._context_db_cache_key = None
                self._context_db_cache = []
                db_state = DATABASE_STATE_LOADING
            elif failed:
                if self._context_db_failed_item is None:
                    self._context_db_failed_item = \
                        self._context_current_tree_item()
                self._context_db_cache_key = cache_key
                self._context_db_cache = []
                db_state = DATABASE_STATE_ERROR
            elif self._context_db_supports_async(conn):
                self._context_db_cache_key = None
                self._context_db_cache = []
                if self._start_context_db_load(conn, cache_key):
                    db_state = DATABASE_STATE_LOADING
                else:
                    db_state = DATABASE_STATE_ERROR
            else:
                # Synchronous compatibility path for plain test doubles.
                try:
                    loaded = [str(db) for db in (conn.get_databases() or [])]
                except Exception:                 # noqa: BLE001
                    self._context_db_failed_key = cache_key
                    self._context_db_failed_latch = self._context_db_latch(conn)
                    self._context_db_failed_item = \
                        self._context_current_tree_item()
                    self._context_db_cache_key = cache_key
                    self._context_db_cache = []
                    db_state = DATABASE_STATE_ERROR
                else:
                    self._context_db_store[cache_key] = loaded
                    self._context_db_cache_key = cache_key
                    self._context_db_cache = list(loaded)
                    self._context_db_failed_key = None
                    self._context_db_failed_latch = None
                    self._context_db_failed_item = None
                    if not active_db:
                        db_items.append((i18n.t('context.select_database'), ''))
                    for db in loaded:
                        db_items.append((str(db), str(db)))
                    if active_db and active_db not in loaded:
                        db_items.insert(0, (active_db, active_db))
                    db_state = DATABASE_STATE_READY
        else:
            # Unavailable connection: an in-flight result can no longer apply,
            # and a latched failure is cleared so a later reconnect retries.
            self._invalidate_context_db_request()
            self._context_db_failed_key = None
            self._context_db_failed_latch = None
            self._context_db_failed_item = None
            db_items = [(i18n.t('context.no_database'), '')]
            db_state = DATABASE_STATE_READY
        env = self.env_mgr.get_current() if getattr(self, 'env_mgr', None) else None
        envs = list(getattr(self.env_mgr, 'environments', []) or []) \
            if getattr(self, 'env_mgr', None) else []
        env_items = [(f'{e.icon} {e.label}', e.name) for e in envs]
        if not env_items:
            env_items = [(i18n.t('env.none'), '')]
        bar.set_context(
            names, conn_name, db_items, active_db,
            env_items, getattr(env, 'name', '') if env is not None else '',
            database_state=db_state)
        self._update_context_actions()
        try:
            bar.setVisible(self.workspace.currentWidget() is self.tabs)
        except Exception:
            pass

    def _update_context_actions(self):
        bar = getattr(self, 'context_bar', None)
        if bar is None:
            return
        conn = self._get_current_conn()
        connected = bool(conn is not None and self._conn_ui_connected(conn))
        editor, _result = self._current_widgets()
        text = editor.toPlainText().strip() if editor is not None else ''
        selected = False
        if editor is not None:
            try:
                selected = bool(editor.textCursor().hasSelection())
            except Exception:
                pass
        busy = bool(getattr(self, '_query_busy', False))
        bar.set_action_states({
            'run': connected and bool(text) and not busy,
            'selection': connected and selected and not busy,
            'statement': connected and bool(text) and not busy,
            'explain': connected and bool(text) and not busy,
            'cancel': busy,
            'format': bool(text) and not busy,
        })

    def _on_context_action(self, key):
        if key == 'run':
            self._exec_current()
        elif key == 'selection':
            self._exec_selection()
        elif key == 'statement':
            self._exec_statement()
        elif key == 'explain':
            self._exec_explain()
        elif key == 'cancel':
            self.cancel_running_query()
        elif key == 'format':
            self._format_sql()
        self._update_context_actions()

    def _on_context_connection(self, name):
        if not name:
            return
        try:
            self.object_tree.select_connection(name)
        except Exception:
            pass
        self._refresh_connection_status()
        self._refresh_context_bar()

    def _on_context_database(self, db):
        if not db:
            return
        conn = self._get_current_conn()
        if conn is None:
            return
        switched = False
        try:
            if hasattr(self.object_tree, 'switch_database'):
                switched = bool(self.object_tree.switch_database(db))
            else:
                conn.switch_database(db)
                self.object_tree.clear_table_cache()
                self.object_tree.database_switched.emit(str(db))
                switched = True
        except Exception:
            switched = False
        if switched:
            self._refresh_connection_status()
        self._refresh_context_bar()

    def _on_context_environment(self, name):
        if not name:
            return
        try:
            self.env_mgr.set_current(name)
            self._on_env_changed(self.env_mgr.get_current())
        except Exception:
            pass
        self._refresh_context_bar()
