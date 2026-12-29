"""Preserve the Object Browser view across refresh/reload (v4.1.2).

Stable node keys are derived from node type + connection/database/table meta,
not from widget pointers.  Refresh captures expanded paths, current/selected
items, scroll anchor and filter; after rebuilding it restores them in
parent-first order and keeps pending expansions for async table loads.
"""
from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtWidgets import QAbstractItemView


def view_key(item):
    data = item.data(0, Qt.UserRole) or ()
    meta = item.data(0, Qt.UserRole + 1) or {}
    if not data:
        return None
    name = str(data[1]) if len(data) > 1 else ''
    return (str(data[0]), str(meta.get('conn') or ''),
            str(meta.get('db') or ''), str(meta.get('table') or ''),
            name)


def _items(tree):
    """Pre-order nodes so parents are restored before children."""
    def walk(parent):
        for i in range(parent.childCount()):
            child = parent.child(i)
            yield child
            yield from walk(child)
    yield from walk(tree.tree.invisibleRootItem())


def capture_view_state(tree):
    expanded = set()
    selected = set()
    for item in _items(tree):
        if item.isExpanded():
            key = view_key(item)
            if key is not None:
                expanded.add(key)
        if item.isSelected():
            key = view_key(item)
            if key is not None:
                selected.add(key)
    current_chain = []
    current = tree.tree.currentItem()
    while current is not None:
        key = view_key(current)
        if key is not None:
            current_chain.append(key)
        current = current.parent()
    anchor = tree.tree.itemAt(QPoint(1, 1))
    anchor_key = view_key(anchor) if anchor is not None else None
    vbar = tree.tree.verticalScrollBar()
    hbar = tree.tree.horizontalScrollBar()
    return {
        'expanded': expanded,
        'selected': selected,
        'current_chain': current_chain,
        'anchor': anchor_key,
        'scroll_y': int(vbar.value()) if vbar is not None else 0,
        'scroll_x': int(hbar.value()) if hbar is not None else 0,
        'filter_text': tree.filter_edit.text(),
        'focus_filter': tree.filter_edit.hasFocus(),
        'focus_tree': tree.tree.hasFocus(),
        'search_columns': bool(getattr(tree, '_search_columns', False)),
        'search_current_connection': bool(
            getattr(tree, '_search_current_connection', False)),
    }


def _apply_expanded(tree, pending):
    """Expand every node whose key is pending; return still-missing keys."""
    keep = set(pending)
    for item in list(_items(tree)):
        key = view_key(item)
        if key not in keep:
            continue
        if not item.isExpanded():
            item.setExpanded(True)
        # A folder whose async children have not arrived yet may refuse to
        # expand (no child rows); keep it pending for the next resume pass.
        if item.isExpanded():
            keep.discard(key)
    return keep


def _find_key(tree, key):
    if key is None:
        return None
    for item in _items(tree):
        if view_key(item) == key:
            return item
    return None


def restore_view_state(tree, state):
    if not state:
        return
    if 'search_columns' in state:
        tree._search_columns = bool(state['search_columns'])
    if 'search_current_connection' in state:
        tree._search_current_connection = bool(
            state['search_current_connection'])
    pending = set(state.get('expanded') or ())
    # Expanding a database/tables folder can create the next level of nodes
    # synchronously (LIGHTDB_SYNC_TREE/unit tests); iterate to reach deep
    # table nodes that did not exist in the first pass.
    for _ in range(10):
        new_pending = _apply_expanded(tree, pending)
        if new_pending == pending:
            break
        pending = new_pending
    tree._pending_expansion = pending

    # Current item: use the deepest still-existing ancestor as a fallback.
    current_item = None
    for key in state.get('current_chain') or ():
        current_item = _find_key(tree, key)
        if current_item is not None:
            break
    if current_item is not None:
        tree.tree.setCurrentItem(current_item)

    for key in state.get('selected') or ():
        item = _find_key(tree, key)
        if item is not None:
            item.setSelected(True)

    filter_text = str(state.get('filter_text') or '').strip()
    if filter_text and tree.filter_edit.text() != filter_text:
        tree.filter_edit.blockSignals(True)
        tree.filter_edit.setText(filter_text)
        tree.filter_edit.blockSignals(False)
        tree._filter_text = filter_text.lower()
    if filter_text and tree._filter_text:
        try:
            tree._apply_filter_now()
        except Exception:
            pass
    if state.get('focus_filter'):
        tree.filter_edit.setFocus()
    elif state.get('focus_tree'):
        tree.tree.setFocus()

    tree._view_scroll_state = {
        'anchor': state.get('anchor'),
        'scroll_y': state.get('scroll_y', 0),
        'scroll_x': state.get('scroll_x', 0),
    }
    QTimer.singleShot(0, lambda: _restore_scroll(tree))


