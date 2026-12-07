"""静态 UI 文案的运行时英文化兜底。

历史代码里仍有大量硬编码中文 QAction/QMenu/QPushButton/QLabel。逐个改
源码成本高且容易漏；这里在英文模式下按精确文本映射翻译，中文模式不做
任何修改。只处理静态界面文案，不碰表格/树/用户数据。
"""
from __future__ import annotations

import re

from .i18n import i18n
from .text import strip_emoji

_CJK_RE = re.compile(r'[\u4e00-\u9fff]')
_PATTERNS = (
    (re.compile(r'^端口 (\d+) 已有服务监听$'),
     lambda m: f'Port {m.group(1)} is already in use'),
    (re.compile(r'^端口 (\d+) 已有服务监听'),
     lambda m: f'Port {m.group(1)} is already in use'),
    (re.compile(r'^已连接: (.+)$'),
     lambda m: f'Connected: {m.group(1)}'),
    (re.compile(r'^已断开连接: (.+)$'),
     lambda m: f'Disconnected: {m.group(1)}'),
    (re.compile(r'^非法值: (.+)$'),
     lambda m: f'Invalid value: {m.group(1)}'),
    (re.compile(r'^生成测试数据 → (.+)$'),
     lambda m: f'Generate Test Data → {m.group(1)}'),
    (re.compile(r'^编辑表 - (.+)$'),
     lambda m: f'Edit Table - {m.group(1)}'),
    (re.compile(r'^生成失败（不完整批次见错误）: (.+)$'),
     lambda m: f'Generation failed (partial batch in error): {m.group(1)}'),
    (re.compile(r'^共 (\d+) 行，当前显示 (\d+) 行$'),
     lambda m: f'Rows: {m.group(1)}, showing {m.group(2)}'),
    (re.compile(r'^导入 CSV → (.+)$'),
     lambda m: f'Import CSV → {m.group(1)}'),
    (re.compile(r'^导入 (.+) → (.+)$'),
     lambda m: f'Import {m.group(1)} → {m.group(2)}'),
    (re.compile(r'^值详情 - (.+)$'),
     lambda m: f'Value Detail - {m.group(1)}'),
    (re.compile(r'^已导出 (CSV|JSON|SQL|XLSX): (.+)$'),
     lambda m: f'Exported {m.group(1)}: {m.group(2)}'),
    (re.compile(r'^导出失败: (.+)$'),
     lambda m: f'Export failed: {m.group(1)}'),
    (re.compile(r'^查询构建器 - (.+)$'),
     lambda m: f'Query Builder - {m.group(1)}'),
    (re.compile(r'^ER 图 - (.+)$'),
     lambda m: f'ER Diagram - {m.group(1)}'),
    (re.compile(r'^已导出到:\n?(.+)$', re.S),
     lambda m: f'Exported to: {m.group(1)}'),
    (re.compile(r'^导入 (\d+) 个片段$'),
     lambda m: f'Imported {m.group(1)} snippets'),
    (re.compile(r'^CSV 有 (\d+) 列 \| 表有 (\d+) 列 \| 共 (\d+) 行待导入$'),
     lambda m: f'CSV has {m.group(1)} columns | table has {m.group(2)} | '
               f'{m.group(3)} rows to import'),
    (re.compile(r'^CSV 有 (\d+) 列，表有 (\d+) 列。.*$', re.S),
     lambda m: f'CSV has {m.group(1)} columns, table has {m.group(2)}. '
               'Map in order; extra columns ignored, missing set to NULL. '
               'Continue?'),
    (re.compile(r'^确定要清空表 (.+) 吗？$'),
     lambda m: f'Truncate table {m.group(1)}?'),
    (re.compile(r'^成功 (\d+) 行，失败 (\d+) 行$'),
     lambda m: f'{m.group(1)} succeeded, {m.group(2)} failed'),
    (re.compile(r'^已导出 (\d+) 条失败行到:\n?(.*)$', re.S),
     lambda m: f'Exported {m.group(1)} failed rows to: {m.group(2)}'),
    (re.compile(r'^已导出 (\d+) 行到:\n?(.*)$', re.S),
     lambda m: f'Exported {m.group(1)} rows to: {m.group(2)}'),
    (re.compile(r'^导出失败（不完整文件已删除）：\n?(.*)$', re.S),
     lambda m: f'Export failed (incomplete file removed): {m.group(1)}'),
    (re.compile(r'^已创建备份根目录: (.+)$'),
     lambda m: f'Created backup root: {m.group(1)}'),
    (re.compile(r'^共 (\d+) 条链；点击链名可刷新。$'),
     lambda m: f'{m.group(1)} chains; click a chain to refresh.'),
    (re.compile(r'^暂无备份链；可点“初始化基线”创建。$'),
     lambda m: 'No backup chains; click "Initialize Baseline" to create one.'),
    (re.compile(r'^链解析失败: (.+)$'),
     lambda m: f'Failed to parse chain: {m.group(1)}'),
    (re.compile(r'^预览失败: (.+)$'),
     lambda m: f'Preview failed: {m.group(1)}'),
    (re.compile(r'^预览完成（尚未触碰目标目录）$'),
     lambda m: 'Preview complete (target directory untouched)'),
    (re.compile(r'^用户取消（未执行恢复）$'),
     lambda m: 'Cancelled by user (restore not executed)'),
    (re.compile(r'^EXPLAIN 返回 (\d+) 行 / (\d+) 列$'),
     lambda m: f'EXPLAIN returned {m.group(1)} rows / {m.group(2)} columns'),
    (re.compile(r'^返回 (\d+) 行$'),
     lambda m: f'Returned {m.group(1)} rows'),
    (re.compile(r'^已保存连接: (.+)（未自动连接）$'),
     lambda m: f'Saved connection: {m.group(1)} (not connected)'),
    (re.compile(r'^已删除连接: (.+)$'),
     lambda m: f'Deleted connection: {m.group(1)}'),
    (re.compile(r'^已删除表: (.+)$'),
     lambda m: f'Deleted table: {m.group(1)}'),
    (re.compile(r'^已导出 (\d+) 个连接（含密码=(.+?)）$'),
     lambda m: f"Exported {m.group(1)} connections "
               f"(passwords={m.group(2)})"),
    (re.compile(r'^已导入 (\d+) 个连接配置（需重新连接；自动重命名 (\d+)）$'),
     lambda m: f'Imported {m.group(1)} connections '
               f'(reconnect; auto-renamed {m.group(2)})'),
    (re.compile(r'^已复制连接配置: (.+)（未自动连接）$'),
     lambda m: f'Copied connection: {m.group(1)} (not connected)'),
    (re.compile(r'^已加载 (\d+) 行$'),
     lambda m: f'Loaded {m.group(1)} rows'),
    (re.compile(r'^已加载全部 (\d+) 行$'),
     lambda m: f'Loaded all {m.group(1)} rows'),
    (re.compile(r'^完成 \((\d+(?:\.\d+)?) ms\)$'),
     lambda m: f'Done ({m.group(1)} ms)'),
    (re.compile(r'^已恢复 (\d+) 个查询页$'),
     lambda m: f'Restored {m.group(1)} query tabs'),
    (re.compile(r'^已在新建查询页填入 SQL（(\d+) 字符）$'),
     lambda m: f'Inserted SQL into a new query tab ({m.group(1)} chars)'),
    (re.compile(r'^已打开: (.+)$'),
     lambda m: f'Opened: {m.group(1)}'),
    (re.compile(r'^已保存: (.+)$'),
     lambda m: f'Saved: {m.group(1)}'),
    (re.compile(r'^当前环境: (.+)$'),
     lambda m: f'Current environment: {m.group(1)}'),
    (re.compile(r'^主题已切换: (.+)$'),
     lambda m: f'Theme switched: {m.group(1)}'),
    (re.compile(r'^已插入示例：(.+)$'),
     lambda m: f'Inserted example: {m.group(1)}'),
    (re.compile(r'^打开日志目录失败: (.+)$'),
     lambda m: f'Failed to open log directory: {m.group(1)}'),
    (re.compile(r'^最近连接不存在: (.+)$'),
     lambda m: f'Recent connection not found: {m.group(1)}'),
    (re.compile(r'^已取消（(.+)）$'),
     lambda m: f"Cancelled ({'user' if m.group(1) == '用户' else m.group(1)})"),
    (re.compile(r'^正在取消（(.+)）：(.*)$'),
     lambda m: f'Cancelling ({m.group(1)}): {m.group(2)}'),
    (re.compile(r'^执行中…（可点 查询 → 取消当前查询 取消）$'),
     lambda m: 'Executing... (Query → Cancel Current Query)'),
    (re.compile(r'^未选中 SQL$'), lambda m: 'No SQL selected'),
    (re.compile(r'^读取表失败: (.+)$'),
     lambda m: f'Failed to read tables: {m.group(1)}'),
    (re.compile(r'^加载更多失败: (.+)$'),
     lambda m: f'Failed to load more: {m.group(1)}'),
    (re.compile(r'^加载失败: (.+)$'),
     lambda m: f'Load failed: {m.group(1)}'),
    (re.compile(r'^保存失败: (.+)$'),
     lambda m: f'Save failed: {m.group(1)}'),
    (re.compile(r'^导入失败: (.+)$'),
     lambda m: f'Import failed: {m.group(1)}'),
    (re.compile(r'^打开失败: (.+)$'),
     lambda m: f'Open failed: {m.group(1)}'),
    (re.compile(r'^读取失败: (.+)$'),
     lambda m: f'Read failed: {m.group(1)}'),
    (re.compile(r'^连接失败: (.+)$'),
     lambda m: f'Connection failed: {m.group(1)}'),
    (re.compile(r'^执行失败: (.+)$'),
     lambda m: f'Execution failed: {m.group(1)}'),
    (re.compile(r'^错误: (.+)$'),
     lambda m: f'Error: {m.group(1)}'),
    (re.compile(r'^失败: (.+)$'),
     lambda m: f'Failed: {m.group(1)}'),
    (re.compile(r'^已刷新 (\d+) 个连接$'),
     lambda m: f'Refreshed {m.group(1)} connections'),
    (re.compile(r'^已复制: (.+)$'),
     lambda m: f'Copied: {m.group(1)}'),
    (re.compile(r'^已复制表名: (.+)$'),
     lambda m: f'Copied table name: {m.group(1)}'),
    (re.compile(r'^已批量导出 (\d+) 张表到 (.+)$'),
     lambda m: f'Exported {m.group(1)} tables to {m.group(2)}'),
    (re.compile(r'^已批量删除 (\d+) 张表$'),
     lambda m: f'Deleted {m.group(1)} tables'),
    (re.compile(r'^已扫描 (\d+) 张表$'),
     lambda m: f'Scanned {m.group(1)} tables'),
    (re.compile(r'^已导入 (\d+) 个片段$'),
     lambda m: f'Imported {m.group(1)} snippets'),
    (re.compile(r'^查询返回 (\d+) 行$'),
     lambda m: f'Query returned {m.group(1)} rows'),
    (re.compile(r'^影响 (\d+) 行$'),
     lambda m: f'Affected {m.group(1)} rows'),
    (re.compile(r'^显示 (\d+) / (\d+) 条$'),
     lambda m: f'Showing {m.group(1)} / {m.group(2)} records'),
    (re.compile(r'^显示 (\d+)/(\d+) 行$'),
     lambda m: f'Showing {m.group(1)}/{m.group(2)} rows'),
    (re.compile(r'^无匹配行（共 (\d+) 行）$'),
     lambda m: f'No matching rows (total {m.group(1)})'),
    (re.compile(r'^(\d+) 条记录$'),
     lambda m: f'{m.group(1)} records'),
    (re.compile(r'^定时: (启用|关闭) \| 到期: (是|否) \| 上次: (.+) '
                r'\| 间隔: (\d+) 分钟 \| 保留: (\d+) / (\d+) 天$'),
     lambda m: (
         f"Schedule: {'enabled' if m.group(1) == '启用' else 'disabled'}"
         f" | Due: {'yes' if m.group(2) == '是' else 'no'}"
         f" | Last: {'never' if m.group(3) == '从未' else m.group(3)}"
         f' | Every {m.group(4)} min'
         f' | Keep {m.group(5)} / {m.group(6)} days')),
    (re.compile(r'^X=(.+) \| Y=(.+) \| 聚合=(.+) '
                r'\| (\d+) 个分类 / (\d+) 个数据点$'),
     lambda m: (f'X={m.group(1)} | Y={m.group(2)} | '
                f'Aggregation={m.group(3)} | '
                f'{m.group(4)} categories / {m.group(5)} points')),
    (re.compile(r'^已释放$'), lambda m: 'Released'),
    (re.compile(r'^已拉取 (\d+) 个样本（缺失指标显示 —）$'),
     lambda m: f'Fetched {m.group(1)} samples (missing metrics show —)'),
    (re.compile(r'^已根据内置敏感模式生成 (\d+) 条规则（含之前规则）$'),
     lambda m: f'Generated {m.group(1)} rules from built-in patterns '
               '(including previous rules)'),
    (re.compile(r'^已添加默认规则$'), lambda m: 'Default rules added'),
    (re.compile(r'^(\d+) 张表；双击打开数据$'),
     lambda m: f'{m.group(1)} tables; double-click to open data'),
    (re.compile(r'^(\d+) 张表 · 双击打开数据$'),
     lambda m: f'{m.group(1)} tables · double-click to open data'),
    (re.compile(r'^当前连接库：(\d+) 张表（未获取到表结构，仍可生成）$'),
     lambda m: f'Current schema: {m.group(1)} tables '
               '(schema unavailable; generation still allowed)'),
    (re.compile(r'^(\d+) 张表；双击打开当前库 ER 图$'),
     lambda m: f'{m.group(1)} tables; double-click to open the ER diagram'),
    (re.compile(r'^(\d+) 个报表模板；双击打开报表构建器$'),
     lambda m: f'{m.group(1)} report templates; double-click to open Report Builder'),
    (re.compile(r'^(\d+) 个计划任务；双击打开调度面板$'),
     lambda m: f'{m.group(1)} scheduled jobs; double-click to open Task Scheduler'),
    (re.compile(r'^删除报表 \'(.+)\'？$'),
     lambda m: f'Delete report {m.group(1)}?'),
    (re.compile(r'^参数: (\d+) 个 \?$'),
     lambda m: f'Parameters: {m.group(1)} (?)'),
    (re.compile(r'^第 (\d+) 个 \? 参数$'),
     lambda m: f'Parameter {m.group(1)} (?)'),
    (re.compile(r'^参数 (\d+):$'),
     lambda m: f'Parameter {m.group(1)}:'),
    (re.compile(r'^非法正则: (.+)$'),
     lambda m: f'Invalid regex: {m.group(1)}'),
    (re.compile(r'^替换失败: (.+)$'),
     lambda m: f'Replace failed: {m.group(1)}'),

    (re.compile(r'^检测到本机 (.+) 有服务，已自动填入端口；可直接点「测试连接」$'),
     lambda m: f'Detected a service at {m.group(1)}; port filled. '
               'Click "Test Connection".'),
    (re.compile(r'^LightDB（本机）当前将连接.*$', re.S),
     lambda m: 'LightDB (local) will connect to the configured host/port. '
               'If the local server is not running, start it with '
               'python -m lightdb.main --mode single.'),
    (re.compile(r'^SSL 已启用，但证书状态异常：(.*)$', re.S),
     lambda m: f'SSL enabled, but certificate issues: {m.group(1)}'),
)

