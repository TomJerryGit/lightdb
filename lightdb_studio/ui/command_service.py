"""Command-palette discovery: live window actions + lightweight favourites."""
from PySide6.QtGui import QAction

from ..utils.i18n import i18n
from ..utils.text import strip_emoji
from .command_palette import Command, CommandPalette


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


def _action_keywords(action, shortcut):
    keywords = [str(action.property('command_keywords') or '')]
    keywords.append(_SHORTCUT_KEYWORDS.get(shortcut, ''))
    if action.isCheckable():
        keywords.append('toggle')
    return ' '.join(part for part in keywords if part).strip()


def build_commands(window):
    """Build the command list from actions, connected tables and categories."""
    commands = []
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
        commands.append(Command(
            title=title,
            subtitle=tooltip,
            shortcut=shortcut,
            callback=(lambda a=action: a.trigger()),
            keywords=_action_keywords(action, shortcut),
        ))

    conn = window._get_current_conn() if hasattr(window, '_get_current_conn') \
        else None
    if conn is not None:
        tables = []
        try:
            # Never offer tables from a cache filled for another
            # connection/database: opening them would run on the wrong DB.
            snapshot = window._schema_snapshot_for_current(conn)
            tables = list(snapshot[0] or [])
        except Exception:
            pass
        for table in tables[:200]:
            commands.append(Command(
                title=i18n.t('palette.open_table').format(table=table),
                subtitle=i18n.t('palette.table_subtitle'),
                callback=(lambda t=table: window._open_data_editor(t)),
                keywords=f'open table {table}',
                category=i18n.t('ribbon.cat.table'),
            ))

    for name in list(getattr(window.object_tree, 'connections', {}) or {}):
        commands.append(Command(
            title=i18n.t('palette.switch_connection').format(name=name),
            subtitle=i18n.t('palette.connection_subtitle'),
            callback=(lambda n=name:
                      window.object_tree.select_connection(n)),
            keywords=f'switch connection {name}',
            category=i18n.t('ribbon.cat.connect'),
        ))

    for group in ('用户', '报表', '备份', '计划', '模型'):
        commands.append(Command(
            title=i18n.t('palette.switch_category').format(group=group),
            subtitle=i18n.t('palette.category_subtitle'),
            callback=(lambda g=group:
                      window._select_navicat_category(g)),
            keywords=f'switch category {group}',
        ))
    return commands


def open_command_palette(window):
    palette = CommandPalette(window)
    palette.set_commands(build_commands(window))
    return palette.exec()


__all__ = ['build_commands', 'open_command_palette']
