"""主窗口状态栏 / 通知（从 main_window.py 拆出）。

运行时翻译桥接层已移除；状态文案一律走 `i18n.t`。
"""
from PySide6.QtWidgets import QLineEdit, QSplitter, QStatusBar

from ..utils.i18n import i18n
from .design_system import IconButton, StatusChip
from .theme import theme_color


def cursor_status_text(editor) -> str:
    """状态栏光标信息：`Ln 3, Col 12 · 选中 5`；无编辑器返回空。"""
    if editor is None:
        return ''
    try:
        cursor = editor.textCursor()
        line = cursor.blockNumber() + 1
        col = cursor.positionInBlock() + 1
        selected = len(cursor.selectedText())
    except Exception:                             # noqa: BLE001
        return ''
    text = f'Ln {line}, Col {col}'
    if selected:
        text += i18n.t('status.selected').format(n=selected)
    return text


class StatusLineEdit(QLineEdit):
    """状态栏单行框：完整错误文本可选中复制。"""


class MainWindowStatusMixin:
    """状态栏文本、光标信息、toast。"""

    def _build_statusbar(self):
            sb = QStatusBar()
            sb.setSizeGripEnabled(False)
            self.setStatusBar(sb)
            # 用只读 QLineEdit 而不是 QLabel：完整错误文本可以在状态栏里
            # 直接选中复制（以前是 `any_error[:80]` 静默截断，后面的诊断信息
            # 用户永远看不到）。用 QLineEdit 仍然保持单行高度与横向滚动。
            self.status_label = StatusLineEdit(i18n.t('status.ready'))
            self.status_label.setReadOnly(True)
            self.status_label.setFrame(False)
            self.status_label.setStyleSheet(
                "QLineEdit { background: transparent; border: none; color: %s; }"
                % theme_color('fg'))
            sb.addWidget(self.status_label)
            self.cursor_label = StatusChip('', 'neutral')
            sb.addPermanentWidget(self.cursor_label)
            self.db_label = StatusChip('', 'neutral')
            sb.addPermanentWidget(self.db_label)
            self.conn_label = StatusChip(
                i18n.t('status.disconnected'), 'neutral')
            sb.addPermanentWidget(self.conn_label)
            self.command_hint = IconButton(
                'command', i18n.t('status.command_hint_tip'),
                text=i18n.t('status.command_hint'),
                parent=self, accessible_name=i18n.t('status.command_hint_tip'))
            self.command_hint.setObjectName('statusCommandHint')
            self.command_hint.clicked.connect(self._open_command_palette)
            sb.addPermanentWidget(self.command_hint)

    def _refresh_connection_status(self):
        """Refresh status chips/title from the selected tree connection."""
        conn = self._get_current_conn() if hasattr(self, '_get_current_conn') \
            else None
        connected = bool(conn is not None and self._conn_ui_connected(conn))
        if connected:
            info = conn.config
            self.conn_label.setText(
                i18n.t('status.connected_full').format(
                    name=info.name, host=info.host, port=info.port))
            try:
                self._update_window_title(info.name)
            except Exception:
                pass
        else:
            self.conn_label.setText(i18n.t('status.unconnected'))
            try:
                self._update_window_title()
            except Exception:
                pass
        self.conn_label.setToolTip(self.conn_label.text())
        self._refresh_status_context(conn, connected)

    def _refresh_status_context(self, conn=None, connected=None):
        """Refresh database chip, command hint and query-tab tooltips."""
        try:
            hint_tip = i18n.t('status.command_hint_tip')
            self.command_hint.setText(i18n.t('status.command_hint'))
            self.command_hint.setToolTip(hint_tip)
            self.command_hint.setAccessibleName(hint_tip)
            if connected is None:
                if conn is None and hasattr(self, '_get_current_conn'):
                    conn = self._get_current_conn()
                connected = bool(
                    conn is not None and self._conn_ui_connected(conn))
            if connected and conn is not None:
                info = conn.config
                db_name = str(getattr(info, 'database', '') or '')
                display_db = db_name or i18n.t('status.no_database')
                self.db_label.setText(
                    i18n.t('status.database_context').format(name=display_db))
                self.db_label.setTone('info' if db_name else 'neutral')
                self.conn_label.setTone('success')
                conn_name = str(getattr(info, 'name', '') or '')
            else:
                display_db = i18n.t('status.no_database')
                self.db_label.setText(
                    i18n.t('status.database_context').format(name=display_db))
                self.db_label.setTone('neutral')
                self.conn_label.setTone('neutral')
                conn_name = i18n.t('status.unconnected')
            tip = i18n.t('tab.query_tooltip').format(
                name=conn_name, database=display_db)
            for i in range(self.tabs.count()):
                widget = self.tabs.widget(i)
                if isinstance(widget, QSplitter) and \
                        widget.widget(0) is not None:
                    self.tabs.setTabToolTip(i, tip)
        except Exception:
            pass

    def _update_cursor_status(self, editor=None):
            if editor is None:
                editor, _ = self._current_widgets()
            else:
                current, _ = self._current_widgets()
                if current is not editor:
                    return
            self.cursor_label.setText(cursor_status_text(editor))

    def _refresh_theme_colors(self):
            """主题切换后重设少量硬编码颜色的状态栏文本。"""
            try:
                self.status_label.setStyleSheet(
                    "QLineEdit { background: transparent; border: none; "
                    "color: %s; }" % theme_color('fg'))
                from .design_system import IconButton, SearchField
                for button in self.findChildren(IconButton):
                    button.refresh_icon()
                for field in self.findChildren(SearchField):
                    field.refresh_icon()
                tree = getattr(self, 'object_tree', None)
                if tree is not None and hasattr(tree, 'refresh_emphasis'):
                    tree.refresh_emphasis()
                from PySide6.QtWidgets import QSplitter
                for i in range(self.tabs.count()):
                    widget = self.tabs.widget(i)
                    if isinstance(widget, QSplitter) and widget.count() >= 2:
                        result = widget.widget(1)
                        if hasattr(result, 'refresh_theme'):
                            result.refresh_theme()
            except Exception:
                pass

    def _toast(self, message):
            """非模态提示（复制/导出成功等），不打断当前操作。"""
            try:
                from .toast import show_toast
                show_toast(self, message)
            except Exception:
                pass

    def _set_status(self, text: str, error: bool = False, tooltip: str = None):
            """设置状态栏文本；**不截断**，全文同时放进 tooltip 方便悬停查看。"""
            text = '' if text is None else str(text)
            self.status_label.setText(text)
            self.status_label.setCursorPosition(0)   # 从头显示，不看到尾巴
            self.status_label.setToolTip(text if tooltip is None else tooltip)
            self.status_label.setStyleSheet(
                "QLineEdit { background: transparent; border: none; color: %s; }"
                % (theme_color('danger_fg') if error else theme_color('fg')))
