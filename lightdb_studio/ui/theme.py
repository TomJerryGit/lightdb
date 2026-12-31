"""主题管理 - 深色 / 浅色 / 高对比度（N1：design tokens + Navicat 风格 QSS）"""
import os

from PySide6.QtGui import QColor

# N1 design tokens：间距/圆角/字号/图标尺寸（QSS 与控件共用，避免魔法数）
DESIGN_TOKENS = {
    'spacing': {'xs': 2, 'sm': 4, 'md': 8, 'lg': 12, 'xl': 16, '2xl': 24},
    'radius': {'xs': 2, 'sm': 4, 'md': 6, 'lg': 8, 'xl': 12},
    'font_size': {'xs': 11, 'sm': 12, 'base': 13, 'lg': 15, 'xl': 18},
    'font_weight': {'normal': 400, 'medium': 500, 'semibold': 600},
    'icon_size': {'toolbar': 18, 'ribbon': 30, 'menu': 16,
                  'button': 16, 'inline': 14},
    'motion': {'fast': 120, 'normal': 180},
    'chip': {'height': 20, 'padding_x': 8, 'radius': 10},
    'button': {'min_height': 28, 'padding_x': 12, 'padding_y': 5},
    # task-88：分割线/高 DPI 也走 token，避免各面板魔法数
    'divider': {'width': 1, 'handle_width': 5},
    'dpi': {'base': 96, 'scales': [1.0, 1.25, 1.5, 1.75, 2.0]},
    # task-52：内置 SVG 图标 token（本地优先，按主题色着色）
    'icon': {'asset_dir': 'assets/icons', 'size': 24, 'stroke': 1.8,
             'theme_adaptive': True},
    'ribbon_button': {'min_width': 0, 'min_height': 28},
}


def token(group, key, default=None):
    """安全读取 design token（控件/测试共用）。"""
    return (DESIGN_TOKENS.get(group) or {}).get(key, default)


def high_dpi_info(app=None):
    """返回当前高 DPI 缩放信息（125%/150% 验证用，不创建应用）。"""
    ratio = 1.0
    dpi = float(DESIGN_TOKENS['dpi']['base'])
    try:
        if app is None:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
        if app is not None:
            screen = app.primaryScreen()
            if screen is not None:
                ratio = float(screen.devicePixelRatio() or 1.0)
                dpi = float(screen.logicalDotsPerInch() or dpi)
    except Exception:
        pass
    return {
        'ratio': ratio,
        'percent': int(round(ratio * 100)),
        'dpi': dpi,
        'base_dpi': DESIGN_TOKENS['dpi']['base'],
        'scale_percent': int(round(dpi / DESIGN_TOKENS['dpi']['base'] * 100)),
        'spacing_md': max(1, int(round(DESIGN_TOKENS['spacing']['md'] * ratio))),
        'icon_toolbar': max(1, int(round(
            DESIGN_TOKENS['icon_size']['toolbar'] * ratio))),
        'rounding_policy': 'PassThrough',
    }


def scale_token(value, ratio=None):
    """按 DPI 比例缩放 token（125%/150% 下图标/间距不糊不截断）。"""
    if ratio is None:
        ratio = high_dpi_info()['ratio']
    return max(1, int(round(float(value) * float(ratio))))


