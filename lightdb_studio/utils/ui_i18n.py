"""静态 UI 文案的运行时英文化兜底。

历史代码里仍有大量硬编码中文 QAction/QMenu/QPushButton/QLabel。逐个改
源码成本高且容易漏；这里在英文模式下按精确文本映射翻译，中文模式不做
任何修改。只处理静态界面文案，不碰表格/树/用户数据。
"""
from __future__ import annotations

import re

from .i18n import i18n

_CJK_RE = re.compile(r'[\u4e00-\u9fff]')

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
    '默认库:': 'Default Database:',
    '字符集:': 'Charset:',
    '启用 SSL': 'Enable SSL',
    '测试连接': 'Test Connection',
    '保存后立即连接': 'Connect After Save',
    '例如: 本地开发库': 'e.g. Local development',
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
    # table designer
    '表名:': 'Table Name:',
    'SQL 预览:': 'SQL Preview:',
    '预览 SQL': 'Preview SQL',
    # toolbox
    '复制结果': 'Copy Result',
    '输入': 'Input',
    '结果': 'Result',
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
    return ZH_EN_LOWER.get(str(text).casefold(), text)


def translate_widget_tree(root):
    """英文模式下翻译静态控件；切回中文时恢复原文。

    只处理静态界面文案，不碰表格/树/列表的数据文本。
    """
    if root is None:
        return
    try:
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import (
            QAbstractButton, QGroupBox, QLabel, QLineEdit, QMenu,
            QTabWidget,
        )
    except Exception:
        return

    def apply(obj, getter, setter):
        try:
            prop = '_zh_ui_text'
            if i18n.lang == 'zh_CN':
                original = obj.property(prop)
                if original is not None and getter() != original:
                    setter(original)
                return
            original = obj.property(prop)
            current = getter()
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

    for action in root.findChildren(QAction):
        apply(action, action.text, action.setText)
        apply(action, action.toolTip, action.setToolTip)
    for menu in root.findChildren(QMenu):
        apply(menu, menu.title, menu.setTitle)
    for widget in root.findChildren(QAbstractButton):
        apply(widget, widget.text, widget.setText)
        apply(widget, widget.toolTip, widget.setToolTip)
    for label in root.findChildren(QLabel):
        apply(label, label.text, label.setText)
        apply(label, label.toolTip, label.setToolTip)
    for edit in root.findChildren(QLineEdit):
        apply(edit, edit.placeholderText, edit.setPlaceholderText)
        apply(edit, edit.toolTip, edit.setToolTip)
    for group in root.findChildren(QGroupBox):
        apply(group, group.title, group.setTitle)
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


