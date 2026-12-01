"""`scripts/check_workflows.py` 的回归测试。"""
from scripts.check_workflows import check_file


def _write(tmp_path, text):
    path = tmp_path / 'wf.yml'
    path.write_text(text, encoding='utf-8')
    return str(path)


def test_clean_workflow_passes(tmp_path):
    path = _write(tmp_path, 'jobs:\n  test:\n    steps:\n'
                            '      - name: Build\n        run: echo hi\n')
    assert check_file(path) == []


def test_unquoted_colon_in_name_is_reported(tmp_path):
    path = _write(tmp_path, 'jobs:\n  test:\n    steps:\n'
                            '      - name: Full suite (gate: 0 failure)\n')
    problems = check_file(path)
    assert len(problems) == 1
    assert 'YAML' in problems[0]


def test_quoted_name_with_colon_passes(tmp_path):
    path = _write(tmp_path, 'jobs:\n  test:\n    steps:\n'
                            '      - name: "Full suite (gate: 0 failure)"\n')
    assert check_file(path) == []
