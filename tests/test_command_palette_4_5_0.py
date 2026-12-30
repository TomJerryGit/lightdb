"""v4.5.0: command-palette grouping, curated favourites and recents."""
import os
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QStyleOptionViewItem

from lightdb_studio.ui.command_palette import (
    Command, CommandPalette, _CATEGORY_CHIP_ROLE, _HEADER_ROLE,
    _SECTION_ROLE,
)
from lightdb_studio.ui.command_service import (
    build_commands, recent_command_ids, record_command_execution,
)
from lightdb_studio.utils.i18n import i18n
from lightdb_studio.utils.text import strip_emoji


MANAGEMENT_IDS = [
    'action.new_connection',
    'action.edit_connection',
    'action.duplicate_connection',
    'action.delete_connection',
    'action.export_connections',
    'action.import_connections',
]
CURATED_IDS = ['action.new_query', 'action.settings', 'action.execute']


def qapp():
    return QApplication.instance() or QApplication([])


def _rows(palette):
    return [
        palette.list.item(row).data(Qt.UserRole)
        for row in range(palette.list.count())
    ]


def _ids_by_section(palette):
    grouped = {}
    for command in _rows(palette):
        grouped.setdefault(command.section, []).append(command.id)
    return grouped


def _section_sequence(palette):
    sequence = []
    for row in range(palette.list.count()):
        command = palette.list.item(row).data(Qt.UserRole)
        if command.section and (
                not sequence or sequence[-1] != command.section):
            sequence.append(command.section)
    return sequence


def _find(commands, command_id):
    return next(command for command in commands if command.id == command_id)


@pytest.fixture
def palette_factory():
    created = []

    def make(parent=None, commands=None):
        palette = CommandPalette(parent)
        created.append(palette)
        if commands is not None:
            palette.set_commands(commands)
        return palette

    yield make
    for palette in created:
        palette.close()
    qapp().processEvents()


@pytest.fixture(params=('zh_CN', 'en_US'))
def fresh_window(request, tmp_path, monkeypatch):
    app = qapp()
    lang = request.param
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'cfg' / 'settings.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    cfg.settings.language = lang
    i18n.set_lang(lang)
    window = MainWindow(cfg)
    window.do_startup_restore = lambda: None
    window._ensure_toolbar()
    try:
        yield window
    finally:
        window.close()
        app.processEvents()
        i18n.set_lang('zh_CN')


class FakeConn:
    def __init__(self, name):
        self.config = SimpleNamespace(name=name)


class FakeObjectTree:
    def __init__(self, names=()):
        self.connections = {name: object() for name in names}
        self.calls = []
        self.select_result = True

    def select_connection(self, name):
        self.calls.append(name)
        return bool(self.select_result and name in self.connections)


class FakeWindow(QObject):
    """Minimal window for deterministic actions/tables/connections."""

    def __init__(self, connection_names=(), tables=()):
        super().__init__()
        self.calls = []
        self.actions = {}
        self.tables = list(tables)
        self.current = None
        self.table_results = {}
        self.category_result = None
        self.object_tree = FakeObjectTree(connection_names)
        shortcut_map = {
            'action.new_query': 'Ctrl+N',
            'action.settings': 'Ctrl+,',
            'action.execute': 'F5',
            'action.open_sql': 'Ctrl+O',
        }
        keys = CURATED_IDS + MANAGEMENT_IDS + [
            'action.open_sql', 'action.undo', 'action.redo', 'action.copy',
            'action.paste', 'action.find', 'action.replace',
            'action.goto_line',
        ]
        for key in keys:
            self.add_action(key, shortcut_map.get(key, ''))

    def add_action(self, key, shortcut=''):
        action = QAction(strip_emoji(i18n.t(key)), self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))

        def trigger(_checked=False, action_key=key):
            self.calls.append(action_key)

        action.triggered.connect(trigger)
        self.actions[key] = action
        return action

    def _get_current_conn(self):
        return self.current

    def _schema_snapshot_for_current(self, _conn):
        return list(self.tables), {}

    def _open_data_editor(self, table):
        self.calls.append(('open_table', table))
        return self.table_results.get(table, True)

    def _select_navicat_category(self, group):
        self.calls.append(('category', group))
        return self.category_result


@pytest.fixture
def fake_window():
    created = []
    i18n.set_lang('en_US')

    def make(**kwargs):
        window = FakeWindow(**kwargs)
        created.append(window)
        return window

    try:
        yield make
    finally:
        for window in created:
            window.deleteLater()
        qapp().processEvents()
        i18n.set_lang('zh_CN')


