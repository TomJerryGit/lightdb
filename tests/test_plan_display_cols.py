"""计划路径输出列名的 MySQL 兼容性（2026-12-03）。

背景：JOIN / GROUP BY 走 PlanExecutor 时，结果列名直接用了计划内部名
（`c.name`、`SUM(o.amount) AS total`），而 MySQL 显示 `name`、`total`。
"""
from lightdb.sql.executor import Executor


def _display(columns, plan_cols, json_display=None):
    ex = Executor.__new__(Executor)      # 只用静态工具方法，不需要连接
    parsed = {'columns': columns, 'json_display': json_display or []}
    return ex._plan_display_cols(parsed, plan_cols)


def test_qualified_column_strips_table_alias():
    assert _display(['c.name'], ['c.name']) == ['name']


def test_aggregate_alias_used_as_column_name():
    assert _display(['c.name', 'SUM(o.amount) AS total'],
                    ['c.name', 'SUM(o.amount) AS total']) == ['name', 'total']


def test_expression_without_alias_keeps_original_text():
    assert _display(['SUM(o.amount)'], ['SUM(o.amount)']) == ['SUM(o.amount)']


def test_star_projection_keeps_plan_names():
    assert _display(['*'], ['id', 'name']) == ['id', 'name']


def test_json_display_still_wins():
    assert _display(['JSON_EXTRACT(d.data, \'$.k\')'],
                    ['data, \'$.k\')'], ['d.data->\'$.k\'']) == [
                        'd.data->\'$.k\'']


def test_backticked_column_strips_qualifier():
    assert _display(['`t`.`col`'], ['`t`.`col`']) == ['col']
