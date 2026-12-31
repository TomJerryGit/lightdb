"""Command-palette discovery: ordered sections, favourites and recents.

``build_commands`` keeps the historical base order (menu actions, tables,
connection switches, navigation) so search tie-breaking stays stable.  Each
command also carries the metadata used by the empty-query view: a stable
``id``, a localized ``section`` and a ``sort_order``.  The palette lays out
those sections while search still uses score + original list order.

Recent command IDs live in ``Settings.recent_commands`` so they survive
restarts; windows without Settings keep the legacy in-memory attribute
(``_command_palette_recent_ids``) as a fallback.
"""
from collections import Counter
from dataclasses import dataclass

from PySide6.QtGui import QAction

from ..utils.i18n import STRINGS, i18n
from ..utils.text import strip_emoji
from .command_palette import Command, CommandPalette


_MAX_RECENT = 5
_RECENT_ATTR = '_command_palette_recent_ids'
_SETTINGS_RECENT_FIELD = 'recent_commands'
_TARGET_PROP = '_palette_target_key'
_ID_PROP = '_palette_command_id'

_CURATED_ORDER = ('action.new_query', 'action.settings', 'action.execute')
_CURATED_KEYS = frozenset(_CURATED_ORDER)
_CURATED_BY_SHORTCUT = {
    'ctrl+n': 'action.new_query',
    'ctrl+,': 'action.settings',
    'f5': 'action.execute',
}
_MANAGEMENT_ORDER = (
    'action.new_connection',
    'action.edit_connection',
    'action.duplicate_connection',
    'action.delete_connection',
    'action.export_connections',
    'action.import_connections',
)
_MANAGEMENT_KEYS = frozenset(_MANAGEMENT_ORDER)
_TARGET_KEYS = _CURATED_ORDER + _MANAGEMENT_ORDER
_SECTION_KEYS = (
    'frequent', 'recent', 'actions', 'tables', 'navigation', 'connections',
)


# ASCII keywords let keyboard users find commands even in the Chinese UI.
_SHORTCUT_KEYWORDS = {
    'Ctrl+K': 'command palette commands quick actions',
    'Ctrl+N': 'new query sql tab',
    'Ctrl+,': 'settings preferences options configuration',
    'F5': 'run execute query',
    'Shift+F5': 'cancel stop query',
    'Ctrl+E': 'explain plan',
    'Ctrl+Shift+F': 'format beautify sql',
    'Ctrl+O': 'open load sql file',
    'Ctrl+S': 'save sql file',
    'Ctrl+Alt+F': 'filter search object browser tree',
    'Ctrl+Shift+N': 'new window',
    'Ctrl+W': 'close tab',
    'Ctrl+Q': 'quit exit',
    'F10': 'main menu fallback menu',
}


def _normalise(text):
    return strip_emoji(str(text or '')).replace('&', '').strip()


def _shortcut_token(shortcut):
    return ''.join(str(shortcut or '').lower().split())


def _build_text_maps():
    """Map localized action labels to language-independent translation keys."""
    target_text = {}
    action_keys = {}
    for strings in STRINGS.values():
        for key in _TARGET_KEYS:
            value = strings.get(key)
            if value:
                target_text.setdefault(_normalise(value), key)
        for key, value in strings.items():
            if not key.startswith('action.') or '{' in str(value or ''):
                continue
            norm = _normalise(value)
            if norm:
                action_keys.setdefault(norm, set()).add(key)
    unique_action_text = {
        norm: next(iter(keys))
        for norm, keys in action_keys.items()
        if len(keys) == 1
    }
    return target_text, unique_action_text


_TARGET_TEXT, _ACTION_TEXT_KEYS = _build_text_maps()


def _action_keywords(action, shortcut):
    keywords = [str(action.property('command_keywords') or '')]
    keywords.append(_SHORTCUT_KEYWORDS.get(shortcut, ''))
    if action.isCheckable():
        keywords.append('toggle')
    return ' '.join(part for part in keywords if part).strip()


@dataclass
class _ActionEntry:
    action: object
    title: str
    subtitle: str
    shortcut: str
    keywords: str
    target_key: str = ''
    text_key: str = ''
    command_id: str = ''


def _target_key_for_action(action, shortcut):
    stored = action.property(_TARGET_PROP)
    if stored in _TARGET_KEYS:
        return str(stored)
    key = _TARGET_TEXT.get(_normalise(action.text()))
    if key is None:
        key = _CURATED_BY_SHORTCUT.get(_shortcut_token(shortcut))
    if key is not None:
        action.setProperty(_TARGET_PROP, key)
    return key or ''


