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
mirrored. Build and app-data writes need no admin; the one admin step is the Chromium allowlist policy
that unblocks an off-store extension (one UAC prompt).

When this user asks for a desktop tool "like idm-rs" or "با فرمت exe", they mean a native Rust/egui
binary — do not hand back a localhost web UI wrapped in a `.bat`. Ship `dist\<Name>.exe`, a desktop
shortcut carrying the app icon, and a `--selftest` mode, and keep every behaviour (proxy, adb, relay)
inside the exe so the user runs one file.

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

## Inputs in horizontal rows: make the paint rect the click rect

A `TextEdit` nested in `Frame::show` inside `ui.allocate_ui(Vec2::new(w, h))` and built with
`.desired_width(f32::INFINITY)` can paint its hint while its interactive rect no longer matches what
is drawn — clicks land beside it and the field never takes focus, so it reads as a fixed/read-only
value and the user cannot type their own.

- Build row inputs with an explicit width: inside the styled `Frame`, call
  `ui.add_sized([inner_w, 20.0], TextEdit::singleline(value).frame(false).hint_text(hint))`; drop both
  `allocate_ui` and `desired_width(f32::INFINITY)` for horizontal bars. Return the `Response`.
- `request_focus()` on that response once when the page opens (`if !self.field_focused { resp.request_focus(); ... }`)
  so the primary field is typing-ready without a click.
- A placeholder that is itself a complete URL (`https://www.youtube.com/watch?v=...`) is read as a
  pre-filled value — users report "the link won't clear". Use a short instruction
  (`Paste a YouTube link…`) and give URL fields explicit **Paste** and **Clear** buttons; this fixes
  the perception and gives a path that works even when focus is flaky.

## Single exe, no console flash

```rust
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
```

Debug keeps a console for logs; release is GUI-only, so **never depend on stdout in release**: write
results to a file next to the exe (`selftest.log`) and use the exit code. `--selftest` in release is
then fully testable from a shell.

Embed the file icon with `winresource` in `build.rs`; if `rc.exe` is missing, log `cargo:warning` and
continue instead of failing the build.

## Start minimized, autostart, and replacing a shipped exe

- `--minimized`: call `ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true))` only after the
  first frames (gate on `self.time > 0.35`). Commands sent during frame 0 are dropped by eframe and the
  window stays visible.
- Verify minimisation with Win32 `IsIconic` over **every** top-level window of the process. A manual
  check via `Process.MainWindowHandle` is a false negative: it can point at an empty helper window
  while the real `IDM-RS - Download Manager` window is already iconic.
