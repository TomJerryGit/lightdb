"""Ctrl+K 命令面板：模糊搜索动作/表/分类，回车执行。"""
from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import QEvent, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QStyle, QStyledItemDelegate, QStyleOptionViewItem, QVBoxLayout,
)

from .design_system import IconButton, SearchField
from .theme import theme_color, token
from ..utils.i18n import i18n


@dataclass
class Command:
    title: str
    subtitle: str = ''
    shortcut: str = ''
    callback: Optional[Callable] = None
    keywords: str = ''
    category: str = ''
    id: str = ''
    section: str = ''
    sort_order: int = 0


_SECTION_ROLE = Qt.UserRole + 1
_HEADER_ROLE = Qt.UserRole + 2
_CATEGORY_CHIP_ROLE = Qt.UserRole + 3


def _score(query, text):
    """轻量模糊匹配：子序列 + 连续/前缀加分；不匹配返回 -1。"""
    query = (query or '').strip().lower()
    text = (text or '').lower()
    if not query:
        return 0
    if query in text:
        return 100 - text.index(query)
    position = -1
    score = 0
    for char in query:
        found = text.find(char, position + 1)
        if found < 0:
            return -1
        score += 1 if found == position + 1 else 0
        position = found
    return score


class _CommandDelegate(QStyledItemDelegate):
    """Draw section header, title, detail and shortcut/category chips."""

    ROW_HEIGHT = 54
    HEADER_HEIGHT = 24

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        header = self.HEADER_HEIGHT if index.data(_HEADER_ROLE) else 0
        size.setHeight(self.ROW_HEIGHT + header)
        return size

    def _paint_header(self, painter, option, section):
        rect = option.rect
        header_rect = QRect(
            rect.left() + 10, rect.top() + 3,
            max(20, rect.width() - 20), self.HEADER_HEIGHT - 4)
        font = QFont(option.font)
        font.setPixelSize(token('font_size', 'xs', 11))
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(theme_color('fg_dim')))
        metrics = QFontMetrics(font)
        text = metrics.elidedText(
            section, Qt.ElideRight, header_rect.width())
        painter.drawText(header_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
        line_left = header_rect.left() + min(
            metrics.horizontalAdvance(text) + 10, header_rect.width())
        if line_left < header_rect.right() - 8:
            line_y = header_rect.top() + header_rect.height() // 2
            painter.setPen(QColor(theme_color('border')))
            painter.drawLine(
                line_left, line_y, header_rect.right() - 8, line_y)

    def paint(self, painter, option, index):
        command = index.data(Qt.UserRole)
        if not isinstance(command, Command):
            super().paint(painter, option, index)
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        section = str(index.data(_SECTION_ROLE) or '')
        if index.data(_HEADER_ROLE) and section:
            self._paint_header(painter, option, section)
        header_height = (
            self.HEADER_HEIGHT if index.data(_HEADER_ROLE) else 0)
        rect = QRect(
            option.rect.left() + 4,
            option.rect.top() + header_height + 2,
            max(20, option.rect.width() - 8),
            self.ROW_HEIGHT - 4,
        )
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        radius = token('radius', 'md', 6)
        if selected or hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(
                theme_color('selection') if selected
                else theme_color('hover')))
            painter.drawRoundedRect(rect, radius, radius)
        title_color = theme_color('selection_fg') if selected \
            else theme_color('fg')
        dim_color = theme_color('selection_fg') if selected \
            else theme_color('fg_dim')
        shortcut = str(command.shortcut or '')
        shortcut_width = 0
        if shortcut:
            chip_font = QFont(option.font)
            chip_font.setPixelSize(token('font_size', 'xs', 11))
            shortcut_width = QFontMetrics(chip_font).horizontalAdvance(
                shortcut) + 18
        left = rect.left() + 10
        right = rect.right() - 10
        title_right = right - (shortcut_width + 8 if shortcut else 0)
        title_font = QFont(option.font)
        title_font.setPixelSize(token('font_size', 'base', 13))
        title_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor(title_color))
        title_rect = QRect(left, rect.top() + 6,
                           max(20, title_right - left), 20)
        title = QFontMetrics(title_font).elidedText(
            command.title, Qt.ElideRight, title_rect.width())
        painter.drawText(title_rect, Qt.AlignVCenter | Qt.AlignLeft, title)

        sub_font = QFont(option.font)
        sub_font.setPixelSize(token('font_size', 'xs', 11))
        metrics = QFontMetrics(sub_font)
        category = (
            str(command.category or '')
            if index.data(_CATEGORY_CHIP_ROLE) else '')
        category_width = 0
        if category:
            category_width = min(
                metrics.horizontalAdvance(category) + 14,
                max(20, right - left))
        subtitle = str(command.subtitle or '')
        if not subtitle and not category:
            if not section or command.category != section:
                subtitle = str(command.category or '')
        sub_right = right - (category_width + 8 if category else 0)
        if subtitle:
            painter.setFont(sub_font)
            painter.setPen(QColor(dim_color))
            sub_rect = QRect(left, rect.top() + 28,
                             max(20, sub_right - left), 16)
            elapsed = QFontMetrics(sub_font).elidedText(
                subtitle, Qt.ElideRight, sub_rect.width())
            painter.drawText(sub_rect, Qt.AlignVCenter | Qt.AlignLeft,
                             elapsed)
        if category:
            painter.setFont(sub_font)
            label = metrics.elidedText(
                category, Qt.ElideRight, max(20, category_width - 12))
            chip_rect = QRect(
                right - category_width, rect.top() + 26,
                category_width, 18)
            chip_bg = theme_color('panel') if not selected \
                else theme_color('selection')
            chip_border = theme_color('border') if not selected \
                else theme_color('selection_fg')
            painter.setPen(QColor(chip_border))
            painter.setBrush(QColor(chip_bg))
            painter.drawRoundedRect(
                chip_rect, token('radius', 'sm', 4),
                token('radius', 'sm', 4))
            painter.setPen(QColor(dim_color))
            painter.drawText(
                chip_rect, Qt.AlignCenter | Qt.TextSingleLine, label)
        if shortcut:
            chip_font = QFont(option.font)
            chip_font.setPixelSize(token('font_size', 'xs', 11))
            painter.setFont(chip_font)
            chip_rect = QRect(
                right - shortcut_width, rect.top() + 6,
                shortcut_width, 20)
            chip_bg = theme_color('panel') if not selected \
                else theme_color('selection')
            chip_border = theme_color('border') if not selected \
                else theme_color('selection_fg')
            painter.setPen(QColor(chip_border))
            painter.setBrush(QColor(chip_bg))
            painter.drawRoundedRect(
                chip_rect, token('radius', 'sm', 4), token('radius', 'sm', 4))
            painter.setPen(QColor(dim_color))
            painter.drawText(
                chip_rect, Qt.AlignCenter | Qt.TextSingleLine, shortcut)
        painter.restore()


