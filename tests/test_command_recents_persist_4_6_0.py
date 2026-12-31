"""v4.6.0: command-palette recents persist across restarts via Settings."""
import json
import os
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication

from lightdb_studio.config import Settings
from lightdb_studio.ui.command_palette import CommandPalette
from lightdb_studio.ui.command_service import (
    build_commands, recent_command_ids, record_command_execution,
)
from lightdb_studio.utils.i18n import i18n
from lightdb_studio.utils.text import strip_emoji


CURATED_IDS = ['action.new_query', 'action.settings', 'action.execute']
MANAGEMENT_IDS = [
    'action.new_connection',
    'action.edit_connection',
    'action.duplicate_connection',
    'action.delete_connection',
    'action.export_connections',
    'action.import_connections',
]
ACTION_IDS = [
    'action.open_sql', 'action.undo', 'action.redo', 'action.copy',
    'action.paste', 'action.find', 'action.replace', 'action.goto_line',
]
SHORTCUTS = {
    'action.new_query': 'Ctrl+N',
    'action.settings': 'Ctrl+,',
    'action.execute': 'F5',
    'action.open_sql': 'Ctrl+O',
}

_UNSET = object()


def qapp():
    return QApplication.instance() or QApplication([])


def _find(commands, command_id):
    return next(command for command in commands if command.id == command_id)


def _ordered_section_ids(commands, section):
    ordered = sorted(
        (command for command in commands if command.section == section),
        key=lambda command: command.sort_order)
    return [command.id for command in ordered]


def _palette_rows(commands):
    palette = CommandPalette(None)
    try:
        palette.set_commands(commands)
        return [
            palette.list.item(row).data(Qt.UserRole)
            for row in range(palette.list.count())
        ]
    finally:
        palette.close()
        qapp().processEvents()


@pytest.fixture
def isolated_settings(tmp_path, monkeypatch):
    """Redirect every Settings load/save to this test's temp directory."""
    import lightdb_studio.config as cfg_mod
    cfg_dir = tmp_path / 'cfg'
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', cfg_dir)
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE', cfg_dir / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE', cfg_dir / 'settings.json')
    return cfg_mod.SETTINGS_FILE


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
    """Minimal window with real QActions and an optional Settings object."""

    def __init__(self, settings=_UNSET, connection_names=(), tables=()):
        super().__init__()
        if settings is not _UNSET:
            self.settings = settings
        self.calls = []
        self.actions = {}
        self.tables = list(tables)
        self.current = None
        self.table_results = {}
        self.category_result = None
        self.object_tree = FakeObjectTree(connection_names)
        for key in CURATED_IDS + MANAGEMENT_IDS + ACTION_IDS:
            self.add_action(key, SHORTCUTS.get(key, ''))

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
def fake_window_factory():
    qapp()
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


@pytest.fixture
def real_window_factory(tmp_path, monkeypatch):
    """Create real MainWindows whose Settings come from the temp directory."""
    from lightdb_studio.ui.main_window import MainWindow
    import lightdb_studio.config as cfg_mod

    app = qapp()
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'cfg' / 'settings.json')
    created = []

    def make():
        cfg = cfg_mod.AppConfig()
        cfg.settings.auto_connect = False
        cfg.settings.language = 'en_US'
        i18n.set_lang('en_US')
        window = MainWindow(cfg)
        window.do_startup_restore = lambda: None
        window._ensure_toolbar()
        created.append(window)
        return window

    try:
        yield make
    finally:
        for window in created:
            window.close()
        app.processEvents()
        i18n.set_lang('zh_CN')


# ==================== 1. Settings round-trip / backward compatibility ====================

def test_settings_roundtrip_persists_recent_commands(isolated_settings):
    import lightdb_studio.config as cfg_mod

    settings = Settings()
    assert settings.recent_commands == []
    # The mutable default must not be shared between instances.
    assert Settings().recent_commands is not settings.recent_commands

    expected = [
        'action.copy', 'action.open_sql', 'table:orders',
        'connection:prod', 'category:用户',
    ]
    settings.recent_commands = list(expected)
    settings.save()

    raw = json.loads(cfg_mod.SETTINGS_FILE.read_text(encoding='utf-8'))
    assert raw['recent_commands'] == expected
    loaded = Settings.load()
    assert loaded.recent_commands == expected
    assert loaded.recent_commands is not settings.recent_commands
    assert loaded.theme == settings.theme
    assert loaded.language == settings.language


