"""Object Browser top-bar overflow menu (v4.1.2).

The 300px dock keeps only filter + new + refresh; group filtering, refresh
current/all and collapse all move into a compact ``⋯`` menu.  This is purely
progressive disclosure: the underlying widgets/signals stay compatible.
"""
from PySide6.QtWidgets import QMenu, QToolButton

from ..utils.i18n import i18n


def _sync_tooltip(tree):
    button = getattr(tree, 'more_btn', None)
    if button is None:
        return
    text = i18n.t('tree.more_tip')
    if tree.group_filter.currentData():
        text += ' · ' + tree.group_filter.currentText()
    button.setToolTip(text)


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
    for key, name in (('tree.search_columns', 'columns'),
                      ('tree.search_current_conn', 'current_connection')):
        action = search_menu.addAction(i18n.t(key))
        action.setCheckable(True)
        action.setChecked(bool(getattr(tree, '_search_' + name, False)))
        action.toggled.connect(
            lambda checked, n=name: _set_search_option(tree, n, checked))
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


def install_more_menu(tree):
    """Install the overflow button and hide the old group combo."""
    if getattr(tree, 'more_btn', None) is not None:
        return tree.more_btn
    bar = tree.group_filter.parentWidget()
    if bar is None or bar.layout() is None:
        return None
    button = QToolButton(bar)
    button.setObjectName('treeMoreButton')
    button.setText('⋯')
    button.setToolTip(i18n.t('tree.more_tip'))
    button.setAccessibleName(i18n.t('tree.more_tip'))
    button.setAutoRaise(True)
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
    return button
