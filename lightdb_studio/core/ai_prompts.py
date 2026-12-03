"""AI 快捷操作的提示词模板（2026-12-03）。

三个快捷动作（解释/优化/索引建议）的提示词可由用户在 AI 设置里修改，
保存在 ``~/.lightdb_studio/ai_prompts.json``。模板用 ``{sql}`` 占位；
未写占位符时自动把 SQL 追加到末尾，避免用户改坏后 AI 收不到 SQL。
"""
import json
from pathlib import Path

PROMPT_FILE = Path.home() / '.lightdb_studio' / 'ai_prompts.json'

DEFAULT_PROMPTS = {
    'explain': '请用中文详细解释以下 SQL：\n\n{sql}',
    'optimize': '请分析并优化以下 SQL，给出优化后的版本和解释：\n\n{sql}',
    'index': '请为以下 SQL 推荐必要的索引（含 CREATE INDEX 语句）：\n\n{sql}',
}
PROMPT_LABELS = {
    'explain': '解释 SQL',
    'optimize': '优化 SQL',
    'index': '索引建议',
}


def load_prompts() -> dict:
    prompts = dict(DEFAULT_PROMPTS)
    try:
        data = json.loads(PROMPT_FILE.read_text(encoding='utf-8'))
    except Exception:
        return prompts
    if isinstance(data, dict):
        for key in prompts:
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                prompts[key] = value
    return prompts


def save_prompts(prompts: dict) -> bool:
    data = {key: str((prompts or {}).get(key) or DEFAULT_PROMPTS[key])
            for key in DEFAULT_PROMPTS}
    try:
        PROMPT_FILE.parent.mkdir(parents=True, exist_ok=True)
        PROMPT_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8')
        return True
    except Exception:
        return False


def render_prompt(kind: str, sql: str) -> str:
    template = load_prompts().get(kind) or DEFAULT_PROMPTS['explain']
    if '{sql}' in template:
        return template.replace('{sql}', str(sql))
    return template.rstrip() + '\n\n' + str(sql)
