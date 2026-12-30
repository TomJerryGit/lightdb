"""Small reusable shell components built on the design tokens.

The widgets deliberately stay thin QWidget subclasses so existing QSS,
accessibility names and tests keep working.  New chrome should compose these
components instead of adding one-off colours/paddings to main_window.py.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QSizePolicy, QToolButton

from .theme import icon_color
from .toolbar import make_icon


def _local_icon(name, color=None):
    return make_icon('', 'new', color=color or icon_color(), local_name=name)


class IconButton(QToolButton):
    """Compact icon button with local SVG icon, tooltip and focus support."""

    def __init__(self, icon_name='', tooltip='', text='', parent=None,
                 accessible_name=None, icon_size=16):
        super().__init__(parent)
        self._icon_name = str(icon_name or '')
        self._icon_size = int(icon_size or 16)
        self.setAutoRaise(True)
        self.setIconSize(QSize(self._icon_size, self._icon_size))
        self.setToolButtonStyle(
            Qt.ToolButtonTextBesideIcon if text else Qt.ToolButtonIconOnly)
        self.setProperty('role', 'iconButton')
        self.setProperty('hasText', bool(text))
        if text:
            self.setText(text)
        if tooltip:
            self.setToolTip(tooltip)
        self.setAccessibleName(accessible_name or text or tooltip or '')
        self.refresh_icon()

    def refresh_icon(self):
        if self._icon_name:
            self.setIcon(_local_icon(self._icon_name))


class SearchField(QLineEdit):
    """Search input with a leading SVG icon and clear button."""

    def __init__(self, placeholder='', accessible_name='', parent=None):
        super().__init__(parent)
        self.setProperty('searchField', True)
        self.setClearButtonEnabled(True)
        self.setPlaceholderText(placeholder or '')
        if accessible_name:
            self.setAccessibleName(accessible_name)
        self._search_action = self.addAction(
            _local_icon('search'), QLineEdit.LeadingPosition)

    def refresh_icon(self):
        if self._search_action is not None:
            self._search_action.setIcon(_local_icon('search'))


class StatusChip(QLabel):
    """Compact status-bar label with semantic tone (QSS property based)."""

    TONES = ('neutral', 'success', 'warning', 'danger', 'info')

    def __init__(self, text='', tone='neutral', parent=None):
        super().__init__(text, parent)
        self.setProperty('chip', True)
        self.setProperty('chipTone', self._norm_tone(tone))
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)

    @classmethod
    def _norm_tone(cls, tone):
        tone = str(tone or 'neutral')
        return tone if tone in cls.TONES else 'neutral'

    def tone(self):
        return str(self.property('chipTone') or 'neutral')

    def setTone(self, tone):
        tone = self._norm_tone(tone)
        if tone == self.tone():
            return
        self.setProperty('chipTone', tone)
        style = self.style()
        if style is not None:
            style.unpolish(self)
            style.polish(self)
        self.update()


__all__ = ['IconButton', 'SearchField', 'StatusChip']