class Theme:
    def __init__(self, name, colors, extra_qss=""):
        self.name = name
        self.colors = colors
        self.extra_qss = extra_qss

    def qss(self):
        c = self.colors
        base = f"""
QMainWindow, QDialog {{
    background-color: {c['bg']};
    color: {c['fg']};
}}
QWidget {{
    font-family: "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
    font-size: 13px;
    color: {c['fg']};
}}
QDockWidget::title {{
    background: {c['panel']};
    padding: 6px;
    border-bottom: 1px solid {c['border']};
    font-weight: bold;
}}
QTreeWidget, QTreeView, QTableView, QTableWidget {{
    background-color: {c['bg']};
    alternate-background-color: {c['alt_bg']};
    color: {c['fg']};
    border: 1px solid {c['border']};
    gridline-color: {c['border']};
    selection-background-color: {c['selection']};
    selection-color: {c['selection_fg']};
}}
QTreeWidget::item, QTreeView::item {{
    padding: 2px 4px;
}}
QTreeWidget::item:hover, QTreeView::item:hover {{
    background-color: {c['hover']};
}}
QHeaderView::section {{
    background-color: {c['panel']};
    color: {c['header_fg']};
    padding: 3px 6px;
    font-size: 12px;
    border: none;
    border-right: 1px solid {c['border']};
    border-bottom: 1px solid {c['border']};
    font-weight: bold;
}}
/* 2026-12-03：结果表左侧行号列/左上角默认是白色，和深色主题割裂 */
QHeaderView {{
    background-color: {c['panel']};
    border: none;
}}
QTableCornerButton::section {{
    background-color: {c['panel']};
    border: none;
    border-right: 1px solid {c['border']};
    border-bottom: 1px solid {c['border']};
}}
QTabWidget::pane {{
    border: 1px solid {c['border']};
    background: {c['bg']};
}}
QTabBar::tab {{
    background: {c['panel']};
    color: {c['fg_dim']};
    padding: 4px 10px;
    border: 1px solid {c['border']};
    border-bottom: none;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background: {c['bg']};
    color: {c['accent']};
    font-weight: 600;
    border-bottom: 2px solid {c['accent']};
}}
QTabBar::close-button {{
    subcontrol-position: right;
    border-radius: 3px;
    margin: 2px;
}}
QTabBar::close-button:hover {{
    background: #ffd6d6;
}}
QTabBar::tab:hover:!selected {{
    background: {c['hover']};
}}
QTabBar QToolButton {{
    background-color: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border']};
    border-radius: 2px;
    padding: 0px;
    min-width: 14px;
    max-width: 18px;
}}
QTabBar QToolButton:hover {{
    background-color: {c['hover']};
}}
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {{
    background-color: {c['input_bg']};
    color: {c['fg']};
    border: 1px solid {c['input_border']};
    border-radius: 3px;
    padding: 4px 6px;
    selection-background-color: {c['selection']};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {c['accent']};
}}
QPushButton {{
    background-color: {c['button']};
    color: {c['button_fg']};
    border: none;
    border-radius: 3px;
    padding: 6px 14px;
    min-width: 70px;
}}
QPushButton:hover {{
    background-color: {c['button_hover']};
}}
QPushButton:pressed {{
    background-color: {c['button_pressed']};
}}
QPushButton:disabled {{
    background-color: {c['panel']};
    color: {c['fg_dim']};
}}
QToolBar {{
    background: {c['panel']};
    border-bottom: 1px solid {c['border']};
    spacing: 3px;
    padding: 3px;
}}
QToolBar QToolButton {{
    background: transparent;
    color: {c['fg']};
    padding: 5px 10px;
    border-radius: 3px;
}}
QToolBar QToolButton:hover {{
    background: {c['hover']};
}}
QToolBar QToolButton:pressed {{
    background: {c['selection']};
}}
QStatusBar {{
    background: {c['panel']};
    color: {c['fg_dim']};
    border-top: 1px solid {c['border']};
}}
QMenuBar {{
    background: {c['panel']};
    color: {c['fg']};
    padding: 1px 2px;
}}
QMenuBar::item:selected {{
    background: {c['hover']};
}}
QMenu {{
    background: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border']};
}}
QMenu::item:selected {{
    background: {c['selection']};
}}
QSplitter::handle {{
    background: {c['border']};
}}
QSplitter::handle:hover {{
    background: {c['accent']};
}}
QScrollBar:vertical {{
    background: {c['bg']};
    width: 12px;
    border: none;
}}
QScrollBar::handle:vertical {{
    background: {c['scrollbar']};
    border-radius: 6px;
    min-height: 20px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{
    background: {c['scrollbar_hover']};
}}
QScrollBar:horizontal {{
    background: {c['bg']};
    height: 12px;
    border: none;
}}
QScrollBar::handle:horizontal {{
    background: {c['scrollbar']};
    border-radius: 6px;
    min-width: 20px;
    margin: 2px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0px;
    width: 0px;
}}
QGroupBox {{
    border: 1px solid {c['border']};
    border-radius: 4px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: {c['accent']};
}}
QCheckBox {{
    spacing: 6px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {c['input_border']};
    border-radius: 3px;
    background: {c['input_bg']};
}}
QCheckBox::indicator:checked {{
    background: {c['button']};
    border: 1px solid {c['button']};
}}
QLabel {{
    color: {c['fg']};
    background: transparent;
}}
QWidget#workspaceHome {{
    background: {c['bg']};
}}
QLabel#workspaceHomeTitle {{
    font-size: 26px;
    font-weight: 600;
    color: {c['fg']};
}}
QLabel#workspaceHomeSubtitle {{
    font-size: 14px;
    color: {c['fg_dim']};
}}
QLabel#workspaceHomeSection {{
    font-size: 15px;
    font-weight: 600;
    color: {c['fg']};
}}
QLabel#workspaceHomeEmpty {{
    color: {c['fg_dim']};
    padding: 8px 0;
}}
QFrame#workspaceHomeCard {{
    background: {c['panel']};
    border: 1px solid {c['border']};
    border-radius: 6px;
}}
QPushButton#workspaceHomePrimary {{
    padding: 8px 18px;
    font-weight: 600;
}}
QPushButton#workspaceHomeAction {{
    padding: 8px 16px;
}}
QPushButton[homeRecent="true"] {{
    background: transparent;
    border: none;
    text-align: left;
    padding: 6px 4px;
    color: {c['fg']};
}}
QPushButton[homeRecent="true"]:hover {{
    background: {c['hover']};
}}
QProgressBar {{
    background: {c['input_bg']};
    border: 1px solid {c['border']};
    border-radius: 3px;
    text-align: center;
    color: {c['fg']};
}}
QProgressBar::chunk {{
    background: {c['accent']};
}}
QListWidget {{
    background: {c['bg']};
    color: {c['fg']};
    border: 1px solid {c['border']};
}}
QListWidget::item {{
    padding: 4px 6px;
}}
QListWidget::item:selected {{
    background: {c['selection']};
    color: {c['selection_fg']};
}}
QListWidget::item:hover {{
    background: {c['hover']};
}}
"""
        return base + self.extra_qss + self._navicat_qss()

    def _navicat_qss(self):
        """N1：Ribbon / 焦点环 / 选中态 / 分栏等 Navicat 风格补充样式。"""
        c = self.colors
        t = DESIGN_TOKENS
        r = t['radius']
        return f"""
/* ==================== N1 theme tokens ==================== */
QToolBar#RibbonBar {{
    background: {c['ribbon_bg']};
    border-bottom: 1px solid {c['border']};
    spacing: {t['spacing']['xs']}px;
    padding: {t['spacing']['xs']}px {t['spacing']['sm']}px;
}}
QToolBar#NavicatCategoryBar {{
    background: {c['panel']};
    border: none;
    border-bottom: 1px solid {c['border']};
    spacing: 2px;
    padding: 2px {t['spacing']['sm']}px;
}}
QToolButton[navCategory="true"] {{
    background: transparent;
    border: none;
    border-bottom: 3px solid transparent;
    padding: 3px 12px;
    min-width: 60px;
    color: {c['fg_dim']};
    font-size: 13px;
}}
QToolButton[navCategory="true"]:hover {{
    background: {c['hover']};
}}
QToolButton[navCategory="true"][navSelected="true"] {{
    background: {c['bg']};
    color: {c['category_fg']};
    border-bottom: 3px solid {c['accent']};
    font-weight: 600;
}}
QToolButton[navCategory="true"][navSelected="true"]:hover {{
    background: {c['bg']};
}}
QToolBar#RibbonBar::separator {{
    width: 1px;
    background: {c['border']};
    margin: 4px 3px;
}}
QToolButton[ribbon="true"] {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: {r['md']}px;
    padding: 2px {t['spacing']['sm']}px;
    min-width: {t['ribbon_button']['min_width']}px;
    min-height: {t['ribbon_button']['min_height']}px;
    color: {c['ribbon_text']};
    font-size: {t['font_size']['sm']}px;
}}
QToolButton[ribbon="true"]:hover {{
    background: {c['ribbon_hover']};
    border-color: {c['border_soft']};
}}
QToolButton[ribbon="true"]:pressed {{
    background: {c['selection']};
    color: {c['selection_fg']};
}}
QToolButton[ribbon="true"]:disabled {{
    color: {c['fg_dim']};
    background: transparent;
}}
QLabel[ribbonGroup="true"] {{
    color: {c['fg_dim']};
    font-size: {t['font_size']['xs']}px;
    padding: 1px {t['spacing']['sm']}px;
}}
QFrame#RibbonGroup {{
    background: transparent;
    border-right: 1px solid {c['border_soft']};
    padding: 1px {t['spacing']['sm']}px;
}}
QPushButton:focus, QToolButton:focus, QComboBox:focus, QSpinBox:focus {{
    border: 2px solid {c['focus_ring']};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid {c['focus_ring']};
}}
QTableView::item:selected, QTableWidget::item:selected,
QTreeView::item:selected, QTreeWidget::item:selected {{
    background: {c['selection']};
    color: {c['selection_fg']};
}}
QTableView::item:focus, QTableWidget::item:focus {{
    border: 1px solid {c['focus_ring']};
}}
QTabBar::tab {{
    background: {c['panel']};
    color: {c['fg_dim']};
    padding: 6px 14px;
    min-height: 18px;
    margin-right: 2px;
    border: 1px solid transparent;
    border-bottom: none;
    border-top-left-radius: {r['sm']}px;
    border-top-right-radius: {r['sm']}px;
}}
QTabBar::tab:selected {{
    background: {c['bg']};
    color: {c['accent']};
    border: 1px solid {c['border']};
    border-bottom: 2px solid {c['accent']};
    font-weight: {t['font_weight']['semibold']};
}}
QTabBar::tab:hover:!selected {{
    background: {c['hover']};
    color: {c['fg']};
}}
QTabBar::close-button {{
    subcontrol-position: right;
    border-radius: {r['xs']}px;
    margin: 3px;
}}
QTabBar::close-button:hover {{
    background: {c['danger_bg']};
}}
QTabBar QToolButton {{
    background-color: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border']};
    border-radius: {r['sm']}px;
    padding: 0px;
    min-width: 16px;
    max-width: 20px;
}}
QTabBar QToolButton:hover {{
    background-color: {c['hover']};
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
    border-radius: {r['md']}px;
}}
QPushButton {{
    border-radius: {r['md']}px;
}}
QPushButton[variant="primary"] {{
    background-color: {c['button']};
    color: {c['button_fg']};
    border: 1px solid {c['button']};
    font-weight: {t['font_weight']['semibold']};
}}
QPushButton[variant="primary"]:hover {{
    background-color: {c['button_hover']};
}}
QPushButton[variant="secondary"] {{
    background-color: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border']};
}}
QPushButton[variant="secondary"]:hover {{
    background-color: {c['hover']};
}}
QPushButton[variant="ghost"] {{
    background-color: transparent;
    color: {c['fg']};
    border: 1px solid transparent;
}}
QPushButton[variant="ghost"]:hover {{
    background-color: {c['hover']};
    border-color: {c['border_soft']};
}}
QToolButton[role="iconButton"] {{
    background: transparent;
    color: {c['fg']};
    border: 1px solid transparent;
    border-radius: {r['md']}px;
    padding: 3px;
}}
QToolButton[role="iconButton"]:hover {{
    background: {c['hover']};
    border-color: {c['border_soft']};
}}
QToolButton[role="iconButton"]:pressed {{
    background: {c['selection']};
}}
QToolButton[role="iconButton"][hasText="true"] {{
    padding: 4px 9px;
}}
QToolButton#statusCommandHint {{
    background: transparent;
    color: {c['fg_dim']};
    border: 1px solid {c['border']};
    border-radius: {t['chip']['radius']}px;
    padding: 1px 8px;
}}
QToolButton#statusCommandHint:hover {{
    background: {c['hover']};
    color: {c['accent']};
}}
QLabel[chip="true"] {{
    background: {c['panel']};
    color: {c['fg_dim']};
    border: 1px solid {c['border']};
    border-radius: {t['chip']['radius']}px;
    padding: 2px {t['chip']['padding_x']}px;
    font-size: {t['font_size']['xs']}px;
}}
QLabel[chipTone="success"] {{
    background: {c['success_bg']};
    color: {c['success_fg']};
}}
QLabel[chipTone="warning"] {{
    background: {c['warning_bg']};
    color: {c['warning_fg']};
}}
QLabel[chipTone="danger"] {{
    background: {c['danger_bg']};
    color: {c['danger_fg']};
}}
QLabel[chipTone="info"] {{
    background: {c['info_bg']};
    color: {c['info_fg']};
}}
QLineEdit[searchField="true"] {{
    background: {c['input_bg']};
    border: 1px solid {c['input_border']};
    border-radius: {r['lg']}px;
    padding: 7px 10px;
}}
QLineEdit[searchField="true"]:focus {{
    border: 2px solid {c['focus_ring']};
}}
QStatusBar {{
    background: {c['panel']};
    color: {c['fg_dim']};
    border-top: 1px solid {c['border']};
    padding: 2px {t['spacing']['sm']}px;
}}
QStatusBar::item {{
    border: none;
}}
QToolTip {{
    background: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border']};
    padding: 4px 6px;
}}
QMenu {{
    background: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border_strong']};
    padding: {t['spacing']['sm']}px;
}}
QMenu::item {{
    padding: 6px 24px 6px 10px;
    border-radius: {r['sm']}px;
}}
QMenu::item:selected {{
    background: {c['selection']};
    color: {c['selection_fg']};
}}
QDialog#commandPalette {{
    background: {c['surface']};
    border: 1px solid {c['border_strong']};
}}
QWidget#queryContextBar {{
    background: {c['panel']};
    border-bottom: 1px solid {c['border']};
}}
QWidget#queryContextBar QLabel {{
    color: {c['fg_dim']};
    font-size: {t['font_size']['xs']}px;
}}
QWidget#queryContextBar QComboBox {{
    min-height: 22px;
    padding: 1px 6px;
}}
QPushButton#contextButton {{
    background: {c['panel']};
    color: {c['fg']};
    border: 1px solid {c['border']};
    border-radius: {r['sm']}px;
    padding: 3px 8px;
}}
QPushButton#contextButton:hover {{
    background: {c['hover']};
}}
QPushButton#contextButton:disabled {{
    color: {c['fg_dim']};
}}
QToolButton#treeSearchScopeChip {{
    background: {c['panel']};
    color: {c['fg_dim']};
    border: 1px solid {c['border']};
    border-radius: {r['sm']}px;
    padding: 2px 6px;
    font-size: {t['font_size']['xs']}px;
}}
QToolButton#treeSearchScopeChip:hover {{
    background: {c['hover']};
    color: {c['fg']};
}}
QToolButton#treeSearchScopeChip::menu-indicator {{
    image: none;
    width: 0px;
}}
QLabel#resultContextLabel {{
    color: {c['fg_dim']};
    font-size: {t['font_size']['xs']}px;
    padding-right: 6px;
}}
QToolButton#resultExportButton {{
    background: transparent;
    color: {c['accent']};
    border: none;
    padding: 2px 6px;
}}
QToolButton#resultExportButton:hover {{
    background: {c['hover']};
    border-radius: {r['sm']}px;
}}
QToolButton#resultExportButton:disabled {{
    color: {c['fg_dim']};
}}
QLabel#resultStateLabel {{
    color: {c['fg_dim']};
    font-size: {t['font_size']['lg']}px;
    padding: {t['spacing']['xl']}px {t['spacing']['lg']}px;
}}
QLabel#paletteTitle {{
    color: {c['fg']};
    font-size: {t['font_size']['lg']}px;
    font-weight: {t['font_weight']['semibold']};
}}
QLabel#paletteHint, QLabel#paletteCount {{
    color: {c['fg_dim']};
    font-size: {t['font_size']['xs']}px;
}}
QLabel#paletteEmpty {{
    color: {c['fg_dim']};
    padding: {t['spacing']['2xl']}px {t['spacing']['lg']}px;
}}
QListWidget#paletteList {{
    background: {c['bg']};
    border: 1px solid {c['border']};
    border-radius: {r['lg']}px;
    padding: 2px;
    outline: 0;
}}
QListWidget#paletteList::item {{
    padding: 0px;
    border: none;
    background: transparent;
}}
QSplitter::handle:horizontal {{
    width: 4px;
}}
QSplitter::handle:vertical {{
    height: 4px;
}}
"""


