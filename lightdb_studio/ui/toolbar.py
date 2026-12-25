# -*- coding: utf-8 -*-
"""N1：Ribbon 风格主工具栏（大图标 + 分组，保留现有动作）。

task-52：图标加载优先级 **本地单色 SVG → QtAwesome（若安装）→ Qt 标准图标**，
每次加载都显式记录来源（local / qtawesome / qt-standard），绝不假成功；
本地 SVG 用主题 `icon_color()` token 着色，换主题时调用 `refresh_icons()` 重新渲染。

保留 N1 既有接口：`icon_backend()` 仍表示 QtAwesome 是否可用，`make_icon()`
不传 `local_name` 时行为不变（qtawesome → qt-standard，并记录 fallback）。
"""
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QTimer, Signal, QEvent
from PySide6.QtGui import QAction, QIcon, QPixmap, QPainter, QColor, QPen
from PySide6.QtWidgets import (
    QToolBar, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QToolButton,
    QFrame, QApplication, QStyle, QDialog, QDialogButtonBox,
    QTreeWidget, QTreeWidgetItem, QListWidget, QPushButton, QMenu,
)

from .theme import DESIGN_TOKENS, icon_color
from ..utils.i18n import i18n

def _icon_asset_dir():
    """Find local SVG icons in source and PyInstaller layouts.

    v4.1.0's one-dir bundle placed the SVGs at _MEIPASS/assets/icons while
    this module expected _MEIPASS/lightdb_studio/assets/icons.  Keep both
    locations as candidates and make the spec place them in the latter.
    """
    source = Path(__file__).resolve().parent.parent / 'assets' / 'icons'
    candidates = [source]
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        candidates.append(Path(meipass) / 'lightdb_studio' / 'assets' / 'icons')
        candidates.append(Path(meipass) / 'assets' / 'icons')
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return source


ASSET_ICON_DIR = _icon_asset_dir()

_FALLBACK_STANDARD = {
    'connect': QStyle.SP_DriveNetIcon,
    'edit': QStyle.SP_FileDialogDetailedView,
    'refresh': QStyle.SP_BrowserReload,
    'new': QStyle.SP_FileIcon,
    'table': QStyle.SP_FileDialogListView,
    'design': QStyle.SP_FileDialogInfoView,
    'import': QStyle.SP_ArrowDown,
    'export': QStyle.SP_ArrowUp,
    'backup': QStyle.SP_DialogSaveButton,
    'query': QStyle.SP_FileDialogContentsView,
    'run': QStyle.SP_MediaPlay,
    'explain': QStyle.SP_FileDialogDetailedView,
    'ai': QStyle.SP_ComputerIcon,
    'tool': QStyle.SP_FileDialogStart,
    'view': QStyle.SP_FileDialogNewFolder,
}

_ICON_BACKEND = None
_FALLBACK_LAST = []       # N1 兼容：fallback 原因记录
_ICON_SOURCES = []        # task-52：每次加载的来源记录
_LOCAL_MISSES = []        # 本地 SVG 缺失记录（显式 fallback 证据）


def icons_available():
    try:
        import qtawesome  # noqa: F401
        return True
    except Exception:
        return False


def icon_backend():
    """N1 兼容：qtawesome 是否可用（fallback 表示未安装）。"""
    global _ICON_BACKEND
    if _ICON_BACKEND is None:
        _ICON_BACKEND = 'qtawesome' if icons_available() else 'fallback'
    return _ICON_BACKEND


def fallback_icon(kind='new'):
    style = QApplication.style()
    sp = _FALLBACK_STANDARD.get(kind, QStyle.SP_FileIcon)
    return style.standardIcon(sp)


def _record_source(name, source, detail=''):
    event = {'name': name, 'source': source, 'detail': detail}
    _ICON_SOURCES.append(event)
    return event


def icon_sources():
    """返回所有图标加载来源记录（local / qtawesome / qt-standard）。"""
    return [dict(e) for e in _ICON_SOURCES]


def icon_source(name=None):
    """指定名称最后一次加载来源；name 为空时返回最后一条。"""
    if name is None:
        return _ICON_SOURCES[-1]['source'] if _ICON_SOURCES else None
    for event in reversed(_ICON_SOURCES):
        if event['name'] == name:
            return event['source']
    return None


