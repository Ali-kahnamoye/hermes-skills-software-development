# Browser integration for a Windows desktop app (HKCU, no admin)

Reference recipe for wiring a native-messaging host + Chromium/Firefox extensions to a Rust exe.
No administrator rights assumed: every registry write is under `HKCU`.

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
(external registry), **but** set `disable_reasons = 256` for off-store sideloads. The extension appears
in `chrome://extensions` switched off; one user toggle enables it. There is no non-admin way around
this: enterprise policy keys under `HKCU\Software\Policies\...` are ACL'd to administrators, and
Chrome 137+ ignores `--load-extension` in branded builds.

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

- Release builds enforce signing. `xpinstall.signatures.required=false` is ignored; a profile-level
  `distribution/policies.json` is not read; registry policies need admin. Verified by dropping an
  unsigned XPI into a temporary profile — Firefox deletes it.
- Ship the XPI and a loader that opens `about:debugging#/runtime/this-firefox`; permanent install
  requires signing the XPI as an unlisted add-on at addons.mozilla.org.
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
