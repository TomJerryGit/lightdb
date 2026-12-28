"""QTreeView-based Object Browser view (v4.2.0).

The view keeps a small set of ``QTreeWidget``-style convenience methods so
existing Object Browser code (and the context menu / state helpers) can keep
working while the real storage and painting go through ``ObjectTreeModel``.
"""
from __future__ import annotations

import fnmatch
import json

from PySide6.QtCore import (
    QItemSelectionModel, QMimeData, QModelIndex, Qt, Signal,
)
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QAbstractItemView, QTreeView

from .object_tree_model import ObjectTreeItem, ObjectTreeModel


class _DraggableTree(QTreeView):
    """QTreeView with drag payloads and ObjectTreeItem compatibility helpers."""

    currentItemChanged = Signal(object, object)
    itemExpanded = Signal(object)
    itemDoubleClicked = Signal(object, int)

    def __init__(self, owner=None, model=None):
        super().__init__(owner)
        self.owner = owner
        self._model = model if model is not None else ObjectTreeModel(self)
        self.setModel(self._model)
        self.setUniformRowHeights(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setDefaultDropAction(Qt.CopyAction)
        self._root_item = ObjectTreeItem._wrap(self, self._model.root_node)
        selection = self.selectionModel()
        if selection is not None:
            selection.currentChanged.connect(self._emit_current_changed)
        self.expanded.connect(self._on_expanded)
        self.doubleClicked.connect(self._on_double_clicked)

    # ----- QTreeWidget-compatible signals -----

    def _emit_current_changed(self, current, previous):
        cur = self._wrap(current) if current.isValid() else None
        prev = self._wrap(previous) if previous.isValid() else None
        self.currentItemChanged.emit(cur, prev)

    def _on_expanded(self, index):
        item = self._wrap(index)
        if item is not None:
            self.itemExpanded.emit(item)

    def _on_double_clicked(self, index):
        item = self._wrap(index)
        if item is not None:
            self.itemDoubleClicked.emit(item, index.column())

    def _wrap(self, index):
        if not index.isValid():
            return None
        node = index.internalPointer()
        if node is None:
            return None
        return ObjectTreeItem._wrap(self, node)

    # ----- QTreeWidget-compatible item API -----

    def invisibleRootItem(self):
        return self._root_item

    def topLevelItemCount(self):
        return self._model.rowCount(QModelIndex())

    def topLevelItem(self, index):
        model_index = self._model.index(index, 0, QModelIndex())
        return self._wrap(model_index)

    def currentItem(self):
        return self._wrap(self.currentIndex())

    def setCurrentItem(self, item):
        if item is None:
            self.selectionModel().clear()
            return
        index = item.index() if isinstance(item, ObjectTreeItem) else item
        if not isinstance(index, QModelIndex) or not index.isValid():
            return
        self.selectionModel().setCurrentIndex(
            index,
            QItemSelectionModel.SelectionFlag.ClearAndSelect
            | QItemSelectionModel.SelectionFlag.Rows)

    def selectedItems(self):
        selection = self.selectionModel()
        if selection is None:
            return []
        return [self._wrap(index) for index in selection.selectedRows(0)
                if self._wrap(index) is not None]

    def itemAt(self, pos):
        return self._wrap(self.indexAt(pos))

    def indexOfTopLevelItem(self, item):
        if not isinstance(item, ObjectTreeItem):
            return -1
        node = item._node
        if node.attached and node.parent is self._model.root_node:
            return node.row
        return -1

    def takeTopLevelItem(self, index):
        root = self._model.root_node
        if not (0 <= index < len(root.children)):
            return None
        node = root.children[index]
        item = ObjectTreeItem._wrap(self, node)
        self._remove_node_with_fallback(node)
        return item

    def _is_descendant(self, ancestor, node):
        while node is not None:
            if node is ancestor:
                return True
            node = node.parent
        return False

    def _remove_node_with_fallback(self, node):
        """Remove one node; mirror QTreeWidget's current-row fallback.

        When the removed row is the current row, Qt selects the following
        sibling, else the previous sibling, else the parent.  Removing an
        ancestor of the current row leaves no current row.
        """
        if node is None:
            return False
        parent = node.parent
        row = node.row
        current = self.currentIndex()
        current_node = current.internalPointer() if current.isValid() else None
        current_exact = current_node is node
        current_inside = (current_node is not None
                          and self._is_descendant(node, current_node))
        if not self._model.remove_node(node):
            return False
        selection = self.selectionModel()
        if current_exact:
            fallback = None
            siblings = parent.children if parent is not None else []
            if siblings:
                fallback = siblings[min(max(row, 0), len(siblings) - 1)]
            elif parent is not None and parent is not self._model.root_node:
                fallback = parent
            if fallback is not None:
                fallback_index = self._model.index_for(fallback)
                if fallback_index.isValid():
                    selection.clearSelection()
                    selection.setCurrentIndex(
                        fallback_index,
                        QItemSelectionModel.SelectionFlag.ClearAndSelect
                        | QItemSelectionModel.SelectionFlag.Rows)
                else:
                    selection.clear()
            else:
                selection.clear()
        elif current_inside:
            selection.clear()
        return True

    def findItems(self, text, flags=None, column=0):
        if column != 0:
            return []
        if flags is None:
            flags = Qt.MatchExactly
        pattern = str(text)
        wildcard = bool(flags & Qt.MatchWildcard)
        contains = bool(flags & Qt.MatchContains)
        starts = bool(flags & Qt.MatchStartsWith)
        ends = bool(flags & Qt.MatchEndsWith)
        case_sensitive = bool(flags & Qt.MatchCaseSensitive)
        recursive = bool(flags & Qt.MatchRecursive)
        needle = pattern if case_sensitive else pattern.lower()
        parents = [self._model.root_node]
        found = []
        while parents:
            parent = parents.pop(0)
            for node in list(parent.children):
                value = node.text
                hay = value if case_sensitive else value.lower()
                if wildcard:
                    ok = fnmatch.fnmatchcase(hay, needle)
                elif contains:
                    ok = needle in hay
                elif starts:
                    ok = hay.startswith(needle)
                elif ends:
                    ok = hay.endswith(needle)
                else:
                    ok = hay == needle
                if ok:
                    found.append(ObjectTreeItem._wrap(self, node))
                if recursive:
                    parents.append(node)
        return found

    def scrollToItem(self, item, hint=QAbstractItemView.PositionAtTop):
        if isinstance(item, ObjectTreeItem):
            index = item.index()
        else:
            index = item
        if isinstance(index, QModelIndex) and index.isValid():
            self.scrollTo(index, hint)

    def clear(self):
        self._model.clear()

    # ----- drag payloads -----

    def startDrag(self, supported_actions):
        item = self.currentItem()
        payload = self.owner.drag_payload(item) if item is not None else None
        if not payload:
            return
        mime = QMimeData()
        mime.setData(self.owner.DRAG_MIME,
                     json.dumps(payload, ensure_ascii=False).encode('utf-8'))
        mime.setText(payload['text'])
        factory = getattr(self.owner, '_create_drag', None)
        drag = factory(mime) if factory is not None else QDrag(self)
        if factory is None:
            drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)
