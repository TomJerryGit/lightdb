"""Emphasize the current connection and its active database (v4.6.0).

The current connection is the connection owning the tree's current item and
its active database is ``connection.config.database``.  Both nodes get a bold
font and the theme accent color.  Base styles are captured in custom item
roles the first time a node is emphasized, so repeated refreshes never clobber
user-configured connection colors and inactive nodes restore cleanly.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont

from .theme import theme_color

NODE_CONN = 'conn'
NODE_DB = 'db'

# Custom roles live beyond the ObjectTreeModel's payload/meta/token roles.
BASE_FONT_ROLE = int(Qt.UserRole) + 10
BASE_FOREGROUND_ROLE = int(Qt.UserRole) + 11
EMPHASIS_APPLIED_ROLE = int(Qt.UserRole) + 12


def _current_connection_name(tree):
    item = tree.tree.currentItem()
    while item is not None:
        data = item.data(0, Qt.UserRole)
        if data and data[0] == NODE_CONN:
            return str(data[1])
        item = item.parent()
    try:
        conn = tree.get_current_connection()
    except Exception:
        conn = None
    if conn is not None:
        name = getattr(getattr(conn, 'config', None), 'name', '')
        if name:
            return str(name)
    return ''


def _active_database(tree, conn_name):
    if not conn_name:
        return ''
    conn = getattr(tree, 'connections', {}).get(conn_name)
    if conn is None:
        return ''
    config = getattr(conn, 'config', None)
    value = getattr(config, 'database', '') if config is not None else ''
    return str(value or '')


def _apply_emphasis(tree, item, accent):
    if not bool(item.data(0, EMPHASIS_APPLIED_ROLE)):
        base_font = item.data(0, Qt.FontRole)
        base_foreground = item.data(0, Qt.ForegroundRole)
        item.setData(0, BASE_FONT_ROLE,
                     QFont(base_font) if base_font is not None else None)
        item.setData(0, BASE_FOREGROUND_ROLE, base_foreground)
        item.setData(0, EMPHASIS_APPLIED_ROLE, True)
        base_font = item.data(0, BASE_FONT_ROLE)
    else:
        base_font = item.data(0, BASE_FONT_ROLE)
    font = QFont(base_font) if base_font is not None else QFont(tree.tree.font())
    font.setBold(True)
    current_font = item.data(0, Qt.FontRole)
    if current_font is None or QFont(current_font) != font:
        item.setData(0, Qt.FontRole, font)
    current_foreground = item.data(0, Qt.ForegroundRole)
    color = QColor(accent)
    if (current_foreground is None
            or QColor(current_foreground.color()) != color):
        item.setData(0, Qt.ForegroundRole, color)


def _clear_emphasis(item):
    if not bool(item.data(0, EMPHASIS_APPLIED_ROLE)):
        return
    base_font = item.data(0, BASE_FONT_ROLE)
    base_foreground = item.data(0, BASE_FOREGROUND_ROLE)
    item.setData(0, Qt.FontRole,
                 QFont(base_font) if base_font is not None else None)
    item.setData(0, Qt.ForegroundRole, base_foreground)
    item.setData(0, EMPHASIS_APPLIED_ROLE, False)
    item.setData(0, BASE_FONT_ROLE, None)
    item.setData(0, BASE_FOREGROUND_ROLE, None)


def refresh_emphasis(tree):
    """Re-read theme accent and emphasize current connection + active DB."""
    if (tree is None or getattr(tree, 'tree', None) is None
            or not hasattr(tree, '_connection_items')):
        return
    current = _current_connection_name(tree)
    active_db = _active_database(tree, current)
    accent = theme_color('accent')
    for conn_item in list(tree._connection_items()):
        data = conn_item.data(0, Qt.UserRole) or ()
        name = str(data[1]) if len(data) > 1 else ''
        is_current = bool(current and name == current)
        if is_current:
            _apply_emphasis(tree, conn_item, accent)
        else:
            _clear_emphasis(conn_item)
        for i in range(conn_item.childCount()):
            child = conn_item.child(i)
            child_data = child.data(0, Qt.UserRole) or ()
            if not child_data or child_data[0] != NODE_DB:
                continue
            if is_current and active_db and str(child_data[1]) == active_db:
                _apply_emphasis(tree, child, accent)
            else:
                _clear_emphasis(child)


def install_emphasis(tree):
    """Wire automatic emphasis refreshes to existing ObjectTree signals."""
    if getattr(tree, '_emphasis_installed', False):
        return
    tree._emphasis_installed = True
    tree.tree.currentItemChanged.connect(
        lambda *_args: refresh_emphasis(tree))
    tree.database_switched.connect(
        lambda *_args: refresh_emphasis(tree))
    refresh_emphasis(tree)
