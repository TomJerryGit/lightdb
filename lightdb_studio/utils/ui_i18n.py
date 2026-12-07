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