def icon_source_counts():
    counts = {}
    for event in _ICON_SOURCES:
        counts[event['source']] = counts.get(event['source'], 0) + 1
    return counts


def local_icon_path(name):
    return ASSET_ICON_DIR / f'{name}.svg'


def _render_svg(path, color=None, sizes=(16, 24, 30, 32)):
    """渲染单色 SVG，并按主题色着色；返回 QIcon 或 None。"""
    try:
        from PySide6.QtSvg import QSvgRenderer
    except Exception as exc:                          # noqa: BLE001
        _LOCAL_MISSES.append((str(path), f'QtSvg 不可用: {exc}'))
        return None
    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        _LOCAL_MISSES.append((str(path), 'SVG 无法解析'))
        return None
    icon = QIcon()
    for size in sizes:
        pix = QPixmap(int(size), int(size))
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        try:
            renderer.render(painter)
        finally:
            painter.end()
        if color:
            painter = QPainter(pix)
            try:
                painter.setCompositionMode(
                    QPainter.CompositionMode_SourceIn)
                painter.fillRect(pix.rect(), QColor(color))
            finally:
                painter.end()
        icon.addPixmap(pix)
    return icon


def local_icon(name, color=None, sizes=(16, 24, 30, 32)):
    """加载本地 SVG；不存在/无效时返回 None（由调用方显式 fallback）。"""
    if not name:
        return None
    path = local_icon_path(name)
    if not path.is_file() or path.stat().st_size <= 0:
        _LOCAL_MISSES.append((str(path), '本地 SVG 缺失'))
        return None
    return _render_svg(path, color=color, sizes=sizes)


def make_icon(qta_name='', fallback_kind='new', color=None, local_name=None):
    """本地 SVG → QtAwesome → Qt 标准；每次显式记录来源。

    - `local_name` 为空：保持 N1 行为（QtAwesome → Qt 标准）；
    - `local_name` 指定但文件缺失：记录 `_LOCAL_MISSES` 后继续降级，
      最终来源为 qtawesome/qt-standard（缺失不假成功）。
    """
    if local_name:
        icon = local_icon(local_name, color=color)
        if icon is not None:
            _record_source(local_name, 'local', str(local_icon_path(local_name)))
            return icon
        _FALLBACK_LAST.append(
            (local_name, f'本地 SVG 缺失: {local_icon_path(local_name)}'))
    if icons_available() and qta_name:
        try:
            import qtawesome as qta
            icon = qta.icon(qta_name, color=color) if color \
                else qta.icon(qta_name)
            _record_source(local_name or qta_name, 'qtawesome')
            return icon
        except Exception as exc:                      # noqa: BLE001
            _FALLBACK_LAST.append((qta_name, str(exc)))
            _record_source(local_name or qta_name, 'qtawesome-failed',
                           str(exc))
    else:
        _FALLBACK_LAST.append((qta_name, 'qtawesome 未安装'))
    _record_source(local_name or qta_name or fallback_kind, 'qt-standard',
                   fallback_kind)
    return fallback_icon(fallback_kind)


def fallback_events():
    """N1 兼容：fallback 原因记录（空 list 表示全部用 QtAwesome）。"""
    return list(_FALLBACK_LAST)


def local_misses():
    """本地 SVG 缺失/无效记录（task-52 显式 fallback 证据）。"""
    return list(_LOCAL_MISSES)


_CATEGORY_ICON_CACHE = {}


def category_icon(kind):
    """Navicat 分类页签的单色图标（用户/报表/备份/计划/模型）。"""
    color = icon_color()
    key = (kind, color)
    cached = _CATEGORY_ICON_CACHE.get(key)
    if cached is not None:
        return cached
    pix = QPixmap(28, 28)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.8)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    if kind == 'user':
        painter.drawEllipse(9, 4, 10, 10)
        painter.drawArc(5, 15, 18, 16, 0, 180 * 16)
    elif kind == 'report':
        painter.drawRect(6, 3, 16, 21)
        painter.drawLine(9, 18, 9, 14)
        painter.drawLine(13, 18, 13, 10)
        painter.drawLine(17, 18, 17, 12)
    elif kind == 'backup':
        painter.drawEllipse(6, 4, 16, 6)
        painter.drawLine(6, 7, 6, 21)
        painter.drawLine(22, 7, 22, 21)
        painter.drawArc(6, 18, 16, 6, 180 * 16, 180 * 16)
    elif kind == 'schedule':
        painter.drawEllipse(5, 5, 18, 18)
        painter.drawLine(14, 14, 14, 9)
        painter.drawLine(14, 14, 18, 16)
    elif kind == 'model':
        painter.drawRect(4, 4, 7, 6)
        painter.drawRect(17, 4, 7, 6)
        painter.drawRect(10, 18, 8, 6)
        painter.drawLine(11, 7, 17, 7)
        painter.drawLine(8, 10, 12, 18)
        painter.drawLine(20, 10, 16, 18)
    else:
        painter.drawRect(5, 5, 18, 18)
    painter.end()
    icon = QIcon(pix)
    _CATEGORY_ICON_CACHE[key] = icon
    return icon


