"""Navicat 式「表」列表页（2026-12-03）。

在主编辑区显示当前库的表清单（表名/行数/引擎/备注），双击打开数据编辑器。
只读查询失败时降级为 ``conn.get_tables()`` + 逐表 COUNT，绝不显示假数据。
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
)


class TableListWidget(QWidget):
    table_activated = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tables = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText('过滤表名...')
        self.filter_edit.textChanged.connect(self._apply_filter)
        bar.addWidget(self.filter_edit, 1)
        self.refresh_btn = QPushButton('刷新')
        self.refresh_btn.clicked.connect(self._refresh_clicked)
        bar.addWidget(self.refresh_btn)
        self.status_label = QLabel('双击表打开数据')
        self.status_label.setStyleSheet('color: #6b6b6b;')
        bar.addWidget(self.status_label)
        layout.addLayout(bar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['表名', '行数', '引擎', '备注'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.Stretch)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table, 1)

        self._conn = None

    def refresh(self, conn):
        self._conn = conn
        self._tables = []
        if conn is None:
            self.status_label.setText('未连接')
            self.table.setRowCount(0)
            return
        try:
            tables = list(conn.get_tables() or [])
        except Exception as exc:                    # noqa: BLE001
            self.status_label.setText(f'读取表失败: {exc}')
            self.table.setRowCount(0)
            return
        meta = self._table_metadata(conn)
        rows = []
        for name in tables:
            info = meta.get(name, {})
            count = info.get('rows', '')
            if count in ('', None):
                count = self._count_rows(conn, name)
            rows.append((name, count, info.get('engine', ''),
                         info.get('comment', '')))
        self._tables = sorted(rows, key=lambda r: r[0].lower())
        self._fill(self._tables)
        self.status_label.setText(
            f'{len(self._tables)} 张表 · 双击打开数据')

    def _table_metadata(self, conn):
        db = getattr(getattr(conn, 'config', None), 'database', '') or 'default'
        meta = {}
        try:
            _cols, rows = conn.query(
                "SELECT TABLE_NAME, ENGINE, TABLE_ROWS, TABLE_COMMENT "
                "FROM information_schema.tables "
                f"WHERE TABLE_SCHEMA='{db}'")
        except Exception:                           # noqa: BLE001
            return meta
        names = [str(c[0] if isinstance(c, (tuple, list)) else c).upper()
                 for c in (_cols or [])]
        for row in rows or []:
            try:
                data = dict(zip(names, row))
                name = data.get('TABLE_NAME')
                if not name:
                    continue
                meta[str(name)] = {
                    'engine': data.get('ENGINE') or '',
                    'rows': data.get('TABLE_ROWS') or '',
                    'comment': data.get('TABLE_COMMENT') or '',
                }
            except Exception:                       # noqa: BLE001
                continue
        return meta

    @staticmethod
    def _count_rows(conn, name):
        try:
            _cols, rows = conn.query(
                f'SELECT COUNT(*) FROM `{name}`')
            return int(rows[0][0]) if rows else ''
        except Exception:                           # noqa: BLE001
            return ''

    def _fill(self, rows):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for r, (name, count, engine, comment) in enumerate(rows):
            name_item = QTableWidgetItem(str(name))
            name_item.setData(Qt.UserRole, str(name))
            self.table.setItem(r, 0, name_item)
            count_item = QTableWidgetItem()
            count_item.setData(Qt.DisplayRole,
                               int(count) if str(count).isdigit() else None)
            if not str(count).isdigit():
                count_item.setText(str(count))
            self.table.setItem(r, 1, count_item)
            self.table.setItem(r, 2, QTableWidgetItem(str(engine)))
            self.table.setItem(r, 3, QTableWidgetItem(str(comment)))
        self.table.setSortingEnabled(True)

    def _apply_filter(self, text):
        keyword = (text or '').strip().lower()
        rows = [row for row in self._tables
                if not keyword or keyword in row[0].lower()]
        self._fill(rows)

    def _refresh_clicked(self):
        self.refresh(self._conn)

    def _on_double_click(self, row, _column):
        item = self.table.item(row, 0)
        if item is None:
            return
        name = item.data(Qt.UserRole) or item.text()
        if name:
            self.table_activated.emit(str(name))
