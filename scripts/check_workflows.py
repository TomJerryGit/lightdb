"""GitHub Actions 工作流 YAML 静态检查（2026-12-01 发现）。

不依赖 PyYAML：只检查最常见、后果最严重的错误——`- name:` 后面的标量里
出现**未加引号的冒号**（如 `name: Full test (gate: 0 failure)`），YAML 会
在冒号处解析失败，导致整个 workflow 变成 "Invalid workflow file"，CI 根本
不触发。这类错误此前真实发生过（`ci.yml` 第 148 行）。

用法：
    python scripts/check_workflows.py            # 检查 .github/workflows/*.yml
    python scripts/check_workflows.py path...    # 检查指定文件
退出码：0 通过，1 有问题。
"""
import glob
import os
import re
import sys

WORKFLOW_GLOB = os.path.join('.github', 'workflows', '*.yml')
_NAME_RE = re.compile(r'^\s*-\s*name:\s*(?P<value>.*)$')


def check_file(path: str) -> list:
    problems = []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except OSError as e:
        return [f'{path}: 无法读取: {e}']
    for lineno, line in enumerate(lines, 1):
        match = _NAME_RE.match(line)
        if not match:
            continue
        value = match.group('value').strip()
        if not value or value[0] in ('"', "'", '|', '>'):
            continue
        # 允许 "name: 文本" 以外的裸冒号：(key: value) 中的 ": " 会截断
        if ': ' in value or value.endswith(':'):
            problems.append(
                f'{path}:{lineno}: step name 含未加引号的冒号，'
                f'YAML 解析会失败；请用双引号包住整个 name')
    return problems


def main(argv=None) -> int:
    paths = argv if argv is not None else sys.argv[1:]
    if not paths:
        paths = sorted(glob.glob(WORKFLOW_GLOB))
        if not paths:
            print(f'[workflows] 未找到 {WORKFLOW_GLOB}，跳过')
            return 0
    problems = []
    for path in paths:
        problems.extend(check_file(path))
    for item in problems:
        print(f'[workflows] {item}')
    if problems:
        print(f'[workflows] {len(problems)} 个问题')
        return 1
    print(f'[workflows] {len(paths)} 个文件通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
