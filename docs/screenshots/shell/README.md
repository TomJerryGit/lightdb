# Shell screenshot baseline (v4.4.0 milestone 1)

Captured offscreen with the real `MainWindow` and `CommandPalette`:

- `main_window_light_100/125/150.png`: Navicat-style light theme at
  100/125/150% scale, query workspace visible (Ribbon, object browser,
  query tab, result pane, context status chips, command hint).
- `main_window_dark_100.png`: dark theme at 100%.
- `command_palette_light_100.png` / `command_palette_dark_100.png`:
  frameless Ctrl+K command palette with live commands from the window.

Recapture and verify:

```powershell
python scripts/capture_shell_baselines.py
python scripts/check_shell_baseline.py --update
python scripts/check_shell_baseline.py
```

Pixel comparison (optional, manual):

```powershell
python scripts/capture_shell_baselines.py --out _analysis_tmp/shell_shots
python scripts/check_shell_baseline.py --pixel --shots _analysis_tmp/shell_shots
```
