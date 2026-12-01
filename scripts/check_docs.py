"""文档一致性门禁（2026-12-01 审计 R0-06）。

检查三件事，任一不满足 exit 1：

1. **版本单一来源**：README 的徽章/安装包路径/正文 ``__version__``、以及
   `packaging/installer.iss` 的默认版本，必须与 `lightdb/__init__.py` 一致；
2. **README 相对链接**全部可解析（防止文档指向已删除的文件）；
3. **发布说明**：`docs/RELEASE_NOTES_<version>.md` 存在，且包含安装包与
   便携 zip 的文件名与至少两个不同的 SHA256（发布物可校验）。

用法：
    python scripts/check_docs.py
    python scripts/check_docs.py --root <仓库根>
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_VERSION_RE = re.compile(r'__version__\s*=\s*"([^"]+)"')
_BADGE_RE = re.compile(r'version-(\d+\.\d+\.\d+)')
_SETUP_RE = re.compile(r'Setup-(\d+\.\d+\.\d+)')
_ISS_RE = re.compile(r'#define\s+AppVersion\s+"([^"]+)"')
_LINK_RE = re.compile(r'\]\(([^)#\s]+)(?:#[^)]*)?\)')
_HEX64_RE = re.compile(r'\b[0-9a-fA-F]{64}\b')
_SKIP_PREFIX = ('http://', 'https://', 'mailto:', '#')


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def current_version(root: Path) -> str:
    text = _read(root / 'lightdb' / '__init__.py')
    match = _VERSION_RE.search(text)
    return match.group(1) if match else ''


def check_version_refs(root: Path, version: str, errors: list) -> None:
    if not version:
        errors.append('lightdb/__init__.py 中找不到 __version__')
        return
    readme_path = root / 'README.md'
    if readme_path.is_file():
        readme = _read(readme_path)
        for match in _BADGE_RE.finditer(readme):
            if match.group(1) != version:
                errors.append(
                    f'README 徽章版本 {match.group(1)} != {version}')
        for match in _SETUP_RE.finditer(readme):
            if match.group(1) != version:
                errors.append(
                    f'README 安装包路径版本 {match.group(1)} != {version}')
        for match in _VERSION_RE.finditer(readme):
            if match.group(1) != version:
                errors.append(
                    f'README 正文 __version__ {match.group(1)} != {version}')

    iss_path = root / 'packaging' / 'installer.iss'
    if iss_path.is_file():
        match = _ISS_RE.search(_read(iss_path))
        if match and match.group(1) != version:
            errors.append(
                f'installer.iss 默认 AppVersion {match.group(1)} != {version}')


def check_readme_links(root: Path, errors: list) -> None:
    readme_path = root / 'README.md'
    if not readme_path.is_file():
        errors.append('README.md 不存在')
        return
    for match in _LINK_RE.finditer(_read(readme_path)):
        target = match.group(1).strip()
        if not target or target.startswith(_SKIP_PREFIX):
            continue
        if not (root / target).exists():
            errors.append(f'README 链接目标不存在: {target}')


def check_release_notes(root: Path, version: str, errors: list) -> None:
    path = root / 'docs' / f'RELEASE_NOTES_{version}.md'
    if not path.is_file():
        errors.append(f'缺少发布说明: docs/RELEASE_NOTES_{version}.md')
        return
    text = _read(path)
    for name in (f'LightDB-Studio-Setup-{version}.exe',
                 f'LightDB-Studio-{version}-win64.zip'):
        if name not in text:
            errors.append(f'发布说明未提到产物: {name}')
    hashes = {h.lower() for h in _HEX64_RE.findall(text)}
    if len(hashes) < 2:
        errors.append(
            f'发布说明缺少两个产物的 SHA256（找到 {len(hashes)} 个）')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='文档一致性门禁')
    ap.add_argument('--root', default=str(Path(__file__).resolve().parent.parent),
                    help='仓库根目录（默认脚本上级目录）')
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])
    root = Path(args.root).resolve()
    version = current_version(root)
    errors: list = []
    check_version_refs(root, version, errors)
    check_readme_links(root, errors)
    check_release_notes(root, version, errors)

    print(f'[docs] root={root} version={version or "<unknown>"}')
    if errors:
        for err in errors:
            print(f'::error::[docs] {err}')
        print(f'[docs] 发现 {len(errors)} 个文档不一致，门禁失败')
        return 1
    print('[docs] 版本/链接/发布说明一致，门禁通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
