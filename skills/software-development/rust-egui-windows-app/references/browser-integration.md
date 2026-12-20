# Browser integration for a Windows desktop app

Reference recipe for wiring a native-messaging host + Chromium/Firefox extensions to a Rust exe.
All registry writes stay under `HKCU`; the single elevated step is the Chromium/Edge allowlist policy
(UAC) that lets an off-store extension stay enabled — see section 4.

## 1. Native messaging protocol

Chrome/Edge and Firefox use the same stdio framing:

```
[4-byte little-endian length][UTF-8 JSON]
```

Both directions. The host (`IDM-RS.exe --native-host`) loops until stdin closes, replies to each
message, and exits when the browser closes the pipe.

Message shape used here:

```json
{"action":"add","url":"https://example.com/file.zip","referer":"https://example.com/","cookie":"a=b","filename":"","user_agent":"…","conns":0}
```

`{"action":"ping"}` is a cheap health check that does not need the GUI running.

## 2. Native host manifests

Chrome/Edge (`dist\com.idmrs.host.json`):

```json
{
  "name": "com.idmrs.host",
  "description": "Native host",
  "path": "G:\\overal\\idm-rs\\dist\\IDM-RS.exe",
  "type": "stdio",
  "allowed_origins": ["chrome-extension://<extension-id>/"]
}
```

Registry values (default value of the key):

```
HKCU\Software\Google\Chrome\NativeMessagingHosts\com.idmrs.host
HKCU\Software\Microsoft\Edge\NativeMessagingHosts\com.idmrs.host
```

Firefox: `%APPDATA%\Mozilla\NativeMessagingHosts\com.idmrs.host.json`, with
`"allowed_extensions": ["idmrs@local"]` instead of `allowed_origins`.

## 3. Chromium extension: key, ID, CRX

```bash
openssl genrsa -out key.pem 2048
openssl rsa -in key.pem -pubout -outform DER -out pub.der
```

- `manifest.json` gets `"key": "<base64 of pub.der>"` so the ID is stable across machines/paths.
- ID = SHA-256(pub.der), first 16 bytes, each nibble `0..f` mapped to `a..p`.
- Pack with the branded browser itself:

```bat
chrome.exe --pack-extension="G:\path\ext" --pack-extension-key="G:\path\key.pem"
```

Output `ext.crx`, signed with that key. Keep `key.pem` for future updates with the same ID.

## 4. Install state: what actually happens

Register the external extension:

```
HKCU\Software\Google\Chrome\Extensions\<id>   path=<crx path>  version=1.0.0
HKCU\Software\Microsoft\Edge\Extensions\<id>  path=<crx path>  version=1.0.0
```

On the next browser start Chrome/Edge copy the CRX into the profile and list it at `location 3`
(external registry), **but** set `disable_reasons = 256` for off-store sideloads. Chrome then shows
"This extension is not listed in the Chrome Web Store…" and exposes **no enable toggle** — the card has
only Details/Remove. Do not burn time on UI Automation here: the `enableToggle` elements on the page
belong to other extensions, and `TogglePattern` on them flips an unrelated card.

The only working fix is an elevated allowlist policy, then a full browser restart:

```
[HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Google\Chrome\ExtensionInstallAllowlist]
"1"="<extension-id>"

[HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallAllowlist]
"1"="<extension-id>"
```

Apply via a `.reg` merged as administrator or an elevated PowerShell script (UAC prompt); a plain
`HKCU\Software\Policies` write fails with Access denied (user has ReadKey only). Kill **all** browser
processes, relaunch (`chrome.exe --restore-last-session`), then re-read `Secure Preferences`:
`disable_reasons` is gone/None and `chrome-extension://<id>/popup.html` loads instead of
`ERR_BLOCKED_BY_CLIENT`. Deleting the `Extensions\<id>` registry key makes Chrome uninstall the
external extension on the next start — re-add it before restarting if the policy route is used.

Automating the browser UI on Windows:

- Persian/other keyboard layout makes `SendKeys('chrome://extensions')` type Persian letters and the
  URL becomes a Google search. Activate the US layout (`LoadKeyboardLayout('00000409')` +
  `ActivateKeyboardLayout`) or set the clipboard and send Ctrl+V.
