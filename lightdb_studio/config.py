"""连接配置 + 应用设置"""
import json
import sys
from pathlib import Path
from dataclasses import dataclass, asdict, field, fields
from typing import List


CONFIG_DIR = Path.home() / '.lightdb_studio'
CONFIG_FILE = CONFIG_DIR / 'connections.json'
SETTINGS_FILE = CONFIG_DIR / 'settings.json'


@dataclass
class ConnectionInfo:
    name: str = ""
    host: str = "127.0.0.1"
    port: int = 8888
    user: str = "root"
    password: str = ""
    database: str = ""
    charset: str = "utf8mb4"
    ssl: bool = False
    # G2-b：SSL 高级参数（CA/客户端证书/私钥/验证模式）。旧 JSON 无此字段 →
    # 默认空 dict；导出/导入与连接对话框读写；DBConnection 会真正传给 pymysql。
    ssl_options: dict = field(default_factory=dict)
    # task-42：SSH 隧道参数（enabled/host/port/user/password/key_path/
    # remote_host/remote_port/...）。旧 JSON 无此字段 → 默认空 dict。
    ssh_options: dict = field(default_factory=dict)
    # 连接分组/颜色标记（旧 JSON 无此字段 → 默认空值）
    group: str = ""
    color: str = ""


# `connections.json` 里一条连接**恰好**是这些字段（`AppConfig.save()` 用
# `asdict` 写出来，键名就是这里的字段名）。手写 JSON 时多写一个键以前会让
# `ConnectionInfo(**c)` 抛 TypeError，而那个异常被 `load()` 的大 try 吞掉 →
# **所有**连接一起消失，只在 stdout 留一行 print。现在按字段过滤 + 逐条兜底。
CONNECTION_FIELDS = frozenset(f.name for f in fields(ConnectionInfo))


def _connection_from_dict(d: dict) -> ConnectionInfo:
    """把 json 里的一条连接转成 `ConnectionInfo`。

    未知键**忽略并告警**（不再让 TypeError 把整份配置连坐丢掉）；缺的键用
    `ConnectionInfo` 的默认值。注意「上次连接」标记不在每条连接里，而是
    `connections.json` 的顶层 `last_connection`（见 `AppConfig.load`）。
    """
    if not isinstance(d, dict):
        raise TypeError(f'连接配置必须是对象，收到 {type(d).__name__}')
    known = {k: v for k, v in d.items() if k in CONNECTION_FIELDS}
    unknown = sorted(set(d) - CONNECTION_FIELDS)
    if unknown:
        print(f"连接 {known.get('name')!r} 里有未知字段，已忽略: {unknown}"
              f"（合法字段: {sorted(CONNECTION_FIELDS)}）", file=sys.stderr)
    # 旧 JSON 没有 ssl_options / 手写值不是对象 → 归零，不把一条连接搞坏
    opts = known.get('ssl_options')
    known['ssl_options'] = dict(opts) if isinstance(opts, dict) else {}
    ssh_opts = known.get('ssh_options')
    known['ssh_options'] = dict(ssh_opts) if isinstance(ssh_opts, dict) else {}
    return ConnectionInfo(**known)


@dataclass
class Settings:
    theme: str = 'dark'
    language: str = 'zh_CN'
    page_size: int = 200
    auto_connect: bool = True
    restore_tabs: bool = False
    # P3 首启引导：完成或跳过都置 True（旧 settings.json 无此字段 → 默认 False）
    first_run_done: bool = False

    editor_font_family: str = 'Consolas'
    editor_font_size: int = 11
    editor_tab_size: int = 4
    editor_auto_complete: bool = True
    editor_auto_pair: bool = True
    editor_highlight_line: bool = True

    log_level: str = 'INFO'
    query_timeout: int = 0
    max_result_rows: int = 100000

    shortcuts: dict = field(default_factory=dict)
    # 2026-12-03：工具栏自定义（隐藏的动作 / 分组顺序）
    hidden_ribbon_actions: list = field(default_factory=list)
    ribbon_group_order: list = field(default_factory=list)
    # v4.1.0: 默认只固定连接/表/查询三个分类；False = 经典全部分类。
    ribbon_compact: bool = True
    recent_connections: list = field(default_factory=list)
    # v4.6.0：命令面板最近成功执行的命令 ID（最新在前，最多 5 个）。
    # 旧 settings.json 无此字段 → 默认空列表；读取时由 command_service 兜底清洗。
    recent_commands: list = field(default_factory=list)

    @classmethod
    def load(cls) -> 'Settings':
        if not SETTINGS_FILE.exists():
            return cls()
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            s = cls()
            for k, v in data.items():
                if hasattr(s, k):
                    setattr(s, k, v)
            return s
        except Exception:
            return cls()

    def save(self):
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = SETTINGS_FILE.with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        tmp.replace(SETTINGS_FILE)


class AppConfig:
    def __init__(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.connections: List[ConnectionInfo] = []
        self.last_connection: str = ""
        self.settings = Settings.load()
        self.load()

    def load(self):
        if not CONFIG_FILE.exists():
            return
        migrate = False
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            for c in data.get('connections', []):
                try:
                    conn = _connection_from_dict(c)
                    stored = conn.password or ''
                    if stored:
                        try:
                            from .core.credentials import (
                                decrypt_password, is_encrypted)
                            conn.password = decrypt_password(stored)
                            if not is_encrypted(stored):
                                # 旧版明文：迁移标记（load 结束后统一重写加密）
                                migrate = True
                        except Exception as e:     # noqa: BLE001
                            # 解密失败（换 Windows 用户/换机器/密文损坏）：
                            # 保留连接、口令置空，并**显式告警**；不静默丢弃
                            # 整条连接，也不静默当"口令正确但为空"。
                            print(f"连接 {conn.name!r} 的口令无法解密，"
                                  f"已置空（请重新输入）: {e}",
                                  file=sys.stderr)
                            conn.password = ''
                    self.connections.append(conn)
                except Exception as e:            # noqa: BLE001
                    # 单条写坏不该拖垮其余连接（以前是整份配置全丢）
                    print(f"跳过无法解析的连接配置 {c!r}: {e}", file=sys.stderr)
            self.last_connection = data.get('last_connection', '')
        except Exception as e:
            print(f"加载配置失败: {e}", file=sys.stderr)
            return
        if migrate:
            try:
                self.save()
                print('已将旧版明文连接口令迁移为加密存储', file=sys.stderr)
            except Exception as e:                # noqa: BLE001
                print(f"口令加密迁移失败（保留旧明文文件）: {e}",
                      file=sys.stderr)

    def save(self):
        from .core.credentials import encrypt_password
        serialized = []
        for c in self.connections:
            d = asdict(c)
            # 落盘前加密；空口令保持空串（不制造无意义密文）。
            # schema 仍是原 8 键（password 字段存密文），cloud_sync 等
            # 既有读取方不会被新键破坏。
            d['password'] = encrypt_password(c.password or '')
            serialized.append(d)
        data = {
            'connections': serialized,
            'last_connection': self.last_connection,
        }
        tmp = CONFIG_FILE.with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        tmp.replace(CONFIG_FILE)

    def add_connection(self, conn: ConnectionInfo):
        for i, c in enumerate(self.connections):
            if c.name == conn.name:
                self.connections[i] = conn
                self.save()
                return
        self.connections.append(conn)
        self.save()

    def remove_connection(self, name: str):
        self.connections = [c for c in self.connections if c.name != name]
        self.save()

    def find(self, name: str):
        for c in self.connections:
            if c.name == name:
                return c
        return None
