"""审计日志查看器"""
import time
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QDialogButtonBox, QLabel, QLineEdit, QComboBox,
    QDateTimeEdit, QCheckBox, QMessageBox, QFileDialog, QTextEdit,
    QSplitter, QWidget
)
from PySide6.QtCore import Qt, QDateTime
from PySide6.QtGui import QColor, QFont
from datetime import datetime
from ..utils.i18n import i18n
from .state_views import EmptyStateLabel, ErrorStateLabel
from .a11y import apply_form_accessible_names


class AuditViewer(QDialog):
    def __init__(self, conn_getter, parent=None):
        super().__init__(parent)
        self.conn_getter = conn_getter
        self.records = []
        self.filtered = []
        self.setWindowTitle(i18n.t('audit.title'))
        self.resize(1100, 720)
        self._build_ui()
        apply_form_accessible_names(self)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # 过滤栏
        filter_bar = QHBoxLayout()

        filter_bar.addWidget(QLabel(i18n.t('audit.user')))
        self.user_combo = QComboBox()
        self.user_combo.setEditable(True)
        self.user_combo.setMinimumWidth(120)
        filter_bar.addWidget(self.user_combo)

        filter_bar.addWidget(QLabel(i18n.t('audit.action')))
        self.cmd_combo = QComboBox()
        self.cmd_combo.setEditable(True)
        self.cmd_combo.addItems([
            i18n.t('audit.all'), 'SELECT', 'INSERT', 'UPDATE', 'DELETE',
            'CREATE TABLE', 'DROP TABLE', 'GRANT', 'REVOKE'])
        self.cmd_combo.setMinimumWidth(140)
        filter_bar.addWidget(self.cmd_combo)

        filter_bar.addWidget(QLabel(i18n.t('audit.keyword')))
        self.kw_edit = QLineEdit()
        self.kw_edit.setPlaceholderText(
            i18n.t('audit.search_placeholder'))
        self.kw_edit.setMinimumWidth(180)
        filter_bar.addWidget(self.kw_edit)

        self.only_fail_check = QCheckBox(i18n.t('audit.fail_only'))
        filter_bar.addWidget(self.only_fail_check)

        apply_btn = QPushButton(f"🔍 {i18n.t('audit.filter')}")
        apply_btn.clicked.connect(self._apply_filter)
        filter_bar.addWidget(apply_btn)

        clear_btn = QPushButton(i18n.t('audit.clear'))
        clear_btn.clicked.connect(self._clear_filter)
        filter_bar.addWidget(clear_btn)
        filter_bar.addStretch()
        layout.addLayout(filter_bar)

        # 按钮行
        btn_row = QHBoxLayout()
        load_btn = QPushButton(f"🔄 {i18n.t('audit.load')}")
        load_btn.clicked.connect(self._load)
        btn_row.addWidget(load_btn)

        export_btn = QPushButton(f"📤 {i18n.t('audit.export_csv')}")
        export_btn.clicked.connect(self._export_csv)
        btn_row.addWidget(export_btn)

        export_html_btn = QPushButton(f"📄 {i18n.t('audit.export_html')}")
        export_html_btn.clicked.connect(self._export_html)
        btn_row.addWidget(export_html_btn)
        btn_row.addStretch()

        self.count_label = QLabel(i18n.t('audit.records'))
        self.count_label.setStyleSheet("color: #969696;")
        btn_row.addWidget(self.count_label)
        layout.addLayout(btn_row)

        # 主表格
        splitter = QSplitter(Qt.Vertical)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            i18n.t('audit.col_time'), i18n.t('audit.col_user'),
            i18n.t('audit.col_action'), i18n.t('audit.col_elapsed'),
            i18n.t('audit.col_result'), 'SQL', i18n.t('audit.col_error')])
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 100)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 80)
        self.table.setColumnWidth(4, 60)
        self.table.setColumnWidth(5, 400)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._on_select)
        table_wrap = QWidget()
        table_layout = QVBoxLayout(table_wrap)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.addWidget(self.table)
        self.empty_hint = EmptyStateLabel(i18n.t('audit.empty'))
        self.empty_hint.setVisible(False)
        table_layout.addWidget(self.empty_hint)
        self.error_hint = ErrorStateLabel('')
        self.error_hint.setVisible(False)
        table_layout.addWidget(self.error_hint)
        splitter.addWidget(table_wrap)

        # 详情
        detail_w = QWidget()
        dl = QVBoxLayout(detail_w)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(QLabel(i18n.t('audit.detail')))
        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setFont(QFont("Consolas", 10))
        dl.addWidget(self.detail)
        splitter.addWidget(detail_w)

        splitter.setSizes([500, 200])
        layout.addWidget(splitter)

        close_btn = QDialogButtonBox(QDialogButtonBox.Close)
        close_btn.rejected.connect(self.reject)
        layout.addWidget(close_btn)

    def _load(self):
        conn = self.conn_getter()
        if conn is None:
            self._show_error(i18n.t('msg.select_connection'))
            return

        try:
            cols, rows = conn.query("SHOW AUDIT LOG")
        except Exception as e:
            self._show_error(
                i18n.t('msg.audit_unavailable').format(error=e))
            return
        self.error_hint.setVisible(False)

        # 转换
        self.records = []
        for r in rows:
            # 兼容不同字段顺序
            rec = {
                'ts': r[0] if len(r) > 0 else 0,
                'user': r[1] if len(r) > 1 else '',
                'cmd': r[2] if len(r) > 2 else '',
                'success': r[3] if len(r) > 3 else 'YES',
                'elapsed': r[4] if len(r) > 4 else 0,
                'sql': r[5] if len(r) > 5 else '',
                'error': r[6] if len(r) > 6 else '',
            }
            self.records.append(rec)

        # 填充用户下拉
        users = sorted({r['user'] for r in self.records})
        self.user_combo.clear()
        self.user_combo.addItem(i18n.t('audit.all'))
        self.user_combo.addItems(users)

        self._apply_filter()

    def _show_error(self, text: str):
        """加载失败内嵌显示，不弹 QMessageBox；错误可被读屏/测试读取。"""
        self.error_hint.setText(text)
        self.error_hint.setAccessibleName(
            text or i18n.t('msg.unknown_error'))
        self.error_hint.setVisible(True)
        self.empty_hint.setVisible(False)

    def _apply_filter(self):
        user = self.user_combo.currentText().strip()
        cmd = self.cmd_combo.currentText().strip()
        kw = self.kw_edit.text().strip().lower()
        only_fail = self.only_fail_check.isChecked()

        self.filtered = []
        for r in self.records:
            if user and user != i18n.t('audit.all') \
                    and user.lower() != r['user'].lower():
                continue
            if cmd and cmd != i18n.t('audit.all') \
                    and cmd.upper() != r['cmd'].upper():
                continue
            if kw and kw not in str(r['sql']).lower():
                continue
            if only_fail and r['success'] != 'NO':
                continue
            self.filtered.append(r)

        self._refresh_table()
        self.count_label.setText(
            i18n.t('audit.showing').format(
                shown=len(self.filtered), total=len(self.records)))

    def _clear_filter(self):
        self.user_combo.setCurrentIndex(0)
        self.cmd_combo.setCurrentIndex(0)
        self.kw_edit.clear()
        self.only_fail_check.setChecked(False)
        self._apply_filter()

    def _refresh_table(self):
        self.table.setRowCount(len(self.filtered))
        self.empty_hint.setVisible(not self.filtered)
        for r, rec in enumerate(self.filtered):
            # 时间
            ts = rec['ts']
            try:
                if isinstance(ts, (int, float)):
                    tstr = datetime.fromtimestamp(ts).strftime(
                        '%Y-%m-%d %H:%M:%S')
                else:
                    tstr = str(ts)
            except Exception:
                tstr = str(ts)
            self.table.setItem(r, 0, QTableWidgetItem(tstr))

            self.table.setItem(r, 1, QTableWidgetItem(str(rec['user'])))
            self.table.setItem(r, 2, QTableWidgetItem(str(rec['cmd'])))

            try:
                el = f"{float(rec['elapsed']):.2f}"
            except (ValueError, TypeError):
                el = str(rec['elapsed'])
            self.table.setItem(r, 3, QTableWidgetItem(el))

            success = rec['success'] in ('YES', 1, True, 'success')
            item = QTableWidgetItem('✓' if success else '✗')
            item.setForeground(
                QColor("#89d185") if success else QColor("#f48771"))
            self.table.setItem(r, 4, item)

            sql_item = QTableWidgetItem(str(rec['sql'])[:200])
            self.table.setItem(r, 5, sql_item)

            err_item = QTableWidgetItem(str(rec['error'])[:100])
            if rec['error']:
                err_item.setForeground(QColor("#f48771"))
            self.table.setItem(r, 6, err_item)

    def _on_select(self):
        r = self.table.currentRow()
        if r < 0 or r >= len(self.filtered):
            return
        rec = self.filtered[r]
        lines = [
            f"时间: {rec['ts']}",
            f"用户: {rec['user']}",
            f"操作: {rec['cmd']}",
            f"耗时: {rec['elapsed']} ms",
            f"结果: {rec['success']}",
            f"",
            f"SQL:",
            f"{rec['sql']}",
        ]
        if rec['error']:
            lines.append(f"\n错误:\n{rec['error']}")
        self.detail.setPlainText('\n'.join(lines))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出审计日志", "audit.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        try:
            with open(path, 'w', encoding='utf-8-sig', newline='') as f:
                w = csv.writer(f)
                w.writerow(['时间', '用户', '操作', '耗时(ms)',
                            '结果', 'SQL', i18n.t('audit.col_error')])
                for rec in self.filtered:
                    w.writerow([rec['ts'], rec['user'], rec['cmd'],
                                rec['elapsed'], rec['success'],
                                rec['sql'], rec['error']])
            QMessageBox.information(self, i18n.t('msg.title.success'), i18n.t('msg.exported_count').format(n=len(self.filtered)))
        except Exception as e:
            QMessageBox.critical(self, i18n.t('msg.title.failure'), str(e))

    def _export_html(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出审计报告", "audit.html", "HTML (*.html)")
        if not path:
            return

        from ..core.reports import ReportEngine
        engine = ReportEngine()
        cols = ['时间', '用户', '操作', '耗时(ms)', '结果', 'SQL', i18n.t('audit.col_error')]
        rows = []
        for rec in self.filtered:
            rows.append([rec['ts'], rec['user'], rec['cmd'],
                         rec['elapsed'], rec['success'],
                         rec['sql'], rec['error']])
        try:
            engine.export_html(cols, rows, path, title="审计日志报告")
            QMessageBox.information(self, i18n.t('msg.title.success'), i18n.t('msg.exported_to').format(path=path))
        except Exception as e:
            QMessageBox.critical(self, i18n.t('msg.title.failure'), str(e))