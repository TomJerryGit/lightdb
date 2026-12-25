"""左侧对象浏览器：连接 / 数据库 / 表（P1-6：懒加载 + 右键菜单）"""
import json
import os
import re
import threading
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTreeWidget, QTreeWidgetItem,
    QMenu, QMessageBox, QInputDialog, QToolBar, QLineEdit,
    QPushButton, QHBoxLayout, QLabel, QApplication, QAbstractItemView,
    QToolButton, QFileDialog, QComboBox, QSizePolicy,
)
from PySide6.QtCore import Qt, Signal, QMimeData, QTimer, QSize, QObject
from PySide6.QtGui import (
    QAction, QIcon, QFont, QColor, QDrag, QPixmap, QPainter, QPen,
    QKeySequence, QShortcut)

from ..db.connection import DBConnection
from ..db.metadata import MetadataLoader
from ..utils.i18n import i18n
from .theme import icon_color, theme_color
from .state_views import EmptyStateLabel
from .perf import timed


# 2026-12-03：Navicat 风格单色树图标（不再用 emoji，颜色跟随主题）
_ICON_CACHE = {}


def mono_tree_icon(kind):
    color = icon_color()
    key = (kind, color)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached
    pix = QPixmap(16, 16)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.3)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    if kind == NODE_DB:
        painter.drawEllipse(3, 2, 10, 4)
        painter.drawLine(3, 4, 3, 12)
        painter.drawLine(13, 4, 13, 12)
        painter.drawArc(3, 10, 10, 4, 180 * 16, 180 * 16)
    elif kind == NODE_TABLE:
        painter.drawRect(2, 3, 12, 10)
        painter.drawLine(2, 6, 14, 6)
        painter.drawLine(6, 6, 6, 13)
        painter.drawLine(10, 6, 10, 13)
    elif kind == NODE_COLUMN:
        painter.drawRect(4, 2, 8, 12)
        painter.drawLine(4, 5, 12, 5)
        painter.drawLine(6, 8, 10, 8)
        painter.drawLine(6, 11, 10, 11)
    elif kind == NODE_INDEX:
        painter.drawLine(3, 4, 13, 4)
        painter.drawLine(3, 8, 13, 8)
        painter.drawLine(3, 12, 13, 12)
        painter.drawLine(5, 2, 5, 14)
    elif kind == 'refresh':
        painter.drawArc(3, 3, 10, 10, 45 * 16, 270 * 16)
        painter.drawLine(12, 3, 12, 7)
        painter.drawLine(12, 3, 8, 3)
    elif kind == 'copy':
        painter.drawRect(2, 4, 8, 9)
        painter.drawRect(6, 2, 8, 9)
    elif kind == 'delete':
        painter.drawLine(3, 4, 13, 4)
        painter.drawRect(5, 5, 6, 8)
        painter.drawLine(6, 2, 10, 2)
    elif kind == 'code':
        painter.drawLine(5, 4, 2, 8)
        painter.drawLine(2, 8, 5, 12)
        painter.drawLine(11, 4, 14, 8)
        painter.drawLine(14, 8, 11, 12)
    elif kind == 'eye':
        painter.drawEllipse(2, 5, 12, 6)
        painter.drawEllipse(7, 7, 2, 2)
    elif kind == 'plus':
        painter.drawLine(8, 3, 8, 13)
        painter.drawLine(3, 8, 13, 8)
    elif kind == 'edit':
        painter.drawLine(3, 13, 4, 9)
        painter.drawLine(4, 9, 11, 2)
        painter.drawLine(11, 2, 14, 5)
        painter.drawLine(14, 5, 7, 12)
    elif kind == 'import':
        painter.drawLine(8, 2, 8, 10)
        painter.drawLine(5, 7, 8, 10)
        painter.drawLine(11, 7, 8, 10)
        painter.drawLine(3, 13, 13, 13)
    elif kind == 'export':
        painter.drawLine(8, 12, 8, 4)
        painter.drawLine(5, 7, 8, 4)
        painter.drawLine(11, 7, 8, 4)
        painter.drawLine(3, 13, 13, 13)
    elif kind == 'stats':
        painter.drawLine(3, 13, 3, 8)
        painter.drawLine(7, 13, 7, 5)
        painter.drawLine(11, 13, 11, 2)
        painter.drawLine(2, 13, 14, 13)
    elif kind == NODE_CONN:
        painter.drawEllipse(3, 3, 6, 6)
        painter.drawLine(9, 9, 13, 13)
        painter.drawLine(13, 9, 13, 13)
        painter.drawLine(9, 13, 13, 13)
    else:                                   # 文件夹 / 其它对象
        painter.drawRect(2, 4, 12, 9)
        painter.drawLine(2, 6, 8, 6)
        painter.drawLine(2, 4, 6, 4)
        painter.drawLine(6, 4, 8, 6)
    painter.end()
    icon = QIcon(pix)
    _ICON_CACHE[key] = icon
    return icon


# 节点类型
NODE_CONN = 'conn'
NODE_CONN_GROUP = 'conn_group'
NODE_DB = 'db'
NODE_TABLE_FOLDER = 'tables'
NODE_TABLE = 'table'
NODE_COLUMN = 'column'
NODE_INDEX_FOLDER = 'indexes'
NODE_INDEX = 'index'
NODE_PROC_FOLDER = 'procedures'
NODE_PROC = 'procedure'
NODE_FUNC_FOLDER = 'functions'
NODE_FUNC = 'function'
NODE_TRIGGER_FOLDER = 'triggers'
NODE_TRIGGER = 'trigger'
NODE_EVENT_FOLDER = 'events'
NODE_EVENT = 'event'
NODE_TABLES_RETRY = 'tables_retry'

# task-89：大树防护 —— 单库一次最多插入 500 张表，避免 1000+ 表瞬间建节点
TABLE_RENDER_LIMIT = 500
TABLE_FILTER_DEBOUNCE_MS = 220

# 表节点占位子项文本（说明"展开时才加载"）
_LOADING_TEXT = "加载中..."


class _DraggableTree(QTreeWidget):
    """G2：支持拖表/列到 SQL 编辑器（自定义 MIME + 文本兜底）。"""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setDefaultDropAction(Qt.CopyAction)

    def startDrag(self, supported_actions):
        item = self.currentItem()
        payload = self.owner.drag_payload(item) if item is not None else None
        if not payload:
            return
        mime = QMimeData()
        mime.setData(self.owner.DRAG_MIME,
                     json.dumps(payload, ensure_ascii=False).encode('utf-8'))
        mime.setText(payload['text'])
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


class _TreeLoadSignals(QObject):
    tables_ready = Signal(object, int, object, str)  # folder, token, tables, error


