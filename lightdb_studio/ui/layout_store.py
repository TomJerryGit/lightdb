# -*- coding: utf-8 -*-
"""task-88：Studio 面板分栏比例持久化（轻量 JSON，不碰 config schema）。"""
import base64
import json
import os
from pathlib import Path


def layout_path() -> Path:
    root = Path(os.environ.get('LIGHTDB_STUDIO_LAYOUT_DIR') or
                (Path.home() / '.lightdb_studio'))
    return root / 'ui_layout.json'


def preset_path() -> Path:
    return layout_path().with_name('layout_presets.json')


def load_layout_presets() -> dict:
    try:
        path = preset_path()
        if not path.exists():
            return {}
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_layout_preset(name: str, data: dict) -> bool:
    name = str(name or '').strip()
    if not name or not isinstance(data, dict):
        return False
    try:
        presets = load_layout_presets()
        presets[name] = data
        path = preset_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(presets, ensure_ascii=False, indent=2),
                       encoding='utf-8')
        tmp.replace(path)
        return True
    except Exception:
        return False


def delete_layout_preset(name: str) -> bool:
    try:
        presets = load_layout_presets()
        if name not in presets:
            return False
        del presets[name]
        path = preset_path()
        path.write_text(json.dumps(presets, ensure_ascii=False, indent=2),
                        encoding='utf-8')
        return True
    except Exception:
        return False


def _load() -> dict:
    try:
        p = layout_path()
        if not p.exists():
            return {}
        raw = json.loads(p.read_text(encoding='utf-8'))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def save_splitter_ratios(key: str, splitter) -> bool:
    """保存 QSplitter 当前比例（按总尺寸归一化，窗口大小变化仍可用）。"""
    try:
        sizes = [max(0, int(x)) for x in splitter.sizes()]
        total = sum(sizes)
        if total <= 0:
            return False
        data = _load()
        data[str(key)] = [round(s / total, 6) for s in sizes]
        p = layout_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding='utf-8')
        tmp.replace(p)
        return True
    except Exception:
        return False


def restore_splitter_ratios(key: str, splitter,
                            default_sizes=None) -> list:
    """恢复比例；无记录时使用 default_sizes（缺省各占一半）。"""
    ratios = _load().get(str(key))
    total = sum(max(0, int(x)) for x in splitter.sizes())
    if total <= 0:
        total = 600
    if isinstance(ratios, list) and len(ratios) == splitter.count():
        sizes = [max(0, int(total * float(r))) for r in ratios]
        splitter.setSizes(sizes)
        return sizes
    if default_sizes:
        splitter.setSizes(list(default_sizes))
        return list(default_sizes)
    return splitter.sizes()


def connect_splitter_persistence(key: str, splitter):
    """拖动结束即保存；返回连接槽以便测试调用。"""
    def _save(*_args):
        return save_splitter_ratios(key, splitter)
    try:
        splitter.splitterMoved.connect(_save)
    except Exception:
        pass
    return _save


def save_window_state(window, key: str = 'main_window') -> bool:
    """保存主窗口几何和最大化/置顶状态（base64 存 QByteArray）。"""
    try:
        data = _load()
        state = {
            'geometry': base64.b64encode(
                bytes(window.saveGeometry())).decode('ascii'),
            'maximized': bool(window.isMaximized()),
            'always_on_top': bool(
                window.windowFlags() & 0x00040000),  # Qt.WindowStaysOnTopHint
        }
        data[str(key)] = state
        p = layout_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding='utf-8')
        tmp.replace(p)
        return True
    except Exception:
        return False


def load_window_state(window, key: str = 'main_window') -> dict:
    """恢复窗口几何；返回状态 dict（maximized/always_on_top）。"""
    state = _load().get(str(key))
    if not isinstance(state, dict):
        return {}
    try:
        raw = state.get('geometry')
        if raw:
            window.restoreGeometry(base64.b64decode(raw))
    except Exception:
        pass
    return state


def load_layout_section(name: str) -> dict:
    """读取 ui_layout.json 中一个独立命名段（例如 tree_dock）。"""
    value = _load().get(str(name))
    return dict(value) if isinstance(value, dict) else {}


def save_layout_section(name: str, values: dict) -> bool:
    """合并保存命名段；不碰其他 splitter/窗口状态。"""
    try:
        data = _load()
        data[str(name)] = dict(values)
        p = layout_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding='utf-8')
        tmp.replace(p)
        return True
    except Exception:
        return False


def save_window_flag(key: str, name: str, value) -> bool:
    try:
        data = _load()
        state = data.get(str(key))
        if not isinstance(state, dict):
            state = {}
        state[str(name)] = bool(value)
        data[str(key)] = state
        p = layout_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding='utf-8')
        tmp.replace(p)
        return True
    except Exception:
        return False
