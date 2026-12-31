# -*- coding: utf-8 -*-
"""v4.6.0 结果区：统一状态（empty/loading/ready/message/error）、结果来源与导出菜单。

offscreen Qt，无需数据库。重点验证：
* 五种状态间切换时 state_label / 过滤条 / 表格 / 虚拟视图 / 错误视图 / 导出控件
  / 加载更多 的可见性与可用性；
* show_loading 会清空旧行与陈旧导出数据；show_result 重新启用导出；
* 导出菜单 actions 仍走 _quick_export / 文件对话框；
* 结果来源标签在结果/错误/消息之间保留，只有 set_context 覆盖或 clear/release 重置；
* retranslate_ui 重译占位/导出/来源，不覆盖已有结果/消息/错误、不清行；
* 过滤无匹配仍使用 empty_label，不占用 state_label。
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

_APP = None


def qapp():
    from PySide6.QtWidgets import QApplication
    global _APP
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    _APP = app
    return _APP


@pytest.fixture(autouse=True)
def _restore_language():
    """语言切换不泄漏到同进程的其它测试。"""
    from lightdb_studio.utils.i18n import i18n
    previous = i18n.lang
    yield
    if i18n.lang != previous:
        i18n.set_lang(previous)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    qapp()
    return tmp_path


@pytest.fixture
def make_result(home):
    """创建 ResultTable 并在用例结束时统一 close()。"""
    from lightdb_studio.ui.result_table import ResultTable
    created = []

    def _factory():
        rt = ResultTable()
        created.append(rt)
        return rt

    yield _factory
    for rt in created:
        try:
            rt.close()
        except Exception:
            pass


def _ready(rt, columns=('id', 'name'), rows=None):
    rt.show_result(list(columns),
                   [[1, 'alice'], [2, 'bob']] if rows is None else rows)
    return rt


# ==================== 1. 状态：empty / loading / ready ====================

def test_initial_state_is_empty_placeholder(make_result):
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()

    assert rt.result_state == 'empty'
    assert rt.state == 'empty'
    # 状态标签：empty 时可见，显示默认占位
    assert rt.state_label.objectName() == 'resultStateLabel'
    assert not rt.state_label.isHidden()
    assert rt.state_label.text() == i18n.t('result.empty')
    assert rt.info_label.text() == i18n.t('result.ready')
    assert rt.state_label.wordWrap() is True
    # 表格/虚拟视图/过滤条/错误视图/空匹配标签全部收起
    assert rt.table.isHidden()
    assert rt.virtual_view.isHidden()
    assert rt.filter_bar.isHidden()
    assert rt.empty_label.isHidden()
    assert rt.error_view.isHidden()
    assert rt.load_more_btn.isHidden()
    # 导出菜单按钮：objectName + 禁用 + 三个 QAction
    assert rt.export_button.objectName() == 'resultExportButton'
    assert rt.export_button is rt.export_btn
    assert not rt.export_button.isEnabled()
    assert set(rt.quick_export_btns) == {'csv', 'json', 'sql'}
    for act in rt.quick_export_btns.values():
        assert hasattr(act, 'trigger'), 'quick_export_btns 应映射到 QAction'
        assert not act.isEnabled()
    # 来源标签在 set_context 之前隐藏
    assert rt.context_label.objectName() == 'resultContextLabel'
    assert rt.context_label.isHidden()


def test_show_loading_clears_rows_and_stale_export_and_reveals_state(make_result):
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()
    rt.set_context('prod', 'orders')
    _ready(rt)
    assert rt.result_state == 'ready'
    assert rt.export_button.isEnabled()
    # 先制造陈旧错误/过滤，再进入 loading
    rt.show_error('stale failure', errno=1064, sqlstate='42000')
    _ready(rt)
    rt.apply_filter('alice')
    assert rt._orig_rows and rt._columns and rt._filter_text

    rt.show_loading()

    assert rt.result_state == 'loading'
    # 旧行 / 虚拟模型 / 导出数据 / 过滤条件全部清掉
    assert rt.table.rowCount() == 0
    assert rt.table.columnCount() == 0
    assert rt.virtual_model.rowCount() == 0
    assert rt._orig_rows == []
    assert rt._columns == []
    assert rt.rows_loaded == 0
    assert rt.filter_edit.text() == ''
    # 状态标签 + 信息栏
    assert not rt.state_label.isHidden()
    assert i18n.t('result.executing') in rt.state_label.text()
    assert i18n.t('result.executing_hint') in rt.state_label.text()
    assert rt.info_label.text() == i18n.t('result.executing')
    # 可见性
    assert rt.table.isHidden()
    assert rt.virtual_view.isHidden()
    assert rt.filter_bar.isHidden()
    assert rt.empty_label.isHidden()
    assert rt.error_view.isHidden()
    # 导出/加载更多禁用
    assert not rt.export_button.isEnabled()
    assert all(not a.isEnabled() for a in rt.quick_export_btns.values())
    assert rt.load_more_btn.isHidden()
    # 结果来源在 loading 期间保留（执行前已 set_context）
    assert not rt.context_label.isHidden()
    assert 'prod' in rt.context_label.text() and 'orders' in rt.context_label.text()

    # 自定义加载文案：作为第一行，仍带 hint 第二行
    rt.show_loading('正在拉取大结果…')
    assert rt.result_state == 'loading'
    first, second = rt.state_label.text().split('\n', 1)
    assert first == '正在拉取大结果…'
    assert second == i18n.t('result.executing_hint')
    assert rt.info_label.text() == '正在拉取大结果…'


def test_show_result_enables_export_and_hides_state_label(make_result):
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()
    rt.set_context('conn-a', 'db-a')
    rt.show_loading()
    rt.show_result(['id', 'name'], [[1, 'alice'], [2, 'bob']],
                   elapsed_ms=1.5)

    assert rt.result_state == 'ready'
    assert rt.state_label.isHidden()
    assert rt.error_view.isHidden()
    assert not rt.table.isHidden()
    assert rt.table.rowCount() == 2
    assert not rt.filter_bar.isHidden()
    assert rt.empty_label.isHidden()  # empty_label 仍隐藏
    assert rt.export_button.isEnabled()
    assert all(a.isEnabled() for a in rt.quick_export_btns.values())
    assert rt.info_label.text() == i18n.t('result.rows').format(n=2)
    assert rt.time_label.text().startswith('1.5')
    assert 'conn-a' in rt.context_label.text()
    assert rt.load_more_btn.isHidden()

    # 从 message/error 回到 ready：陈旧状态全部收起
    rt.show_message('影响 1 行')
    _ready(rt, ('id',), [[7]])
    assert rt.result_state == 'ready'
    assert rt.state_label.isHidden()
    assert rt.error_view.isHidden()
    assert not rt.table.isHidden()
    assert rt.export_button.isEnabled()

    # 0 行但带列：ready，仍允许导出
    rt.show_result(['id', 'name'], [], elapsed_ms=0.5)
    assert rt.result_state == 'ready'
    assert rt.state_label.isHidden()
    assert rt.table.rowCount() == 0
    assert rt.export_button.isEnabled()
    # 没有列（非结果集）时即使 ready 也不启用导出
    rt.show_result([], [])
    assert rt.result_state == 'ready'
    assert not rt.export_button.isEnabled()


# ==================== 2. 状态：message / error ====================

def test_show_message_hides_stale_error_keeps_table_visible_disables_export(
        make_result):
    rt = make_result()
    rt.set_context('conn-m', 'db-m')
    _ready(rt)
    rt.show_error('stale error', errno=1146, sqlstate='42S02')
    assert rt.result_state == 'error'
    assert not rt.error_view.isHidden()

    rt.show_message('影响 1 行')

    assert rt.result_state == 'message'
    assert rt.error_view.isHidden(), '陈旧错误视图没有收起'
    assert not rt.table.isHidden(), 'message 状态下表格应保持可见（旧测试约束）'
    assert rt.table.rowCount() == 0
    assert rt.virtual_view.isHidden()
    assert not rt.state_label.isHidden()
    assert rt.state_label.text() == '影响 1 行'
    assert '影响 1 行' in rt.info_label.text()
    assert rt.filter_bar.isHidden()
    assert rt.empty_label.isHidden()
    assert rt.load_more_btn.isHidden()
    assert not rt.export_button.isEnabled()
    assert all(not a.isEnabled() for a in rt.quick_export_btns.values())
    assert rt._orig_rows == [] and rt._columns == []
    # 消息状态仍保留结果来源
    assert 'conn-m' in rt.context_label.text()


def test_show_error_shows_error_view_and_hides_state_label_and_filter(
        make_result):
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    rt = make_result()
    rt.set_context('conn-e', 'db-e')
    _ready(rt)
    assert not rt.filter_bar.isHidden()
    assert rt.export_button.isEnabled()

    rt.show_error('错误码  : 1064\nYou have an error at line 3 near FORM',
                  errno=1064, sqlstate='42000', sql='SELECT * FORM t')

    assert rt.result_state == 'error'
    assert rt.state_label.isHidden()
    assert not rt.error_view.isHidden()
    assert rt.error_text.toPlainText().startswith('错误码: 1064')
    assert '第 3 行' in rt.error_label.text()
    assert rt.info_label.text().startswith('错误')
    assert rt.filter_bar.isHidden()
    assert rt.empty_label.isHidden()
    assert rt.table.isHidden()
    assert rt.virtual_view.isHidden()
    assert rt.load_more_btn.isHidden()
    assert not rt.export_button.isEnabled()
    assert all(not a.isEnabled() for a in rt.quick_export_btns.values())
    assert rt._orig_rows == [] and rt._columns == []
    assert rt.context_label.text() == i18n.t('result.context').format(
        conn='conn-e', db='db-e')

    # 错误文本仍可选中复制、分类逻辑未回归
    assert rt.error_display_is_selectable()
    assert rt.copy_error() == rt.error_display_text()
    assert rt.error_category_key == 'query'


# ==================== 3. 导出菜单 ====================

def test_export_menu_actions_call_quick_export(make_result, monkeypatch):
    rt = make_result()
    _ready(rt)
    calls = []
    monkeypatch.setattr(rt, '_quick_export',
                        lambda fmt: calls.append(fmt) or '')
    for fmt in ('csv', 'json', 'sql'):
        assert rt.quick_export_btns[fmt].isEnabled()
        rt.quick_export_btns[fmt].trigger()
    assert calls == ['csv', 'json', 'sql']
    # 菜单就是导出按钮的下拉菜单，且包含这三个 action
    assert rt.export_button.menu() is rt.export_menu
    assert [a.data() for a in rt.export_menu.actions()] == ['csv', 'json', 'sql']


def test_export_button_file_dialog_exports_all_current_results(
        make_result, home, tmp_path, monkeypatch):
    from lightdb_studio.ui import result_table as result_table_mod
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()
    _ready(rt, ('id', 'name'), [[1, 'a'], [2, 'b']])

    class _FakeFileDialog:
        calls = []
        target = ''

        @staticmethod
        def getSaveFileName(parent, title, default, filters):
            _FakeFileDialog.calls.append((title, default, filters))
            return _FakeFileDialog.target, filters

    monkeypatch.setattr(result_table_mod, 'QFileDialog', _FakeFileDialog)
    markers = {'csv': 'id,name', 'json': '"name"', 'sql': 'INSERT INTO'}
    for fmt in ('csv', 'json', 'sql'):
        target = tmp_path / f'all.{fmt}'
        _FakeFileDialog.target = str(target)
        rt.quick_export_btns[fmt].trigger()
        assert target.exists() and target.stat().st_size > 0, fmt
        text = target.read_text(encoding='utf-8')
        assert markers[fmt] in text, (fmt, text[:120])
        assert rt.info_label.text() == i18n.t('result.exported').format(
            fmt=fmt.upper(), path=str(target))
    assert len(_FakeFileDialog.calls) == 3
    assert 'CSV' in _FakeFileDialog.calls[0][0]
    assert 'JSON' in _FakeFileDialog.calls[1][0]
    assert 'SQL' in _FakeFileDialog.calls[2][0]
    # JSON 内容确实是全部两行
    assert json.loads((tmp_path / 'all.json').read_text('utf-8'))[1]['name'] == 'b'
    # 导出没有改变表格/状态
    assert rt.result_state == 'ready'
    assert rt.table.rowCount() == 2


def test_export_controls_disabled_outside_ready(make_result, monkeypatch):
    rt = make_result()
    calls = []
    monkeypatch.setattr(rt, '_quick_export',
                        lambda fmt: calls.append(fmt) or '')
    # 触发禁用的 QAction 不应进入导出路径
    for act in rt.quick_export_btns.values():
        act.trigger()
    assert calls == []

    rt.show_loading()
    for act in rt.quick_export_btns.values():
        assert not act.isEnabled()
        act.trigger()
    assert calls == []

    rt.show_message('影响 0 行')
    assert not rt.export_button.isEnabled()
    for act in rt.quick_export_btns.values():
        assert not act.isEnabled()
        act.trigger()
    assert calls == []

    rt.show_error('boom', errno=1064, sqlstate='42000')
    assert not rt.export_button.isEnabled()
    for act in rt.quick_export_btns.values():
        assert not act.isEnabled()
        act.trigger()
    assert calls == []

    _ready(rt)
    assert rt.export_button.isEnabled()
    rt.quick_export_btns['csv'].trigger()
    assert calls == ['csv']


# ==================== 4. 结果来源（执行时上下文） ====================

def test_context_label_set_preserved_and_overwritten_by_set_context(
        make_result):
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    rt = make_result()
    assert rt.context_label.isHidden()

    rt.set_context('prod-conn', 'shop')
    expected = i18n.t('result.context').format(conn='prod-conn', db='shop')
    assert not rt.context_label.isHidden()
    assert rt.context_label.text() == expected
    assert rt.context_label.toolTip() == i18n.t('result.context_tip')
    assert rt.context_label.accessibleName() == expected
    assert rt.context_label.accessibleDescription() == i18n.t('result.context_tip')

    # 跨结果/错误/消息一直保留（应用切连接不会改写，因为这里没有 set_context）
    _ready(rt)
    assert rt.context_label.text() == expected
    rt.apply_filter('alice')
    assert rt.context_label.text() == expected
    rt.show_error('boom', errno=1064, sqlstate='42000')
    assert rt.context_label.text() == expected
    assert not rt.context_label.isHidden()
    rt.show_message('影响 1 行')
    assert rt.context_label.text() == expected
    assert not rt.context_label.isHidden()
    rt.show_loading()
    assert rt.context_label.text() == expected

    # 只有新的 set_context 才改写（同一条查询的新执行）
    rt.set_context('staging-conn', 'analytics')
    expected2 = i18n.t('result.context').format(
        conn='staging-conn', db='analytics')
    assert rt.context_label.text() == expected2
    _ready(rt)
    assert rt.context_label.text() == expected2

    # 数据库为空 → 使用 result.context_no_db 兜底
    rt.set_context('prod-conn', '')
    assert rt.context_label.text() == i18n.t('result.context').format(
        conn='prod-conn', db=i18n.t('result.context_no_db'))
    assert '未选择库' in rt.context_label.text()

    # 另一个结果区设置自己的上下文，不影响本结果区
    other = make_result()
    other.set_context('other-conn', 'other-db')
    assert rt.context_label.text() == i18n.t('result.context').format(
        conn='prod-conn', db=i18n.t('result.context_no_db'))
    assert 'other-conn' in other.context_label.text()


def test_clear_and_release_reset_context_export_and_data(make_result):
    from lightdb_studio.ui.result_table import VIRTUAL_THRESHOLD
    rt = make_result()
    rt.set_context('conn-c', 'db-c')
    _ready(rt)
    rt.clear()

    assert rt.result_state == 'empty'
    assert not rt.state_label.isHidden()
    assert rt.context_label.isHidden()
    assert rt.context_label.text() == ''
    assert rt.context_label.toolTip() == ''
    assert not rt.export_button.isEnabled()
    assert rt.table.rowCount() == 0 and rt.table.isHidden()
    assert rt.filter_bar.isHidden()
    assert rt.error_view.isHidden()
    assert rt._orig_rows == [] and rt._columns == []
    assert rt.load_more_btn.isHidden()

    # release 路径：大结果（虚拟模型）也被清空，来源隐藏，导出禁用
    rt.set_context('conn-v', 'db-v')
    rows = [[i, f'row-{i}'] for i in range(VIRTUAL_THRESHOLD + 5)]
    rt.show_result(['id', 'name'], rows)
    assert rt.is_virtual() and rt.result_state == 'ready'
    assert rt.export_button.isEnabled()
    assert rt.virtual_model.rowCount() == len(rows)
    rt.release()

    assert rt.result_state == 'empty'
    assert rt.rows_loaded == 0
    assert rt._orig_rows == []
    assert rt.virtual_model.rowCount() == 0
    assert rt.virtual_view.isHidden()
    assert rt.table.rowCount() == 0
    assert rt.context_label.isHidden()
    assert rt.context_label.text() == ''
    assert not rt.export_button.isEnabled()
    assert not rt.state_label.isHidden()
    assert rt._all_columns == []
    assert rt._hidden_columns == set()


def test_virtual_result_state_and_loading_message_transitions(make_result):
    from lightdb_studio.ui.result_table import VIRTUAL_THRESHOLD
    rt = make_result()
    rows = [[i, f'row-{i}'] for i in range(VIRTUAL_THRESHOLD + 5)]
    rt.show_result(['id', 'name'], rows)

    assert rt.result_state == 'ready'
    assert rt.is_virtual()
    assert rt.state_label.isHidden()
    assert rt.table.isHidden()
    assert not rt.virtual_view.isHidden()
    assert not rt.filter_bar.isHidden()
    assert rt.export_button.isEnabled()

    rt.show_loading()
    assert rt.result_state == 'loading'
    assert rt.virtual_model.rowCount() == 0
    assert rt.virtual_view.isHidden()
    assert rt.table.isHidden()
    assert rt._orig_rows == [] and rt._columns == []
    assert not rt.state_label.isHidden()
    assert not rt.export_button.isEnabled()

    # 从 loading 到 message：虚拟视图收起、表格可见但为空
    rt.show_message('影响 5 行')
    assert rt.result_state == 'message'
    assert rt.virtual_view.isHidden()
    assert not rt.table.isHidden()
    assert rt.table.rowCount() == 0
    assert not rt.state_label.isHidden()
    assert not rt.export_button.isEnabled()


# ==================== 5. retranslate_ui（语言热切换） ====================

def test_retranslate_ui_empty_and_loading_states(make_result):
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()
    rt.set_context('conn-r', 'db-r')

    i18n.set_lang('en_US')
    rt.retranslate_ui()
    assert rt.result_state == 'empty'
    assert rt.state_label.text() == i18n.t('result.empty') == \
        'Query results will appear here'
    assert rt.info_label.text() == i18n.t('result.ready')
    assert rt.context_label.text() == 'Result context: conn-r / db-r'
    assert rt.context_label.toolTip() == i18n.t('result.context_tip')
    assert rt.quick_export_btns['csv'].text() == i18n.t('result.export_csv')
    assert rt.quick_export_btns['json'].text() == i18n.t('result.export_json')
    assert rt.quick_export_btns['sql'].text() == i18n.t('result.export_sql')
    assert rt.quick_export_btns['csv'].toolTip() == \
        i18n.t('result.export_tip').format(fmt='CSV')
    assert rt.export_button.text() == i18n.t('result.export')
    assert rt.export_button.toolTip() == i18n.t('result.export_menu_tip')

    # loading：占位两行都切换语言，info_label 同步
    rt.show_loading()
    assert i18n.t('result.executing') in rt.state_label.text()
    i18n.set_lang('zh_CN')
    rt.retranslate_ui()
    assert rt.result_state == 'loading'
    assert rt.state_label.text() == (
        i18n.t('result.executing') + '\n' + i18n.t('result.executing_hint'))
    assert rt.info_label.text() == i18n.t('result.executing')
    assert rt.quick_export_btns['csv'].text() == i18n.t('result.export_csv')
    assert rt.export_button.text() == i18n.t('result.export')
    assert rt.context_label.text() == i18n.t('result.context').format(
        conn='conn-r', db='db-r')

    # 自定义 empty 占位不重译，但来源/导出仍更新
    rt.show_empty('自定义占位')
    i18n.set_lang('en_US')
    rt.retranslate_ui()
    assert rt.state_label.text() == '自定义占位'
    assert rt.info_label.text() == i18n.t('result.ready')
    assert rt.context_label.text() == 'Result context: conn-r / db-r'


def test_retranslate_ui_ready_keeps_rows_and_current_info(make_result):
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()
    rt.set_context('conn-x', 'db-x')
    _ready(rt, ('id', 'name'), [[1, 'alice'], [2, 'bob'], [3, 'carol']])
    rt.sort_by(1)
    rt.apply_filter('a')
    i18n.set_lang('zh_CN')
    info_before = rt.info_label.text()
    state_before = rt.state_label.text()
    rows_before = [[rt.table.item(r, c).text() for c in range(2)]
                   for r in range(3)]

    i18n.set_lang('en_US')
    rt.retranslate_ui()

    assert rt.result_state == 'ready'
    # 行数据/过滤/排序全保留
    assert rt.table.rowCount() == 3
    rows_after = [[rt.table.item(r, c).text() for c in range(2)]
                  for r in range(3)]
    assert rows_after == rows_before
    assert 'alice' in rt._orig_rows[0]
    assert rt.filter_edit.text() == 'a'
    assert rt._filter_text == 'a'
    # 当前结果信息不被覆盖，状态标签仍隐藏
    assert rt.info_label.text() == info_before
    assert rt.state_label.isHidden()
    assert rt.state_label.text() == state_before
    assert rt.export_button.isEnabled()
    # 来源与导出控件随语言更新
    assert rt.context_label.text() == 'Result context: conn-x / db-x'
    assert rt.context_label.toolTip() == i18n.t('result.context_tip')
    assert rt.export_button.text() == i18n.t('result.export')
    assert rt.quick_export_btns['csv'].text() == i18n.t('result.export_csv')
    assert rt.quick_export_btns['sql'].text() == i18n.t('result.export_sql')
    assert rt.visible_row_count() == 2


def test_retranslate_ui_does_not_overwrite_message_or_error(make_result):
    from lightdb_studio.utils.i18n import i18n
    rt = make_result()
    rt.set_context('conn-m', 'db-m')
    rt.show_message('影响 1 行')
    msg_info = rt.info_label.text()
    assert rt.state_label.text() == '影响 1 行'

    i18n.set_lang('en_US')
    rt.retranslate_ui()
    # message 正文与 info 文案保持原样，来源/导出更新
    assert rt.result_state == 'message'
    assert rt.state_label.text() == '影响 1 行'
    assert rt.info_label.text() == msg_info
    assert not rt.state_label.isHidden()
    assert not rt.table.isHidden()
    assert rt.context_label.text() == 'Result context: conn-m / db-m'
    assert rt.quick_export_btns['csv'].text() == i18n.t('result.export_csv')
    assert not rt.export_button.isEnabled()

    rt.show_error('未知的表 no_such_table', errno=1146, sqlstate='42S02',
                  sql='SELECT * FROM no_such_table')
    err_text = rt.error_display_text()
    err_info = rt.info_label.text()
    i18n.set_lang('zh_CN')
    rt.retranslate_ui()
    # error 状态：错误视图正文/info 不被覆盖，状态标签仍隐藏
    assert rt.result_state == 'error'
    assert rt.error_display_text() == err_text
    assert rt.info_label.text() == err_info
    assert rt.info_label.toolTip() == err_text
    assert rt.state_label.isHidden()
    assert not rt.error_view.isHidden()
    assert rt.context_label.text() == i18n.t('result.context').format(
        conn='conn-m', db='db-m')
    assert rt.quick_export_btns['json'].text() == i18n.t('result.export_json')


def test_refresh_theme_preserves_state_rows_and_text(make_result):
    """主题热切换钩子：刷新内联主题色但不改状态/行/文案。"""
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    rt = make_result()
    rt.set_context('conn-t', 'db-t')
    _ready(rt)
    info = rt.info_label.text()
    ctx = rt.context_label.text()

    rt.refresh_theme()
    assert rt.result_state == 'ready'
    assert rt.table.rowCount() == 2
    assert rt.info_label.text() == info
    assert rt.context_label.text() == ctx
    assert rt.export_button.isEnabled()
    assert rt.state_label.isHidden()

    rt.show_loading()
    loading_text = rt.state_label.text()
    rt.refresh_theme()
    assert rt.result_state == 'loading'
    assert rt.state_label.text() == loading_text
    assert rt.info_label.text() == i18n.t('result.executing')
    assert rt.table.isHidden() and not rt.state_label.isHidden()


# ==================== 6. 过滤无匹配仍使用 empty_label ====================

def test_filter_no_match_still_uses_empty_label_not_state_label(make_result):
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    rt = make_result()
    _ready(rt, ('id', 'name'), [[1, 'alice'], [2, 'bob'], [3, 'carol']])

    visible = rt.apply_filter('no-such-token-xyz')
    assert visible == 0
    assert rt.result_state == 'ready'
    assert not rt.empty_label.isHidden(), '过滤无匹配应显示 empty_label'
    assert '无匹配' in rt.empty_label.text()
    assert rt.table.isHidden(), '无匹配时表格应隐藏'
    assert rt.state_label.isHidden(), '过滤无匹配不应占用 state_label'
    assert rt.export_button.isEnabled(), '过滤不改变 ready 导出能力'

    rt.clear_filter()
    assert rt.empty_label.isHidden()
    assert not rt.table.isHidden()
    assert rt.state_label.isHidden()
    assert rt.result_state == 'ready'
    assert rt.visible_row_count() == 3

    # 状态切换后 empty_label 不残留；回到 ready 时过滤条恢复
    rt.apply_filter('alice')
    assert rt.visible_row_count() == 1
    rt.show_loading()
    assert rt.empty_label.isHidden()
    assert rt.filter_bar.isHidden()
    rt.show_result(['id', 'name'], [[1, 'alice'], [2, 'bob']])
    assert rt.result_state == 'ready'
    assert rt.empty_label.isHidden()
    assert not rt.filter_bar.isHidden()
    assert rt.filter_edit.text() == ''