DARK_THEME = Theme('dark', {
    'bg': '#1e1e1e', 'fg': '#d4d4d4', 'fg_dim': '#969696',
    'panel': '#252526', 'border': '#3c3c3c',
    'hover': '#2a2d2e', 'selection': '#094771', 'selection_fg': '#ffffff',
    'input_bg': '#3c3c3c', 'input_border': '#555555',
    'button': '#0e639c', 'button_fg': '#ffffff',
    'button_hover': '#1177bb', 'button_pressed': '#0a4d78',
    'accent': '#007acc',
    'alt_bg': '#252526',
    'scrollbar': '#424242', 'scrollbar_hover': '#4e4e4e',
    'ribbon_bg': '#2b2b2b', 'ribbon_hover': '#37373d',
    'ribbon_text': '#d4d4d4', 'border_soft': '#4a4a4a',
    'focus_ring': '#4daafc', 'icon': '#d4d4d4',
    'category_fg': '#4daafc', 'header_fg': '#c8c8c8',
    'surface': '#1e1e1e', 'surface_alt': '#252526',
    'border_strong': '#555555',
    'success_fg': '#3fb950', 'success_bg': '#1b3a24',
    'warning_fg': '#d29922', 'warning_bg': '#3b2e16',
    'danger_fg': '#f85149', 'danger_bg': '#4a1f1f',
    'info_fg': '#58a6ff', 'info_bg': '#1b3352',
    'neutral_fg': '#c8c8c8', 'neutral_bg': '#303030',
})

