"""Studio start workspace: recent connections/queries and quick actions.

This widget is shown instead of the tab area on an unconnected first screen.
It only emits intent signals; MainWindow owns all connection/query behavior.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..utils.i18n import i18n


class WorkspaceHome(QWidget):
    new_connection_requested = Signal()
    new_query_requested = Signal()
    browse_tables_requested = Signal()
    connection_requested = Signal(str)
    query_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('workspaceHome')
        self._connections = []
        self._queries = []
        self._conn_buttons = []
        self._query_buttons = []
        self._build_ui()
        self.retranslate()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(48, 32, 48, 32)
        outer.setSpacing(16)

        self.title = QLabel()
        self.title.setObjectName('workspaceHomeTitle')
        self.subtitle = QLabel()
        self.subtitle.setObjectName('workspaceHomeSubtitle')
        self.subtitle.setWordWrap(True)
        outer.addWidget(self.title)
        outer.addWidget(self.subtitle)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.new_connection_btn = QPushButton()
        self.new_connection_btn.setObjectName('workspaceHomePrimary')
        self.new_connection_btn.setMinimumHeight(38)
        self.new_connection_btn.clicked.connect(
            self.new_connection_requested.emit)
        self.new_query_btn = QPushButton()
        self.new_query_btn.setObjectName('workspaceHomeAction')
        self.new_query_btn.setMinimumHeight(38)
        self.new_query_btn.clicked.connect(self.new_query_requested.emit)
        self.browse_tables_btn = QPushButton()
        self.browse_tables_btn.setObjectName('workspaceHomeAction')
        self.browse_tables_btn.setMinimumHeight(38)
        self.browse_tables_btn.clicked.connect(
            self.browse_tables_requested.emit)
        for button in (self.new_connection_btn, self.new_query_btn,
                       self.browse_tables_btn):
            actions.addWidget(button)
        actions.addStretch(1)
        outer.addLayout(actions)
        self.setTabOrder(self.new_connection_btn, self.new_query_btn)
        self.setTabOrder(self.new_query_btn, self.browse_tables_btn)

        columns = QHBoxLayout()
        columns.setSpacing(18)
        conn_card, self.conn_title, self.conn_body = self._make_card()
        query_card, self.query_title, self.query_body = self._make_card()
        columns.addWidget(conn_card, 1)
        columns.addWidget(query_card, 1)
        outer.addLayout(columns)
        outer.addStretch(1)

    @staticmethod
    def _make_card():
        card = QFrame()
        card.setObjectName('workspaceHomeCard')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)
        title = QLabel()
        title.setObjectName('workspaceHomeSection')
        body = QVBoxLayout()
        body.setSpacing(2)
        layout.addWidget(title)
        layout.addLayout(body)
        layout.addStretch(1)
        return card, title, body

    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            child = item.layout()
            if child is not None:
                WorkspaceHome._clear_layout(child)

    def set_data(self, connections, queries):
        self._connections = list(connections or [])
        self._queries = list(queries or [])
        self._render_connections()
        self._render_queries()

    def _render_connections(self):
        self._clear_layout(self.conn_body)
        self._conn_buttons = []
        if not self._connections:
            empty = QLabel(i18n.t('home.no_connections'))
            empty.setObjectName('workspaceHomeEmpty')
            empty.setWordWrap(True)
            self.conn_body.addWidget(empty)
            self._apply_tab_order()
            return
        for item in self._connections[:5]:
            name = str(item.get('name') or '')
            host = str(item.get('host') or '')
            port = item.get('port') or ''
            database = str(item.get('database') or '')
            detail = f'{host}:{port}' if host else ''
            if database:
                detail = f'{detail} / {database}' if detail else database
            button = QPushButton(
                f'{name}' if not detail else f'{name}   ·   {detail}')
            button.setProperty('homeRecent', True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(i18n.t('home.connect_tooltip').format(
                name=name, detail=detail))
            button.setAccessibleName(button.text())
            button.clicked.connect(
                lambda _checked=False, n=name:
                self.connection_requested.emit(n))
            self.conn_body.addWidget(button)
            self._conn_buttons.append(button)
        self._apply_tab_order()

    def _render_queries(self):
        self._clear_layout(self.query_body)
        self._query_buttons = []
        if not self._queries:
            empty = QLabel(i18n.t('home.no_queries'))
            empty.setObjectName('workspaceHomeEmpty')
            empty.setWordWrap(True)
            self.query_body.addWidget(empty)
            self._apply_tab_order()
            return
        for item in self._queries[:5]:
            sql = str(item.get('sql') or '')
            text = ' '.join(sql.split())
            if len(text) > 88:
                text = text[:85] + '...'
            button = QPushButton(text or i18n.t('home.untitled_query'))
            button.setProperty('homeRecent', True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(sql)
            button.setAccessibleName(button.text())
            button.clicked.connect(
                lambda _checked=False, value=sql:
                self.query_requested.emit(value))
            self.query_body.addWidget(button)
            self._query_buttons.append(button)
        self._apply_tab_order()

    def _apply_tab_order(self):
        """Include dynamically-created recent rows in the keyboard loop."""
        chain = ([self.new_connection_btn, self.new_query_btn,
                  self.browse_tables_btn]
                 + self._conn_buttons + self._query_buttons)
        owner = self.window()
        set_order = getattr(owner, 'setTabOrder', self.setTabOrder)
        for first, second in zip(chain, chain[1:]):
            set_order(first, second)

    def retranslate(self):
        self.title.setText(i18n.t('home.title'))
        self.subtitle.setText(i18n.t('home.subtitle'))
        self.new_connection_btn.setText(i18n.t('action.new_connection'))
        self.new_query_btn.setText(i18n.t('action.new_query'))
        self.browse_tables_btn.setText(i18n.t('home.browse_tables'))
        self.conn_title.setText(i18n.t('home.recent_connections'))
        self.query_title.setText(i18n.t('home.recent_queries'))
        self.new_connection_btn.setAccessibleName(
            i18n.t('action.new_connection'))
        self.new_query_btn.setAccessibleName(i18n.t('action.new_query'))
        self.browse_tables_btn.setAccessibleName(
            i18n.t('home.browse_tables'))
        self.setAccessibleName(i18n.t('home.a11y'))
        self._render_connections()
        self._render_queries()
