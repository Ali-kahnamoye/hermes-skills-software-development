# Lantern 11 on Windows

Product notes for `per-app-vpn-routing`. Lantern (getlantern/lantern) is open
source, signed by "Brave New Software Project, Inc.", and its Windows build is an
Inno Setup installer that self-elevates.

## Install (verified path)

```bash
gh api repos/getlantern/lantern/releases/latest \
  --jq '.tag_name, (.assets[] | "\(.name)\t\(.size)\t\(.browser_download_url)")'
# Windows x64: lantern-installer.exe (~140 MB)   Android: lantern-installer.apk (~55 MB)
curl -L --retry 8 --retry-all-errors -C - -o lantern-installer.exe <url>
```

Prove the file before running it:

```powershell
$s = Get-AuthenticodeSignature -LiteralPath $p   # Status Valid;
$s.SignerCertificate.Subject                     # CN="Brave New Software Project, Inc."
(Get-Item $p).Length -eq <asset size in bytes>   # exact match to the release listing
```

Silent install (Inno Setup switches; the `/LOG` is what you verify against):

```powershell
Start-Process -FilePath $exe -Wait -PassThru -ArgumentList @(
  '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/CURRENTUSER',"/LOG=$log")
```

- Installs to `C:\Program Files\Lantern` plus an HKLM uninstall key, so the
  installer elevates itself even when the calling shell is not admin.
- Shortcuts: `C:\Users\Public\Desktop\Lantern.lnk` and the all-users Start Menu.
- Its run entry executes `lanternd.exe install`, registering the service
  **LanternSvc** (a supervisor PID plus the daemon PID).

Verify from evidence, not from the exit code: tail the install log for
`Installation process succeeded` and `Process exit code: 0`, then
`sc query LanternSvc`, then launch `C:\Program Files\Lantern\lantern.exe`.

## Config location

`C:\ProgramData\Lantern` (config + logs) is ACL'd to the service account — a
non-admin shell gets *Permission denied*. Do not try to edit modes on disk; drive
the GUI.

## UI path for include-only split tunneling

The GUI is Flutter: `capture(mode="som", app="lantern")` exposes navigation rows
as `Button 'Tile: …'` elements, but the big on/off toggle on the home screen is
canvas-drawn and has no element — it needs a coordinate click (see the
`computer-use` skill's custom-drawn-UI section). Restarting `lantern.exe` returns
to the home screen; settings live in the service, so nothing is lost.

```
Settings -> VPN Settings -> Routing Mode    (Full Tunnel | Smart Routing)
                       -> Split Tunneling  (toggle ON)
                            mode: Bypass | Include only
                            Apps: "Add .exe" -> type the full path -> Open
Confirm dialog: "Switch to Include only?" -> Switch
```

The home card is the state readout: `VPN Status: Connected`, `Routing Mode: Full
Tunnel`, `Split Tunneling: Include only`, with `N Apps` on the split page.
**Full Tunnel + Include only** is the right combination for "only this app";
Full Tunnel alone tunnels everything, and an empty include list also tunnels
everything (the confirm dialog says so explicitly).

## Runtime facts

- While connected the daemon listens on `127.0.0.1:14985` (local API) and
  `127.0.0.1:14986` (HTTP proxy). Both are per-session — do not hardcode them in
  an app's config.
- It brings up `tun0` (10.10.1.1/…, default route with interface metric 0, DNS
  10.10.1.2). Excluded apps resolve names through Lantern's fake-IP DNS
  (`198.18.0.0/15`) but dial out on the physical interface, so their egress IP is
  the real ISP address.
- `lanternd.exe run` accepts only `--data-path/--log-path/--log-level/
  --environment`: there is no proxy-only CLI mode, so per-app routing must go
  through the GUI/service rather than a second headless daemon.

## Failure modes seen in practice

- The split mode reverted from **Include only** to **Bypass** after the tunnel
  re-handshook mid-session (heavy USB traffic on the same tethering cable). Re-read
  the split page and re-run the traffic probes after any reconnect.
- `INSTALL_FAILED_USER_RESTRICTED` while installing the Android build is MIUI's
  own gate, not Lantern — see the `android-custom-rom-flashing` skill.
- Uninstaller lives at `C:\Program Files\Lantern\unins000.exe`.