class NavicatCategoryBar(QToolBar):
    """Navicat 式顶部大分类页签（连接/表/视图/查询/工具）。"""

    category_selected = Signal(str)

    def __init__(self, categories, parent=None, pinned=None):
        super().__init__('NavicatCategories', parent)
        self.setObjectName('NavicatCategoryBar')
        self.setMovable(False)
        self.setFloatable(False)
        self.setIconSize(QSize(28, 28))
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.buttons = {}
        self._category_actions = {}
        self._hidden_categories = set()
        self._overflow_guard = False
        self._pinned = set(pinned) if pinned is not None else None
        self._current_group = categories[0][0] if categories else ''
        for group, label, icon_name in categories:
            button = QToolButton(self)
            button.setProperty('navCategory', True)
            button.setText(label)
            button.setToolTip(label)
            if icon_name.startswith('cat_'):
                button.setIcon(category_icon(icon_name[4:]))
            else:
                button.setIcon(make_icon('', 'table', local_name=icon_name))
            button.setIconSize(QSize(28, 28))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setMinimumWidth(78)
            button.setMinimumHeight(56)
            button.clicked.connect(
                lambda _checked=False, g=group:
                self.category_selected.emit(g))
            action = self.addWidget(button)
            self.buttons[group] = button
            self._category_actions[group] = action
            button.installEventFilter(self)
        self._overflow_btn = QToolButton(self)
        self._overflow_btn.setText('»')
        self._overflow_btn.setToolTip(i18n.t('category.more'))
        self._overflow_btn.setPopupMode(QToolButton.InstantPopup)
        self._overflow_btn.setAutoRaise(True)
        menu = QMenu(self._overflow_btn)
        menu.aboutToShow.connect(self._populate_overflow_menu)
        self._overflow_btn.setMenu(menu)
        self._overflow_action = self.addWidget(self._overflow_btn)
        self._overflow_action.setVisible(False)
        self.setAccessibleName(i18n.t('toolbar.navicat_a11y'))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._update_overflow)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._update_overflow)

    def set_pinned_categories(self, pinned=None):
        """固定默认可见分类；None 恢复经典全部分类（宽屏时）。"""
        self._pinned = set(pinned) if pinned is not None else None
        try:
            self._update_overflow()
        except Exception:
            pass

    def _update_overflow(self):
        if self._overflow_guard or not self.isVisible() or self.width() <= 0:
            return
        self._overflow_guard = True
        try:
            self._hidden_categories = set()
            for group, button in self.buttons.items():
                button.setVisible(True)
                self._category_actions[group].setVisible(True)
            self._overflow_btn.setVisible(False)
            self._overflow_action.setVisible(False)
            available = self.width() - 8
            overflow_width = self._overflow_btn.sizeHint().width() + 10
            widths = {group: button.sizeHint().width()
                      for group, button in self.buttons.items()}
            visible = list(self.buttons)
            if self._pinned is not None:
                visible = [g for g in visible if g in self._pinned]
                for group in list(self.buttons):
                    if group in visible:
                        continue
                    self._hidden_categories.add(group)
                    self.buttons[group].setVisible(False)
                    self._category_actions[group].setVisible(False)
            while (visible
                   and sum(widths[g] for g in visible) + overflow_width
                   > available):
                group = visible.pop()
                self._hidden_categories.add(group)
                self.buttons[group].setVisible(False)
                self._category_actions[group].setVisible(False)
            self._overflow_btn.setVisible(bool(self._hidden_categories))
            self._overflow_action.setVisible(bool(self._hidden_categories))
        finally:
            self._overflow_guard = False

    def _populate_overflow_menu(self):
        menu = self._overflow_btn.menu()
        if menu is None:
            return
        menu.clear()
        for group in self.buttons:
            if group not in self._hidden_categories:
                continue
            action = menu.addAction(self.buttons[group].text())
            action.triggered.connect(
                lambda _checked=False, g=group:
                self.category_selected.emit(g))
        if menu.isEmpty():
            menu.addAction(i18n.t('category.none')).setEnabled(False)

    def select(self, group):
        previous = getattr(self, '_current_group', '')
        for name in {previous, group}:
            button = self.buttons.get(name)
            if button is None:
                continue
            button.setProperty('navSelected', name == group)
            button.style().unpolish(button)
            button.style().polish(button)
        if group in self.buttons:
            self._current_group = group

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.KeyPress
                and event.key() in (Qt.Key_Left, Qt.Key_Right)):
            self._move_category(-1 if event.key() == Qt.Key_Left else 1)
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            self._move_category(-1 if event.key() == Qt.Key_Left else 1)
            return
        super().keyPressEvent(event)

    def _move_category(self, delta):
        groups = list(self.buttons)
        if not groups:
            return
        current = (self._current_group if self._current_group in groups
                   else groups[0])
        group = groups[(groups.index(current) + delta) % len(groups)]
        self.select(group)
        self.category_selected.emit(group)


