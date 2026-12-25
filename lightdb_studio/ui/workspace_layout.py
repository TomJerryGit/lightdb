"""Dock layout guards for the Studio workspace (v4.1.1).

The object browser used to let QLabel text (the refresh status) drive its
minimum width: long status text made the dock grow, made it impossible to
drag back, and made floating/re-docking balloon it.  This controller keeps a
stable docked width, restores it after a float->dock cycle, and remembers it
in ui_layout.json.  It deliberately never persists the floating flag: after a
restart the browser is docked again.
"""
from PySide6.QtCore import QEvent, QObject, QTimer, Qt

TREE_DOCK_DEFAULT_WIDTH = 300
TREE_DOCK_MIN_WIDTH = 260
TREE_DOCK_MAX_WIDTH = 520


class TreeDockLayout(QObject):
    """Keep the Object Browser dock at a user-resizable, stable width."""

    def __init__(self, window, dock):
        super().__init__(window)
        self.window = window
        self.dock = dock
        self.default_width = TREE_DOCK_DEFAULT_WIDTH
        self.min_width = TREE_DOCK_MIN_WIDTH
        self.max_width = TREE_DOCK_MAX_WIDTH
        self._restoring = False
        self._applied = False
        self._last_docked_width = self.default_width
        self._load_state()
        try:
            dock.setMinimumWidth(self.min_width)
        except Exception:
            pass
        dock.installEventFilter(self)
        dock.topLevelChanged.connect(self._on_top_level_changed)
        dock.visibilityChanged.connect(self._on_visibility_changed)

    def _clamp(self, width):
        try:
            value = int(width)
        except Exception:
            return self.default_width
        return max(self.min_width, min(self.max_width, value))

    def _load_state(self):
        try:
            from .layout_store import load_layout_section
            state = load_layout_section('tree_dock')
            if state.get('width') is not None:
                self._last_docked_width = self._clamp(state.get('width'))
        except Exception:
            pass

    def _apply_width(self, width):
        target = self._clamp(width)
        self._restoring = True
        try:
            self.window.resizeDocks(
                [self.dock], [target], Qt.Horizontal)
        except Exception:
            pass
        finally:
            self._restoring = False
        self._last_docked_width = target

    def apply_initial_width(self):
        """Apply the saved/default width once the dock is actually visible.

        Calling resizeDocks before the first show (or while the start page
        hides the browser) is a no-op in Qt, so this is called from show and
        visibility transitions as well.
        """
        if self._applied or self.dock.isFloating() or self.dock.isHidden():
            return
        self._applied = True
        self._apply_width(self._last_docked_width)

    def _on_visibility_changed(self, visible):
        if visible and not self._applied and not self.dock.isFloating():
            QTimer.singleShot(0, self.apply_initial_width)

    def _on_top_level_changed(self, floating):
        if self._restoring:
            return
        if floating:
            # Capture the last docked width before the top-level window can
            # be resized independently.
            if self.dock.width() > 0:
                self._last_docked_width = self._clamp(self.dock.width())
        else:
            # Qt re-computes the dock width from size hints while docking.
            # Restore the pre-float width after its synchronous layout work.
            QTimer.singleShot(0, self._restore_after_redock)

    def _restore_after_redock(self):
        if self.dock.isFloating():
            return
        try:
            if self.window.dockWidgetArea(self.dock) == Qt.NoDockWidgetArea:
                self.window.addDockWidget(
                    Qt.LeftDockWidgetArea, self.dock)
        except Exception:
            pass
        self._apply_width(self._last_docked_width)
        self._applied = True

    def reset_layout(self):
        """Return the browser to the left area at the default width."""
        self._applied = True
        self._last_docked_width = self.default_width
        self._restoring = True
        try:
            if self.dock.isFloating():
                self.dock.setFloating(False)
            self.window.addDockWidget(Qt.LeftDockWidgetArea, self.dock)
        except Exception:
            pass
        finally:
            self._restoring = False
        self.dock.setVisible(True)
        self._apply_width(self.default_width)
        self.save_state()

    def save_state(self):
        try:
            from .layout_store import save_layout_section
            save_layout_section(
                'tree_dock', {'width': int(self._last_docked_width)})
        except Exception:
            pass

    def eventFilter(self, obj, event):
        if (obj is getattr(self, 'dock', None)
                and event.type() == QEvent.Resize):
            if (self._applied and not self._restoring
                    and not self.dock.isFloating()
                    and self.dock.isVisible()):
                width = self.dock.width()
                if width > 0:
                    self._last_docked_width = self._clamp(width)
        return super().eventFilter(obj, event)
