# GUI / NumPy 依赖决策

日期：2026-12-10

## 结论

1. GUI 运行时锁定 **PySide6 6.6.0 + shiboken6 6.6.0**，两者必须同版本；
   不单独升级其中任何一个。
2. 发布验证环境固定 **NumPy 1.26.x**（`requirements-release.txt`）。
3. 当前开发机仍是 NumPy 2.4.6；它可运行，但会打印
   `A module that was compiled using NumPy 1.x ...` ABI 告警。
4. 不在本轮擅自升级 PySide6；也不把“告警消失”当作已验证。

## 证据与边界

- 当前组合：Python 3.11.9、PySide6 6.6.0、shiboken6 6.6.0、NumPy 2.4.6；
- `QApplication` 与 GUI 窗口可启动，窗口标题 `LightDB Studio v4.0.1`；
- 全量测试在该组合下通过：`2250 passed`；
- NumPy 1.26.4 的独立环境本轮未完成安装/验证，因此不能声称
  “1.26 下已全量通过”。

## 后续验收

```powershell
python -m venv .venv-release
.\.venv-release\Scripts\python -m pip install -r requirements-release.txt
.\.venv-release\Scripts\python -m pytest tests -q
.\.venv-release\Scripts\python -m lightdb_studio.app
```

只有干净 venv 中 GUI 启动、全量测试通过后，才把 NumPy 1.26 标记为发布验证通过。
