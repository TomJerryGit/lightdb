"""查询结果表格

P0（2026-10-20 GUI 路线图）：
1. **数值/日期感知排序**：`QTableWidgetItem` 的默认排序是纯文本字典序
   （`88.5` 会排在 `270.5` 前面）。这里给每个单元格保存原始值
   （`Qt.UserRole`），表头点击后用类型化 key 重排：数字按数值、日期时间按
   时间、其余按大小写不敏感文本；**NULL（含未设置的单元格）无论升/降序
   都固定在最后**，不依赖 Qt 默认行为。
2. **结果过滤条**：输入框 + 列下拉 + 大小写开关 + 清空按钮。只对已加载
   行做 `setRowHidden`（不重新查库），无匹配时显示"无匹配行"空态；与排序
   叠加时排序后自动重新应用过滤。
3. **错误面板**：保留（错误码 + SQLSTATE + 完整报文 + SQL 原文），新增
   错误分类（查询/连接/权限）标签与颜色，并保留"复制错误"按钮。
"""
import datetime as _dt
import json
import os
import re
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QLabel, QHBoxLayout, QHeaderView, QAbstractItemView,
    QPlainTextEdit, QPushButton, QApplication, QLineEdit, QComboBox,
    QCheckBox, QMenu, QDialog, QDialogButtonBox, QListWidget,
    QListWidgetItem, QFileDialog, QTableView, QStyle,
)
from PySide6.QtCore import Qt, Signal, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QColor, QFont, QAction, QKeySequence, QShortcut
from .theme import theme_color
from ..utils.i18n import i18n
from .result_table_copy import ResultTableCopyMixin
from .result_table_model import (
    ResultTableModel, ERROR_CATEGORIES, NULL_SENTINEL, _NUM_RE,
    classify_error, load_column_widths, parse_error_fields,
    save_column_widths, typed_sort_key,
)

# 从 `format_db_error` 的文本里回捞字段（如 `错误码  : 1064` / `SQLSTATE: 42000`）。
# 目的：错误以字符串形式到达界面时（DBConnection.execute 的返回值就是这种
# 形态），标题行不能退化成「(未提供)」，否则用户以为诊断字段丢了。
_CODE_RE = re.compile(r'错误码\s*[:：]\s*(\d+)')
_STATE_RE = re.compile(r'SQLSTATE\s*[:：]\s*([0-9A-Za-z]{5})')

# 数值文本：整数/小数/正负号/科学计数法
_NUM_RE = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$')
# 日期/时间文本：2026-10-20 / 2026/10/20 / 2026-10-20 12:30(:45)(.123456)
_DATE_RE = re.compile(
    r'^(\d{4})[-/](\d{1,2})[-/](\d{1,2})'
    r'(?:[ T](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?)?$')

# NULL 哨兵：QTableWidgetItem.data() 未设置时也返回 None，无法区分
# 「真 NULL」与「没存值」。用模块级对象保存真 NULL（PySide6 原样保留对象身份）。
NULL_SENTINEL = object()

# 错误分类：key -> (显示名, 颜色)
ERROR_CATEGORIES = {
    'query': ('查询错误', '#f48771'),
    'connection': ('连接错误', '#d7ba7d'),
    'permission': ('权限错误', '#f14c4c'),
}

_PERMISSION_ERRNOS = {1044, 1045, 1142, 1143, 1227, 1370, 3118}
_CONNECTION_ERRNOS = {1040, 1129, 1130, 1203, 2002, 2003, 2005, 2006,
                      2013, 2026, 2055}










VIRTUAL_THRESHOLD = 5000


# ==================== task-88：列宽持久化 ====================








    # ==================== UI ====================

