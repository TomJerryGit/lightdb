"""实用工具（Toolbox）回归：纯函数 + 子菜单/对话框。"""
import pytest

from lightdb_studio.ui import toolbox


def test_json_format_and_minify():
    source = '{"b": 2, "a": [1, 2]}'
    formatted = toolbox.format_json(source)
    assert '\n' in formatted and '"a"' in formatted
    assert toolbox.minify_json(source) == '{"b":2,"a":[1,2]}'
    with pytest.raises(Exception):
        toolbox.format_json('{bad}')


def test_base64_url_roundtrip():
    text = 'LightDB 中文'
    assert toolbox.base64_decode(toolbox.base64_encode(text)) == text
    assert toolbox.url_decode(toolbox.url_encode(text)) == text
    assert '%' in toolbox.url_encode('a b')


def test_hash_known_vector():
    assert toolbox.hash_text('abc', 'md5') == (
        '900150983cd24fb0d6963f7d28e17f72')
    assert toolbox.hash_text('abc', 'sha256').startswith('ba7816bf')


def test_timestamp_roundtrip():
    timestamp = toolbox.datetime_to_timestamp('2024-01-02 03:04:05')
    assert toolbox.timestamp_to_datetime(timestamp) == '2024-01-02 03:04:05'


def test_escape_sql_string():
    escaped = toolbox.escape_sql_string("O'Reilly \\\\")
    assert "\\'" in escaped
    assert toolbox.unescape_sql_string(escaped) == "O'Reilly \\\\"


def test_uuid_shape():
    value = toolbox.new_uuid()
    assert len(value) == 36
    assert value.count('-') == 4


def test_toolbox_dialog_has_tabs():
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        QApplication([])
    dialog = toolbox.ToolboxDialog()
    try:
        assert dialog.tabs.count() == 6
        labels = [dialog.tabs.tabText(i)
                  for i in range(dialog.tabs.count())]
        assert labels == ['JSON', 'Base64', 'URL', '哈希', '时间戳', 'SQL 转义']
    finally:
        dialog.close()


def test_utility_submenu_registered(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        QApplication([])
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'settings.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    window = MainWindow(cfg)
    window.do_startup_restore = lambda: None
    try:
        labels = [a.text() for a in window._utils_menu.actions()]
        assert '开发者工具箱...' in labels
        assert '生成 UUID 并复制' in labels
        assert '打开日志目录' in labels
        assert not window._action_audit.duplicate_shortcuts
    finally:
        window.close()
