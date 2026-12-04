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
        assert dialog.tabs.count() == 11
        labels = [dialog.tabs.tabText(i)
                  for i in range(dialog.tabs.count())]
        assert labels == ['JSON', 'Base64', 'URL', '哈希', '时间戳',
                          'SQL 转义', '密码', '正则', '进制', '端口',
                          'SQL 参数化']
    finally:
        dialog.close()


def test_password_generator_charset_and_length():
    password = toolbox.generate_password(
        24, upper=True, lower=True, digits=True, symbols=True)
    assert len(password) == 24
    assert any(c.isupper() for c in password)
    assert any(c.islower() for c in password)
    assert any(c.isdigit() for c in password)
    assert any(not c.isalnum() for c in password)
    with pytest.raises(ValueError):
        toolbox.generate_password(8, False, False, False, False)


def test_regex_matches_groups_and_flags():
    matches = toolbox.regex_matches(r'(\d+)-(\d+)', 'x 12-34 y 56-78')
    assert matches[0][0] == '12-34'
    assert matches[0][3] == ('12', '34')
    assert len(toolbox.regex_matches('abc', 'ABC', ignore_case=True)) == 1
    with pytest.raises(Exception):
        toolbox.regex_matches('(', 'x')


def test_base_converter():
    assert toolbox.convert_to_bases('255', 10) == {
        '2': '11111111', '8': '377', '10': '255', '16': 'FF'}
    assert toolbox.convert_to_bases('11111111', 2)['10'] == '255'
    with pytest.raises(ValueError):
        toolbox.convert_to_bases('xyz', 10)


def test_port_check_local_listener():
    import socket
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(('127.0.0.1', 0))
    server.listen(1)
    port = server.getsockname()[1]
    try:
        ok, message = toolbox.check_port('127.0.0.1', port, 1.0)
        assert ok is True
        assert '可连接' in message
    finally:
        server.close()


def test_sql_parameterizer_literals_and_python_tuple():
    sql = toolbox.parameterize_sql(
        'SELECT * FROM t WHERE a=? AND b=? AND c=?',
        [toolbox.parse_param_line('1'),
         toolbox.parse_param_line('O\'Reilly'),
         toolbox.parse_param_line('NULL')])
    assert 'a=1' in sql
    assert "b='O\\'Reilly'" in sql
    assert 'c=NULL' in sql
    assert toolbox.python_params([1, 'x', None]) == "(1, 'x', None)"
    with pytest.raises(ValueError):
        toolbox.parameterize_sql('SELECT ?', [])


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
        for expected in ('开发者工具箱...', '生成 UUID 并复制',
                         '打开日志目录', '密码生成...', '正则测试...',
                         '进制转换...', '端口连通性诊断...',
                         'SQL 参数化...'):
            assert expected in labels, labels
        assert not window._action_audit.duplicate_shortcuts
    finally:
        window.close()