def resume_view_state(tree):
    """Re-apply expansions/scroll after an async table load delivers nodes."""
    pending = getattr(tree, '_pending_expansion', None)
    if pending:
        tree._pending_expansion = _apply_expanded(tree, pending)
    _restore_scroll(tree)


def _restore_scroll(tree):
    state = getattr(tree, '_view_scroll_state', None)
    if not state:
        return
    anchor = _find_key(tree, state.get('anchor'))
    vbar = tree.tree.verticalScrollBar()
    hbar = tree.tree.horizontalScrollBar()
    if anchor is not None:
        tree.tree.scrollToItem(anchor, QAbstractItemView.PositionAtTop)
        if hbar is not None:
            hbar.setValue(int(state.get('scroll_x') or 0))
        tree._view_scroll_state = None
        return
    # Anchor row is not loaded yet (async); fall back to numeric scroll, and
    # keep the state so a later resume can still align to the anchor row.
    if vbar is not None:
        vbar.setValue(int(state.get('scroll_y') or 0))
    if hbar is not None:
        hbar.setValue(int(state.get('scroll_x') or 0))


def _suspend_paint(tree):
    was_updates = tree.tree.updatesEnabled()
    was_animated = tree.tree.isAnimated()
    tree.tree.setUpdatesEnabled(False)
    tree.tree.setAnimated(False)
    return was_updates, was_animated


def _resume_paint(tree, flags):
    try:
        tree.tree.setUpdatesEnabled(flags[0])
        tree.tree.setAnimated(flags[1])
    except Exception:
        pass


def _set_refresh_status(tree, errors, i18n):
    if errors:
        tree.refresh_status_label.setText(
            i18n.t('status.refresh_failed').format(error='; '.join(errors)))
        tree.refresh_status_label.setStyleSheet('color: #f48771;')
    else:
        tree.refresh_status_label.setText(
            i18n.t('status.refreshed_connections').format(
                n=len(tree.connections)))
        tree.refresh_status_label.setStyleSheet('color: #89d185;')


def refresh_preserving(tree):
    """Full rebuild that preserves the user's view/filter/selection."""
    from ..utils.i18n import i18n

    try:
        from .object_tree_async import cancel_table_loaders
        cancel_table_loaders(tree)
    except Exception:
        pass
    try:
        from .object_tree_metadata import cancel_table_metadata_loaders
        cancel_table_metadata_loaders(tree)
    except Exception:
        pass
    try:
        from .object_tree_search import invalidate_column_index
        invalidate_column_index(tree)
    except Exception:
        pass
    state = capture_view_state(tree)
    flags = _suspend_paint(tree)
    errors = []
    try:
        tree.tree.clear()
        tree._table_cache.clear()
        tree._table_count = 0
        for name, conn in list(tree.connections.items()):
            info = conn.config
            try:
                tree.add_connection(info, conn)
            except Exception as exc:                  # noqa: BLE001
                errors.append(f'{name}: {exc}')
        tree._refresh_empty_hint()
    finally:
        _resume_paint(tree, flags)
    restore_view_state(tree, state)
    _set_refresh_status(tree, errors, i18n)
    return errors


