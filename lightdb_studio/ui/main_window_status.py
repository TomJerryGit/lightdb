"""主窗口状态栏 / 通知（从 main_window.py 拆出）。

`_I18nStatusLineEdit` 仍保留运行时兜底翻译；它是后续移除 ui_i18n
桥接层时最后要处理的一小块。
"""
from PySide6.QtWidgets import QLabel, QLineEdit, QStatusBar

from ..utils.i18n import i18n
from ..utils.ui_i18n import translate_text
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


class _I18nStatusLineEdit(QLineEdit):
    """状态栏单行框：所有运行时状态在英文模式下统一走模板翻译。"""

    def setText(self, text):                # noqa: N802 (Qt API)
        try:
            text = translate_text(text)
        except Exception:
            pass
        super().setText(text)


class MainWindowStatusMixin:
    """状态栏文本、光标信息、toast。"""

    def _build_statusbar(self):
            sb = QStatusBar()
            sb.setSizeGripEnabled(False)
            self.setStatusBar(sb)
            # 用只读 QLineEdit 而不是 QLabel：完整错误文本可以在状态栏里
            # 直接选中复制（以前是 `any_error[:80]` 静默截断，后面的诊断信息
            # 用户永远看不到）。用 QLineEdit 仍然保持单行高度与横向滚动。
            self.status_label = _I18nStatusLineEdit(i18n.t('status.ready'))
            self.status_label.setReadOnly(True)
            self.status_label.setFrame(False)
            self.status_label.setStyleSheet(
                "QLineEdit { background: transparent; border: none; color: %s; }"
                % theme_color('fg'))
            sb.addWidget(self.status_label)
            self.cursor_label = QLabel('')
            self.cursor_label.setStyleSheet(
                'color: %s;' % theme_color('fg_dim'))
            sb.addPermanentWidget(self.cursor_label)
            self.conn_label = QLabel(i18n.t('status.disconnected'))
            sb.addPermanentWidget(self.conn_label)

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
                self.cursor_label.setStyleSheet(
                    'color: %s;' % theme_color('fg_dim'))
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
                % ('#f48771' if error else theme_color('fg')))
