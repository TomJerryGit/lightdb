"""Model layer for the Object Browser (v4.2.0).

The object tree stores plain Python ``ObjectNode`` objects behind a real
``QAbstractItemModel``.  ``ObjectTreeItem`` is a lightweight handle with a
``QTreeWidgetItem``-compatible API used by the existing Object Browser code
and tests; it is not a Qt widget item and owns no view state.

Keeping the nodes independent from widgets means inserts/removes use the
normal begin/end model signals, a QTreeView can virtualize painting, and
incremental table batches no longer create 500 widget items at once.
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QIcon


class ObjectNode:
    """One node in the Object Browser tree."""

    __slots__ = (
        'text', 'payload', 'meta', 'token', 'icon', 'tooltip', 'foreground',
        'font', 'indicator', 'extra_roles', 'children', 'parent', 'row',
        'attached',
    )

    def __init__(self, text='', indicator=False):
        self.text = str(text or '')
        self.payload = None
        self.meta = {}
        self.token = None
        self.icon = None
        self.tooltip = ''
        self.foreground = None
        self.font = None
        self.indicator = bool(indicator)
        self.extra_roles = {}
        self.children = []
        self.parent = None
        self.row = -1
        self.attached = False


class ObjectTreeModel(QAbstractItemModel):
    """In-memory tree model with stable node handles.

    Mutations go through ``append_child``/``append_children``/``remove_node``
    so views receive the correct model signals.  Nodes keep their own row
    index and an ``attached`` flag; stale handles from cancelled async loads
    simply stop resolving instead of touching a recycled widget.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.root_node = ObjectNode('')
        self.root_node.attached = True

    # ----- QAbstractItemModel basics -----

    def _node(self, index):
        if not index.isValid():
            return self.root_node
        if index.model() is not self:
            return None
        node = index.internalPointer()
        if node is None:
            return None
        if node is not self.root_node and not node.attached:
            return None
        return node

    def index(self, row, column, parent=QModelIndex()):
        if column != 0 or row < 0 or parent.column() > 0:
            return QModelIndex()
        parent_node = self._node(parent)
        if parent_node is None or row >= len(parent_node.children):
            return QModelIndex()
        return self.createIndex(row, column, parent_node.children[row])

    def parent(self, index):
        if not index.isValid() or index.model() is not self:
            return QModelIndex()
        node = index.internalPointer()
        if node is None or not node.attached:
            return QModelIndex()
        parent_node = node.parent if node is not None else None
        if parent_node is None or parent_node is self.root_node:
            return QModelIndex()
        if not parent_node.attached:
            return QModelIndex()
        return self.createIndex(parent_node.row, 0, parent_node)

    def rowCount(self, parent=QModelIndex()):
        if parent.column() > 0:
            return 0
        node = self._node(parent)
        return len(node.children) if node is not None else 0

    def columnCount(self, parent=QModelIndex()):
        return 1

    def hasChildren(self, parent=QModelIndex()):
        if parent.column() > 0:
            return False
        node = self._node(parent)
        if node is None:
            return False
        return bool(node.children) or node.indicator

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.model() is not self:
            return None
        node = index.internalPointer()
        if node is None or not node.attached:
            return None
        if role == Qt.DisplayRole or role == Qt.EditRole:
            return node.text
        if role == Qt.DecorationRole:
            return node.icon
        if role == Qt.ToolTipRole:
            return node.tooltip or None
        if role == Qt.FontRole:
            return QFont(node.font) if node.font is not None else None
        if role == Qt.ForegroundRole:
            if node.foreground is None:
                return None
            if isinstance(node.foreground, QColor):
                return QBrush(node.foreground)
            return node.foreground
        if role == Qt.UserRole:
            return node.payload
        if role == Qt.UserRole + 1:
            return node.meta
        if role == Qt.UserRole + 2:
            return node.token
        return node.extra_roles.get(role)

    def setData(self, index, value, role=Qt.EditRole):
        if not index.isValid() or index.model() is not self:
            return False
        node = index.internalPointer()
        if node is None or not node.attached:
            return False
        if role == Qt.DisplayRole or role == Qt.EditRole:
            node.text = '' if value is None else str(value)
        elif role == Qt.DecorationRole:
            node.icon = value
        elif role == Qt.ToolTipRole:
            node.tooltip = '' if value is None else str(value)
        elif role == Qt.FontRole:
            node.font = QFont(value) if value is not None else None
        elif role == Qt.ForegroundRole:
            if isinstance(value, QColor):
                node.foreground = QBrush(value)
            else:
                node.foreground = value
        elif role == Qt.UserRole:
            node.payload = value
        elif role == Qt.UserRole + 1:
            node.meta = value or {}
        elif role == Qt.UserRole + 2:
            node.token = value
        else:
            node.extra_roles[role] = value
        self.dataChanged.emit(index, index, [int(role)])
        return True

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemIsEnabled
        if index.model() is not self:
            return Qt.NoItemFlags
        node = index.internalPointer()
        if node is None or not node.attached:
            return Qt.NoItemFlags
        value = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if node is not None and node.payload:
            kind = node.payload[0] if isinstance(node.payload, (tuple, list)) else None
            if kind in ('table', 'column'):
                value |= Qt.ItemIsDragEnabled
        return value

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        return None

    # ----- Handle helpers and mutations -----

    def index_for(self, node):
        if (node is None or node is self.root_node or not node.attached):
            return QModelIndex()
        parent_node = node.parent
        if parent_node is None or not parent_node.attached:
            return QModelIndex()
        if parent_node is self.root_node:
            parent_index = QModelIndex()
        else:
            parent_index = self.index_for(parent_node)
            if not parent_index.isValid():
                return QModelIndex()
        if node.row < 0 or node.row >= len(parent_node.children):
            return QModelIndex()
        if parent_node.children[node.row] is not node:
            return QModelIndex()
        return self.index(node.row, 0, parent_index)

    def append_child(self, parent_node, node):
        if parent_node is None or not parent_node.attached:
            raise RuntimeError('parent node is not attached')
        parent_index = self.index_for(parent_node)
        row = len(parent_node.children)
        self.beginInsertRows(parent_index, row, row)
        node.parent = parent_node
        node.row = row
        node.attached = True
        parent_node.children.append(node)
        self.endInsertRows()
        return node

    def append_children(self, parent_node, nodes):
        nodes = list(nodes)
        if not nodes:
            return []
        if parent_node is None or not parent_node.attached:
            raise RuntimeError('parent node is not attached')
        parent_index = self.index_for(parent_node)
        start = len(parent_node.children)
        self.beginInsertRows(parent_index, start, start + len(nodes) - 1)
        for node in nodes:
            node.parent = parent_node
            node.row = len(parent_node.children)
            node.attached = True
            parent_node.children.append(node)
        self.endInsertRows()
        return nodes

    def _detach_subtree(self, node):
        node.attached = False
        node.parent = None
        node.row = -1
        for child in node.children:
            self._detach_subtree(child)

    def remove_node(self, node):
        if node is None or node is self.root_node or not node.attached:
            return False
        parent_node = node.parent
        if parent_node is None:
            return False
        row = node.row
        if row < 0 or row >= len(parent_node.children) or \
                parent_node.children[row] is not node:
            return False
        parent_index = self.index_for(parent_node)
        self.beginRemoveRows(parent_index, row, row)
        parent_node.children.pop(row)
        for i, child in enumerate(parent_node.children[row:], start=row):
            child.row = i
        self._detach_subtree(node)
        self.endRemoveRows()
        return True

    def take_children(self, node):
        if node is None or not node.attached or not node.children:
            return []
        children = list(node.children)
        parent_index = self.index_for(node)
        self.beginRemoveRows(parent_index, 0, len(children) - 1)
        node.children = []
        for child in children:
            self._detach_subtree(child)
        self.endRemoveRows()
        return children

    def clear(self):
        self.beginResetModel()
        for child in self.root_node.children:
            self._detach_subtree(child)
        self.root_node.children = []
        self.endResetModel()

    def iter_nodes(self, parent_node=None, recursive=True):
        parent = self.root_node if parent_node is None else parent_node
        for child in list(parent.children):
            yield child
            if recursive:
                yield from self.iter_nodes(child, recursive=True)