def reload_connection_preserving(tree, item, name):
    """Reload one connection's DB children without losing nested view state."""
    from . import object_tree
    from ..utils.i18n import i18n

    state = capture_view_state(tree)
    flags = _suspend_paint(tree)
    errors = []
    try:
        try:
            from .object_tree_async import cancel_table_loaders
            cancel_table_loaders(tree, conn_name=name)
        except Exception:
            pass
        try:
            from .object_tree_metadata import cancel_table_metadata_loaders
            cancel_table_metadata_loaders(tree, conn_name=name)
        except Exception:
            pass
        for key in [k for k in list(tree._table_cache)
                    if k and k[0] == name]:
            tree._table_cache.pop(key, None)
        try:
            from .object_tree_search import invalidate_column_index
            invalidate_column_index(tree)
        except Exception:
            pass
        item.takeChildren()
        conn = tree.connections.get(name)
        if conn:
            try:
                for db in object_tree.MetadataLoader(conn).databases():
                    tree._add_db_node(item, name, db)
            except Exception as exc:                  # noqa: BLE001
                errors.append(f'{name}: {exc}')
    finally:
        _resume_paint(tree, flags)
    restore_view_state(tree, state)
    _set_refresh_status(tree, errors, i18n)
    return errors


def refresh_current(tree):
    """Refresh only the connection that owns the current tree item."""
    item = tree.tree.currentItem()
    conn_name = ''
    while item is not None:
        data = item.data(0, Qt.UserRole)
        if data and data[0] == 'conn':
            conn_name = str(data[1])
            break
        item = item.parent()
    root = tree._find_connection_item(conn_name) if conn_name else None
    if root is None:
        return refresh_preserving(tree)
    return reload_connection_preserving(tree, root, conn_name)


def _key_list(value):
    try:
        return tuple(value) if value else None
    except Exception:
        return None


def save_persisted_view(tree):
    """Persist expansion/filter/selection across sessions (object_browser)."""
    try:
        if tree.tree.topLevelItemCount() == 0:
            return False
        from .layout_store import save_layout_section
        state = capture_view_state(tree)
        payload = {
            'version': 1,
            'expanded': [list(k) for k in state['expanded']],
            'selected': [list(k) for k in state['selected']],
            'current_chain': [list(k) for k in state['current_chain']],
            'anchor': list(state['anchor']) if state['anchor'] else None,
            'scroll_y': int(state['scroll_y']),
            'scroll_x': int(state['scroll_x']),
            'filter_text': state['filter_text'],
            'search_columns': bool(getattr(tree, '_search_columns', False)),
            'search_current_connection': bool(
                getattr(tree, '_search_current_connection', False)),
        }
        return save_layout_section('object_browser', payload)
    except Exception:
        return False


def load_persisted_view():
    try:
        from .layout_store import load_layout_section
        raw = load_layout_section('object_browser')
        if not raw or raw.get('version') != 1:
            return None
        return {
            'expanded': {_key_list(k) for k in raw.get('expanded') or []
                         if _key_list(k) is not None},
            'selected': {_key_list(k) for k in raw.get('selected') or []
                         if _key_list(k) is not None},
            'current_chain': [_key_list(k)
                              for k in raw.get('current_chain') or []
                              if _key_list(k) is not None],
            'anchor': _key_list(raw.get('anchor')),
            'scroll_y': int(raw.get('scroll_y') or 0),
            'scroll_x': int(raw.get('scroll_x') or 0),
            'filter_text': str(raw.get('filter_text') or ''),
            'search_columns': bool(raw.get('search_columns')),
            'search_current_connection': bool(
                raw.get('search_current_connection')),
            'focus_filter': False,
            'focus_tree': False,
        }
    except Exception:
        return None