def test_empty_query_order_sections_and_management_last(
        fresh_window, palette_factory):
    commands = build_commands(fresh_window)
    palette = palette_factory(fresh_window, commands)
    rows = _rows(palette)

    assert len(commands) == len({c.id for c in commands})
    assert palette.list.count() == len(rows) == len(commands)
    assert palette.count_label.text() == i18n.t(
        'palette.count').format(count=len(rows))

    assert [c.id for c in rows[:3]] == CURATED_IDS
    assert [c.title for c in rows[:3]] == [
        strip_emoji(i18n.t(key)) for key in CURATED_IDS
    ]

    management_rows = rows[-len(MANAGEMENT_IDS):]
    assert [c.id for c in management_rows] == MANAGEMENT_IDS
    assert [c.title for c in management_rows] == [
        strip_emoji(i18n.t(key)) for key in MANAGEMENT_IDS
    ]
    assert all(c.section == i18n.t('palette.section.connections')
               for c in management_rows)
    management_positions = [
        index for index, command in enumerate(rows)
        if command.id in MANAGEMENT_IDS
    ]
    assert management_positions == list(range(
        len(rows) - len(MANAGEMENT_IDS), len(rows)))
    assert min(management_positions) > 2

    assert _section_sequence(palette) == [
        i18n.t('palette.section.frequent'),
        i18n.t('palette.section.actions'),
        i18n.t('palette.section.navigation'),
        i18n.t('palette.section.connections'),
    ]
    header_rows = []
    for row in range(palette.list.count()):
        item = palette.list.item(row)
        command = item.data(Qt.UserRole)
        show_header = bool(item.data(_HEADER_ROLE))
        if show_header:
            header_rows.append(row)
        assert item.data(_SECTION_ROLE) == (
            '' if command.section == '' else command.section)
        if row and rows[row - 1].section == command.section:
            assert not show_header
    assert header_rows[0] == 0
    assert len(header_rows) == 4

    delegate = palette.list.itemDelegate()
    option = QStyleOptionViewItem()
    first = delegate.sizeHint(option, palette.list.model().index(0, 0))
    second = delegate.sizeHint(option, palette.list.model().index(1, 0))
    assert first.height() == (
        delegate.ROW_HEIGHT + delegate.HEADER_HEIGHT)
    assert second.height() == delegate.ROW_HEIGHT


def test_every_command_is_searchable_and_search_shows_categories(
        fresh_window, palette_factory):
    commands = build_commands(fresh_window)
    palette = palette_factory(fresh_window, commands)

    for command in commands:
        palette.search.setText(command.title)
        found = {row.id for row in _rows(palette)}
        assert command.id in found, (command.id, command.title)
        assert all(
            not palette.list.item(row).data(_HEADER_ROLE)
            for row in range(palette.list.count())
        )

    palette.search.setText(
        strip_emoji(i18n.t('action.delete_connection')))
    rows = _rows(palette)
    assert rows and rows[0].id == 'action.delete_connection'
    assert rows[0].category == i18n.t('palette.section.connections')
    item = palette.list.item(0)
    assert item.data(_SECTION_ROLE) == ''
    assert item.data(_CATEGORY_CHIP_ROLE) is True
    assert not item.data(_HEADER_ROLE)

    palette.search.setText(i18n.t('palette.section.navigation'))
    matches = _rows(palette)
    assert 'category:报表' in {command.id for command in matches}
    assert all(command.category == i18n.t('palette.section.navigation')
               for command in matches
               if command.id.startswith('category:'))
    assert all(
        palette.list.item(row).data(_CATEGORY_CHIP_ROLE)
        for row in range(palette.list.count())
    )


def test_search_ranking_and_tie_order_stay_unchanged(palette_factory):
    palette = palette_factory()
    palette.set_commands([
        Command('Alpha One'),
        Command('Alpha Two'),
        Command('Beta', keywords='alpha'),
        Command('Epsilon', subtitle='alpha subtitle'),
        Command('Gamma', category='alpha'),
        Command('Delta', shortcut='Alt+A'),
    ])
    palette.search.setText('alpha')
    assert palette.visible_titles() == [
        'Alpha One', 'Alpha Two', 'Beta', 'Epsilon', 'Gamma']
    palette.search.setText('alt+a')
    assert palette.visible_titles() == ['Delta']

    # Empty view uses sort_order; search ties still use input order.
    palette.set_commands([
        Command('Alpha Input First', id='first', sort_order=2),
        Command('Alpha Input Second', id='second', sort_order=1),
    ])
    palette.search.setText('')
    assert palette.visible_titles() == [
        'Alpha Input Second', 'Alpha Input First']
    palette.search.setText('alpha')
    assert [c.id for c in _rows(palette)] == ['first', 'second']


