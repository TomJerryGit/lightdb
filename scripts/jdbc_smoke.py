"""JDBC 兼容性冒烟：用 MySQL Connector/J + Java 跑与其它客户端相同的 SQL 套件。

需要：
  - JDK（java/javac 在 PATH，或 --java/--javac 指定）
  - MySQL Connector/J jar（--jar 指定，或环境变量 LIGHTDB_JDBC_JAR，
    或默认搜索 _analysis_tmp/jdbc/*.jar / jdbc/*.jar）

用法：
  python scripts/jdbc_smoke.py --host 127.0.0.1 --port 8898 --user root --password demo123
  python scripts/jdbc_smoke.py --jar D:\\jdbc\\mysql-connector-j-8.4.0.jar --port 8898

输出 JSON：{"client":"jdbc","version":"8.4.0","ok":true,...}
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

JAVA_SOURCE = r'''
import java.sql.*;

public class JdbcSmoke {
    public static void main(String[] args) throws Exception {
        String host = args[0];
        int port = Integer.parseInt(args[1]);
        String user = args[2];
        String pw = args[3];
        String url = "jdbc:mysql://" + host + ":" + port + "/default"
                + "?useSSL=false&allowPublicKeyRetrieval=true"
                + "&characterEncoding=utf8&connectionTimeZone=UTC";
        Class.forName("com.mysql.cj.jdbc.Driver");
        Connection c = DriverManager.getConnection(url, user, pw);
        try {
            Statement st = c.createStatement();
            ResultSet rs = st.executeQuery("SELECT 1");
            if (!rs.next() || rs.getInt(1) != 1) throw new RuntimeException("select1");
            st.executeQuery("SHOW TABLES");
            st.execute("CREATE TABLE IF NOT EXISTS jdbc_probe (id INT PRIMARY KEY, v VARCHAR(20))");
            st.executeUpdate("INSERT INTO jdbc_probe VALUES (1,'a')");
            rs = st.executeQuery("SELECT COUNT(*) FROM jdbc_probe");
            rs.next();
            if (rs.getInt(1) != 1) throw new RuntimeException("count after insert");
            c.setAutoCommit(false);
            st.executeUpdate("INSERT INTO jdbc_probe VALUES (2,'b')");
            c.rollback();
            c.setAutoCommit(true);
            rs = st.executeQuery("SELECT COUNT(*) FROM jdbc_probe");
            rs.next();
            if (rs.getInt(1) != 1) throw new RuntimeException("rollback effect");
            st.execute("DROP TABLE jdbc_probe");
            System.out.println("JDBC_OK");
        } finally {
            c.close();
        }
    }
}
'''


def find_jar(explicit: str = '') -> str | None:
    if explicit:
        return explicit if Path(explicit).is_file() else None
    env = os.environ.get('LIGHTDB_JDBC_JAR', '').strip()
    if env and Path(env).is_file():
        return env
    for pat in ('_analysis_tmp/jdbc/*.jar', 'jdbc/*.jar', '*.jar'):
        hits = sorted(REPO.glob(pat))
        for h in hits:
            if h.is_file():
                return str(h)
    return None


def probe(host: str, port: int, user: str, password: str,
          jar: str = '') -> dict:
    javac = shutil.which('javac') or shutil.which('javac.exe')
    java = shutil.which('java') or shutil.which('java.exe')
    jar_path = find_jar(jar)
    base = {'client': 'jdbc', 'jar': jar_path, 'javac': javac, 'java': java}
    if not (javac and java):
        return {**base, 'ok': None, 'skipped': True,
                'reason': 'JDK (java/javac) not found'}
    if not jar_path:
        return {**base, 'ok': None, 'skipped': True,
                'reason': 'MySQL Connector/J jar not found'}
    version = 'unknown'
    try:
        ver_out = subprocess.run([jar_path] if False else [java, '-version'],
                                 capture_output=True, text=True, timeout=30)
        version = ((ver_out.stderr or '') + (ver_out.stdout or '')).strip().splitlines()[0]
    except Exception:
        pass
    tmp = Path(tempfile.mkdtemp(prefix='lightdb-jdbc-'))
    try:
        src = tmp / 'JdbcSmoke.java'
        src.write_text(JAVA_SOURCE, encoding='utf-8')
        cp = f'{jar_path};{tmp}'
        comp = subprocess.run(
            [javac, '-encoding', 'UTF-8', '-cp', jar_path, '-d', str(tmp),
             str(src)], capture_output=True, text=True, timeout=180,
            encoding='utf-8', errors='replace')
        if comp.returncode != 0:
            return {**base, 'ok': False, 'stage': 'compile',
                    'error': (comp.stdout or '') + (comp.stderr or '')}
        run = subprocess.run(
            [java, '-cp', cp, 'JdbcSmoke', host, str(port), user, password],
            capture_output=True, text=True, timeout=120,
            encoding='utf-8', errors='replace')
        ok = run.returncode == 0 and 'JDBC_OK' in (run.stdout or '')
        return {**base, 'ok': ok, 'version': version,
                'rc': run.returncode,
                'stdout': (run.stdout or '').strip()[-800:],
                'stderr': (run.stderr or '').strip()[-1200:]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='LightDB JDBC 兼容性冒烟')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, required=True)
    ap.add_argument('--user', default='root')
    ap.add_argument('--password', default='demo123')
    ap.add_argument('--jar', default='')
    ap.add_argument('--json', default='')
    args = ap.parse_args(argv)
    res = probe(args.host, args.port, args.user, args.password, args.jar)
    text = json.dumps(res, ensure_ascii=False, indent=2)
    print(text)
    if args.json:
        Path(args.json).write_text(text, encoding='utf-8')
    if res.get('skipped'):
        return 0
    return 0 if res.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