LIGHT_THEME = Theme('light', {
    'bg': '#ffffff', 'fg': '#2c2c2c', 'fg_dim': '#666666',
    'panel': '#f3f3f3', 'border': '#dcdcdc',
    'hover': '#e8e8e8', 'selection': '#cce4f7', 'selection_fg': '#000000',
    'input_bg': '#ffffff', 'input_border': '#c0c0c0',
    'button': '#0078d4', 'button_fg': '#ffffff',
    'button_hover': '#106ebe', 'button_pressed': '#005a9e',
    'accent': '#0078d4',
    'alt_bg': '#f8f8f8',
    'scrollbar': '#c0c0c0', 'scrollbar_hover': '#a0a0a0',
    'ribbon_bg': '#eef1f5', 'ribbon_hover': '#e0e6ee',
    'ribbon_text': '#2c2c2c', 'border_soft': '#cdd3da',
    'focus_ring': '#0078d4', 'icon': '#2c2c2c',
    'category_fg': '#005a9e', 'header_fg': '#4a4a4a',
    'surface': '#ffffff', 'surface_alt': '#f6f8fa',
    'border_strong': '#b6bfc9',
    'success_fg': '#1a7f37', 'success_bg': '#dafbe1',
    'warning_fg': '#9a6700', 'warning_bg': '#fff8c5',
    'danger_fg': '#cf222e', 'danger_bg': '#ffebe9',
    'info_fg': '#0969da', 'info_bg': '#ddf4ff',
    'neutral_fg': '#57606a', 'neutral_bg': '#f6f8fa',
})