class ResultTable(ResultTableCopyMixin, QWidget):
    """查询结果表格（小结果集用 QTableWidget；≥VIRTUAL_THRESHOLD 自动虚拟化）。"""

    # P1-2：结果被 max_result_rows 截断后点「加载更多」→ 主窗口继续取下一批
    load_more_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._raw_error_text = ""
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self._filter_text = ""
        self._filter_column = -1
        self._filter_case = False
        self._result_row_count = 0
        self._columns = []
        self.rows_loaded = 0
        self._truncated = False
        self.error_category_key = 'query'
        self.error_category = ERROR_CATEGORIES['query'][0]
        self._all_columns = []
        self._hidden_columns = set()
        self._value_filters = {}
        self._orig_rows = []
        self._virtual_active = False
        self.row_limit = None
        self.error_line = None
        self._restoring_widths = False
        self._user_resizing = False
        self._build_ui()
        self._restore_column_widths()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 状态栏
        info_bar = QWidget()
        info_bar.setObjectName('resultInfoBar')
        info_bar.setStyleSheet(
            "QWidget#resultInfoBar { background: %s; "
            "border-top: 1px solid %s; }"
            % (theme_color('panel', '#252526'),
               theme_color('border', '#3c3c3c')))
        info_layout = QHBoxLayout(info_bar)
        info_layout.setContentsMargins(8, 3, 8, 3)
        self.info_label = QLabel(i18n.t('result.ready'))
        self.info_label.setStyleSheet("color: #969696;")
        self.info_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        info_layout.addWidget(self.info_label)
        info_layout.addStretch()
        self.time_label = QLabel("")
        self.time_label.setStyleSheet("color: #969696;")
        info_layout.addWidget(self.time_label)
        # task-88：结果导出快捷按钮（CSV / JSON / SQL），不必先右键
        self.quick_export_btns = {}
        for fmt, label in (('csv', 'CSV'), ('json', 'JSON'),
                           ('sql', 'SQL')):
            btn = QPushButton(label)
            btn.setToolTip(i18n.t('result.export_tip').format(fmt=label))
            btn.setMaximumWidth(52)
            btn.setFlat(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: transparent; border: none; "
                "color: %s; padding: 2px 4px; }"
                "QPushButton:hover { text-decoration: underline; }"
                % theme_color('accent', '#1677ff'))
            btn.clicked.connect(lambda _c=False, f=fmt: self._quick_export(f))
            info_layout.addWidget(btn)
            self.quick_export_btns[fmt] = btn
        # P1-2：结果被截断时可见的「加载更多」按钮
        self.load_more_btn = QPushButton(i18n.t('result.load_more'))
        self.load_more_btn.setToolTip(i18n.t('result.load_more_tip'))
        self.load_more_btn.clicked.connect(self._on_load_more_clicked)
        self.load_more_btn.setVisible(False)
        info_layout.addWidget(self.load_more_btn)
        layout.addWidget(info_bar)

        # 过滤条（P0-2）
        self.filter_bar = QWidget()
        self.filter_bar.setObjectName('resultFilterBar')
        self.filter_bar.setStyleSheet(
            "QWidget#resultFilterBar { background: %s; "
            "border-bottom: 1px solid %s; }"
            % (theme_color('panel', '#2d2d30'),
               theme_color('border', '#3c3c3c')))
        fl = QHBoxLayout(self.filter_bar)
        fl.setContentsMargins(8, 3, 8, 3)
        fl.setSpacing(6)
        fl.addWidget(QLabel(i18n.t('result.filter')))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(
            i18n.t('result.filter_placeholder'))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._on_filter_changed)
        fl.addWidget(self.filter_edit, 1)
        self.filter_col = QComboBox()
        self.filter_col.setMinimumWidth(110)
        self.filter_col.addItem(i18n.t('result.all_columns'))
        self.filter_col.currentIndexChanged.connect(self._on_filter_changed)
        fl.addWidget(self.filter_col)
        self.filter_case = QCheckBox(i18n.t('result.case_sensitive'))
        self.filter_case.stateChanged.connect(self._on_filter_changed)
        fl.addWidget(self.filter_case)
        self.filter_clear = QPushButton(i18n.t('result.clear'))
        self.filter_clear.setToolTip(i18n.t('result.clear_tip'))
        self.filter_clear.clicked.connect(self.clear_filter)
        fl.addWidget(self.filter_clear)
        self.filter_count = QLabel("")
        self.filter_count.setStyleSheet("color: #969696;")
        fl.addWidget(self.filter_count)
        layout.addWidget(self.filter_bar)

        # 空态提示
        self.empty_label = QLabel(i18n.t('result.no_match'))
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet(
            "color: %s; font-size: 14px; background: %s;"
            % (theme_color('fg_dim', '#969696'),
               theme_color('bg', '#1e1e1e')))
        self.empty_label.setVisible(False)
        layout.addWidget(self.empty_label)

        # 表格
        self.table = QTableWidget()
        self.table.setToolTip(i18n.t('result.table_tip'))
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        # 不用 Qt 内置的文本排序（它按字典序排 88.5 vs 270.5 是错的）：
        # 表头点击 → Qt 的事件先到这里，由 sort_by() 用类型化 key 重排。
        self.table.setSortingEnabled(False)
        self.table.horizontalHeader().setSortIndicatorShown(True)
        self.table.horizontalHeader().setFixedHeight(24)
        self.table.verticalHeader().setDefaultSectionSize(20)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionsMovable(True)
        self.table.horizontalHeader().sectionClicked.connect(
            self._on_header_clicked)
        # ---- G1：表头/单元格右键菜单、双击值详情 ----
        self._all_columns = []
        self._hidden_columns = set()
        self._value_filters = {}
        self.last_detail_dialog = None
        self._header = self.table.horizontalHeader()
        self._header.setContextMenuPolicy(Qt.CustomContextMenu)
        self._header.customContextMenuRequested.connect(
            self._on_header_context_menu)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(
            self._on_cell_context_menu)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        # task-88：双击表头自动列宽；列宽拖拽后按列名持久化
        self.table.horizontalHeader().sectionDoubleClicked.connect(
            self.fit_column)
        self.table.horizontalHeader().sectionPressed.connect(
            self._mark_user_resizing)
        self.table.horizontalHeader().sectionResized.connect(
            self._on_section_resized)

        # 2026-12-03：Ctrl+C 复制选中单元格（此前只有右键菜单/API）
        copy_shortcut = QShortcut(QKeySequence.Copy, self.table)
        copy_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        copy_shortcut.activated.connect(self.copy_selection)

        layout.addWidget(self.table)

        # G3：完整虚拟化视图（≥VIRTUAL_THRESHOLD 行时替代 QTableWidget）
        self.virtual_model = ResultTableModel(self)
        self.virtual_view = QTableView()
        self.virtual_view.setToolTip(i18n.t('result.table_tip'))
        self.virtual_view.setModel(self.virtual_model)
        self.virtual_view.setAlternatingRowColors(True)
        self.virtual_view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.virtual_view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.virtual_view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.virtual_view.setSortingEnabled(False)
        self.virtual_view.horizontalHeader().setSortIndicatorShown(True)
        self.virtual_view.horizontalHeader().setFixedHeight(24)
        self.virtual_view.verticalHeader().setDefaultSectionSize(20)
        self.virtual_view.horizontalHeader().setStretchLastSection(True)
        self.virtual_view.horizontalHeader().setSectionsMovable(True)
        self.virtual_view.horizontalHeader().sectionClicked.connect(
            self._on_virtual_header_clicked)
        self.virtual_view.horizontalHeader().setContextMenuPolicy(
            Qt.CustomContextMenu)
        self.virtual_view.horizontalHeader().customContextMenuRequested.connect(
            self._on_virtual_header_context_menu)
        self.virtual_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.virtual_view.customContextMenuRequested.connect(
            self._on_virtual_context_menu)
        self.virtual_view.doubleClicked.connect(self._on_virtual_double_clicked)
        self.virtual_view.setVisible(False)
        self.virtual_view.horizontalHeader().sectionDoubleClicked.connect(
            self.fit_column)
        self.virtual_view.horizontalHeader().sectionPressed.connect(
            self._mark_user_resizing)
        self.virtual_view.horizontalHeader().sectionResized.connect(
            self._on_virtual_section_resized)
        virtual_copy = QShortcut(QKeySequence.Copy, self.virtual_view)
        virtual_copy.setContext(Qt.WidgetWithChildrenShortcut)
        virtual_copy.activated.connect(self.copy_selection)
        layout.addWidget(self.virtual_view)

        # 错误视图
        # 背景：以前 show_error() 完全不用入参，界面只剩「错误」两个字，
        # SQLSTATE / 错误码 / 报文全部丢失。这里用只读 QPlainTextEdit 承载
        # 完整报文：可换行、可滚动、可选中复制（Ctrl+A / Ctrl+C / 右键复制）。
        self.error_view = QWidget()
        ev = QVBoxLayout(self.error_view)
        ev.setContentsMargins(8, 6, 8, 6)
        ev.setSpacing(4)

        bar = QHBoxLayout()
        self.error_label = QLabel(i18n.t('result.error'))
        self.error_label.setStyleSheet("color: #f48771; font-weight: bold;")
        bar.addWidget(self.error_label)
        bar.addStretch()
        self.copy_btn = QPushButton(i18n.t('result.copy_error'))
        self.copy_btn.setToolTip(i18n.t('result.copy_error_tip'))
        self.copy_btn.clicked.connect(self.copy_error)
        bar.addWidget(self.copy_btn)
        ev.addLayout(bar)

        self.error_text = QPlainTextEdit()
        self.error_text.setReadOnly(True)          # 只读
        self.error_text.setLineWrapMode(QPlainTextEdit.WidgetWidth)  # 自动换行
        self.error_text.setFont(QFont("Consolas", 10))
        self.error_text.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)  # 可选中复制
        self.error_text.setStyleSheet(
            "QPlainTextEdit { background: %s; color: #f48771; "
            "border: 1px solid %s; }"
            % (theme_color('bg', '#1e1e1e'),
               theme_color('border', '#3c3c3c')))
        ev.addWidget(self.error_text)

        self.error_view.setVisible(False)
        layout.addWidget(self.error_view)

    # ==================== 结果渲染 ====================

    # ---------- task-88：列宽持久化 / 双击自适应 ----------

    def _active_header(self):
        return (self.virtual_view.horizontalHeader() if self._virtual_active
                else self.table.horizontalHeader())

    def _active_view(self):
        return self.virtual_view if self._virtual_active else self.table

    def _column_size_map(self):
        header = self._active_header()
        out = {}
        for i in range(header.count()):
            name = self._column_name(i)
            if name:
                out[name] = int(header.sectionSize(i))
        return out

    def _save_current_widths(self):
        if self._restoring_widths:
            return
        save_column_widths(self._column_size_map())

    def _mark_user_resizing(self, *_args):
        self._user_resizing = True

    def _on_section_resized(self, *_args):
        if self._user_resizing:
            self._save_current_widths()

    def _on_virtual_section_resized(self, *_args):
        if self._user_resizing:
            self._save_current_widths()

    def _restore_column_widths(self):
        saved = load_column_widths()
        if not saved:
            return
        header = self._active_header()
        self._restoring_widths = True
        try:
            for i in range(min(header.count(), len(self._columns))):
                name = self._column_name(i)
                width = saved.get(name)
                if width:
                    header.resizeSection(i, int(width))
        finally:
            self._restoring_widths = False

    def fit_column(self, section):
        """双击表头：按内容自适应列宽并持久化。"""
        if section is None or section < 0:
            return None
        view = self._active_view()
        try:
            view.resizeColumnToContents(int(section))
        except Exception:
            return None
        header = self._active_header()
        width = int(header.sectionSize(int(section)))
        header.resizeSection(int(section), max(40, min(width, 800)))
        self._save_current_widths()
        return header.sectionSize(int(section))

    def column_widths(self):
        """当前列名→宽度（测试/持久化使用）。"""
        return self._column_size_map()

    def _quick_export(self, fmt):
        from .import_export import write_export_chunked
        filters = {'csv': 'CSV 文件 (*.csv)', 'json': 'JSON 文件 (*.json)',
                   'sql': 'SQL 文件 (*.sql)'}
        path, _ = QFileDialog.getSaveFileName(
            self, f'导出结果 {fmt.upper()}', f'result.{fmt}',
            filters.get(fmt, '所有文件 (*.*)'))
        if not path:
            return ''
        try:
            write_export_chunked(
                path, list(self._columns), [list(r) for r in self._orig_rows],
                fmt=fmt)
            self.info_label.setText(
                i18n.t('result.exported').format(
                    fmt=fmt.upper(), path=path))
            return path
        except Exception as exc:                      # noqa: BLE001
            self.info_label.setText(
                i18n.t('result.export_failed').format(error=exc))
            return ''

    def export_all(self, filepath, fmt='csv'):
        """导出全部已加载结果（CSV/JSON/SQL），返回底层结果。"""
        from .import_export import write_export_chunked
        return write_export_chunked(
            str(filepath), list(self._columns),
            [list(r) for r in self._orig_rows], fmt=fmt)

    @staticmethod
    def _make_item(val):
        """把原始值转成表格单元格（原始值存 Qt.UserRole 供类型化排序）。"""
        item = QTableWidgetItem()
        if val is None:
            item.setText("NULL")
            item.setForeground(QColor("#808080"))
            f = item.font()
            f.setItalic(True)
            item.setFont(f)
            item.setData(Qt.UserRole, NULL_SENTINEL)
        elif isinstance(val, bool):
            item.setText('1' if val else '0')
            item.setTextAlignment(Qt.AlignCenter)
            item.setData(Qt.UserRole, val)
        elif isinstance(val, (int, float)):
            item.setText(str(val))
            item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item.setData(Qt.UserRole, val)
        elif isinstance(val, bytes):
            item.setText(f"<binary {len(val)} bytes>")
            item.setData(Qt.UserRole, val)
        else:
            s = str(val)
            if len(s) > 500:
                s = s[:500] + "..."
            item.setText(s)
            if '\n' in s:
                item.setText(s.replace('\n', ' '))
            item.setData(Qt.UserRole, val)
        return item

    def _update_info_label(self, elapsed_ms=None):
        """结果行数/限制提示（P1-2 + task-88 大结果集 N/M）。"""
        if self._truncated:
            limit = self.row_limit or self.rows_loaded
            self.info_label.setText(
                i18n.t('result.truncated').format(
                    loaded=self.rows_loaded, limit=limit))
        else:
            self.info_label.setText(
                i18n.t('result.rows').format(n=self.rows_loaded))
        if elapsed_ms is not None:
            self.time_label.setText(f"{elapsed_ms:.2f} ms")

    def show_result(self, columns, rows, elapsed_ms=0.0, truncated=False,
                    limit=None):
        self._hide_error_view()
        self.row_limit = int(limit) if limit else None
        if len(rows) >= VIRTUAL_THRESHOLD:
            return self._show_virtual_result(columns, rows, elapsed_ms,
                                             truncated, limit=limit)
        self._virtual_active = False
        self.virtual_view.setVisible(False)
        self.virtual_model.set_data([], [])
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setRowCount(len(rows))
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self._columns = list(columns)
        self._orig_rows = [list(r) for r in rows]
        # G1 列可见性：列集合变化时重置（结果刷新/换查询）；同一列集合保留用户选择
        if list(columns) != list(getattr(self, '_all_columns', [])):
            self._all_columns = list(columns)
            self._hidden_columns = set()
            self._value_filters = {}
        self._apply_column_visibility()
        self.rows_loaded = len(rows)
        self._truncated = bool(truncated)
        self._result_row_count = len(rows)
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        try:
            self.table.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        except Exception:
            pass

        for ri, row in enumerate(rows):
            for ci, val in enumerate(row):
                self.table.setItem(ri, ci, self._make_item(val))

        self.table.setSortingEnabled(False)   # 保持禁用：类型化排序自己管
        self._restoring_widths = True
        try:
            self.table.resizeColumnsToContents()
            # 限制列宽
            for ci in range(self.table.columnCount()):
                w = self.table.columnWidth(ci)
                if w > 400:
                    self.table.setColumnWidth(ci, 400)
                if w < 60:
                    self.table.setColumnWidth(ci, 60)
        finally:
            self._restoring_widths = False
        # task-88：用户保存过的列宽优先于自动列宽
        self._restore_column_widths()

        # 过滤条随结果重建（新的列集合 / 新数据）
        self._reset_filter(columns)
        self._update_info_label(elapsed_ms)
        self.show_load_more(self._truncated)

    def append_rows(self, rows, truncated=None):
        """把「加载更多」取到的下一批行追加到表格（P1-2）。

        - 保持既有过滤条件并重新应用；若当前有排序则重新按同一列排序；
        - `truncated` 为 None 表示沿用当前状态，否则更新"是否还有更多"。
        返回实际追加的行数。
        """
        if self._virtual_active:
            rows = list(rows or [])
            if not rows:
                self._update_info_label()
                self.show_load_more(self._truncated)
                return 0
            if truncated is not None:
                self._truncated = bool(truncated)
            self.virtual_model.append_rows(rows)
            self._orig_rows.extend([list(r) for r in rows])
            self.rows_loaded = len(self._orig_rows)
            self._result_row_count = self.rows_loaded
            if self._sort_column >= 0:
                self.virtual_model.sort(self._sort_column, self._sort_order)
            self._apply_filter()
            self._update_info_label()
            self.show_load_more(self._truncated)
            return len(rows)
        rows = list(rows or [])
        if truncated is not None:
            self._truncated = bool(truncated)
        if not rows:
            self._update_info_label()
            self.show_load_more(self._truncated)
            return 0
        n_cols = self.table.columnCount()
        old_n = self.table.rowCount()
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(old_n + len(rows))
            for i, row in enumerate(rows):
                for ci in range(n_cols):
                    val = row[ci] if ci < len(row) else None
                    self.table.setItem(old_n + i, ci, self._make_item(val))
        finally:
            self.table.setUpdatesEnabled(True)
        self.rows_loaded = old_n + len(rows)
        self._result_row_count = self.rows_loaded
        try:
            self._orig_rows.extend([list(r) for r in rows])
        except AttributeError:
            self._orig_rows = [list(r) for r in rows]
        if self._sort_column >= 0:
            self.sort_by(self._sort_column, self._sort_order)
        else:
            self._apply_filter()
        self._update_info_label()
        self.show_load_more(self._truncated)
        return len(rows)

    def show_load_more(self, visible: bool, loading: bool = False):
        self.load_more_btn.setVisible(bool(visible))
        self.load_more_btn.setEnabled(not loading)
        self.load_more_btn.setText(
            i18n.t('result.loading') if loading
            else i18n.t('result.load_more'))

    def set_loading_more(self, loading: bool):
        if loading:
            self.load_more_btn.setVisible(True)
        self.load_more_btn.setEnabled(not loading)
        self.load_more_btn.setText(
            i18n.t('result.loading') if loading
            else i18n.t('result.load_more'))

    def _on_load_more_clicked(self):
        if not self.load_more_btn.isEnabled():
            return
        self.set_loading_more(True)
        self.load_more_requested.emit()

    def _reset_load_more(self):
        self._truncated = False
        self._columns = []
        self.rows_loaded = self.table.rowCount()
        self.load_more_btn.setVisible(False)
        self.load_more_btn.setEnabled(True)
        self.load_more_btn.setText(i18n.t('result.load_more'))

    def show_message(self, message: str):
        # 修复已知缺陷：无结果集的语句（INSERT/UPDATE…）必须收起上一次错误视图，
        # 否则用户看到的报错是过期的（tests/test_studio_smoke.py 的 xfail 记录）。
        self._virtual_active = False
        self.virtual_view.setVisible(False)
        self.virtual_model.set_data([], [])
        self.table.setVisible(True)
        self._hide_error_view()
        self._hide_filter(True)
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self._result_row_count = 0
        self._reset_load_more()
        self.info_label.setText(message)

    # ==================== G3：完整虚拟化 ====================

    def _show_virtual_result(self, columns, rows, elapsed_ms=0.0,
                             truncated=False, limit=None):
        self._virtual_active = True
        self.table.setVisible(False)
        self.virtual_view.setVisible(True)
        self._columns = list(columns)
        self._orig_rows = [list(r) for r in rows]
        if list(columns) != list(getattr(self, '_all_columns', [])):
            self._all_columns = list(columns)
            self._hidden_columns = set()
            self._value_filters = {}
        self.virtual_model.set_data(columns, rows)
        self.virtual_model.set_value_filters({})
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self.virtual_view.horizontalHeader().setSortIndicator(
            -1, Qt.AscendingOrder)
        self._apply_column_visibility()
        self.rows_loaded = len(rows)
        self._truncated = bool(truncated)
        self._result_row_count = len(rows)
        self.row_limit = int(limit) if limit else self.row_limit
        self._restore_column_widths()
        self._reset_filter(columns)
        self._update_info_label(elapsed_ms)
        self.show_load_more(self._truncated)
        self.filter_bar.setVisible(True)
        self.empty_label.setVisible(False)
        return len(rows)

    def _on_virtual_header_clicked(self, section):
        if (self._sort_column == section
                and self._sort_order == Qt.AscendingOrder):
            order = Qt.DescendingOrder
        else:
            order = Qt.AscendingOrder
        self.sort_by(section, order)

    def _on_virtual_header_context_menu(self, pos):
        section = self.virtual_view.horizontalHeader().logicalIndexAt(pos)
        if section < 0:
            return
        self.build_header_menu(section).exec(
            self.virtual_view.horizontalHeader().mapToGlobal(pos))

    def _on_virtual_context_menu(self, pos):
        self.build_context_menu().exec(
            self.virtual_view.viewport().mapToGlobal(pos))

    def _on_virtual_double_clicked(self, index):
        if index.isValid():
            self.show_cell_detail(index.row(), index.column())

    def virtual_row_count(self):
        return self.virtual_model.rowCount()

    def is_virtual(self):
        return bool(self._virtual_active)

    def virtual_visible_rows(self):
        """当前虚拟模型可见行数（过滤后）。"""
        return self.virtual_model.visible_count()

    # ==================== 类型化排序（P0-1） ====================

    def _on_header_clicked(self, section: int):
        """表头点击：同列再点切换升/降序，用类型化 key 排序。"""
        if self.table.isSortingEnabled():
            # 外部代码打开了 Qt 内置排序：内置逻辑已经处理过点击并更新指示器，
            # 这里直接沿用它的新方向，再按类型化 key 重排（纠正文本序）。
            order = self.table.horizontalHeader().sortIndicatorOrder()
        elif (self._sort_column == section
              and self._sort_order == Qt.AscendingOrder):
            order = Qt.DescendingOrder
        else:
            order = Qt.AscendingOrder
        self.sort_by(section, order)

    def sort_by(self, section: int, order: Qt.SortOrder = Qt.AscendingOrder):
        """按列 `section` 的类型化值排序；NULL 恒排最后（升/降序都一样）。"""
        if self._virtual_active:
            if not (0 <= section < self.virtual_model.columnCount()):
                return 0
            count = self.virtual_model.sort(section, order)
            self._sort_column = section
            self._sort_order = order
            self.virtual_view.horizontalHeader().setSortIndicator(
                section, order)
            self._apply_filter()
            return count
        n_rows = self.table.rowCount()
        n_cols = self.table.columnCount()
        if n_rows <= 1 or not (0 <= section < n_cols):
            return 0

        # QTableWidget 开启 sorting 时 setItem 会立即按内置文本序重排，
        # 把手工顺序打乱；因此重排期间必须禁用内置排序，且不恢复。
        if self.table.isSortingEnabled():
            self.table.setSortingEnabled(False)

        # 把整行 item 取出来（takeItem 不销毁对象，原始值仍在 item 里）
        items = [[self.table.takeItem(r, c) for c in range(n_cols)]
                 for r in range(n_rows)]

        nulls, valid = [], []
        for r, row in enumerate(items):
            it = row[section]
            if it is None or it.data(Qt.UserRole) is NULL_SENTINEL:
                nulls.append(r)
            else:
                valid.append(r)

        reverse = (order == Qt.DescendingOrder)

        def _key(row_idx):
            it = items[row_idx][section]
            raw = it.data(Qt.UserRole)
            return typed_sort_key(raw, it.text())

        try:
            valid.sort(key=_key, reverse=reverse)
        except TypeError:
            # 混合列兜底：全部按显示文本
            valid.sort(key=lambda i: items[i][section].text().casefold(),
                       reverse=reverse)

        new_order = valid + nulls          # NULL 固定最后，不参与方向反转
        self.table.setUpdatesEnabled(False)
        try:
            for new_r, old_r in enumerate(new_order):
                for c in range(n_cols):
                    self.table.setItem(new_r, c, items[old_r][c])
        finally:
            self.table.setUpdatesEnabled(True)

        self._sort_column = section
        self._sort_order = order
        try:
            self.table.horizontalHeader().setSortIndicator(section, order)
        except Exception:
            pass

        # 排序会按行号重排 item，但 setRowHidden 是行号状态 → 重新应用过滤
        self._apply_filter()
        return len(new_order)

    # ==================== 过滤（P0-2） ====================

    def _reset_filter(self, columns):
        """新结果到达：重建列下拉并清空过滤条件。"""
        self._filter_text = ""
        self._filter_column = -1
        self._filter_case = False
        for w in (self.filter_edit, self.filter_col, self.filter_case):
            w.blockSignals(True)
        try:
            self.filter_edit.setText("")
            self.filter_col.clear()
            self.filter_col.addItem(i18n.t('result.all_columns'))
            for c in columns:
                self.filter_col.addItem(str(c))
            self.filter_col.setCurrentIndex(0)
            self.filter_case.setChecked(False)
        finally:
            for w in (self.filter_edit, self.filter_col, self.filter_case):
                w.blockSignals(False)
        self.empty_label.setVisible(False)
        if self._virtual_active:
            self.virtual_model.set_filter('', -1, False)
            self.virtual_model.set_value_filters({})
            n_rows = self.virtual_model.rowCount()
            self.filter_count.setText(
            i18n.t('result.rows_count').format(n=n_rows) if n_rows else "")
            self.filter_bar.setVisible(n_rows > 0)
            self.virtual_view.setVisible(True)
            return
        for r in range(self.table.rowCount()):
            self.table.setRowHidden(r, False)
        self.filter_count.setText(
            i18n.t('result.rows_count').format(n=self.table.rowCount())
            if self.table.rowCount() else "")
        self.filter_bar.setVisible(self.table.rowCount() > 0)
        self.table.setVisible(True)

    def _on_filter_changed(self, *args):
        self._apply_filter()

    def _row_matches(self, row: int, needle: str, column: int, case: bool) -> bool:
        n_cols = self.table.columnCount()
        if column >= 0:
            cols = [column]
        else:
            cols = range(n_cols)
        for c in cols:
            it = self.table.item(row, c)
            if it is None:
                continue
            text = it.text()
            if not case:
                text = text.casefold()
            if needle in text:
                return True
        return False

    def apply_filter(self, text: str = None, column: int = None) -> int:
        """过滤当前已加载行（不查库），返回可见行数。

        `text` 为空/None 时读取输入框；`column` 为 -1/None 表示全部列。
        """
        if text is not None:
            self.filter_edit.blockSignals(True)
            self.filter_edit.setText(text)
            self.filter_edit.blockSignals(False)
            self._filter_text = text
        if column is not None:
            self.filter_col.blockSignals(True)
            self.filter_col.setCurrentIndex(int(column) + 1)
            self.filter_col.blockSignals(False)
            self._filter_column = int(column)
        return self._apply_filter()

    def _apply_filter(self) -> int:
        text = self.filter_edit.text()
        column = self.filter_col.currentIndex() - 1   # -1 = 全部列
        case = self.filter_case.isChecked()
        needle = text if case else text.casefold()
        self._filter_text, self._filter_column, self._filter_case = \
            text, column, case
        if self._virtual_active:
            self.virtual_model.set_value_filters(self._value_filters)
            visible = self.virtual_model.set_filter(text, column, case)
            n_rows = self.virtual_model.rowCount()
            self.empty_label.setVisible(bool(text.strip()) and visible == 0
                                        and n_rows > 0)
            self.virtual_view.setVisible(not self.empty_label.isVisible())
            self.filter_bar.setVisible(n_rows > 0)
            if n_rows:
                self.filter_count.setText(
                    i18n.t('result.showing').format(
                        visible=visible, total=n_rows)
                    if (text.strip() or self._value_filters)
                    else i18n.t('result.rows_count').format(n=n_rows))
            else:
                self.filter_count.setText("")
            return visible

        n_rows = self.table.rowCount()
        has_text = bool(text.strip())
        if not has_text and not self._value_filters:
            for r in range(n_rows):
                self.table.setRowHidden(r, False)
            visible = n_rows
        else:
            visible = 0
            for r in range(n_rows):
                match = (not has_text or
                         self._row_matches(r, needle, column, case))
                if match:
                    for fcol, values in self._value_filters.items():
                        it = self.table.item(r, fcol)
                        if it is None or it.text() not in values:
                            match = False
                            break
                self.table.setRowHidden(r, not match)
                if match:
                    visible += 1
            if visible == 0:
                self.empty_label.setText(i18n.t('result.no_match_count').format(
            n=n_rows))
        self.empty_label.setVisible(has_text and visible == 0 and n_rows > 0)
        no_match = not self.empty_label.isHidden()
        self.table.setVisible(not no_match)
        self.filter_bar.setVisible(n_rows > 0)
        if n_rows:
            if has_text or self._value_filters:
                self.filter_count.setText(
                i18n.t('result.showing').format(
                    visible=visible, total=n_rows))
            else:
                self.filter_count.setText(
                i18n.t('result.rows_count').format(n=n_rows))
        else:
            self.filter_count.setText("")
        return visible

    def clear_filter(self):
        """清空过滤条件并恢复全部行。"""
        for w in (self.filter_edit, self.filter_col):
            w.blockSignals(True)
        try:
            self.filter_edit.setText("")
            self.filter_col.setCurrentIndex(0)
        finally:
            for w in (self.filter_edit, self.filter_col):
                w.blockSignals(False)
        self.empty_label.setVisible(False)
        self.table.setVisible(True)
        self._apply_filter()

    def visible_row_count(self) -> int:
        """当前未被过滤隐藏的行数（测试/辅助用）。"""
        return sum(1 for r in range(self.table.rowCount())
                   if not self.table.isRowHidden(r))

    def _hide_filter(self, hide=True):
        self.filter_bar.setVisible(not hide)
        self.empty_label.setVisible(False)
        if hide:
            for w in (self.filter_edit, self.filter_col, self.filter_case):
                w.blockSignals(True)
            self.filter_edit.setText("")
            self.filter_col.setCurrentIndex(0)
            self.filter_case.setChecked(False)
            for w in (self.filter_edit, self.filter_col, self.filter_case):
                w.blockSignals(False)
            self.filter_count.setText("")

    # ==================== 错误呈现 ====================

    def _hide_error_view(self):
        self.error_view.setVisible(False)
        if self._virtual_active:
            self.virtual_view.setVisible(True)
        else:
            self.table.setVisible(True)
        self.info_label.setStyleSheet("color: #969696;")

    def show_error(self, error: str, errno=None, sqlstate=None, sql: str = None):
        """展示完整错误：错误码 + SQLSTATE + 完整 message（可滚动/换行/选中复制）。

        以前这里 `setText("错误")` 完全不用入参，界面看不到任何诊断信息。
        现在：
          * `error_text`（只读 QPlainTextEdit）承载**完整**报文，不截断；
          * 第一行给出「错误码 / SQLSTATE」（缺失时写「(未提供)」，不编造）；
          * `self._raw_error_text` 保存原始文本，供「复制错误」与测试断言；
          * 新增错误分类（查询/连接/权限）标签与颜色（P0-6）。
        """
        text = '' if error is None else str(error)
        self._raw_error_text = text

        # 入参没带诊断字段时，从文本里回捞（不编造：捞不到仍写「(未提供)」）
        if errno is None or not sqlstate:
            p_code, p_state = parse_error_fields(text)
            if errno is None:
                errno = p_code
            if not sqlstate:
                sqlstate = p_state

        code_str = str(errno) if errno is not None else '(未提供)'
        state_str = str(sqlstate) if sqlstate else '(未提供)'
        header = f"错误码: {code_str}    SQLSTATE: {state_str}"

        # 错误分类（查询/连接/权限）——只做 UI 标签与配色
        cat = classify_error(errno=errno, sqlstate=sqlstate, text=text)
        self.error_category_key = cat['key']
        self.error_category = cat['category']

        blocks = [header, text]
        if sql:
            blocks.append(f"SQL: {sql}")
        full = '\n'.join(b for b in blocks if b != '')

        self._hide_filter(True)
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self._result_row_count = 0
        self._reset_load_more()

        self.error_text.setPlainText(full)
        self.error_view.setVisible(True)
        self.virtual_view.setVisible(False)
        self.table.setVisible(False)

        # 表格区域被错误视图取代，状态栏给出「有完整诊断」的指引
        summary = text.splitlines()[0] if text.strip() \
            else i18n.t('result.no_message')
        self.info_label.setText(i18n.t('result.error_detail').format(
            header=header, summary=summary))
        self.info_label.setToolTip(full)
        self.info_label.setStyleSheet("color: #f48771;")
        # task-88：从错误文本提取行号（没有就 None，不伪造）
        m = re.search(r'(?:at line|line|第)\s*(\d+)', text, re.IGNORECASE)
        self.error_line = int(m.group(1)) if m else None
        loc = i18n.t('result.error_line').format(
            line=self.error_line) if self.error_line else ''
        cat_label = i18n.t({
            'query': 'result.err_query',
            'connection': 'result.err_connection',
            'permission': 'result.err_permission',
        }.get(cat.get('key'), 'result.err_query'))
        self.error_label.setText(
            i18n.t('result.error_category_line').format(
                category=cat_label, loc=loc,
                code=code_str, state=state_str))
        self.error_label.setStyleSheet(
            f"color: {cat['color']}; font-weight: bold;")
        self.time_label.setText("")

    def error_display_text(self) -> str:
        """当前错误视图里**实际可见**的完整文本（测试与复制共用）。"""
        return self.error_text.toPlainText()

    def error_display_is_selectable(self) -> bool:
        return bool(self.error_text.textInteractionFlags()
                    & Qt.TextSelectableByMouse)

    def copy_error(self) -> str:
        """把完整错误文本复制到剪贴板，返回被复制的文本。"""
        text = self.error_display_text() or self._raw_error_text
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(text)
        return text

    def release(self):
        """task-89：关闭 tab 时显式释放大结果模型，帮助 RSS 回落。"""
        try:
            self.virtual_model.set_data([], [])
            self.virtual_view.setModel(None)
        except Exception:
            pass
        try:
            self.table.clear()
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
        except Exception:
            pass
        self._orig_rows = []
        self._columns = []
        self._all_columns = []
        self._hidden_columns = set()
        self._value_filters = {}
        self.rows_loaded = 0
        self._result_row_count = 0
        self.info_label.setText(i18n.t('result.released'))
        self.time_label.setText('')
        self._hide_filter(True)

    def clear(self):
        self._hide_error_view()
        self._hide_filter(True)
        self._virtual_active = False
        self.virtual_view.setVisible(False)
        self.virtual_model.set_data([], [])
        self.table.setVisible(True)
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self._result_row_count = 0
        self._reset_load_more()
        self.info_label.setText(i18n.t('result.ready'))
        self.info_label.setToolTip("")
        self.info_label.setStyleSheet("color: #969696;")
        self.time_label.setText("")
        self._raw_error_text = ""

    # ==================== G1：结果网格细节 ====================

    def _raw_value(self, row, col):
        if self._virtual_active:
            return self.virtual_model.raw_value(row, col)
        item = self.table.item(row, col)
        if item is None:
            return None
        val = item.data(Qt.UserRole)
        return None if val is NULL_SENTINEL else val

    def _column_name(self, section):
        if self._virtual_active:
            return self.virtual_model.column_name(section)
        item = self.table.horizontalHeaderItem(section)
        return item.text() if item is not None else f'列{section + 1}'

    def sort_indicator(self):
        """返回 (列, 顺序)；未排序返回 (-1, None)（表头箭头状态）。"""
        if self._sort_column < 0:
            return -1, None
        return self._sort_column, self._sort_order

    def sort_ascending(self, section):
        self.sort_by(section, Qt.AscendingOrder)
        return True

    def sort_descending(self, section):
        self.sort_by(section, Qt.DescendingOrder)
        return True

    def clear_sort(self):
        """取消排序：恢复原始结果顺序，并隐藏表头箭头。"""
        if self._virtual_active:
            self.virtual_model.clear_sort()
            self._sort_column = -1
            self._sort_order = Qt.AscendingOrder
            self.virtual_view.horizontalHeader().setSortIndicator(
                -1, Qt.AscendingOrder)
            self._apply_filter()
            return True
        self._rebuild_from_original()
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        try:
            self.table.horizontalHeader().setSortIndicator(-1,
                                                           Qt.AscendingOrder)
        except Exception:
            pass
        self._apply_filter()
        return True

    def _rebuild_from_original(self):
        """按 show_result/append_rows 的原始行重建表格（保留列/过滤/可见性）。"""
        cols = self._all_columns or self._columns
        rows = getattr(self, '_orig_rows', [])
        if not cols:
            return
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(rows))
            for ri, row in enumerate(rows):
                for ci in range(len(cols)):
                    val = row[ci] if ci < len(row) else None
                    self.table.setItem(ri, ci, self._make_item(val))
        finally:
            self.table.setUpdatesEnabled(True)
        self.rows_loaded = len(rows)
        self._result_row_count = len(rows)
        self._apply_column_visibility()

    def _apply_column_visibility(self):
        if self._virtual_active:
            for c in range(self.virtual_model.columnCount()):
                self.virtual_view.setColumnHidden(c, c in self._hidden_columns)
            return
        n_cols = self.table.columnCount()
        for c in range(n_cols):
            self.table.setColumnHidden(c, c in self._hidden_columns)

    def visible_columns(self):
        if self._virtual_active:
            return [c for c in range(self.virtual_model.columnCount())
                    if not self.virtual_view.isColumnHidden(c)]
        return [c for c in range(self.table.columnCount())
                if not self.table.isColumnHidden(c)]

    def hide_column(self, section):
        count = self.virtual_model.columnCount() if self._virtual_active \
            else self.table.columnCount()
        if 0 <= section < count:
            self._hidden_columns.add(section)
            if self._virtual_active:
                self.virtual_view.setColumnHidden(section, True)
            else:
                self.table.setColumnHidden(section, True)
            return True
        return False

    def show_column(self, section):
        self._hidden_columns.discard(section)
        count = self.virtual_model.columnCount() if self._virtual_active \
            else self.table.columnCount()
        if 0 <= section < count:
            if self._virtual_active:
                self.virtual_view.setColumnHidden(section, False)
            else:
                self.table.setColumnHidden(section, False)
            return True
        return False

    def show_all_columns(self):
        self._hidden_columns.clear()
        self._apply_column_visibility()
        return True

    def reset_column_visibility(self):
        """恢复默认：全部列可见（并清除列值筛选）。"""
        self.show_all_columns()
        return True

    def set_visible_columns(self, sections):
        n = self.table.columnCount()
        keep = {int(c) for c in sections if 0 <= int(c) < n}
        self._hidden_columns = set(range(n)) - keep
        self._apply_column_visibility()
        return True

    def build_column_visibility_dialog(self, parent=None):
        dlg = QDialog(parent or self)
        dlg.setWindowTitle(i18n.t('result.column_visibility'))
        dlg.resize(320, 360)
        layout = QVBoxLayout(dlg)
        listw = QListWidget()
        for c in range(self.table.columnCount()):
            item = QListWidgetItem(self._column_name(c))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setData(Qt.UserRole, c)
            item.setCheckState(Qt.Unchecked if c in self._hidden_columns
                               else Qt.Checked)
            listw.addItem(item)
        layout.addWidget(listw)
        row = QHBoxLayout()
        show_all = QPushButton(i18n.t('result.show_all'))
        default_btn = QPushButton(i18n.t('result.reset_defaults'))
        box = QDialogButtonBox(QDialogButtonBox.Ok |
                               QDialogButtonBox.Cancel)
        row.addWidget(show_all)
        row.addWidget(default_btn)
        row.addStretch()
        row.addWidget(box)
        layout.addLayout(row)

        def _all():
            for i in range(listw.count()):
                listw.item(i).setCheckState(Qt.Checked)
        show_all.clicked.connect(_all)
        default_btn.clicked.connect(_all)

        def _accept():
            cols = [listw.item(i).data(Qt.UserRole)
                    for i in range(listw.count())
                    if listw.item(i).checkState() == Qt.Checked]
            self.set_visible_columns(cols)
            dlg.accept()
        box.accepted.connect(_accept)
        box.rejected.connect(dlg.reject)
        dlg.column_list = listw
        dlg.show_all_button = show_all
        dlg.reset_button = default_btn
        return dlg

    def column_statistics(self, section):
        """列统计（明确基于当前结果集；数值列才有 min/max/sum/avg）。"""
        if self._virtual_active:
            if not (0 <= section < self.virtual_model.columnCount()):
                return None
            return self.virtual_model.statistics(section)
        n = self.table.rowCount()
        if not (0 <= section < self.table.columnCount()):
            return None
        values, nulls = [], 0
        for r in range(n):
            raw = self._raw_value(r, section)
            if raw is None:
                nulls += 1
                continue
            values.append(raw)
        numeric = []
        for v in values:
            if isinstance(v, bool):
                numeric.append(int(v))
            elif isinstance(v, (int, float)):
                numeric.append(float(v))
            elif isinstance(v, str) and _NUM_RE.match(v.strip()):
                try:
                    numeric.append(float(v.strip()))
                except ValueError:
                    pass
        stats = {
            'column': self._column_name(section),
            'count': n,
            'non_null': len(values),
            'nulls': nulls,
            'unique': len({self._raw_key(v) for v in values}),
            'numeric_count': len(numeric),
            'min': None, 'max': None, 'sum': None, 'avg': None,
            'based_on': '当前已加载结果集（非全表）',
        }
        if numeric:
            stats['min'] = min(numeric)
            stats['max'] = max(numeric)
            stats['sum'] = sum(numeric)
            stats['avg'] = sum(numeric) / len(numeric)
        return stats

    @staticmethod
    def _raw_key(value):
        try:
            hash(value)
            return ('v', value)
        except TypeError:
            return ('r', repr(value))

    def column_stats_text(self, section):
        stats = self.column_statistics(section)
        if not stats:
            return ''
        lines = [
            f"列: {stats['column']}（基于{stats['based_on']}）",
            f"总行数: {stats['count']}  非空: {stats['non_null']}  "
            f"空值: {stats['nulls']}  唯一值: {stats['unique']}",
        ]
        if stats['numeric_count']:
            lines.append(
                f"数值({stats['numeric_count']}): min={stats['min']:g} "
                f"max={stats['max']:g} sum={stats['sum']:g} "
                f"avg={stats['avg']:.4f}")
        else:
            lines.append('数值统计: 无（该列没有可解析的数值）')
        return '\n'.join(lines)

    def distinct_values(self, section, limit=100):
        """当前结果集该列的去重值（最多 limit 项，排序后返回）。"""
        if self._virtual_active:
            if not (0 <= section < self.virtual_model.columnCount()):
                return []
            return self.virtual_model.distinct_values(section, limit)
        if not (0 <= section < self.table.columnCount()):
            return []
        seen, out = set(), []
        for r in range(self.table.rowCount()):
            raw = self._raw_value(r, section)
            text = 'NULL' if raw is None else str(raw)
            if text not in seen:
                seen.add(text)
                out.append(text)
        out.sort(key=str.casefold)
        return out[:max(1, int(limit))]

    def apply_value_filter(self, section, values):
        """按列值列表筛选（基于当前结果集，可与文本过滤叠加）。"""
        col_count = self.virtual_model.columnCount() if self._virtual_active \
            else self.table.columnCount()
        if not (0 <= section < col_count):
            return 0
        vals = [str(v) for v in (values or [])]
        if vals:
            self._value_filters[section] = set(vals)
        else:
            self._value_filters.pop(section, None)
        return self._apply_filter()

    def clear_value_filters(self):
        self._value_filters.clear()
        return self._apply_filter()

    def filter_by_column(self, section, text=''):
        """表头菜单「按本列过滤」：只对该列应用文本过滤。"""
        col_count = self.virtual_model.columnCount() if self._virtual_active \
            else self.table.columnCount()
        if not (0 <= section < col_count):
            return 0
        return self.apply_filter(text=str(text), column=section)

    def build_value_filter_menu(self, section, limit=100, parent=None):
        """值列表筛选菜单（基于当前结果集；超出上限显式提示）。"""
        from PySide6.QtWidgets import QMenu as _QMenu
        menu = _QMenu(parent or self)
        all_values = self.distinct_values(section, limit=10 ** 9)
        shown = all_values[:limit]
        for value in shown:
            act = menu.addAction(value)
            act.triggered.connect(
                lambda _checked=False, v=value: self.apply_value_filter(
                    section, [v]))
        if len(all_values) > limit:
            act = menu.addAction(
                f"…共 {len(all_values)} 个值，仅显示前 {limit} 个（可加文本过滤）")
            act.setEnabled(False)
        menu.addSeparator()
        clear = menu.addAction(i18n.t('result.filter.clear_column'))
        clear.triggered.connect(lambda: self.apply_value_filter(section, []))
        return menu

    def build_header_menu(self, section, parent=None):
        """表头右键菜单：排序/取消、按本列过滤、值列表、隐藏列、列统计。"""
        menu = QMenu(parent or self)
        style = self.style()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_ArrowUp), i18n.t('result.sort.asc'))
        act.triggered.connect(lambda: self.sort_ascending(section))
        act = menu.addAction(
            style.standardIcon(QStyle.SP_ArrowDown), i18n.t('result.sort.desc'))
        act.triggered.connect(lambda: self.sort_descending(section))
        act = menu.addAction(
            style.standardIcon(QStyle.SP_BrowserStop), i18n.t('result.sort.clear'))
        act.triggered.connect(self.clear_sort)
        menu.addSeparator()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileDialogListView),
            i18n.t('result.filter.column'))
        act.triggered.connect(
            lambda: self.filter_by_column(
                section, self.filter_edit.text()))
        value_menu = self.build_value_filter_menu(section)
        value_menu.setIcon(style.standardIcon(QStyle.SP_FileDialogContentsView))
        menu.addMenu(value_menu)
        menu.addSeparator()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileDialogDetailedView),
            i18n.t('result.column.hide'))
        act.triggered.connect(lambda: self.hide_column(section))
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileDialogDetailedView),
            i18n.t('result.column.visibility'))
        act.triggered.connect(self._open_column_visibility_dialog)
        menu.addSeparator()
        act = menu.addAction(
            style.standardIcon(QStyle.SP_FileDialogInfoView), i18n.t('result.stats.title'))
        act.triggered.connect(
            lambda: self._show_column_stats(section))
        return menu

    def _on_header_context_menu(self, pos):
        section = self._header.logicalIndexAt(pos)
        if section < 0:
            return
        self.build_header_menu(section).exec(
            self._header.mapToGlobal(pos))

    def _open_column_visibility_dialog(self):
        dlg = self.build_column_visibility_dialog()
        dlg.exec()
        return dlg

    def _show_column_stats(self, section):
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self, i18n.t('result.stats.title'), self.column_stats_text(section))
        return self.column_statistics(section)

    def cell_detail_text(self, row, col):
        """单元格「值详情」文本（完整值；列类型未知时显式说明）。"""
        if not (0 <= row < self.table.rowCount()
                and 0 <= col < self.table.columnCount()):
            return ''
        raw = self._raw_value(row, col)
        if raw is None:
            value = 'NULL'
        elif isinstance(raw, bytes):
            value = '0x' + raw.hex()
        else:
            value = str(raw)
        byte_len = len(value.encode('utf-8', 'replace'))
        total = (self.virtual_row_count() if self._virtual_active
                 else self.table.rowCount())
        return '\n'.join([
            f'列名: {self._column_name(col)}',
            f'行号: {row + 1} / {total}',
            '类型: 未知（查询结果未携带列类型信息）',
            f'长度: {len(value)} 字符',
            f'UTF-8: {byte_len} 字节',
            '',
            '完整值:',
            value,
        ])

    def row_detail_text(self, row):
        """整行详情（完整值；NULL/bytes 显式表示）。"""
        total = (self.virtual_row_count() if self._virtual_active
                 else self.table.rowCount())
        if not (0 <= row < total):
            return ''
        lines = [
            i18n.t('row.row_info').format(n=row + 1, total=total),
            i18n.t('row.columns').format(n=self.table.columnCount()),
            '',
        ]
        for col in range(self.table.columnCount()):
            raw = self._raw_value(row, col)
            if raw is None:
                value = 'NULL'
            elif isinstance(raw, bytes):
                value = '0x' + raw.hex()
            else:
                value = str(raw)
            lines.append(f'{self._column_name(col)}: {value}')
        return '\n'.join(lines)

    def build_row_detail_dialog(self, row, parent=None):
        dlg = QDialog(parent or self)
        dlg.setWindowTitle(i18n.t('row.detail_title').format(n=row + 1))
        dlg.resize(640, 380)
        layout = QVBoxLayout(dlg)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(self.row_detail_text(row))
        text.setFont(QFont('Consolas', 10))
        layout.addWidget(text)
        rowbar = QHBoxLayout()
        copy_all = QPushButton(i18n.t('row.copy_all'))
        copy_all.clicked.connect(
            lambda: QApplication.clipboard().setText(text.toPlainText()))
        rowbar.addWidget(copy_all)

        def row_values():
            return [self._raw_value(row, col)
                    for col in range(self.table.columnCount())]

        copy_json = QPushButton(i18n.t('row.copy_json'))
        copy_json.clicked.connect(lambda: QApplication.clipboard().setText(
            json.dumps(
                {self._column_name(col): (
                    '0x' + self._raw_value(row, col).hex()
                    if isinstance(self._raw_value(row, col), bytes)
                    else self._raw_value(row, col))
                 for col in range(self.table.columnCount())},
                ensure_ascii=False, indent=2, default=str)))
        rowbar.addWidget(copy_json)

        copy_sql = QPushButton(i18n.t('row.copy_sql'))
        copy_sql.clicked.connect(lambda: QApplication.clipboard().setText(
            ', '.join(self._sql_literal(v) for v in row_values())))
        rowbar.addWidget(copy_sql)
        rowbar.addStretch()
        close_btn = QPushButton(i18n.t('row.close'))
        close_btn.clicked.connect(dlg.accept)
        rowbar.addWidget(close_btn)
        layout.addLayout(rowbar)
        dlg.value_text = text
        self.last_row_detail_dialog = dlg
        return dlg

    def show_row_detail(self, row):
        dlg = self.build_row_detail_dialog(row)
        dlg.exec()
        return dlg

    def _show_current_row_detail(self):
        cell = None
        if self._virtual_active:
            cell = self.virtual_view.currentIndex()
        else:
            cell = self.table.currentIndex()
        if cell is not None and cell.isValid():
            self.show_row_detail(cell.row())

    def build_cell_detail_dialog(self, row, col, parent=None):
        dlg = QDialog(parent or self)
        dlg.setWindowTitle(i18n.t('result.value_detail').format(
            column=self._column_name(col)))
        dlg.resize(560, 320)
        layout = QVBoxLayout(dlg)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(self.cell_detail_text(row, col))
        text.setFont(QFont('Consolas', 10))
        layout.addWidget(text)
        rowbar = QHBoxLayout()
        copy_btn = QPushButton(i18n.t('result.copy_value'))
        value = self._raw_value(row, col)
        value_text = 'NULL' if value is None else str(value)
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(value_text))
        rowbar.addWidget(copy_btn)

        sql_btn = QPushButton(i18n.t('result.copy_sql'))
        sql_btn.setToolTip(i18n.t('result.sql_tip'))
        sql_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(
                self._sql_literal(value)))
        rowbar.addWidget(sql_btn)

        json_btn = QPushButton(i18n.t('result.pretty_json'))
        json_btn.setToolTip(i18n.t('result.json_tip'))
        pretty = None
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                pretty = json.dumps(parsed, ensure_ascii=False, indent=2)
            except Exception:
                pretty = None
        json_btn.setEnabled(pretty is not None)

        def show_pretty():
            if pretty is not None:
                text.setPlainText(pretty)

        json_btn.clicked.connect(show_pretty)
        rowbar.addWidget(json_btn)
        rowbar.addStretch()
        close_btn = QPushButton(i18n.t('result.close'))
        close_btn.clicked.connect(dlg.accept)
        rowbar.addWidget(close_btn)
        layout.addLayout(rowbar)
        dlg.value_text = text
        dlg.copy_button = copy_btn
        dlg.sql_button = sql_btn
        dlg.json_button = json_btn
        self.last_detail_dialog = dlg
        return dlg

    def show_cell_detail(self, row, col):
        dlg = self.build_cell_detail_dialog(row, col)
        dlg.exec()
        return dlg

    def _on_cell_double_clicked(self, row, col):
        self.show_cell_detail(row, col)

