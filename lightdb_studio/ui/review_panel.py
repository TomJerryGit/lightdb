"""SQL 审查面板"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QDialog, QFormLayout, QLineEdit, QTextEdit,
    QDialogButtonBox, QMessageBox, QTabWidget, QLabel, QComboBox,
    QSplitter, QPlainTextEdit
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from datetime import datetime

from ..core.review_workflow import ReviewWorkflow, ReviewRequest
from ..utils.i18n import i18n


class ReviewSubmitDialog(QDialog):
    def __init__(self, sql: str, connection: str = '',
                 database: str = '', parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('review.title'))
        self.resize(640, 520)
        self._build_ui(sql, connection, database)

    def _build_ui(self, sql, conn, db):
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText(
            i18n.t('review.title_placeholder'))
        form.addRow(i18n.t('review.title_label'), self.title_edit)

        self.conn_edit = QLineEdit(conn)
        form.addRow(i18n.t('review.conn'), self.conn_edit)

        self.db_edit = QLineEdit(db)
        form.addRow(i18n.t('review.db'), self.db_edit)

        self.reason_edit = QTextEdit()
        self.reason_edit.setMaximumHeight(80)
        self.reason_edit.setPlaceholderText(
            i18n.t('review.reason_placeholder'))
        form.addRow(i18n.t('review.reason'), self.reason_edit)
        layout.addLayout(form)

        layout.addWidget(QLabel(i18n.t('review.sql')))
        self.sql_edit = QTextEdit()
        self.sql_edit.setFont(QFont("Consolas", 10))
        self.sql_edit.setPlainText(sql)
        layout.addWidget(self.sql_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(
            i18n.t('review.submit'))
        buttons.button(QDialogButtonBox.Cancel).setText(
            i18n.t('review.cancel'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        return {
            'title': self.title_edit.text().strip() or '未命名请求',
            'sql': self.sql_edit.toPlainText().strip(),
            'connection': self.conn_edit.text().strip(),
            'database': self.db_edit.text().strip(),
            'reason': self.reason_edit.toPlainText().strip(),
        }


class ReviewPanel(QWidget):
    """审查面板"""

    execute_approved = Signal(str)   # 允许执行的 SQL

    def __init__(self, workflow: ReviewWorkflow, conn_getter=None,
                 parent=None):
        super().__init__(parent)
        self.workflow = workflow
        self.conn_getter = conn_getter
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Tab
        self.tabs = QTabWidget()

        # Tab1: 待审查
        pending_w = QWidget()
        pl = QVBoxLayout(pending_w)

        self.pending_table = QTableWidget()
        self.pending_table.setColumnCount(5)
        self.pending_table.setHorizontalHeaderLabels([
            'ID', i18n.t('review.col_title'),
            i18n.t('review.col_submitter'), i18n.t('review.col_time'),
            i18n.t('review.col_action')])
        self.pending_table.setColumnWidth(0, 100)
        self.pending_table.setColumnWidth(1, 240)
        self.pending_table.setColumnWidth(2, 100)
        self.pending_table.setColumnWidth(3, 150)
        self.pending_table.horizontalHeader().setStretchLastSection(True)
        self.pending_table.itemSelectionChanged.connect(
            self._on_pending_select)
        pl.addWidget(self.pending_table)

        # SQL 详情
        pl.addWidget(QLabel(i18n.t('review.sql_detail')))
        self.pending_sql = QPlainTextEdit()
        self.pending_sql.setReadOnly(True)
        self.pending_sql.setFont(QFont("Consolas", 10))
        self.pending_sql.setMaximumHeight(120)
        pl.addWidget(self.pending_sql)

        # 操作
        op_row = QHBoxLayout()
        approve_btn = QPushButton(f"✅ {i18n.t('review.approve')}")
        approve_btn.clicked.connect(self._approve)
        op_row.addWidget(approve_btn)

        reject_btn = QPushButton(f"❌ {i18n.t('review.reject')}")
        reject_btn.clicked.connect(self._reject)
        op_row.addWidget(reject_btn)

        op_row.addStretch()
        refresh_btn = QPushButton(f"🔄 {i18n.t('review.refresh')}")
        refresh_btn.clicked.connect(self.refresh)
        op_row.addWidget(refresh_btn)
        pl.addLayout(op_row)

        self.tabs.addTab(pending_w, i18n.t('review.pending_tab'))

        # Tab2: 已批准
        approved_w = QWidget()
        al = QVBoxLayout(approved_w)

        self.approved_table = QTableWidget()
        self.approved_table.setColumnCount(5)
        self.approved_table.setHorizontalHeaderLabels([
            'ID', i18n.t('review.col_title'),
            i18n.t('review.col_reviewer'), i18n.t('review.col_review_time'),
            i18n.t('review.col_action')])
        self.approved_table.setColumnWidth(0, 100)
        self.approved_table.setColumnWidth(1, 240)
        self.approved_table.horizontalHeader().setStretchLastSection(True)
        self.approved_table.itemSelectionChanged.connect(
            self._on_approved_select)
        al.addWidget(self.approved_table)

        al.addWidget(QLabel('SQL:'))
        self.approved_sql = QPlainTextEdit()
        self.approved_sql.setReadOnly(True)
        self.approved_sql.setFont(QFont("Consolas", 10))
        self.approved_sql.setMaximumHeight(120)
        al.addWidget(self.approved_sql)

        run_btn = QPushButton(f"▶ {i18n.t('review.execute')}")
        run_btn.clicked.connect(self._execute_approved)
        al.addWidget(run_btn)

        self.tabs.addTab(approved_w, i18n.t('review.approved_tab'))

        # Tab3: 全部历史
        hist_w = QWidget()
        hl = QVBoxLayout(hist_w)

        self.hist_table = QTableWidget()
        self.hist_table.setColumnCount(6)
        self.hist_table.setHorizontalHeaderLabels([
            'ID', i18n.t('review.col_title'), i18n.t('review.col_status'),
            i18n.t('review.col_submitter'), i18n.t('review.col_reviewer'),
            i18n.t('review.col_time')])
        self.hist_table.setColumnWidth(0, 100)
        self.hist_table.setColumnWidth(1, 200)
        self.hist_table.setColumnWidth(2, 90)
        self.hist_table.horizontalHeader().setStretchLastSection(True)
        hl.addWidget(self.hist_table)

        self.tabs.addTab(hist_w, i18n.t('review.history_tab'))

        layout.addWidget(self.tabs)

    # ==================== 刷新 ====================

    def refresh(self):
        self._refresh_pending()
        self._refresh_approved()
        self._refresh_history()

    def _refresh_pending(self):
        pending = self.workflow.list_all('pending')
        self.pending_table.setRowCount(len(pending))
        for r, req in enumerate(pending):
            self.pending_table.setItem(r, 0, QTableWidgetItem(req.id))
            self.pending_table.setItem(r, 1, QTableWidgetItem(req.title))
            self.pending_table.setItem(r, 2, QTableWidgetItem(req.submitter))
            ts = datetime.fromtimestamp(
                req.submitted_at).strftime('%m-%d %H:%M:%S')
            self.pending_table.setItem(r, 3, QTableWidgetItem(ts))
            self.pending_table.setItem(
                r, 4, QTableWidgetItem(req.connection or '-'))

    def _refresh_approved(self):
        approved = self.workflow.list_all('approved')
        self.approved_table.setRowCount(len(approved))
        for r, req in enumerate(approved):
            self.approved_table.setItem(r, 0, QTableWidgetItem(req.id))
            self.approved_table.setItem(r, 1, QTableWidgetItem(req.title))
            self.approved_table.setItem(r, 2, QTableWidgetItem(req.reviewer))
            ts = datetime.fromtimestamp(
                req.reviewed_at).strftime('%m-%d %H:%M:%S')
            self.approved_table.setItem(r, 3, QTableWidgetItem(ts))
            self.approved_table.setItem(
                r, 4, QTableWidgetItem(req.connection or '-'))

    def _refresh_history(self):
        all_reqs = self.workflow.list_all()
        self.hist_table.setRowCount(len(all_reqs))
        for r, req in enumerate(all_reqs):
            self.hist_table.setItem(r, 0, QTableWidgetItem(req.id))
            self.hist_table.setItem(r, 1, QTableWidgetItem(req.title))

            status_item = QTableWidgetItem(req.status)
            colors = {
                'pending': '#dcdcaa',
                'approved': '#89d185',
                'rejected': '#f48771',
                'executed': '#569cd6',
                'cancelled': '#969696',
            }
            status_item.setForeground(
                QColor(colors.get(req.status, '#d4d4d4')))
            self.hist_table.setItem(r, 2, status_item)

            self.hist_table.setItem(r, 3, QTableWidgetItem(req.submitter))
            self.hist_table.setItem(r, 4, QTableWidgetItem(req.reviewer))

            ts = datetime.fromtimestamp(
                req.submitted_at).strftime('%m-%d %H:%M')
            self.hist_table.setItem(r, 5, QTableWidgetItem(ts))

    # ==================== 交互 ====================

    def _on_pending_select(self):
        r = self.pending_table.currentRow()
        if r < 0:
            return
        req_id = self.pending_table.item(r, 0).text()
        req = self.workflow.get(req_id)
        if req:
            self.pending_sql.setPlainText(
                f"说明: {req.reason}\n\n{req.sql}")

    def _on_approved_select(self):
        r = self.approved_table.currentRow()
        if r < 0:
            return
        req_id = self.approved_table.item(r, 0).text()
        req = self.workflow.get(req_id)
        if req:
            self.approved_sql.setPlainText(req.sql)

    def _approve(self):
        r = self.pending_table.currentRow()
        if r < 0:
            return
        req_id = self.pending_table.item(r, 0).text()

        comment, ok = self._ask_comment("批准意见")
        if not ok:
            return

        if self.workflow.approve(req_id, 'admin', comment):
            QMessageBox.information(self, i18n.t('msg.title.success'), i18n.t('msg.approved'))
            self.refresh()

    def _reject(self):
        r = self.pending_table.currentRow()
        if r < 0:
            return
        req_id = self.pending_table.item(r, 0).text()

        comment, ok = self._ask_comment("拒绝原因")
        if not ok:
            return

        if self.workflow.reject(req_id, 'admin', comment):
            QMessageBox.information(self, i18n.t('msg.title.success'), i18n.t('msg.rejected'))
            self.refresh()

    def _ask_comment(self, title):
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(400, 200)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(f"{title}:"))
        edit = QTextEdit()
        layout.addWidget(edit)
        btns = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        layout.addWidget(btns)
        if dlg.exec() == QDialog.Accepted:
            return edit.toPlainText().strip(), True
        return '', False

    def _execute_approved(self):
        r = self.approved_table.currentRow()
        if r < 0:
            return
        req_id = self.approved_table.item(r, 0).text()
        req = self.workflow.get(req_id)
        if not req:
            return

        conn = self.conn_getter() if self.conn_getter else None
        if conn is None:
            QMessageBox.warning(self, i18n.t('msg.title.info'), i18n.t('msg.no_connection'))
            return

        ret = QMessageBox.question(
            self, i18n.t('msg.title.confirm'),
            i18n.t('msg.execute_review_confirm').format(
                conn=req.connection, sql=req.sql[:300]))
        if ret != QMessageBox.Yes:
            return

        try:
            up = req.sql.strip().upper().rstrip(';')
            if up.startswith(('SELECT', 'SHOW', 'DESC', 'EXPLAIN', 'WITH')):
                cols, rows = conn.query(req.sql)
                QMessageBox.information(
                    self, i18n.t('msg.title.success'),
                    i18n.t('msg.query_returned_rows').format(n=len(rows)))
            else:
                rows, err = conn.execute(req.sql)
                if err:
                    raise RuntimeError(err)
                QMessageBox.information(
                    self, i18n.t('msg.title.success'),
                    i18n.t('msg.affected_rows').format(n=rows))

            self.workflow.mark_executed(req_id, True)
            self.refresh()
            self.execute_approved.emit(req.sql)
        except Exception as e:
            self.workflow.mark_executed(req_id, False, str(e))
            QMessageBox.critical(self, i18n.t('msg.title.failure'), str(e))
            self.refresh()