NAVICAT_THEME = Theme('navicat', {
    'bg': '#ffffff', 'fg': '#1f1f1f', 'fg_dim': '#6b6b6b',
    'panel': '#f5f5f5', 'border': '#d9d9d9',
    'hover': '#e8f3ff', 'selection': '#cfe8ff', 'selection_fg': '#000000',
    'input_bg': '#ffffff', 'input_border': '#bdbdbd',
    'button': '#1677ff', 'button_fg': '#ffffff',
    'button_hover': '#4096ff', 'button_pressed': '#0958d9',
    'accent': '#1677ff',
    'alt_bg': '#fafafa',
    'scrollbar': '#c1c1c1', 'scrollbar_hover': '#a6a6a6',
    'ribbon_bg': '#f2f3f5', 'ribbon_hover': '#e6f4ff',
    'ribbon_text': '#1f1f1f', 'border_soft': '#e5e5e5',
    'focus_ring': '#1677ff', 'icon': '#404040',
    'category_fg': '#0958d9', 'header_fg': '#4a4a4a',
    'surface': '#ffffff', 'surface_alt': '#f7f8fa',
    'border_strong': '#bfbfbf',
    'success_fg': '#1f883d', 'success_bg': '#e6f4ea',
    'warning_fg': '#9a6700', 'warning_bg': '#fff4ce',
    'danger_fg': '#cf222e', 'danger_bg': '#ffebe9',
    'info_fg': '#0958d9', 'info_bg': '#e6f4ff',
    'neutral_fg': '#595959', 'neutral_bg': '#f0f2f5',
})