- Autostart: `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, value name `IDM-RS`, data
  `"C:\path\IDM-RS.exe" --minimized`. It then shows in Task Manager → Startup Apps.
- Replacing a delivered exe: stop the running instance first (`Stop-Process -Name IDM-RS`), otherwise
  `cp` to `dist\` fails with `Device or resource busy`. Bump `version` in `Cargo.toml`, rebuild, copy to
  both `dist\` and the handover path, rerun `--selftest`, and read `VersionInfo.FileVersion` back to
  prove the binary is the new build. Read `VersionInfo` on **both** paths: `dist\` can hold a newer build
  than the handover copy, so a current `dist\` does not prove the delivered exe was refreshed.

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

## Persian / Arabic text: egui has no bidi and no shaping

egui 0.29's epaint lays out glyphs one by one (its source literally says `TODO(emilk): heed bidi
characters`), so Persian typed logically renders as disconnected, reversed letters. Fix it in the app,
not the font:

- Write a small shaper: classify each letter's joining type (dual / right-only / non-joining), pick
  isolated/initial/medial/final presentation forms (U+FE70–FEFF, plus FB50–FBFF for پ چ ژ گ ک ی),
  form the lam-alef ligature (FEF5–FEFC), and drop ZWNJ/ZWJ after letting them break the join chain.
- Then order runs: split into RTL vs LTR runs (ASCII/Latin + ASCII and Persian digits are LTR),
  reverse the run order and the characters inside each shaped RTL run. That yields a left-to-right
  string that an LTR renderer draws correctly; mixed labels like `پروکسی 127.0.0.1:8890` come out right.
- **Tahoma** (`C:\Windows\Fonts\tahoma.ttf`) contains every Persian presentation form — verified by
  parsing its cmap for FE8E/FEE0/FEB3/FEFB/FB58/FBFF. Load it as the first Proportional font (and a
  fallback for Monospace); without an Arabic-capable font egui shows tofu.
- Unit-test the shaper on known words (`سلام` → `FEE1 FEFC FEB3`) so a table typo fails `cargo test`
  instead of shipping silently.

## Windows socket gotchas (learned building a TCP relay)

- A socket returned by `accept()` on a listener that was set `set_nonblocking(true)` **inherits
  non-blocking on Windows** — the first `read` fails `WouldBlock` and the tunnel closes instantly.
  Call `client.set_nonblocking(false)` right after accept.
- A bare `TcpStream::connect` to an adb-forwarded port succeeds even when nothing on the phone
  listens (adb accepts locally, then drops the remote). Health-check by speaking a real
  `CONNECT host:443` and requiring an `HTTP/1.` reply.

System-proxy control (registry keys, WinINET refresh, snapshot/restore discipline):
`references/wininet-proxy.md` — read it before writing any code that flips the Windows proxy.

## Testing without eyes

1. **Engine**: in-process TCP server with Range, latency, flaky-close and no-Range modes; assert
   SHA-256, resume offsets and wall-clock speed-limit timing.
2. **UI render**: `--demo --shot ui.png --smoke 20`; wait by *elapsed time* (≥1.4 s), not frame count
   (frame rate is unbounded without vsync, so a fixed frame number can beat the 500 ms ticker).
   If the window is OpenGL (eframe/glow), `PrintWindow`-based capture (including `computer_use`
   `capture(app=...)`) returns a **blank white client area** — it is not a broken app. Grab the frame
   from egui itself: `ctx.send_viewport_cmd(egui::ViewportCommand::Screenshot)` and read
   `egui::Event::Screenshot { image, .. }` next frame, write a 32-bit BMP (54-byte header, bottom-up
   BGRA), then convert. Sanity-check the result numerically: count unique colours and compare region
   means with the palette (header/card/button bands) — that proves a real render without vision.
   `--shot` can also click nothing: drive it with `computer_use` background clicks and verify via
   external state (registry proxy value, listening port), not the image.
3. **Vision down?** Windows OCR via WinRT PowerShell gives word bounding boxes; overlap/clipping
   detection is programmatic. Run `scripts/win_ocr.ps1 -Path ui.png -OutFile ocr.json` (the script
   already handles the PS 5.1 pitfalls: `Set-Content -Encoding` fails, and a parameter named `$Out`
   collides case-insensitively with a local `$out`).
4. **Texture check**: map the palette to ASCII (`bg ' '`, `card '.'`, `accent 'A'`, `text '@'`) at
   10 px cells to see cards/rows/progress without an image model.
5. **No glyph-only labels**: spell actions out (`Show advanced`, not `▸`). Segoe UI fallback can render
   geometric shapes as tofu, which OCR then reports as `?`.
6. **Never prove input with synthetic keystrokes.** Posting `WM_CHAR` (or `computer_use` `type`) into an
   egui window can make the window vanish from the desktop — empty `MainWindowTitle`, a 0×0 capture, an
   IME helper window becomes "main" — and it cannot prove focus anyway. Verify rendered state with the
   app's own `--page <page> --shot out.png` capture, then OCR/vision it; leave real typing to the user.
7. **UI-automation coordinates are not screenshot pixels.** `computer_use` bounds are native desktop
   coordinates while its capture is scaled (roughly 1.03–2.02×); a click derived by eyeballing the image
   hits a different widget (we switched pages from a sidebar row while aiming at a text field). Prefer
   element indices from a `mode='ax'` capture, or convert with the reported scale before clicking.

## Browser integration (HKCU only, no admin)

- Native messaging: manifest JSON + registry
  `HKCU\Software\Google\Chrome\NativeMessagingHosts\<name>` and `...\Microsoft\Edge\...`;
  Firefox reads `%APPDATA%\Mozilla\NativeMessagingHosts\<name>.json`.
- Chromium off-store sideloads are **blocked, not merely switched off**: Chrome 158 sets
  `disable_reasons = 256`, shows "not listed in the Chrome Web Store", and exposes **no enable toggle**
  (UIA finds only Details/Remove). The working fix is an elevated allowlist policy —
  `HKLM\SOFTWARE\Policies\Google\Chrome\ExtensionInstallAllowlist`, value `1` = extension id (same
  under `...\Microsoft\Edge\ExtensionInstallAllowlist`) — followed by a full browser restart; then
  `disable_reasons` clears and the popup loads. `HKCU\Software\Policies` is read-only for the user by ACL.
- Chrome 137+ branded builds ignore `--load-extension`; a running Chrome also ignores `chrome://` URLs
  passed on the command line (`--new-tab chrome://extensions` opens a blank tab). Verify the install
  from `Default\Secure Preferences` (`extensions.settings.<id>.disable_reasons`) instead of the UI.
- Extension ID = first 16 bytes of SHA-256 of the DER public key, hex nibbles mapped 0-15 → a-p.
  Put the base64 key in `manifest.json` so the ID is stable.
- `HKCU\Software\Policies\...` is admin-ACL'd: enterprise policy routes fail without elevation.
- Firefox release **rejects unsigned XPIs**. Verified on Firefox 162: `xpinstall.signatures.required=false`
  and a Program Files `distribution/policies.json` with `ExtensionSettings.force_installed` pointing at
  a `file:///` XPI do not install the add-on at all (it never appears in `extensions.json`). Permanent
  install requires an **AMO-signed XPI** (unlisted signing at addons.mozilla.org) or Firefox Developer
  Edition/ESR with signature enforcement off. Signing needs the user's AMO session/API keys — never type
  their password or 2FA; ship the XPI plus a temporary-load helper and state the signing requirement plainly.
  AMO API keys are only usable if copied at creation: a later visit masks the secret (first 8…last 8)
  and requires an email confirmation before keys appear at all. If only the masked value remains, use
  the web submit flow (`/developers/addon/submit/` → **On your own** → upload the XPI).
- The XPI picker that Firefox opens is a native `#32770` dialog: it may be absent from the UIA root's
  children, its filename combo is exposed as a Pane (autoId 1090) that rejects `SetFocus`, and
  background `PostMessage` typing does not reach it — a blind Enter then uploads whatever row is
  selected. Do not burn time driving the picker: ask the user to select the `.xpi`, then continue with
  validation/signing from the page.

Full copy-paste recipe (manifests, registry keys, CRX packing, verification):
`references/browser-integration.md`.

## Delivery checklist

- `cargo build --release` → copy to `dist\`, run `--selftest` (9/9 here), then one real HTTPS download
  and compare SHA-256 with curl.
- Screenshots: main list, add dialog, settings; OCR-check for clipped labels.
- Leave `STATE.md` (paths, rebuild, open items) and a `docs/TEST-REPORT.md` with quoted evidence.