def test_legacy_settings_json_without_recent_commands_loads(isolated_settings):
    import lightdb_studio.config as cfg_mod

    cfg_mod.SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    cfg_mod.SETTINGS_FILE.write_text(json.dumps({
        'theme': 'light',
        'language': 'en_US',
        'page_size': 500,
        'recent_connections': ['Local'],
    }, ensure_ascii=False), encoding='utf-8')

    loaded = Settings.load()
    assert loaded.recent_commands == []
    assert loaded.recent_connections == ['Local']
    assert loaded.theme == 'light'
    assert loaded.page_size == 500


# ==================== 2. Persistence through Settings ====================

def test_recorded_commands_persist_and_fresh_window_shows_recent_section(
        isolated_settings, fake_window_factory):
    import lightdb_studio.config as cfg_mod

    settings = Settings()
    window = fake_window_factory(settings=settings)
    order = [
        'action.undo', 'action.redo', 'action.copy', 'action.paste',
        'action.find', 'action.replace',
    ]
    for command_id in order:
        assert _find(build_commands(window), command_id).callback() is True
    assert window.calls == order

    # Newest first, cap at five (the oldest, action.undo, fell off).
    expected = [
        'action.replace', 'action.find', 'action.paste',
        'action.copy', 'action.redo',
    ]
    assert recent_command_ids(window) == expected
    assert window._command_palette_recent_ids == expected

    # Re-running an older command dedupes and promotes it to the front.
    assert _find(build_commands(window), 'action.copy').callback() is True
    expected = [
        'action.copy', 'action.replace', 'action.find',
        'action.paste', 'action.redo',
    ]
    assert recent_command_ids(window) == expected
    assert settings.recent_commands == expected
    assert len(expected) == len(set(expected)) == 5

    raw = json.loads(cfg_mod.SETTINGS_FILE.read_text(encoding='utf-8'))
    assert raw['recent_commands'] == expected
    assert len(raw['recent_commands']) == 5

    # A fresh Settings/window loaded from disk shows the persisted order.
    fresh_settings = Settings.load()
    assert fresh_settings.recent_commands == expected
    fresh_window = fake_window_factory(settings=fresh_settings)
    assert recent_command_ids(fresh_window) == expected
    fresh_commands = build_commands(fresh_window)
    recent_section = i18n.t('palette.section.recent')
    frequent_section = i18n.t('palette.section.frequent')
    assert _ordered_section_ids(fresh_commands, recent_section) == expected
    assert _ordered_section_ids(fresh_commands, frequent_section) == CURATED_IDS
    rows = [command.id for command in _palette_rows(fresh_commands)]
    assert len(rows) == len(set(rows)) == len(fresh_commands)
    for command_id in expected:
        assert rows.count(command_id) == 1

    # Executing a favourite is still recorded, but after a restart it must be
    # promoted only in Frequent and excluded from the Recent section.
    assert _find(build_commands(fresh_window), 'action.new_query').callback(
    ) is True
    expected_with_favourite = [
        'action.new_query', 'action.copy', 'action.replace',
        'action.find', 'action.paste',
    ]
    assert recent_command_ids(fresh_window) == expected_with_favourite
    restarted = fake_window_factory(settings=Settings.load())
    assert recent_command_ids(restarted) == expected_with_favourite
    restarted_commands = build_commands(restarted)
    recent_ids = _ordered_section_ids(restarted_commands, recent_section)
    assert recent_ids == [
        'action.copy', 'action.replace', 'action.find', 'action.paste']
    assert 'action.new_query' not in recent_ids
    assert _ordered_section_ids(
        restarted_commands, frequent_section) == CURATED_IDS
    restarted_rows = [command.id for command in _palette_rows(
        restarted_commands)]
    assert len(restarted_rows) == len(set(restarted_rows))
    assert restarted_rows.count('action.new_query') == 1
    assert restarted_rows[0] == 'action.new_query'
    section_sequence = []
    for command in _palette_rows(restarted_commands):
        if command.section and (
                not section_sequence
                or section_sequence[-1] != command.section):
            section_sequence.append(command.section)
    assert section_sequence[:2] == [frequent_section, recent_section]


