# Sideloading an APK over adb (and keeping the USB link alive)

Append to the flashing workflow when the job is "install this APK on my phone",
not "replace the OS".

## 1 — Get a trustworthy adb

Google's SDK host is intercepted on some ISPs: `dl.google.com` and
`dl-ssl.google.com` answer **HTTP 404 for every path**, including
`repository2-3.xml`, which looks like a moved file and is actually a blocked
host. Do not conclude the URL is wrong; probe the mirror family instead:

```bash
curl -sIL -m 20 "https://mirrors.cloud.tencent.com/AndroidSDK/platform-tools-latest-windows.zip" \
  | grep -iE '^(HTTP/|content-type|content-length)'   # 200 + application/zip = usable
```

Unpack and prove it is Google's build before driving a phone with it:

```bash
./platform-tools/adb.exe version   # "Android Debug Bridge version 1.0.41" + Version 3x
powershell -File check-sig.ps1     # Get-AuthenticodeSignature -> Status Valid, Subject CN=Google LLC
```

## 2 — Prove the device and the link before touching it

```bash
adb devices -l     # serial + product/model, e.g. 10b0e2ff ... model:21121210G
```

When the PC's own internet comes from the phone over **USB tethering**, the
phone enumerates as a `Remote NDIS Compatible Device` adapter (a separate
composite-USB function from the ADB interface), so adb and tethering coexist.
Measure it instead of assuming: record the adapter `Status`, the `0.0.0.0/0`
route and one HTTP fetch **before** the first adb command, and repeat both after
the transfer. Heavy traffic on that same cable is the real risk — a 55 MB push at
~27 MB/s did not drop the tether, but it was enough to make a VPN tunnel on the
same link re-handshake (re-verify anything that depends on that tunnel).

## 3 — MIUI/Xiaomi refuses adb installs by policy

```
adb install -r app.apk            -> Failure [INSTALL_FAILED_USER_RESTRICTED: Install canceled by user]
adb shell pm install -r /data/local/tmp/app.apk  -> same failure
```

This is not a timeout, a bad APK or a dropped cable: MIUI/HyperOS gates adb
installs behind **Developer options → Install via USB**, which needs a signed-in
Mi account and mobile data to enable. There is no shell-side bypass —
`settings put` does not move it. Do not burn turns on retries, and do not tell
the user the install worked.

Two honest outcomes:

- **User can flip the toggle** (Settings → Additional settings → Developer
  options → Install via USB): then `adb install -r` runs normally and you can
  verify with `adb shell pm list packages | grep -i <name>`.
- **Otherwise deliver the file and let them tap it** (this is the transfer they
  asked for, done directly over USB — no Phone Link/Bluetooth pairing needed):

```bash
adb push app.apk /data/local/tmp/app.apk
adb shell cp /data/local/tmp/app.apk /sdcard/Download/App-<version>.apk
adb shell rm -f /data/local/tmp/app.apk
adb shell content call --uri content://media --method scan_file \
  --arg /sdcard/Download/App-<version>.apk >/dev/null   # MEDIA_SCANNER_SCAN_FILE broadcasts are ignored on Android 10+
adb shell content query --uri content://media/external/file \
  --projection _id:_display_name:_size --where "_display_name='App-<version>.apk'"   # _size must be a real number, not NULL
adb shell md5sum /sdcard/Download/App-<version>.apk   # must equal the host hash
```

### If tapping the APK does nothing

- A stale or half-indexed MediaStore row is the usual cause: a `adb push`ed file can sit there with
  `_size=NULL`, and MIUI also keeps its own copy of anything received from the PC under
  `Download/Received from PC/<user>/` — the same filename then appears twice in Files and one entry can
  be unusable. Name the exact path in your instructions.
- `am start` with a `file://` URI lands in `MiuiResolverActivity` (the "open with" sheet), which users
  describe as "the installer doesn't open". With a content URI you can open the real installer directly:
  `am start -n com.google.android.packageinstaller/com.android.packageinstaller.InstallStart -a android.intent.action.VIEW -d content://media/external/file/<id> -t application/vnd.android.package-archive --grant-read-uri-permission`.
- `InstallStart` finishes immediately while the keyguard is locked (`dumpsys trust | grep deviceLocked`),
  so a locked phone looks like "nothing happens"; `PackageInstallerActivity` showing up in `logcat`
  before that is the proof that the APK parsed and the installer opened.

Then tell the user the exact path (Files → Downloads → …) and that they must
allow "install unknown apps" for the file manager.

## 4 — Integrity rules

- Match the APK against the release asset list (byte size) and hash it on both
  sides after the push — a truncated push installs as "app not installed" later
  and wastes a second round trip.
- Prefer the vendor's GitHub release asset; never a random APK mirror for a
  VPN/messaging client.
