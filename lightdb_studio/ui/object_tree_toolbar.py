"""Object Browser top-bar overflow menu and search-scope chip (v4.1.2/v4.6.0).

The 300px dock keeps only filter + new + refresh; group filtering, refresh
current/all and collapse all move into a compact ``⋯`` menu.  v4.6.0 adds a
small, always-visible search-scope chip next to that menu.  This is purely
progressive disclosure: the underlying widgets/signals stay compatible.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QMenu, QSizePolicy, QToolButton,
)

from .design_system import IconButton
from ..utils.i18n import i18n


class _ScopeChipButton(QToolButton):
    """Compact scope chip that never raises the dock's minimum width."""

    def sizeHint(self):
        hint = super().sizeHint()
        return QSize(min(hint.width(), 128), hint.height())

    def minimumSizeHint(self):
        hint = super().minimumSizeHint()
        return QSize(0, hint.height())


def _sync_tooltip(tree):
    button = getattr(tree, 'more_btn', None)
    if button is None:
        return
    text = i18n.t('tree.more_tip')
    group_filter = getattr(tree, 'group_filter', None)
    if group_filter is not None and group_filter.currentData():
        text += ' · ' + group_filter.currentText()
    button.setToolTip(text)


def scope_chip_text(tree):
    """Return the localized label for the current search scope."""
    columns = bool(getattr(tree, '_search_columns', False))
    current = bool(getattr(tree, '_search_current_connection', False))
    if columns and current:
        return i18n.t('tree.scope_both')
    if columns:
        return i18n.t('tree.scope_columns')
    if current:
        return i18n.t('tree.scope_current')
    return i18n.t('tree.scope_tables')


def _sync_chip_text(tree):
    chip = getattr(tree, 'scope_chip', None)
    if chip is None:
        return
    text = scope_chip_text(tree)
    tip = text + '\n' + i18n.t('tree.scope_tip')
    chip.setText(text)
    chip.setToolTip(tip)
    chip.setAccessibleName(tip)


def _sync_search_checks(tree):
    """Mirror current option state into already-built menu actions."""
    for attr in ('_scope_menu_actions', '_more_search_actions'):
        actions = getattr(tree, attr, None)
        if not isinstance(actions, dict):
            continue
        for name, action in list(actions.items()):
            try:
                checked = bool(getattr(tree, '_search_' + name, False))
                if action.isChecked() == checked:
                    continue
                action.blockSignals(True)
                try:
                    action.setChecked(checked)
                finally:
                    action.blockSignals(False)
            except RuntimeError:
                # The menu was cleared and the C++ action no longer exists.
                continue


def sync_scope_controls(tree):
    """Lightweight state sync used after filter/option changes."""
    _sync_chip_text(tree)
    _sync_search_checks(tree)
    _sync_tooltip(tree)


def _refresh_current(tree):
    from .object_tree_state import refresh_current
    refresh_current(tree)
    label = getattr(tree, 'refresh_status_label', None)
    if label is not None and label.text():
        tree.notified.emit(label.text())


def _collapse_all(tree):
    tree._pending_expansion = set()
    tree.tree.collapseAll()


def _select_group(tree, data):
    tree._set_group_filter(data or '')
    _sync_tooltip(tree)


def _on_tree_current_changed(tree, *_args):
    if getattr(tree, '_search_current_connection', False):
        if getattr(tree, '_filter_text', ''):
            tree._apply_filter_now()


def _set_search_option(tree, name, enabled):
    from .object_tree_search import set_search_option
    set_search_option(tree, name, enabled)
    sync_scope_controls(tree)


def populate_more_menu(tree, menu):
    menu.clear()
    actions = (
        ('tree.refresh_current', lambda: _refresh_current(tree)),
        ('tree.refresh_all', tree._refresh_with_feedback),
        ('tree.collapse_all', lambda: _collapse_all(tree)),
    )
    for key, callback in actions:
        action = menu.addAction(i18n.t(key))
        action.triggered.connect(lambda _checked=False, cb=callback: cb())
    menu.addSeparator()
    search_menu = menu.addMenu(i18n.t('tree.search_options'))
    tree._more_search_menu = search_menu
    search_actions = {}
    for key, name in (('tree.search_columns', 'columns'),
                      ('tree.search_current_conn', 'current_connection')):
        action = search_menu.addAction(i18n.t(key))
        action.setCheckable(True)
        action.setChecked(bool(getattr(tree, '_search_' + name, False)))
        action.setProperty('searchOption', name)
        action.toggled.connect(
            lambda checked, n=name: _set_search_option(tree, n, checked))
        search_actions[name] = action
    tree._more_search_actions = search_actions
    menu.addSeparator()
    sub = menu.addMenu(i18n.t('tree.group_filter_menu'))
    tree._more_group_menu = sub
    for i in range(tree.group_filter.count()):
        data = tree.group_filter.itemData(i) or ''
        text = tree.group_filter.itemText(i)
        action = sub.addAction(text)
        action.setCheckable(True)
        action.setChecked(tree.group_filter.currentData() == data)
        action.triggered.connect(
            lambda _checked=False, value=data: _select_group(tree, value))
    return menu


