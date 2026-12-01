"""宣称 → 产物登记表校验（2026-12-01 审计 E-01）。

对外宣称（README/发布说明里的数字与能力）必须登记在 `docs/claims.json`，
并且每条至少有一个可复核的产物或断言：

* ``file``    ：路径存在（脚本/文档/测试）；
* ``grep``    ：文件里能匹配到正则（默认值、哈希、关键字）；
* ``command`` ：可复跑命令（CI 不执行，须 ``ci: false``，留给人工/发布时跑）。

同时做**双向标记校验**：README 里的 ``<!-- claim:ID -->`` 必须在登记表中，
登记表声明了 ``marker`` 的条目也必须出现在 README——避免"文档写了但没登记"
或"登记了但文档已删"。

用法：
    python scripts/check_claims.py            # 校验（CI 用）
    python scripts/check_claims.py --list     # 打印登记表
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = 'lightdb-claims/1'
MARKER_RE = re.compile(r'<!--\s*claim:([A-Za-z0-9_-]+)\s*-->')
VALID_KINDS = {'file', 'grep', 'command'}


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='replace')


def _strip_line(source: str) -> str:
    return str(source or '').split(':', 1)[0].strip()


def load_registry(path: Path):
    data = json.loads(_read(path))
    if not isinstance(data, dict):
        raise TypeError('登记表必须是 JSON 对象')
    if data.get('schema') != SCHEMA:
        raise ValueError(f'schema 必须是 {SCHEMA}')
    claims = data.get('claims')
    if not isinstance(claims, list) or not claims:
        raise ValueError('claims 必须是非空数组')
    return data


def check_claim(root: Path, entry: dict) -> list:
    """校验单条宣称，返回错误列表。"""
    errors = []
    cid = entry.get('id')
    if not cid:
        errors.append('登记项缺少 id')
        return errors

    source = _strip_line(entry.get('source'))
    if not source or not (root / source).exists():
        errors.append(f'{cid}: source 不存在: {entry.get("source")!r}')

    checks = entry.get('checks')
    if not isinstance(checks, list) or not checks:
        errors.append(f'{cid}: checks 必须是非空数组')
        return errors

    for idx, check in enumerate(checks):
        where = f'{cid}.checks[{idx}]'
        if not isinstance(check, dict):
            errors.append(f'{where}: 必须是对象')
            continue
        kind = check.get('kind')
        if kind not in VALID_KINDS:
            errors.append(f'{where}: 未知 kind {kind!r}')
            continue
        if kind == 'command':
            if not str(check.get('cmd') or '').strip():
                errors.append(f'{where}: command 缺少 cmd')
            # 命令类检查**永不**由本脚本执行（CI 不跑任意命令）；
            # 它登记的是人工/发布时可复跑的命令。
            continue
        target = _strip_line(check.get('path'))
        if not target:
            errors.append(f'{where}: 缺少 path')
            continue
        path = root / target
        if not path.is_file():
            errors.append(f'{where}: 文件不存在: {target}')
            continue
        if kind == 'grep':
            pattern = str(check.get('pattern') or '')
            if not pattern:
                errors.append(f'{where}: grep 缺少 pattern')
                continue
            try:
                matched = re.search(pattern, _read(path)) is not None
            except re.error as exc:
                errors.append(f'{where}: 正则有误: {exc}')
                continue
            if not matched:
                errors.append(f'{where}: {target} 中找不到 /{pattern}/')
    return errors


def check_markers(root: Path, claims: list, errors: list) -> None:
    readme = root / 'README.md'
    if not readme.is_file():
        errors.append('README.md 不存在，无法校验 claim 标记')
        return
    present = set(MARKER_RE.findall(_read(readme)))
    declared = {c.get('id') for c in claims if c.get('marker')}
    for cid in sorted(present - declared):
        errors.append(f'README 中的 claim 标记 {cid} 未在登记表声明')
    for cid in sorted(declared - present):
        errors.append(f'登记表声称的 marker {cid} 在 README 中不存在')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='宣称登记表校验')
    ap.add_argument('--root', default=str(ROOT))
    ap.add_argument('--registry', default='docs/claims.json')
    ap.add_argument('--list', action='store_true', help='打印登记表')
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    root = Path(args.root).resolve()
    registry_path = root / args.registry
    try:
        data = load_registry(registry_path)
    except Exception as exc:                      # noqa: BLE001
        print(f'[claims] 读取登记表失败: {exc}')
        return 1

    claims = data['claims']
    if args.list:
        for entry in claims:
            kinds = ','.join(c.get('kind', '?') for c in entry.get('checks') or [])
            print(f"  {entry.get('id'):6s} {entry.get('claim','')[:60]:60s} [{kinds}]")
        return 0

    errors = []
    seen = set()
    for entry in claims:
        cid = entry.get('id')
        if cid in seen:
            errors.append(f'重复的 id: {cid}')
        seen.add(cid)
        errors.extend(check_claim(root, entry))
    check_markers(root, claims, errors)

    print(f'[claims] root={root} total={len(claims)} errors={len(errors)}')
    if errors:
        for err in errors:
            print(f'::error::[claims] {err}')
        print('[claims] 登记表校验失败')
        return 1
    print('[claims] 全部宣称均有可复核产物/断言，标记一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())
