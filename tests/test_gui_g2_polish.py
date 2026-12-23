"""G2 GUI polish regressions: wording, column widths, context hints."""
import re

from PySide6.QtWidgets import QGroupBox

from lightdb_studio.utils.i18n import i18n

CJK = re.compile(r'[\u4e00-\u9fff]')


def test_query_builder_where_title_matches_and_or_column(qapp):
    from lightdb_studio.ui.query_builder import QueryBuilderDialog
    i18n.set_lang('en_US')
    dlg = QueryBuilderDialog(None, 'users', [
        {'name': 'id', 'type': 'INT', 'key': 'PRI', 'null': 'NO'},
    ])
    try:
        titles = [g.title() for g in dlg.findChildren(QGroupBox)]
        assert i18n.t('qbuilder.where') in titles
        assert all('(AND)' not in t for t in titles)
        assert dlg.cond_table.horizontalHeaderItem(3).text() == 'AND/OR'
        assert dlg.order_col.itemText(0) == '(None)'
        assert all(not CJK.search(dlg.order_col.itemText(i))
                   for i in range(dlg.order_col.count()))
    finally:
        dlg.close()


def test_table_designer_auto_increment_header_has_room(qapp):
    from lightdb_studio.ui.table_designer import TableDesigner
    i18n.set_lang('en_US')
    dlg = TableDesigner(None)
    try:
        dlg.show()
        qapp.processEvents()
        header = dlg.table.horizontalHeaderItem(6)
        assert header is not None and header.text() == 'Auto Increment'
        width = dlg.table.columnWidth(6)
        assert width >= 120
    finally:
        dlg.close()


def test_snapshot_retention_has_user_facing_hint(qapp):
    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog
    i18n.set_lang('en_US')
    dlg = SnapshotDialog(None)
    try:
        titles = [g.title() for g in dlg.findChildren(QGroupBox)]
        assert all('background thread' not in t for t in titles)
        assert hasattr(dlg, 'retention_hint')
        hint = dlg.retention_hint.text()
        assert '60 seconds' in hint
        assert 'main window' in hint
        assert 'do not run' in hint
        dlg.show()
        qapp.processEvents()
        assert dlg.list_widget.horizontalHeader().length() <= (
            dlg.list_widget.viewport().width() + 4)
    finally:
        dlg.close()


def test_ai_sql_missing_schema_context_is_explicit(qapp):
    from lightdb_studio.ui.ai_sql_dialog import AISQLDialog
    i18n.set_lang('en_US')
    dlg = AISQLDialog(schema_provider=lambda: ([], {}))
    try:
        text = dlg.context_label.text()
        assert 'no schema context' in text
        assert 'still allowed' not in text
        assert 'description only' in text
        assert '#d7ba7d' in dlg.context_label.styleSheet()
        titles = [dlg.example_combo.itemText(i)
                  for i in range(dlg.example_combo.count())]
        assert titles and all(not CJK.search(t) for t in titles), titles
        assert titles[0].startswith('[Table]')
        example = dlg.load_selected_example()
        assert example is not None
        assert not CJK.search(dlg.explanation.text())
    finally:
        dlg.close()


def test_connection_scroll_content_does_not_paint_opaque(qapp):
    from lightdb_studio.ui.connection_dialog import ConnectionDialog
    dlg = ConnectionDialog()
    try:
        scroll = dlg.scroll
        assert not scroll.autoFillBackground()
        assert not scroll.viewport().autoFillBackground()
        assert not scroll.widget().autoFillBackground()
    finally:
        dlg.close()