ZH_EN = {
    # common dialog chrome
    '确定': 'OK',
    '取消': 'Cancel',
    '保存': 'Save',
    '应用': 'Apply',
    '关闭': 'Close',
    '提示': 'Notice',
    '确认': 'Confirm',
    '错误': 'Error',
    '完成': 'Done',
    '是': 'Yes',
    '否': 'No',
    '显示': 'Show',
    '隐藏': 'Hide',
    '浏览...': 'Browse...',
    '刷新': 'Refresh',
    '清空': 'Clear',
    '未连接': 'Disconnected',
    '就绪': 'Ready',
    # connection dialog
    '连接到 LightDB': 'Connect to LightDB',
    '数据库类型:': 'Database Type:',
    '连接名称:': 'Connection Name:',
    '分组:': 'Group:',
    '颜色:': 'Color:',
    '主机:': 'Host:',
    '端口:': 'Port:',
    '用户名:': 'User:',
    '密码:': 'Password:',
    '数据库:': 'Database:',
    '默认库:': 'Default Database:',
    '字符集:': 'Charset:',
    '启用 SSL': 'Enable SSL',
    '测试连接': 'Test Connection',
    '保存后立即连接': 'Connect After Save',
    '例如: 本地开发库': 'e.g. Local development',
    '（可空）': '(optional)',
    '（可选）': '(optional)',
    'CA 证书路径（可选）': 'CA certificate path (optional)',
    'CA 证书:': 'CA Certificate:',
    '客户端证书（可选）': 'Client certificate (optional)',
    '客户端证书:': 'Client Certificate:',
    '客户端私钥（可选）': 'Client key (optional)',
    '客户端私钥:': 'Client Key:',
    'SSH 主机:': 'SSH Host:',
    'SSH 端口:': 'SSH Port:',
    'SSH 用户:': 'SSH User:',
    'SSH 密码:': 'SSH Password:',
    'SSH 私钥:': 'SSH Key:',
    '远程库主机:': 'Remote Host:',
    '远程库端口:': 'Remote Port:',
    'SSH 隧道未启用（paramiko 可用，勾选后配置转发）。':
        'SSH tunnel disabled (paramiko available; enable to configure forwarding).',
    '使用 SSH 隧道': 'Use SSH Tunnel',
    '显示': 'Show',
    '隐藏': 'Hide',
    '显示/隐藏口令（只影响本对话框显示）':
        'Show / hide password (this dialog only)',
    '连接配置错误': 'Connection configuration error',
    'SSL 配置错误': 'SSL configuration error',
    'SSH 配置错误': 'SSH configuration error',
    '请填写连接名称': 'Connection name is required',
    '主机和用户名不能为空': 'Host and user are required',
    '测试中...': 'Testing...',
    '端口 {} 已有服务监听': 'Port {} is already in use',
    'SSL 未启用。': 'SSL is disabled.',
    'SSL 已启用；证书文件存在可读。':
        'SSL enabled; certificate files are readable.',
    'SSL 已启用（未指定 CA/客户端证书，使用驱动默认校验）。':
        'SSL enabled (no CA/client cert; using driver defaults).',
    # table designer
    '表名:': 'Table Name:',
    '例如: users': 'e.g. users',
    '预览 SQL': 'Preview SQL',
    'SQL 预览:': 'SQL Preview:',
    'AUTO_INCREMENT 起始值:': 'AUTO_INCREMENT start:',
    '末尾': 'End',
    '新增列位置：末尾 / FIRST / AFTER 已有列':
        'Column position: End / FIRST / AFTER existing column',
    '请先选择要删除的列': 'Select a column to delete first',
    '待执行 ALTER（保存前会二次确认）':
        'Pending ALTER (confirmation before save)',
    '（无自增信息）': '(no auto-increment info)',
    '创建失败': 'Create Failed',
    '成功': 'Success',
    '表已创建': 'Table created',
    '无法保存修改': 'Cannot Save Changes',
    '添加列': 'Add Column',
    '删除列': 'Delete Column',
    '上移': 'Move Up',
    '下移': 'Move Down',
    '创建表': 'Create Table',
    '新建表 - 表设计器': 'New Table - Table Designer',
    'LightDB (本机)': 'LightDB (local)',
    'LightDB（本机）': 'LightDB (local)',
    '其它 MySQL 兼容': 'Other MySQL-compatible',
    '其它 MySQL 兼容（PolarDB/TiDB 等）':
        'Other MySQL-compatible (PolarDB/TiDB, etc.)',
    'PostgreSQL（暂不支持）': 'PostgreSQL (not supported)',
    'Oracle（暂不支持）': 'Oracle (not supported)',
    'SQLite（暂不支持）': 'SQLite (not supported)',
    'MariaDB': 'MariaDB',
    'PostgreSQL': 'PostgreSQL',
    'Oracle': 'Oracle',
    'SQLite': 'SQLite',
    '列': 'Column',
    '列名': 'Column',
    '类型': 'Type',
    '策略': 'Strategy',
    '长度': 'Length',
    '主键': 'PK',
    '非空': 'Not Null',
    '唯一': 'Unique',
    '自增': 'Auto Increment',
    '默认值': 'Default',
    '位置': 'Position',
    # data editor
    '整数 或 NULL': 'Integer or NULL',
    '数值 或 NULL': 'Numeric or NULL',
    'JSON（如 {"a": 1}）或 NULL': 'JSON (e.g. {"a": 1}) or NULL',
    '生成测试数据...': 'Generate Test Data...',
    '每页:': 'Page size:',
    '加载失败': 'Load Failed',
    '请先选中要删除的行': 'Select rows to delete first',
    '没有待提交的修改': 'No pending changes',
    '放弃所有未提交的修改？': 'Discard all uncommitted changes?',
    '行数:': 'Rows:',
    'NULL 比例:': 'NULL ratio:',
    '随机种子:': 'Random seed:',
    '每批行数:': 'Batch size:',
    '列策略（逐列选择；默认按类型推断）:':
        'Column strategy (per column; default inferred by type):',
    '预览（前 20 行；确认后才写入数据库）:':
        'Preview (first 20 rows; written only after confirmation):',
    '刷新预览': 'Refresh Preview',
    '生成并写入（需确认）': 'Generate and Write (confirm first)',
    '行数为 0，没有可生成的数据': 'Row count is 0; nothing to generate',
    # result table
    '加载更多': 'Load More',
    '加载中…': 'Loading…',
    '过滤:': 'Filter:',
    '全部列': 'All columns',
    '区分大小写': 'Case sensitive',
    '清空': 'Clear',
    '无匹配行': 'No matching rows',
    '错误': 'Error',
    '复制错误': 'Copy Error',
    '双击单元格查看完整值；右键可复制/过滤/导出':
        'Double-click a cell for full value; right-click to copy/filter/export',
    '继续取下一批结果（不重新执行完整查询）':
        'Fetch the next batch without re-running the query',
    '清空过滤条件，恢复全部行': 'Clear filters and show all rows',
    '把完整错误文本复制到剪贴板': 'Copy the full error text',
    '列可见性': 'Column Visibility',
    '显示全部': 'Show All',
    '恢复默认': 'Reset Defaults',
    '复制值': 'Copy Value',
    '复制 SQL 常量': 'Copy SQL Literal',
    '美化 JSON': 'Pretty JSON',
    '仅当值是合法 JSON 时可用': 'Enabled only for valid JSON',
    '关闭': 'Close',
    '导出选中行': 'Export Selected Rows',
    '未选择行': 'No rows selected',
    '导出失败': 'Export Failed',
    '列统计': 'Column Statistics',
    '清除本列值筛选': 'Clear this column filter',
    '复制单元格/选中块（无表头）': 'Copy Cells / Selection (no header)',
    '复制选中块（含表头）': 'Copy Selection (with header)',
    '复制为 INSERT 语句': 'Copy as INSERT',
    '复制为 CSV': 'Copy as CSV',
    '复制列名': 'Copy Column Names',
    '复制为 WHERE IN 条件': 'Copy as WHERE IN',
    '复制为 UPDATE SET 片段': 'Copy as UPDATE SET',
    '值详情…': 'Value Detail…',
    '行详情…': 'Row Detail…',
    '导出选中行 CSV…': 'Export Selected Rows as CSV…',
    '导出选中行 XLSX…': 'Export Selected Rows as XLSX…',
    '导出选中行 JSON…': 'Export Selected Rows as JSON…',
    '导出选中行 SQL INSERT…': 'Export Selected Rows as SQL INSERT…',
    '列可见性…': 'Column Visibility…',
    # import / export
    '数据文件:': 'Data File:',
    '首行是表头': 'First row is header',
    '导入前清空表': 'Truncate table before import',
    '预览（前 20 行）:': 'Preview (first 20 rows):',
    '导出失败行 CSV...': 'Export Failed Rows CSV...',
    '开始导入': 'Start Import',
    '读取失败': 'Read Failed',
    '没有可导入的数据': 'No data to import',
    '导入已取消': 'Import Cancelled',
    '完成': 'Done',
    '导入失败': 'Import Failed',
    '本次导入没有失败行': 'No failed rows in this import',
    '导出结果': 'Export Result',
    '格式:': 'Format:',
    'JSON (对象数组)': 'JSON (array of objects)',
    '保存到:': 'Save to:',
    '包含表头': 'Include header',
    'NULL 导出为空字符串': 'Export NULL as empty string',
    '导出': 'Export',
    '请填写保存路径': 'Save path is required',
    # snapshot / clone
    '快照 / 克隆': 'Snapshot / Clone',
    '创建快照': 'Create Snapshot',
    '恢复快照': 'Restore Snapshot',
    '恢复预览': 'Restore Preview',
    '删除': 'Delete',
    '保留策略 / 定时快照（无后台常驻线程）':
        'Retention / Scheduled Snapshots (no background thread)',
    '保留最新 N 个:': 'Keep latest N:',
    '删除超过:': 'Delete older than:',
    '启用定时快照': 'Enable scheduled snapshots',
    '定时:': 'Schedule:',
    '间隔:': 'Interval:',
    '名称前缀:': 'Name prefix:',
    '保存设置': 'Save Settings',
    '预览清理': 'Preview Cleanup',
    '执行清理': 'Run Cleanup',
    '运行到期检查': 'Run Due Check',
    '状态:': 'Status:',
    '快照': 'Snapshots',
    '源连接:': 'Source Connection:',
    '目标连接:': 'Target Connection:',
    '目标库已存在的同名表先删除':
        'Drop existing target tables with the same name',
    '开始克隆': 'Start Clone',
    '▶ 开始克隆': 'Start Clone',
    '↩️ 恢复快照': 'Restore Snapshot',
    '将源数据库直接克隆到另一个连接（表结构 + 数据）。':
        'Clone the source database directly to another connection '
        '(schema + data).',
    '创建数据库快照（导出为 SQL 文件），用于备份或迁移。':
        'Create a database snapshot (exported as SQL) for backup or migration.',
    '克隆': 'Clone',
    # database compare
    '数据库结构对比': 'Database Structure Compare',
    '源连接:': 'Source Connection:',
    '源库:': 'Source Database:',
    '目标连接:': 'Target Connection:',
    '目标库:': 'Target Database:',
    '开始对比': 'Start Compare',
    '可执行 SQL 预览 / 手工处理说明:':
        'Executable SQL preview / manual steps:',
    '保存 diff SQL': 'Save diff SQL',
    '执行同步': 'Run Sync',
    '安全同步（仅 CREATE）': 'Safe Sync (CREATE only)',
    '需手工处理': 'Manual action required',
    '对比失败': 'Compare Failed',
    '保存失败': 'Save Failed',
    '安全同步失败': 'Safe Sync Failed',
    # migration wizard
    '数据库迁移向导': 'Database Migration Wizard',
    '数据源类型': 'Source Type',
    'MySQL 连接': 'MySQL Connection',
    'SQLite 文件': 'SQLite File',
    '类型映射预览:': 'Type mapping preview:',
    '删除目标端已存在的同名表':
        'Drop existing target tables with the same name',
    '复制数据（取消则只迁移结构）':
        'Copy data (unchecked: schema only)',
    '批量大小:': 'Batch size:',
    '请先连接目标 LightDB': 'Connect to the target LightDB first',
    '连接失败': 'Connection Failed',
    '没有选中任何表': 'No tables selected',
    # report builder
    '报表管理': 'Report Management',
    '报表模板:': 'Report Templates:',
    '新建': 'New',
    '重命名': 'Rename',
    '报表名称:': 'Report Name:',
    '描述:': 'Description:',
    'SQL 查询（支持 :name 或 ? 参数占位符）:':
        'SQL query (supports :name or ? placeholders):',
    '预览': 'Preview',
    '图表配置...': 'Chart Settings...',
    '预览行数:': 'Preview rows:',
    '图表: 未配置': 'Chart: not configured',
    '预览结果': 'Preview Result',
    '尚未预览': 'Not previewed yet',
    '立即导出': 'Export Now',
    '历史输出': 'Output History',
    '打开目录': 'Open Folder',
    '参数错误': 'Parameter Error',
    '报表已保存': 'Report saved',
    '图表配置已应用到模板': 'Chart settings applied to template',
    # AI / Agent
    'AI: 未配置': 'AI: not configured',
    'AI: 未配置 (点击 ⚙ 配置)': 'AI: not configured (click ⚙ to configure)',
    'AI 设置': 'AI Settings',
    '清空对话': 'Clear Chat',
    '发送': 'Send',
    '插入到编辑器': 'Insert into Editor',
    '复制回答': 'Copy Answer',
    '停止': 'Stop',
    '放弃等待本次回答（后台请求可能仍在生成）':
        'Stop waiting (the background request may still be running)',
    '已复制最后一条回答': 'Copied the last answer',
    '编辑器无 SQL': 'No SQL in the editor',
    '提供商:': 'Provider:',
    '检测本机模型': 'Detect Local Models',
    '模型:': 'Model:',
    '超时(秒):': 'Timeout (s):',
    '检测到:': 'Detected:',
    'Agent 就绪': 'Agent ready',
    '诊断范围:': 'Diagnostic scope:',
    '开始诊断': 'Start Diagnostics',
    '自主诊断': 'Autonomous Diagnostics',
    '输入表名': 'Enter table name',
    '推荐索引': 'Recommend Indexes',
    '索引推荐': 'Index Recommendations',
    '请输入表名': 'Enter a table name',
    'AI SQL 助手（建表 / 存储过程 / 示例库）':
        'AI SQL Assistant (tables / procedures / examples)',
    '创建表（CREATE TABLE）': 'Create Table (CREATE TABLE)',
    '创建存储过程（CREATE PROCEDURE）':
        'Create Procedure (CREATE PROCEDURE)',
    '生成类型:': 'Generate Type:',
    '当前库上下文:': 'Current database context:',
    '需求描述:': 'Requirement:',
    '生成 SQL': 'Generate SQL',
    '插入示例': 'Insert Example',
    '预览 / 示例 SQL:': 'Preview / Example SQL:',
    '执行（需二次确认）': 'Execute (confirm required)',
    '生成中…': 'Generating…',
    '离线示例已载入（可插入编辑器或执行）。':
        'Offline example loaded (insert or execute).',
    '生成 SQL 语法校验通过；请预览后决定插入/执行。':
        'Generated SQL passed parser validation; preview then insert/execute.',
    '已发送到编辑器（未执行）。': 'Sent to editor (not executed).',
    '用户取消执行（SQL 未执行）。': 'Execution cancelled (SQL not run).',
    '已发送执行请求（由主窗口执行）。':
        'Execution request sent (handled by main window).',
    'AI 已配置：可生成 SQL（网络请求失败会显式提示）。':
        'AI configured: SQL generation available (network failures are shown).',
    # data governance
    '新建规则': 'New Rule',
    '规则名:': 'Rule Name:',
    '如: *email* 或 phone': 'e.g. *email* or phone',
    '列匹配:': 'Column Match:',
    '（自定义）': '(Custom)',
    '(自定义)': '(Custom)',
    '模板:': 'Template:',
    '正则表达式': 'Regular expression',
    '正则:': 'Regex:',
    '严重度:': 'Severity:',
    '数据质量 2.0': 'Data Quality 2.0',
    '范围:': 'Scope:',
    '整库': 'Whole database',
    '当前表': 'Current table',
    '开始检查': 'Start Check',
    '规则': 'Rules',
    '分布分析': 'Distribution Analysis',
    '导出报告': 'Export Report',
    '尚未检查': 'Not checked yet',
    '分类': 'Categories',
    '列表': 'List',
    '报告': 'Report',
    '分布': 'Distribution',
    '质量规则': 'Quality Rules',
    '自动配置': 'Auto Configure',
    '数据库健康度': 'Database Health',
    '开始体检': 'Start Health Check',
    '综合得分': 'Overall Score',
    '分类得分': 'Category Scores',
    '问题列表': 'Issues',
    '编辑告警规则': 'Edit Alert Rule',
    '新建告警规则': 'New Alert Rule',
    '指标:': 'Metric:',
    '运算符:': 'Operator:',
    '阈值:': 'Threshold:',
    '变化率:': 'Change rate:',
    '观察窗口:': 'Window:',
    '异常方法:': 'Anomaly method:',
    '敏感度:': 'Sensitivity:',
    '冷却时间:': 'Cooldown:',
    '智能告警': 'Smart Alerts',
    '当前活跃告警：': 'Active alerts:',
    '标记解决': 'Mark Resolved',
    '清理已解决': 'Clean Resolved',
    '活跃告警': 'Active Alerts',
    '历史': 'History',
    '添加默认规则': 'Add Default Rules',
    '数据脱敏规则': 'Data Masking Rules',
    '添加规则': 'Add Rule',
    '删除选中': 'Delete Selected',
    '自动识别常见敏感列': 'Auto-detect Common Sensitive Columns',
    '清空全部': 'Clear All',
    '测试': 'Test',
    '列名:': 'Column:',
    '值:': 'Value:',
    '结果:': 'Result:',
    '清空所有脱敏规则？': 'Clear all masking rules?',
    # assets / map / lineage / impact
    '数据资产报表': 'Data Assets Report',
    '概览': 'Overview',
    '按查询次数:': 'By query count:',
    '使用排行': 'Usage Ranking',
    '按行数:': 'By row count:',
    '数据量排行': 'Data Volume Ranking',
    '30 天未使用:': 'Unused for 30 days:',
    '闲置表': 'Idle Tables',
    '业务域分布': 'Business Domain Distribution',
    '无闲置表': 'No idle tables',
    '视图:': 'View:',
    '导出 PNG': 'Export PNG',
    '无数据': 'No data',
    '无血缘数据（先执行一些 SQL）':
        'No lineage data (run some SQL first)',
    '数据血缘': 'Data Lineage',
    '输入表名，如: users': 'Enter table name, e.g. users',
    '方向:': 'Direction:',
    '双向': 'Both directions',
    '只看上游': 'Upstream only',
    '只看下游': 'Downstream only',
    '层级:': 'Depth:',
    '分析': 'Analyze',
    '相关表:': 'Related tables:',
    '输入表名...': 'Enter table name...',
    '影响分析': 'Impact Analysis',
    '列名（空=表级）': 'Column (empty = table level)',
    '下游影响': 'Downstream Impact',
    '上游来源': 'Upstream Sources',
    '表:': 'Table:',
    '列:': 'Column:',
    '↩️ 恢复到选中备份': 'Restore Selected Backup',
    '每次导入前会自动备份当前配置到以下目录：':
        'The current configuration is backed up before every import:',
    '已格式化 SQL': 'Formatted SQL',
    '已打开新窗口': 'Opened a new window',
    '工具栏已更新': 'Toolbar updated',
    '未选中 SQL': 'No SQL selected',
    '当前光标处没有可执行语句': 'No executable statement at cursor',
    '请先打开表或在对象树中选择表':
        'Open a table or select one in Object Browser first',
    '当前没有正在执行的查询': 'No query is running',
    '没有可继续加载的结果': 'No more results to load',
    '已有查询正在执行，请稍后再加载更多':
        'A query is running; load more later',
    '连接不可用，无法加载更多':
        'Connection unavailable; cannot load more',
    '执行中...': 'Executing...',
    # team / cloud / plugins
    '团队配置': 'Team Configuration',
    '导出连接配置': 'Export Connection Config',
    '文件:': 'File:',
    '包含密码（需填密钥）': 'Include passwords (key required)',
    '加密密钥': 'Encryption key',
    '密钥:': 'Key:',
    '导出全部连接': 'Export All Connections',
    '导入连接配置': 'Import Connection Config',
    '导入': 'Import',
    '导入 / 导出': 'Import / Export',
    '保存当前连接为配置': 'Save Current Connection as Profile',
    '加载选中配置': 'Load Selected Profile',
    '团队配置库': 'Team Profile Library',
    '云同步 / 备份': 'Cloud Sync / Backup',
    '导出配置': 'Export Config',
    '加密密码:': 'Encryption password:',
    '包含连接密码（不推荐）':
        'Include connection passwords (not recommended)',
    '立即导出': 'Export Now',
    '导入配置': 'Import Config',
    '读取自:': 'Read from:',
    '解密密码:': 'Decryption password:',
    '覆盖现有配置': 'Overwrite existing config',
    '立即导入': 'Import Now',
    '导出 / 导入': 'Export / Import',
    '恢复到选中备份': 'Restore Selected Backup',
    '备份历史': 'Backup History',
    '插件管理': 'Plugin Manager',
    '详情:': 'Details:',
    '启用': 'Enable',
    '禁用': 'Disable',
    '重载': 'Reload',
    '打开目录': 'Open Folder',
    '安装插件': 'Install Plugin',
    # first run
    '欢迎使用 LightDB Studio': 'Welcome to LightDB Studio',
    '跳过': 'Skip',
    '上一步': 'Back',
    '下一步': 'Next',
    '复制命令': 'Copy Command',
    # toolbox
    '输入': 'Input',
    '结果': 'Result',
    '复制结果': 'Copy Result',
    '输入文本': 'Enter text',
    '算法:': 'Algorithm:',
    '哈希结果': 'Hash result',
    'Unix 时间戳，如 1700000000':
        'Unix timestamp, e.g. 1700000000',
    '时间戳:': 'Timestamp:',
    '日期时间:': 'Date time:',
    '长度:': 'Length:',
    '数量:': 'Count:',
    '大写字母 A-Z': 'Uppercase A-Z',
    '小写字母 a-z': 'Lowercase a-z',
    '数字 0-9': 'Digits 0-9',
    '符号 !@#$%^&*': 'Symbols !@#$%^&*',
    '生成结果': 'Generated result',
    '正则表达式，如 \\d{4}-\\d{2}-\\d{2}':
        'Regular expression, e.g. \\d{4}-\\d{2}-\\d{2}',
    '忽略大小写': 'Ignore case',
    '多行模式': 'Multiline',
    '待匹配文本': 'Text to match',
    '匹配结果': 'Match result',
    '输入整数，如 255': 'Enter an integer, e.g. 255',
    '数值:': 'Value:',
    '输入进制:': 'Input base:',
    '2/8/10/16 进制结果': 'Base 2/8/10/16 result',
    '超时:': 'Timeout:',
    '输入主机和端口后点击“测试连接”':
        'Enter host and port, then click "Test Connection"',
    '检测中…': 'Checking…',
    'SQL 模板（用 ? 作为占位符）':
        'SQL template (use ? as placeholder)',
    '参数（每行一个，NULL/数字会自动识别）':
        'Parameters (one per line; NULL/numbers auto-detected)',
    '字面量 SQL / Python 参数元组':
        'Literal SQL / Python parameter tuple',
    # chart
    '数据图表': 'Data Chart',
    '图表类型:': 'Chart type:',
    'X 轴:': 'X axis:',
    '聚合:': 'Aggregation:',
    '标题:': 'Title:',
    '图表标题（可选）': 'Chart title (optional)',
    'Y 轴（数值列，可多选）': 'Y axis (numeric columns, multi-select)',
    '导出 SVG': 'Export SVG',
    '保存配置': 'Save Config',
    '加载配置': 'Load Config',
    '非数值列，不能作为 Y 轴':
        'Non-numeric column cannot be used as Y axis',
    # ER
    '手工登记关系': 'Register Relationship',
    '从表:': 'From table:',
    '到表:': 'To table:',
    '请选择两端的表和列': 'Select tables and columns on both sides',
    '关系两端不能是同一列': 'Both ends cannot be the same column',
    '布局:': 'Layout:',
    '圆形': 'Circular',
    '网格': 'Grid',
    '力导向': 'Force-directed',
    '关系来源: -': 'Relationship source: -',
    '手工关系': 'Manual Relationship',
    '删除关系': 'Delete Relationship',
    '没有可登记关系的表': 'No tables available for relationships',
    '没有手工登记的关系': 'No manually registered relationships',
    # snippets
    '编辑片段': 'Edit Snippet',
    '新建片段': 'New Snippet',
    '名称:': 'Name:',
    '查询': 'Query',
    '高级': 'Advanced',
    '事务': 'Transaction',
    '通用': 'General',
    '分类:': 'Category:',
    '逗号分隔，如: select,where': 'Comma-separated, e.g. select,where',
    'SQL 内容:': 'SQL:',
    '搜索片段...': 'Search snippets...',
    '导入片段': 'Import Snippets',
    '导出片段': 'Export Snippets',
    '请填写名称': 'Name is required',
    '内置片段无法编辑，请另存为新片段':
        'Built-in snippets cannot be edited; save as a new snippet',
    '内置片段无法删除': 'Built-in snippets cannot be deleted',
    '已导出到:': 'Exported to:',
    # command palette / shortcut help
    '命令面板': 'Command Palette',
    '输入命令、表名或分类…': 'Type a command, table name, or category…',
    '↑/↓ 选择，Enter 执行，Esc 关闭':
        '↑/↓ to select, Enter to run, Esc to close',
    '快捷键速查': 'Keyboard Shortcuts',
    '可在 设置 → 快捷键 中修改；编辑器内快捷键以焦点控件为准。':
        'Change in Settings → Shortcuts; editor shortcuts depend on focus.',
    '功能': 'Feature',
    '快捷键': 'Shortcut',
    '配置为空': 'Configuration is empty',
    '加载成功': 'Loaded',
    # production panel
    '状态文件:': 'State file:',
    '刷新复制状态': 'Refresh Replication Status',
    '点击“刷新复制状态”': 'Click "Refresh Replication Status"',
    '字段': 'Field',
    '值': 'Value',
    '未配置复制': 'Replication not configured',
    '拉取指标': 'Fetch Metrics',
    '输入 metrics URL 后拉取': 'Enter a metrics URL then fetch',
    '指标': 'Metric',
    '原始文本（截断）：': 'Raw text (truncated):',
    '未配置 metrics URL（可设置 LIGHTDB_METRICS_URL）':
        'Metrics URL not configured (set LIGHTDB_METRICS_URL)',
    '要备份/恢复的 data 目录': 'Data directory to back up / restore',
    '快照输出目录': 'Snapshot output directory',
    '仅单表快照（可选）': 'Single-table snapshot (optional)',
    '在线热备（--online）': 'Online hot backup (--online)',
    '--force（覆盖/危险）': '--force (overwrite / dangerous)',
    '二进制快照备份': 'Binary Snapshot Backup',
    '快照目录（恢复前需二次确认）':
        'Snapshot directory (confirmation required before restore)',
    '恢复（需确认）': 'Restore (confirm required)',
    '快照 CLI 结果会显示在这里':
        'Snapshot CLI output will appear here',
    '恢复需要快照目录与 data-dir':
        'Restore requires a snapshot directory and data-dir',
    '用户取消恢复（未执行）': 'Restore cancelled (not executed)',
    '生产化能力：复制 / 指标 / 快照':
        'Production: Replication / Metrics / Snapshot',
    '复制状态': 'Replication Status',
    '指标摘要': 'Metrics Summary',
    '快照备份/恢复': 'Snapshot Backup / Restore',
    # catalog
    '业务名称，如：用户基本信息表':
        'Business name, e.g. User Basic Info',
    '业务名称:': 'Business Name:',
    '表用途说明...': 'Table description...',
    '数据负责人，如：张三': 'Data owner, e.g. Zhang San',
    '负责人:': 'Owner:',
    '业务域:': 'Business Domain:',
    '标签:': 'Tags:',
    '逗号分隔，如: 核心, 高频, 报表':
        'Comma-separated, e.g. core, high-frequency, reporting',
    '重新扫描元数据': 'Rescan Metadata',
    '全部': 'All',
    '列信息': 'Columns',
    '常用查询': 'Common Queries',
    '编辑元数据': 'Edit Metadata',
    '跳转到表': 'Go to Table',
    '影响分析': 'Impact Analysis',
    '元数据已保存': 'Metadata saved',
    '扫描失败': 'Scan Failed',
    # audit viewer
    '审计日志查看器': 'Audit Log Viewer',
    '用户:': 'User:',
    '操作:': 'Action:',
    'SQL 关键字:': 'SQL keyword:',
    '搜索 SQL 内容...': 'Search SQL content...',
    '仅显示失败': 'Failures only',
    '过滤': 'Filter',
    '清空条件': 'Clear Filters',
    '加载审计日志': 'Load Audit Log',
    '导出为 CSV': 'Export as CSV',
    '导出为 HTML': 'Export as HTML',
    '条记录': 'records',
    '详情:': 'Details:',
    # environment bar
    '切换环境': 'Switch Environment',
    '▼ 切换环境': 'Switch Environment',
    '未选择环境': 'No environment selected',
    '● 未选择环境': 'No environment selected',
    '新建': 'New',
    '环境管理': 'Environment Manager',
    '环境列表:': 'Environments:',
    '显示名:': 'Display name:',
    '如 🛠 🧪 ⚙️ 🚨': 'e.g. 🛠 🧪 ⚙️ 🚨',
    '图标:': 'Icon:',
    '预设:': 'Preset:',
    '危险环境（写操作二次确认）':
        'Dangerous environment (confirm writes)',
    '只读（禁止写操作）': 'Read-only (writes blocked)',
    '保存修改': 'Save Changes',
    '已保存': 'Saved',
    # collaboration / review
    '共享会话': 'Shared Sessions',
    '如：2025 Q1 数据修复': 'e.g. 2025 Q1 data repair',
    '会话名称:': 'Session Name:',
    '拥有者:': 'Owner:',
    '只读（协作者无法修改 SQL）':
        'Read-only (collaborators cannot edit SQL)',
    '初始 SQL:': 'Initial SQL:',
    '创建': 'Create',
    '新建共享': 'New Shared Session',
    '评论:': 'Comments:',
    '添加评论... @提及用 @name': 'Add comment... mention with @name',
    '已导入': 'Imported',
    '提交 SQL 审查': 'Submit SQL for Review',
    '简述变更内容，如: 修复用户表索引':
        'Briefly describe the change, e.g. fix users index',
    '标题:': 'Title:',
    '变更原因 / 影响范围 / 回滚方案':
        'Reason / impact / rollback plan',
    '说明:': 'Description:',
    'SQL 内容:': 'SQL:',
    'SQL 详情:': 'SQL Details:',
    '批准': 'Approve',
    '拒绝': 'Reject',
    '待审查': 'Pending Review',
    '已批准': 'Approved',
    '无可用连接': 'No available connection',
    # query builder
    '选择列': 'Select Columns',
    '全选': 'Select All',
    '全不选': 'Clear Selection',
    'WHERE 条件（AND 连接）': 'WHERE conditions (AND)',
    '添加条件': 'Add Condition',
    '删除条件': 'Delete Condition',
    '(无)': '(None)',
    '生成的 SQL:': 'Generated SQL:',
    '执行查询': 'Run Query',
    '▶ 执行查询': 'Run Query',
    # explain / profiler / perf
    '可视化 EXPLAIN': 'Visual EXPLAIN',
    '（空 SQL）': '(empty SQL)',
    '关键列摘要（基于真实 EXPLAIN 结果，不伪造成本）：':
        'Key columns (from real EXPLAIN; no fabricated costs):',
    '复制摘要': 'Copy Summary',
    'EXPLAIN 失败': 'EXPLAIN failed',
    '分析当前 SQL': 'Analyze Current SQL',
    '粘贴或输入 SQL 进行分析...': 'Paste or type SQL to analyze...',
    '性能评分': 'Performance Score',
    '执行计划': 'Execution Plan',
    '优化建议': 'Recommendations',
    '复制建议': 'Copy Recommendations',
    '请输入 SQL': 'Enter SQL',
    '分析失败': 'Analysis Failed',
    '实时指标': 'Live Metrics',
    'QPS 趋势': 'QPS Trend',
    '清空告警': 'Clear Alerts',
    '告警': 'Alerts',
    '终止选中': 'Kill Selected',
    '进程': 'Processes',
    '加载表统计': 'Load Table Stats',
    '表统计': 'Table Stats',
    '无': 'None',
    '蓝色': 'Blue',
    '绿色': 'Green',
    '橙色': 'Orange',
    '红色': 'Red',
    '紫色': 'Purple',
    # settings
    '设置': 'Settings',
    '外观': 'Appearance',
    '编辑器': 'Editor',
    '查询': 'Query',
    '快捷键': 'Shortcuts',
    '语言:': 'Language:',
    '主题:': 'Theme:',
    '字体:': 'Font:',
    '字号:': 'Font size:',
    'Tab 缩进:': 'Tab size:',
    '启动时自动连接': 'Auto-connect on startup',
    '恢复上次打开的标签': 'Restore tabs from last session',
    '自动补全': 'Auto-complete',
    '自动配对': 'Auto-pair brackets',
    '高亮当前行': 'Highlight current line',
    '清除缓存': 'Clear Cache',
    '恢复默认': 'Reset Defaults',
    # result table / data editor
    '过滤:': 'Filter:',
    '全部列': 'All columns',
    '区分大小写': 'Case sensitive',
    '加载更多': 'Load More',
    '输入关键字过滤当前结果（不重新查库）':
        'Filter loaded rows (no re-query)',
    '提交': 'Commit',
    '撤销': 'Revert',
    '新增': 'Add',
    '删除': 'Delete',
    '↩ 撤销': 'Revert',
    '➕ 新增': 'Add',
    '➖ 删除': 'Delete',
    '🔄 刷新': 'Refresh',
    '💾 提交': 'Commit',
    '🧪 生成测试数据...': 'Generate Test Data...',
    # table designer
    '表名:': 'Table Name:',
    'SQL 预览:': 'SQL Preview:',
    '预览 SQL': 'Preview SQL',
    # toolbox
    '复制结果': 'Copy Result',
    '输入': 'Input',
    '结果': 'Result',
    '生成': 'Generate',
    '转换': 'Convert',
    '测试匹配': 'Test Match',
    '转义': 'Escape',
    '反转义': 'Unescape',
    '时间戳 → 日期': 'Timestamp → Date',
    '日期 → 时间戳': 'Date → Timestamp',
    '当前时间戳': 'Current Timestamp',
    '计算': 'Calculate',
    '编码': 'Encode',
    '解码': 'Decode',
    '格式化': 'Format',
    '压缩': 'Compress',
    '哈希': 'Hash',
    '时间戳': 'Timestamp',
    'SQL 转义': 'SQL Escape',
    '密码': 'Password',
    '进制': 'Base',
    '端口': 'Port',
    'SQL 参数化': 'SQL Parameters',
    'AI 未配置：生成不可用（不伪造输出）；离线示例库仍可用。请在 AI 对话面板/设置中配置 provider 与 api_key。':
        'AI not configured: generation unavailable (no fabricated output); '
        'offline examples remain available. Configure provider and api_key '
        'in AI Chat/Settings.',
    # File / Edit
    '新建连接...': 'New Connection...',
    '编辑当前连接...': 'Edit Current Connection...',
    '复制当前连接...': 'Duplicate Current Connection...',
    '删除当前连接...': 'Delete Current Connection...',
    '导出连接...': 'Export Connections...',
    '导入连接...': 'Import Connections...',
    '最近连接': 'Recent Connections',
    '新建查询': 'New Query',
    '打开 SQL 文件...': 'Open SQL File...',
    '保存 SQL...': 'Save SQL...',
    '导出当前结果为 JSON...': 'Export Result as JSON...',
    '导出当前结果为 SQL INSERT...': 'Export Result as SQL INSERT...',
    '退出': 'Exit',
    '关闭当前标签': 'Close Current Tab',
    '格式化 SQL': 'Format SQL',
    '撤销': 'Undo',
    '重做': 'Redo',
    '剪切': 'Cut',
    '复制': 'Copy',
    '粘贴': 'Paste',
    '全选': 'Select All',
    '查找': 'Find',
    '替换': 'Replace',
    '跳转到行': 'Go to Line',
    '注释/取消注释': 'Toggle Comment',
    '复制当前行': 'Duplicate Line',
    '上移一行': 'Move Line Up',
    '下移一行': 'Move Line Down',
    '命令面板...': 'Command Palette...',
    # View
    '显示/隐藏工具面板': 'Show / Hide Tools Panel',
    '刷新对象浏览器': 'Refresh Object Browser',
    '显示/隐藏对象浏览器': 'Show / Hide Object Browser',
    '窗口置顶': 'Always on Top',
    '主题': 'Theme',
    '深色 (Dark)': 'Dark',
    '浅色 (Light)': 'Light',
    'Navicat 风格（浅色）': 'Navicat (Light)',
    '高对比度': 'High Contrast',
    '简体中文': 'Simplified Chinese',
    '查找...': 'Find...',
    '替换为...': 'Replace with...',
    '全词': 'Whole word',
    '正则': 'Regex',
    '上一个': 'Previous',
    '下一个': 'Next',
    '全部替换': 'Replace All',
    '双击表打开数据': 'Double-click a table to open data',
    '初始化基线…': 'Initialize Baseline…',
    '恢复…': 'Restore…',
    '行数': 'Rows',
    '表名': 'Table',
    '类型': 'Type',
    '说明': 'Description',
    '引擎': 'Engine',
    '备注': 'Notes',
    '名称': 'Name',
    '描述': 'Description',
    '连接': 'Connection',
    '更新时间': 'Updated',
    '用户名': 'User',
    '链名称': 'Chain',
    '段数': 'Segments',
    '路径': 'Path',
    '任务': 'Job',
    '触发': 'Trigger',
    '状态': 'Status',
    '下次运行': 'Next Run',
    '新建查询': 'New Query',
    '执行': 'Execute',
    '执行选中': 'Execute Selection',
    '打开 SQL': 'Open SQL',
    '保存 SQL': 'Save SQL',
    '加载中…': 'Loading…',
    '读取表失败': 'Failed to read tables',
    '布局': 'Layout',
    '保存当前布局...': 'Save Current Layout...',
    '恢复布局': 'Restore Layout',
    '重置布局': 'Reset Layout',
    # Query
    '执行': 'Execute',
    '参数化执行...': 'Parameterized Execution...',
    '可视化 EXPLAIN...': 'Visual EXPLAIN...',
    '取消当前查询': 'Cancel Current Query',
    '性能分析': 'Profiler',
    '查询构建器...': 'Query Builder...',
    '最近 SQL': 'Recent SQL',
    '数据图表...': 'Data Chart...',
    '导出当前结果为 CSV...': 'Export Result as CSV...',
    # Table
    '新建表...': 'New Table...',
    '编辑当前表数据': 'Edit Current Table Data',
    '数据库对比...': 'Database Compare...',
    'ER 图...': 'ER Diagram...',
    # Window / Help
    '关闭窗口': 'Close Window',
    '窗口列表': 'Window List',
    '关于': 'About',
    '关于 LightDB Studio': 'About LightDB Studio',
    # Panels / tabs / buttons
    '对象浏览器': 'Object Browser',
    '工具面板': 'Tools',
    '查询': 'Query',
    '历史': 'History',
    '片段': 'Snippets',
    '协作': 'Collaboration',
    '目录': 'Catalog',
    '保存': 'Save',
    '取消': 'Cancel',
    '关闭': 'Close',
    '打开管理…': 'Open Manager…',
    '刷新': 'Refresh',
    '清空': 'Clear',
    '未连接': 'Disconnected',
    '就绪': 'Ready',
    '连接': 'Connect',
    '用户': 'Users',
    '表': 'Tables',
    '视图': 'Views',
    '报表': 'Reports',
    '备份': 'Backup',
    '计划': 'Schedule',
    '模型': 'Model',
    '工具': 'Tools',
    # placeholders
    '过滤表名...': 'Filter tables...',
    '搜索历史...': 'Search history...',
    '输入 SQL…': 'Type SQL…',
    '输入 SQL...': 'Type SQL...',
}

