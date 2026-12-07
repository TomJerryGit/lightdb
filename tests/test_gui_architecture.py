"""GUI 架构预算护栏测试。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_gui_architecture import (  # noqa: E402
    DELEGATED, MAIN_MAX_LINES, analyze)


def test_current_gui_tree_is_within_budget():
    result = analyze(ROOT)
    assert result['ok'], result['errors']
    assert result['main_lines'] <= MAIN_MAX_LINES


def test_main_window_no_longer_owns_delegated_builders():
    from lightdb_studio.ui.main_window import MainWindow
    assert not (DELEGATED & set(MainWindow.__dict__))
    # Mixin 上仍然可用
    from lightdb_studio.ui.main_window_menu import MainWindowMenuMixin
    from lightdb_studio.ui.main_window_status import MainWindowStatusMixin
    assert '_build_menu' in MainWindowMenuMixin.__dict__
    assert '_build_statusbar' in MainWindowStatusMixin.__dict__