HC_THEME = Theme('highcontrast', {
    'bg': '#000000', 'fg': '#ffffff', 'fg_dim': '#cccccc',
    'panel': '#1a1a1a', 'border': '#ffff00',
    'hover': '#333333', 'selection': '#ffff00', 'selection_fg': '#000000',
    'input_bg': '#1a1a1a', 'input_border': '#ffff00',
    'button': '#ffff00', 'button_fg': '#000000',
    'button_hover': '#ffff66', 'button_pressed': '#cccc00',
    'accent': '#ffff00',
    'alt_bg': '#1a1a1a',
    'scrollbar': '#ffff00', 'scrollbar_hover': '#ffff66',
    'ribbon_bg': '#1a1a1a', 'ribbon_hover': '#333333',
    'ribbon_text': '#ffffff', 'border_soft': '#ffff00',
    'focus_ring': '#ffff00', 'icon': '#ffffff',
    'category_fg': '#ffff00', 'header_fg': '#ffffff',
    'surface': '#000000', 'surface_alt': '#1a1a1a',
    'border_strong': '#ffff00',
    'success_fg': '#00ff00', 'success_bg': '#003300',
    'warning_fg': '#ffff00', 'warning_bg': '#333300',
    'danger_fg': '#ff8080', 'danger_bg': '#330000',
    'info_fg': '#00ffff', 'info_bg': '#003333',
    'neutral_fg': '#ffffff', 'neutral_bg': '#1a1a1a',
})