@dataclass
class RibbonActionSpec:
    action_id: str
    label: str                 # QAction text（保留 i18n 兼容标签）
    clean_label: str           # 按钮显示文本（去掉 emoji）
    callback: object
    icon: str = ''
    fallback_kind: str = 'new'
    group: str = '工具'
    needs_connection: bool = False
    tooltip: str = ''
    local_icon: str = ''       # task-52：本地 SVG 名（不含 .svg）


class RibbonCustomizeDialog(QDialog):
    """工具栏自定义：动作显示/隐藏 + 分组顺序（2026-12-03）。"""

    def __init__(self, specs, hidden=None, group_order=None, parent=None):
        super().__init__(parent)
        self.specs = list(specs or [])
        hidden = set(hidden or [])
        self.setWindowTitle(i18n.t('toolbar.customize_title'))
        self.resize(560, 520)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(i18n.t('toolbar.customize_hint')))

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(['动作'])
        groups = [g for g in (group_order or [])
                  if any(s.group == g for s in self.specs)]
        for spec in self.specs:
            if spec.group not in groups:
                groups.append(spec.group)
        for group in groups:
            top = QTreeWidgetItem(self.tree, [group])
            top.setFlags(Qt.ItemIsEnabled)
            for spec in self.specs:
                if spec.group != group:
                    continue
                child = QTreeWidgetItem(top, [spec.clean_label])
                child.setData(0, Qt.UserRole, spec.action_id)
                child.setCheckState(
                    0, Qt.Unchecked if spec.action_id in hidden
                    else Qt.Checked)
        self.tree.expandAll()
        layout.addWidget(self.tree, 1)

        order_row = QHBoxLayout()
        order_row.addWidget(QLabel(i18n.t('toolbar.group_order')))
        self.order_list = QListWidget()
        for group in groups:
            self.order_list.addItem(group)
        order_row.addWidget(self.order_list, 1)
        buttons_col = QVBoxLayout()
        up_btn = QPushButton('↑')
        down_btn = QPushButton('↓')
        up_btn.clicked.connect(lambda: self._move(-1))
        down_btn.clicked.connect(lambda: self._move(1))
        buttons_col.addWidget(up_btn)
        buttons_col.addWidget(down_btn)
        buttons_col.addStretch()
        order_row.addLayout(buttons_col)
        layout.addLayout(order_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(
            i18n.t('toolbar.ok'))
        buttons.button(QDialogButtonBox.Cancel).setText(
            i18n.t('toolbar.cancel'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _move(self, delta):
        row = self.order_list.currentRow()
        target = row + delta
        if row < 0 or target < 0 or target >= self.order_list.count():
            return
        item = self.order_list.takeItem(row)
        self.order_list.insertItem(target, item)
        self.order_list.setCurrentRow(target)

    def hidden_actions(self):
        hidden = []
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                child = top.child(j)
                if child.checkState(0) != Qt.Checked:
                    hidden.append(child.data(0, Qt.UserRole))
        return hidden

    def result_group_order(self):
        return [self.order_list.item(i).text()
                for i in range(self.order_list.count())]


class RibbonBar(QToolBar):
    """Ribbon 主工具栏（QToolBar 子类，兼容 `_main_toolbar` 既有断言）。"""

    def __init__(self, specs=None, parent=None):
        super().__init__('Ribbon', parent)
        self.setObjectName('RibbonBar')
        self.setMovable(False)
        self.setFloatable(False)
        self.setIconSize(QSize(16, 16))
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.groups = []
        self.actions_by_id = {}
        self.buttons_by_id = {}
        self.group_frames = {}
        self.icon_sources_by_id = {}
        self._connection_dependent = []
        self._compat_actions = []
        self._specs = list(specs or [])
        self._group_separators = {}
        self._group_actions = {}
        self._hidden_groups = set()
        self._active_group = None
        self._overflow_guard = False
        self._overflow_btn = QToolButton(self)
        self._overflow_btn.setText('»')
        self._overflow_btn.setToolTip(i18n.t('toolbar.more_tip'))
        self._overflow_btn.setPopupMode(QToolButton.InstantPopup)
        self._overflow_btn.setAutoRaise(True)
        overflow_menu = QMenu(self._overflow_btn)
        overflow_menu.aboutToShow.connect(self._populate_overflow_menu)
        self._overflow_btn.setMenu(overflow_menu)
        self._overflow_btn.setVisible(False)
        self._build()
        self.update_availability(False)

    def _icon_for(self, spec, color=None):
        return make_icon(spec.icon, spec.fallback_kind,
                         color=color, local_name=spec.local_icon or None)

    def _build(self):
        grouped = {}
        order = []
        for spec in self._specs:
            if spec.group not in grouped:
                grouped[spec.group] = []
                order.append(spec.group)
            grouped[spec.group].append(spec)
        for group_name in order:
            self._add_group(group_name, grouped[group_name])
        # 兼容既有测试：`_main_toolbar.actions()` 需要看到动作文本；
        # 真实视觉按钮在 RibbonGroup 里（QToolButton），这里是隐藏的
        # 同源 QAction，仅用于 i18n/可访问性/旧接口断言。
        color = icon_color()
        for spec in self._specs:
            act = QAction(spec.label, self)
            act.setToolTip(spec.tooltip or spec.clean_label)
            act.setIcon(self._icon_for(spec, color))
            act.triggered.connect(spec.callback)
            act.setVisible(False)
            self.addAction(act)
            self.actions_by_id[spec.action_id] = act
            self.icon_sources_by_id[spec.action_id] = icon_source(
                spec.local_icon) if spec.local_icon else icon_source()
            if spec.needs_connection:
                self._connection_dependent.append(act)
            self._compat_actions.append(act)
        self.setWindowTitle(i18n.t('toolbar.ribbon_title'))
        self.setAccessibleName(i18n.t('toolbar.ribbon_a11y'))
        self._overflow_action = self.addWidget(self._overflow_btn)
        self._overflow_action.setVisible(False)

    def _add_group(self, group_name, specs):
        frame = QFrame()
        frame.setObjectName('RibbonGroup')
        v = QVBoxLayout(frame)
        v.setContentsMargins(4, 2, 4, 1)
        v.setSpacing(0)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        color = icon_color()
        for spec in specs:
            btn = QToolButton()
            btn.setProperty('ribbon', True)
            btn.setText(spec.clean_label)
            btn.setToolTip(spec.tooltip or spec.clean_label)
            btn.setIcon(self._icon_for(spec, color))
            btn.setIconSize(QSize(16, 16))
            btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            btn.setAccessibleName(spec.clean_label)
            btn.setMinimumHeight(28)
            btn.setMaximumHeight(32)
            btn.clicked.connect(spec.callback)
            if spec.needs_connection:
                btn.setProperty('needs_connection', True)
                self._connection_dependent_buttons = getattr(
                    self, '_connection_dependent_buttons', [])
                self._connection_dependent_buttons.append(btn)
            row.addWidget(btn)
            self.buttons_by_id[spec.action_id] = btn
        v.addLayout(row)
        group_action = self.addWidget(frame)
        separator = self.addSeparator()
        self.groups.append(group_name)
        self.group_frames[group_name] = frame
        self._group_actions[group_name] = group_action
        self._group_separators[group_name] = separator

    def show_group(self, group):
        """Navicat 分类栏：只显示当前分类的上下文动作。"""
        self._active_group = group if group in self.group_frames else None
        for name, frame in self.group_frames.items():
            visible = self._active_group is None or name == self._active_group
            frame.setVisible(visible)
            action = self._group_actions.get(name)
            if action is not None:
                action.setVisible(visible)
            separator = self._group_separators.get(name)
            if separator is not None:
                separator.setVisible(visible)
        self._update_overflow()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._update_overflow)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._update_overflow)

    def _update_overflow(self):
        """窄窗口时把放不下的分组收进「»」菜单（Navicat 式溢出）。"""
        if self._overflow_guard or not self.isVisible() or self.width() <= 0:
            return
        self._overflow_guard = True
        try:
            self._hidden_groups = set()
            active = self._active_group
            for group, frame in self.group_frames.items():
                visible = active is None or group == active
                frame.setVisible(visible)
                action = self._group_actions.get(group)
                if action is not None:
                    action.setVisible(visible)
                separator = self._group_separators.get(group)
                if separator is not None:
                    separator.setVisible(visible)
            self._overflow_btn.setVisible(False)
            self._overflow_action.setVisible(False)
            available = self.width() - 12
            overflow_width = self._overflow_btn.sizeHint().width() + 10
            widths = {group: self.group_frames[group].sizeHint().width()
                      for group in self.groups}
            visible_groups = ([active] if active in widths
                              else list(self.groups))
            while (visible_groups
                   and sum(widths[g] for g in visible_groups) + overflow_width
                   > available):
                group = visible_groups.pop()
                self._hidden_groups.add(group)
                self.group_frames[group].setVisible(False)
                action = self._group_actions.get(group)
                if action is not None:
                    action.setVisible(False)
                separator = self._group_separators.get(group)
                if separator is not None:
                    separator.setVisible(False)
            self._overflow_btn.setVisible(bool(self._hidden_groups))
            self._overflow_action.setVisible(bool(self._hidden_groups))
        finally:
            self._overflow_guard = False

    def _populate_overflow_menu(self):
        menu = self._overflow_btn.menu()
        if menu is None:
            return
        menu.clear()
        for group in self.groups:
            if group not in self._hidden_groups:
                continue
            if not menu.isEmpty():
                menu.addSeparator()
            for spec in self._specs:
                if spec.group != group:
                    continue
                action = menu.addAction(spec.clean_label)
                button = self.buttons_by_id.get(spec.action_id)
                action.setEnabled(bool(button and button.isEnabled()))
                action.triggered.connect(spec.callback)
        if menu.isEmpty():
            menu.addAction(i18n.t('toolbar.none_hidden')).setEnabled(False)

    def refresh_icons(self, color=None):
        """task-52：主题切换后按新 icon token 重新渲染本地 SVG 图标。"""
        color = color or icon_color()
        for spec in self._specs:
            icon = self._icon_for(spec, color)
            btn = self.buttons_by_id.get(spec.action_id)
            if btn is not None:
                btn.setIcon(icon)
            act = self.actions_by_id.get(spec.action_id)
            if act is not None:
                act.setIcon(icon)
            self.icon_sources_by_id[spec.action_id] = (
                icon_source(spec.local_icon) if spec.local_icon
                else icon_source())
        return self.icon_sources_by_id

    def update_availability(self, has_connection):
        """显式禁用/启用依赖连接的动作（不可用动作不假可点）。"""
        for act in self._connection_dependent:
            act.setEnabled(bool(has_connection))
        for btn in getattr(self, '_connection_dependent_buttons', []):
            btn.setEnabled(bool(has_connection))

    def action(self, action_id):
        return self.actions_by_id.get(action_id)

    def button(self, action_id):
        return self.buttons_by_id.get(action_id)

    def action_ids(self):
        return list(self.actions_by_id.keys())

    def icon_source(self, action_id=None):
        if action_id is None:
            return dict(self.icon_sources_by_id)
        return self.icon_sources_by_id.get(action_id)

    def local_icon_count(self):
        return sum(1 for source in self.icon_sources_by_id.values()
                   if source == 'local')

    def icon_fallback_count(self):
        return len(_FALLBACK_LAST)