ZH_EN_LOWER = {k.casefold(): v for k, v in ZH_EN.items()}


def translate_text(text):
    if not text or i18n.lang == 'zh_CN':
        return text
    translated = ZH_EN.get(text)
    if translated:
        return translated
    clean = strip_emoji(str(text)).strip()
    translated = ZH_EN.get(clean)
    if translated:
        return translated
    for pattern, repl in _PATTERNS:
        match = pattern.match(clean)
        if match:
            return repl(match)
    return ZH_EN_LOWER.get(clean.casefold(), text)


def translate_widget_tree(root):
    """英文模式下翻译静态控件；切回中文时恢复原文。

    只处理静态界面文案，不碰表格/树/列表的数据文本。
    """
    if root is None:
        return
    try:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import (
            QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit,
            QMenu, QSpinBox, QTableWidget, QTabWidget,
        )
    except Exception:
        return

    def apply(obj, getter, setter, prop='_zh_ui_text'):
        try:
            if i18n.lang == 'zh_CN':
                original = obj.property(prop)
                if original is not None and getter() != original:
                    setter(original)
                return
            original = obj.property(prop)
            current = getter()
            if original is not None and current != original \
                    and _CJK_RE.search(str(current or '')):
                # 动态文本更新：用最新的中文原文刷新缓存
                original = current
                obj.setProperty(prop, current)
            if original is None:
                # 只接管硬编码中文；i18n 已产出的英文交给 _retranslate_ui
                if not _CJK_RE.search(str(current or '')):
                    return
                original = current
                obj.setProperty(prop, current)
            translated = translate_text(original)
            if translated != current:
                setter(translated)
        except Exception:
            pass

    # 根控件本身也可能就是标签/按钮（例如独立的动态 QLabel）
    if isinstance(root, QLabel):
        apply(root, root.text, root.setText, '_zh_text')
        apply(root, root.toolTip, root.setToolTip, '_zh_tip')
    elif isinstance(root, QAbstractButton):
        apply(root, root.text, root.setText, '_zh_text')
        apply(root, root.toolTip, root.setToolTip, '_zh_tip')
    elif isinstance(root, QLineEdit):
        apply(root, root.placeholderText, root.setPlaceholderText,
              '_zh_placeholder')

    for action in root.findChildren(QAction):
        apply(action, action.text, action.setText, '_zh_text')
        apply(action, action.toolTip, action.setToolTip, '_zh_tip')
    for menu in root.findChildren(QMenu):
        apply(menu, menu.title, menu.setTitle, '_zh_title')
    try:
        if root.isWindow():
            apply(root, root.windowTitle, root.setWindowTitle, '_zh_title')
    except Exception:
        pass
    for widget in root.findChildren(QAbstractButton):
        apply(widget, widget.text, widget.setText, '_zh_text')
        apply(widget, widget.toolTip, widget.setToolTip, '_zh_tip')
    for label in root.findChildren(QLabel):
        apply(label, label.text, label.setText, '_zh_text')
        apply(label, label.toolTip, label.setToolTip, '_zh_tip')
    for edit in root.findChildren(QLineEdit):
        apply(edit, edit.placeholderText, edit.setPlaceholderText,
              '_zh_placeholder')
        apply(edit, edit.toolTip, edit.setToolTip, '_zh_tip')
    for group in root.findChildren(QGroupBox):
        apply(group, group.title, group.setTitle, '_zh_title')
    for spin in root.findChildren(QSpinBox):
        apply(spin, spin.suffix, spin.setSuffix, '_zh_suffix')
    for combo in root.findChildren(QComboBox):
        try:
            if combo.isEditable():
                continue
            if i18n.lang == 'zh_CN':
                original = combo.property('_zh_combo_items') or []
                for index, text in enumerate(original):
                    if index < combo.count():
                        combo.setItemText(index, text)
                continue
            original = combo.property('_zh_combo_items')
            if original is None:
                original = [combo.itemText(i) for i in range(combo.count())]
                combo.setProperty('_zh_combo_items', original)
            for index, text in enumerate(original):
                if index < combo.count():
                    combo.setItemText(index, translate_text(text))
        except Exception:
            pass
    for table in root.findChildren(QTableWidget):
        try:
            if i18n.lang == 'zh_CN':
                original = table.property('_zh_headers') or []
                for index, text in original:
                    item = table.horizontalHeaderItem(index)
                    if item is not None:
                        item.setText(text)
                continue
            original = table.property('_zh_headers')
            if original is None:
                original = []
                for index in range(table.columnCount()):
                    item = table.horizontalHeaderItem(index)
                    if item is not None and _CJK_RE.search(item.text()):
                        original.append((index, item.text()))
                table.setProperty('_zh_headers', original)
            for index, text in original:
                item = table.horizontalHeaderItem(index)
                if item is not None:
                    item.setText(translate_text(text))
        except Exception:
            pass
    for tabs in root.findChildren(QTabWidget):
        try:
            if i18n.lang == 'zh_CN':
                original = tabs.property('_zh_tab_texts') or {}
                for index, text in original.items():
                    if 0 <= index < tabs.count():
                        tabs.setTabText(index, text)
                continue
            original = tabs.property('_zh_tab_texts')
            if original is None:
                original = {
                    i: tabs.tabText(i) for i in range(tabs.count())
                    if _CJK_RE.search(tabs.tabText(i))}
                tabs.setProperty('_zh_tab_texts', original)
            for index, text in original.items():
                if 0 <= index < tabs.count():
                    tabs.setTabText(index, translate_text(text))
        except Exception:
            pass


