---
name: antigravity-patch
description: Patch and run Google Antigravity in restricted regions.
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [antigravity, vpn, geo-block, ffmpeg, windows]
    related_skills: [lol-clip-montage, pro-video-director]
---

# Google Antigravity: location patch + first-run

## When to Use
Use when the user runs Google Antigravity from a restricted region (e.g. Iran) and hits "not available in your location", `loadCodeAssist/fetchUserInfo: EOF`, or `403 SUBSCRIPTION_REQUIRED (#3501)` / "You do not have a valid license"; when models won't load behind a VPN; or asks how to add video-editing capability to Antigravity.

Antigravity (Google's agentic IDE) shows "not available in your location". The community patcher `QNIX-Dev/eligibility-antigravity-patcher` binary-patches `language_server.exe` (the Go backend that decides `hasValidAuth`) to force the eligible path. It is a benign MCP/account-manager project (MIT); review still warranted.

**Working style:** drive and verify — run the curl probes and capture the window yourself instead of handing the user a checklist of things to check. This user wants the error actually fixed; a decision form that goes unanswered is a dead end, so prefer acting on the most likely fix and confirming the result.

## Patch workflow (Windows)
- Clone `https://github.com/QNIX-Dev/eligibility-antigravity-patcher` to a persistent dir (not /tmp). It can live in `~/eligibility-antigravity-patcher`.
- `python manager.py status` → autodetects targets (cli / manager / ide / extension). The desktop app's target is `AppData/Local/Programs/antigravity/resources/bin/language_server.exe` (category `manager`).
- **Close Antigravity first**: `MSYS_NO_PATHCONV=1 taskkill /IM Antigravity.exe /F` — otherwise the binary is locked → "permission denied".
- `python manager.py patch` → backs up `language_server.exe.agybak`, verifies, forces `hasValidAuth=true`. Re-run `status` to confirm `patched`.
- Restore: `python manager.py restore` (app closed).
- Use the standalone python that has pip: `...AppData\Local\Python\pythoncore-3.14-*/python.exe` (the Hermes venv python has no pip).

## TWO DIFFERENT gates — do not confuse them
1. **Client eligibility gate** (`hasValidAuth`) → fixed by the patch. Symptom: "not available in your location", app won't get past sign-in/setup.
2. **Server geo-block** on `daily-cloudcode-pa.googleapis.com` / `cloudcode-pa` / `generativelanguage` → returns **403** (Google block page) from sanctioned regions (Iran). Symptom: `Post "...v1internal:loadCodeAssist": EOF`, "Error Loading Models", `fetchUserInfo: EOF`. The patch CANNOT fix this — needs a real non-Iran VPN egress.
   - Diagnose: `curl -sS -m10 -A aidev_client -X POST -H "Content-Type: application/json" -d '{}' https://daily-cloudcode-pa.googleapis.com/v1internal:loadCodeAssist` → `403` = blocked, `401` = reached the real API (ok). Check exit: `curl https://1.1.1.1/cdn-cgi/trace` (`loc=IR` = still blocked).
   - Behavior is intermittent (401/403 flip) — the app may load models on one retry then fail. Keep the VPN stable.

### `#3501` SUBSCRIPTION_REQUIRED — usually a symptom of the geo-block, NOT a missing subscription
Raw error: `403 PERMISSION_DENIED`, `reason: SUBSCRIPTION_REQUIRED`, `domain: cloudaicompanion.googleapis.com`, `error_number: 1001`, message "You do not have a valid license of this product (#3501)" (fuller variant: "configured to use a Google Cloud Project but lack a Gemini Code Assist license").
- **Mechanism:** the free personal tier uses the `daily-cloudcode-pa` ("antigravity") endpoint. When that endpoint is geo-blocked (403), the client silently falls back to the licensed `gemini-cli` / `cloudcode-pa` (cloudaicompanion) path, which needs a Gemini Code Assist license → `SUBSCRIPTION_REQUIRED`. On a personal `@gmail.com` account this is most often the SAME geo-block as the EOF: the app's Go backend still exits Iran (a browser-extension-only VPN leaves the app on the Iranian route even while the browser browses freely).
- **Fix:** a system-wide / TUN VPN so `…/daily-cloudcode-pa.googleapis.com/v1internal:loadCodeAssist` returns 401, then relaunch. Secondary lever: pick a free/low model tier ("High" / Claude / GPT tiers need a subscription; free tier is Gemini low/Flash). If it persists with a provably-working exit, it is a real entitlement problem → complete Google age verification (myaccount.google.com selfie) or a Google AI Pro subscription.
- **Inspect the account without asking:** read `%APPDATA%\Antigravity\app_storage.json` → `agy.onboarding.lastLoginUsername` (signed-in email) and `agy.onboarding.lastLoginIsGcpTos` (`false` = personal free tier, `true` = a GCP-ToS project). A `@gmail.com` with `false` that still hits `#3501` points at the geo-fallback above, not a Workspace-license problem.

## Routing the app through a proxy
The Go backend does NOT use the Windows system proxy. Either:
- Enable the VPN's **TUN / Global** mode (routes all traffic), OR
- Launch with `HTTP_PROXY`/`HTTPS_PROXY=http://127.0.0.1:10808` (v2rayN mixed port); a `Desktop\Antigravity-Proxy.bat` launcher works.
- v2rayN default ports: SOCKS+mixed 10808. A dead node shows delay `-1 ms` and "connection forcibly closed" in its log.

## Pitfalls
- **"Restart to Update" overwrites the patch.** After any Antigravity update, `language_server.exe` is replaced → gate returns → re-run `patch` (app closed).
- mingw: `taskkill //IM` fails; use `MSYS_NO_PATHCONV=1 taskkill /IM ...`. A backtick in the `C:\Users\nightmare\`` path breaks double-quoted bash args — use single quotes.
- `open-vsx.org` (Antigravity's extension registry) is itself geo-blocked → installing extensions needs the same VPN.
- Driving the Antigravity window with `computer_use`: take a fresh `mode='som'` capture right before clicking an element by index (a stale or `vision` capture refuses it as `snapshot_id_required`). Typing into search boxes needs explicit user approval and often times out — instead read the saved `elements_*.json` from a `som` capture to enumerate a list (marketplace entries, model options) without typing.

## Video editing inside Antigravity
Plugins = **MCP servers + skills** (`Plugins → Customizations → Marketplace`). The only media/video ones in the official catalog: **invideo** (AI timeline editor; often shows "MCP error"), **Kling AI** (video gen), **Canva**. No ffmpeg/LoL plugin exists in-store. For real gameplay montage: `ffmpeg` is bundled at `~/AppData/Local/hermes/tools/ffmpeg-*/bin`, and a local MCP (`kinocut` Python / `OpenChatCut`) can give the agent local editing. Editing craft/taste lives in the Hermes skills `lol-clip-montage`, `pro-video-director`, `reels-video-editing`.
- Cloud media plugins (invideo/Kling) require the user's own sign-in to those services — never enter credentials for them.
