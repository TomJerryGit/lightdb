"""Query-tab dirty/running markers and close protection (v4.5.0)."""
from PySide6.QtWidgets import QMessageBox, QSplitter

from ..utils.i18n import i18n
from .data_editor import DataEditor


class MainWindowQueryTabsMixin:
    """Small mixin so query-tab state does not grow main_window.py."""

    def _query_splitter_editor(self, widget):
        if isinstance(widget, QSplitter) and widget.count() >= 2:
            editor = widget.widget(0)
            if editor is not None and hasattr(editor, 'document'):
                return editor
        return None

    def _register_query_tab(self, splitter, editor, result=None):
        try:
            editor.document().setModified(False)
            editor.document().modificationChanged.connect(
                lambda _modified, w=splitter:
                self._refresh_query_tab_state(w))
        except Exception:
            pass
        self._refresh_query_tab_state(splitter)

    def _refresh_query_tab_state(self, widget):
        editor = self._query_splitter_editor(widget)
        if editor is None:
            return
        index = self.tabs.indexOf(widget)
        if index < 0:
            return
        try:
            dirty = bool(editor.document().isModified())
        except Exception:
            dirty = False
        running = getattr(self, '_running_query_editor', None) is editor
        marker = ('▶ ' if running else '') + ('● ' if dirty else '')
        self.tabs.setTabText(index, marker + i18n.t('tab.query'))

    def _refresh_all_query_tabs(self):
        for index in range(self.tabs.count()):
            self._refresh_query_tab_state(self.tabs.widget(index))

    def _on_query_busy_changed(self):
        ctx = getattr(self, '_active_ctx', None) or {}
        running = None
        if getattr(self, '_query_busy', False):
            running = ctx.get('editor')
        self._running_query_editor = running
        self._refresh_all_query_tabs()
        try:
            self._update_context_actions()
        except Exception:
            pass

    def _ask_query_close_choice(self, editor, title):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(i18n.t('tab.unsaved_title'))
        box.setText(i18n.t('tab.unsaved_text'))
        save_btn = box.addButton(
            i18n.t('tab.save'), QMessageBox.AcceptRole)
        discard_btn = box.addButton(
            i18n.t('tab.discard'), QMessageBox.DestructiveRole)
        box.addButton(i18n.t('tab.cancel'), QMessageBox.RejectRole)
        box.setDefaultButton(save_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_btn:
            return 'save'
        if clicked is discard_btn:
            return 'discard'
        return 'cancel'

    def _confirm_close_query_tabs(self, indices):
        """Return False to abort the close; may save/discard dirty tabs."""
        for index in sorted(set(indices)):
            if not (0 <= index < self.tabs.count()):
                continue
            widget = self.tabs.widget(index)
            editor = self._query_splitter_editor(widget)
            if editor is None:
                continue
            running = getattr(self, '_running_query_editor', None) is editor
            if running:
                QMessageBox.information(
                    self, i18n.t('tab.running_title'),
                    i18n.t('tab.running_text'))
                return False
            try:
                dirty = bool(editor.document().isModified())
            except Exception:
                dirty = False
            if not dirty:
                continue
            choice = self._ask_query_close_choice(
                editor, self.tabs.tabText(index))
            if choice == 'cancel':
                return False
            if choice == 'save':
                self.tabs.setCurrentIndex(index)
                self._save_sql_file()
                try:
                    if editor.document().isModified():
                        return False
                except Exception:
                    return False
        return True

    def _close_other_tabs(self, keep_index):
        if not (0 <= keep_index < self.tabs.count()):
            return
        indices = [i for i in range(self.tabs.count()) if i != keep_index]
        if not self._confirm_close_query_tabs(indices):
            return
        self._skip_tab_close_guard = True
        try:
            for index in range(self.tabs.count() - 1, -1, -1):
                if index != keep_index:
                    self._close_tab(index)
        finally:
            self._skip_tab_close_guard = False

    def _close_all_tabs(self):
        if not self._confirm_close_query_tabs(
                range(self.tabs.count())):
            return
        self._skip_tab_close_guard = True
        try:
            for index in range(self.tabs.count() - 1, -1, -1):
                self._close_tab(index)
        finally:
            self._skip_tab_close_guard = False
        if self.tabs.count() == 1 and not isinstance(
                self.tabs.widget(0), QSplitter):
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            if widget is not None:
                widget.deleteLater()
        if self.tabs.count() == 0:
            self._add_new_query_tab(True)
            return
        editor, result = self._current_widgets()
        if editor is not None:
            try:
                editor.clear()
                editor.document().setModified(False)
                self._refresh_query_tab_state(self.tabs.widget(0))
            except Exception:
                pass
        if result is not None and hasattr(result, 'show_empty'):
            try:
                result.show_empty()
            except Exception:
                pass
        elif result is not None and hasattr(result, 'show_message'):
            try:
                result.show_message(i18n.t('result.empty'))
            except Exception:
                pass

    def _close_tab(self, idx):
        if self.tabs.count() <= 1:
            return
        if not getattr(self, '_skip_tab_close_guard', False):
            if not self._confirm_close_query_tabs([idx]):
                return
        widget = self.tabs.widget(idx)
        # task-89：先显式释放结果模型（10 万行不再挂在 QTableView 上），
        # 再 removeTab/deleteLater，避免关闭后 RSS 不回落。
        try:
            if isinstance(widget, QSplitter):
                result = widget.widget(1)
                if hasattr(result, 'release'):
                    result.release()
                editor = widget.widget(0)
                if hasattr(editor, 'setParent'):
                    editor.setParent(None)
                    editor.deleteLater()
            elif isinstance(widget, DataEditor):
                pass
        finally:
            self.tabs.removeTab(idx)
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