class ObjectTreeItem:
    """QTreeWidgetItem-compatible handle backed by ``ObjectTreeModel``.

    Creating ``ObjectTreeItem(view)`` appends a top-level row;
    ``ObjectTreeItem(parent_item)`` appends a child.  All state lives in the
    node/model, so the handle can be recreated cheaply by view helpers.
    """

    # Match Qt's QTreeWidgetItem.ItemChildIndicatorPolicy values.
    ShowIndicator = 0
    DontShowIndicator = 1
    DontShowIndicatorWhenChildless = 2

    __slots__ = ('_view', '_node', '__weakref__')

    def __init__(self, parent, strings=None, indicator=False):
        if isinstance(parent, ObjectTreeItem):
            view = parent._view
            parent_node = parent._node
        else:
            view = parent
            model = view.model()
            parent_node = model.root_node
        model = view.model()
        if not parent_node.attached:
            raise RuntimeError('parent item is no longer attached')
        node = ObjectNode(indicator=indicator)
        model.append_child(parent_node, node)
        self._view = view
        self._node = node
        self._cache(view)[id(node)] = self
        if strings is not None:
            if isinstance(strings, str):
                strings = [strings]
            if strings:
                self.setText(0, strings[0])

    @classmethod
    def _wrap(cls, view, node):
        cache = cls._cache(view)
        cached = cache.get(id(node))
        if cached is not None and cached._node is node:
            return cached
        obj = cls.__new__(cls)
        obj._view = view
        obj._node = node
        cache[id(node)] = obj
        return obj

    @staticmethod
    def _cache(view):
        cache = getattr(view, '_item_cache', None)
        if cache is None:
            cache = weakref.WeakValueDictionary()
            view._item_cache = cache
        return cache

    # ----- identity -----

    def __eq__(self, other):
        return isinstance(other, ObjectTreeItem) and self._node is other._node

    def __hash__(self):
        return id(self._node)

    def __repr__(self):
        return '<ObjectTreeItem %r>' % (self._node.text,)

    # ----- data roles -----

    def model(self):
        return self._view.model()

    def index(self):
        if self._node is self.model().root_node:
            return QModelIndex()
        return self.model().index_for(self._node)

    def data(self, column, role=Qt.DisplayRole):
        if column != 0 or self._node is self.model().root_node:
            return None
        return self._role_value(role)

    def _role_value(self, role):
        node = self._node
        if role == Qt.DisplayRole or role == Qt.EditRole:
            return node.text
        if role == Qt.DecorationRole:
            return node.icon
        if role == Qt.ToolTipRole:
            return node.tooltip or None
        if role == Qt.FontRole:
            return QFont(node.font) if node.font is not None else None
        if role == Qt.ForegroundRole:
            if node.foreground is None:
                return None
            if isinstance(node.foreground, QColor):
                return QBrush(node.foreground)
            return node.foreground
        if role == Qt.UserRole:
            return node.payload
        if role == Qt.UserRole + 1:
            return node.meta
        if role == Qt.UserRole + 2:
            return node.token
        return node.extra_roles.get(role)

    def is_attached(self):
        return bool(self._node.attached)

    def setData(self, column, role, value):
        if column != 0 or self._node is self.model().root_node:
            return False
        if not self._node.attached:
            return False
        return self.model().setData(self.index(), value, role)

    def text(self, column=0):
        if column != 0:
            return ''
        return self._node.text

    def setText(self, column, text):
        if column != 0:
            return
        self.setData(0, Qt.DisplayRole, text)

    def icon(self, column=0):
        if column != 0:
            return QIcon()
        return QIcon(self._node.icon) if self._node.icon is not None else QIcon()

    def setIcon(self, column, icon):
        if column != 0:
            return
        self.setData(0, Qt.DecorationRole, icon)

    def setForeground(self, column, brush):
        if column != 0:
            return
        self.setData(0, Qt.ForegroundRole, brush)

    def font(self, column=0):
        if column != 0:
            return QFont()
        if self._node.font is not None:
            return QFont(self._node.font)
        return QFont()

    def setFont(self, column, font):
        if column != 0:
            return
        self.setData(0, Qt.FontRole, font)

    def toolTip(self, column=0):
        if column != 0:
            return ''
        return self._node.tooltip or ''

    def setToolTip(self, column, text):
        if column != 0:
            return
        self.setData(0, Qt.ToolTipRole, text)

    # ----- structure -----

    def childCount(self):
        return len(self._node.children)

    def child(self, index):
        if 0 <= index < len(self._node.children):
            return ObjectTreeItem._wrap(self._view, self._node.children[index])
        return None

    def parent(self):
        parent_node = self._node.parent
        if parent_node is None or parent_node is self.model().root_node:
            return None
        return ObjectTreeItem._wrap(self._view, parent_node)

    def takeChildren(self):
        if self._node is self.model().root_node or not self._node.attached:
            return []
        children = self.model().take_children(self._node)
        return [ObjectTreeItem._wrap(self._view, child) for child in children]

    def removeChild(self, child):
        if isinstance(child, ObjectTreeItem) and child._node.parent is self._node:
            self._view._remove_node_with_fallback(child._node)

    def setChildIndicatorPolicy(self, policy):
        if isinstance(policy, bool):
            normalized = self.ShowIndicator if policy else self.DontShowIndicatorWhenChildless
        else:
            name = getattr(policy, 'name', '')
            if name == 'ShowIndicator':
                normalized = self.ShowIndicator
            elif name == 'DontShowIndicator':
                normalized = self.DontShowIndicator
            elif name == 'DontShowIndicatorWhenChildless':
                normalized = self.DontShowIndicatorWhenChildless
            else:
                try:
                    normalized = int(getattr(policy, 'value', policy))
                except (TypeError, ValueError):
                    normalized = (self.ShowIndicator if policy
                                  else self.DontShowIndicatorWhenChildless)
        show = normalized == self.ShowIndicator
        changed = show != self._node.indicator
        self._node.indicator = show
        if changed and self._node.attached and self._node is not self.model().root_node:
            index = self.index()
            if index.isValid():
                self.model().dataChanged.emit(index, index, [])

    # ----- view state (lives in the QTreeView, not the node) -----

    def setExpanded(self, expanded):
        index = self.index()
        if index.isValid():
            self._view.setExpanded(index, bool(expanded))

    def isExpanded(self):
        index = self.index()
        return bool(index.isValid() and self._view.isExpanded(index))

    def setHidden(self, hidden):
        if self._node is self.model().root_node or not self._node.attached:
            return
        parent_index = self.index().parent()
        self._view.setRowHidden(self._node.row, parent_index, bool(hidden))

    def isHidden(self):
        if self._node is self.model().root_node:
            return False
        if not self._node.attached:
            return True
        index = self.index()
        if not index.isValid():
            return True
        return bool(self._view.isRowHidden(self._node.row, index.parent()))

    def setSelected(self, selected):
        index = self.index()
        if not index.isValid():
            return
        selection = self._view.selectionModel()
        if selection is None:
            return
        from PySide6.QtCore import QItemSelectionModel
        flag = QItemSelectionModel.SelectionFlag.Rows
        if selected:
            flag |= QItemSelectionModel.SelectionFlag.Select
        else:
            flag |= QItemSelectionModel.SelectionFlag.Deselect
        selection.select(index, flag)

    def isSelected(self):
        index = self.index()
        if not index.isValid():
            return False
        selection = self._view.selectionModel()
        return bool(selection is not None and selection.isSelected(index))