class ObjectTree(QWidget):
    """对象浏览器"""

    table_double_clicked = Signal(str)       # table_name
    new_connection_requested = Signal()
    notified = Signal(str)
    query_requested = Signal(str)            # sql（当前编辑器执行）
    new_query_requested = Signal(str)        # sql（新查询页，不自动执行）
    connection_selected = Signal(object)     # DBConnection
    # G1：把对象管理动作接到 MainWindow（设计表/导入/导出）
    design_table_requested = Signal(str, str, str)   # conn, db, table
    import_data_requested = Signal(str, str, str)
    export_data_requested = Signal(str, str, str)
    DRAG_MIME = 'application/x-lightdb-object'

    def __init__(self, parent=None):
        super().__init__(parent)
        self.connections = {}       # conn_name -> DBConnection
        # P1-6 表级缓存：key=(conn_name, db, table) -> {'columns','indexes','triggers'}
        self._table_cache = {}
        self._tree_load_signals = _TreeLoadSignals(self)
        self._tree_load_signals.tables_ready.connect(self._on_tables_ready)
        self._build_ui()
        self._refresh_empty_hint()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部工具栏
        bar = QWidget()
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(4, 4, 4, 4)
        bar_layout.setSpacing(4)

        self.filter_edit = QLineEdit()
        self.filter_edit.setMinimumWidth(90)
        self.filter_edit.setPlaceholderText(
            i18n.t('tree.filter_placeholder'))
        self.filter_edit.setAccessibleName(
            i18n.t('tree.filter_placeholder'))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._apply_filter)
        self.filter_edit.returnPressed.connect(
            self._open_first_filter_match)
        self._filter_clear_shortcut = QShortcut(
            QKeySequence(Qt.Key_Escape), self.filter_edit)
        self._filter_clear_shortcut.setContext(
            Qt.WidgetWithChildrenShortcut)
        self._filter_clear_shortcut.activated.connect(self._clear_filter)
        bar_layout.addWidget(self.filter_edit)

        self.group_filter = QComboBox()
        self.group_filter.setFixedWidth(112)
        self.group_filter.addItem(i18n.t('tree.all_groups'), '')
        self.group_filter.setToolTip(i18n.t('tree.group_filter_tip'))
        self.group_filter.currentIndexChanged.connect(
            lambda _i: self._apply_group_filter())
        bar_layout.addWidget(self.group_filter)

        new_btn = QToolButton()
        new_btn.setText("＋")
        new_btn.setFixedWidth(26)
        new_btn.setAutoRaise(True)
        new_btn.setToolTip(i18n.t('tree.new_tip'))
        new_btn.setAccessibleName(i18n.t('tree.new_tip'))
        new_btn.clicked.connect(
            lambda: self.new_connection_requested.emit())
        bar_layout.addWidget(new_btn)

        refresh_btn = QToolButton()
        refresh_btn.setIcon(mono_tree_icon('refresh'))
        refresh_btn.setIconSize(QSize(14, 14))
        refresh_btn.setFixedWidth(28)
        refresh_btn.setAutoRaise(True)
        refresh_btn.setToolTip(i18n.t('tree.refresh_tip'))
        refresh_btn.setAccessibleName(i18n.t('tree.refresh_tip'))
        refresh_btn.clicked.connect(self._refresh_with_feedback)
        self.refresh_btn = refresh_btn
        bar_layout.addWidget(refresh_btn)
        self.refresh_status_label = QLabel('')
        self.refresh_status_label.setStyleSheet('color: #8a8a8a;')
        self.refresh_status_label.setObjectName('tree_refresh_status')
        # v4.1.1: 状态文案不再参与最小宽度计算。之前刷新后的
        # "已刷新对象树（N 个连接）" 会把 left dock 的最小宽度从 292
        # 推到 436–462px，导致拖不回去、浮动后停靠又弹宽。
        self.refresh_status_label.setSizePolicy(
            QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.refresh_status_label.setMinimumWidth(0)
        self.refresh_status_label.setVisible(False)
        bar_layout.addWidget(self.refresh_status_label)

        layout.addWidget(bar)

        # 未连接空态（2026-12-03）：不插入树节点，避免影响 topLevelItemCount
        self.empty_hint = EmptyStateLabel(i18n.t('tree.empty_html'))
        self.empty_hint.setStyleSheet(
            'color: #6b6b6b; padding: 24px;')
        layout.addWidget(self.empty_hint, 1)

        # 树
        self.tree = _DraggableTree(self)
        self.tree.setHeaderHidden(True)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_menu)
        self.tree.itemDoubleClicked.connect(self._on_double_click)
        self.tree.itemExpanded.connect(self._on_expand)
        self.tree.setIndentation(14)
        self.tree.setIconSize(QSize(16, 16))
        self.tree.setAnimated(True)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.tree)

        # 过滤结果 badge 浮在树上，不参与工具栏最小宽度计算。
        self.filter_count_label = QLabel(self.tree)
        self.filter_count_label.setObjectName('treeFilterCount')
        self.filter_count_label.setAttribute(
            Qt.WA_TransparentForMouseEvents, True)
        self.filter_count_label.setStyleSheet(
            'QLabel#treeFilterCount { color: %s; padding: 2px 5px; }'
            % theme_color('fg_dim'))
        self.filter_count_label.setVisible(False)

        # 隐藏的刷新用
        self._filter_text = ""
        # task-89：过滤防抖（大树才启用；小树保持即时，兼容既有交互）
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(TABLE_FILTER_DEBOUNCE_MS)
        self._filter_timer.timeout.connect(self._apply_filter_now)
        self._table_count = 0
        from .object_tree_toolbar import install_more_menu
        install_more_menu(self)

    # ==================== 对外接口 ====================

    def _find_group_item(self, group):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            data = item.data(0, Qt.UserRole)
            if data and data[0] == NODE_CONN_GROUP and data[1] == group:
                return item
        return None

    def _connection_items(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            data = top.data(0, Qt.UserRole)
            if data and data[0] == NODE_CONN:
                yield top
            elif data and data[0] == NODE_CONN_GROUP:
                for j in range(top.childCount()):
                    child = top.child(j)
                    cdata = child.data(0, Qt.UserRole)
                    if cdata and cdata[0] == NODE_CONN:
                        yield child

    def _find_connection_item(self, name):
        for item in self._connection_items():
            data = item.data(0, Qt.UserRole)
            if data and data[0] == NODE_CONN and data[1] == name:
                return item
        return None

    def _populate_group_filter(self):
        current = self.group_filter.currentData()
        groups = sorted({
            str(getattr(conn.config, 'group', '') or '').strip()
            for conn in self.connections.values()
            if str(getattr(conn.config, 'group', '') or '').strip()})
        self.group_filter.blockSignals(True)
        self.group_filter.clear()
        self.group_filter.addItem(i18n.t('tree.all_groups'), '')
        self.group_filter.addItem(i18n.t('tree.ungrouped'), '__none__')
        for group in groups:
            self.group_filter.addItem(group, group)
        index = self.group_filter.findData(current) if current else 0
        self.group_filter.setCurrentIndex(index if index >= 0 else 0)
        self.group_filter.blockSignals(False)
        self._apply_group_filter()

    def _set_group_filter(self, group):
        index = self.group_filter.findData(group)
        if index >= 0:
            self.group_filter.setCurrentIndex(index)
            self._apply_group_filter()

    def _apply_group_filter(self):
        if not hasattr(self, 'group_filter'):
            return
        target = self.group_filter.currentData() or ''
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            data = item.data(0, Qt.UserRole)
            if not data:
                continue
            if data[0] == NODE_CONN_GROUP:
                visible = not target or (
                    target != '__none__' and data[1] == target)
            elif data[0] == NODE_CONN:
                meta = item.data(0, Qt.UserRole + 1) or {}
                group = str(meta.get('group') or '').strip()
                visible = not target or (
                    target == '__none__' and not group) or group == target
            else:
                continue
            item.setHidden(not visible)

    def add_connection(self, info, conn: DBConnection):
        """添加一个连接节点"""
        self.connections[info.name] = conn

        root = QTreeWidgetItem(self.tree)
        label = info.name
        group = str(getattr(info, 'group', '') or '').strip()
        if group:
            label = f'{info.name}  ·  {group}'
            group_item = self._find_group_item(group)
            if group_item is None:
                group_item = QTreeWidgetItem(self.tree)
                group_item.setText(0, group)
                group_item.setIcon(0, mono_tree_icon('folder'))
                group_item.setData(0, Qt.UserRole, (NODE_CONN_GROUP, group))
                group_item.setData(0, Qt.UserRole + 1, {'group': group})
                font = group_item.font(0)
                font.setBold(True)
                group_item.setFont(0, font)
                group_item.setExpanded(True)
            root = QTreeWidgetItem(group_item)
        root.setText(0, label)
        root.setIcon(0, mono_tree_icon(NODE_CONN))
        color = str(getattr(info, 'color', '') or '').strip()
        if color:
            root.setForeground(0, QColor(color))
        tip = f'{info.host}:{info.port} 用户 {info.user}'
        if group:
            tip += f'  分组: {group}'
        root.setToolTip(0, tip)
        root.setData(0, Qt.UserRole, (NODE_CONN, info.name))
        root.setData(0, Qt.UserRole + 1, {'host': info.host,
                                          'port': info.port,
                                          'user': info.user,
                                          'group': group})
        root.setExpanded(True)
        font = root.font(0)
        font.setBold(True)
        root.setFont(0, font)

        # 第一棵树节点自动成为「当前连接」：否则连上了也是 `未连接`——
        # `get_current_connection()` 只看 `tree.currentItem()`，而 Qt 插入
        # 节点时**不会**自动设置 current（实测：插入后 currentItem() 仍为
        # None，于是刚连上的连接用不了，查询还会弹「请先选择一个连接」）。
        # 已经有当前项时不动它（不抢用户的选择）。
        if self.tree.currentItem() is None:
            self.tree.setCurrentItem(root)

        # 加载数据库
        try:
            loader = MetadataLoader(conn)
            for db in loader.databases():
                self._add_db_node(root, info.name, db)
        except Exception as e:
            err_item = QTreeWidgetItem(root)
            err_item.setText(
            0, '⚠ ' + i18n.t('tree.load_failed').format(error=e))
            err_item.setForeground(0, QColor("#f48771"))
        self._refresh_empty_hint()
        self._populate_group_filter()

    def select_connection(self, name: str) -> bool:
        """把 `name` 这条连接设为「当前连接」（找不到返回 False）。

        用于自动连接后**主动选中** `last_connection`：这样
        `get_current_connection()` / `MainWindow._get_current_conn()` 立刻
        返回它，用户不必先去树里点一下。
        """
        item = self._find_connection_item(name)
        if item is not None:
            self.tree.setCurrentItem(item)
            return True
        return False

    def remove_connection(self, name: str):
        item = self._find_connection_item(name)
        if item is not None:
            parent = item.parent()
            if parent is not None:
                parent.removeChild(item)
                if parent.data(0, Qt.UserRole) and \
                        parent.data(0, Qt.UserRole)[0] == NODE_CONN_GROUP \
                        and parent.childCount() == 0:
                    idx = self.tree.indexOfTopLevelItem(parent)
                    if idx >= 0:
                        self.tree.takeTopLevelItem(idx)
            else:
                idx = self.tree.indexOfTopLevelItem(item)
                if idx >= 0:
                    self.tree.takeTopLevelItem(idx)
        if name in self.connections:
            try:
                self.connections[name].close()
            except Exception:
                pass
            del self.connections[name]
        self._refresh_empty_hint()
        self._populate_group_filter()

    def _refresh_empty_hint(self):
        """有连接时显示树，无连接时显示居中的空态提示。"""
        hint = getattr(self, 'empty_hint', None)
        if hint is not None:
            empty = not self.connections
            hint.setVisible(empty)
            self.tree.setVisible(not empty)

    def refresh_all(self):
        """重建整棵树，保留展开/选择/滚动/过滤状态（v4.1.2）。"""
        from .object_tree_state import refresh_preserving
        return refresh_preserving(self)

    def _refresh_with_feedback(self):
        """刷新按钮：保留文本状态（测试/无障碍可读），同时用 toast 告知用户。"""
        errors = self.refresh_all()
        label = getattr(self, 'refresh_status_label', None)
        if label is not None and label.text():
            self.notified.emit(label.text())
        return errors

    def get_current_connection(self):
        item = self.tree.currentItem()
        if not item:
            return None
        # 向上找连接节点
        while item:
            data = item.data(0, Qt.UserRole)
            if data and data[0] == NODE_CONN:
                return self.connections.get(data[1])
            item = item.parent()
        return None

    def get_current_database(self):
        item = self.tree.currentItem()
        if not item:
            return None
        while item:
            data = item.data(0, Qt.UserRole)
            if data and data[0] == NODE_DB:
                return data[1]
            item = item.parent()
        return None

    # ==================== 节点构建 ====================

    def _add_db_node(self, parent: QTreeWidgetItem, conn_name: str, db_name: str):
        item = QTreeWidgetItem(parent)
        item.setText(0, db_name)
        item.setIcon(0, mono_tree_icon(NODE_DB))
        item.setData(0, Qt.UserRole, (NODE_DB, db_name))
        item.setData(0, Qt.UserRole + 1, {'conn': conn_name})
        # 惰性加载：先放一个占位节点
        QTreeWidgetItem(item).setText(0, i18n.t('tree.loading'))

    @timed('tree-expand')
    def _load_db_children(self, item: QTreeWidgetItem):
        """展开数据库节点时加载子节点"""
        item.takeChildren()
        data = item.data(0, Qt.UserRole)
        if not data or data[0] != NODE_DB:
            return
        db_name = data[1]
        conn_name = item.data(0, Qt.UserRole + 1).get('conn')
        conn = self.connections.get(conn_name)
        if not conn:
            return

        # 切换数据库
        try:
            conn.switch_database(db_name)
        except Exception as e:
            err = QTreeWidgetItem(item)
            err.setText(0, f"⚠ {e}")
            return

        loader = MetadataLoader(conn)

        # 表文件夹
        tables_folder = QTreeWidgetItem(item)
        tables_folder.setText(0, i18n.t('tree.tables'))
        tables_folder.setIcon(0, mono_tree_icon('folder'))
        tables_folder.setData(0, Qt.UserRole, (NODE_TABLE_FOLDER, 'tables'))
        tables_folder.setData(0, Qt.UserRole + 1, {'conn': conn_name, 'db': db_name})

        try:
            if os.environ.get('LIGHTDB_SYNC_TREE') == '1':
                # task-89：500+ 表批量插入期间关闭动画/重绘，避免展开卡死 UI
                self.tree.setUpdatesEnabled(False)
                self.tree.setAnimated(False)
                tables = list(loader.tables())
                shown = 0
                for t in tables:
                    if shown >= TABLE_RENDER_LIMIT:
                        note = QTreeWidgetItem(tables_folder)
                        note.setText(
                            0, i18n.t('tree.limit_note').format(
                                limit=TABLE_RENDER_LIMIT,
                                total=len(tables)))
                        note.setForeground(0, QColor('#d7ba7d'))
                        break
                    self._add_table_node(tables_folder, conn_name, db_name, t)
                    shown += 1
                self._table_count += shown
            else:
                tables_folder.setText(0, i18n.t('tree.tables_loading'))
                self._start_table_loader(conn, conn_name, db_name,
                                         tables_folder)
                self._create_lazy_info_folders(item, conn_name, db_name)
                return
        except Exception:
            pass

        # 存储过程
        proc_folder = QTreeWidgetItem(item)
        proc_folder.setText(0, i18n.t('tree.procedures'))
        proc_folder.setIcon(0, mono_tree_icon('folder'))
        proc_folder.setData(0, Qt.UserRole, (NODE_PROC_FOLDER, 'procedures'))
        proc_folder.setData(0, Qt.UserRole + 1, {'conn': conn_name, 'db': db_name})
        try:
            for p in loader.procedures():
                pitem = QTreeWidgetItem(proc_folder)
                pitem.setText(0, p)
                pitem.setData(0, Qt.UserRole, (NODE_PROC, p))
                pitem.setData(0, Qt.UserRole + 1,
                              {'conn': conn_name, 'db': db_name})
        except Exception:
            pass

        # 函数
        fn_folder = QTreeWidgetItem(item)
        fn_folder.setText(0, i18n.t('tree.functions'))
        fn_folder.setIcon(0, mono_tree_icon('folder'))
        fn_folder.setData(0, Qt.UserRole, (NODE_FUNC_FOLDER, 'functions'))
        fn_folder.setData(0, Qt.UserRole + 1, {'conn': conn_name, 'db': db_name})
        try:
            for f in loader.functions():
                fitem = QTreeWidgetItem(fn_folder)
                fitem.setText(0, f)
                fitem.setData(0, Qt.UserRole, (NODE_FUNC, f))
                fitem.setData(0, Qt.UserRole + 1,
                              {'conn': conn_name, 'db': db_name})
        except Exception:
            pass

        # 触发器
        trg_folder = QTreeWidgetItem(item)
        trg_folder.setText(0, i18n.t('tree.triggers'))
        trg_folder.setIcon(0, mono_tree_icon('folder'))
        trg_folder.setData(0, Qt.UserRole, (NODE_TRIGGER_FOLDER, 'triggers'))
        trg_folder.setData(0, Qt.UserRole + 1, {'conn': conn_name, 'db': db_name})
        try:
            for t in loader.triggers():
                titem = QTreeWidgetItem(trg_folder)
                titem.setText(0, t)
                titem.setData(0, Qt.UserRole, (NODE_TRIGGER, t))
                titem.setData(0, Qt.UserRole + 1,
                              {'conn': conn_name, 'db': db_name})
        except Exception:
            pass

        # 事件
        evt_folder = QTreeWidgetItem(item)
        evt_folder.setText(0, i18n.t('tree.events'))
        evt_folder.setIcon(0, mono_tree_icon('folder'))
        evt_folder.setData(0, Qt.UserRole, (NODE_EVENT_FOLDER, 'events'))
        evt_folder.setData(0, Qt.UserRole + 1, {'conn': conn_name, 'db': db_name})
        try:
            for e in loader.events():
                eitem = QTreeWidgetItem(evt_folder)
                eitem.setText(0, e)
                eitem.setData(0, Qt.UserRole, (NODE_EVENT, e))
                eitem.setData(0, Qt.UserRole + 1,
                              {'conn': conn_name, 'db': db_name})
        except Exception:
            pass

        self.tree.setAnimated(True)
        self.tree.setUpdatesEnabled(True)

    # ==================== 表级懒加载（P1-6） ====================

    def _add_table_node(self, parent: QTreeWidgetItem, conn_name: str,
                        db_name: str, table: str) -> QTreeWidgetItem:
        """表节点：只挂一个"加载中..."占位子项，展开时才查列/索引/触发器。"""
        titem = QTreeWidgetItem(parent)
        titem.setText(0, table)
        titem.setIcon(0, mono_tree_icon(NODE_TABLE))
        titem.setData(0, Qt.UserRole, (NODE_TABLE, table))
        titem.setData(0, Qt.UserRole + 1,
                      {'conn': conn_name, 'db': db_name})
        # task-89：不再为每个表建“加载中”子节点（500 表省 500 个 item）；
        # 用 setChildIndicatorPolicy 保留展开箭头，首次展开再加载。
        titem.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
        return titem

    def _table_key(self, item: QTreeWidgetItem):
        data = item.data(0, Qt.UserRole)
        if not data:
            return None
        meta = item.data(0, Qt.UserRole + 1) or {}
        return (meta.get('conn'), meta.get('db'), data[1])

    def _start_table_loader(self, conn, conn_name, db_name, folder):
        """后台线程读取表清单（用独立连接，避免阻塞/抢占 GUI 连接）。"""
        config = conn.config
        self._table_load_seq = getattr(self, '_table_load_seq', 0) + 1
        token = self._table_load_seq
        folder.setData(0, Qt.UserRole + 2, token)

        def _run():
            tables = []
            error = ''
            work = None
            try:
                work = DBConnection(config)
                work.connect()
                work.switch_database(db_name)
                tables = list(MetadataLoader(work).tables())
            except Exception as exc:                  # noqa: BLE001
                error = str(exc)
            finally:
                if work is not None:
                    try:
                        work.close()
                    except Exception:
                        pass
            try:
                self._tree_load_signals.tables_ready.emit(
                    folder, token, tables, error)
            except RuntimeError:
                pass

        threading.Thread(target=_run, daemon=True,
                         name='tree-tables').start()

    def _create_lazy_info_folders(self, item, conn_name, db_name):
        """异步模式下只建文件夹；存储过程/函数/触发器/事件展开时才查。"""
        folders = (
            ('存储过程', NODE_PROC_FOLDER, 'procedures'),
            ('函数', NODE_FUNC_FOLDER, 'functions'),
            ('触发器', NODE_TRIGGER_FOLDER, 'triggers'),
            ('事件', NODE_EVENT_FOLDER, 'events'),
        )
        for label, node_type, name in folders:
            folder = QTreeWidgetItem(item)
            folder.setText(0, label)
            folder.setIcon(0, mono_tree_icon('folder'))
            folder.setData(0, Qt.UserRole, (node_type, name))
            folder.setData(0, Qt.UserRole + 1,
                           {'conn': conn_name, 'db': db_name})
            QTreeWidgetItem(folder).setText(0, _LOADING_TEXT)

    def _load_info_folder(self, item):
        data = item.data(0, Qt.UserRole)
        meta = item.data(0, Qt.UserRole + 1) or {}
        if not data:
            return
        conn = self.connections.get(meta.get('conn'))
        if conn is None:
            return
        item.takeChildren()
        try:
            if meta.get('db'):
                conn.switch_database(meta['db'])
            loader = MetadataLoader(conn)
            kind = data[0]
            if kind == NODE_PROC_FOLDER:
                names, node_type = loader.procedures(), NODE_PROC
            elif kind == NODE_FUNC_FOLDER:
                names, node_type = loader.functions(), NODE_FUNC
            elif kind == NODE_TRIGGER_FOLDER:
                names, node_type = loader.triggers(), NODE_TRIGGER
            else:
                names, node_type = loader.events(), NODE_EVENT
            for name in names:
                child = QTreeWidgetItem(item)
                child.setText(0, name)
                child.setData(0, Qt.UserRole, (node_type, name))
                child.setData(0, Qt.UserRole + 1, meta)
        except Exception as exc:                      # noqa: BLE001
            err = QTreeWidgetItem(item)
            err.setText(0, f"⚠ {exc}")

    def _on_tables_ready(self, folder, token, tables, error):
        try:
            if folder.data(0, Qt.UserRole + 2) != token:
                return
            if error:
                folder.setText(
                    0, i18n.t('tree.tables_error').format(error=error))
                folder.setData(0, Qt.UserRole + 2, None)
                retry = QTreeWidgetItem(folder)
                retry.setText(0, i18n.t('tree.tables_retry'))
                retry.setData(0, Qt.UserRole,
                              (NODE_TABLES_RETRY, 'tables_retry'))
                retry.setData(0, Qt.UserRole + 1,
                              folder.data(0, Qt.UserRole + 1))
                return
            folder.setText(
                0, i18n.t('tree.tables_count').format(count=len(tables)))
            meta = folder.data(0, Qt.UserRole + 1) or {}
            conn_name = meta.get('conn', '')
            db_name = meta.get('db', '')
            shown = 0
            for table in tables[:TABLE_RENDER_LIMIT]:
                self._add_table_node(folder, conn_name, db_name, table)
                shown += 1
            if not tables:
                QTreeWidgetItem(folder).setText(
                    0, i18n.t('tree.no_tables'))
            if len(tables) > TABLE_RENDER_LIMIT:
                note = QTreeWidgetItem(folder)
                note.setText(
                    0, i18n.t('tree.limit_note').format(
                        limit=TABLE_RENDER_LIMIT, total=len(tables)))
                note.setForeground(0, QColor('#d7ba7d'))
            self._table_count += shown
            folder.setData(0, Qt.UserRole + 2, None)
            if self._filter_text:
                self._filter_timer.stop()
                self._apply_filter_now()
            from .object_tree_state import resume_view_state
            resume_view_state(self)
        except RuntimeError:
            pass

    def _fetch_table_children(self, conn_name, db_name, table) -> dict:
        """查一次表元数据（列/索引/触发器），结果进缓存。失败不抛（返回空）。"""
        conn = self.connections.get(conn_name)
        if conn is None:
            return {'columns': [], 'indexes': [], 'triggers': []}
        loader = MetadataLoader(conn)
        columns = loader.columns(table) or []
        indexes = []
        try:
            _cols, rows = conn.query(f"SHOW INDEX FROM `{table}`")
            for r in rows or []:
                # MySQL 形态: Table, Non_unique, Key_name, Seq_in_index,
                #             Column_name, ...
                try:
                    indexes.append({'name': str(r[2]), 'unique': int(r[1]) == 0,
                                    'column': str(r[4]) if len(r) > 4 else ''})
                except Exception:
                    continue
        except Exception:
            indexes = []
        triggers = []
        try:
            _cols, rows = conn.query("SHOW TRIGGERS")
            for r in rows or []:
                # (Trigger, Event, Table, Statement, Timing, ...)
                if len(r) >= 3 and str(r[2]) == str(table):
                    triggers.append({'name': str(r[0]), 'event': str(r[1])})
        except Exception:
            triggers = []
        return {'columns': columns, 'indexes': indexes, 'triggers': triggers}

    def _load_table_children(self, item: QTreeWidgetItem, force=False):
        """展开表节点时加载列/索引/触发器；命中缓存不重复查询。"""
        key = self._table_key(item)
        if key is None:
            return
        cached = None if force else self._table_cache.get(key)
        if cached is None:
            cached = self._fetch_table_children(*key)
            self._table_cache[key] = cached
        item.takeChildren()

        columns = cached.get('columns') or []
        if columns:
            for col in columns:
                name = str(col.get('name', ''))
                ctype = str(col.get('type', ''))
                key_mark = ('PK ' if str(col.get('key', '')).upper() == 'PRI'
                            else '')
                citem = QTreeWidgetItem(item)
                citem.setText(0, f"{key_mark}{name}  {ctype}".strip())
                citem.setIcon(0, mono_tree_icon(NODE_COLUMN))
                citem.setData(0, Qt.UserRole, (NODE_COLUMN, name))
                citem.setData(0, Qt.UserRole + 1, {
                    'conn': key[0], 'db': key[1], 'table': key[2],
                    'type': ctype, 'null': col.get('null', 'YES'),
                    'key': col.get('key', ''), 'default': col.get('default'),
                    'extra': col.get('extra', ''),
                })
        else:
            empty = QTreeWidgetItem(item)
            empty.setText(0, i18n.t('tree.no_columns'))

        index_folder = QTreeWidgetItem(item)
        index_folder.setText(0, i18n.t('tree.indexes'))
        index_folder.setIcon(0, mono_tree_icon('folder'))
        index_folder.setData(0, Qt.UserRole, (NODE_INDEX_FOLDER, 'indexes'))
        index_folder.setData(0, Qt.UserRole + 1,
                             {'conn': key[0], 'db': key[1], 'table': key[2]})
        for idx in cached.get('indexes') or []:
            iitem = QTreeWidgetItem(index_folder)
            mark = 'UNIQUE ' if idx.get('unique') else ''
            iitem.setText(0, f"{mark}{idx.get('name', '')}")
            iitem.setIcon(0, mono_tree_icon(NODE_INDEX))
            iitem.setData(0, Qt.UserRole, (NODE_INDEX, str(idx.get('name', ''))))
            iitem.setData(0, Qt.UserRole + 1,
                          {'conn': key[0], 'db': key[1], 'table': key[2],
                           'column': idx.get('column', ''),
                           'unique': bool(idx.get('unique'))})

        trg_folder = QTreeWidgetItem(item)
        trg_folder.setText(0, i18n.t('tree.triggers'))
        trg_folder.setIcon(0, mono_tree_icon('folder'))
        trg_folder.setData(0, Qt.UserRole, (NODE_TRIGGER_FOLDER, 'triggers'))
        trg_folder.setData(0, Qt.UserRole + 1,
                           {'conn': key[0], 'db': key[1], 'table': key[2]})
        for trg in cached.get('triggers') or []:
            titem = QTreeWidgetItem(trg_folder)
            titem.setText(0, trg.get('name', ''))
            titem.setData(0, Qt.UserRole, (NODE_TRIGGER, str(trg.get('name', ''))))
            titem.setData(0, Qt.UserRole + 1,
                          {'conn': key[0], 'db': key[1], 'table': key[2],
                           'event': trg.get('event', '')})

    def table_cache_size(self) -> int:
        return len(self._table_cache)

    # ==================== 事件 ====================

    def _on_expand(self, item):
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        if data[0] == NODE_DB:
            # 检查是否需要加载
            if item.childCount() == 1 and \
               item.child(0).text(0) == _LOADING_TEXT:
                self._load_db_children(item)
        elif data[0] in (NODE_PROC_FOLDER, NODE_FUNC_FOLDER,
                         NODE_TRIGGER_FOLDER, NODE_EVENT_FOLDER):
            if (item.childCount() == 1
                    and item.child(0).text(0) == _LOADING_TEXT):
                self._load_info_folder(item)
        elif data[0] == NODE_TABLE:
            # P1-6/task-89：展开表才加载列/索引/触发器（缓存命中不重复查）；
            # 无占位子节点时 childCount()==0 也要加载。
            if item.childCount() == 0 or (
                    item.childCount() == 1 and
                    item.child(0).text(0) == _LOADING_TEXT):
                self._load_table_children(item)

    def _qualified_table(self, db_name, table_name):
        table_name = str(table_name or '')
        if db_name:
            return f'`{db_name}`.`{table_name}`'
        return f'`{table_name}`'

    def _open_table_item(self, item):
        data = item.data(0, Qt.UserRole) or ('', '')
        meta = item.data(0, Qt.UserRole + 1) or {}
        conn = self.connections.get(meta.get('conn'))
        if conn is not None and meta.get('db'):
            try:
                conn.switch_database(meta['db'])
            except Exception:
                pass
        if data and data[0] == NODE_TABLE:
            self.table_double_clicked.emit(data[1])

    def _on_double_click(self, item, col):
        data = item.data(0, Qt.UserRole)
        if not data:
            return
        node_type, name = data

        if node_type == NODE_TABLES_RETRY:
            folder = item.parent()
            db_item = folder.parent() if folder is not None else None
            if db_item is not None:
                self._load_db_children(db_item)
            return

        if node_type == NODE_TABLE:
            # task-87：双击表 → 打开数据编辑器（信号由主窗口接线）
            meta = item.data(0, Qt.UserRole + 1) or {}
            conn = self.connections.get(meta.get('conn'))
            if conn is not None and meta.get('db'):
                try:
                    conn.switch_database(meta['db'])
                except Exception:
                    pass
            self.table_double_clicked.emit(name)

        elif node_type == NODE_PROC:
            db = self.get_current_database()
            sql = f"SHOW CREATE PROCEDURE `{name}`"
            self.query_requested.emit(sql)

        elif node_type == NODE_FUNC:
            sql = f"SHOW CREATE FUNCTION `{name}`"
            self.query_requested.emit(sql)

        elif node_type == NODE_CONN:
            item.setExpanded(not item.isExpanded())

    # ==================== 右键菜单（P1-6） ====================

    def build_context_menu(self, item):
        """构建右键菜单，返回 (QMenu, {QAction: handler})。

        与 `_show_menu()` 分离：测试可直接检查菜单项文本并触发 handler，
        不需要阻塞式 `menu.exec()`。
        """
        data = item.data(0, Qt.UserRole)
        menu = QMenu(self)
        handlers = {}
        if not data:
            return menu, handlers
        node_type, name = data
        meta = item.data(0, Qt.UserRole + 1) or {}
        db_name = meta.get('db', '')
        conn_name = meta.get('conn', '')

        def add(text, handler, icon=None):
            act = menu.addAction(text)
            handlers[act] = handler
            if icon is not None:
                act.setIcon(mono_tree_icon(icon))
            return act

        def copy_text(value):
            cb = QApplication.clipboard()
            if cb is not None:
                cb.setText(str(value))
            self.notified.emit(i18n.t('tree.copied').format(value=value))

        if node_type == NODE_CONN_GROUP:
            add(i18n.t('tree.group_expand'),
                lambda: item.setExpanded(True), 'folder')
            add(i18n.t('tree.group_collapse'),
                lambda: item.setExpanded(False), 'folder')
            add(i18n.t('tree.group_only'),
                lambda: self._set_group_filter(name), 'eye')
            add(i18n.t('tree.group_copy'),
                lambda: copy_text(name), 'copy')
        elif node_type == NODE_CONN:
            add(i18n.t('tree.ctx.disconnect'), lambda: self.remove_connection(name), 'delete')
            add(i18n.t('tree.ctx.refresh'), lambda: self._reload_connection(item, name),
                'refresh')
        elif node_type == NODE_DB:
            add(i18n.t('tree.ctx.switch_db'), lambda: self._switch_database(name), NODE_DB)
            add(i18n.t('tree.ctx.create_db'), lambda: self._ui_create_database(item), 'plus')
            add(i18n.t('tree.ctx.drop_db'), lambda: self._ui_drop_database(item, name),
                'delete')
            menu.addSeparator()
            add(i18n.t('tree.ctx.copy_db'), lambda: copy_text(name), 'copy')
            add(i18n.t('tree.ctx.refresh'), lambda: self._reload_db(item), 'refresh')
        elif node_type == NODE_TABLE_FOLDER:
            add(i18n.t('tree.ctx.refresh'), lambda: self._reload_table_folder(item), 'refresh')
            add(i18n.t('tree.ctx.copy_db'), lambda: copy_text(db_name), 'copy')
        elif node_type == NODE_TABLE:
            table_ref = self._qualified_table(db_name, name)
            add(i18n.t('tree.ctx.open_table'), lambda: self._open_table_item(item),
                NODE_TABLE)
            add(i18n.t('tree.ctx.copy_table'), lambda: copy_text(name), 'copy')
            add(i18n.t('tree.ctx.design_table'), lambda: self._ui_design_table(item), 'edit')
            add(i18n.t('tree.ctx.rename_table'), lambda: self._ui_rename_table(item), 'edit')
            add(i18n.t('tree.ctx.import_data'), lambda: self._ui_import_data(item), 'import')
            add(i18n.t('tree.ctx.export_data'), lambda: self._ui_export_data(item), 'export')
            menu.addSeparator()
            add(i18n.t('tree.ctx.generate_select'),
                lambda: self.new_query_requested.emit(
                    f"SELECT * FROM {table_ref} LIMIT 200"), 'code')
            add(i18n.t('tree.ctx.show_create'),
                lambda: self.query_requested.emit(
                    f"SHOW CREATE TABLE {table_ref}"), 'code')
            add(i18n.t('tree.ctx.show_columns'),
                lambda: self.query_requested.emit(
                    f"SHOW COLUMNS FROM {table_ref}"), 'eye')
            add(i18n.t('tree.ctx.refresh_table'), lambda: self._reload_table(item), 'refresh')
            add(i18n.t('tree.ctx.count_rows'),
                lambda: self.query_requested.emit(
                    f"SELECT COUNT(*) FROM {table_ref}"), 'stats')
            menu.addSeparator()
            add(i18n.t('tree.ctx.copy_structure'), lambda: self._ui_copy_structure(item), 'copy')
            add(i18n.t('tree.ctx.drop_table'), lambda: self._drop_table(item, name), 'delete')
            add(i18n.t('tree.ctx.truncate_table'), lambda: self._truncate_table(name), 'delete')
            batch = self._batch_table_names(item)
            if len(batch) > 1:
                menu.addSeparator()
                add(i18n.t('tree.batch_delete').format(n=len(batch)),
                    lambda: self._drop_tables_batch(
                        batch, conn_name, db_name), 'delete')
                add(i18n.t('tree.batch_select').format(n=len(batch)),
                    lambda: self.new_query_requested.emit(
                        ';\n'.join(
                            f"SELECT * FROM {self._qualified_table(db_name, n)}"
                            f" LIMIT 200"
                            for n in batch)), 'code')
                add(i18n.t('tree.batch_copy').format(n=len(batch)),
                    lambda: copy_text('\n'.join(batch)), 'copy')
                add(i18n.t('tree.batch_export').format(n=len(batch)),
                    lambda: self._export_tables_batch(
                        batch, conn_name, db_name), 'export')
                add(i18n.t('tree.batch_refresh'),
                    lambda: self._refresh_conn_root(conn_name), 'refresh')
        elif node_type == NODE_COLUMN:
            add(i18n.t('tree.ctx.copy_column'), lambda: copy_text(name), 'copy')
            add(i18n.t('tree.ctx.show_columns'), lambda: self._show_column_info(item), 'eye')
        elif node_type == NODE_PROC:
            add(i18n.t('tree.ctx.show_definition'),
                lambda: self.query_requested.emit(
                    f"SHOW CREATE PROCEDURE `{name}`"), 'code')
            add(i18n.t('tree.ctx.drop_proc'), lambda: self._drop_procedure(name), 'delete')
        elif node_type == NODE_FUNC:
            add(i18n.t('tree.ctx.show_definition'),
                lambda: self.query_requested.emit(
                    f"SHOW CREATE FUNCTION `{name}`"), 'code')
        elif node_type == NODE_TRIGGER:
            add(i18n.t('tree.ctx.copy_trigger'), lambda: copy_text(name), 'copy')
            add(i18n.t('tree.ctx.drop_trigger'), lambda: self._drop_trigger(name), 'delete')
        elif node_type == NODE_EVENT:
            add(i18n.t('tree.ctx.copy_event'), lambda: copy_text(name), 'copy')
        return menu, handlers

    def _show_menu(self, pos):
        item = self.tree.itemAt(pos)
        if not item:
            return
        menu, handlers = self.build_context_menu(item)
        if menu.isEmpty():
            return
        action = menu.exec(self.tree.viewport().mapToGlobal(pos))
        handler = handlers.get(action)
        if handler:
            try:
                handler()
            except Exception as e:                    # noqa: BLE001
                QMessageBox.critical(self, i18n.t('msg.title.error'), str(e))

    # ---------- 菜单动作实现 ----------

    def _reload_connection(self, item, name):
        from .object_tree_state import reload_connection_preserving
        reload_connection_preserving(self, item, name)

    def _reload_db(self, item):
        self._load_db_children(item)
        item.setExpanded(True)

    def _reload_table_folder(self, item):
        db_item = item.parent()
        if db_item is not None:
            self._load_db_children(db_item)
            db_item.setExpanded(True)

    def clear_table_cache(self):
        """task-89：切库/关闭时释放表级元数据缓存。"""
        self._table_cache.clear()
        self._table_count = 0

    def _switch_database(self, db_name):
        conn = self.get_current_connection()
        if conn:
            try:
                conn.switch_database(db_name)
                self.clear_table_cache()
            except Exception as e:                    # noqa: BLE001
                QMessageBox.critical(self, i18n.t('msg.title.error'), str(e))

    def _reload_table(self, item):
        """刷新此表：强制丢弃缓存并重新加载列/索引/触发器。"""
        self._load_table_children(item, force=True)
        item.setExpanded(True)

    def _batch_table_names(self, current_item):
        """当前右键表所在库内的多选表名（去重，含当前项）。"""
        current_meta = current_item.data(0, Qt.UserRole + 1) or {}
        items = list(self.tree.selectedItems())
        if current_item not in items:
            items.append(current_item)
        names = []
        for item in items:
            data = item.data(0, Qt.UserRole)
            meta = item.data(0, Qt.UserRole + 1) or {}
            if not data or data[0] != NODE_TABLE:
                continue
            if meta.get('conn') != current_meta.get('conn') \
                    or meta.get('db') != current_meta.get('db'):
                continue
            if data[1] not in names:
                names.append(data[1])
        return names

    def _export_tables_batch(self, names, conn_name, db_name):
        names = [str(n) for n in names or [] if n]
        if not names:
            return {'ok': False, 'error': '未选择表'}
        directory = QFileDialog.getExistingDirectory(
            self, '选择批量导出目录')
        if not directory:
            return {'ok': False, 'error': '用户取消'}
        conn = self._conn_for_meta({'conn': conn_name, 'db': db_name})
        if conn is None:
            return {'ok': False, 'error': '未选择连接'}
        from .import_export import write_export_chunked
        errors = []
        exported = 0
        for name in names:
            try:
                cols, rows = conn.query(
                    f'SELECT * FROM {self._qualified_table(db_name, name)}')
                target = Path(directory) / f'{name}.csv'
                write_export_chunked(target, cols, rows, fmt='csv')
                exported += 1
            except Exception as exc:                  # noqa: BLE001
                errors.append(f'{name}: {exc}')
        if errors:
            QMessageBox.warning(
                self, i18n.t('tree.batch_export_title'),
                i18n.t('tree.batch_export_summary').format(
                    ok=exported, failed=len(errors),
                    errors='\n'.join(errors[:20])))
        else:
            self.notified.emit(
                i18n.t('tree.batch_export_done').format(
                    n=exported, dir=directory))
        return {'ok': not errors, 'exported': exported, 'errors': errors,
                'directory': directory}

    def _drop_tables_batch(self, names, conn_name, db_name):
        names = [str(n) for n in names or [] if n]
        if not names:
            return {'ok': False, 'error': '未选择表'}
        ret = QMessageBox.question(
            self, i18n.t('tree.batch_drop_title'),
            i18n.t('tree.batch_drop_confirm').format(
                n=len(names), tables='\n'.join(names[:30])))
        if ret != QMessageBox.Yes:
            return {'ok': False, 'error': '用户取消', 'cancelled': True}
        conn = self._conn_for_meta({'conn': conn_name, 'db': db_name})
        if conn is None:
            return {'ok': False, 'error': '未选择连接'}
        errors = []
        dropped = 0
        for name in names:
            try:
                _n, err = conn.execute(f'DROP TABLE `{name}`')
                if err:
                    errors.append(f'{name}: {err}')
                else:
                    dropped += 1
            except Exception as exc:                  # noqa: BLE001
                errors.append(f'{name}: {exc}')
        try:
            if conn_name:
                self._refresh_conn_root(conn_name)
        except Exception:
            pass
        if errors:
            QMessageBox.warning(
                self, i18n.t('tree.batch_drop_result_title'),
                i18n.t('tree.batch_drop_summary').format(
                    ok=dropped, failed=len(errors),
                    errors='\n'.join(errors[:20])))
        else:
            self.notified.emit(i18n.t('tree.batch_drop_done').format(n=dropped))
        return {'ok': not errors, 'dropped': dropped, 'errors': errors}

    def _drop_table(self, item, name):
        ret = QMessageBox.question(
            self, i18n.t('msg.title.confirm'), i18n.t('tree.drop_table_confirm').format(table=name))
        if ret != QMessageBox.Yes:
            return
        conn = self.get_current_connection()
        if not conn:
            return
        _n, err = conn.execute(f"DROP TABLE `{name}`")
        if err:
            QMessageBox.critical(self, i18n.t('msg.title.error'), err)
            return
        self._table_cache.pop(self._table_key(item), None)
        parent = item.parent()
        if parent is not None and parent.parent() is not None:
            self._load_db_children(parent.parent())

    def _truncate_table(self, name):
        ret = QMessageBox.question(self, i18n.t('msg.title.confirm'), i18n.t('tree.truncate_confirm').format(table=name))
        if ret != QMessageBox.Yes:
            return
        conn = self.get_current_connection()
        if not conn:
            return
        _n, err = conn.execute(f"TRUNCATE TABLE `{name}`")
        if err:
            QMessageBox.critical(self, i18n.t('msg.title.error'), err)

    def _drop_procedure(self, name):
        ret = QMessageBox.question(self, i18n.t('msg.title.confirm'), i18n.t('tree.drop_proc_confirm').format(name=name))
        if ret != QMessageBox.Yes:
            return
        conn = self.get_current_connection()
        if conn:
            _n, err = conn.execute(f"DROP PROCEDURE `{name}`")
            if err:
                QMessageBox.critical(self, i18n.t('msg.title.error'), err)

    def _drop_trigger(self, name):
        conn = self.get_current_connection()
        if conn:
            _n, err = conn.execute(f"DROP TRIGGER `{name}`")
            if err:
                QMessageBox.critical(self, i18n.t('msg.title.error'), err)

    # ==================== 过滤 ====================

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_filter_count()

    def _place_filter_count(self):
        badge = getattr(self, 'filter_count_label', None)
        if badge is None or not badge.isVisible():
            return
        badge.adjustSize()
        badge.move(max(4, self.tree.width() - badge.width() - 14), 6)
        badge.raise_()

    def focus_filter(self):
        """Ctrl+Alt+F：聚焦并全选对象浏览器过滤框。"""
        self.filter_edit.setFocus()
        self.filter_edit.selectAll()

    def _clear_filter(self):
        if self.filter_edit.text():
            self.filter_edit.clear()
        self.tree.setFocus()

    def _open_first_filter_match(self):
        """过滤框 Enter：打开第一张可见匹配表。"""
        if self._filter_text:
            self.flush_filter()
        for item in self.tree.findItems(
                '*', Qt.MatchWildcard | Qt.MatchRecursive, 0):
            data = item.data(0, Qt.UserRole)
            if data and data[0] == NODE_TABLE and not item.isHidden():
                self.tree.setCurrentItem(item)
                self._open_table_item(item)
                return

    def _apply_filter(self, text):
        self._filter_text = text.strip().lower()
        # task-89：大树输入防抖（>200 表），避免每次按键都遍历/懒加载
        if self._table_count > 200 and self._filter_text:
            self._filter_timer.start()
            return
        self._filter_timer.stop()
        self._apply_filter_now()

    def flush_filter(self):
        """立即执行待处理的过滤（测试/用户按 Enter 时使用）。"""
        self._filter_timer.stop()
        self._apply_filter_now()

    def _apply_filter_now(self):
        # 即时过滤：有搜索词时先把尚未展开的库懒加载出来，再匹配表名
        if self._filter_text:
            try:
                for conn_item in list(self._connection_items()):
                    for j in range(conn_item.childCount()):
                        db_item = conn_item.child(j)
                        if db_item.childCount() == 1 and \
                                db_item.child(0).text(0) == _LOADING_TEXT:
                            self._load_db_children(db_item)
            except Exception as exc:                  # noqa: BLE001
                if hasattr(self, 'refresh_status_label'):
                    self.refresh_status_label.setText(
                i18n.t('tree.filter_failed').format(error=exc))
                    self.refresh_status_label.setStyleSheet(
                        'color: #f48771;')
        self._filter_node(self.tree.invisibleRootItem())
        # 搜索时自动展开库/表文件夹，否则匹配项藏在折叠节点里看不见
        if self._filter_text:
            try:
                def expand(parent):
                    for i in range(parent.childCount()):
                        node = parent.child(i)
                        data = node.data(0, Qt.UserRole)
                        if data and data[0] in (NODE_DB, NODE_TABLE_FOLDER):
                            node.setExpanded(True)
                        expand(node)
                expand(self.tree.invisibleRootItem())
            except Exception:
                pass
        self._show_filter_count()

    def _visible_table_count(self):
        count = 0

        def walk(parent):
            nonlocal count
            for i in range(parent.childCount()):
                child = parent.child(i)
                data = child.data(0, Qt.UserRole)
                if data and data[0] == NODE_TABLE and not child.isHidden():
                    count += 1
                walk(child)

        walk(self.tree.invisibleRootItem())
        return count

    def _show_filter_count(self):
        label = getattr(self, 'refresh_status_label', None)
        if label is None:
            return
        if not self._filter_text:
            if label.text().startswith(('匹配 ', '无匹配表')):
                label.setText('')
            badge = getattr(self, 'filter_count_label', None)
            if badge is not None:
                badge.setVisible(False)
            return
        count = self._visible_table_count()
        text = (i18n.t('tree.filter_match_count').format(count=count)
                if count else i18n.t('tree.filter_no_match'))
        label.setText(text)
        label.setStyleSheet('color: #8a8a8a;')
        badge = getattr(self, 'filter_count_label', None)
        if badge is not None:
            badge.setText(text)
            badge.setVisible(True)
            self._place_filter_count()

    def _filter_node(self, parent):
        for i in range(parent.childCount()):
            child = parent.child(i)
            data = child.data(0, Qt.UserRole)
            if not data:
                continue
            node_type, name = data
            if node_type == NODE_TABLE:
                visible = (not self._filter_text or
                           self._filter_text in name.lower())
                child.setHidden(not visible)
            else:
                self._filter_node(child)

    # ==================== G2：拖拽生成 SQL ====================

    def drag_payload(self, item):
        """返回拖拽 payload：表→SELECT 模板/列→列名；其它节点 None。"""
        if item is None:
            return None
        data = item.data(0, Qt.UserRole)
        if not data:
            return None
        node_type, name = data
        meta = item.data(0, Qt.UserRole + 1) or {}
        if node_type == NODE_TABLE:
            return {
                'kind': 'table', 'table': name,
                'db': meta.get('db', ''), 'conn': meta.get('conn', ''),
                'text': f'SELECT * FROM `{name}` LIMIT 200;',
            }
        if node_type == NODE_COLUMN:
            table = meta.get('table', '')
            return {
                'kind': 'column', 'column': name, 'table': table,
                'db': meta.get('db', ''), 'conn': meta.get('conn', ''),
                'text': name,
                'insert_sql': f'`{table}`.`{name}`' if table else f'`{name}`',
            }
        return None

    # ==================== G1：库/表/列对象管理 ====================

    @staticmethod
    def _valid_ident(name) -> bool:
        return bool(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]{0,63}',
                                 str(name or '')))

    def _conn_for_meta(self, meta):
        conn = self.connections.get((meta or {}).get('conn'))
        return conn or self.get_current_connection()

    def _conn_root_for(self, conn_name):
        return self._find_connection_item(conn_name)

    def _refresh_conn_root(self, conn_name):
        root = self._conn_root_for(conn_name)
        if root is not None:
            self._reload_connection(root, conn_name)

    def create_database(self, name, conn_name=None):
        """新建库；名称非法/执行失败显式返回错误，不假成功。"""
        if not self._valid_ident(name):
            return {'ok': False,
                    'error': f'非法库名: {name!r}（仅字母/数字/下划线/$，字母开头）'}
        conn = self.connections.get(conn_name) if conn_name \
            else self.get_current_connection()
        if conn is None:
            return {'ok': False, 'error': '未选择连接'}
        try:
            _n, err = conn.execute(f"CREATE DATABASE `{name}`")
        except Exception as exc:                      # noqa: BLE001
            return {'ok': False, 'error': f'新建库失败: {exc}'}
        if err:
            return {'ok': False, 'error': f'新建库失败: {err}'}
        self._refresh_conn_root(conn_name or getattr(
            conn.config, 'name', ''))
        return {'ok': True, 'database': name, 'error': ''}

    def drop_database(self, name, item=None, ask=True, confirmer=None):
        """删除库（二次确认含库名；失败显式）。"""
        meta = item.data(0, Qt.UserRole + 1) or {} if item else {}
        conn = self._conn_for_meta(meta)
        if conn is None:
            return {'ok': False, 'error': '未选择连接'}
        if not self._valid_ident(name):
            return {'ok': False, 'error': f'非法库名: {name!r}'}
        if ask:
            question = confirmer or (lambda title, text:
                                     QMessageBox.question(self, title, text))
            ret = question('确认删除数据库',
                           f'确定删除数据库 {name}？其中所有表将丢失！')
            if ret != QMessageBox.Yes:
                return {'ok': False, 'error': '用户取消', 'cancelled': True}
        try:
            _n, err = conn.execute(f"DROP DATABASE `{name}`")
        except Exception as exc:                      # noqa: BLE001
            return {'ok': False, 'error': f'删除库失败: {exc}'}
        if err:
            return {'ok': False, 'error': f'删除库失败: {err}'}
        conn_name = meta.get('conn') or getattr(conn.config, 'name', '')
        self._refresh_conn_root(conn_name)
        return {'ok': True, 'database': name, 'error': ''}

    def rename_table(self, item, new_name, ask=True, confirmer=None):
        """重命名表：ALTER TABLE ... RENAME TO ...（失败显式）。"""
        data = item.data(0, Qt.UserRole) if item is not None else None
        meta = item.data(0, Qt.UserRole + 1) or {} if item is not None else {}
        if not data or data[0] != NODE_TABLE:
            return {'ok': False, 'error': '不是表节点'}
        old_name = data[1]
        if not self._valid_ident(new_name):
            return {'ok': False,
                    'error': f'非法表名: {new_name!r}（仅字母/数字/下划线/$）'}
        if str(new_name) == str(old_name):
            return {'ok': False, 'error': '新表名与原名相同'}
        if ask:
            question = confirmer or (lambda title, text:
                                     QMessageBox.question(self, title, text))
            ret = question('重命名表',
                           f'将表 {old_name} 重命名为 {new_name}？')
            if ret != QMessageBox.Yes:
                return {'ok': False, 'error': '用户取消', 'cancelled': True}
        conn = self._conn_for_meta(meta)
        if conn is None:
            return {'ok': False, 'error': '未选择连接'}
        try:
            _n, err = conn.execute(
                f"ALTER TABLE `{old_name}` RENAME TO `{new_name}`")
        except Exception as exc:                      # noqa: BLE001
            return {'ok': False, 'error': f'重命名失败: {exc}'}
        if err:
            return {'ok': False, 'error': f'重命名失败: {err}'}
        parent = item.parent()
        try:
            if parent is not None and parent.parent() is not None:
                self._load_db_children(parent.parent())
            elif parent is not None:
                self._reload_table_folder(parent)
        except Exception:
            pass
        return {'ok': True, 'old': old_name, 'new': new_name, 'error': ''}

    def copy_table_structure(self, item, new_name, ask=False, confirmer=None):
        """复制表结构（CREATE TABLE ... LIKE）；引擎不支持时显式提示。"""
        data = item.data(0, Qt.UserRole) if item is not None else None
        meta = item.data(0, Qt.UserRole + 1) or {} if item is not None else {}
        if not data or data[0] != NODE_TABLE:
            return {'ok': False, 'error': '不是表节点'}
        source = data[1]
        if not self._valid_ident(new_name):
            return {'ok': False, 'error': f'非法表名: {new_name!r}'}
        if str(new_name) == str(source):
            return {'ok': False, 'error': '新表名与原名相同'}
        if ask:
            question = confirmer or (lambda title, text:
                                     QMessageBox.question(self, title, text))
            ret = question('复制表结构',
                           f'按 {source} 的结构新建表 {new_name}？')
            if ret != QMessageBox.Yes:
                return {'ok': False, 'error': '用户取消', 'cancelled': True}
        conn = self._conn_for_meta(meta)
        if conn is None:
            return {'ok': False, 'error': '未选择连接'}
        try:
            _n, err = conn.execute(
                f"CREATE TABLE `{new_name}` LIKE `{source}`")
        except Exception as exc:                      # noqa: BLE001
            return {'ok': False, 'engine_unsupported': True,
                    'error': f'引擎不支持复制表结构（CREATE TABLE ... LIKE）: {exc}'}
        if err:
            low = str(err).lower()
            unsupported = any(k in low for k in (
                'syntax', 'not support', 'unsupported', 'unknown',
                'near', 'denied', '1146', '1064'))
            prefix = ('引擎不支持复制表结构（CREATE TABLE ... LIKE）'
                      if unsupported else '复制表结构失败')
            return {'ok': False, 'engine_unsupported': unsupported,
                    'error': f'{prefix}: {err}'}
        parent = item.parent()
        try:
            if parent is not None and parent.parent() is not None:
                self._load_db_children(parent.parent())
        except Exception:
            pass
        return {'ok': True, 'source': source, 'new': new_name, 'error': ''}

    def design_table(self, item):
        data = item.data(0, Qt.UserRole) if item is not None else None
        meta = item.data(0, Qt.UserRole + 1) or {} if item is not None else {}
        if not data or data[0] != NODE_TABLE:
            return {'ok': False, 'error': '不是表节点'}
        conn = meta.get('conn', '')
        self.design_table_requested.emit(
            conn, meta.get('db', ''), data[1])
        return {'ok': True, 'conn': conn, 'db': meta.get('db', ''),
                'table': data[1], 'error': ''}

    def import_data(self, item):
        data = item.data(0, Qt.UserRole) if item is not None else None
        meta = item.data(0, Qt.UserRole + 1) or {} if item is not None else {}
        if not data or data[0] != NODE_TABLE:
            return {'ok': False, 'error': '不是表节点'}
        self.import_data_requested.emit(
            meta.get('conn', ''), meta.get('db', ''), data[1])
        return {'ok': True, 'table': data[1], 'error': ''}

    def export_data(self, item):
        data = item.data(0, Qt.UserRole) if item is not None else None
        meta = item.data(0, Qt.UserRole + 1) or {} if item is not None else {}
        if not data or data[0] != NODE_TABLE:
            return {'ok': False, 'error': '不是表节点'}
        self.export_data_requested.emit(
            meta.get('conn', ''), meta.get('db', ''), data[1])
        return {'ok': True, 'table': data[1], 'error': ''}

    def _show_column_info(self, item):
        data = item.data(0, Qt.UserRole) if item is not None else None
        meta = item.data(0, Qt.UserRole + 1) or {} if item is not None else {}
        if not data or data[0] != NODE_COLUMN:
            return None
        text = '\n'.join([
            f'列名: {data[1]}',
            f"表: {meta.get('db', '')}.{meta.get('table', '')}",
            f"类型: {meta.get('type', '')}",
            f"可空: {meta.get('null', '')}",
            f"键: {meta.get('key', '')}",
            f"默认值: {meta.get('default')}",
            f"额外: {meta.get('extra', '')}",
        ])
        QMessageBox.information(self, i18n.t('tree.column_info_title'), text)
        return {'name': data[1], **meta, 'text': text}

    # ---------- UI 包装（对话框/确认） ----------

    def _ui_create_database(self, item):
        meta = item.data(0, Qt.UserRole + 1) or {}
        name, ok = QInputDialog.getText(self, '新建数据库', '库名:')
        if not ok:
            return None
        return self.create_database(name.strip(), meta.get('conn'))

    def _ui_drop_database(self, item, name):
        return self.drop_database(name, item=item, ask=True)

    def _ui_design_table(self, item):
        return self.design_table(item)

    def _ui_rename_table(self, item):
        new_name, ok = QInputDialog.getText(self, '重命名表', '新表名:')
        if not ok:
            return None
        return self.rename_table(item, new_name.strip(), ask=False)

    def _ui_import_data(self, item):
        return self.import_data(item)

    def _ui_export_data(self, item):
        return self.export_data(item)

    def _ui_copy_structure(self, item):
        new_name, ok = QInputDialog.getText(self, '复制表结构', '新表名:')
        if not ok:
            return None
        return self.copy_table_structure(item, new_name.strip(), ask=False)
