"""查询历史面板"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QLineEdit,
    QHBoxLayout, QPushButton, QMenu, QMessageBox, QApplication,
    QCheckBox, QComboBox,
)
from PySide6.QtCore import Qt, Signal
from datetime import datetime

from ..utils.i18n import i18n


class QueryHistoryPanel(QWidget):

    sql_selected = Signal(str)
    sql_execute_requested = Signal(str)

    def __init__(self, history, parent=None):
        super().__init__(parent)
        self.history = history
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            i18n.t('history.search_placeholder'))
        self.search_edit.textChanged.connect(self._on_search)
        row.addWidget(self.search_edit)

        self.fail_only = QCheckBox(i18n.t('history.fail_only'))
        self.fail_only.setToolTip(i18n.t('history.fail_only_tip'))
        self.fail_only.toggled.connect(self._on_search)
        row.addWidget(self.fail_only)

        self.conn_combo = QComboBox()
        self.conn_combo.setToolTip(i18n.t('history.conn_filter_tip'))
        self.conn_combo.currentIndexChanged.connect(self._on_search)
        row.addWidget(self.conn_combo)

        clear_btn = QPushButton(i18n.t('history.clear'))
        clear_btn.setMaximumWidth(60)
        clear_btn.clicked.connect(self._clear)
        row.addWidget(clear_btn)
        layout.addLayout(row)

        self.list_widget = QListWidget()
        self.list_widget.setToolTip(i18n.t('history.tooltip'))
        self.list_widget.itemDoubleClicked.connect(self._on_double_click)
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_menu)
        layout.addWidget(self.list_widget)

    def refresh(self):
        self._populate_conn_filter()
        self._on_search()

    def _populate_conn_filter(self):
        current = self.conn_combo.currentData()
        conns = sorted({
            str(entry.get('conn'))
            for entry in self.history.recent(500)
            if entry.get('conn')
        })
        self.conn_combo.blockSignals(True)
        self.conn_combo.clear()
        self.conn_combo.addItem(i18n.t('history.all_connections'), '')
        for conn in conns:
            self.conn_combo.addItem(conn, conn)
        index = self.conn_combo.findData(current) if current else 0
        self.conn_combo.setCurrentIndex(index if index >= 0 else 0)
        self.conn_combo.blockSignals(False)

    def _add_entry(self, entry):
        ts = datetime.fromtimestamp(entry['ts']).strftime('%m-%d %H:%M:%S')
        sql = entry['sql'].replace('\n', ' ')
        if len(sql) > 70:
            sql = sql[:70] + '...'
        prefix = "✓" if entry.get('success') else "✗"
        text = f"[{ts}] {prefix} {sql}"
        item = QListWidgetItem(text)
        item.setData(Qt.UserRole, entry['sql'])
        item.setToolTip(entry['sql'])
        if not entry.get('success'):
            item.setForeground(Qt.red)
        self.list_widget.addItem(item)

    def _on_search(self, _text=None):
        text = self.search_edit.text()
        results = (self.history.search(text) if text
                   else self.history.recent(200))
        entries = list(results)[-200:][::-1]
        if self.fail_only.isChecked():
            entries = [e for e in entries if not e.get('success')]
        connection = self.conn_combo.currentData() if hasattr(
            self, 'conn_combo') else ''
        if connection:
            entries = [e for e in entries if e.get('conn') == connection]
        self.list_widget.clear()
        for entry in entries:
            self._add_entry(entry)

    def _on_double_click(self, item):
        sql = item.data(Qt.UserRole)
        if sql:
            self.sql_execute_requested.emit(sql)

    def _show_menu(self, pos):
        item = self.list_widget.itemAt(pos)
        if not item:
            return
        sql = item.data(Qt.UserRole)
        menu = QMenu(self)
        act_exec = menu.addAction("执行 SQL")
        act_insert = menu.addAction("插入到编辑器")
        act_fav = menu.addAction("收藏")
        act_copy = menu.addAction("复制")
        action = menu.exec(self.list_widget.mapToGlobal(pos))

        if action == act_exec:
            self.sql_execute_requested.emit(sql)
        elif action == act_insert:
            self.sql_selected.emit(sql)
        elif action == act_fav:
            self.history.add_favorite(sql)
            QMessageBox.information(self, i18n.t('msg.favorite_title'), i18n.t('msg.favorite_added'))
        elif action == act_copy:
            QApplication.clipboard().setText(sql)

    def _clear(self):
        ret = QMessageBox.question(
            self, i18n.t('sched.msg.confirm'),
            i18n.t('history.clear_confirm'))
        if ret == QMessageBox.Yes:
            self.history.clear()
            self.refresh()