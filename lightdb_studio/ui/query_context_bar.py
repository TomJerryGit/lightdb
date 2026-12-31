"""Query workspace context bar (v4.5.0): connection/database/environment + run group.

v4.6.0: database lists are fetched in the background, so the database combo
can temporarily show a loading placeholder or a load-failure message.  Both
are display-only states and never emit ``database_changed``.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLayout, QPushButton, QSizePolicy,
    QWidget,
)

from ..utils.i18n import i18n

# Non-empty data values for transient placeholder entries.  They keep the
# placeholder distinguishable from the '' data used for "no database", so a
# placeholder can never be mistaken for a real selection.
LOADING_DATABASE_SENTINEL = '__lightdb_context_loading__'
ERROR_DATABASE_SENTINEL = '__lightdb_context_load_error__'
DATABASE_STATE_READY = 'ready'
DATABASE_STATE_LOADING = 'loading'
DATABASE_STATE_ERROR = 'error'
_DATABASE_STATES = (
    DATABASE_STATE_READY, DATABASE_STATE_LOADING, DATABASE_STATE_ERROR)


class QueryContextBar(QWidget):
    connection_changed = Signal(str)
    database_changed = Signal(str)
    environment_changed = Signal(str)
    action_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('queryContextBar')
        self.setAccessibleName(i18n.t('context.bar_name'))
        # Last real database items supplied through set_context(); used to
        # restore the combo when leaving the loading/error placeholder.
        self._database_items = []
        self._database_selected = ''
        self._database_state = DATABASE_STATE_READY
        # Never let the bar's minimum width squeeze the object-browser dock.
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(0)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)

        self.conn_combo = self._combo('contextConnection')
        self.db_combo = self._combo('contextDatabase')
        self.env_combo = self._combo('contextEnvironment')
        for label_key, combo in (
                ('context.connection', self.conn_combo),
                ('context.database', self.db_combo),
                ('context.environment', self.env_combo)):
            label = QLabel(i18n.t(label_key))
            label.setBuddy(combo)
            layout.addWidget(label)
            layout.addWidget(combo)
        layout.addStretch(1)

        self.buttons = {}
        for key, label_key in (
                ('run', 'action.execute'),
                ('selection', 'action.execute_selection'),
                ('statement', 'action.execute_statement'),
                ('explain', 'action.explain'),
                ('cancel', 'action.cancel_query'),
                ('format', 'action.format_sql')):
            button = QPushButton(i18n.t(label_key))
            button.setObjectName('contextButton')
            button.setProperty('contextAction', key)
            button.setToolTip(i18n.t(label_key))
            button.setAccessibleName(i18n.t(label_key))
            button.clicked.connect(
                lambda _checked=False, k=key:
                self.action_requested.emit(k))
            layout.addWidget(button)
            self.buttons[key] = button

        self.conn_combo.currentIndexChanged.connect(
            lambda _i: self._emit_combo(
                self.conn_combo, self.connection_changed))
        self.db_combo.currentIndexChanged.connect(
            lambda _i: self._emit_database())
        self.env_combo.currentIndexChanged.connect(
            lambda _i: self._emit_combo(
                self.env_combo, self.environment_changed))

    @staticmethod
    def _combo(name):
        combo = QComboBox()
        combo.setObjectName(name)
        combo.setMinimumWidth(80)
        return combo

    @staticmethod
    def _emit_combo(combo, signal):
        data = combo.currentData()
        if data is not None and str(data):
            signal.emit(str(data))

    def _emit_database(self):
        """Emit only for real user-visible database selections."""
        data = self.db_combo.currentData()
        if data is None:
            return
        value = str(data)
        if not value or value in (LOADING_DATABASE_SENTINEL,
                                  ERROR_DATABASE_SENTINEL):
            # Loading/error placeholders are never a database selection.
            return
        self.database_changed.emit(value)

    @staticmethod
    def _fill(combo, items, selected=''):
        combo.blockSignals(True)
        combo.clear()
        index = 0
        for pos, (label, data) in enumerate(items):
            combo.addItem(str(label), str(data))
            if str(data) == str(selected):
                index = pos
        if items:
            combo.setCurrentIndex(index)
        combo.blockSignals(False)

    def set_context(self, connections, current_connection,
                    databases, current_database, environments,
                    current_environment, database_state=None):
        """Populate the bar.

        The first six positional arguments are unchanged from v4.5.0.
        ``database_state`` is optional (v4.6.0): ``'loading'`` and ``'error'``
        replace the database items with a disabled placeholder, anything else
        populates the items normally.  Populating never emits
        ``database_changed``.
        """
        conn_items = [(name, name) for name in connections]
        if not conn_items:
            conn_items = [(i18n.t('context.no_connection'), '')]
        self._fill(self.conn_combo, conn_items, current_connection)
        self.conn_combo.setEnabled(bool(connections))
        self._database_items = [(str(label), str(data))
                                for label, data in (databases or [])]
        self._database_selected = str(current_database or '')
        self._apply_database_state(
            database_state if database_state in _DATABASE_STATES
            else DATABASE_STATE_READY)
        self._fill(self.env_combo, environments, current_environment)
        self.env_combo.setEnabled(bool(environments))

    def set_database_status(self, state):
        """Show the database loading/error/ready state (v4.6.0).

        ``'loading'`` shows the loading placeholder with an explanatory
        tooltip; ``'error'`` shows the failure placeholder with a retry
        tooltip; ``'ready'`` restores the items from the last ``set_context``.
        The combo is disabled while loading or failed, and no transition ever
        emits ``database_changed``.
        """
        if state not in _DATABASE_STATES:
            state = DATABASE_STATE_READY
        self._apply_database_state(state)

    def _apply_database_state(self, state):
        if state == DATABASE_STATE_LOADING:
            self._database_state = state
            self._fill(self.db_combo, [(
                i18n.t('context.loading_databases'),
                LOADING_DATABASE_SENTINEL)])
            self.db_combo.setEnabled(False)
            self.db_combo.setToolTip(i18n.t('context.db_loading_tip'))
            return
        if state == DATABASE_STATE_ERROR:
            self._database_state = state
            self._fill(self.db_combo, [(
                i18n.t('context.db_load_failed'),
                ERROR_DATABASE_SENTINEL)])
            self.db_combo.setEnabled(False)
            self.db_combo.setToolTip(i18n.t('context.db_load_failed_tip'))
            return
        self._database_state = DATABASE_STATE_READY
        self._fill(self.db_combo, self._database_items,
                   self._database_selected)
        self.db_combo.setEnabled(
            bool(self._database_items) and self.db_combo.count() > 0)
        self.db_combo.setToolTip('')

    def set_action_states(self, states):
        for key, button in self.buttons.items():
            button.setEnabled(bool(states.get(key, False)))
