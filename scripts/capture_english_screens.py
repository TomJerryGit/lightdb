"""英文界面 PNG 截图基线（人工验收/视觉回归素材）。

用法：
    python scripts/capture_english_screens.py
    python scripts/capture_english_screens.py --out docs/screenshots/english

运行在 offscreen 平台，不需要可见桌面；输出关键界面的 PNG。
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
if sys.platform == 'win32':
    os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402

from lightdb_studio.config import Settings  # noqa: E402
from lightdb_studio.utils.i18n import i18n  # noqa: E402
from lightdb_studio.utils.ui_i18n import (  # noqa: E402
    install_dynamic_translator, install_ui_translator)


def _shot(app, name, widget, out_dir: Path):
    widget.show()
    app.processEvents()
    app.processEvents()
    path = out_dir / f'{name}.png'
    pix = widget.grab()
    if not pix.save(str(path)):
        raise RuntimeError(f'failed to save {path}')
    widget.close()
    return path


def _dialogs():
    from lightdb_studio.ui.ai_sql_dialog import AISQLDialog
    from lightdb_studio.ui.audit_viewer import AuditViewer
    from lightdb_studio.ui.chart_view import ChartDialog
    from lightdb_studio.ui.connection_dialog import ConnectionDialog
    from lightdb_studio.ui.health_dashboard import HealthDashboard
    from lightdb_studio.ui.query_builder import QueryBuilderDialog
    from lightdb_studio.ui.settings_dialog import SettingsDialog
    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog
    from lightdb_studio.ui.table_designer import TableDesigner
    from lightdb_studio.ui.toolbox import ToolboxDialog

    columns = [
        {'name': 'id', 'type': 'INT', 'key': 'PRI', 'null': 'NO'},
        {'name': 'name', 'type': 'VARCHAR', 'key': '', 'null': 'YES'},
    ]
    return [
        ('connection', ConnectionDialog()),
        ('table_designer', TableDesigner(None)),
        ('settings', SettingsDialog(Settings())),
        ('snapshot', SnapshotDialog(None)),
        ('ai_sql', AISQLDialog()),
        ('toolbox', ToolboxDialog()),
        ('query_builder', QueryBuilderDialog(None, 'users', columns)),
        ('chart', ChartDialog(['id', 'name'], [[1, 'a']])),
        ('audit', AuditViewer(lambda: None)),
        ('health', HealthDashboard(lambda: None)),
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(
        ROOT / 'docs' / 'screenshots' / 'english'))
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])
    if sys.platform == 'win32':
        for font in ('segoeui.ttf', 'msyh.ttc', 'arial.ttf'):
            path = Path(r'C:\Windows\Fonts') / font
            if path.exists():
                QFontDatabase.addApplicationFont(str(path))
    app.setFont(QFont('Segoe UI', 10))
    install_ui_translator(app)
    install_dynamic_translator(app)
    i18n.set_lang('en_US')

    made = []
    dialogs = _dialogs()
    try:
        for name, dialog in dialogs:
            made.append(_shot(app, name, dialog, out_dir))
    finally:
        for _name, dialog in dialogs:
            try:
                dialog.close()
                dialog.deleteLater()
            except Exception:
                pass

    # 主窗口：临时配置目录，避免读写真实用户配置
    try:
        import lightdb_studio.config as cfg_mod
        from lightdb_studio.ui.main_window import MainWindow
        tmp = Path(tempfile.mkdtemp(prefix='lightdb-shot-'))
        cfg_mod.CONFIG_DIR = tmp
        cfg_mod.CONFIG_FILE = tmp / 'connections.json'
        cfg_mod.SETTINGS_FILE = tmp / 'settings.json'
        cfg = cfg_mod.AppConfig()
        cfg.settings.auto_connect = False
        cfg.settings.language = 'en_US'
        win = MainWindow(cfg)
        win.do_startup_restore = lambda: None
        win.resize(1494, 822)
        made.append(_shot(app, 'main_window', win, out_dir))
        win.close()
    except Exception as exc:  # noqa: BLE001
        print(f'[screenshot] main window skipped: {exc}')

    i18n.set_lang('zh_CN')
    for path in made:
        print(path)
    print(f'[screenshot] {len(made)} files -> {out_dir}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
