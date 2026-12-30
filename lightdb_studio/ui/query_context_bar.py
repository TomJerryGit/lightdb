"""Query workspace context bar (v4.5.0): connection/database/environment + run group."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLayout, QPushButton, QSizePolicy,
    QWidget,
)

from ..utils.i18n import i18n


class QueryContextBar(QWidget):
    connection_changed = Signal(str)
    database_changed = Signal(str)
    environment_changed = Signal(str)
    action_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('queryContextBar')
        self.setAccessibleName(i18n.t('context.bar_name'))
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
            lambda _i: self._emit_combo(
                self.db_combo, self.database_changed))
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
                    current_environment):
        conn_items = [(name, name) for name in connections]
        if not conn_items:
            conn_items = [(i18n.t('context.no_connection'), '')]
        self._fill(self.conn_combo, conn_items, current_connection)
        self.conn_combo.setEnabled(bool(connections))
        self._fill(self.db_combo, databases, current_database)
        self.db_combo.setEnabled(
            bool(databases) and self.db_combo.count() > 0)
        self._fill(self.env_combo, environments, current_environment)
        self.env_combo.setEnabled(bool(environments))

    def set_action_states(self, states):
        for key, button in self.buttons.items():
            button.setEnabled(bool(states.get(key, False)))
