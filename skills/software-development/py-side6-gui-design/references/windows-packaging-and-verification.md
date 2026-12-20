# Shipping a PySide6 app on Windows, and verifying it without a human eye

All of this was proven on a one-window desktop tool that had to be handed over as an .exe.

## 1. Pick an interpreter that has wheels

PySide6 lags the newest CPython. Check before creating the venv:

```bash
py -0p                                   # list installed interpreters
"<path-to-python>" -m pip index versions PySide6
```

If the newest interpreter has no wheel, build the venv with the newest one that does
(3.11 works). A `uv`-managed interpreter is fine to borrow:
`"$APPDATA/uv/python/cpython-3.11*/python.exe" -m venv .venv`.

```bash
.venv/Scripts/python.exe -m pip install PySide6 requests pyinstaller
```

## 2. Bundle data files so they survive freezing

Assets (icons, WAV/PNG, JSON) are **not** picked up automatically. Do both halves:

```bash
pyinstaller --windowed --name App --icon assets/app.ico --add-data "assets;assets" \
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets \
  --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml \
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtMultimedia main.py
```

```python
def asset_root() -> Path:
    """Works from source and from a PyInstaller bundle."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent

ASSETS = asset_root() / "assets"
```

Build **both** shapes: `--onedir` (instant start, ~120 MB folder, keep `_internal` beside the exe) and
`--onefile` (~53 MB single file, 2–4 s startup). Deliver the onefile; keep onedir for iteration.
The exe is unsigned, so SmartScreen/AV will warn — say so instead of letting the user discover it.

## 3. Give the app headless entry points

Two CLI flags turn an opaque GUI into something a shell can verify:

| Flag | What it does | Why |
|---|---|---|
| `--selftest` | runs pure-logic checks (models, parsing, review rules) and exits with a code | proves the **frozen** bundle imports everything and that bundled assets exist |
| `--shot out.png` | shows the window, `QTimer.singleShot(4500, grab)`, saves, quits | proves Qt plugins/fonts load inside the exe |

```bash
./dist/App/App.exe --selftest        # windowed exe still returns exit code + prints from a terminal
./dist/App/App.exe --demo --shot C:/tmp/shot.png
```

Put the asset check itself in the selftest (`len(list(ASSETS.glob("en/*.wav"))) >= 8`); that is what
catches a forgotten `--add-data` before the user does.

## 4. Launch a GUI detached from a bash/MSYS shell

`cmd //c start "" "<path>"` mangles paths that contain `$`, backticks or spaces, and silently opens a
`cmd` prompt instead of the app. Use Python, which passes the path verbatim:

```python
subprocess.Popen([r"C:/path with `backtick`/dist/App.exe"],
                 creationflags=0x00000008 | 0x00000200,   # DETACHED_PROCESS | NEW_PROCESS_GROUP
                 close_fds=True)
```

Then confirm with `ps -W | grep -i App` — a **onefile** build shows **two** processes (bootloader +
child); one process means it is still extracting, zero means it died.

Same quoting rule for file tools: when a path contains a backtick, write/read through a plain temp path
and copy with `shutil` from Python rather than composing a shell path by hand.

## 5. Geometry audit (the substitute for eyes)

```python
def audit(win: QWidget) -> list[str]:
    issues = []
    for w in win.findChildren(QWidget):
        if not w.isVisible():
            continue
        text = w.text() if isinstance(w, QLabel) else ""
        if text and not w.wordWrap():
            need = w.fontMetrics().horizontalAdvance(text.split("\n")[0]) + 2
            if w.width() + 1 < min(need, w.sizeHint().width()):
                issues.append(f"CLIP '{text[:30]}' w={w.width()} need={need}")
        hint = w.sizeHint()
        if hint.width() and w.width() + 1 < hint.width() and not text:
            issues.append(f"SQUEEZE {type(w).__name__} w={w.width()} hint={hint.width()}")
    return issues
```

Run it once per **state** of the app (empty, in-progress, finished) and drive the states with a timer in
the same process. Fix what it reports: `setWordWrap(True)`, wider fixed column, shorter button captions,
`addStretch(1)` to top-align a card whose items were being distributed down the panel.

## 6. Custom-painted widgets: assert pixels, not vibes

For a `QPainter` widget, grab it and sample known coordinates:

```python
img = widget.grab().toImage()
c = img.pixelColor(x, y)
assert c.red() > c.green() > c.blue()      # accent heat blob actually drawn
```

Diff two grabs (with/without a feature) and count changed pixels instead of hardcoding exact colours —
anti-aliasing and gradients make absolute values brittle.

## 7. Known-good order of work

1. venv + deps, `import PySide6` smoke test
2. build the window, `--demo`-style simulated data so it renders offline
3. `--selftest` green → geometry audit green in all states
4. `--add-data` + frozen `asset_root()` → build onedir, run `--selftest` **from the exe**
5. build onefile, run `--selftest` and `--shot` from the exe
6. copy to the user's Desktop and verify the hash matches the dist artifact