def _menu_positions(window):
    """Stable menu-path IDs for actions that have no i18n key or shortcut."""
    positions = {}
    menu_bar_getter = getattr(window, 'menuBar', None)
    if not callable(menu_bar_getter):
        return positions
    try:
        menu_bar = menu_bar_getter()
    except Exception:
        return positions
    if menu_bar is None:
        return positions

    def visit(menu, path):
        try:
            actions = list(menu.actions())
        except Exception:
            return
        for index, action in enumerate(actions):
            try:
                submenu = action.menu()
            except Exception:
                continue
            if submenu is not None:
                visit(submenu, f'{path}.{index}')
            elif not action.isSeparator():
                positions.setdefault(id(action), f'{path}.{index}')

    for index, action in enumerate(menu_bar.actions()):
        submenu = action.menu()
        if submenu is not None:
            visit(submenu, str(index))
    return positions


def _scan_actions(window):
    entries = []
    seen = set()
    for action in window.findChildren(QAction):
        if action is None or action.isSeparator() or not action.isEnabled():
            continue
        if action.menu() is not None:
            # Menu containers are navigation, not executable commands.
            continue
        text = action.text().replace('&', '').strip()
        if not text:
            continue
        title = strip_emoji(text)
        shortcut = action.shortcut().toString()
        key = (title, shortcut)
        if key in seen:
            continue
        seen.add(key)
        tooltip = strip_emoji(action.toolTip() or '').strip()
        if tooltip and (tooltip == title
                        or tooltip.rstrip('.') == title.rstrip('.')):
            tooltip = ''
        entries.append(_ActionEntry(
            action=action,
            title=title,
            subtitle=tooltip,
            shortcut=shortcut,
            keywords=_action_keywords(action, shortcut),
            target_key=_target_key_for_action(action, shortcut),
            text_key=_ACTION_TEXT_KEYS.get(_normalise(title), ''),
        ))
    return entries


def _assign_action_ids(entries, menu_positions):
    """Give every action a stable ID that does not depend on UI language."""
    counts = Counter()
    for entry in entries:
        action = entry.action
        if action.property(_ID_PROP):
            continue
        base = entry.target_key or entry.text_key
        if base:
            counts[base] += 1

    used = set()
    fallback_ordinal = 0
    for entry in entries:
        action = entry.action
        stored = action.property(_ID_PROP)
        command_id = str(stored) if stored else ''
        if command_id:
            pass
        else:
            target = entry.target_key
            base = target or entry.text_key
            if base:
                command_id = base
                if not target and counts[base] > 1:
                    command_id += (
                        '@' + _shortcut_token(entry.shortcut)
                        if entry.shortcut else '#1')
            else:
                path = menu_positions.get(id(action))
                if path is not None:
                    command_id = f'action:menu:{path}'
                elif entry.shortcut:
                    command_id = (
                        'action:shortcut:' + _shortcut_token(entry.shortcut))
                else:
                    fallback_ordinal += 1
                    name = str(action.objectName() or '').strip()
                    command_id = (
                        f'action:item:{name or fallback_ordinal}')
        if command_id in used:
            stem = command_id
            suffix = 2
            while f'{stem}#{suffix}' in used:
                suffix += 1
            command_id = f'{stem}#{suffix}'
        used.add(command_id)
        entry.command_id = command_id
        if str(action.property(_ID_PROP) or '') != command_id:
            action.setProperty(_ID_PROP, command_id)


def _current_conn(window):
    getter = getattr(window, '_get_current_conn', None)
    if not callable(getter):
        return None
    try:
        return getter()
    except Exception:
        return None


def _current_connection_name(window, conn):
    info = getattr(conn, 'config', None)
    name = getattr(info, 'name', '') if info is not None else ''
    if not name:
        getter = getattr(window, '_current_connection_name', None)
        if callable(getter):
            try:
                name = getter() or ''
            except Exception:
                name = ''
    return str(name or '')


def _is_successful(result):
    if result is False:
        return False
    if isinstance(result, dict):
        if result.get('cancelled'):
            return False
        if result.get('ok') is False:
            return False
    return True


def _execute_and_record(window, command_id, callback):
    """Run a command callback and remember its ID only if it succeeds."""
    def run():
        result = callback()
        if _is_successful(result):
            record_command_execution(window, command_id)
        return result
    return run


def _trigger_action(action):
    if not action.isEnabled():
        return False
    action.trigger()
    return True