def populate_scope_menu(tree, menu):
    """Rebuild the chip's menu from current i18n and option state."""
    menu.clear()
    actions = {}
    for key, name in (('tree.search_columns', 'columns'),
                      ('tree.search_current_conn', 'current_connection')):
        action = menu.addAction(i18n.t(key))
        action.setCheckable(True)
        action.setChecked(bool(getattr(tree, '_search_' + name, False)))
        action.setProperty('searchOption', name)
        action.toggled.connect(
            lambda checked, n=name: _set_search_option(tree, n, checked))
        actions[name] = action
    tree._scope_menu_actions = actions
    return menu


def _on_scope_menu_show(tree, menu):
    populate_scope_menu(tree, menu)
    sync_scope_controls(tree)


def install_scope_chip(tree):
    """Install the compact, always-visible search-scope chip."""
    if getattr(tree, 'scope_chip', None) is not None:
        return tree.scope_chip
    bar = getattr(tree, 'group_filter', None)
    bar = bar.parentWidget() if bar is not None else None
    if bar is None or bar.layout() is None:
        return None
    button = _ScopeChipButton(bar)
    button.setObjectName('treeSearchScopeChip')
    button.setProperty('scopeChip', True)
    button.setToolButtonStyle(Qt.ToolButtonTextOnly)
    button.setPopupMode(QToolButton.InstantPopup)
    button.setAutoRaise(True)
    button.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    button.setMinimumWidth(0)
    button.setMaximumWidth(128)
    button.setStyleSheet(
        'QToolButton#treeSearchScopeChip { padding: 1px 4px; }')
    font = button.font()
    if font.pointSizeF() > 8.0:
        font.setPointSizeF(max(8.0, font.pointSizeF() - 1.0))
        button.setFont(font)
    menu = QMenu(button)
    menu.aboutToShow.connect(
        lambda: _on_scope_menu_show(tree, menu))
    button.setMenu(menu)
    tree.scope_chip = button
    more_btn = getattr(tree, 'more_btn', None)
    layout = bar.layout()
    filter_edit = getattr(tree, 'filter_edit', None)
    if filter_edit is not None:
        # Let the filter absorb spare width so the chip keeps its compact
        # sizeHint at the default 300px dock instead of collapsing to 0.
        layout.setStretchFactor(filter_edit, 1)
    index = layout.indexOf(more_btn) if more_btn is not None else -1
    if index >= 0:
        layout.insertWidget(index, button)
    else:
        layout.addWidget(button)
    sync_scope_controls(tree)
    return button


def refresh_toolbar_texts(tree):
    """Refresh chip/more labels after a language or theme switch."""
    sync_scope_controls(tree)
    chip = getattr(tree, 'scope_chip', None)
    if chip is not None:
        menu = chip.menu()
        if menu is not None:
            populate_scope_menu(tree, menu)
    more_btn = getattr(tree, 'more_btn', None)
    if more_btn is not None:
        more_menu = more_btn.menu()
        if more_menu is not None and more_menu.actions():
            populate_more_menu(tree, more_menu)
    return chip


def refresh_scope_chip(tree):
    """Public alias; refreshes chip labels, menus and more-button tooltip."""
    return refresh_toolbar_texts(tree)


def install_more_menu(tree):
    """Install the overflow button and hide the old group combo."""
    if getattr(tree, 'more_btn', None) is not None:
        install_scope_chip(tree)
        return tree.more_btn
    bar = tree.group_filter.parentWidget()
    if bar is None or bar.layout() is None:
        return None
    button = IconButton('more', i18n.t('tree.more_tip'), parent=bar)
    button.setObjectName('treeMoreButton')
    button.setPopupMode(QToolButton.InstantPopup)
    menu = QMenu(button)
    menu.aboutToShow.connect(
        lambda: populate_more_menu(tree, menu))
    button.setMenu(menu)
    tree.more_btn = button
    tree.group_filter.setVisible(False)
    tree.tree.currentItemChanged.connect(
        lambda *_args: _on_tree_current_changed(tree, *_args))
    bar.layout().addWidget(button)
    _sync_tooltip(tree)
    install_scope_chip(tree)
    return button
