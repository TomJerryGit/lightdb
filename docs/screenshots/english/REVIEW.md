# English screenshot review checklist

Run before release / after layout changes:

```powershell
python scripts/capture_english_screens.py
python scripts/check_screenshot_baseline.py --update
```

## 每张图检查

- [ ] 标题、按钮、表头、空态均为英文，无中文残留
- [ ] 长文本没有截断/溢出（尤其连接对话框、设置、查询构建器）
- [ ] 下拉框显示类型名，而不是提示长句
- [ ] 按钮/表头没有被挤压成 `...` 或半个字
- [ ] 深色/浅色主题下文字对比度可读
- [ ] 空态/加载态/错误态文案语义正确
- [ ] 截图尺寸与 manifest 一致（CI 会校验 SHA256）

## 像素 diff（本地/发布前）

```powershell
python scripts/capture_english_screens.py --out _analysis_tmp/shots
python scripts/check_screenshot_baseline.py --pixel `
  --baseline docs/screenshots/english --shots _analysis_tmp/shots `
  --max-diff-ratio 0.005 --diff-dir _analysis_tmp/shot_diff
```

- 查看 `_analysis_tmp/shot_diff` 中红色像素定位变化；
- 同机 offscreen 当前 11/11 完全一致；
- 跨 Qt/字体环境出现大面积差异时，先判断是否为环境差异，不要直接覆盖基线。

## 重点人工看

| 文件 | 关注点 |
|---|---|
| `main_window.png` | 菜单/Ribbon/对象树/结果区是否英文 |
| `connection.png` | Database Type 下拉、密码/端口布局 |
| `settings.png` | 主题/语言下拉项是否英文 |
| `query_builder.png` | WHERE 表头/按钮是否拥挤 |
| `audit.png` / `health.png` | 过滤栏、指标、表头 |

`main_window.png` 中连接名、环境显示名属于用户数据，可以保留中文。