def _sanitize_recent_ids(values):
    """Normalise a recents sequence (newest first).

    Only strings are kept; surrounding whitespace is stripped, empty values
    and duplicates are dropped, and the result is capped at five entries.
    Anything that is not a list/tuple is treated as no history at all.
    """
    if not isinstance(values, (list, tuple)):
        return []
    result = []
    for value in values:
        if not isinstance(value, str):
            continue
        command_id = value.strip()
        if not command_id or command_id in result:
            continue
        result.append(command_id)
        if len(result) >= _MAX_RECENT:
            break
    return result


def _recent_settings(window):
    """Return the Settings-like object that stores palette recents, if any.

    Real windows expose ``window.settings``; alternate shells/tests may only
    expose ``window.config.settings``.  An object without a
    ``recent_commands`` field is not a persistence target, so fake windows
    keep their in-memory fallback.
    """
    candidates = []
    try:
        candidates.append(getattr(window, 'settings', None))
    except Exception:
        pass
    try:
        config = getattr(window, 'config', None)
        if config is not None:
            candidates.append(getattr(config, 'settings', None))
    except Exception:
        pass
    for settings in candidates:
        if settings is None:
            continue
        try:
            if hasattr(settings, _SETTINGS_RECENT_FIELD):
                return settings
        except Exception:
            continue
    return None


def recent_command_ids(window):
    """Return up to five most-recent successful command IDs (newest first).

    Precedence: when the window exposes Settings with a ``recent_commands``
    field, that persisted value is the single source of truth for reads and
    is sanitized on the way out.  A fresh window therefore always shows the
    loaded history, and a stale in-memory attribute can never mask it.  The
    legacy in-memory attribute is only read for windows without Settings
    (for example lightweight test doubles).
    """
    settings = _recent_settings(window)
    if settings is not None:
        try:
            return _sanitize_recent_ids(settings.recent_commands)
        except Exception:
            return []
    try:
        stored = getattr(window, _RECENT_ATTR, ())
    except Exception:
        return []
    return _sanitize_recent_ids(stored)


def record_command_execution(window, command_id):
    """Promote a successfully executed command ID in the palette history.

    The newest-first, deduped, five-item list is mirrored into the legacy
    in-memory attribute and, when the window exposes Settings, into
    ``settings.recent_commands`` followed by a best-effort ``settings.save()``.
    Persistence failures are swallowed on purpose: the command itself has
    already succeeded, so this session's history keeps working even when the
    settings file cannot be written (the next successful command retries).
    """
    command_id = command_id.strip() if isinstance(command_id, str) else ''
    if not command_id:
        return recent_command_ids(window)
    ids = [item for item in recent_command_ids(window)
           if item != command_id]
    ids.insert(0, command_id)
    ids = ids[:_MAX_RECENT]
    try:
        setattr(window, _RECENT_ATTR, ids)
    except Exception:
        pass
    settings = _recent_settings(window)
    if settings is not None:
        try:
            setattr(settings, _SETTINGS_RECENT_FIELD, list(ids))
        except Exception:
            pass
        save = getattr(settings, 'save', None)
        if callable(save):
            try:
                save()
            except Exception:
                pass
    return ids


def _section_labels():
    return {
        key: i18n.t(f'palette.section.{key}') for key in _SECTION_KEYS
    }


