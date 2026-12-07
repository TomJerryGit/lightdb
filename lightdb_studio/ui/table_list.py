"""Navicat 式「表」列表页（2026-12-03）。

在主编辑区显示当前库的表清单（表名/行数/引擎/备注），双击打开数据编辑器。
只读查询失败时降级为 ``conn.get_tables()`` + 逐表 COUNT，绝不显示假数据。
"""
import json
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QTimer, QObject
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMenu, QStyle, QApplication,
)
from .theme import theme_color
from ..utils.i18n import i18n

STATE_FILE = Path.home() / '.lightdb_studio' / 'table_list_state.json'


class _TableLoadSignals(QObject):
    loaded = Signal(int, object, str)      # generation, rows, error


class TableListWidget(QWidget):
    table_activated = Signal(str)
    design_table_requested = Signal(str)
    table_delete_requested = Signal(str)
    notified = Signal(str)

    state_path = STATE_FILE

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tables = []
        self._restoring = True
        self._load_generation = 0
        self._last_refresh_at = 0.0
        self._state = self._load_state()
        self._load_signals = _TableLoadSignals(self)
        self._load_signals.loaded.connect(self._on_loaded)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(i18n.t('tree.filter_placeholder'))
        self.filter_edit.setText(str(self._state.get('filter') or ''))
        self.filter_edit.textChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_edit, 1)
        self.refresh_btn = QPushButton(i18n.t('table_list.refresh'))
        self.refresh_btn.clicked.connect(self._refresh_clicked)
        bar.addWidget(self.refresh_btn)
        self.status_label = QLabel(i18n.t('table_list.hint'))
        self.status_label.setStyleSheet(
            'color: %s;' % theme_color('fg_dim'))
        bar.addWidget(self.status_label)
        layout.addLayout(bar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([
            i18n.t('table_list.col_table'),
            i18n.t('table_list.col_rows'),
            i18n.t('table_list.col_engine'),
            i18n.t('table_list.col_note'),
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(False)
        for column in range(4):
            self.table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.Interactive)
        self._apply_column_widths()
        self.table.cellDoubleClicked.connect(self._on_double_click)
        self.table.horizontalHeader().sortIndicatorChanged.connect(
            self._schedule_save)
        self.table.horizontalHeader().sectionResized.connect(
            self._schedule_save)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(
            self._show_context_menu)
        layout.addWidget(self.table, 1)

        self._conn = None
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self.save_state)
        self._restoring = False

    # ---------- 状态持久化 ----------

    @classmethod
    def _load_state(cls):
        try:
            data = json.loads(cls.state_path.read_text(encoding='utf-8'))
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    def save_state(self):
        header = self.table.horizontalHeader()
        state = {
            'filter': self.filter_edit.text(),
            'sort_column': int(header.sortIndicatorSection()),
            'sort_order': int(header.sortIndicatorOrder().value),
            'selected_table': self._current_table_name(),
            'column_widths': [int(self.table.columnWidth(i))
                              for i in range(self.table.columnCount())],
        }
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(
                json.dumps(state, ensure_ascii=False, indent=2),
                encoding='utf-8')
            self._state = state
        except Exception:
            pass

    def _schedule_save(self, *_args):
        if not self._restoring:
            self._save_timer.start()

    def _apply_column_widths(self):
        widths = self._state.get('column_widths')
        defaults = [220, 90, 90, 260]
        for column, default in enumerate(defaults):
            value = default
            if isinstance(widths, list) and column < len(widths):
                try:
                    value = max(40, int(widths[column]))
                except (TypeError, ValueError):
                    value = default
            self.table.setColumnWidth(column, value)

    def _on_filter_changed(self, text):
        self._apply_filter(text)
        self._schedule_save()

    def _current_table_name(self):
        row = self.table.currentRow()
        if row < 0:
            return ''
        item = self.table.item(row, 0)
        return str(item.data(Qt.UserRole) or item.text()) if item else ''

    def _restore_sort_and_selection(self):
        self._apply_column_widths()
        header = self.table.horizontalHeader()
        column = int(self._state.get('sort_column', 0) or 0)
        order = int(self._state.get('sort_order', 0) or 0)
        if 0 <= column < self.table.columnCount():
            self.table.sortItems(
                column, Qt.DescendingOrder if order else Qt.AscendingOrder)
        name = str(self._state.get('selected_table') or '')
        if not name:
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None and item.text() == name:
                self.table.selectRow(row)
                break

    def closeEvent(self, event):
        self.save_state()
        super().closeEvent(event)

    # ---------- 数据 ----------

    def refresh(self, conn, async_load=True, force=False):
        if (not force and async_load and self._conn is conn
                and self._tables
                and time.monotonic() - self._last_refresh_at < 2.0):
            return
        self._conn = conn
        self._last_refresh_at = time.monotonic()
        self._load_generation += 1
        generation = self._load_generation
        self._tables = []
        if conn is None:
            self.status_label.setText(i18n.t('table_list.disconnected'))
            self.table.setRowCount(0)
            return
        if not async_load:
            rows, error = self._collect_rows(conn)
            self._on_loaded(generation, rows, error)
            return
        self.status_label.setText(i18n.t('table_list.loading'))
        thread = threading.Thread(
            target=self._load_worker, args=(conn, generation), daemon=True)
        thread.start()

    def _load_worker(self, conn, generation):
        rows, error = [], ''
        work = None
        try:
            from ..db.connection import DBConnection
            work = DBConnection(conn.config)
            work.connect()
            rows, error = self._collect_rows(work)
        except Exception as exc:                    # noqa: BLE001
            error = str(exc)
        finally:
            if work is not None:
                try:
                    work.close()
                except Exception:
                    pass
        try:
            self._load_signals.loaded.emit(generation, rows, error)
        except RuntimeError:
            pass

    def _on_loaded(self, generation, rows, error):
        if generation != self._load_generation:
            return
        if error:
            self.status_label.setText(
                i18n.t('table_list.load_failed').format(error=error))
            self.table.setRowCount(0)
            return
        self._tables = sorted(list(rows or []),
                              key=lambda r: str(r[0]).lower())
        self._apply_filter(self.filter_edit.text())
        self._restore_sort_and_selection()
        self.status_label.setText(
            i18n.t('table.list_hint').format(n=len(self._tables)))
        try:
            from ..utils.ui_i18n import translate_widget_tree
            translate_widget_tree(self)
        except Exception:
            pass

    def _collect_rows(self, conn):
        try:
            tables = list(conn.get_tables() or [])
        except Exception as exc:                    # noqa: BLE001
            return [], str(exc)
        meta = self._table_metadata(conn)
        rows = []
        for name in tables:
            info = meta.get(name, {})
            count = info.get('rows', '')
            if count in ('', None):
                count = self._count_rows(conn, name)
            rows.append((name, count, info.get('engine', ''),
                         info.get('comment', '')))
        return rows, ''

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
            try:
                from .object_tree import NODE_TABLE, mono_tree_icon
                name_item.setIcon(mono_tree_icon(NODE_TABLE))
            except Exception:
                pass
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
        self.refresh(self._conn, force=True)

    def _copy_table_name(self, name):
        QApplication.clipboard().setText(name)
        self.notified.emit(
            i18n.t('table_list.copied_name').format(name=name))

    def _on_double_click(self, row, _column):
        item = self.table.item(row, 0)
        if item is None:
            return
        name = item.data(Qt.UserRole) or item.text()
        if name:
            self.table.selectRow(row)
            self.save_state()
            self.table_activated.emit(str(name))

    def build_context_menu(self, name):
        menu = QMenu(self)
        style = self.style()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileDialogContentsView),
            i18n.t('table_list.open_data'))
        act.triggered.connect(lambda: self.table_activated.emit(name))
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileDialogDetailedView),
            i18n.t('table_list.design_table'))
        act.triggered.connect(lambda: self.design_table_requested.emit(name))
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileIcon),
            i18n.t('table_list.copy_name'))
        act.triggered.connect(
            lambda: self._copy_table_name(name))
        menu.addSeparator()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_BrowserReload),
            i18n.t('table_list.refresh'))
        act.triggered.connect(self._refresh_clicked)
        menu.addSeparator()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_TrashIcon),
            i18n.t('table_list.delete_table'))
        act.triggered.connect(
            lambda: self.table_delete_requested.emit(name))
        return menu

    def _show_context_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        item = self.table.item(row, 0)
        if item is None:
            return
        self.table.selectRow(row)
        self.save_state()
        name = str(item.data(Qt.UserRole) or item.text())
        self.build_context_menu(name).exec(
            self.table.viewport().mapToGlobal(pos))
