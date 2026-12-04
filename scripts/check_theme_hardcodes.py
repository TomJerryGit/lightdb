"""扫描 UI 中的硬编码深色（主题切换后可能残留）。

默认只报告；``--strict`` 发现深色背景字面量时返回 1，可用于人工门禁。
只检查 ``setStyleSheet`` 附近的字符串，避免把状态色（红/绿/黄）误报成
主题缺陷。
"""
import argparse
import re
from pathlib import Path

DARK_BACKGROUNDS = {
    '#1e1e1e', '#252526', '#2d2d30', '#3c3c3c', '#1a1a1a',
    '#2b2b2b', '#333333', '#0d0d0d', '#181818',
}
STYLE_RE = re.compile(r'setStyleSheet\((.*?)\)', re.S)
HEX_RE = re.compile(r'#[0-9a-fA-F]{6}')


def scan_file(path: Path):
    hits = []
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    for index, line in enumerate(lines):
        if 'setStyleSheet(' not in line:
            continue
        snippet = '\n'.join(lines[index:index + 9])
        snippet = re.sub(r'theme_color\([^)]*\)', '', snippet)
        for color in HEX_RE.findall(snippet):
            if color.lower() in DARK_BACKGROUNDS:
                hits.append((index + 1, color))
    return hits


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--root', default='lightdb_studio/ui')
    args = parser.parse_args()
    root = Path(args.root)
    total = 0
    for path in sorted(root.glob('*.py')):
        hits = scan_file(path)
        if not hits:
            continue
        total += len(hits)
        print(f'{path.name}: {len(hits)}')
        for line, color in hits[:8]:
            print(f'  L{line}: {color}')
    if total:
        print(f'共发现 {total} 处深色样式字面量（建议用 theme_color()）')
        return 1 if args.strict else 0
    print('未发现深色样式字面量')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
