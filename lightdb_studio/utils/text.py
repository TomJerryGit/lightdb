"""轻量文本规范化（视觉统一用）。"""
import re

_EMOJI_RE = re.compile(
    '[\U0001F300-\U0001FAFF\u2300-\u23FF\u2600-\u27BF'
    '\uFE0F\u2B00-\u2BFF]')


def strip_emoji(text):
    """去掉 emoji 符号并压缩重复空格；保留中文/英文/数字/标点。"""
    value = _EMOJI_RE.sub('', str(text or ''))
    value = re.sub(r'[ \t]{2,}', ' ', value)
    return value.strip()