def test_recents_cap_order_dedupe_and_promoted_exclusion(
        fake_window, palette_factory):
    window = fake_window()
    order = [
        'action.undo', 'action.redo', 'action.copy', 'action.paste',
        'action.find', 'action.replace', 'action.goto_line',
    ]
    for command_id in order:
        _find(build_commands(window), command_id).callback()
    assert recent_command_ids(window) == [
        'action.goto_line', 'action.replace', 'action.find',
        'action.paste', 'action.copy',
    ]

    _find(build_commands(window), 'action.copy').callback()
    recent = recent_command_ids(window)
    assert recent == [
        'action.copy', 'action.goto_line', 'action.replace',
        'action.find', 'action.paste',
    ]
    assert len(recent) == len(set(recent)) == 5

    _find(build_commands(window), 'action.new_query').callback()
    stored = recent_command_ids(window)
    assert stored[0] == 'action.new_query'
    assert stored == [
        'action.new_query', 'action.copy', 'action.goto_line',
        'action.replace', 'action.find',
    ]

    commands = build_commands(window)
    palette = palette_factory(None, commands)
    rows = _rows(palette)
    all_ids = [command.id for command in rows]
    assert len(all_ids) == len(set(all_ids)) == len(commands)
    assert all_ids.count('action.new_query') == 1

    recent_rows = [
        command for command in rows
        if command.section == i18n.t('palette.section.recent')
    ]
    assert [command.id for command in recent_rows] == [
        'action.copy', 'action.goto_line', 'action.replace', 'action.find']
    action_rows = [
        command for command in rows
        if command.section == i18n.t('palette.section.actions')
    ]
    assert not ({command.id for command in action_rows}
                & {command.id for command in recent_rows})


def test_recents_record_only_successful_or_uncancelled_callbacks(fake_window):
    window = fake_window(
        connection_names=('conn_a',), tables=('good_table', 'bad_table'))
    window.current = FakeConn('conn_a')
    window.table_results = {'bad_table': False}
    commands = {command.id: command for command in build_commands(window)}

    assert commands['table:bad_table'].callback() is False
    assert recent_command_ids(window) == []
    assert commands['table:good_table'].callback() is True
    assert recent_command_ids(window) == ['table:good_table']

    window.category_result = {'ok': False}
    assert commands['category:用户'].callback() == {'ok': False}
    assert recent_command_ids(window) == ['table:good_table']

    window.object_tree.select_result = False
    assert commands['connection:conn_a'].callback() is False
    assert recent_command_ids(window) == ['table:good_table']


def test_curated_promotions_are_capped_and_follow_current_connection(
        fake_window, palette_factory):
    window = fake_window(
        connection_names=('alpha', 'beta', 'gamma'),
        tables=('orders', 'users', 'audit', 'temp'))
    window.current = FakeConn('alpha')
    palette = palette_factory(None, build_commands(window))
    rows = _rows(palette)

    assert [command.id for command in rows[:6]] == [
        *CURATED_IDS, 'connection:beta', 'table:orders', 'table:users']
    assert [command.id for command in rows[:6]][3:] == [
        'connection:beta', 'table:orders', 'table:users']
    grouped = _ids_by_section(palette)
    assert grouped[i18n.t('palette.section.tables')] == [
        'table:audit', 'table:temp']
    assert grouped[i18n.t('palette.section.connections')] == [
        'connection:alpha', 'connection:gamma', *MANAGEMENT_IDS]
    assert _section_sequence(palette) == [
        i18n.t('palette.section.frequent'),
        i18n.t('palette.section.actions'),
        i18n.t('palette.section.tables'),
        i18n.t('palette.section.navigation'),
        i18n.t('palette.section.connections'),
    ]

    window.current = FakeConn('beta')
    palette = palette_factory(None, build_commands(window))
    rows = _rows(palette)
    assert [command.id for command in rows[:6]] == [
        *CURATED_IDS, 'connection:alpha', 'table:orders', 'table:users']
    grouped = _ids_by_section(palette)
    assert grouped[i18n.t('palette.section.connections')] == [
        'connection:beta', 'connection:gamma', *MANAGEMENT_IDS]

    window.current = FakeConn('alpha')
    record_command_execution(window, 'connection:gamma')
    record_command_execution(window, 'table:orders')
    record_command_execution(window, 'table:audit')
    palette = palette_factory(None, build_commands(window))
    rows = _rows(palette)
    ids = [command.id for command in rows]
    assert len(ids) == len(set(ids))
    assert [command.id for command in rows[:6]] == [
        *CURATED_IDS, 'connection:beta', 'table:orders', 'table:users']
    grouped = _ids_by_section(palette)
    assert grouped[i18n.t('palette.section.recent')] == [
        'table:audit', 'connection:gamma']
    assert grouped[i18n.t('palette.section.connections')] == [
        'connection:alpha', *MANAGEMENT_IDS]
    assert 'connection:gamma' not in grouped[
        i18n.t('palette.section.connections')]

    # Management commands still trigger their original QAction.
    _find(build_commands(window), 'action.delete_connection').callback()
    assert 'action.delete_connection' in window.calls