def test_persisted_recents_take_precedence_over_stale_memory_attr(
        fake_window_factory):
    settings = Settings(recent_commands=['action.copy', 'action.undo'])
    window = fake_window_factory(settings=settings)
    window._command_palette_recent_ids = ['action.redo', 'action.paste']

    assert recent_command_ids(window) == ['action.copy', 'action.undo']
    assert _ordered_section_ids(
        build_commands(window), i18n.t('palette.section.recent')
    ) == ['action.copy', 'action.undo']


def test_window_with_config_settings_persists_through_config(
        isolated_settings, fake_window_factory):
    import lightdb_studio.config as cfg_mod

    settings = Settings()
    window = fake_window_factory()
    assert not hasattr(window, 'settings')
    window.config = SimpleNamespace(settings=settings)

    assert _find(build_commands(window), 'action.open_sql').callback() is True
    assert recent_command_ids(window) == ['action.open_sql']
    assert window._command_palette_recent_ids == ['action.open_sql']
    raw = json.loads(cfg_mod.SETTINGS_FILE.read_text(encoding='utf-8'))
    assert raw['recent_commands'] == ['action.open_sql']

    fresh = fake_window_factory()
    fresh.config = SimpleNamespace(settings=Settings.load())
    assert recent_command_ids(fresh) == ['action.open_sql']
    assert _ordered_section_ids(
        build_commands(fresh), i18n.t('palette.section.recent')
    ) == ['action.open_sql']


def test_real_main_window_persists_recents_across_restart(
        real_window_factory):
    window = real_window_factory()
    commands = build_commands(window)
    actions_section = i18n.t('palette.section.actions')
    favourites = {
        command.id for command in commands
        if command.section == i18n.t('palette.section.frequent')
    }
    candidates = [
        command.id for command in commands
        if command.section == actions_section
        and command.id.startswith('action.')
        and ':' not in command.id
        and command.id not in favourites
    ][:6]
    assert len(candidates) == 6, candidates
    for command_id in candidates:
        record_command_execution(window, command_id)
    expected = list(reversed(candidates))[:5]
    assert recent_command_ids(window) == expected
    assert window.settings.recent_commands == expected

    fresh = real_window_factory()
    assert recent_command_ids(fresh) == expected
    assert fresh.settings.recent_commands == expected
    fresh_commands = build_commands(fresh)
    assert _ordered_section_ids(
        fresh_commands, i18n.t('palette.section.recent')
    ) == expected


# ==================== 3. Save failure ====================

def test_save_failure_does_not_break_callback_or_in_memory_recents(
        isolated_settings, fake_window_factory, monkeypatch):
    import lightdb_studio.config as cfg_mod

    settings = Settings()
    save_calls = []

    def broken_save():
        save_calls.append(True)
        raise OSError('disk full')

    monkeypatch.setattr(settings, 'save', broken_save)
    window = fake_window_factory(settings=settings)
    commands = {command.id: command for command in build_commands(window)}

    assert commands['action.undo'].callback() is True
    assert window.calls == ['action.undo']
    assert save_calls == [True]
    assert recent_command_ids(window) == ['action.undo']
    assert window._command_palette_recent_ids == ['action.undo']
    assert settings.recent_commands == ['action.undo']

    assert commands['action.copy'].callback() is True
    assert recent_command_ids(window) == ['action.copy', 'action.undo']
    assert len(save_calls) == 2
    assert not cfg_mod.SETTINGS_FILE.exists()
    assert _ordered_section_ids(
        build_commands(window), i18n.t('palette.section.recent')
    ) == ['action.copy', 'action.undo']


# ==================== 4. Malformed / stale / unknown values ====================