def build_commands(window):
    """Build every command once, with stable IDs and empty-query grouping."""
    labels = _section_labels()
    action_entries = _scan_actions(window)
    _assign_action_ids(action_entries, _menu_positions(window))

    action_commands = []
    action_by_target = {}
    for entry in action_entries:
        category = (labels['connections']
                    if entry.target_key in _MANAGEMENT_KEYS
                    else labels['actions'])
        command = Command(
            title=entry.title,
            subtitle=entry.subtitle,
            shortcut=entry.shortcut,
            callback=_execute_and_record(
                window, entry.command_id,
                lambda a=entry.action: _trigger_action(a)),
            keywords=entry.keywords,
            category=category,
            id=entry.command_id,
        )
        action_commands.append(command)
        if entry.target_key:
            action_by_target.setdefault(entry.target_key, command)

    conn = _current_conn(window)
    table_commands = []
    if conn is not None:
        tables = []
        try:
            # Never offer tables from a cache filled for another
            # connection/database: opening them would run on the wrong DB.
            snapshot = window._schema_snapshot_for_current(conn)
            tables = list(snapshot[0] or [])
        except Exception:
            pass
        seen_tables = set()
        for table in tables[:200]:
            table_name = str(table)
            command_id = f'table:{table_name}'
            if command_id in seen_tables:
                continue
            seen_tables.add(command_id)
            table_commands.append(Command(
                title=i18n.t('palette.open_table').format(table=table_name),
                subtitle=i18n.t('palette.table_subtitle'),
                callback=_execute_and_record(
                    window, command_id,
                    lambda t=table_name: window._open_data_editor(t)),
                keywords=f'open table {table_name}',
                category=labels['tables'],
                id=command_id,
            ))

    connections = []
    if hasattr(window, 'object_tree'):
        connections = list(
            getattr(window.object_tree, 'connections', {}) or {})
    connection_commands = []
    for name in connections:
        command_id = f'connection:{name}'
        connection_commands.append(Command(
            title=i18n.t('palette.switch_connection').format(name=name),
            subtitle=i18n.t('palette.connection_subtitle'),
            callback=_execute_and_record(
                window, command_id,
                lambda n=name: window.object_tree.select_connection(n)),
            keywords=f'switch connection {name}',
            category=labels['connections'],
            id=command_id,
        ))

    category_keys = {
        '用户': 'ribbon.cat.user', '报表': 'ribbon.cat.report',
        '备份': 'ribbon.cat.backup', '计划': 'ribbon.cat.plan',
        '模型': 'ribbon.cat.model',
    }
    navigation_commands = []
    for group, key in category_keys.items():
        display = i18n.t(key)
        command_id = f'category:{group}'
        navigation_commands.append(Command(
            title=i18n.t('palette.switch_category').format(group=display),
            subtitle=i18n.t('palette.category_subtitle'),
            callback=_execute_and_record(
                window, command_id,
                lambda g=group: window._select_navicat_category(g)),
            keywords=f'switch category {display}',
            category=labels['navigation'],
            id=command_id,
        ))

    # Base order must stay stable for search: actions, tables, connections,
    # navigation.  Empty-query order comes from section + sort_order below.
    all_commands = (
        action_commands + table_commands
        + connection_commands + navigation_commands)
    by_id = {}
    for command in all_commands:
        by_id.setdefault(command.id, command)

    # Frequently Used: fixed curated actions, one non-current connection,
    # then at most two tables from the validated cache snapshot.
    favourites = [
        action_by_target[key] for key in _CURATED_ORDER
        if key in action_by_target
    ]
    current_name = _current_connection_name(window, conn)
    for command, name in zip(connection_commands, connections):
        if str(name) != current_name:
            favourites.append(command)
            break
    favourites.extend(table_commands[:2])
    favourite_ids = {command.id for command in favourites}

    recent = []
    for command_id in recent_command_ids(window):
        if command_id in favourite_ids:
            continue
        command = by_id.get(command_id)
        if command is not None:
            recent.append(command)
        if len(recent) >= _MAX_RECENT:
            break
    recent_ids = {command.id for command in recent}
    used = favourite_ids | recent_ids

    def place(command, section_key, order):
        command.section = labels[section_key]
        command.sort_order = order

    order = 1
    for command in favourites:
        place(command, 'frequent', order)
        order += 1
    for command in recent:
        place(command, 'recent', order)
        order += 1

    # Remaining actions, tables and navigation keep their discovery order.
    remaining_actions = [
        command for entry, command in zip(action_entries, action_commands)
        if entry.target_key not in _CURATED_KEYS
        and entry.target_key not in _MANAGEMENT_KEYS
        and command.id not in used
    ]
    for command in remaining_actions:
        place(command, 'actions', order)
        order += 1

    for command in table_commands:
        if command.id in used:
            continue
        place(command, 'tables', order)
        order += 1

    for command in navigation_commands:
        if command.id in used:
            continue
        place(command, 'navigation', order)
        order += 1

    # Connections: switch-connection commands first, then the six management
    # actions in their fixed order so destructive entries sit last.
    for command in connection_commands:
        if command.id in used:
            continue
        place(command, 'connections', order)
        order += 1
    for key in _MANAGEMENT_ORDER:
        command = action_by_target.get(key)
        if command is None or command.id in used:
            continue
        place(command, 'connections', order)
        order += 1

    # Defensive fallback: every command must have a group in the empty view.
    for command in all_commands:
        if not command.section:
            place(command, 'actions', order)
            order += 1
    return all_commands


def open_command_palette(window):
    palette = CommandPalette(window)
    palette.set_commands(build_commands(window))
    return palette.exec()


__all__ = [
    'build_commands',
    'open_command_palette',
    'recent_command_ids',
    'record_command_execution',
]