def test_recents_stay_attached_to_stable_ids_after_language_switch(
        fake_window, palette_factory):
    i18n.set_lang('zh_CN')
    window = fake_window()
    old_title = _find(build_commands(window), 'action.open_sql').title
    _find(build_commands(window), 'action.open_sql').callback()
    assert recent_command_ids(window) == ['action.open_sql']

    i18n.set_lang('en_US')
    window.actions['action.open_sql'].setText(
        strip_emoji(i18n.t('action.open_sql')))
    palette = palette_factory(None, build_commands(window))
    rows = _rows(palette)
    assert rows[3].id == 'action.open_sql'
    assert rows[3].title == strip_emoji(i18n.t('action.open_sql'))
    assert rows[3].title != old_title
    assert rows[3].section == i18n.t('palette.section.recent')
    assert [command.id for command in rows].count('action.open_sql') == 1

    # A fresh English action object maps to the same language-independent ID.
    fresh = fake_window()
    record_command_execution(fresh, 'action.open_sql')
    fresh_commands = build_commands(fresh)
    assert _find(fresh_commands, 'action.open_sql').title == strip_emoji(
        i18n.t('action.open_sql'))
    fresh_palette = palette_factory(None, fresh_commands)
    fresh_rows = _rows(fresh_palette)
    assert fresh_rows[3].id == 'action.open_sql'
    assert fresh_rows[3].section == i18n.t('palette.section.recent')


def test_command_palette_200_row_cap_and_count(palette_factory):
    commands = [
        Command(
            f'Command {index:03d}', id=f'command:{index}',
            section='Actions', sort_order=index)
        for index in range(250)
    ]
    palette = palette_factory(None, commands)
    assert palette.list.count() == 200
    assert palette.count_label.text() == i18n.t(
        'palette.count').format(count=200)
    assert len(palette.visible_titles()) == 250
    assert palette.list.item(0).data(_HEADER_ROLE) is True
    assert palette.list.item(1).data(_HEADER_ROLE) is False


def test_keyboard_enter_click_and_escape_semantics(palette_factory):
    app = qapp()
    calls = []
    commands = [
        Command(f'Item {index}', callback=lambda i=index: calls.append(i))
        for index in range(4)
    ]
    palette = palette_factory(None, commands)
    palette.show()
    app.processEvents()
    palette.search.setFocus()

    QTest.keyClick(palette.search, Qt.Key_Down)
    assert palette.list.currentRow() == 1
    QTest.keyClick(palette.search, Qt.Key_Up)
    assert palette.list.currentRow() == 0
    QTest.keyClick(palette.search, Qt.Key_Up)
    assert palette.list.currentRow() == 3
    QTest.keyClick(palette.search, Qt.Key_Down)
    assert palette.list.currentRow() == 0
    QTest.keyClick(palette.search, Qt.Key_Return)
    app.processEvents()
    assert calls == [0]

    click_calls = []
    click_palette = palette_factory(None, [
        Command(f'Click {index}',
                callback=lambda i=index: click_calls.append(i))
        for index in range(3)
    ])
    click_palette.show()
    app.processEvents()
    rect = click_palette.list.visualItemRect(click_palette.list.item(1))
    QTest.mouseClick(
        click_palette.list.viewport(), Qt.LeftButton, Qt.NoModifier,
        rect.center())
    app.processEvents()
    assert click_calls == [1]

    escape_calls = []
    escape_palette = palette_factory(None, [
        Command('Escape', callback=lambda: escape_calls.append(True))])
    escape_palette.show()
    app.processEvents()
    QTest.keyClick(escape_palette.search, Qt.Key_Escape)
    app.processEvents()
    assert not escape_palette.isVisible()
    assert escape_palette.result() == QDialog.Rejected
    assert escape_calls == []
