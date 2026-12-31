"""v4.6.0 结果区状态机、结果来源与导出菜单（ResultTable 的 mixin）。

统一结果区的五种状态：empty / loading / ready / message / error。
所有状态切换都经由 `_set_result_state()` 集中控制以下控件的可见性/可用性：

* `state_label`（objectName ``resultStateLabel``）：empty/loading/message 显示；
* `filter_bar`：仅 ready 且有行时显示；
* `table` / `virtual_view`：ready 时按结果规模二选一；message 时表格保持可见
  （内容为空）；error 时均隐藏；
* `error_view`：仅 error 状态显示；
* 导出菜单按钮（objectName ``resultExportButton``）及其 actions：仅 ready 且
  有列时启用；
* `load_more_btn`：仅 ready 状态由 `show_load_more()` 控制。

`empty_label` 仍然只用于“过滤后无匹配行”（ready 状态内的过滤结果），不用于
占位/加载/消息。`show_message()` 保持旧测试所依赖的行为：表格可见、过滤条
隐藏、陈旧错误视图收起。
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QMenu, QToolButton

from .theme import theme_color
from .result_table_model import classify_error, parse_error_fields
from ..utils.i18n import i18n

RESULT_STATES = ('empty', 'loading', 'ready', 'message', 'error')

# (导出格式, i18n key)；`quick_export_btns` 保持 {fmt: QAction} 兼容旧调用方。
_EXPORT_ACTIONS = (
    ('csv', 'result.export_csv'),
    ('json', 'result.export_json'),
    ('sql', 'result.export_sql'),
)


class ResultStateMixin:
    """结果区状态/来源/导出 UI 的公共实现（由 ResultTable 混入）。"""

    # ==================== 初始化与 UI 构建 ====================

    def _init_result_state(self):
        """在 ResultTable._build_ui() 之前调用：只初始化字段，不碰控件。"""
        self.result_state = 'empty'
        self._result_context = {}
        # empty 占位文本：key 非空表示默认文案（可随语言重译），否则是自定义文本
        self._empty_state_key = 'result.empty'
        self._empty_state_custom = ''
        # 空态主文案在居中的 state_label；信息栏保留简洁的“就绪”，避免重复。
        self._empty_info_key = 'result.ready'
        self._empty_info_custom = ''
        # loading 文本
        self._loading_primary_key = 'result.executing'
        self._loading_primary_custom = ''
        self._raw_error_text = getattr(self, '_raw_error_text', '')
        self.error_line = None

    @property
    def state(self):
        """`result_state` 的只读别名（兼容按 `state` 读取的调用方）。"""
        return self.result_state

    def _build_context_label(self, info_layout):
        """信息栏最左侧的结果来源标签；未 set_context 前隐藏。"""
        self.context_label = QLabel("")
        self.context_label.setObjectName('resultContextLabel')
        # 颜色/字号/间距由主题 QSS（QLabel#resultContextLabel）提供，
        # 避免内联样式盖住主题切换。
        self.context_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.context_label.setVisible(False)
        info_layout.addWidget(self.context_label)

    def _build_export_controls(self, info_layout):
        """单个紧凑导出菜单按钮（CSV / JSON / SQL 导出全部当前结果）。"""
        self.export_menu = QMenu(self)
        self.export_menu.setObjectName('resultExportMenu')
        self.quick_export_btns = {}
        for fmt, key in _EXPORT_ACTIONS:
            act = QAction(i18n.t(key), self)
            act.setObjectName('resultExportAction_%s' % fmt)
            act.setData(fmt)
            act.setToolTip(
                i18n.t('result.export_tip').format(fmt=fmt.upper()))
            # 在触发时查找 self._quick_export：测试可 monkeypatch 实例方法。
            act.triggered.connect(
                lambda _checked=False, f=fmt: self._quick_export(f))
            self.export_menu.addAction(act)
            self.quick_export_btns[fmt] = act

        self.export_button = QToolButton()
        self.export_button.setObjectName('resultExportButton')
        self.export_button.setMenu(self.export_menu)
        self.export_button.setPopupMode(QToolButton.InstantPopup)
        self.export_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.export_button.setAutoRaise(True)
        self.export_button.setCursor(Qt.PointingHandCursor)
        # 常态/悬停/禁用配色由主题 QSS（QToolButton#resultExportButton）提供。
        # 兼容别名：`export_btn` 与 `export_button` 指向同一个按钮。
        self.export_btn = self.export_button
        info_layout.addWidget(self.export_button)
        self._retranslate_export()
        self._update_export_enabled()

    def _build_state_label(self, layout):
        """内容区状态/占位标签（放在表格之前、过滤条之后）。"""
        self.state_label = QLabel("")
        self.state_label.setObjectName('resultStateLabel')
        self.state_label.setWordWrap(True)
        self.state_label.setAlignment(Qt.AlignCenter)
        self.state_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.state_label.setVisible(False)
        layout.addWidget(self.state_label)

    # ==================== 状态与可见性 ====================

    def _set_result_state(self, state, *, show_table=False, show_virtual=False,
                          show_state_label=None, show_filter=False,
                          show_error=False, show_load_more=None):
        """唯一的状态切换出口：先落状态，再同步所有控件的可见性/可用性。"""
        if state not in RESULT_STATES:
            raise ValueError('unknown result state: %r' % (state,))
        self.result_state = state
        if show_state_label is None:
            show_state_label = state in ('empty', 'loading', 'message')
        self.state_label.setVisible(bool(show_state_label))
        self.error_view.setVisible(bool(show_error))
        self.table.setVisible(bool(show_table))
        self.virtual_view.setVisible(bool(show_virtual))
        if not show_filter:
            # empty_label 只服务于“过滤无匹配”，任何非 ready 状态都收起
            self.empty_label.setVisible(False)
        self.filter_bar.setVisible(bool(show_filter))
        if show_load_more is None:
            if state != 'ready':
                self.load_more_btn.setVisible(False)
        else:
            self.load_more_btn.setVisible(bool(show_load_more))
        self._style_info_label()
        self._update_export_enabled()

    def _style_info_label(self):
        if self.result_state == 'error':
            color = theme_color('danger_fg', '#f48771')
        elif self.result_state == 'loading':
            color = theme_color('accent', '#1677ff')
        else:
            color = theme_color('fg_dim', '#969696')
        self.info_label.setStyleSheet("color: %s;" % color)

    def _update_export_enabled(self):
        """导出按钮/menu/actions 只在 ready 且有列时启用。"""
        enabled = (self.result_state == 'ready'
                   and bool(getattr(self, '_columns', [])))
        btn = getattr(self, 'export_button', None)
        if btn is not None:
            btn.setEnabled(bool(enabled))
        menu = getattr(self, 'export_menu', None)
        if menu is not None:
            menu.setEnabled(bool(enabled))
        for act in getattr(self, 'quick_export_btns', {}).values():
            act.setEnabled(bool(enabled))

    def _set_state_label(self, text, mode='empty'):
        """按模式设置状态标签的文本/对齐/强调色（可见性仍由状态决定）。

        空态的基础颜色/字号/内边距由主题 QSS（QLabel#resultStateLabel）提供；
        loading/message 只在内联样式里覆盖强调色，其余属性仍走主题 QSS。
        """
        if mode == 'empty':
            align = Qt.AlignCenter
            style = ""
        elif mode == 'loading':
            align = Qt.AlignLeft | Qt.AlignVCenter
            style = "color: %s;" % theme_color('accent', '#1677ff')
        else:                                   # message
            align = Qt.AlignLeft | Qt.AlignVCenter
            style = "color: %s;" % theme_color('fg', '#d4d4d4')
        self.state_label.setAlignment(align)
        self.state_label.setStyleSheet(style)
        self.state_label.setText('' if text is None else str(text))

    def _reset_result_data(self):
        """清空当前结果内容（表格/虚拟模型/原始行/导出数据），但保留列可见性偏好。"""
        self._virtual_active = False
        try:
            self.virtual_view.setVisible(False)
        except Exception:
            pass
        try:
            self.virtual_model.set_data([], [])
        except Exception:
            pass
        try:
            self.table.setSortingEnabled(False)
            self.table.clear()
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
        except Exception:
            pass
        self._orig_rows = []
        self._columns = []
        self._result_row_count = 0
        self.rows_loaded = 0
        self._truncated = False
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        # 值筛选绑定的是旧结果集里的取值，换结果后不能残留
        self._value_filters = {}
        self.empty_label.setVisible(False)
        self.load_more_btn.setVisible(False)
        self.load_more_btn.setEnabled(True)
        self.load_more_btn.setText(i18n.t('result.load_more'))

    def _apply_ready_state(self):
        """show_result / _show_virtual_result 末尾调用：进入 ready 状态。"""
        self.info_label.setToolTip("")
        self._raw_error_text = ''
        self.error_line = None
        self._set_result_state(
            'ready',
            show_table=not self._virtual_active,
            show_virtual=self._virtual_active,
            show_filter=bool(self.rows_loaded > 0),
            show_state_label=False,
            show_error=False)

    # ==================== 占位 / 加载 / 消息 / 错误 / 清空 ====================

    def show_empty(self, message=None):
        """初始占位状态：显示 result.empty（或自定义 message）。"""
        text = i18n.t('result.empty') if message is None else str(message)
        default = (message is None or text == ''
                   or text == i18n.t('result.empty'))
        if default:
            text = i18n.t('result.empty')
            self._empty_state_key = 'result.empty'
            self._empty_state_custom = ''
            self._empty_info_key = 'result.ready'
            self._empty_info_custom = ''
        else:
            self._empty_state_key = None
            self._empty_state_custom = text
            self._empty_info_key = 'result.ready'
            self._empty_info_custom = ''
        self._reset_result_data()
        self._hide_filter(True)
        self._set_state_label(text, 'empty')
        self.info_label.setText(i18n.t('result.ready'))
        self.info_label.setToolTip("")
        self.time_label.setText("")
        self._raw_error_text = ''
        self.error_line = None
        self._set_result_state('empty')

    def show_loading(self, message=None):
        """执行查询中：清空旧结果与导出数据，展示加载占位（不用于加载更多）。"""
        primary = i18n.t('result.executing') if message is None else str(message)
        default = (message is None or primary == ''
                   or primary == i18n.t('result.executing'))
        if default:
            primary = i18n.t('result.executing')
            self._loading_primary_key = 'result.executing'
            self._loading_primary_custom = ''
        else:
            self._loading_primary_key = None
            self._loading_primary_custom = primary
        self._reset_result_data()
        self._hide_filter(True)
        self._set_state_label(
            primary + '\n' + i18n.t('result.executing_hint'), 'loading')
        self.info_label.setText(primary)
        self.info_label.setToolTip("")
        self.time_label.setText("")
        self._raw_error_text = ''
        self.error_line = None
        self._set_result_state('loading')

    def show_message(self, message: str):
        # 修复已知缺陷：无结果集的语句（INSERT/UPDATE…）必须收起上一次错误视图，
        # 否则用户看到的报错是过期的（tests/test_studio_smoke.py 的 xfail 记录）。
        text = '' if message is None else str(message)
        self._reset_result_data()
        self._hide_filter(True)
        self._set_state_label(text, 'message')
        self.info_label.setText(text)
        self.info_label.setToolTip("")
        self.time_label.setText("")
        self._raw_error_text = ''
        self.error_line = None
        # message 状态：状态标签可见、空表格仍可见（旧测试断言）、过滤条/导出收起
        self._set_result_state('message', show_table=True)

    def _hide_error_view(self):
        self.error_view.setVisible(False)
        self.state_label.setVisible(False)
        if self._virtual_active:
            self.virtual_view.setVisible(True)
            self.table.setVisible(False)
        else:
            self.table.setVisible(True)
            self.virtual_view.setVisible(False)
        self.info_label.setStyleSheet(
            "color: %s;" % theme_color('fg_dim', '#969696'))

    def show_error(self, error: str, errno=None, sqlstate=None, sql: str = None):
        """展示完整错误：错误码 + SQLSTATE + 完整 message（可滚动/换行/选中复制）。

        以前这里 `setText("错误")` 完全不用入参，界面看不到任何诊断信息。
        现在：
          * `error_text`（只读 QPlainTextEdit）承载**完整**报文，不截断；
          * 第一行给出「错误码 / SQLSTATE」（缺失时写「(未提供)」，不编造）；
          * `self._raw_error_text` 保存原始文本，供「复制错误」与测试断言；
          * 新增错误分类（查询/连接/权限）标签与颜色（P0-6）。
        """
        text = '' if error is None else str(error)
        self._raw_error_text = text

        # 入参没带诊断字段时，从文本里回捞（不编造：捞不到仍写「(未提供)」）
        if errno is None or not sqlstate:
            p_code, p_state = parse_error_fields(text)
            if errno is None:
                errno = p_code
            if not sqlstate:
                sqlstate = p_state

        code_str = str(errno) if errno is not None else '(未提供)'
        state_str = str(sqlstate) if sqlstate else '(未提供)'
        header = f"错误码: {code_str}    SQLSTATE: {state_str}"

        # 错误分类（查询/连接/权限）——只做 UI 标签与配色
        cat = classify_error(errno=errno, sqlstate=sqlstate, text=text)
        self.error_category_key = cat['key']
        self.error_category = cat['category']

        blocks = [header, text]
        if sql:
            blocks.append(f"SQL: {sql}")
        full = '\n'.join(b for b in blocks if b != '')

        self._reset_result_data()
        self._hide_filter(True)
        self.error_text.setPlainText(full)

        # 表格区域被错误视图取代，状态栏给出「有完整诊断」的指引
        summary = text.splitlines()[0] if text.strip() \
            else i18n.t('result.no_message')
        self.info_label.setText(i18n.t('result.error_detail').format(
            header=header, summary=summary))
        self.info_label.setToolTip(full)
        # task-88：从错误文本提取行号（没有就 None，不伪造）
        m = re.search(r'(?:at line|line|第)\s*(\d+)', text, re.IGNORECASE)
        self.error_line = int(m.group(1)) if m else None
        loc = i18n.t('result.error_line').format(
            line=self.error_line) if self.error_line else ''
        cat_label = i18n.t({
            'query': 'result.err_query',
            'connection': 'result.err_connection',
            'permission': 'result.err_permission',
        }.get(cat.get('key'), 'result.err_query'))
        self.error_label.setText(
            i18n.t('result.error_category_line').format(
                category=cat_label, loc=loc,
                code=code_str, state=state_str))
        self.error_label.setStyleSheet(
            f"color: {cat['color']}; font-weight: bold;")
        self.time_label.setText("")
        # error 状态：错误视图可见，状态标签/表格/虚拟视图/过滤条隐藏，导出禁用
        self._set_result_state('error', show_error=True)

    def clear(self):
        """清空结果为初始占位状态，并重置/隐藏结果来源。"""
        self._reset_result_data()
        self._hide_filter(True)
        self._reset_result_context()
        self._empty_state_key = 'result.empty'
        self._empty_state_custom = ''
        # 保留旧 clear() 的状态栏文案“就绪”，占位标签显示 result.empty
        self._empty_info_key = 'result.ready'
        self._empty_info_custom = ''
        self._raw_error_text = ''
        self.error_line = None
        self._set_state_label(i18n.t('result.empty'), 'empty')
        self.info_label.setText(i18n.t('result.ready'))
        self.info_label.setToolTip("")
        self.time_label.setText("")
        self._set_result_state('empty')

    def release(self):
        """task-89：关闭 tab 时显式释放大结果模型，帮助 RSS 回落。"""
        try:
            self.virtual_model.set_data([], [])
            self.virtual_view.setModel(None)
        except Exception:
            pass
        self._reset_result_data()
        # 关闭 tab 的释放路径：列可见性偏好也一并清掉（沿用旧 release 行为）
        self._all_columns = []
        self._hidden_columns = set()
        self._hide_filter(True)
        self._reset_result_context()
        self._empty_state_key = 'result.empty'
        self._empty_state_custom = ''
        # 保留旧 release() 的状态栏文案“已释放”
        self._empty_info_key = 'result.released'
        self._empty_info_custom = ''
        self._raw_error_text = ''
        self.error_line = None
        self._set_state_label(i18n.t('result.empty'), 'empty')
        self.info_label.setText(i18n.t('result.released'))
        self.info_label.setToolTip("")
        self.time_label.setText('')
        self._set_result_state('empty')

    # ==================== 结果来源（执行时上下文） ====================

    def set_context(self, conn_name, database=''):
        """记录结果执行时的连接/库并显示；之后切换应用上下文不会改写它。"""
        conn = '' if conn_name is None else str(conn_name)
        db = '' if database is None else str(database)
        if not conn and not db:
            # 没有可展示的来源：等价于清空，避免出现“空连接 / 未选择库”
            self._reset_result_context()
            return
        self._result_context = {'conn': conn, 'db': db}
        self._render_context_label()

    def _render_context_label(self):
        label = getattr(self, 'context_label', None)
        if label is None:
            return
        if not self._result_context:
            label.setVisible(False)
            label.setText("")
            label.setToolTip("")
            label.setAccessibleName("")
            label.setAccessibleDescription("")
            return
        conn = self._result_context.get('conn', '')
        db = self._result_context.get('db', '') \
            or i18n.t('result.context_no_db')
        text = i18n.t('result.context').format(conn=conn, db=db)
        tip = i18n.t('result.context_tip')
        label.setText(text)
        label.setToolTip(tip)
        label.setAccessibleName(text)
        label.setAccessibleDescription(tip)
        label.setVisible(True)

    def _reset_result_context(self):
        self._result_context = {}
        self._render_context_label()

    # ==================== 语言热切换 ====================

    def refresh_theme(self):
        """主题切换后刷新本控件里的内联主题色（其余颜色由主题 QSS 自动更新）。

        在 MainWindow 应用新主题后调用即可；不改变状态、行数据或任何文本。
        """
        self._style_info_label()
        text = self.state_label.text()
        if self.result_state == 'loading':
            self._set_state_label(text, 'loading')
        elif self.result_state == 'message':
            self._set_state_label(text, 'message')
        elif self.result_state == 'empty':
            self._set_state_label(text, 'empty')

    def _retranslate_export(self):
        if not hasattr(self, 'quick_export_btns'):
            return
        for fmt, key in _EXPORT_ACTIONS:
            act = self.quick_export_btns.get(fmt)
            if act is not None:
                act.setText(i18n.t(key))
                act.setToolTip(
                    i18n.t('result.export_tip').format(fmt=fmt.upper()))
        tip = i18n.t('result.export_menu_tip')
        btn = getattr(self, 'export_button', None)
        if btn is not None:
            btn.setText(i18n.t('result.export'))
            btn.setToolTip(tip)
            btn.setAccessibleName(tip)
        menu = getattr(self, 'export_menu', None)
        if menu is not None:
            menu.setToolTip(tip)
            menu.setAccessibleName(tip)

    def retranslate_ui(self):
        """语言热切换：更新来源/导出文案与 empty/loading 占位，不清空结果。

        ready 状态只更新来源与导出控件，info_label（行数、耗时等）保持原样；
        message/error 状态的正文不重译，避免覆盖当前消息/错误诊断。
        """
        self._render_context_label()
        self._retranslate_export()
        # “加载更多”按钮文案/提示（不改变截断/加载中状态）
        try:
            loading_more = not self.load_more_btn.isEnabled()
            self.load_more_btn.setText(
                i18n.t('result.loading') if loading_more
                else i18n.t('result.load_more'))
            self.load_more_btn.setToolTip(i18n.t('result.load_more_tip'))
        except Exception:
            pass
        if self.result_state == 'empty':
            state_text = (i18n.t(self._empty_state_key)
                          if self._empty_state_key
                          else self._empty_state_custom)
            info_text = (i18n.t(self._empty_info_key)
                         if self._empty_info_key
                         else self._empty_info_custom)
            self._set_state_label(state_text, 'empty')
            self.info_label.setText(info_text)
        elif self.result_state == 'loading':
            primary = (i18n.t(self._loading_primary_key)
                       if self._loading_primary_key
                       else self._loading_primary_custom)
            self._set_state_label(
                primary + '\n' + i18n.t('result.executing_hint'), 'loading')
            self.info_label.setText(primary)