def install_dynamic_translator(app, interval_ms=1200):
    """英文模式下定时翻译可见窗口中运行时生成的状态/错误标签。

    仅处理 QLabel/QLineEdit/按钮等静态控件与模板句子；不触碰表格单元格、
    SQL 结果或用户数据。中文模式自动空转。
    """
    if app is None:
        return None
    try:
        from PySide6.QtCore import QTimer
    except Exception:
        return None
    if getattr(app, '_dsh_dynamic_translator', None) is not None:
        return app._dsh_dynamic_translator

    timer = QTimer(app)
    timer.setInterval(max(500, int(interval_ms)))

    def tick():
        if i18n.lang == 'zh_CN':
            return
        try:
            for widget in app.topLevelWidgets():
                if widget.isVisible():
                    translate_widget_tree(widget)
        except Exception:
            pass

    timer.timeout.connect(tick)
    timer.start()
    app._dsh_dynamic_translator = timer
    return timer


def install_ui_translator(app):
    """英文模式下自动翻译后弹出的对话框/菜单（幂等）。"""
    if app is None:
        return None
    try:
        from PySide6.QtCore import QEvent, QObject, QTimer
        from PySide6.QtWidgets import QMenu, QWidget
    except Exception:
        return None
    if getattr(app, '_dsh_ui_translator', None) is not None:
        return app._dsh_ui_translator

    class _Filter(QObject):
        def eventFilter(self, obj, event):
            try:
                if i18n.lang != 'zh_CN' and event.type() == QEvent.Show:
                    if isinstance(obj, (QWidget, QMenu)) and obj.isWindow():
                        QTimer.singleShot(
                            0, lambda w=obj: translate_widget_tree(w))
            except Exception:
                pass
            return False

    filt = _Filter(app)
    app.installEventFilter(filt)
    app._dsh_ui_translator = filt
    return filt