def test_malformed_and_stale_persisted_ids_are_sanitized_or_skipped(
        isolated_settings, fake_window_factory):
    import lightdb_studio.config as cfg_mod

    cfg_mod.SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    cfg_mod.SETTINGS_FILE.write_text(json.dumps({
        'theme': 'dark',
        'language': 'en_US',
        'recent_commands': [
            'table:removed_table', 'action.removed', 'action.copy',
            'action.copy', 42, None, {'id': 'action.undo'},
            ['action.paste'], '', '   ', 'connection:gone',
            'action.undo', 'action.open_sql', 'action.redo',
        ],
    }, ensure_ascii=False), encoding='utf-8')

    settings = Settings.load()
    window = fake_window_factory(settings=settings)
    # Sanitized on read: strings only, stripped, deduped, capped at five.
    assert recent_command_ids(window) == [
        'table:removed_table', 'action.removed', 'action.copy',
        'connection:gone', 'action.undo',
    ]
    commands = build_commands(window)
    assert _ordered_section_ids(
        commands, i18n.t('palette.section.recent')
    ) == ['action.copy', 'action.undo']
    rows = [command.id for command in _palette_rows(commands)]
    assert len(rows) == len(set(rows)) == len(commands)
    for stale in ('table:removed_table', 'action.removed',
                  'connection:gone'):
        assert stale not in rows


@pytest.mark.parametrize('malformed', [
    None, 'action.copy', 17, {'action.copy': True}, {'0': 'action.copy'},
])
def test_non_list_persisted_recent_commands_are_ignored(
        malformed, fake_window_factory):
    settings = Settings(recent_commands=malformed)
    window = fake_window_factory(settings=settings)

    assert recent_command_ids(window) == []
    commands = build_commands(window)
    assert _ordered_section_ids(
        commands, i18n.t('palette.section.recent')) == []
    rows = [command.id for command in _palette_rows(commands)]
    assert len(rows) == len(set(rows)) == len(commands)


def test_record_sanitizes_ids_and_normalises_malformed_history(
        isolated_settings, fake_window_factory):
    settings = Settings(recent_commands=[
        ' action.undo ', 7, None, 'action.undo', '', 'action.copy',
    ])
    window = fake_window_factory(settings=settings)
    assert recent_command_ids(window) == ['action.undo', 'action.copy']

    current = recent_command_ids(window)
    assert record_command_execution(window, None) == current
    assert record_command_execution(window, 99) == current
    assert record_command_execution(window, '   ') == current
    assert recent_command_ids(window) == current

    assert record_command_execution(window, ' action.paste ') == [
        'action.paste', 'action.undo', 'action.copy']
    assert settings.recent_commands == [
        'action.paste', 'action.undo', 'action.copy']
    assert window._command_palette_recent_ids == [
        'action.paste', 'action.undo', 'action.copy']


# ==================== 5. In-memory fallback for windows without Settings ====================

def test_window_without_settings_keeps_in_memory_fallback(fake_window_factory):
    window = fake_window_factory()
    assert not hasattr(window, 'settings')
    assert recent_command_ids(window) == []

    order = [
        'action.undo', 'action.redo', 'action.copy', 'action.paste',
        'action.find', 'action.replace',
    ]
    for command_id in order:
        assert _find(build_commands(window), command_id).callback() is True
    expected = [
        'action.replace', 'action.find', 'action.paste',
        'action.copy', 'action.redo',
    ]
    assert recent_command_ids(window) == expected
    assert _ordered_section_ids(
        build_commands(window), i18n.t('palette.section.recent')
    ) == expected

    # Garbage in the legacy attribute is sanitized as well.
    window._command_palette_recent_ids = [
        None, 3, '', ' action.copy ', 'action.copy',
    ]
    assert recent_command_ids(window) == ['action.copy']


def test_settings_without_recent_commands_field_uses_memory_fallback(
        fake_window_factory):
    window = fake_window_factory(settings=SimpleNamespace())
    assert recent_command_ids(window) == []
    assert record_command_execution(window, 'action.undo') == ['action.undo']
    assert recent_command_ids(window) == ['action.undo']
    assert window._command_palette_recent_ids == ['action.undo']
