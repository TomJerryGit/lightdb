"""任务调度面板"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QDialogButtonBox, QFormLayout, QLineEdit, QComboBox,
    QSpinBox, QCheckBox, QMessageBox, QTabWidget, QWidget, QLabel,
    QTextEdit, QListWidget, QListWidgetItem, QGroupBox, QTimeEdit,
    QFileDialog,
)
from PySide6.QtCore import Qt, QTime
from PySide6.QtGui import QColor, QFont
from datetime import datetime

from ..core.scheduler import Scheduler, ScheduledJob
from ..utils.i18n import i18n


from .ui_fit import FitToScreenMixin
class JobEditorDialog(FitToScreenMixin, QDialog):
    def __init__(self, job: ScheduledJob = None, conn_names=None,
                 report_names=None, parent=None):
        super().__init__(parent)
        self.job = job or ScheduledJob()
        self.conn_names = conn_names or []
        self.report_names = report_names or []
        self.setWindowTitle(
            i18n.t('sched.edit_job') if job else i18n.t('sched.new_job'))
        self.resize(640, 620)
        self._build_ui()
        self._fill()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.name_edit = QLineEdit()
        form.addRow(i18n.t('sched.task_name'), self.name_edit)

        self.type_combo = QComboBox()
        self.type_combo.addItems([
            i18n.t('sched.run_sql'), i18n.t('sched.generate_report'),
            i18n.t('sched.backup_group')])
        self.type_combo.currentIndexChanged.connect(self._on_type_change)
        form.addRow(i18n.t('sched.task_type'), self.type_combo)

        self.conn_combo = QComboBox()
        self.conn_combo.setEditable(True)
        self.conn_combo.addItems(self.conn_names)
        form.addRow(i18n.t('sched.connection'), self.conn_combo)

        self.db_edit = QLineEdit()
        form.addRow(i18n.t('sched.database'), self.db_edit)

        layout.addLayout(form)

        # SQL / 报表
        self.sql_label = QLabel("SQL:")
        layout.addWidget(self.sql_label)
        self.sql_edit = QTextEdit()
        self.sql_edit.setFont(QFont("Consolas", 10))
        self.sql_edit.setMaximumHeight(120)
        layout.addWidget(self.sql_edit)

        self.report_label = QLabel(i18n.t('sched.report'))
        layout.addWidget(self.report_label)
        self.report_combo = QComboBox()
        self.report_combo.addItems(self.report_names)
        layout.addWidget(self.report_combo)

        self.backup_group = QGroupBox(i18n.t('sched.backup_group'))
        bg = QFormLayout(self.backup_group)
        self.backup_data_edit = QLineEdit()
        self.backup_data_edit.setPlaceholderText(
            i18n.t('sched.data_placeholder'))
        data_row = QHBoxLayout()
        data_row.addWidget(self.backup_data_edit)
        data_btn = QPushButton(i18n.t('sched.browse'))
        data_btn.clicked.connect(self._browse_backup_data)
        data_row.addWidget(data_btn)
        bg.addRow(i18n.t('sched.backup_data'), data_row)
        self.backup_root_edit = QLineEdit()
        self.backup_root_edit.setPlaceholderText(
            i18n.t('sched.root_placeholder'))
        root_row = QHBoxLayout()
        root_row.addWidget(self.backup_root_edit)
        root_btn = QPushButton(i18n.t('sched.browse'))
        root_btn.clicked.connect(self._browse_backup_root)
        root_row.addWidget(root_btn)
        bg.addRow(i18n.t('sched.backup_root'), root_row)
        self.backup_action_combo = QComboBox()
        self.backup_action_combo.addItems([
            i18n.t('sched.backup_init'), i18n.t('sched.backup_incr')])
        bg.addRow(i18n.t('sched.backup_action'), self.backup_action_combo)
        self.backup_keep_spin = QSpinBox()
        self.backup_keep_spin.setRange(1, 1000)
        self.backup_keep_spin.setValue(7)
        self.backup_keep_spin.setSuffix(i18n.t('sched.seg_suffix'))
        bg.addRow(i18n.t('sched.keep_increments'), self.backup_keep_spin)
        self.backup_keep_chains_spin = QSpinBox()
        self.backup_keep_chains_spin.setRange(1, 1000)
        self.backup_keep_chains_spin.setValue(10)
        self.backup_keep_chains_spin.setSuffix(
            i18n.t('sched.chain_suffix'))
        bg.addRow(i18n.t('sched.keep_chains'),
                  self.backup_keep_chains_spin)
        layout.addWidget(self.backup_group)

        # 触发
        trigger_group = QGroupBox(i18n.t('sched.trigger_group'))
        tg = QFormLayout(trigger_group)

        self.trigger_combo = QComboBox()
        self.trigger_combo.addItems([
            i18n.t('sched.trigger.once'), i18n.t('sched.trigger.interval'),
            i18n.t('sched.trigger.daily'), i18n.t('sched.trigger.weekly'),
            i18n.t('sched.trigger.monthly')])
        self.trigger_combo.currentIndexChanged.connect(
            self._on_trigger_change)
        tg.addRow(i18n.t('sched.frequency'), self.trigger_combo)

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setTime(QTime(9, 0))
        tg.addRow(i18n.t('sched.time'), self.time_edit)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(10, 86400 * 30)
        self.interval_spin.setValue(3600)
        self.interval_spin.setSuffix(i18n.t('sched.seconds_suffix'))
        tg.addRow(i18n.t('sched.interval_seconds'), self.interval_spin)

        self.day_combo = QComboBox()
        self.day_combo.addItems([
            i18n.t(f'sched.weekday.{key}') for key in
            ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')])
        tg.addRow(i18n.t('sched.week'), self.day_combo)

        self.month_spin = QSpinBox()
        self.month_spin.setRange(1, 28)
        self.month_spin.setValue(1)
        tg.addRow(i18n.t('sched.month_day'), self.month_spin)

        layout.addWidget(trigger_group)

        # 导出
        exp_group = QGroupBox(i18n.t('sched.export_group'))
        self.exp_group = exp_group
        eg = QFormLayout(exp_group)
        self.exp_format = QComboBox()
        self.exp_format.addItems([
            i18n.t('sched.export_none'), 'CSV', 'Excel', 'HTML'])
        eg.addRow(i18n.t('sched.format'), self.exp_format)
        layout.addWidget(exp_group)

        # 高级
        adv_group = QGroupBox(i18n.t('sched.advanced'))
        ag = QFormLayout(adv_group)
        self.enabled_check = QCheckBox(i18n.t('sched.enabled'))
        self.enabled_check.setChecked(True)
        ag.addRow("", self.enabled_check)

        self.retries_spin = QSpinBox()
        self.retries_spin.setRange(0, 5)
        ag.addRow(i18n.t('sched.retries'), self.retries_spin)
        layout.addWidget(adv_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(i18n.t('sched.save'))
        buttons.button(QDialogButtonBox.Cancel).setText(
            i18n.t('sched.cancel'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._on_type_change()

    def _fill(self):
        j = self.job
        self.name_edit.setText(j.name)
        idx = {'sql': 0, 'report': 1, 'backup': 2}.get(j.job_type, 0)
        self.type_combo.setCurrentIndex(idx)
        self.conn_combo.setCurrentText(j.connection)
        self.db_edit.setText(j.database)
        self.sql_edit.setPlainText(j.sql)
        if j.report_template:
            ri = self.report_combo.findText(j.report_template)
            if ri >= 0:
                self.report_combo.setCurrentIndex(ri)
        self.backup_data_edit.setText(j.backup_data_dir)
        self.backup_root_edit.setText(j.backup_root)
        self.backup_action_combo.setCurrentIndex(
            1 if j.backup_action == 'incr' else 0)
        self.backup_keep_spin.setValue(int(j.backup_keep or 7))
        self.backup_keep_chains_spin.setValue(
            int(j.backup_keep_chains or 10))

        # 触发
        trigger_map = {'once': 0, 'interval': 1,
                       'daily': 2, 'weekly': 3, 'monthly': 4}
        self.trigger_combo.setCurrentIndex(
            trigger_map.get(j.trigger, 2))

        if j.time_of_day:
            try:
                h, m = j.time_of_day.split(':')
                self.time_edit.setTime(QTime(int(h), int(m)))
            except Exception:
                pass
        if j.interval_seconds:
            self.interval_spin.setValue(j.interval_seconds)
        self.day_combo.setCurrentIndex(j.day_of_week)
        self.month_spin.setValue(j.day_of_month or 1)

        fmt_map = {'': 0, 'csv': 1, 'excel': 2, 'html': 3}
        self.exp_format.setCurrentIndex(
            fmt_map.get(j.export_format, 0))

        self.enabled_check.setChecked(j.enabled)
        self.retries_spin.setValue(j.max_retries)

        self._on_trigger_change()

    def _on_type_change(self):
        idx = self.type_combo.currentIndex()
        is_sql = idx == 0
        is_report = idx == 1
        is_backup = idx == 2
        self.sql_label.setVisible(is_sql)
        self.sql_edit.setVisible(is_sql)
        self.report_label.setVisible(is_report)
        self.report_combo.setVisible(is_report)
        self.backup_group.setVisible(is_backup)
        self.exp_group.setVisible(not is_backup)

    def _browse_backup_data(self):
        path = QFileDialog.getExistingDirectory(
            self, i18n.t('sched.backup_data'), self.backup_data_edit.text())
        if path:
            self.backup_data_edit.setText(path)

    def _browse_backup_root(self):
        path = QFileDialog.getExistingDirectory(
            self, i18n.t('sched.backup_root'), self.backup_root_edit.text())
        if path:
            self.backup_root_edit.setText(path)

    def _on_trigger_change(self):
        idx = self.trigger_combo.currentIndex()
        self.time_edit.setVisible(idx in (2, 3, 4))
        self.interval_spin.setVisible(idx == 1)
        self.day_combo.setVisible(idx == 3)
        self.month_spin.setVisible(idx == 4)

    def get_job(self) -> ScheduledJob:
        j = self.job

        j.name = self.name_edit.text().strip()
        j.job_type = ['sql', 'report', 'backup'][
            self.type_combo.currentIndex()]
        j.connection = self.conn_combo.currentText().strip()
        j.database = self.db_edit.text().strip()
        j.sql = self.sql_edit.toPlainText().strip()
        j.report_template = self.report_combo.currentText().strip()
        j.backup_data_dir = self.backup_data_edit.text().strip()
        j.backup_root = self.backup_root_edit.text().strip()
        j.backup_action = (
            'incr' if self.backup_action_combo.currentIndex() == 1 else 'init')
        j.backup_keep = self.backup_keep_spin.value()
        j.backup_keep_chains = self.backup_keep_chains_spin.value()

        trigger_map = ['once', 'interval', 'daily', 'weekly', 'monthly']
        j.trigger = trigger_map[self.trigger_combo.currentIndex()]

        t = self.time_edit.time()
        j.time_of_day = f"{t.hour():02d}:{t.minute():02d}"
        j.interval_seconds = self.interval_spin.value()
        j.day_of_week = self.day_combo.currentIndex()
        j.day_of_month = self.month_spin.value()

        fmt_map = ['', 'csv', 'excel', 'html']
        j.export_format = fmt_map[self.exp_format.currentIndex()]

        j.enabled = self.enabled_check.isChecked()
        j.max_retries = self.retries_spin.value()

        if j.trigger == 'once':
            import time
            j.run_at = time.time() + 5  # 5 秒后执行

        return j


class SchedulerPanel(FitToScreenMixin, QDialog):
    def __init__(self, scheduler: Scheduler, conn_names=None,
                 report_names=None, parent=None):
        super().__init__(parent)
        self.scheduler = scheduler
        self.conn_names = conn_names or []
        self.report_names = report_names or []
        self.setWindowTitle(i18n.t('sched.title'))
        self.resize(940, 620)
        self._build_ui()
        self._refresh()
        self.scheduler.add_callback(self._on_job_executed)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        tabs = QTabWidget()

        # Tab1: 任务列表
        jobs_widget = QWidget()
        jl = QVBoxLayout(jobs_widget)

        self.jobs_table = QTableWidget()
        self.jobs_table.setColumnCount(7)
        self.jobs_table.setHorizontalHeaderLabels([
            i18n.t('sched.col.status'), i18n.t('sched.col.name'),
            i18n.t('sched.col.type'), i18n.t('sched.col.frequency'),
            i18n.t('sched.col.next'), i18n.t('sched.col.last'),
            i18n.t('sched.col.runs')])
        self.jobs_table.setColumnWidth(0, 60)
        self.jobs_table.setColumnWidth(1, 180)
        self.jobs_table.setColumnWidth(2, 80)
        self.jobs_table.setColumnWidth(3, 130)
        self.jobs_table.setColumnWidth(4, 160)
        self.jobs_table.setColumnWidth(5, 100)
        self.jobs_table.horizontalHeader().setStretchLastSection(True)
        self.jobs_table.doubleClicked.connect(self._edit_job)
        jl.addWidget(self.jobs_table)

        row = QHBoxLayout()
        add_btn = QPushButton(i18n.t('sched.new'))
        add_btn.clicked.connect(self._add_job)
        row.addWidget(add_btn)

        edit_btn = QPushButton(i18n.t('sched.edit'))
        edit_btn.clicked.connect(self._edit_job)
        row.addWidget(edit_btn)

        del_btn = QPushButton(i18n.t('sched.delete'))
        del_btn.clicked.connect(self._del_job)
        row.addWidget(del_btn)

        toggle_btn = QPushButton(i18n.t('sched.toggle'))
        toggle_btn.clicked.connect(self._toggle_job)
        row.addWidget(toggle_btn)

        run_btn = QPushButton(i18n.t('sched.run_now'))
        run_btn.clicked.connect(self._run_now)
        row.addWidget(run_btn)
        row.addStretch()

        refresh_btn = QPushButton(i18n.t('sched.refresh'))
        refresh_btn.clicked.connect(self._refresh)
        row.addWidget(refresh_btn)
        jl.addLayout(row)

        tabs.addTab(jobs_widget, i18n.t('sched.tab.jobs'))

        # Tab2: 执行历史
        hist_widget = QWidget()
        hl = QVBoxLayout(hist_widget)

        self.hist_list = QListWidget()
        self.hist_list.setFont(QFont("Consolas", 9))
        hl.addWidget(self.hist_list)

        hist_row = QHBoxLayout()
        ref_hist_btn = QPushButton(i18n.t('sched.refresh'))
        ref_hist_btn.clicked.connect(self._refresh_history)
        hist_row.addWidget(ref_hist_btn)
        clear_hist_btn = QPushButton(i18n.t('sched.clear_history'))
        clear_hist_btn.clicked.connect(self._clear_history)
        hist_row.addWidget(clear_hist_btn)
        hist_row.addStretch()
        hl.addLayout(hist_row)

        tabs.addTab(hist_widget, i18n.t('sched.tab.history'))

        layout.addWidget(tabs)

        close_btn = QDialogButtonBox(QDialogButtonBox.Close)
        close_btn.rejected.connect(self.reject)
        layout.addWidget(close_btn)

    def _refresh(self):
        jobs = self.scheduler.jobs
        self.jobs_table.setRowCount(len(jobs))
        for r, j in enumerate(jobs):
            status = (i18n.t('sched.status.enabled') if j.enabled
                      else i18n.t('sched.status.disabled'))
            self.jobs_table.setItem(r, 0, QTableWidgetItem(status))

            self.jobs_table.setItem(r, 1, QTableWidgetItem(j.name))
            self.jobs_table.setItem(
                r, 2, QTableWidgetItem(
                    {'sql': 'SQL', 'report': i18n.t('sched.type.report'),
                     'backup': i18n.t('sched.backup_group')}.get(
                         j.job_type, j.job_type)))

            # 频率描述
            freq = self._fmt_freq(j)
            self.jobs_table.setItem(r, 3, QTableWidgetItem(freq))

            # 下次执行
            next_str = self._fmt_time(j.next_run) if j.next_run > 0 else '-'
            self.jobs_table.setItem(r, 4, QTableWidgetItem(next_str))

            # 上次结果
            last = j.last_status or '-'
            item = QTableWidgetItem(last)
            if last == 'success':
                item.setForeground(QColor("#89d185"))
            elif last == 'failed':
                item.setForeground(QColor("#f48771"))
            self.jobs_table.setItem(r, 5, item)

            self.jobs_table.setItem(r, 6, QTableWidgetItem(str(j.run_count)))

    def _fmt_freq(self, j):
        if j.trigger == 'once':
            return i18n.t('sched.freq.once')
        if j.trigger == 'interval':
            return i18n.t('sched.freq.interval').format(
                n=j.interval_seconds)
        if j.trigger == 'daily':
            return i18n.t('sched.freq.daily').format(time=j.time_of_day)
        if j.trigger == 'weekly':
            days = [i18n.t(f'sched.weekday.{key}') for key in
                    ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')]
            return i18n.t('sched.freq.weekly').format(
                day=days[j.day_of_week], time=j.time_of_day)
        if j.trigger == 'monthly':
            return i18n.t('sched.freq.monthly').format(
                day=j.day_of_month, time=j.time_of_day)
        return '-'

    def _fmt_time(self, ts):
        if not ts:
            return '-'
        try:
            return datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')
        except Exception:
            return str(ts)

    def _add_job(self):
        dlg = JobEditorDialog(None, self.conn_names,
                              self.report_names, self)
        if dlg.exec() == JobEditorDialog.Accepted:
            job = dlg.get_job()
            if not job.name:
                QMessageBox.warning(
                    self, i18n.t('sched.msg.tip'),
                    i18n.t('sched.msg.name_required'))
                return
            self.scheduler.jobs.append(job)
            self.scheduler.save()
            self._refresh()

    def _edit_job(self):
        r = self.jobs_table.currentRow()
        if r < 0 or r >= len(self.scheduler.jobs):
            return
        job = self.scheduler.jobs[r]
        dlg = JobEditorDialog(job, self.conn_names,
                              self.report_names, self)
        if dlg.exec() == JobEditorDialog.Accepted:
            self.scheduler.jobs[r] = dlg.get_job()
            self.scheduler.save()
            self._refresh()

    def _del_job(self):
        r = self.jobs_table.currentRow()
        if r < 0 or r >= len(self.scheduler.jobs):
            return
        job = self.scheduler.jobs[r]
        ret = QMessageBox.question(
            self, i18n.t('sched.msg.confirm'),
            i18n.t('sched.msg.confirm_delete').format(name=job.name))
        if ret == QMessageBox.Yes:
            del self.scheduler.jobs[r]
            self.scheduler.save()
            self._refresh()

    def _toggle_job(self):
        r = self.jobs_table.currentRow()
        if r < 0 or r >= len(self.scheduler.jobs):
            return
        job = self.scheduler.jobs[r]
        job.enabled = not job.enabled
        if job.enabled and job.next_run == 0:
            job.next_run = time.time() + 5
        self.scheduler.save()
        self._refresh()

    def _run_now(self):
        r = self.jobs_table.currentRow()
        if r < 0 or r >= len(self.scheduler.jobs):
            return
        job = self.scheduler.jobs[r]
        ret = self.scheduler.execute_now(job.name)
        if ret:
            text = i18n.t('sched.msg.result').format(
                status=ret.status, rows=ret.rows)
            if ret.error:
                text += '\n' + i18n.t('sched.msg.error').format(
                    error=ret.error)
            QMessageBox.information(
                self, i18n.t('sched.msg.done'), text)
        self._refresh()
        self._refresh_history()

    def _on_job_executed(self, job, run):
        """任务执行回调"""
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._refresh)
        QTimer.singleShot(0, self._refresh_history)

    def _refresh_history(self):
        self.hist_list.clear()
        for run in self.scheduler.get_history(limit=200):
            start = self._fmt_time(run.start_time)
            status = '✅' if run.status == 'success' else '❌'
            el = run.end_time - run.start_time
            text = (f"{start}  {status}  {run.job_name}  "
                    f"({el:.2f}s, {run.rows}{i18n.t('sched.rows_suffix')})")
            item = QListWidgetItem(text)
            if run.status == 'failed':
                item.setForeground(QColor("#f48771"))
            if run.error:
                item.setToolTip(run.error)
            self.hist_list.addItem(item)

    def _clear_history(self):
        ret = QMessageBox.question(
            self, i18n.t('sched.msg.confirm'),
            i18n.t('sched.msg.clear_history'))
        if ret == QMessageBox.Yes:
            self.scheduler.history.clear()
            self.scheduler.save()
            self._refresh_history()