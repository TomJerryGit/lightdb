"""查询历史持久化"""
import json
import time
from pathlib import Path
from collections import deque

HISTORY_FILE = Path.home() / '.lightdb_studio' / 'history.json'


class QueryHistory:
    def __init__(self, max_size=500):
        self.path = HISTORY_FILE
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.max_size = max_size
        self.entries = deque(maxlen=max_size)
        self.favorites = []
        self.load()

    def load(self):
        if not self.path.exists():
            return
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            for e in data.get('entries', []):
                self.entries.append(e)
            self.favorites = data.get('favorites', [])
        except Exception:
            pass

    def save(self):
        data = {
            'entries': list(self.entries),
            'favorites': self.favorites,
        }
        tmp = self.path.with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        tmp.replace(self.path)

    def add(self, sql, conn_name='', success=True, elapsed=0.0, owner=''):
        sql = sql.strip()
        if not sql:
            return
        if self.entries and self.entries[-1]['sql'] == sql:
            return
        self.entries.append({
            'sql': sql,
            'conn': conn_name,
            'ts': time.time(),
            'success': success,
            'elapsed': elapsed,
            # 2026-12-01 P2：Web 端按登录用户隔离历史；旧条目没有该字段，
            # 只有管理员能看（非管理员默认看不到）。
            'owner': str(owner or ''),
        })
        self.save()

    def add_favorite(self, sql, name=''):
        sql = sql.strip()
        if any(f['sql'] == sql for f in self.favorites):
            return
        self.favorites.append({
            'name': name or sql[:40],
            'sql': sql,
            'ts': time.time(),
        })
        self.save()

    def remove_favorite(self, sql):
        self.favorites = [f for f in self.favorites if f['sql'] != sql]
        self.save()

    def clear(self):
        self.entries.clear()
        self.save()

    def recent(self, n=100, owner=None):
        """最近 n 条；`owner` 不为 None 时只返回该用户的历史（管理员传 None）。"""
        items = list(self.entries)
        if owner is not None:
            wanted = str(owner)
            items = [e for e in items
                     if str(e.get('owner') or '') == wanted]
        return items[-n:][::-1]

    def search(self, keyword, owner=None):
        kw = keyword.lower()
        items = self.entries
        if owner is not None:
            wanted = str(owner)
            items = [e for e in items
                     if str(e.get('owner') or '') == wanted]
        return [e for e in items if kw in e['sql'].lower()]