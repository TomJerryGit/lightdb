"""菜单/工具栏动作注册表与冲突审计。

目标不是一次性重写全部菜单，而是先把现有 QAction 变成可审计数据：
重复快捷键、重复助记符、重复标题、无回调动作一目了然，后续菜单/Ribbon/
命令面板可以从同一份记录生成。
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenuBar

_MNEMONIC_RE = None


@dataclass
class ActionRecord:
    title: str
    group: str = ''
    shortcut: str = ''
    enabled: bool = True
    source: str = ''
    callback: bool = False
    menu_path: str = ''

    @property
    def action_id(self):
        return self.title.replace('&', '').strip()


@dataclass
class ActionAudit:
    total: int = 0
    duplicate_shortcuts: Dict[str, List[str]] = field(default_factory=dict)
    duplicate_titles: Dict[str, List[str]] = field(default_factory=dict)
    duplicate_mnemonics: Dict[str, List[str]] = field(default_factory=dict)
    no_callback: List[str] = field(default_factory=list)

    @property
    def ok(self):
        return not (self.duplicate_shortcuts or self.duplicate_mnemonics)


def _menu_label(action: QAction) -> str:
    mnemonic = ''
    text = (action.text() or '').replace('&', '')
    raw = action.text() or ''
    index = raw.find('&')
    if 0 <= index < len(raw) - 1:
        mnemonic = raw[index + 1].upper()
    return mnemonic, text


class ActionRegistry:
    def __init__(self, records=None):
        self.records: List[ActionRecord] = list(records or [])

    @classmethod
    def from_window(cls, window):
        records = []
        for action in window.findChildren(QAction):
            if action is None or action.isSeparator():
                continue
            text = (action.text() or '').replace('&', '').strip()
            if not text:
                continue
            parent = action.parent()
            source = type(parent).__name__ if parent is not None else ''
            records.append(ActionRecord(
                title=text,
                shortcut=action.shortcut().toString(),
                enabled=action.isEnabled(),
                source=source,
                callback=True,
            ))
        return cls(records)

    def audit(self) -> ActionAudit:
        shortcuts = defaultdict(list)
        titles = defaultdict(list)
        for record in self.records:
            if record.shortcut:
                shortcuts[record.shortcut].append(record.title)
            titles[record.title].append(record.source)
        menu_mnemonics = {}
        return ActionAudit(
            total=len(self.records),
            duplicate_shortcuts={
                key: values for key, values in shortcuts.items()
                if len(values) > 1},
            duplicate_titles={
                key: values for key, values in titles.items()
                if len(values) > 1},
            no_callback=[r.title for r in self.records if not r.callback],
            duplicate_mnemonics=menu_mnemonics,
        )

    @staticmethod
    def audit_menu_bar(menu_bar: QMenuBar) -> Dict[str, List[str]]:
        mnemonics = defaultdict(list)
        for action in menu_bar.actions():
            raw = action.text() or ''
            index = raw.find('&')
            if 0 <= index < len(raw) - 1:
                mnemonics[raw[index + 1].upper()].append(
                    raw.replace('&', ''))
        return {key: values for key, values in mnemonics.items()
                if len(values) > 1}

    def by_group(self) -> Dict[str, List[ActionRecord]]:
        grouped = defaultdict(list)
        for record in self.records:
            grouped[record.group or '未分组'].append(record)
        return dict(grouped)
