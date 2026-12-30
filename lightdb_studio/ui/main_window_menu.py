"""主窗口菜单 / Ribbon 构建（从 main_window.py 拆出）。

保留副作用式构建逻辑；`MainWindow` 通过 mixin 组合。后续可继续把
具体动作处理移到 controller，但这里先把 ~700 行 UI 组装从主窗口剥离。
"""
import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenu, QToolButton

from ..utils.i18n import i18n
from ..utils.text import strip_emoji
from .action_registry import ActionRegistry
from .design_system import IconButton
from .theme import theme_color
from .toolbar import NavicatCategoryBar, RibbonActionSpec, RibbonBar, make_icon


class MainWindowMenuMixin:
    """菜单栏 / Ribbon / 菜单图标构建。"""
    def _build_menu(self):
        mb = self.menuBar()

        # ---------- 文件 ----------
        m_file = mb.addMenu(i18n.t('menu.file'))

        a = QAction(i18n.t('action.new_connection'), self)
        a.triggered.connect(self._new_connection)
        m_file.addAction(a)

        # G1：编辑 / 复制 / 删除连接（作用于对象树当前选中的连接）
        a = QAction(i18n.t('action.edit_connection'), self)
        a.triggered.connect(self._edit_current_connection)
        m_file.addAction(a)
        a = QAction(i18n.t('action.duplicate_connection'), self)
        a.triggered.connect(self._duplicate_current_connection)
        m_file.addAction(a)
        a = QAction(i18n.t('action.delete_connection'), self)
        a.triggered.connect(self._delete_current_connection)
        m_file.addAction(a)
        a = QAction(i18n.t('action.export_connections'), self)
        a.triggered.connect(self._export_connections)
        m_file.addAction(a)
        a = QAction(i18n.t('action.import_connections'), self)
        a.triggered.connect(self._import_connections)
        m_file.addAction(a)

        self._recent_conn_menu = m_file.addMenu(
            i18n.t('menu.recent_connections'))
        self._recent_conn_menu.setProperty('dynamicMenu', True)
        self._recent_conn_menu.aboutToShow.connect(
            lambda: self._fill_recent_connections_menu(
                self._recent_conn_menu))

        a = QAction(i18n.t('action.new_query'), self)
        a.setShortcut(QKeySequence("Ctrl+N"))
        a.triggered.connect(self._new_query_tab_focused)
        m_file.addAction(a)

        m_file.addSeparator()

        a = QAction(i18n.t('action.open_sql'), self)
        a.setShortcut(QKeySequence("Ctrl+O"))
        a.triggered.connect(self._open_sql_file)
        m_file.addAction(a)

        a = QAction(i18n.t('action.save_sql'), self)
        a.setShortcut(QKeySequence("Ctrl+S"))
        a.triggered.connect(self._save_sql_file)
        m_file.addAction(a)

        # G2：导出 JSON / SQL INSERT（当前结果集）
        a = QAction(i18n.t('action.export_result_json'), self)
        a.triggered.connect(lambda: self._export_current_result_as('json'))
        m_file.addAction(a)
        a = QAction(i18n.t('action.export_result_sql'), self)
        a.triggered.connect(
            lambda: self._export_current_result_as('sql_insert'))
        m_file.addAction(a)

        m_file.addSeparator()

        a = QAction(i18n.t('action.exit'), self)
        a.setShortcut(QKeySequence("Ctrl+Q"))
        a.triggered.connect(self.close)
        m_file.addAction(a)

        # ---------- 编辑 ----------
        m_edit = mb.addMenu(i18n.t('menu.edit'))

        a = QAction(i18n.t('action.close_tab'), self)
        a.setShortcut(QKeySequence("Ctrl+W"))
        a.triggered.connect(
            lambda: self._close_tab(self.tabs.currentIndex()))
        m_edit.addAction(a)
        self._close_tab_action = a

        a = QAction(i18n.t('action.format_sql'), self)
        a.setShortcut(QKeySequence("Ctrl+Shift+F"))
        a.triggered.connect(self._format_sql)
        m_edit.addAction(a)

        m_edit.addSeparator()
        for key, method in (
                ('action.undo', 'undo'), ('action.redo', 'redo')):
            act = QAction(i18n.t(key), self)
            act.triggered.connect(
                lambda _checked=False, m=method: self._editor_call(m))
            m_edit.addAction(act)
        m_edit.addSeparator()
        for key, method in (
                ('action.cut', 'cut'), ('action.copy', 'copy'),
                ('action.paste', 'paste'), ('action.select_all', 'selectAll')):
            act = QAction(i18n.t(key), self)
            act.triggered.connect(
                lambda _checked=False, m=method: self._editor_call(m))
            m_edit.addAction(act)
        m_edit.addSeparator()
        for key, method, arg in (
                ('action.find', 'open_find_bar', False),
                ('action.replace', 'open_find_bar', True),
                ('action.goto_line', 'goto_line_dialog', None)):
            act = QAction(i18n.t(key), self)
            if arg is None:
                act.triggered.connect(
                    lambda _checked=False, m=method: self._editor_call(m))
            else:
                act.triggered.connect(
                    lambda _checked=False, m=method, a=arg:
                    self._editor_call(m, a))
            m_edit.addAction(act)
        m_edit.addSeparator()
        for key, method, arg in (
                ('action.toggle_comment', 'toggle_comment', None),
                ('action.duplicate_line', 'duplicate_line', None),
                ('action.move_line_up', 'move_line', -1),
                ('action.move_line_down', 'move_line', 1)):
            act = QAction(i18n.t(key), self)
            if arg is None:
                act.triggered.connect(
                    lambda _checked=False, m=method: self._editor_call(m))
            else:
                act.triggered.connect(
                    lambda _checked=False, m=method, a=arg:
                    self._editor_call(m, a))
            m_edit.addAction(act)
        m_edit.addSeparator()

        self._command_palette_action = QAction(i18n.t('action.command_palette'), self)
        self._command_palette_action.setShortcut(QKeySequence("Ctrl+K"))
        self._command_palette_action.triggered.connect(
            self._open_command_palette)
        m_edit.addAction(self._command_palette_action)

        # ---------- 视图（N1：现有动作不丢，快捷切主题/面板） ----------
        m_view = mb.addMenu(i18n.t('menu.view'))
        a = QAction(i18n.t('action.toggle_tools'), self)
        a.triggered.connect(self._toggle_right_dock)
        m_view.addAction(a)
        a = QAction(i18n.t('action.refresh_tree'), self)
        a.triggered.connect(self._refresh_tree)
        m_view.addAction(a)
        a = QAction(i18n.t('action.focus_tree_filter'), self)
        a.setShortcut(QKeySequence("Ctrl+Alt+F"))
        a.triggered.connect(lambda: self.object_tree.focus_filter())
        m_view.addAction(a)
        a = QAction(i18n.t('action.toggle_object_browser'), self)
        a.triggered.connect(
            lambda: self.tree_dock.setVisible(not self.tree_dock.isVisible()))
        m_view.addAction(a)
        self._always_on_top_action = QAction(i18n.t('action.always_on_top'), self)
        self._always_on_top_action.setCheckable(True)
        self._always_on_top_action.setChecked(
            bool(getattr(self, '_always_on_top', False)))
        self._always_on_top_action.toggled.connect(
            self._toggle_always_on_top)
        m_view.addAction(self._always_on_top_action)
        self._ribbon_show_all_action = QAction(
            i18n.t('action.ribbon_show_all'), self)
        self._ribbon_show_all_action.setCheckable(True)
        self._ribbon_show_all_action.setChecked(
            not bool(getattr(self.settings, 'ribbon_compact', True)))
        self._ribbon_show_all_action.toggled.connect(
            self._on_ribbon_show_all_toggled)
        m_view.addAction(self._ribbon_show_all_action)
        m_theme = m_view.addMenu(i18n.t('menu.theme'))
        for theme_id, key in (
                ('dark', 'action.theme_dark'),
                ('light', 'action.theme_light'),
                ('navicat', 'action.theme_navicat'),
                ('highcontrast', 'action.theme_highcontrast')):
            act = QAction(i18n.t(key), self)
            act.triggered.connect(
                lambda _checked=False, t=theme_id:
                self._set_theme_from_menu(t))
            m_theme.addAction(act)

        m_layout = m_view.addMenu(i18n.t('menu.layout'))
        a = QAction(i18n.t('action.save_layout'), self)
        a.triggered.connect(self._save_layout_preset)
        m_layout.addAction(a)
        self._layout_restore_menu = m_layout.addMenu(
            i18n.t('menu.restore_layout'))
        self._layout_restore_menu.setProperty('dynamicMenu', True)
        self._layout_restore_menu.aboutToShow.connect(
            lambda: self._fill_layout_menu(self._layout_restore_menu))
        a = QAction(i18n.t('action.reset_layout'), self)
        a.triggered.connect(self._reset_layout)
        m_layout.addAction(a)

        # ---------- 查询 ----------
        m_query = mb.addMenu(i18n.t('menu.query'))

        a = QAction(i18n.t('action.execute'), self)
        a.setShortcut(QKeySequence("F5"))
        a.triggered.connect(self._exec_current)
        m_query.addAction(a)

        a = QAction(i18n.t('action.execute_selection'), self)
        a.setToolTip(i18n.t('action.execute_selection_tip'))
        a.triggered.connect(self._exec_selection)
        m_query.addAction(a)

        a = QAction(i18n.t('action.execute_statement'), self)
        a.setToolTip(i18n.t('action.execute_statement_tip'))
        a.triggered.connect(self._exec_statement)
        m_query.addAction(a)

        a = QAction(i18n.t('action.param_exec'), self)
        a.setToolTip(i18n.t('action.param_exec_tip'))
        a.triggered.connect(self._open_parameterized_query)
        m_query.addAction(a)

        a = QAction("EXPLAIN", self)
        a.setShortcut(QKeySequence("Ctrl+E"))
        a.triggered.connect(self._exec_explain)
        m_query.addAction(a)

        a = QAction(i18n.t('action.visual_explain'), self)
        a.triggered.connect(self._open_visual_explain)
        m_query.addAction(a)

        self._cancel_action = QAction(i18n.t('action.cancel_query'), self)
        self._cancel_action.setToolTip(i18n.t('action.cancel_query_tip'))
        self._cancel_action.setShortcut(QKeySequence("Shift+F5"))
        self._cancel_action.setEnabled(False)
        self._cancel_action.triggered.connect(lambda: self.cancel_running_query())
        m_query.addAction(self._cancel_action)

        a = QAction(i18n.t('action.profiler'), self)
        a.triggered.connect(self._open_profiler)
        m_query.addAction(a)

        m_query.addSeparator()

        a = QAction(i18n.t('action.query_builder'), self)
        a.triggered.connect(self._open_query_builder)
        m_query.addAction(a)

        a = QAction(i18n.t('action.query_history'), self)
        a.triggered.connect(
            lambda: self._show_right_panel(self.history_panel))
        m_query.addAction(a)
        a = QAction(i18n.t('action.sql_snippets'), self)
        a.triggered.connect(
            lambda: self._show_right_panel(self.snippet_panel))
        m_query.addAction(a)

        self._recent_sql_menu = m_query.addMenu(i18n.t('menu.recent_sql'))
        self._recent_sql_menu.setProperty('dynamicMenu', True)
        self._recent_sql_menu.aboutToShow.connect(
            lambda: self._fill_recent_sql_menu(self._recent_sql_menu))

        a = QAction(i18n.t('action.chart'), self)
        a.setShortcut(QKeySequence("Ctrl+G"))
        a.triggered.connect(self._open_chart)
        m_query.addAction(a)

        m_query.addSeparator()

        a = QAction(i18n.t('action.export_result_csv'), self)
        a.triggered.connect(self._export_current_result)
        m_query.addAction(a)

        # ---------- 表 ----------
        m_table = mb.addMenu(i18n.t('menu.table'))

        a = QAction(i18n.t('action.new_table'), self)
        a.setShortcut(QKeySequence("Ctrl+T"))
        a.triggered.connect(self._new_table_designer)
        m_table.addAction(a)

        a = QAction(i18n.t('action.design_table'), self)
        a.triggered.connect(self._design_current_table)
        m_table.addAction(a)
        a = QAction(i18n.t('action.edit_data'), self)
        a.triggered.connect(self._edit_current_table)
        m_table.addAction(a)
        a = QAction(i18n.t('action.import_table'), self)
        a.triggered.connect(self._import_current_table)
        m_table.addAction(a)
        a = QAction(i18n.t('action.export_table'), self)
        a.triggered.connect(self._export_current_table)
        m_table.addAction(a)
        a = QAction(i18n.t('action.delete_table'), self)
        a.triggered.connect(self._delete_current_table)
        m_table.addAction(a)

        a = QAction(i18n.t('action.db_compare'), self)
        a.triggered.connect(self._open_db_compare)
        m_table.addAction(a)

        a = QAction(i18n.t('action.er_diagram'), self)
        a.triggered.connect(self._open_er_diagram)
        m_table.addAction(a)

        # ---------- 工具 ----------
        m_tools = mb.addMenu(i18n.t('menu.tools'))

        a = QAction(i18n.t('action.refresh_tree'), self)
        a.setShortcut(QKeySequence("F9"))
        a.triggered.connect(self._refresh_tree)
        m_tools.addAction(a)

        a = QAction(i18n.t('tools.customize_toolbar'), self)
        a.triggered.connect(self._customize_toolbar)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.toggle_tools'), self)
        a.setShortcut(QKeySequence("Ctrl+Shift+H"))
        a.triggered.connect(self._toggle_right_dock)
        m_tools.addAction(a)

        m_tools.addSeparator()

        a = QAction(i18n.t('action.review'), self)
        a.triggered.connect(self._open_review)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.submit_review'), self)
        a.triggered.connect(self._submit_review)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.lineage'), self)
        a.triggered.connect(self._open_lineage)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.snapshot'), self)
        a.triggered.connect(self._open_snapshot)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.production'), self)
        a.setToolTip(i18n.t('action.production_tip'))
        a.triggered.connect(self._open_production_panel)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.create_default_backup_root'), self)
        a.setProperty('tool_group', '运维')
        a.setToolTip(i18n.t('action.create_default_backup_root_tip'))
        a.triggered.connect(self._create_default_backup_root)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.set_backup_root'), self)
        a.setProperty('tool_group', '运维')
        a.setToolTip(i18n.t('action.set_backup_root_tip'))
        a.triggered.connect(self._choose_backup_root)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.backup_center'), self)
        a.setProperty('tool_group', '运维')
        a.setToolTip(i18n.t('action.backup_center_tip'))
        a.triggered.connect(self._open_backup_center)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.migration'), self)
        a.triggered.connect(self._open_migration)
        m_tools.addAction(a)

        m_tools.addSeparator()

        a = QAction(i18n.t('action.ai_chat'), self)
        a.setShortcut(QKeySequence("Ctrl+Shift+A"))
        # 传属性名而不是 `self.ai_chat`：后者会在 `_build_menu()` 里就把
        # 面板建出来，延迟构建就白做了。
        a.triggered.connect(lambda: self._show_right_tab('ai_chat'))
        m_tools.addAction(a)

        a = QAction(i18n.t('action.agent'), self)
        a.setProperty('tool_group', 'AI 与协作')
        a.triggered.connect(lambda: self._show_right_tab('agent_chat'))
        m_tools.addAction(a)

        # task-43：AI SQL 助手（建表/存储过程生成）+ 离线示例库
        a = QAction(i18n.t('action.ai_sql'), self)
        a.setToolTip(i18n.t('action.ai_sql_tip'))
        a.triggered.connect(self._open_ai_sql_dialog)
        m_tools.addAction(a)

        self._examples_menu = m_tools.addMenu(i18n.t('menu.sql_examples'))
        self._examples_menu.setProperty('examplesMenu', True)
        self._populate_examples_menu()

        a = QAction(i18n.t('action.collab'), self)
        a.setProperty('tool_group', 'AI 与协作')
        a.triggered.connect(lambda: self._show_right_tab('collab_panel'))
        m_tools.addAction(a)

        a = QAction(i18n.t('action.perf_monitor'), self)
        a.triggered.connect(self._open_perf_monitor)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.data_quality'), self)
        a.triggered.connect(self._open_data_quality)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.quality_v2'), self)
        a.triggered.connect(self._open_quality_v2)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.health'), self)
        a.triggered.connect(self._open_health)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.alerts'), self)
        a.triggered.connect(self._open_alerts)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.scheduler'), self)
        a.triggered.connect(self._open_scheduler)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.assets'), self)
        a.triggered.connect(self._open_assets)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.data_map'), self)
        a.triggered.connect(self._open_data_map)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.reports'), self)
        a.triggered.connect(self._open_reports)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.masking'), self)
        a.triggered.connect(self._open_masking)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.team_config'), self)
        a.triggered.connect(self._open_team_config)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.cloud_sync'), self)
        a.triggered.connect(self._open_cloud_sync)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.plugins'), self)
        a.triggered.connect(self._open_plugins)
        m_tools.addAction(a)

        a = QAction(i18n.t('action.audit'), self)
        a.triggered.connect(self._open_audit)
        m_tools.addAction(a)

        m_tools.addSeparator()

        a = QAction(i18n.t('action.settings'), self)
        a.setShortcut(QKeySequence("Ctrl+,"))
        a.triggered.connect(self._open_settings)
        m_tools.addAction(a)

        m_tools.addSeparator()
        a = QAction(i18n.t('tools.user_management'), self)
        a.setProperty('tool_group', '系统')
        a.triggered.connect(self._open_user_management)
        m_tools.addAction(a)
        a = QAction(i18n.t('tools.new_window'), self)
        a.setProperty('tool_group', '系统')
        a.setShortcut(QKeySequence("Ctrl+Shift+N"))
        a.triggered.connect(self._new_window)
        m_tools.addAction(a)
        self._new_window_action = a

        # ---------- 窗口（N1：菜单结构 文件/编辑/视图/查询/工具/窗口/帮助） ----------
        m_window = mb.addMenu(i18n.t('menu.window'))
        m_window.addAction(self._new_window_action)
        m_window.addAction(self._close_tab_action)
        a = QAction(i18n.t('window.close'), self)
        a.triggered.connect(self.close)
        m_window.addAction(a)
        m_window.addSeparator()
        self._window_list_menu = m_window.addMenu(i18n.t('window.list'))
        self._window_list_menu.setProperty('dynamicMenu', True)
        self._window_list_menu.aboutToShow.connect(
            lambda: self._fill_window_list_menu(self._window_list_menu))

        # ---------- 帮助 ----------
        m_help = mb.addMenu(i18n.t('menu.help'))

        a = QAction(i18n.t('action.check_updates'), self)
        a.triggered.connect(self._check_updates)
        m_help.addAction(a)

        m_help.addSeparator()

        a = QAction(i18n.t('action.about'), self)
        a.triggered.connect(self._show_about)
        m_help.addAction(a)
        a = QAction(i18n.t('action.shortcut_help'), self)
        a.triggered.connect(self._open_shortcut_help)
        m_help.addAction(a)

        # 菜单栏输入异常时的兜底：显式关闭原生菜单栏、允许 F10 聚焦，
        # 另在工具栏提供「☰ 菜单」入口（见 _build_toolbar）。
        mb.setNativeMenuBar(False)
        mb.setFocusPolicy(Qt.StrongFocus)
        self._menu_focus_action = QAction(i18n.t('action.focus_menu'), self)
        self._menu_focus_action.setShortcut(QKeySequence("F10"))
        self._menu_focus_action.triggered.connect(
            self._open_fallback_menu_for_keyboard)
        self.addAction(self._menu_focus_action)

        self._reorganize_tools_menu(m_tools)
        # 显式创建并保留 Python 引用：QMenu 由 C++ parent 管理，但仅靠
        # addMenu 的临时返回值在部分 PySide6 生命周期下会被提前回收。
        utils_menu = QMenu(i18n.t('menu.utilities'), self)
        self._utils_menu = utils_menu
        m_tools.addMenu(utils_menu)
        a = QAction(i18n.t('action.toolbox'), self)
        a.triggered.connect(self._open_toolbox)
        utils_menu.addAction(a)
        a = QAction(i18n.t('action.generate_uuid'), self)
        a.triggered.connect(self._copy_uuid)
        utils_menu.addAction(a)
        a = QAction(i18n.t('action.open_logs'), self)
        a.triggered.connect(self._open_log_dir)
        utils_menu.addAction(a)
        for label_key, tab_key in (
                ('action.password_gen', 'password'),
                ('action.regex_test', 'regex'),
                ('action.base_convert', 'base'),
                ('action.port_check', 'port'),
                ('action.sql_param', 'sql_params')):
            a = QAction(i18n.t(label_key), self)
            a.triggered.connect(
                lambda _checked=False, key=tab_key:
                self._open_toolbox(key))
            utils_menu.addAction(a)
        self._utils_menu = utils_menu
        self._localize_tools_menu(m_tools)
        self._normalize_menu_texts()
        self._tools_menu = m_tools
        self._action_registry = ActionRegistry.from_window(self)
        self._action_audit = self._action_registry.audit()
        self._action_audit.duplicate_mnemonics = \
            ActionRegistry.audit_menu_bar(mb)
        if self._action_audit.duplicate_shortcuts:
            import logging
            logging.getLogger('lightdb_studio.actions').warning(
                '重复快捷键: %s', self._action_audit.duplicate_shortcuts)
        if self._action_audit.duplicate_mnemonics:
            import logging
            logging.getLogger('lightdb_studio.actions').warning(
                '重复菜单助记符: %s',
                self._action_audit.duplicate_mnemonics)

        self._decorate_menu_icons()
        self._register_window_shortcuts()
        # v4.4.0：Menu bar actions remain as the single source of shortcuts
        # and the fallback menu, while the visual chrome uses Ribbon only.
        # F10 and the ribbon "Menu" button open the full menu without a
        # permanent second top-level entry.
        mb.setVisible(False)

    def _register_window_shortcuts(self):
        """Keep menu/plugin shortcuts alive while the menu bar is hidden.

        Menu-bar actions are normally registered through the visible QMenuBar.
        Adding their shortcut-bearing actions to the window as well preserves
        WindowShortcut dispatch (Ctrl+K/N/F5 ...) after the menu bar is hidden.
        """
        existing = list(self.actions())
        for action in self.findChildren(QAction):
            if action is None or action.isSeparator():
                continue
            if action.menu() is not None or action.shortcut().isEmpty():
                continue
            if action in existing:
                continue
            try:
                self.addAction(action)
                existing.append(action)
            except Exception:
                pass

    def _open_command_palette(self):
        from .command_service import open_command_palette
        return open_command_palette(self)

    def _open_fallback_menu_for_keyboard(self):
        """F10 opens the complete menu from the Ribbon fallback button."""
        try:
            self._ensure_toolbar()
            button = getattr(self, '_fallback_menu_btn', None)
            if button is not None:
                button.setFocus()
                button.showMenu()
        except Exception:
            pass

    def _fill_fallback_menu(self, menu):
        # Drop submenus from the previous build; QMenu.clear() alone can
        # leave them parented to the window and visible to palette scans.
        self._clear_fallback_menu()
        menu.clear()
        for top in self.menuBar().actions():
            source = top.menu()
            if source is None:
                continue
            child = menu.addMenu(top.text().replace('&', ''))
            child.setProperty('fallbackGroup', True)
            self._copy_menu_actions(source, child)
        if menu.isEmpty():
            menu.addAction(i18n.t('menu.not_built')).setEnabled(False)

    def _clear_fallback_menu(self):
        for sub in list(self.findChildren(QMenu)):
            try:
                if not sub.property('fallbackGroup'):
                    continue
                sub.setParent(None)
                sub.deleteLater()
            except Exception:
                pass
        menu_btn = getattr(self, '_fallback_menu_btn', None)
        menu = menu_btn.menu() if menu_btn is not None else None
        if menu is not None:
            menu.clear()

    def _copy_menu_actions(self, source, target):
        for action in source.actions():
            if action.isSeparator():
                target.addSeparator()
                continue
            if action.menu() is not None:
                submenu = target.addMenu(action.text().replace('&', ''))
                submenu.setProperty('fallbackGroup', True)
                self._copy_menu_actions(action.menu(), submenu)
                continue
            # Share the original action so palette discovery, checked/enabled
            # state, shortcuts and mnemonics stay in one place.
            target.addAction(action)

    def _decorate_menu_icons(self):
        """task-52：主要菜单动作也使用内置 SVG 图标（本地优先）。"""
        try:
            from PySide6.QtWidgets import QMenu
            from .toolbar import make_icon
            from .theme import icon_color
            mapping = [
                ('新建连接', 'New Connection', 'new_connection'),
                ('设计表', 'Design Current Table', 'design_table'),
                ('新建表', 'New Table', 'new_table'),
                ('新建查询', 'New Query', 'new_query'),
                ('执行', 'Execute', 'execute'),
                ('EXPLAIN', 'EXPLAIN', 'explain'),
                ('导入', 'Import', 'import'),
                ('导出', 'Export', 'export'),
                ('备份', 'Backup', 'backup'),
                ('AI SQL', 'AI SQL', 'ai'),
                ('设置', 'Settings', 'settings'),
                ('刷新对象', 'Refresh Object', 'refresh'),
            ]
            color = icon_color()
            menus = [self.menuBar()] + [
                m for m in self.menuBar().findChildren(QMenu)]
            for menu in menus:
                for act in menu.actions():
                    if act.isSeparator():
                        continue
                    text = act.text()
                    for needle, alt, local_name in mapping:
                        if needle in text or alt in text:
                            act.setIcon(make_icon(
                                '', 'new', color=color,
                                local_name=local_name))
                            break
        except Exception:
            pass

    def _examples_menu_widget(self):
        """Locate the live examples QMenu (tools groups are rebuilt)."""
        from PySide6.QtWidgets import QMenu
        from ..utils.i18n import STRINGS
        menus = self.findChildren(QMenu)
        for menu in menus:
            try:
                if menu.property('examplesMenu'):
                    return menu
            except RuntimeError:
                continue
        titles = {STRINGS[lang].get('menu.sql_examples')
                  for lang in STRINGS}
        for menu in menus:
            try:
                if menu.title() in titles:
                    return menu
            except RuntimeError:
                continue
        return None

    def _populate_examples_menu(self):
        menu = self._examples_menu_widget()
        if menu is None:
            return
        menu.clear()
        try:
            from .ai_examples import example_menu_entries
            for example_id, title in example_menu_entries(i18n.lang):
                # Owned by the menu so clear() removes it on language switch.
                act = QAction(title, menu)
                act.triggered.connect(
                    lambda _checked=False, eid=example_id:
                    self._insert_sql_example(eid))
                menu.addAction(act)
        except Exception:
            pass

    def _build_toolbar(self):
        """N1：Ribbon 分组工具栏 + Navicat 式分类页签。"""
        from .toolbar import (NavicatCategoryBar, RibbonActionSpec, RibbonBar)
        specs = [
            RibbonActionSpec(
                'new_connection', i18n.t('action.new_connection'),
                i18n.t('action.new_connection'),
                self._new_connection, 'mdi.plug', 'connect', '连接',
                local_icon='new_connection'),
            RibbonActionSpec(
                'edit_connection', i18n.t('ribbon.edit_connection'),
                i18n.t('ribbon.edit_connection'),
                self._edit_current_connection, 'mdi.connection', 'edit',
                '连接', needs_connection=True, local_icon='edit_connection'),
            RibbonActionSpec(
                'refresh_tree', i18n.t('toolbar.refresh'),
                strip_emoji(i18n.t('toolbar.refresh')),
                self._refresh_tree, 'mdi.refresh', 'refresh', '连接',
                local_icon='refresh'),
            RibbonActionSpec(
                'new_table', i18n.t('toolbar.new_table'),
                strip_emoji(i18n.t('toolbar.new_table')),
                self._new_table_designer, 'mdi.table-plus', 'table', '表',
                local_icon='new_table'),
            RibbonActionSpec(
                'edit_data', i18n.t('toolbar.edit_data'),
                strip_emoji(i18n.t('toolbar.edit_data')),
                self._edit_current_table, 'mdi.table-edit', 'edit', '表',
                needs_connection=True, local_icon='edit_data'),
            RibbonActionSpec(
                'design_table', i18n.t('ribbon.design_table'),
                i18n.t('ribbon.design_table'),
                self._design_current_table, 'mdi.table-cog', 'design', '表',
                needs_connection=True, local_icon='design_table'),
            RibbonActionSpec(
                'import_data', i18n.t('toolbar.import'),
                strip_emoji(i18n.t('toolbar.import')),
                self._import_current_table, 'mdi.import', 'import', '表',
                needs_connection=True, local_icon='import'),
            RibbonActionSpec(
                'export_data', i18n.t('toolbar.export'),
                strip_emoji(i18n.t('toolbar.export')),
                self._export_current_result, 'mdi.export', 'export', '表',
                needs_connection=True, local_icon='export'),
            RibbonActionSpec(
                'backup', i18n.t('ribbon.backup_snapshot'),
                i18n.t('ribbon.backup_snapshot'),
                self._open_snapshot, 'mdi.backup-restore', 'backup', '表',
                needs_connection=True, local_icon='backup'),
            RibbonActionSpec(
                'toggle_panels', i18n.t('ribbon.toggle_panels'),
                i18n.t('ribbon.toggle_panels'),
                self._toggle_right_dock, 'mdi.view-dashboard', 'view', '视图',
                local_icon='panel'),
            RibbonActionSpec(
                'new_query', i18n.t('toolbar.query'),
            strip_emoji(i18n.t('action.new_query')),
                self._new_query_tab_focused, 'mdi.file-document-plus',
                'query', '查询', local_icon='new_query'),
            RibbonActionSpec(
                'execute', i18n.t('toolbar.execute'),
                strip_emoji(i18n.t('action.execute')),
                self._exec_current, 'mdi.play', 'run', '查询',
                needs_connection=True, local_icon='execute'),
            RibbonActionSpec(
                'explain', i18n.t('toolbar.explain'), 'EXPLAIN',
                self._exec_explain, 'mdi.chart-timeline', 'explain', '查询',
                needs_connection=True, local_icon='explain'),
            RibbonActionSpec(
                'ai_assistant', i18n.t('ribbon.ai_assistant'),
                i18n.t('ribbon.ai_assistant'),
                self._open_ai_sql_dialog, 'mdi.robot', 'ai', '工具',
                local_icon='ai'),
            RibbonActionSpec(
                'settings', i18n.t('ribbon.settings'),
                i18n.t('ribbon.settings'),
                self._open_settings, 'mdi.cog', 'tool', '工具',
                local_icon='settings'),
            RibbonActionSpec(
                'user_management', i18n.t('ribbon.user_management'),
                i18n.t('ribbon.user_management'),
                self._open_user_management, 'mdi.account', 'settings',
                '用户', needs_connection=True, local_icon='settings'),
            RibbonActionSpec(
                'reports', i18n.t('ribbon.reports'),
                i18n.t('ribbon.reports'),
                self._open_reports, 'mdi.file-chart', 'view',
                '报表', needs_connection=True, local_icon='view'),
            RibbonActionSpec(
                'backup_center', i18n.t('ribbon.backup_center'),
                i18n.t('ribbon.backup_center'),
                self._open_backup_center, 'mdi.backup-restore', 'backup',
                '备份', local_icon='backup'),
            RibbonActionSpec(
                'scheduler', i18n.t('ribbon.scheduler'),
                i18n.t('ribbon.scheduler'),
                self._open_scheduler, 'mdi.clock-outline', 'new_query',
                '计划', needs_connection=True, local_icon='new_query'),
            RibbonActionSpec(
                'er_model', i18n.t('ribbon.er_model'),
                i18n.t('ribbon.er_model'),
                self._open_er_diagram, 'mdi.sitemap', 'view',
                '模型', needs_connection=True, local_icon='view'),
        ]
        self._all_ribbon_specs = list(specs)
        hidden = set(getattr(self.settings, 'hidden_ribbon_actions',
                             []) or [])
        specs = [spec for spec in specs if spec.action_id not in hidden]
        group_order = list(getattr(self.settings, 'ribbon_group_order',
                                   []) or [])
        if group_order:
            rank = {group: index for index, group in enumerate(group_order)}
            specs.sort(key=lambda spec: rank.get(spec.group, len(rank)))
        tb = RibbonBar(specs, self)
        categories = [
            ('连接', i18n.t('ribbon.cat.connect'), 'new_connection'),
            ('用户', i18n.t('ribbon.cat.user'), 'cat_user'),
            ('表', i18n.t('ribbon.cat.table'), 'new_table'),
            ('视图', i18n.t('ribbon.cat.view'), 'view'),
            ('查询', i18n.t('ribbon.cat.query'), 'new_query'),
            ('报表', i18n.t('ribbon.cat.report'), 'cat_report'),
            ('备份', i18n.t('ribbon.cat.backup'), 'cat_backup'),
            ('计划', i18n.t('ribbon.cat.plan'), 'cat_schedule'),
            ('模型', i18n.t('ribbon.cat.model'), 'cat_model'),
            ('工具', i18n.t('ribbon.cat.tools'), 'settings'),
        ]
        category_bar = NavicatCategoryBar(categories, self)
        category_bar.category_selected.connect(self._select_navicat_category)
        self.addToolBar(category_bar)
        self.addToolBarBreak()
        self.addToolBar(tb)
        self._category_bar = category_bar
        if getattr(self.settings, 'ribbon_compact', True):
            category_bar.set_pinned_categories(('连接', '表', '查询'))
        tb.setAccessibleName(i18n.t('a11y.toolbar'))
        if getattr(self, 'env_bar', None) is not None:
            self._env_action = tb.addWidget(self.env_bar)
            self._env_action.setVisible(False)
        menu_btn = IconButton(
            'menu', i18n.t('toolbar.menu_tip'),
            text=i18n.t('toolbar.menu_button'), parent=self,
            accessible_name=i18n.t('toolbar.menu_tip'))
        menu_btn.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(menu_btn)
        menu.aboutToShow.connect(
            lambda m=menu: self._fill_fallback_menu(m))
        menu_btn.setMenu(menu)
        tb.addWidget(menu_btn)
        self._fallback_menu_btn = menu_btn
        self._ribbon = tb
        self._select_navicat_category(
            getattr(self, '_active_category', '连接'))
        self._update_ribbon_state()
        return tb
