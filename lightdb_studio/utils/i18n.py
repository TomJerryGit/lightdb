"""简单多语言支持（P2 i18n 覆盖率 + 可访问性）

- zh_CN / en_US 两套文案保持**相同 key 集合**（测试断言）；
- `t(key)` 未知 key → 原样返回 key，并记录到 `missing()`（不崩溃、不假装有翻译）；
- `t_strict(key)` 严格查询：缺失抛 KeyError；
- `set_lang()` 立刻通知监听器（主窗口热切换菜单/工具栏/状态栏）；
- `check_coverage()` 报告两语言 key 集合差异。
"""
import threading

_LOCK = threading.RLock()

_ZH = {
    'app.title': 'LightDB Studio',
    # ---------- 菜单 ----------
    'menu.file': '文件(&F)',
    'menu.edit': '编辑(&E)',
    'menu.query': '查询(&Q)',
    'menu.table': '表(&T)',
    'menu.tools': '工具(&T)',
    'menu.view': '视图(&V)',
    'menu.help': '帮助(&H)',
    # ---------- 菜单项 / 动作 ----------
    'action.new_connection': '新建连接...',
    'action.check_updates': '检查更新...',
    'action.new_query': '新建查询',
    'action.open_sql': '打开 SQL 文件...',
    'action.save_sql': '保存 SQL...',
    'action.exit': '退出',
    'action.close_tab': '关闭当前标签',
    'action.format_sql': '格式化 SQL',
    'action.execute': '执行',
    'action.execute_selection': '执行选中',
    'action.execute_statement': '执行当前语句',
    'action.explain': 'EXPLAIN',
    'action.query_history': '查询历史',
    'action.sql_snippets': 'SQL 片段',
    'action.design_table': '设计当前表...',
    'action.import_table': '导入当前表...',
    'action.export_table': '导出当前表...',
    'action.delete_table': '删除当前表...',
    'action.shortcut_help': '快捷键速查...',
    'category.manage': '打开管理…',
    'menu.utilities': '实用工具',
    'action.toolbox': '开发者工具箱...',
    'action.generate_uuid': '生成 UUID 并复制',
    'action.open_logs': '打开日志目录',
    'action.password_gen': '密码生成...',
    'action.regex_test': '正则测试...',
    'action.base_convert': '进制转换...',
    'action.port_check': '端口连通性诊断...',
    'action.sql_param': 'SQL 参数化...',
    'toolbox.title': '开发者工具箱',
    'action.cancel_query': '取消当前查询',
    'action.cancel_query_tip': ('取消正在执行的后台查询（KILL 连接）'),
    'action.profiler': '性能分析',
    'action.query_builder': '查询构建器...',
    'action.chart': '数据图表...',
    'action.export_result_csv': '导出当前结果为 CSV...',
    'action.new_table': '新建表...',
    'action.edit_data': '编辑当前表数据',
    'action.db_compare': '数据库对比...',
    'action.er_diagram': 'ER 图...',
    'action.refresh_tree': '刷新对象浏览器',
    'action.toggle_tools': '显示/隐藏工具面板',
    'action.review': '📊 SQL 审查...',
    'action.submit_review': '📤 提交审查',
    'action.lineage': '🔗 数据血缘...',
    'action.snapshot': '📸 快照 / 克隆...',
    'action.migration': '🚚 数据库迁移...',
    'action.ai_chat': '🤖 AI 对话',
    'action.collab': '💬 协作会话',
    'action.perf_monitor': '📊 性能监控',
    'action.data_quality': '🔍 数据质量检查',
    'action.quality_v2': '📈 数据质量 2.0',
    'action.health': '💚 健康度检查',
    'action.alerts': '🔔 智能告警',
    'action.scheduler': '⏰ 任务调度',
    'action.assets': '📊 数据资产',
    'action.data_map': '🗺 数据地图',
    'action.reports': '📋 报表管理',
    'action.masking': '🔒 脱敏规则',
    'action.team_config': '👥 团队配置',
    'action.cloud_sync': '☁️ 云同步',
    'action.plugins': '🧩 插件管理',
    'action.audit': '📜 审计日志',
    'action.settings': '⚙️ 设置...',
    'action.about': '关于',
    'action.import': '导入',
    'action.export': '导出',
    # ---------- 工具栏 ----------
    'toolbar.title': '主工具栏',
    'toolbar.connect': '🔌 连接',
    'toolbar.query': '📝 查询',
    'toolbar.execute': '▶ 执行',
    'toolbar.explain': '📊 EXPLAIN',
    'toolbar.new_table': '➕ 新建表',
    'toolbar.edit_data': '✏ 编辑数据',
    'toolbar.import': '📥 导入',
    'toolbar.export': '📤 导出',
    'toolbar.refresh': '🔄 刷新',
    # ---------- 标签页 ----------
    'tab.query': '查询',
    'tab.history': '历史',
    'tab.snippets': '片段',
    'tab.ai': 'AI',
    'tab.agent': 'Agent',
    'tab.collab': '协作',
    'tab.catalog': '目录',
    'tab.tools': '工具面板',
    'tab.object_browser': '对象浏览器',
    # ---------- 状态栏 ----------
    'status.ready': '就绪',
    'status.executing': '执行中...',
    'status.connected': '已连接',
    'status.disconnected': '未连接',
    # ---------- 编辑器/结果空态 ----------
    'editor.empty_hint': '-- 输入 SQL 语句，Ctrl+Enter 执行',
    'result.rows': '返回 {n} 行',
    'result.affected': '影响 {n} 行',
    'result.empty': '执行查询后，结果显示在这里',
    # ---------- 设置对话框 ----------
    'settings.title': '设置',
    'settings.tab.general': '常规',
    'settings.tab.editor': '编辑器',
    'settings.tab.shortcuts': '快捷键',
    'settings.tab.advanced': '高级',
    'settings.theme': '主题:',
    'settings.language': '语言:',
    'settings.page_size': '默认每页行数:',
    'settings.auto_connect': '启动时自动连接',
    'settings.restore_tabs': '恢复上次打开的标签',
    'settings.editor_font': '编辑器字体:',
    'settings.font_size': '字号:',
    'settings.tab_size': 'Tab 缩进:',
    'settings.auto_complete': '启用 SQL 自动补全',
    'settings.auto_pair': '自动配对括号/引号',
    'settings.highlight_line': '高亮当前行',
    'settings.shortcuts_hint': '双击快捷键可修改:',
    'settings.shortcut_feature': '功能',
    'settings.shortcut_key': '快捷键',
    'settings.reset_shortcuts': '恢复默认',
    'settings.log': '日志',
    'settings.log_level': '日志级别:',
    'settings.performance': '性能',
    'settings.query_timeout': '查询超时:',
    'settings.max_rows': '结果集最大行数:',
    'settings.timeout_suffix': ' 秒 (0=无限制)',
    'settings.cache': '缓存',
    'settings.clear_history': '清除查询历史缓存',
    'settings.reset_all': '重置所有设置',
    'settings.high_dpi': '界面缩放:',
    'settings.high_dpi_auto': '自动（由系统 / Qt6 High-DPI 控制）',
    'settings.high_dpi_note': ('Qt6 默认启用 High-DPI 自动缩放：界面缩放由操作系统'
                               '显示设置控制；本版本不提供应用内覆盖，避免设置'
                               '看似生效实际无效。'),
    'settings.ok': '确定',
    'settings.cancel': '取消',
    'settings.apply': '应用',
    'settings.reset_confirm': '重置所有设置为默认值？',
    'settings.reset_done': '已重置',
    'settings.clear_confirm': '清除所有查询历史？',
    'settings.clear_done': '已清除',
    # ---------- 数据编辑器（已有 key 保留） ----------
    'data_editor.pending': '待提交: {m} 修改, {n} 新增, {d} 删除',
    'data_editor.commit': '提交',
    'data_editor.revert': '撤销',
    'data_editor.add_row': '新增行',
    'data_editor.del_row': '删除行',
    'data_editor.page_size': '每页',
    # ---------- 连接分组 / 对象树 / 备份 / 参数化（新增功能） ----------
    'conn.group': '分组:',
    'conn.color': '颜色:',
    'conn.group_placeholder': '选择已有分组，或直接输入新分组（可空）',
    'conn.group_tooltip': '常用环境：开发 / 测试 / 预发布 / 生产；可直接输入自定义分组',
    'conn.color.none': '无',
    'conn.color.blue': '蓝色',
    'conn.color.green': '绿色',
    'conn.color.orange': '橙色',
    'conn.color.red': '红色',
    'conn.color.purple': '紫色',
    'conn.group.development': '开发',
    'conn.group.test': '测试',
    'conn.group.staging': '预发布',
    'conn.group.production': '生产',
    'tree.all_groups': '全部分组',
    'tree.ungrouped': '未分组',
    'tree.group_filter_tip': '按连接分组筛选',
    'tree.group_expand': '展开分组',
    'tree.group_collapse': '折叠分组',
    'tree.group_only': '只看此分组',
    'tree.group_copy': '复制分组名',
    'tree.batch_delete': '批量删除 {n} 张表…',
    'tree.batch_select': '批量生成 SELECT（{n} 张表）',
    'tree.batch_copy': '复制 {n} 个表名',
    'tree.batch_export': '批量导出 {n} 张表（CSV）…',
    'tree.batch_refresh': '批量刷新所选表',
    'sched.backup_group': '备份链',
    'sched.backup_data': 'data 目录:',
    'sched.backup_root': '备份根目录:',
    'sched.backup_action': '动作:',
    'sched.backup_init': '初始化新链',
    'sched.backup_incr': '追加增量到最新链',
    'sched.keep_increments': '保留增量:',
    'sched.keep_chains': '保留链数:',
    'sched.browse': '浏览...',
    'sched.segments': '{n} 段',
    'sched.chains': '{n} 条',
    'sched.seg_suffix': ' 段',
    'sched.chain_suffix': ' 条',
    'sched.data_placeholder': 'LightDB data 目录',
    'sched.root_placeholder': '留空使用工具中设置的备份根目录',
    'param.title': '参数化执行',
    'param.hint': 'SQL 使用 ? 占位（字符串/注释里的 ? 不替换）。'
                  '参数每行一个，NULL/数字/TRUE/FALSE 自动识别。',
    'param.params_label': '参数（每行一个）:',
    'param.sql_placeholder': 'SELECT * FROM users WHERE name = ? AND age > ?',
    'param.params_placeholder': 'Alice\n18',
    'param.execute': '执行',
    'param.cancel': '取消',
    'param.mismatch_title': '参数不匹配',
    'param.count': '占位符: {p}，参数: {n}',
    'action.create_default_backup_root': '新建默认备份根目录',
    'action.set_backup_root': '设置备份根目录...',
    'action.backup_center': '备份中心（增量链）...',
    'action.param_exec': '参数化执行...',
    'row.detail_title': '行详情 - 第 {n} 行',
    'row.row_info': '行号: {n} / {total}',
    'row.columns': '列数: {n}',
    'row.copy_all': '复制整行',
    'row.copy_json': '复制为 JSON',
    'row.copy_sql': '复制为 SQL 常量',
    'row.close': '关闭',
    'action.row_detail': '行详情…',
    'backup.cleanup_chains': '清理旧链…',
    'backup.cleanup_tip': '只保留最新 N 条带 manifest 的链',
    'backup.keep_chains_title': '清理旧链',
    'backup.keep_chains_prompt': '保留最新链数量:',
    'backup.cleanup_failed': '部分链删除失败:',
    'backup.cleanup_done': '已删除 {removed} 条旧链，保留最新 {keep} 条。',
    'backup.page_root': '根目录: {root}；{chains} 条链',
    'backup.page_jobs': '；{n} 个定时备份任务',
    'backup.page_open': '；双击打开备份中心',
    'sched.new_job': '新建任务',
    'sched.edit_job': '编辑任务',
    'sched.task_name': '任务名称:',
    'sched.task_type': '任务类型:',
    'sched.connection': '连接:',
    'sched.database': '数据库:',
    'sched.report': '选择报表:',
    'sched.run_sql': '执行 SQL',
    'sched.generate_report': '生成报表',
    'sched.trigger_group': '触发条件',
    'sched.trigger.once': '立即执行一次',
    'sched.trigger.interval': '间隔执行',
    'sched.trigger.daily': '每天',
    'sched.trigger.weekly': '每周',
    'sched.trigger.monthly': '每月',
    'sched.frequency': '频率:',
    'sched.time': '时间:',
    'sched.interval_seconds': '间隔:',
    'sched.seconds_suffix': ' 秒',
    'sched.week': '星期:',
    'sched.month_day': '每月第几天:',
    'sched.export_group': '导出',
    'sched.export_none': '不导出',
    'sched.format': '格式:',
    'sched.advanced': '高级',
    'sched.enabled': '启用',
    'sched.retries': '失败重试:',
    'sched.save': '保存',
    'sched.cancel': '取消',
    'sched.title': '任务调度',
    'sched.col.status': '状态',
    'sched.col.name': '名称',
    'sched.col.type': '类型',
    'sched.col.frequency': '频率',
    'sched.col.next': '下次执行',
    'sched.col.last': '上次结果',
    'sched.col.runs': '运行次数',
    'sched.tab.jobs': '任务列表',
    'sched.tab.history': '执行历史',
    'sched.new': '新建任务',
    'sched.edit': '编辑',
    'sched.delete': '删除',
    'sched.toggle': '启用/禁用',
    'sched.run_now': '立即执行',
    'sched.refresh': '刷新',
    'sched.clear_history': '清空历史',
    'sched.status.enabled': '启用',
    'sched.status.disabled': '禁用',
    'sched.type.report': '报表',
    'sched.freq.once': '一次',
    'sched.freq.interval': '每 {n} 秒',
    'sched.freq.daily': '每天 {time}',
    'sched.freq.weekly': '每{day} {time}',
    'sched.freq.monthly': '每月 {day} 号 {time}',
    'sched.weekday.mon': '周一',
    'sched.weekday.tue': '周二',
    'sched.weekday.wed': '周三',
    'sched.weekday.thu': '周四',
    'sched.weekday.fri': '周五',
    'sched.weekday.sat': '周六',
    'sched.weekday.sun': '周日',
    'sched.msg.name_required': '请填写任务名',
    'sched.msg.confirm_delete': '删除任务 {name}？',
    'sched.msg.done': '完成',
    'sched.msg.result': '状态: {status}\n行数: {rows}',
    'sched.msg.error': '错误: {error}',
    'sched.msg.clear_history': '清空执行历史？',
    'sched.msg.tip': '提示',
    'sched.msg.confirm': '确认',
    'sched.rows_suffix': ' 行',
    # ---------- 可访问性 ----------
    'a11y.main_window': 'LightDB Studio 主窗口',
    'a11y.sql_editor': 'SQL 查询编辑器（Ctrl+Enter 执行）',
    'a11y.result_table': '查询结果表格',
    'a11y.object_tree': '数据库对象浏览器',
    'a11y.toolbar': '主工具栏（导入/导出/执行等快捷操作）',
    'a11y.status': '状态栏（显示执行状态与错误信息）',
    'a11y.tabs': '查询标签页',
    'a11y.settings': '设置对话框',
}

