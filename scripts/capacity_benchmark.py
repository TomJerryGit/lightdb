"""容量/并发基准：支持 20 GB、1000 万行、10 写入者的计划与缩放实测。

安全默认：smoke 档只写 1 万行左右，几分钟内完成。
真正接近文档上限需要大量磁盘与时间，先 dry-run 看计划：

    python scripts/capacity_benchmark.py --profile limits --dry-run
    python scripts/capacity_benchmark.py --profile limits --rows 10000000 `
      --payload-bytes 2048 --writers 10 --out _analysis_tmp/capacity.json --yes

输出 JSON + Markdown；报告明确区分“实测”与“按规模外推”。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 直接执行 scripts/*.py 时 sys.path[0] 是 scripts/；必须显式把仓库根
# 放到最前，否则可能加载机器上另一份旧 lightdb 副本。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
PROFILES = {
    'smoke': {'rows': 10_000, 'payload_bytes': 256, 'writers': 2,
              'seconds': 2.0, 'batch_size': 500},
    'standard': {'rows': 200_000, 'payload_bytes': 512, 'writers': 4,
                 'seconds': 5.0, 'batch_size': 500},
    'limits': {'rows': 10_000_000, 'payload_bytes': 2048, 'writers': 10,
               'seconds': 10.0, 'batch_size': 500},
}


def percentile(values, p: float) -> float:
    values = sorted(float(v) for v in values)
    if not values:
        return 0.0
    idx = min(len(values) - 1, max(0, int(math.ceil(p * len(values))) - 1))
    return values[idx]


def build_plan(profile='smoke', rows=None, payload_bytes=None, writers=None,
               seconds=None, batch_size=None,
               index_v=False, point_p99_limit_ms=None,
               point_max_limit_ms=None) -> dict:
    base = dict(PROFILES[profile])
    if rows is not None:
        base['rows'] = int(rows)
    if payload_bytes is not None:
        base['payload_bytes'] = int(payload_bytes)
    if writers is not None:
        base['writers'] = int(writers)
    if seconds is not None:
        base['seconds'] = float(seconds)
    if batch_size is not None:
        base['batch_size'] = int(batch_size)
    if base['rows'] <= 0 or base['payload_bytes'] <= 0:
        raise ValueError('rows/payload-bytes must be > 0')
    if not 1 <= base['writers'] <= 64:
        raise ValueError('writers must be 1..64')
    ordered = base['rows'] * (base['payload_bytes'] + 96)
    base['estimated_payload_bytes'] = base['rows'] * base['payload_bytes']
    base['estimated_disk_bytes'] = ordered
    base['estimated_disk_gb'] = ordered / 1e9
    base['target_gb'] = 20.0
    base['index_v'] = bool(index_v)
    base['point_p99_limit_ms'] = (
        10.0 if point_p99_limit_ms is None else float(point_p99_limit_ms))
    base['point_max_limit_ms'] = (
        0.0 if point_max_limit_ms is None else float(point_max_limit_ms))
    return base


def _sql_literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _payload(size: int) -> str:
    return ('x' * max(1, size))[:max(1, size)]


def _disk_bytes(path: Path) -> int:
    total = 0
    for p in path.rglob('*'):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def _rss_mb():
    try:
        import psutil
        return psutil.Process().memory_info().rss / (1024 * 1024)
    except Exception:
        return 0.0


def _result_ok(result) -> bool:
    return isinstance(result, dict) and result.get('type') != 'error'


def run_capacity(plan: dict, data_dir: Path) -> dict:
    """实际执行 plan；smoke 档可安全运行，limits 档需大磁盘。"""
    from lightdb.db.database import Database
    from lightdb.sql.executor import Executor

    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    db = Database(str(data_dir))
    ex = Executor(db)
    payload = _payload(plan['payload_bytes'])
    rows = plan['rows']
    batch = plan['batch_size']
    result = {'plan': plan, 'errors': [], 'rows_inserted': 0,
              'rss_peak_mb': 0.0}
    started = time.perf_counter()
    try:
        created = ex.execute_sql(
            f'CREATE TABLE cap (id INT PRIMARY KEY, payload VARCHAR(4096), '
            f'v INT)', {})
        if not _result_ok(created):
            result['errors'].append(f'create table: {created}')
            return result
        t0 = time.perf_counter()
        for start in range(0, rows, batch):
            end = min(rows, start + batch)
            values = ','.join(
                f"({i},{_sql_literal(payload)},{i % 1000})"
                for i in range(start, end))
            r = ex.execute_sql(f'INSERT INTO cap VALUES {values}', {})
            if not _result_ok(r):
                result['errors'].append(f'insert batch {start}: {r}')
                break
            result['rows_inserted'] = end
            result['rss_peak_mb'] = max(result['rss_peak_mb'], _rss_mb())
            if (start // batch) % 50 == 0:
                print(f'[capacity] loaded {end:,}/{rows:,} '
                      f'rss={result["rss_peak_mb"]:.0f}MB', flush=True)
        load_s = time.perf_counter() - t0
        result['load_seconds'] = load_s
        result['load_rows_s'] = rows / load_s if load_s else 0.0
        result['load_payload_bytes_s'] = (
            result['rows_inserted'] * plan['payload_bytes'] / load_s
            if load_s else 0.0)
        try:
            result['active_after_load'] = len(db.mvcc.active_txns)
            result['active_ids_after_load'] = list(db.mvcc.active_txns)[:10]
            result['undo_after_load'] = sorted(
                db.mvcc.physical_undo.keys())[:10]
        except Exception as exc:
            result['active_load_error'] = str(exc)

        result['disk_bytes'] = _disk_bytes(data_dir)
        result['disk_gb'] = result['disk_bytes'] / 1e9

        # 可选：为 v 建二级索引，单独计时；后续范围扫描走索引
        result['index_v'] = bool(plan.get('index_v'))
        result['index_build_seconds'] = 0.0
        result['index_ok'] = False
        if result['index_v']:
            it0 = time.perf_counter()
            idx = ex.execute_sql(
                'CREATE INDEX idx_cap_v ON cap (v)', {})
            result['index_build_seconds'] = time.perf_counter() - it0
            result['index_ok'] = _result_ok(idx)
            if not result['index_ok']:
                result['errors'].append(f'create index v: {idx}')
            try:
                result['active_after_index_create'] = len(
                    db.mvcc.active_txns)
                result['active_ids_after_index_create'] = list(
                    db.mvcc.active_txns)[:10]
                result['undo_after_index_create'] = sorted(
                    db.mvcc.physical_undo.keys())[:10]
            except Exception as exc:
                result['active_index_create_error'] = str(exc)
            # 本引擎二级索引首次查询才真正建映射；单独计时，避免把
            # 0.03s 的 CREATE INDEX 误当成索引构建成本。
            wt0 = time.perf_counter()
            ex.execute_sql('SELECT COUNT(*) FROM cap WHERE v = -1', {})
            result['index_warm_seconds'] = time.perf_counter() - wt0
            result['active_after_warm'] = len(db.mvcc.active_txns)
            result['active_ids_after_warm'] = list(
                db.mvcc.active_txns)[:10]
            result['undo_after_warm'] = sorted(
                db.mvcc.physical_undo.keys())[:10]
            result['disk_after_index_gb'] = _disk_bytes(data_dir) / 1e9
            try:
                _tbl = db.get_table('cap')
                result['active_txns_after_index'] = len(db.mvcc.active_txns)
                result['read_views_after_index'] = len(
                    getattr(_tbl, '_read_views', {}))
                result['index_map_ready_after_warm'] = not bool(
                    getattr(_tbl, '_secondary_dirty', True))
            except Exception as exc:
                result['index_state_error'] = str(exc)

        # 点查 / 范围扫描 P50/P99
        rng = random.Random(20261208)
        ids = [rng.randint(0, max(0, result['rows_inserted'] - 1))
               for _ in range(min(200, max(1, result['rows_inserted'])))]
        lat = []
        for i in ids:
            q0 = time.perf_counter()
            r = ex.execute_sql(f'SELECT v FROM cap WHERE id = {i}', {})
            lat.append((time.perf_counter() - q0) * 1000)
            if not _result_ok(r):
                result['errors'].append(f'point {i}: {r}')
                break
        result['point_p50_ms'] = percentile(lat, 0.50)
        result['point_p99_ms'] = percentile(lat, 0.99)
        result['point_max_ms'] = max(lat) if lat else 0.0
        result['point_n'] = len(lat)
        rlat = []
        for _ in range(20):
            q0 = time.perf_counter()
            r = ex.execute_sql(
                'SELECT COUNT(*) FROM cap WHERE v BETWEEN 400 AND 600', {})
            rlat.append((time.perf_counter() - q0) * 1000)
            if not _result_ok(r):
                result['errors'].append(f'range: {r}')
                break
        result['range_p50_ms'] = percentile(rlat, 0.50)
        result['range_p99_ms'] = percentile(rlat, 0.99)

        # 窄范围（约 1% 行）：索引应显著优于全表扫描。
        slat = []
        for _ in range(5):
            q0 = time.perf_counter()
            r = ex.execute_sql(
                'SELECT COUNT(*) FROM cap WHERE v BETWEEN 400 AND 410', {})
            slat.append((time.perf_counter() - q0) * 1000)
            if not _result_ok(r):
                result['errors'].append(f'selective range: {r}')
                break
        result['range_selective_n'] = len(slat)
        result['range_selective_p50_ms'] = percentile(slat, 0.50)
        result['range_selective_p99_ms'] = percentile(slat, 0.99)

        # 并发写入窗口
        writers = plan['writers']
        seconds = plan['seconds']
        counters = {'ok': 0, 'err': 0}
        lock = threading.Lock()
        barrier = threading.Barrier(writers + 1)
        stop_at = [0.0]

        def writer_loop(wid):
            nonlocal counters
            # 每个 writer 独占一个模 writers 的 id 序列，避免互相撞主键。
            idx = rows + wid + 1
            local_ok = local_err = 0
            barrier.wait(timeout=10)
            while time.perf_counter() < stop_at[0]:
                r = ex.execute_sql(
                    f'INSERT INTO cap VALUES ({idx}, '
                    f'{_sql_literal(payload)}, {wid})', {})
                idx += writers
                if _result_ok(r):
                    local_ok += 1
                else:
                    local_err += 1
                    if local_err <= 3:
                        with lock:
                            result['errors'].append(
                                f'writer {wid}: {r}')
            with lock:
                counters['ok'] += local_ok
                counters['err'] += local_err

        threads = [threading.Thread(target=writer_loop, args=(i,),
                                    daemon=True) for i in range(writers)]
        for t in threads:
            t.start()
        barrier.wait(timeout=10)
        t0 = time.perf_counter()
        stop_at[0] = t0 + seconds
        for t in threads:
            t.join(seconds + 15)
        elapsed = time.perf_counter() - t0
        result['write_seconds'] = elapsed
        result['write_ok'] = counters['ok']
        result['write_errors'] = counters['err']
        result['write_qps'] = counters['ok'] / elapsed if elapsed else 0.0
        result['writers'] = writers
    finally:
        try:
            db.shutdown()
        except Exception as exc:                      # noqa: BLE001
            result['errors'].append(f'shutdown: {exc}')
        result['total_seconds'] = time.perf_counter() - started
        result['actual_disk_bytes'] = _disk_bytes(data_dir)
        result['actual_disk_gb'] = result['actual_disk_bytes'] / 1e9
    return result


def evaluate(result: dict) -> dict:
    plan = result['plan']
    checks = []
    checks.append({
        'name': 'no_errors', 'ok': not result['errors'],
        'detail': result['errors'][:3], })
    if result.get('rows_inserted'):
        checks.append({
            'name': 'rows_inserted',
            'ok': result['rows_inserted'] == plan['rows'],
            'detail': f"{result['rows_inserted']}/{plan['rows']}"})
    p99_limit = float(plan.get('point_p99_limit_ms', 10.0))
    checks.append({
        'name': f'point_p99_ms<={p99_limit:g}',
        'ok': result.get('point_p99_ms', 999) <= p99_limit,
        'detail': result.get('point_p99_ms')})
    max_limit = float(plan.get('point_max_limit_ms', 0.0) or 0.0)
    if max_limit > 0:
        checks.append({
            'name': f'point_max_ms<={max_limit:g}',
            'ok': result.get('point_max_ms', 999999) <= max_limit,
            'detail': result.get('point_max_ms')})
    checks.append({
        'name': 'write_errors==0',
        'ok': int(result.get('write_errors', 0)) == 0,
        'detail': result.get('write_errors')})
    return {'ok': all(c['ok'] for c in checks), 'checks': checks}


def render_markdown(result: dict) -> str:
    p = result['plan']
    gate = evaluate(result)
    lines = [
        '# LightDB 容量/并发验证报告', '',
        f"- profile: `{p.get('profile', 'custom')}`",
        f"- rows: **{p['rows']:,}** / payload: **{p['payload_bytes']} B**",
        f"- writers: **{p['writers']}** / write window: {p['seconds']} s",
        f"- planned disk: **{p['estimated_disk_gb']:.2f} GB**",
        f"- actual disk: **{result.get('actual_disk_gb', 0):.3f} GB**",
        f"- total wall: **{result.get('total_seconds', 0):.2f} s**",
        '', '## 实测', '',
        f"- load: {result.get('load_rows_s', 0):,.1f} rows/s, "
        f"{result.get('load_payload_bytes_s', 0)/1e6:,.2f} MB/s",
        f"- point P50/P99/max: {result.get('point_p50_ms', 0):.3f} / "
        f"{result.get('point_p99_ms', 0):.3f} / "
        f"{result.get('point_max_ms', 0):.3f} ms "
        f"(n={result.get('point_n', 0)})",
        f"- range P50/P99: {result.get('range_p50_ms', 0):.3f} / "
        f"{result.get('range_p99_ms', 0):.3f} ms",
        f"- concurrent writes: {result.get('write_qps', 0):,.1f} rows/s, "
        f"errors={result.get('write_errors', 0)}",
        f"- rss peak: {result.get('rss_peak_mb', 0):.0f} MB",
        f"- index v: {result.get('index_v', False)}" +
        (f" (create {result.get('index_build_seconds', 0):.2f}s, "
         f"first-query warm {result.get('index_warm_seconds', 0):.2f}s)"
         if result.get('index_v') else ""),
        f"- selective range P50/P99: "
        f"{result.get('range_selective_p50_ms', 0):.3f} / "
        f"{result.get('range_selective_p99_ms', 0):.3f} ms "
        f"(n={result.get('range_selective_n', 0)})",
        '', '## Gate', '',
    ]
    for c in gate['checks']:
        lines.append(f"- {'PASS' if c['ok'] else 'FAIL'} `{c['name']}`: "
                     f"{c['detail']}")
    lines += [
        '', '## 边界', '',
        '- 本报告只对当次 rows/payload/writers 负责；limits 档需实际长跑。',
        '- 20 GB 是数据+索引+WAL 的总量级，不是单表 payload 承诺。',
        '- P99 使用进程内点查样本；网络/客户端开销另计。',
    ]
    return '\n'.join(lines) + '\n'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--profile', choices=sorted(PROFILES), default='smoke')
    ap.add_argument('--rows', type=int)
    ap.add_argument('--payload-bytes', type=int)
    ap.add_argument('--writers', type=int)
    ap.add_argument('--seconds', type=float)
    ap.add_argument('--batch-size', type=int)
    ap.add_argument('--index-v', action='store_true',
                    help='为 cap.v 建二级索引后测范围扫描')
    ap.add_argument('--point-p99-ms', type=float, default=None,
                    help='point P99 gate 阈值（默认 10ms）')
    ap.add_argument('--point-max-ms', type=float, default=None,
                    help='point max gate 阈值（默认关闭）')
    ap.add_argument('--out', default='_analysis_tmp/capacity_report.json')
    ap.add_argument('--md', default='')
    ap.add_argument('--data-dir', default='')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--yes', action='store_true',
                    help='确认执行 limits 档（默认只允许 dry-run）')
    args = ap.parse_args(argv)
    plan = build_plan(args.profile, args.rows, args.payload_bytes,
                      args.writers, args.seconds, args.batch_size,
                      index_v=args.index_v,
                      point_p99_limit_ms=args.point_p99_ms,
                      point_max_limit_ms=args.point_max_ms)
    plan['profile'] = args.profile
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0
    if args.profile == 'limits' and not args.yes:
        print('[capacity] limits 档需要 --yes 才执行', file=sys.stderr)
        return 2
    tmp = None
    if args.data_dir:
        data_dir = Path(args.data_dir)
    else:
        tmp = Path(tempfile.mkdtemp(prefix='lightdb-capacity-'))
        data_dir = tmp / 'data'
    try:
        result = run_capacity(plan, data_dir)
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
    result['gate'] = evaluate(result)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                   encoding='utf-8')
    if args.md:
        md = Path(args.md)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(render_markdown(result), encoding='utf-8')
    print(render_markdown(result))
    print(f'[capacity] JSON: {out}')
    return 0 if result['gate']['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
