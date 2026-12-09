"""统一状态组件的轻量契约测试。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

from lightdb_studio.ui.state_views import (  # noqa: E402
    EmptyStateLabel, ErrorStateLabel, LoadingStateLabel,
    set_controls_enabled)


def _app():
    return QApplication.instance() or QApplication([])


def test_state_labels_have_stable_object_names():
    _app()
    empty = EmptyStateLabel('nothing here')
    loading = LoadingStateLabel('loading...')
    error = ErrorStateLabel('boom')
    assert empty.objectName() == 'empty_state'
    assert loading.objectName() == 'loading_state'
    assert error.objectName() == 'error_state'
    assert empty.text() == 'nothing here'
    assert error.styleSheet()
    assert empty.accessibleName()
    assert loading.accessibleName()
    assert error.accessibleName()


def test_set_controls_enabled_is_defensive():
    _app()
    a = QPushButton('a')
    b = QLabel('b')
    set_controls_enabled([a, b, None, object()], False)
    assert a.isEnabled() is False
    assert b.isEnabled() is False
    set_controls_enabled([a, b], True)
    assert a.isEnabled() is True
    assert b.isEnabled() is True