_EN = {
    'app.title': 'LightDB Studio',
    # ---------- menus ----------
    'menu.file': '&File',
    'menu.edit': '&Edit',
    'menu.query': '&Query',
    'menu.table': '&Table',
    'menu.tools': '&Tools',
    'menu.view': '&View',
    'menu.help': '&Help',
    # ---------- actions ----------
    'action.new_connection': 'New Connection...',
    'action.check_updates': 'Check for Updates...',
    'action.new_query': 'New Query',
    'action.open_sql': 'Open SQL File...',
    'action.save_sql': 'Save SQL...',
    'action.exit': 'Exit',
    'action.close_tab': 'Close Current Tab',
    'action.format_sql': 'Format SQL',
    'action.execute': 'Execute',
    'action.execute_selection': 'Execute Selection',
    'action.execute_statement': 'Execute Current Statement',
    'action.explain': 'EXPLAIN',
    'action.query_history': 'Query History',
    'action.sql_snippets': 'SQL Snippets',
    'action.design_table': 'Design Current Table...',
    'action.import_table': 'Import Current Table...',
    'action.export_table': 'Export Current Table...',
    'action.delete_table': 'Delete Current Table...',
    'action.shortcut_help': 'Keyboard Shortcuts...',
    'category.manage': 'Open Manager…',
    'menu.utilities': 'Utilities',
    'action.toolbox': 'Developer Toolbox...',
    'action.generate_uuid': 'Generate UUID & Copy',
    'action.open_logs': 'Open Logs Folder',
    'action.password_gen': 'Password Generator...',
    'action.regex_test': 'Regex Tester...',
    'action.base_convert': 'Base Converter...',
    'action.port_check': 'Port Connectivity...',
    'action.sql_param': 'SQL Parameterizer...',
    'toolbox.title': 'Developer Toolbox',
    'action.cancel_query': 'Cancel Current Query',
    'action.cancel_query_tip': ('Cancel the running background query '
                                '(KILL the connection)'),
    'action.profiler': 'Profile Query',
    'action.query_builder': 'Query Builder...',
    'action.chart': 'Chart...',
    'action.export_result_csv': 'Export Current Result as CSV...',
    'action.new_table': 'New Table...',
    'action.edit_data': 'Edit Current Table Data',
    'action.db_compare': 'Compare Databases...',
    'action.er_diagram': 'ER Diagram...',
    'action.refresh_tree': 'Refresh Object Browser',
    'action.toggle_tools': 'Show/Hide Tools Panel',
    'action.review': '📊 SQL Review...',
    'action.submit_review': '📤 Submit Review',
    'action.lineage': '🔗 Data Lineage...',
    'action.snapshot': '📸 Snapshots / Clone...',
    'action.migration': '🚚 Database Migration...',
    'action.ai_chat': '🤖 AI Chat',
    'action.collab': '💬 Collaboration',
    'action.perf_monitor': '📊 Performance Monitor',
    'action.data_quality': '🔍 Data Quality Check',
    'action.quality_v2': '📈 Data Quality 2.0',
    'action.health': '💚 Health Check',
    'action.alerts': '🔔 Smart Alerts',
    'action.scheduler': '⏰ Task Scheduler',
    'action.assets': '📊 Data Assets',
    'action.data_map': '🗺 Data Map',
    'action.reports': '📋 Reports',
    'action.masking': '🔒 Masking Rules',
    'action.team_config': '👥 Team Config',
    'action.cloud_sync': '☁️ Cloud Sync',
    'action.plugins': '🧩 Plugins',
    'action.audit': '📜 Audit Log',
    'action.settings': '⚙️ Settings...',
    'action.about': 'About',
    'action.import': 'Import',
    'action.export': 'Export',
    # ---------- toolbar ----------
    'toolbar.title': 'Main Toolbar',
    'toolbar.connect': '🔌 Connect',
    'toolbar.query': '📝 Query',
    'toolbar.execute': '▶ Execute',
    'toolbar.explain': '📊 EXPLAIN',
    'toolbar.new_table': '➕ New Table',
    'toolbar.edit_data': '✏ Edit Data',
    'toolbar.import': '📥 Import',
    'toolbar.export': '📤 Export',
    'toolbar.refresh': '🔄 Refresh',
    # ---------- tabs ----------
    'tab.query': 'Query',
    'tab.history': 'History',
    'tab.snippets': 'Snippets',
    'tab.ai': 'AI',
    'tab.agent': 'Agent',
    'tab.collab': 'Collaboration',
    'tab.catalog': 'Catalog',
    'tab.tools': 'Tools',
    'tab.object_browser': 'Object Browser',
    # ---------- status ----------
    'status.ready': 'Ready',
    'status.executing': 'Executing...',
    'status.connected': 'Connected',
    'status.disconnected': 'Disconnected',
    # ---------- editor/result empty ----------
    'editor.empty_hint': '-- Type SQL here, Ctrl+Enter to execute',
    'result.rows': '{n} row(s) returned',
    'result.affected': '{n} row(s) affected',
    'result.empty': 'Query results will appear here',
    # ---------- settings ----------
    'settings.title': 'Settings',
    'settings.tab.general': 'General',
    'settings.tab.editor': 'Editor',
    'settings.tab.shortcuts': 'Shortcuts',
    'settings.tab.advanced': 'Advanced',
    'settings.theme': 'Theme:',
    'settings.language': 'Language:',
    'settings.page_size': 'Default page size:',
    'settings.auto_connect': 'Auto-connect on startup',
    'settings.restore_tabs': 'Restore tabs from last session',
    'settings.editor_font': 'Editor font:',
    'settings.font_size': 'Font size:',
    'settings.tab_size': 'Tab size:',
    'settings.auto_complete': 'Enable SQL auto-completion',
    'settings.auto_pair': 'Auto-pair brackets/quotes',
    'settings.highlight_line': 'Highlight current line',
    'settings.shortcuts_hint': 'Double-click a shortcut to edit:',
    'settings.shortcut_feature': 'Feature',
    'settings.shortcut_key': 'Shortcut',
    'settings.reset_shortcuts': 'Reset Defaults',
    'settings.log': 'Logging',
    'settings.log_level': 'Log level:',
    'settings.performance': 'Performance',
    'settings.query_timeout': 'Query timeout:',
    'settings.max_rows': 'Max result rows:',
    'settings.timeout_suffix': ' s (0 = unlimited)',
    'settings.cache': 'Cache',
    'settings.clear_history': 'Clear query history cache',
    'settings.reset_all': 'Reset all settings',
    'settings.high_dpi': 'UI scale:',
    'settings.high_dpi_auto': 'Auto (controlled by system / Qt6 High-DPI)',
    'settings.high_dpi_note': ('Qt6 enables High-DPI scaling automatically; the '
                               'scale is controlled by the OS display settings. '
                               'This build does not override it in-app, so the '
                               'option is never silently ineffective.'),
    'settings.ok': 'OK',
    'settings.cancel': 'Cancel',
    'settings.apply': 'Apply',
    'settings.reset_confirm': 'Reset all settings to defaults?',
    'settings.reset_done': 'Settings reset',
    'settings.clear_confirm': 'Clear all query history?',
    'settings.clear_done': 'History cleared',
    # ---------- data editor (existing keys kept) ----------
    'data_editor.pending': 'Pending: {m} modified, {n} new, {d} deleted',
    'data_editor.commit': 'Commit',
    'data_editor.revert': 'Revert',
    'data_editor.add_row': 'Add Row',
    'data_editor.del_row': 'Delete Row',
    'data_editor.page_size': 'Page',
    # ---------- connection groups / tree / backup / params ----------
    'conn.group': 'Group:',
    'conn.color': 'Color:',
    'conn.group_placeholder': 'Pick an existing group or type a new one (optional)',
    'conn.group_tooltip': 'Common environments: Development / Test / Staging / Production; custom values allowed',
    'conn.color.none': 'None',
    'conn.color.blue': 'Blue',
    'conn.color.green': 'Green',
    'conn.color.orange': 'Orange',
    'conn.color.red': 'Red',
    'conn.color.purple': 'Purple',
    'conn.group.development': 'Development',
    'conn.group.test': 'Test',
    'conn.group.staging': 'Staging',
    'conn.group.production': 'Production',
    'tree.all_groups': 'All groups',
    'tree.ungrouped': 'Ungrouped',
    'tree.group_filter_tip': 'Filter by connection group',
    'tree.group_expand': 'Expand group',
    'tree.group_collapse': 'Collapse group',
    'tree.group_only': 'Show this group only',
    'tree.group_copy': 'Copy group name',
    'tree.batch_delete': 'Delete {n} tables…',
    'tree.batch_select': 'Generate SELECT ({n} tables)',
    'tree.batch_copy': 'Copy {n} table names',
    'tree.batch_export': 'Export {n} tables (CSV)…',
    'tree.batch_refresh': 'Refresh selected tables',
    'sched.backup_group': 'Backup chain',
    'sched.backup_data': 'Data directory:',
    'sched.backup_root': 'Backup root:',
    'sched.backup_action': 'Action:',
    'sched.backup_init': 'Initialize new chain',
    'sched.backup_incr': 'Append to latest chain',
    'sched.keep_increments': 'Keep increments:',
    'sched.keep_chains': 'Keep chains:',
    'sched.browse': 'Browse...',
    'sched.segments': '{n} segments',
    'sched.chains': '{n} chains',
    'sched.seg_suffix': ' seg',
    'sched.chain_suffix': ' chains',
    'sched.data_placeholder': 'LightDB data directory',
    'sched.root_placeholder': 'Leave blank to use the backup root from Tools',
    'param.title': 'Parameterized Execution',
    'param.hint': 'Use ? placeholders outside strings/comments. '
                  'One parameter per line; NULL/numbers/TRUE/FALSE are detected.',
    'param.params_label': 'Parameters (one per line):',
    'param.sql_placeholder': 'SELECT * FROM users WHERE name = ? AND age > ?',
    'param.params_placeholder': 'Alice\n18',
    'param.execute': 'Execute',
    'param.cancel': 'Cancel',
    'param.mismatch_title': 'Parameter mismatch',
    'param.count': 'Placeholders: {p}, parameters: {n}',
    'action.create_default_backup_root': 'Create Default Backup Root',
    'action.set_backup_root': 'Set Backup Root...',
    'action.backup_center': 'Backup Center (Incremental)...',
    'action.param_exec': 'Parameterized Execution...',
    'row.detail_title': 'Row Detail - Row {n}',
    'row.row_info': 'Row: {n} / {total}',
    'row.columns': 'Columns: {n}',
    'row.copy_all': 'Copy Row',
    'row.copy_json': 'Copy as JSON',
    'row.copy_sql': 'Copy as SQL Literals',
    'row.close': 'Close',
    'action.row_detail': 'Row Detail…',
    'backup.cleanup_chains': 'Clean Old Chains…',
    'backup.cleanup_tip': 'Keep only the latest N chains with manifests',
    'backup.keep_chains_title': 'Clean Old Chains',
    'backup.keep_chains_prompt': 'Number of chains to keep:',
    'backup.cleanup_failed': 'Some chains could not be removed:',
    'backup.cleanup_done': 'Removed {removed} old chains; kept the latest {keep}.',
    'backup.page_root': 'Root: {root}; {chains} chains',
    'backup.page_jobs': '; {n} scheduled backup jobs',
    'backup.page_open': '; double-click to open Backup Center',
    'sched.new_job': 'New Job',
    'sched.edit_job': 'Edit Job',
    'sched.task_name': 'Name:',
    'sched.task_type': 'Type:',
    'sched.connection': 'Connection:',
    'sched.database': 'Database:',
    'sched.report': 'Report:',
    'sched.run_sql': 'Run SQL',
    'sched.generate_report': 'Generate Report',
    'sched.trigger_group': 'Trigger',
    'sched.trigger.once': 'Once',
    'sched.trigger.interval': 'Interval',
    'sched.trigger.daily': 'Daily',
    'sched.trigger.weekly': 'Weekly',
    'sched.trigger.monthly': 'Monthly',
    'sched.frequency': 'Frequency:',
    'sched.time': 'Time:',
    'sched.interval_seconds': 'Interval:',
    'sched.seconds_suffix': ' s',
    'sched.week': 'Weekday:',
    'sched.month_day': 'Day of month:',
    'sched.export_group': 'Export',
    'sched.export_none': 'Do not export',
    'sched.format': 'Format:',
    'sched.advanced': 'Advanced',
    'sched.enabled': 'Enabled',
    'sched.retries': 'Retries:',
    'sched.save': 'Save',
    'sched.cancel': 'Cancel',
    'sched.title': 'Task Scheduler',
    'sched.col.status': 'Status',
    'sched.col.name': 'Name',
    'sched.col.type': 'Type',
    'sched.col.frequency': 'Frequency',
    'sched.col.next': 'Next Run',
    'sched.col.last': 'Last Result',
    'sched.col.runs': 'Runs',
    'sched.tab.jobs': 'Jobs',
    'sched.tab.history': 'Run History',
    'sched.new': 'New Job',
    'sched.edit': 'Edit',
    'sched.delete': 'Delete',
    'sched.toggle': 'Enable/Disable',
    'sched.run_now': 'Run Now',
    'sched.refresh': 'Refresh',
    'sched.clear_history': 'Clear History',
    'sched.status.enabled': 'Enabled',
    'sched.status.disabled': 'Disabled',
    'sched.type.report': 'Report',
    'sched.freq.once': 'Once',
    'sched.freq.interval': 'Every {n} seconds',
    'sched.freq.daily': 'Daily at {time}',
    'sched.freq.weekly': 'Every {day} at {time}',
    'sched.freq.monthly': 'Day {day} each month at {time}',
    'sched.weekday.mon': 'Mon',
    'sched.weekday.tue': 'Tue',
    'sched.weekday.wed': 'Wed',
    'sched.weekday.thu': 'Thu',
    'sched.weekday.fri': 'Fri',
    'sched.weekday.sat': 'Sat',
    'sched.weekday.sun': 'Sun',
    'sched.msg.name_required': 'Job name is required',
    'sched.msg.confirm_delete': 'Delete job {name}?',
    'sched.msg.done': 'Done',
    'sched.msg.result': 'Status: {status}\nRows: {rows}',
    'sched.msg.error': 'Error: {error}',
    'sched.msg.clear_history': 'Clear run history?',
    'sched.msg.tip': 'Notice',
    'sched.msg.confirm': 'Confirm',
    'sched.rows_suffix': ' rows',
    # ---------- accessibility ----------
    'a11y.main_window': 'LightDB Studio main window',
    'a11y.sql_editor': 'SQL query editor (Ctrl+Enter to execute)',
    'a11y.result_table': 'Query result table',
    'a11y.object_tree': 'Database object browser',
    'a11y.toolbar': 'Main toolbar (import/export/execute shortcuts)',
    'a11y.status': 'Status bar (execution state and errors)',
    'a11y.tabs': 'Query tabs',
    'a11y.settings': 'Settings dialog',
}

