"""轻量 UI 性能日志：只记录超过阈值的同步操作，便于定位真实卡顿。"""
import functools
import logging
import time

_logger = logging.getLogger('lightdb_studio.perf')


def timed(label, threshold=0.35):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                cost = time.perf_counter() - start
                if cost >= threshold:
                    _logger.warning('UI slow %s: %.0f ms', label, cost * 1000)
        return wrapper
    return decorator