class CommandPalette(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('commandPalette')
        self.setWindowTitle(i18n.t('palette.title'))
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setModal(True)
        self.resize(720, 520)
        self._commands = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(6)
        self.title_label = QLabel(i18n.t('palette.title'))
        self.title_label.setObjectName('paletteTitle')
        header.addWidget(self.title_label)
        header.addStretch(1)
        self.close_button = IconButton(
            'close', i18n.t('palette.close'), parent=self,
            accessible_name=i18n.t('palette.close'))
        self.close_button.setObjectName('paletteClose')
        self.close_button.clicked.connect(self.reject)
        header.addWidget(self.close_button)
        layout.addLayout(header)

        self.search = SearchField(
            i18n.t('palette.placeholder'), i18n.t('palette.title'))
        self.search.setObjectName('paletteSearch')
        self.search.textChanged.connect(self._refresh)
        self.search.installEventFilter(self)
        layout.addWidget(self.search)

        self.empty_label = QLabel(i18n.t('palette.empty'))
        self.empty_label.setObjectName('paletteEmpty')
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.hide()
        layout.addWidget(self.empty_label)

        self.list = QListWidget()
        self.list.setObjectName('paletteList')
        self.list.setMouseTracking(True)
        self.list.setItemDelegate(_CommandDelegate(self.list))
        self.list.itemClicked.connect(lambda _item: self._execute_current())
        layout.addWidget(self.list, 1)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.hint = QLabel(i18n.t('palette.hint'))
        self.hint.setObjectName('paletteHint')
        footer.addWidget(self.hint)
        footer.addStretch(1)
        self.count_label = QLabel('')
        self.count_label.setObjectName('paletteCount')
        footer.addWidget(self.count_label)
        layout.addLayout(footer)

    def set_commands(self, commands):
        self._commands = list(commands or [])
        self._refresh(self.search.text())
        self.search.setFocus()

    def _filtered(self):
        query = self.search.text()
        scored = []
        for index, command in enumerate(self._commands):
            haystack = ' '.join((
                command.title, command.subtitle, command.keywords,
                command.shortcut, command.category))
            score = _score(query, haystack)
            if score >= 0:
                scored.append((score, index, command))
        scored.sort(key=lambda row: (-row[0], row[1]))
        return [row[2] for row in scored]

    def _empty_view(self):
        """Curated/recent first, then the remaining grouped actions."""
        indexed = list(enumerate(self._commands))
        indexed.sort(
            key=lambda row: (getattr(row[1], 'sort_order', 0), row[0]))
        return [command for _index, command in indexed]

    def _display_commands(self):
        if not self.search.text().strip():
            return self._empty_view()
        return self._filtered()

    def _refresh(self, _text=''):
        searching = bool(self.search.text().strip())
        filtered = self._display_commands()
        shown = filtered[:200]
        self.list.clear()
        previous_section = None
        for command in shown:
            item = QListWidgetItem(command.title)
            item.setData(Qt.UserRole, command)
            section = (
                '' if searching
                else str(getattr(command, 'section', '') or ''))
            item.setData(_SECTION_ROLE, section)
            item.setData(
                _HEADER_ROLE,
                bool(section) and section != previous_section)
            item.setData(
                _CATEGORY_CHIP_ROLE,
                bool(searching and command.category))
            previous_section = section
            tip = command.subtitle or command.title
            if command.shortcut:
                tip += '\n' + command.shortcut
            item.setToolTip(tip)
            self.list.addItem(item)
        has_results = bool(filtered)
        self.list.setVisible(has_results)
        self.empty_label.setVisible(not has_results)
        if has_results:
            self.list.setCurrentRow(0)
        self.count_label.setText(
            i18n.t('palette.count').format(count=len(shown))
            if has_results else '')

    def visible_titles(self):
        return [command.title for command in self._display_commands()]

    def _execute_current(self):
        item = self.list.currentItem()
        if item is None:
            if self.list.count():
                item = self.list.item(0)
            else:
                return
        command = item.data(Qt.UserRole)
        if not isinstance(command, Command):
            return
        callback = getattr(command, 'callback', None)
        self.accept()
        if callable(callback):
            QTimer.singleShot(0, callback)

    def showEvent(self, event):
        super().showEvent(event)
        self.search.setFocus()

    def eventFilter(self, obj, event):
        if obj is self.search and event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Down, Qt.Key_Up):
                if not self.list.isVisible() or not self.list.count():
                    return True
                row = self.list.currentRow()
                count = self.list.count()
                row = 0 if key == Qt.Key_Down and row < 0 else row
                step = 1 if key == Qt.Key_Down else -1
                self.list.setCurrentRow((row + step) % count)
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._execute_current()
                return True
            if key == Qt.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, event)