THEMES = {
    'dark': DARK_THEME,
    'light': LIGHT_THEME,
    'navicat': NAVICAT_THEME,
    'highcontrast': HC_THEME,
}

# 仅供性能对照测量：置 1 时关掉本轮"幂等短路"，回到每个启动点都重设样式表
# 的老行为（便于在同一个代码状态下做 before/after 计时）。
_LEGACY = os.environ.get('LIGHTDB_STUDIO_LEGACY_STARTUP', '') \
    .strip().lower() not in ('', '0', 'false', 'no', 'off') \
    or os.environ.get('LIGHTDB_STUDIO_LEGACY_THEME', '') \
    .strip().lower() not in ('', '0', 'false', 'no', 'off')


def available_themes():
    return list(THEMES.keys())


def theme_tokens(theme_name='dark'):
    """N1/task-88：返回该主题的 design tokens + 颜色（供控件/测试使用）。"""
    theme = THEMES.get(theme_name, DARK_THEME)
    tokens = {k: (dict(v) if isinstance(v, dict) else v)
              for k, v in DESIGN_TOKENS.items()}
    tokens['colors'] = dict(theme.colors)
    tokens['theme'] = theme.name
    tokens['dpi'] = dict(DESIGN_TOKENS['dpi'])
    return tokens