STRINGS = {'zh_CN': _ZH, 'en_US': _EN}


class I18N:
    def __init__(self, lang='zh_CN'):
        self.lang = lang if lang in STRINGS else 'zh_CN'
        self.listeners = []
        self._missing = []
        self._format_errors = []
        self._lang_warnings = []

    # ---------- 语言 ----------

    def set_lang(self, lang) -> bool:
        with _LOCK:
            if lang not in STRINGS:
                self._lang_warnings.append(f'未知语言: {lang!r}')
                return False
            if lang == self.lang:
                return True
            self.lang = lang
            callbacks = list(self.listeners)
        for cb in callbacks:
            try:
                cb()
            except Exception as exc:                  # noqa: BLE001
                self._lang_warnings.append(f'语言变更回调失败: {exc}')
        return True

    def on_change(self, callback):
        if callable(callback):
            self.listeners.append(callback)

    def off_change(self, callback):
        try:
            self.listeners.remove(callback)
        except ValueError:
            pass

    # ---------- 查询 ----------

    def _strings(self, lang=None):
        return STRINGS.get(lang or self.lang, STRINGS['zh_CN'])

    def key_set(self, lang=None) -> set:
        return set(self._strings(lang).keys())

    def check_coverage(self) -> dict:
        base = self.key_set('zh_CN')
        report = {'base': 'zh_CN', 'languages': {}, 'ok': True}
        for lang in STRINGS:
            keys = self.key_set(lang)
            missing = sorted(base - keys)
            extra = sorted(keys - base)
            report['languages'][lang] = {'missing': missing, 'extra': extra}
            if lang != 'zh_CN' and (missing or extra):
                report['ok'] = False
        return report

    def _record_missing(self, key):
        if key not in self._missing:
            self._missing.append(key)

    def missing(self, key=None):
        """无参数：当前语言缺失 key 列表；传 key：该 key 当前语言是否缺失。"""
        if key is not None:
            return key not in self._strings()
        return sorted(self._strings().keys() ^
                      self._strings('zh_CN').keys()) or []

    def missing_keys(self):
        return self.missing()

    def reset_missing(self):
        self._missing = []
        self._format_errors = []

    def t(self, key, **kwargs):
        strings = self._strings()
        if key not in strings:
            self._record_missing(key)
            return key
        text = strings[key]
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, IndexError, ValueError) as exc:
                self._format_errors.append((key, str(exc)))
                return text
        return text

    def t_strict(self, key, **kwargs):
        strings = self._strings()
        if key not in strings:
            self._record_missing(key)
            raise KeyError(f'缺少翻译 key: {key} ({self.lang})')
        return self.t(key, **kwargs)

    def has(self, key) -> bool:
        return key in self._strings()

    def missing_report(self) -> dict:
        return {'lang': self.lang, 'missing': list(self._missing),
                'format_errors': list(self._format_errors),
                'lang_warnings': list(self._lang_warnings)}


i18n = I18N()
