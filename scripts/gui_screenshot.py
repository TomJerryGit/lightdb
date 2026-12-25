"""离屏 GUI 截图 / 高 DPI 回归工具。

示例：
    python scripts/gui_screenshot.py --theme navicat --scale 1.25 \
        --out _analysis_tmp/shot_125.png

脚本在独立 QApplication 中渲染主窗口，使用临时配置目录，不读写真实连接。
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--theme', default='navicat',
                        choices=('dark', 'light', 'navicat',
                                 'highcontrast'))
    parser.add_argument('--scale', type=float, default=1.0)
    parser.add_argument('--width', type=int, default=1440)
    parser.add_argument('--height', type=int, default=900)
    parser.add_argument('--new-query', action='store_true',
                        help='显示一页查询工作区（不连接数据库）')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)

    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    os.environ['QT_SCALE_FACTOR'] = str(args.scale)

    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    with tempfile.TemporaryDirectory(prefix='lightdb_shot_') as tmp:
        tmp_path = Path(tmp)
        os.environ['LIGHTDB_STUDIO_LAYOUT_DIR'] = str(tmp_path / 'layout')
        import lightdb_studio.config as cfg_mod

        cfg_mod.CONFIG_DIR = tmp_path / 'cfg'
        cfg_mod.CONFIG_FILE = tmp_path / 'connections.json'
        cfg_mod.SETTINGS_FILE = tmp_path / 'settings.json'
        from lightdb_studio.ui.theme import apply_theme
        from lightdb_studio.ui.main_window import MainWindow

        cfg = cfg_mod.AppConfig()
        cfg.settings.auto_connect = False
        cfg.settings.theme = args.theme
        apply_theme(app, args.theme)
        window = MainWindow(cfg)
        window.do_startup_restore = lambda: None
        window.ensure_on_screen = lambda: None
        window.resize(args.width, args.height)
        window.show()
        window._ensure_toolbar()
        if args.new_query:
            window._add_new_query_tab(auto_switch=True)
        for _ in range(4):
            app.processEvents()
        pixmap = window.grab()
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        pixmap.save(str(out), 'PNG')
        metrics = {
            'theme': args.theme,
            'scale': args.scale,
            'width': pixmap.width(),
            'height': pixmap.height(),
            'dpr': float(pixmap.devicePixelRatio() or 1.0),
            'out': str(out),
        }
        print(json.dumps(metrics, ensure_ascii=False))
        window.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