def theme_qss(theme_name='dark'):
    return THEMES.get(theme_name, DARK_THEME).qss()


def theme_color(key, default=None, theme_name=None):
    """当前主题的颜色 token（控件在 paint/style 时用，避免硬编码深色）。"""
    if not theme_name:
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            theme_name = getattr(app, '_lightdb_theme_name', 'dark')
        except Exception:
            theme_name = 'dark'
    colors = THEMES.get(theme_name, DARK_THEME).colors
    return colors.get(key, default if default is not None else '#000000')


def icon_color(theme_name=None):
    """task-52：图标着色 token；未指定时跟随 QApplication 当前主题。"""
    if not theme_name:
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            theme_name = getattr(app, '_lightdb_theme_name', 'dark') \
                if app is not None else 'dark'
        except Exception:
            theme_name = 'dark'
    theme = THEMES.get(theme_name, DARK_THEME)
    return theme.colors.get('icon') or theme.colors.get('fg')


def apply_theme(app, theme_name: str):
    theme = THEMES.get(theme_name, DARK_THEME)

    # 幂等短路：`app.setStyleSheet()` 会让 Qt 重新 polish **应用下所有**
    # 控件的样式表，实测每次 60~420ms（控件越多越贵）。启动路径上
    # `app.py` 已经按 `config.settings.theme` 应用过一次，随后
    # `MainWindow._apply_settings()` 又对同一个 app 应用**完全相同**的
    # 主题，第二次是纯浪费（end state 一模一样）。
    #
    # 只有「请求的主题和当前已应用的主题一模一样」时才跳过；换主题、
    # 极端情况下样式表被别处改掉（比对 `styleSheet()` 文本）都会照常应用，
    # 所以显示结果与以前完全一致。
    if not _LEGACY and getattr(app, '_lightdb_theme_name', None) == theme.name \
            and app.styleSheet() == theme.qss():
        return theme
    app.setStyleSheet(theme.qss())
    # 保留高亮风格
    from PySide6.QtGui import QPalette
    pal = app.palette()
    pal.setColor(QPalette.Base, QColor(theme.colors['bg']))
    pal.setColor(QPalette.Text, QColor(theme.colors['fg']))
    pal.setColor(QPalette.Highlight, QColor(theme.colors['selection']))
    pal.setColor(QPalette.HighlightedText, QColor(theme.colors['selection_fg']))
    app.setPalette(pal)
    app._lightdb_theme_name = theme.name
    return theme
