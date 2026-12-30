"""Query workspace context bar integration (v4.5.0)."""
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..utils.i18n import i18n
from .query_context_bar import QueryContextBar


class MainWindowContextMixin:
    def _install_context_bar(self):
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
        self._context_db_cache_key = None
        self._context_db_cache = []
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

    def _refresh_context_bar(self):
        bar = getattr(self, 'context_bar', None)
        if bar is None:
            return
        conn = self._get_current_conn()
        connected = bool(conn is not None and self._conn_ui_connected(conn))
        info = getattr(conn, 'config', None) if conn is not None else None
        conn_name = str(getattr(info, 'name', '') or '') if info else ''
        active_db = str(getattr(info, 'database', '') or '') if connected else ''
        names = list(getattr(self.object_tree, 'connections', {}) or {})
        db_items = []
        if connected:
            key = (conn_name, str(getattr(info, 'host', '') or ''),
                   getattr(info, 'port', ''), str(getattr(info, 'database', '') or ''))
            cache_key = key[:3]
            if cache_key != getattr(self, '_context_db_cache_key', None):
                try:
                    self._context_db_cache = list(conn.get_databases() or [])
                except Exception:
                    self._context_db_cache = []
                self._context_db_cache_key = cache_key
            if not active_db:
                db_items.append((i18n.t('context.select_database'), ''))
            for db in self._context_db_cache:
                db_items.append((str(db), str(db)))
            if active_db and active_db not in self._context_db_cache:
                db_items.insert(0, (active_db, active_db))
        else:
            db_items = [(i18n.t('context.no_database'), '')]
        env = self.env_mgr.get_current() if getattr(self, 'env_mgr', None) else None
        envs = list(getattr(self.env_mgr, 'environments', []) or []) \
            if getattr(self, 'env_mgr', None) else []
        env_items = [(f'{e.icon} {e.label}', e.name) for e in envs]
        if not env_items:
            env_items = [(i18n.t('env.none'), '')]
        bar.set_context(
            names, conn_name, db_items, active_db,
            env_items, getattr(env, 'name', '') if env is not None else '')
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
