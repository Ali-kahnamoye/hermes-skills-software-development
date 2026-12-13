---
name: rust-egui-windows-app
description: "Use when shipping a Rust egui Windows desktop app."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [rust, egui, eframe, windows, desktop, native-messaging, browser-extension]
---

# Rust + egui desktop app for Windows (verified recipe)

## When to Use

Use when the deliverable is a single `.exe` with a custom UI, built on a machine where crates.io is
mirrored and no admin rights are available.

## Pin what you know, then verify APIs from the crate source

Pin `eframe`/`egui` to one version (0.29.x verified here). Before writing 2k lines against guessed
APIs, grep the registry source — it removes whole compile cycles:

```bash
REG=$(ls -d ~/.cargo/registry/src/*/egui-0.29.1 | head -1)
grep -n "pub struct Margin" -A 8 $REG/../epaint-0.29.1/src/margin.rs
grep -rn "Screenshot" $REG/src/viewport.rs $REG/src/data/input.rs
```

Facts that bit (egui 0.29):

| Item | Reality |
|---|---|
| `Margin` / `Rounding` | `f32` fields (`Rounding::same(12.0)`), not `u8` |
| Screenshot | `ctx.send_viewport_cmd(ViewportCommand::Screenshot)` **no payload**; result is `egui::Event::Screenshot { image: Arc<ColorImage>, .. }` |
| `IconData` | plain struct `{ rgba, width, height }`; no `from_rgba_unmultiplied` |
| `LayoutJob`/`TextWrapping` | `egui::text::*`, not root exports |
| Fonts | `FontData::from_owned(bytes).into()` works for both `FontData` and `Arc<FontData>` maps |
| Opacity | `ui.multiply_opacity(f32)` exists; good for fade/slide transitions |
| Windows | `Window::min_width/max_width`, never `fixed_size([w, 0.0])` (collapses) |

## Single exe, no console flash

```rust
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
```

Debug keeps a console for logs; release is GUI-only, so **never depend on stdout in release**: write
results to a file next to the exe (`selftest.log`) and use the exit code. `--selftest` in release is
then fully testable from a shell.

Embed the file icon with `winresource` in `build.rs`; if `rc.exe` is missing, log `cargo:warning` and
continue instead of failing the build.

## Engine rules for a download manager

- Probe with `HEAD`, then `GET Range: bytes=0-0` and read `Content-Range`; many servers advertise no
  `Accept-Ranges` but honour Range anyway.
- Write segments with `std::os::windows::fs::FileExt::seek_write` into one preallocated file; no merge
  step, no per-segment buffers.
- Persist per-segment offsets to a JSON sidecar on pause/error and every few seconds; on restart
  restore and continue.
- Final file appears only by renaming `.part` **after dropping the file handle** (Windows refuses to
  rename open files).
- Separate `done`/`total` atomics for the UI; a 500 ms ticker computes speed by delta and holds a
  `Weak<Manager>` so `Drop` runs and saves the queue.
- `Tokio` runtime inside `Manager`; UI never blocks on it. Single instance via a `TcpListener` on
  127.0.0.1 + JSON line IPC; a second launch forwards its URLs and exits before creating a `Manager`
  (otherwise the second instance overwrites `queue.json` on drop).

## Testing without eyes

1. **Engine**: in-process TCP server with Range, latency, flaky-close and no-Range modes; assert
   SHA-256, resume offsets and wall-clock speed-limit timing.
2. **UI render**: `--demo --shot ui.png --smoke 20`; wait by *elapsed time* (≥1.4 s), not frame count
   (frame rate is unbounded without vsync, so a fixed frame number can beat the 500 ms ticker).
3. **Vision down?** Windows OCR via WinRT PowerShell gives word bounding boxes; overlap/clipping
   detection is programmatic. Run `scripts/win_ocr.ps1 -Path ui.png -OutFile ocr.json` (the script
   already handles the PS 5.1 pitfalls: `Set-Content -Encoding` fails, and a parameter named `$Out`
   collides case-insensitively with a local `$out`).
4. **Texture check**: map the palette to ASCII (`bg ' '`, `card '.'`, `accent 'A'`, `text '@'`) at
   10 px cells to see cards/rows/progress without an image model.
5. **No glyph-only labels**: spell actions out (`Show advanced`, not `▸`). Segoe UI fallback can render
   geometric shapes as tofu, which OCR then reports as `?`.

## Browser integration (HKCU only, no admin)

- Native messaging: manifest JSON + registry
  `HKCU\Software\Google\Chrome\NativeMessagingHosts\<name>` and `...\Microsoft\Edge\...`;
  Firefox reads `%APPDATA%\Mozilla\NativeMessagingHosts\<name>.json`.
- Chromium extension: self-signed CRX (`chrome.exe --pack-extension=dir --pack-extension-key=key.pem`)
  registered under `HKCU\Software\Google\Chrome\Extensions\<id>` with `path`+`version`. Chrome copies
  it into the profile on next start (location 3) but marks off-store sideloads `disable_reasons = 256`
  and leaves them **switched off** until the user flips the toggle once. Never promise a silent
  install; hand over a one-click helper that opens `chrome://extensions`.
- Chrome 137+ branded builds ignore `--load-extension`; navigating to the extension URL then returns
  `ERR_BLOCKED_BY_CLIENT`. Verify the install from `Default\Secure Preferences`
  (`extensions.settings.<id>.disable_reasons`) instead of opening the popup.
- Extension ID = first 16 bytes of SHA-256 of the DER public key, hex nibbles mapped 0-15 → a-p.
  Put the base64 key in `manifest.json` so the ID is stable.
- `HKCU\Software\Policies\...` is admin-ACL'd: enterprise policy routes fail without elevation.
- Firefox release **rejects unsigned XPIs**; `xpinstall.signatures.required=false` and profile
  `distribution/policies.json` are ignored, registry policies are admin-only. Ship the XPI plus a
  temporary-load helper and state the signing requirement plainly.

Full copy-paste recipe (manifests, registry keys, CRX packing, verification):
`references/browser-integration.md`.

## Delivery checklist

- `cargo build --release` → copy to `dist\`, run `--selftest` (9/9 here), then one real HTTPS download
  and compare SHA-256 with curl.
- Screenshots: main list, add dialog, settings; OCR-check for clipped labels.
- Leave `STATE.md` (paths, rebuild, open items) and a `docs/TEST-REPORT.md` with quoted evidence.
