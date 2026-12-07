"""新增功能英文文案回归：连接分组/备份定时/参数化执行。"""
from lightdb_studio.utils.i18n import i18n


def test_runtime_translator_translates_new_dialog(qapp):
    from PySide6.QtWidgets import QDialog, QPushButton
    from lightdb_studio.utils.ui_i18n import install_ui_translator

    old = i18n.lang
    i18n.set_lang('en_US')
    filt = install_ui_translator(qapp)
    dialog = QDialog()
    button = QPushButton('确定', dialog)
    try:
        dialog.show()
        qapp.processEvents()
        qapp.processEvents()
        assert button.text() == 'OK'
    finally:
        dialog.close()
        try:
            qapp.removeEventFilter(filt)
        except Exception:
            pass
        i18n.set_lang(old)


def test_new_feature_english_labels(qapp):
    from lightdb_studio.ui.connection_dialog import ConnectionDialog
    from lightdb_studio.ui.param_query import ParameterizedQueryDialog
    from lightdb_studio.ui.scheduler_panel import JobEditorDialog

    old = i18n.lang
    i18n.set_lang('en_US')
    try:
        dlg = ConnectionDialog()
        try:
            groups = [dlg.group_combo.itemText(i)
                      for i in range(dlg.group_combo.count())]
            assert 'Development' in groups, groups
            assert '开发' not in groups, groups
            assert dlg.color_combo.itemText(4) == 'Red'
        finally:
            dlg.close()

        param = ParameterizedQueryDialog('SELECT ?')
        try:
            assert param.windowTitle() == 'Parameterized Execution'
            assert param.count_label.text().startswith('Placeholders:')
        finally:
            param.close()

        job = JobEditorDialog()
        try:
            assert job.windowTitle() == 'New Job'
            assert job.type_combo.itemText(2) == 'Backup chain'
            assert job.trigger_combo.itemText(0) == 'Once'
            job.type_combo.setCurrentIndex(2)
            assert job.backup_group.title() == 'Backup chain'
            assert job.backup_action_combo.itemText(0) == \
                'Initialize new chain'
            assert job.backup_keep_chains_spin.suffix().strip() == 'chains'
        finally:
            job.close()

        from lightdb_studio.ui.category_pages import category_display
        assert category_display('连接') == 'Connect'
        assert i18n.t('history.all_connections') == 'All connections'
        assert i18n.t('ribbon.cat.backup') == 'Backup'
        from lightdb_studio.utils.ui_i18n import translate_text
        assert translate_text('新建连接...') == 'New Connection...'
    finally:
        i18n.set_lang(old)
