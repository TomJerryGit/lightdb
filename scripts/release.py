"""一条命令产出可校验发布（2026-12-01 审计 E-02）。

把此前手工串联的步骤固化：

1. 校验版本：`--version` 必须等于 `lightdb/__init__.py::__version__`；
2. 校验 Git 状态：工作区必须干净，且当前 HEAD 上有 `v<version>` tag
   （`--no-require-tag` 可放宽，用于本地重新组装）；
3. 构建：`build_studio.py`（onedir）→ 压缩便携 zip → `build_installer.py`；
4. 组装：`make_release_manifest.py` 生成 manifest；
5. 校验：`verify_release.py --write-sums` 生成 SHA256SUMS 并逐项检查。

用法：
    python scripts/release.py --version 4.0.1
    python scripts/release.py --version 4.0.1 --skip-build      # 只重新组装/校验
    python scripts/release.py --version 4.0.1 --dry-run         # 只校验输入并打印计划
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_VERSION_RE = re.compile(r'__version__\s*=\s*"([^"]+)"')
DEFAULT_BASE_URL = 'https://github.com/lightdb/studio/releases/download/v{version}'


class ReleaseError(RuntimeError):
    """发布前置条件或构建步骤失败。"""


def read_version(root: Path) -> str:
    text = (root / 'lightdb' / '__init__.py').read_text(
        encoding='utf-8', errors='replace')
    match = _VERSION_RE.search(text)
    return match.group(1) if match else ''


def git_state(root: Path):
    """返回 (dirty_output, HEAD 上的 tag 列表)。"""
    dirty = subprocess.run(
        ['git', 'status', '--porcelain'], cwd=str(root),
        capture_output=True, text=True, encoding='utf-8',
        errors='replace', check=False).stdout.strip()
    tags = subprocess.run(
        ['git', 'tag', '--points-at', 'HEAD'], cwd=str(root),
        capture_output=True, text=True, encoding='utf-8',
        errors='replace', check=False).stdout.split()
    return dirty, tags


def validate(version: str, root: Path = ROOT, allow_dirty: bool = False,
             require_tag: bool = True) -> None:
    """校验版本与 Git 状态；不满足抛 ReleaseError。"""
    current = read_version(root)
    if not current:
        raise ReleaseError('lightdb/__init__.py 中找不到 __version__')
    if version != current:
        raise ReleaseError(
            f'--version={version} 与源码版本 {current} 不一致')
    dirty, tags = git_state(root)
    if dirty and not allow_dirty:
        raise ReleaseError(
            '工作区不干净，拒绝发布（先提交或加 --allow-dirty 显式绕过）：\n'
            + dirty)
    if require_tag and f'v{version}' not in tags:
        raise ReleaseError(
            f'当前 HEAD 没有 tag v{version}（先 tag，或加 --no-require-tag）')


def artifacts(root: Path, version: str):
    """发布产物的规范路径：安装包 + 便携 zip。"""
    installer = (root / 'dist' / 'installer'
                 / f'LightDB-Studio-Setup-{version}.exe')
    portable = (root / 'dist' / 'release'
                / f'LightDB-Studio-{version}-win64.zip')
    return installer, portable


def make_portable_zip(source: Path, out: Path) -> Path:
    """把 onedir 目录内容压成 zip（内容在根，不含外层目录）。"""
    if not source.is_dir():
        raise ReleaseError(f'onedir 目录不存在: {source}')
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    shutil.make_archive(str(out.with_suffix('')), 'zip',
                        root_dir=str(source))
    if not out.is_file():
        raise ReleaseError(f'zip 生成失败: {out}')
    return out


def run_step(cmd, root: Path, dry_run: bool = False) -> None:
    printable = ' '.join(str(c) for c in cmd)
    print(f'  + {printable}')
    if dry_run:
        return
    rc = subprocess.run([str(c) for c in cmd], cwd=str(root),
                        check=False).returncode
    if rc != 0:
        raise ReleaseError(f'命令失败（exit {rc}）: {printable}')


def release(version: str, root: Path = ROOT, channel: str = 'stable',
            base_url: str = '', skip_build: bool = False,
            allow_dirty: bool = False, require_tag: bool = True,
            verify: bool = True, dry_run: bool = False) -> dict:
    base_url = (base_url or DEFAULT_BASE_URL.format(version=version)).strip()
    validate(version, root, allow_dirty=allow_dirty,
             require_tag=require_tag)

    release_dir = root / 'dist' / 'release'
    installer, portable = artifacts(root, version)

    if not skip_build:
        run_step([sys.executable, 'scripts/build_studio.py',
                  '--version', version], root, dry_run)
        run_step([sys.executable, 'scripts/build_installer.py',
                  '--version', version], root, dry_run)
        if not dry_run:
            make_portable_zip(root / 'dist' / 'studio' / 'LightDB-Studio',
                              portable)
    else:
        missing = [str(p) for p in (installer, portable) if not p.is_file()]
        if missing and not dry_run:
            raise ReleaseError('缺少构建产物（--skip-build 需要已构建）：\n'
                               + '\n'.join(missing))

    run_step([sys.executable, 'scripts/make_release_manifest.py',
              '--version', version, '--channel', channel,
              '--dist', str(release_dir), '--base-url', base_url],
             root, dry_run)

    if verify:
        run_step([sys.executable, 'scripts/verify_release.py',
                  '--release-dir', str(release_dir),
                  '--version', version, '--no-authenticode',
                  '--write-sums'], root, dry_run)

    return {'version': version, 'channel': channel, 'base_url': base_url,
            'installer': str(installer), 'portable': str(portable),
            'release_dir': str(release_dir), 'dry_run': dry_run}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='LightDB 一键发布')
    ap.add_argument('--version', default='', help='发布版本（默认源码版本）')
    ap.add_argument('--channel', default='stable',
                    choices=['stable', 'beta', 'nightly'])
    ap.add_argument('--base-url', default='',
                    help='下载地址前缀（默认 GitHub Releases）')
    ap.add_argument('--root', default=str(ROOT), help='仓库根目录')
    ap.add_argument('--skip-build', action='store_true',
                    help='跳过构建，只用已有产物组装/校验')
    ap.add_argument('--allow-dirty', action='store_true',
                    help='允许工作区不干净（仅本地排障）')
    ap.add_argument('--no-require-tag', action='store_true',
                    help='不要求 HEAD 上有 v<version> tag')
    ap.add_argument('--no-verify', action='store_true',
                    help='跳过 verify_release（不推荐）')
    ap.add_argument('--dry-run', action='store_true',
                    help='只校验并打印计划，不执行构建/写文件')
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    root = Path(args.root).resolve()
    version = args.version or read_version(root)
    try:
        info = release(
            version=version, root=root, channel=args.channel,
            base_url=args.base_url, skip_build=args.skip_build,
            allow_dirty=args.allow_dirty,
            require_tag=not args.no_require_tag,
            verify=not args.no_verify, dry_run=args.dry_run)
    except ReleaseError as exc:
        print(f'[release] 失败: {exc}', file=sys.stderr)
        return 2
    print('[release] OK')
    for key, value in info.items():
        print(f'  {key}: {value}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