- UIA `BoundingRectangle` clicks need `SetProcessDpiAwareness(2)` in the automation process, otherwise
  coordinates are scaled and the click lands on the wrong control.
- A Chrome process owns several top-level windows; pick the one whose title matches the page, not the
  first `MainWindowHandle`, and scan all windows for the target text before giving up.
- A running Chrome ignores `chrome://` URLs from the command line; `--app=chrome://extensions` opens a
  blank/new tab. Use the omnibox (US layout/paste) or the Extensions toolbar menu.

Verify without launching a GUI:

```python
import json, os
p = os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data\Default\Secure Preferences")
d = json.load(open(p, encoding="utf-8"))
print(d["extensions"]["settings"]["<id>"]["disable_reasons"])  # 256 = off-store sideload
```

Do not try to open `chrome-extension://<id>/popup.html` as a test: with `disable_reasons` set, or with
`--load-extension` ignored, Chrome returns `ERR_BLOCKED_BY_CLIENT` and `chrome.runtime` is undefined.

## 5. Firefox

- Release builds enforce signing. Verified on Firefox 162: `xpinstall.signatures.required=false` is
  ignored, and a Program Files `distribution/policies.json` with
  `ExtensionSettings.force_installed` + `install_url: file:///…xpi` does **not** install the add-on —
  it never appears in the temporary profile's `extensions.json`. Release ignores the pref (Mozilla
  documents it for ESR/Developer Edition only); registry policies need admin.
- Permanent install path: sign the XPI as an **unlisted** add-on at addons.mozilla.org, then install
  the signed file (user click, or `force_installed` policy pointing at the signed XPI). Signing needs
  the user's AMO session/API keys; the agent must not type their password or 2FA. A prefilled
  "Sign in" button on accounts.mozilla.org does not restore an expired session — it returns to a
  logged-out hub, and repeated automated clicks hit a "Client Challenge" page; ask the user to log in
  once, then continue. `web-ext sign
  --source-dir … --api-key … --api-secret … --channel unlisted` is the scriptable route once the user
  has saved API credentials.
- AMO credential lifecycle: the API-keys page requires an **email confirmation** before it shows any
  keys (link sent to the account email; "Re-send email confirmation" otherwise). After generation the
  page masks the secret (`first8…last8`, 64-char total) and offers only Revoke/Regenerate — the full
  secret exists only in the generation view. Plan for the user to copy it to a local file at that
  moment, or skip keys and use the web submit flow: `/developers/addon/submit/` → distribution radio
  **On your own** → Upload page (`Browse. No file selected.`) → validator reports the selected
  filename on error, which is a quick way to confirm which file the dialog actually returned.
- No-account fallback: Firefox Developer Edition/ESR with `xpinstall.signatures.required=false`
  (separate browser/profile), or a temporary load via `about:debugging#/runtime/this-firefox` that is
  lost on restart.
- Firefox MV2 background script + `browser.*` promises; `"menus"` permission alongside
  `"contextMenus"`; `browser_specific_settings.gecko.id` must match `allowed_extensions`.

## 6. `idmrs://` protocol fallback

```
HKCU\Software\Classes\idmrs                      (default) = URL:IDM-RS Protocol
HKCU\Software\Classes\idmrs                      URL Protocol = ""
HKCU\Software\Classes\idmrs\shell\open\command   (default) = "<exe>" "%1"
```

Parse the URL with the `url` crate (`idmrs://add?url=…&referer=…&cookie=…`) and feed the same payload
path as the native host. Works from shortcuts and bookmarklets without any extension.

## 7. App-side forwarding

- Primary instance binds `TcpListener` on `127.0.0.1:47823` after parsing args but **before** creating
  the `Manager`; a second instance pings, forwards its payloads, and exits.
- If the host cannot connect, it writes the payload to `%TEMP%\idmrs-add-<pid>-<nanos>.json` and spawns
  the exe with `--add-file` (CREATE_NO_WINDOW).
- Register the host before the extension installs; both sides must agree on the extension ID.
