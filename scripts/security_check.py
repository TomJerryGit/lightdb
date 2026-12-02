"""部署前安全自检（2026-12-01 审计 E-03）。

读 `config.json` + `LIGHTDB_*` 环境变量 + 数据目录，逐项检查"默认部署是否安全"，
输出 PASS / WARN / FAIL。FAIL 时退出码 1；`--strict` 把 WARN 也算失败。

用法：
    python scripts/security_check.py
    python scripts/security_check.py --config config.json --data-dir data
    python scripts/security_check.py --json --strict

检查项与 `docs/SECURITY_BASELINE.md` 的"部署检查清单"一一对应。
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_LOOPBACK = {'127.0.0.1', 'localhost', '::1', ''}
_ENV_PREFIX = 'LIGHTDB_'

#: Windows 上"宽泛主体"的 SID：Everyone / Users / Authenticated Users
_BROAD_SIDS = ('S-1-1-0', 'S-1-5-32-545', 'S-1-5-11')
_ACL_PERMS = ('(F)', '(M)', '(R)', '(W)', '(RX)')


def _truthy(value) -> bool:
    return str(value or '').strip().lower() not in ('', '0', 'false', 'off', 'no')


def acl_problems(text: str) -> list:
    """从 `icacls /sid` 输出中找宽泛主体（Everyone/Users/Authenticated Users）。

    单独成函数便于测试：不依赖真实 ACL，可直接喂合成输出。
    """
    problems = []
    for line in str(text or '').splitlines():
        if not any(sid in line for sid in _BROAD_SIDS):
            continue
        upper = line.upper()
        if any(token in upper for token in _ACL_PERMS):
            problems.append(line.strip())
    return problems


def check_password_file_acl(path: Path):
    """返回 (status, message)：POSIX 查 0600；Windows 查 icacls 宽泛主体。"""
    path = Path(path)
    if os.name == 'nt':
        try:
            proc = subprocess.run(
                ['icacls', str(path), '/sid'],
                capture_output=True, text=True, timeout=10,
                encoding='utf-8', errors='replace', check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            return ('WARN',
                    (f'root.password 存在；无法运行 icacls 校验 ACL（{exc}），'
                     f'请人工确认仅服务账号可读'))
        if proc.returncode != 0:
            return ('WARN',
                    (f'root.password 存在；icacls 读取失败'
                     f'（{proc.returncode}），请人工确认 ACL'))
        problems = acl_problems(proc.stdout)
        if problems:
            return ('FAIL',
                    'root.password 对宽泛主体可读：' + '; '.join(problems[:3]))
        return ('PASS',
                'root.password 的 ACL 未见 Everyone/Users/Authenticated Users')
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except OSError as exc:
        return ('WARN', f'root.password 存在但无法读取权限: {exc}')
    if mode & 0o077:
        return ('FAIL', f'root.password 权限过宽: {oct(mode)}（应为 600）')
    return ('PASS', f'root.password 权限 {oct(mode)}（仅属主可读）')


def _loopback(host: str) -> bool:
    return str(host or '').strip().lower() in _LOOPBACK


def run_checks(config, data_dir: Path | None, env=None) -> list:
    env = os.environ if env is None else env
    results = []

    def add(check_id, status, message):
        results.append({'id': check_id, 'status': status, 'message': message})

    host = getattr(config, 'host', '127.0.0.1')
    exposed = not _loopback(host)
    ssl_enabled = bool(getattr(config, 'ssl_enabled', False))
    wl_enabled = bool(getattr(config, 'ip_whitelist_enabled', False))
    wl_entries = list(getattr(config, 'ip_whitelist', None) or [])

    # 1) 监听地址
    if not exposed:
        add('net.host', 'PASS', f'仅监听回环 {host}')
    elif ssl_enabled and wl_enabled and wl_entries:
        add('net.host', 'PASS', f'对外暴露 {host}，已启用 TLS + IP 白名单')
    elif ssl_enabled:
        add('net.host', 'WARN', f'对外暴露 {host} 且启用 TLS，但未启用 IP 白名单')
    else:
        add('net.host', 'FAIL',
            f'对外暴露 {host} 但未启用 TLS；应改回环，或启用 TLS + 白名单')

    # 2) IP 白名单
    if wl_enabled and not wl_entries:
        add('net.whitelist', 'FAIL', 'ip_whitelist_enabled=true 但规则为空（拒绝所有连接）')
    elif wl_enabled:
        add('net.whitelist', 'PASS', f'已启用，{len(wl_entries)} 条规则')
    elif exposed:
        add('net.whitelist', 'FAIL', '对外暴露但未启用 IP 白名单')
    else:
        add('net.whitelist', 'PASS', '未启用（仅回环）')

    # 3) 连接上限
    max_conn = int(getattr(config, 'max_connections', 100) or 0)
    per_ip = int(getattr(config, 'max_conn_per_ip', 20) or 0)
    if 1 <= max_conn <= 10000 and 1 <= per_ip <= max_conn:
        add('net.limits', 'PASS',
            f'max_connections={max_conn}, max_conn_per_ip={per_ip}')
    else:
        add('net.limits', 'WARN',
            f'连接上限异常: max_connections={max_conn}, '
            f'max_conn_per_ip={per_ip}（应为 1..10000 且 per_ip<=total）')

    # 4) root 口令
    if bool(getattr(config, 'allow_empty_password', False)) or \
            _truthy(env.get('LIGHTDB_ALLOW_EMPTY_PASSWORD')):
        add('auth.root_password', 'FAIL',
            '允许空口令（allow_empty_password / LIGHTDB_ALLOW_EMPTY_PASSWORD）：'
            '仅限本地演示，禁止用于网络可达环境')
    elif getattr(config, 'root_password', ''):
        add('auth.root_password', 'PASS', '已显式设置 root 口令（env/参数）')
    elif data_dir is not None and (Path(data_dir) / 'root.password').is_file():
        status, message = check_password_file_acl(
            Path(data_dir) / 'root.password')
        add('auth.root_password', status, message)
    else:
        add('auth.root_password', 'WARN',
            '未发现 root.password（首次启动会生成；确认数据目录可写且妥善保管）')

    # 5) TLS 配置
    if ssl_enabled:
        cert = str(getattr(config, 'ssl_cert', '') or '')
        key = str(getattr(config, 'ssl_key', '') or '')
        if cert and key and Path(cert).is_file() and Path(key).is_file():
            add('tls.cert', 'PASS', 'ssl_enabled=true 且证书/私钥存在')
        else:
            add('tls.cert', 'FAIL',
                'ssl_enabled=true 但证书/私钥缺失（服务启动会失败）')
    elif exposed:
        add('tls.cert', 'FAIL', '对外暴露但未启用 TLS')
    else:
        add('tls.cert', 'PASS', '仅回环，未启用 TLS（可接受）')

    # 5b) 强制 TLS（MySQL require_secure_transport）
    require_tls = bool(getattr(config, 'require_secure_transport', False))
    if require_tls and not ssl_enabled:
        add('tls.required', 'FAIL',
            'require_secure_transport=true 但 ssl_enabled=false：'
            '所有连接都会被 3159 拒绝，服务不可用')
    elif require_tls:
        add('tls.required', 'PASS', '要求所有连接必须 TLS（明文连接 3159）')
    else:
        add('tls.required', 'PASS', '未强制（TLS 为可选；对外暴露需启用 TLS）')

    # 6) Web JWT 密钥
    if env.get('LIGHTDB_WEB_SECRET'):
        add('web.secret', 'PASS', '由 LIGHTDB_WEB_SECRET 提供')
    else:
        add('web.secret', 'WARN',
            '未设置 LIGHTDB_WEB_SECRET：使用 ~/.lightdb_studio/web_secret '
            '或进程内随机（重启后 token 失效）')

    # 7) Web 用户
    if env.get('LIGHTDB_WEB_USERS'):
        add('web.users', 'PASS', '由 LIGHTDB_WEB_USERS 配置')
    elif env.get('LIGHTDB_WEB_ADMIN_PASSWORD'):
        add('web.users', 'WARN',
            '仅 LIGHTDB_WEB_ADMIN_PASSWORD（单 admin）；多用户请用 LIGHTDB_WEB_USERS')
    else:
        add('web.users', 'WARN',
            '未配置用户：将生成随机 admin 口令文件 ~/.lightdb_studio/web_admin.txt')

    # 8) CORS 来源
    origins = str(env.get('LIGHTDB_WEB_ORIGINS') or '')
    if any(o.strip() == '*' for o in origins.split(',')):
        add('web.origins', 'WARN', '含通配 "*"（会被忽略，改用显式来源）')
    else:
        add('web.origins', 'PASS',
            f'显式来源：{origins or "默认本机白名单"}')

    # 9) metrics/SSRF 白名单
    if env.get('LIGHTDB_WEB_ALLOWED_HOSTS'):
        add('web.allowed_hosts', 'PASS', 'LIGHTDB_WEB_ALLOWED_HOSTS 已设置')
    else:
        add('web.allowed_hosts', 'WARN',
            '未设置 LIGHTDB_WEB_ALLOWED_HOSTS：/metrics/summary 的显式 url '
            '与 /connections/test 会被拒绝（如需使用请配置）')

    # 10) API 文档（2026-12-01 P2：默认关闭）
    if _truthy(env.get('LIGHTDB_WEB_DOCS')):
        add('web.docs', 'WARN',
            'API 文档已开启（/docs、/openapi.json 未鉴权）；'
            '对外部署请加访问控制或关闭')
    else:
        add('web.docs', 'PASS', 'API 文档默认关闭（LIGHTDB_WEB_DOCS=1 才开启）')

    # 11) 指标端点鉴权
    if str(env.get('LIGHTDB_WEB_METRICS_TOKEN') or '').strip():
        add('web.metrics', 'PASS', '指标端点已配置 Bearer token 鉴权')
    else:
        add('web.metrics', 'WARN',
            '未设置 LIGHTDB_WEB_METRICS_TOKEN：/metrics 与 '
            '/api/v1/metrics/json 无鉴权（回环/反代场景可接受）')

    return results


def load_config(path: str):
    from lightdb.config import Config
    return Config.load(path, env_override=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='LightDB 部署前安全自检')
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--data-dir', default='')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    ap.add_argument('--strict', action='store_true', help='WARN 也视为失败')
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    config = load_config(args.config)
    data_dir = Path(args.data_dir) if args.data_dir else None
    results = run_checks(config, data_dir)

    counts = {'PASS': 0, 'WARN': 0, 'FAIL': 0}
    for item in results:
        counts[item['status']] += 1

    if args.json:
        print(json.dumps({'config': args.config,
                          'data_dir': args.data_dir,
                          'summary': counts, 'checks': results},
                         ensure_ascii=False, indent=2))
    else:
        print(f'[security-check] config={args.config} data_dir={args.data_dir or "-"}')
        for item in results:
            print(f"  [{item['status']}] {item['id']}: {item['message']}")
        print(f"[security-check] PASS={counts['PASS']} WARN={counts['WARN']} "
              f"FAIL={counts['FAIL']}")

    if counts['FAIL']:
        return 1
    if args.strict and counts['WARN']:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
