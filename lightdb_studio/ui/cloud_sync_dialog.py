"""云同步对话框"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QMessageBox, QTabWidget, QWidget,
    QFormLayout, QCheckBox, QListWidget, QListWidgetItem, QGroupBox,
    QTextEdit, QDialogButtonBox
)
from PySide6.QtCore import Qt
from datetime import datetime

from ..core.cloud_sync import CloudSync
from ..utils.i18n import i18n


from .ui_fit import FitToScreenMixin
class CloudSyncDialog(FitToScreenMixin, QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sync = CloudSync()
        self.setWindowTitle(i18n.t('cloud.title'))
        self.resize(680, 520)
        self._build_ui()
        self._refresh_backups()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        tabs = QTabWidget()

        # Tab1: 导出/导入
        io_widget = QWidget()
        io_layout = QVBoxLayout(io_widget)

        # 导出
        exp_group = QGroupBox(i18n.t('cloud.export_group'))
        exp_form = QFormLayout(exp_group)

        self.exp_path = QLineEdit()
        exp_row = QHBoxLayout()
        exp_row.addWidget(self.exp_path)
        exp_browse = QPushButton("...")
        exp_browse.setMaximumWidth(40)
        exp_browse.clicked.connect(self._browse_export)
        exp_row.addWidget(exp_browse)
        exp_form.addRow(i18n.t('cloud.save_to'), exp_row)

        self.exp_pwd = QLineEdit()
        self.exp_pwd.setEchoMode(QLineEdit.Password)
        exp_form.addRow(i18n.t('cloud.enc_pwd'), self.exp_pwd)

        self.exp_inc_pwd = QCheckBox(i18n.t('cloud.include_pwd'))
        exp_form.addRow("", self.exp_inc_pwd)

        exp_btn = QPushButton(f"📤 {i18n.t('cloud.export_now')}")
        exp_btn.clicked.connect(self._do_export)
        exp_form.addRow("", exp_btn)

        io_layout.addWidget(exp_group)

        # 导入
        imp_group = QGroupBox(i18n.t('cloud.import_group'))
        imp_form = QFormLayout(imp_group)

        self.imp_path = QLineEdit()
        imp_row = QHBoxLayout()
        imp_row.addWidget(self.imp_path)
        imp_browse = QPushButton("...")
        imp_browse.setMaximumWidth(40)
        imp_browse.clicked.connect(self._browse_import)
        imp_row.addWidget(imp_browse)
        imp_form.addRow(i18n.t('cloud.read_from'), imp_row)

        self.imp_pwd = QLineEdit()
        self.imp_pwd.setEchoMode(QLineEdit.Password)
        imp_form.addRow(i18n.t('cloud.dec_pwd'), self.imp_pwd)

        self.imp_overwrite = QCheckBox(i18n.t('cloud.overwrite'))
        imp_form.addRow("", self.imp_overwrite)

        imp_btn = QPushButton(f"📥 {i18n.t('cloud.import_now')}")
        imp_btn.clicked.connect(self._do_import)
        imp_form.addRow("", imp_btn)

        io_layout.addWidget(imp_group)
        io_layout.addStretch()

        tabs.addTab(io_widget, i18n.t('cloud.io_tab'))

        # Tab2: 备份历史
        bak_widget = QWidget()
        bak_layout = QVBoxLayout(bak_widget)

        bak_layout.addWidget(QLabel(i18n.t('cloud.auto_backup')))

        self.bak_list = QListWidget()
        bak_layout.addWidget(self.bak_list)

        bak_row = QHBoxLayout()
        restore_btn = QPushButton(f"↩️ {i18n.t('cloud.restore_backup')}")
        restore_btn.clicked.connect(self._restore_backup)
        bak_row.addWidget(restore_btn)

        refresh_btn = QPushButton(f"🔄 {i18n.t('cloud.refresh')}")
        refresh_btn.clicked.connect(self._refresh_backups)
        bak_row.addWidget(refresh_btn)
        bak_row.addStretch()
        bak_layout.addLayout(bak_row)

        tabs.addTab(bak_widget, i18n.t('cloud.history_tab'))

        layout.addWidget(tabs)

        close_btn = QDialogButtonBox(QDialogButtonBox.Close)
        close_btn.rejected.connect(self.reject)
        layout.addWidget(close_btn)

    def _browse_export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出到", "lightdb_config.zip",
            "LightDB 配置 (*.zip)")
        if path:
            self.exp_path.setText(path)

    def _browse_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择配置文件", "",
            "LightDB 配置 (*.zip *.bin);;所有文件 (*.*)")
        if path:
            self.imp_path.setText(path)

    def _do_export(self):
        path = self.exp_path.text().strip()
        pwd = self.exp_pwd.text()
        if not path or not pwd:
            QMessageBox.warning(self, i18n.t('msg.title.info'),
                                i18n.t('msg.need_path_password'))
            return
        try:
            result = self.sync.export_all(
                path, pwd, include_passwords=self.exp_inc_pwd.isChecked())
            QMessageBox.information(
                self, i18n.t('msg.title.success'),
                i18n.t('msg.export_details').format(
                    path=result['output'], files=len(result['files']),
                    size=result['size']))
        except Exception as e:
            QMessageBox.critical(self, i18n.t('msg.title.failure'), str(e))

    def _do_import(self):
        path = self.imp_path.text().strip()
        pwd = self.imp_pwd.text()
        if not path or not pwd:
            QMessageBox.warning(self, i18n.t('msg.title.info'),
                                i18n.t('msg.need_path_password'))
            return

        ret = QMessageBox.question(
            self, i18n.t('msg.title.confirm'),
            i18n.t('msg.confirm_import_config'))
        if ret != QMessageBox.Yes:
            return

        try:
            result = self.sync.import_all(
                path, pwd, overwrite=self.imp_overwrite.isChecked())
            if result.get('ok'):
                QMessageBox.information(
                    self, i18n.t('msg.title.success'),
                    i18n.t('msg.restored_details').format(
                        n=len(result['restored']),
                        backup_dir=result['backup_dir']))
                self._refresh_backups()
            else:
                QMessageBox.critical(self, i18n.t('msg.title.failure'), result.get('error', ''))
        except Exception as e:
            QMessageBox.critical(self, i18n.t('msg.title.failure'), str(e))

    def _refresh_backups(self):
        self.bak_list.clear()
        backups = self.sync.list_backups()
        for b in backups:
            ts = datetime.fromtimestamp(b['time']).strftime(
                '%Y-%m-%d %H:%M:%S')
            item = QListWidgetItem(
                f"[{ts}] {len(b['files'])} 文件 | {b['path']}")
            item.setData(Qt.UserRole, b['path'])
            self.bak_list.addItem(item)

    def _restore_backup(self):
        item = self.bak_list.currentItem()
        if not item:
            return
        path = item.data(Qt.UserRole)
        ret = QMessageBox.question(
            self, i18n.t('msg.title.confirm'),
            i18n.t('msg.confirm_restore_backup').format(path=path))
        if ret != QMessageBox.Yes:
            return
        result = self.sync.restore_backup(path)
        if result.get('ok'):
            QMessageBox.information(
                self, i18n.t('msg.title.success'),
                i18n.t('msg.restored_count').format(
                    n=len(result['restored'])))
        else:
            QMessageBox.critical(self, i18n.t('msg.title.failure'), result.get('error', ''))