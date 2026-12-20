---
name: android-apk-cli
description: "Build, sign and ship Android APKs without Studio or Gradle."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [android, apk, aapt2, d8, apksigner, kotlin, java, no-gradle, sideload]
    related_skills: [android-custom-rom-flashing, verification-before-completion]
---

# Android apps without Android Studio

Build a real, signed, installable APK from a folder of sources with nothing but the
Android SDK build-tools + a JDK. No Studio, no Gradle daemon, no 1 GB IDE download.
A rebuild is 3-10 s and works offline once the SDK is in place.

## When to Use

- the user wants an Android app, a phone-side tool, or "an app for my phone"
- the request is "without Android Studio / without Gradle / make me an APK"
- a small app must be patched and reinstalled repeatedly on a real phone
- anything in `android-custom-rom-flashing` stops at "now install this APK"

Do **not** reach for Gradle here: on this host the JVM cannot talk to Google at all
(see `references/network-mirrors.md`), so AGP dependency resolution fails and the
daemon adds 30-60 s per build for nothing.

## The toolchain on this machine (verified 2026-12-13)

| Piece | Path | Version |
|---|---|---|
| JDK | `C:/dev/jdk/jdk21` | Temurin 21.0.13 LTS |
| Android SDK | `C:/dev/android-sdk` | cmdline-tools 19.0 |
| build-tools | `C:/dev/android-sdk/build-tools/36.0.0` | aapt2 2.20, d8, apksigner 0.9, zipalign |
| platform | `C:/dev/android-sdk/platforms/android-36` | android.jar API 36 |
| platform-tools | `C:/dev/android-sdk/platform-tools` | adb 1.0.41 (37.0.4) |
| Kotlin | `C:/dev/kotlinc` | kotlinc-jvm 2.5.0 |
| projects | `C:/dev/android/` | `tools/`, `notes/` (Java), `salam/` (Kotlin) |

Deliberately **outside** the user profile: the home directory is
`C:\Users\nightmare\`` and that backtick breaks shell scripts, `aapt2` argument
parsing and some native tools. Never put an Android project under the home dir.

`ANDROID_SDK_ROOT=C:/dev/android-sdk`, `JAVA_HOME=C:/dev/jdk/jdk21`,
`KOTLINC=C:/dev/kotlinc/bin/kotlinc.bat` — export these in every build shell.

### Rebuilding the toolchain from zero (new machine)

```bash
mkdir -p C:/dev/dl C:/dev/jdk C:/dev/android-sdk
# 1. JDK (Adoptium; works over curl when Google does not)
curl -L -o C:/dev/dl/jdk.zip "https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jdk/hotspot/normal/eclipse"
# 2. cmdline-tools (gives sdkmanager/avdmanager; archives come from the CDN mirror)
curl -L -o C:/dev/dl/tools.zip "https://dl.google.com/android/repository/commandlinetools-win-13114758_latest.zip"
# 3. SDK packages WITHOUT sdkmanager (it cannot reach Google from a JVM here)
python C:/dev/android-sdk/tools/sdkpack.py install platform-tools "build-tools;36.0.0" "platforms;android-36"
# 4. Kotlin (GitHub releases always resolve here)
curl -L -o C:/dev/dl/kotlin.zip https://github.com/JetBrains/kotlin/releases/download/v2.5.0/kotlin-compiler-2.5.0.zip
```

`sdkpack.py` is a curl-based `sdkmanager --install`: it parses Google's
`repository2-3.xml`, picks the Windows archive, verifies the SHA-1, unzips into
the right `build-tools/<v>` / `platforms/<api>` folder and flattens the single
top-level directory Google's zips ship with.

## Build pipeline (what the tools actually do)

```
res/**.xml ──aapt2 compile──▶ res.zip ──aapt2 link──▶ base.apk + R.java
src/**.java|**.kt ──javac/kotlinc──▶ .class ──d8──▶ classes.dex
base.apk + classes.dex + assets ──zip──▶ unsigned.apk ──zipalign──▶ aligned.apk
                                                   ──apksigner──▶ signed.apk
```

One command does it all:

```bash
cd C:/dev/android && export ANDROID_SDK_ROOT=C:/dev/android-sdk JAVA_HOME=C:/dev/jdk/jdk21 \
  KOTLINC=C:/dev/kotlinc/bin/kotlinc.bat
python tools/apkbuild.py myapp          # -> myapp/build/myapp-1.0.0.apk
python tools/apkbuild.py myapp -v       # echo every tool invocation
python tools/apkbuild.py myapp --no-sign
```

It exits 0 only when `apksigner verify` passes. A Java app builds in ~9 s, a
Kotlin app (with `kotlin-stdlib` dexed in) in ~38 s, mostly kotlinc startup.

### Project layout

```
myapp/
  AndroidManifest.xml     # package=, uses-sdk, <application>, <activity>, permissions
  apk.json                # appName, versionCode/Name, minSdk, targetSdk, javaSource
  src/<pkg path>/*.java|*.kt
  res/{layout,values,drawable,mipmap-*,xml,font}/
  assets/                 # optional, copied verbatim (WebView pages, db seeds)
  libs/*.jar              # optional, dexed together with the app
  debug.keystore          # auto-created on first build (pass android / androiddebugkey)
```

Start from a template instead of an empty folder:

```bash
python C:/dev/android/tools/newapp.py demo --kotlin     # scaffolds templates/starter
```

## Languages and dependencies

- **Java**: `-source/-target 17`. `-bootclasspath android.jar` is illegal above
  source 8, so `android.jar` goes on `-classpath`; javac type-checks `java.*`
  against the JDK, which is fine because d8 desugars down to `--min-api`.
- **Kotlin**: kotlinc 2.5.0 emits plain JVM classes. Android has no Kotlin VM, so
  `kotlin-stdlib.jar` **must** be passed to d8 — `apkbuild.py` does this
  automatically. Missing stdlib shows up as `NoClassDefFoundError: kotlin/jvm/internal/Intrinsics`.
  Two Windows traps, both handled in `apkbuild.py` but worth knowing:
  **R must be compiled before kotlinc runs** (kotlinc cannot read `R.java`, only
  `R.class`), and **`kotlinc.bat` splits a `;`-joined `-classpath` into two
  arguments** because cmd.exe treats `;` as a separator and Python only quotes
  args containing spaces — the error is a surreal `source entry is not a Kotlin
  file: ...\android.jar`. The fix is to bypass the batch file and drive the
  compiler main class directly:
  `java -cp C:/dev/kotlinc/lib/kotlin-compiler.jar org.jetbrains.kotlin.cli.jvm.K2JVMCompiler ...`
- **Libraries**: `python tools/maven.py --out libs androidx.core:core:1.13.1` pulls
  from Aliyun's mirror of Google Maven (the direct Google host 404s here). AARs
  are unpacked and their `classes.jar` becomes a `libs/` entry. **AAR resources
  are not linked** — if the library needs its own `res/` (Material, AppCompat
  themes) add `libs/<artifact>/res` with `aapt2 link -R`, or avoid resource-bearing
  libraries and use platform widgets (`android.widget.*`) instead.

## Persian / RTL apps

- `android:supportsRtl="true"` in `<application>`, and
  `android:layoutDirection="rtl"` on each root layout — do not rely on the device
  locale, the user's phone may be `en-US`.
- Persian strings go straight into `res/values/strings.xml` written as UTF-8 with
  `newline="\n"`; `-encoding UTF-8` is already passed to javac.
- System fallback renders Persian fine (Noto Naskh). For a Vazirmatn look, drop the
  `res/font/vazirmatn.ttf` and set `android:fontFamily="@font/vazirmatn"`.
- Use `sp` for text and `paddingStart/End` (never `Left/Right`), otherwise the RTL
  mirror looks broken.

## Icons and assets without Studio

No Image Asset wizard, so: generate the launcher PNG at 48/72/96/144/192 px into
`res/mipmap-{m,h,xh,xxh,xxxh}dpi/ic_launcher.png` (a 20-line zlib+struct PNG
writer is enough — see `templates/starter/make_icon.py`), or use an adaptive
icon (`mipmap-anydpi-v26/ic_launcher.xml` + a vector foreground) with `minSdk 26`.

### Rust core inside the APK (no Gradle, no cargo-apk)

A Rust binary can be the whole engine with a thin Java shell. Verified end to end on a POCO F4 GT
(Android 14) with NDK r27c:

```bash
rustup target add aarch64-linux-android                     # std for android, ~30 MB
# project .cargo/config.toml: point at NDK clang, not the .cmd wrapper (CreateProcess can't run .cmd)
#   [target.aarch64-linux-android]
#   linker = "C:/dev/android-ndk-r27c/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe"
#   rustflags = ["-C", "link-arg=--target=aarch64-linux-android21",
#                "-C", "link-arg=--sysroot=C:/dev/android-ndk-r27c/toolchains/llvm/prebuilt/windows-x86_64/sysroot"]
cargo build --release --target aarch64-linux-android         # ~13 s, no deps
```

- NDK r27c windows zip is ~745 MiB from `redirector.gvt1.com/edgedl/android/repository/android-ndk-r27c-windows.zip`
  (16 MB/s here); unzip once to `C:/dev/android-ndk-r27c`.
- If `rustup target add` cannot reach `static.rust-lang.org`, point rustup at a mirror and retry:
  `RUSTUP_DIST_SERVER=https://mirrors.ustc.edu.cn/rust-static RUSTUP_UPDATE_ROOT=https://mirrors.ustc.edu.cn/rust-static/rustup rustup target add x86_64-linux-android`
  (rustup resumes from the `.partial` file, so a timed-out first attempt is not wasted).
- Build every ABI you will test on: the same core for `x86_64-linux-android` into `jni/lib/x86_64/` as well
  as `arm64-v8a`; `apkbuild.py` packs all ABI folders, and an emulator/x86 device will refuse (or crash on)
  an arm64-only APK.
- `apkbuild.py` now packs `<project>/jni/lib/<abi>/*.so` into `lib/<abi>/` as **stored** entries, so
  `zipalign -p` keeps them 4-byte aligned. Name the binary `lib<name>.so`.
- Manifest needs `android:extractNativeLibs="true"` (default is false for targetSdk ≥ 23) or the file
  never lands on disk and cannot be executed.
- Java side runs it with `new ProcessBuilder(new File(getApplicationInfo().nativeLibraryDir,
  "libtetherlinkd.so").getAbsolutePath(), ...)`; that directory is exec-capable for the app's uid.
  Read stdout lines for state (e.g. `READY`, `STATS up down`) instead of JNI; restart on crash.

Without an APK install you can still test the binary itself: `adb push` to `/data/local/tmp`,
`chmod 755`, run it there (shell uid has network) and `adb forward` its ports. For Java-only code the
`app_process` + d8 recipe above needs no NDK at all.

## Proving an APK is valid without installing it

When MIUI/other ROMs block installs and you must answer "is my APK broken?", ask the **device's own
parser** via `app_process` + reflection (works as shell, no root, no install):

```java
Class<?> cls = Class.forName("android.content.pm.PackageParser");
Method lite = cls.getDeclaredMethod("parsePackageLite", File.class, int.class); // static, quick check
lite.setAccessible(true); Object pl = lite.invoke(null, apk, 0);       // throws PackageParserException
Object parser = cls.getDeclaredConstructor().newInstance();           // public no-arg ctor on 14
Method pp = cls.getDeclaredMethod("parsePackage", File.class, int.class);
pp.setAccessible(true); Object pkg = pp.invoke(parser, apk, 0);       // full manifest/resources parse
```

Compile on the host (no android.jar needed — pure reflection), `d8` to a dex, push, then
`CLASSPATH=/data/local/tmp/check.dex app_process /system/bin CheckApk <apk>`. A `PARSE_OK` here plus
`aapt2 dump badging` + `apksigner verify` + `zipalign -c -p 4` is conclusive: the file is installable,
so look at the install *flow* (chooser, cloud verify, play protect) instead of the package.

## Getting the APK onto the phone

`adb devices -l` to get the serial. Then, in order:

1. `adb -s <serial> install -r build/app.apk` — works on stock Android and on
   Xiaomi **only if** Developer options → *Install via USB* is on (needs a Mi
   account + mobile data). MIUI otherwise returns
   `INSTALL_FAILED_USER_RESTRICTED: Install canceled by user` for both
   `adb install` and `adb shell pm install`, and for every `-i <installer>`
   spoof; there is no shell-side bypass.
   `pm install` also cannot read `/sdcard` (FUSE denied for system_server) —
   push to `/data/local/tmp/` first, but expect USER_RESTRICTED anyway.
2. Fallback that always works: `adb push build/app.apk /sdcard/Download/` and tell
   the user to tap it in Files (they must allow "install unknown apps" once).
3. Verify the push with `adb shell md5sum` against the host hash.

**HyperOS/MIUI also blocks the two usual automation escapes** (verified on a
POCO F4 GT, HyperOS V816 / Android 14): `adb shell input keyevent|tap` dies with
`SecurityException: Injecting input events requires INJECT_EVENTS`, and
`settings put` dies with `WRITE_SECURE_SETTINGS`. Raw `sendevent` is blocked by
SELinux even though shell is in the `input` group (`sendevent /dev/input/event0`
→ Permission denied), and the phone has no `su`. So a remotely-driven install
is impossible on such a device: either the user taps, or "Install via USB"
(Developer options, Mi account + SIM) is enabled. `pm install-create` +
`install-write` succeed (bytes accepted) while `install-commit` fails with
`INSTALL_FAILED_USER_RESTRICTED` — that error is the *guard*, never a bad APK.
Plan for one manual tap and make everything else work around it.

#### When tapping the APK does nothing (MIUI/HyperOS)

Work an evidence ladder before touching the build — the package is usually fine:

1. `md5sum` on the phone vs the host APK. Rules out a truncated push in one step.
2. `content query --uri content://media/external/file --projection _id:_display_name:_size --where "_display_name='x.apk'"`.
   Rows created by `adb push` can carry `_size=NULL`, and the same name can appear several times
   (`Download/...` plus MIUI's own `Download/Received from PC/<user>/...`), so the user may be tapping a
   half-indexed or wrong copy. Repair with
   `content call --uri content://media --method scan_file --arg /sdcard/Download/x.apk` and re-query until
   `_size` is real; then tell the user the exact path.
3. Launch the installer yourself, with a **content** URI:
   `am start -n com.google.android.packageinstaller/com.android.packageinstaller.InstallStart -a android.intent.action.VIEW -d content://media/external/file/<id> -t application/vnd.android.package-archive --grant-read-uri-permission`.
   A `file://` URI only reaches `MiuiResolverActivity` (the "open with" sheet) — which is exactly what
   users describe as "the installer doesn't open".
4. `dumpsys trust | grep deviceLocked` — `InstallStart` finishes immediately while the keyguard is
   locked. If `PackageInstallerActivity` appears in `logcat` before that, the APK parsed and the
   installer opened: the blocker is the screen, not the package.
5. Committing to a new keystore breaks upgrades (`INSTALL_FAILED_...` signature mismatch) — one
   certificate per package, bump `versionCode` for every rebuild. `apk.json` accepts
   `keystore` / `ksAlias` / `ksPass` when you want a release key instead of the debug one.

### Testing phone code without installing it

When install is blocked but the code is plain Java (sockets, protocol work), run
it headless with `app_process` — no root, no APK, real phone network:

```bash
# host: java.*-only classes -> dex
"$JAVA_HOME/bin/javac.exe" -encoding UTF-8 -source 17 -target 17 -d out/classes src/**/*.java
"$JAVA_HOME/bin/java.exe" -cp build-tools/36.0.0/lib/d8.jar com.android.tools.r8.D8 \
    --min-api 26 --output out/dex out/classes/<pkg>/*.class
adb push out/dex/classes.dex /data/local/tmp/x.dex
# phone: run a main() with the framework boot classpath
adb shell "CLASSPATH=/data/local/tmp/x.dex setsid app_process /system/bin <pkg>.ProxyMain 8888 >/data/local/tmp/x.log 2>&1 </dev/null &"
adb shell cat /data/local/tmp/x.log     # then adb forward + curl through it
```

`app_process` gives you the Android runtime as the `shell` user, so binding ports
and outbound sockets work; only framework components (services, UI) need the APK.

Details and the tethering caveats live in
`android-custom-rom-flashing/references/adb-app-install.md`.

## Verification before you claim it works

```bash
BT=C:/dev/android-sdk/build-tools/36.0.0
$BT/aapt2.exe dump badging build/app.apk | head -12   # package, minSdk, launchable-activity
$BT/apksigner.bat verify --print-certs build/app.apk  # signer DN + digests
unzip -l build/app.apk | grep -E 'classes.dex|resources.arsc'
```

- `INSTALL_PARSE_FAILED_NO_CERTIFICATES` → the APK was zipaligned **after**
  signing; the order is zipalign → apksigner, always.
- **Verify an emulator is actually booting before you wait on it.** `-accel off` is refused unless
  `ANDROID_I_WANT_MY_TCG=yes` is set, and a second instance on the same AVD dies with
  `Running multiple emulators with the same AVD` because an orphaned qemu still holds it — check
  `Get-Process *qemu*` / `adb devices` first. A serial listed as `device` proves nothing: sample
  `Get-Process qemu-system-* | Select CPU` twice a couple of minutes apart. If the CPU counter does not
  advance while `adb shell getprop` hangs, the guest is frozen, not booting — stop waiting and fall back
  to the real phone. (On this host WHPX and forced TCG both freeze this way, so budget exactly one probe.)
  (The emulator package itself downloads fine: `emulator-windows_x64-17110731.zip`
  — note the hyphen form; the `emulator_windows_x64-...` underscore names under
  the `emulators;latest` path return HTTP 404 / curl exit 22.)
- A device listing as `device` in `adb devices` but hanging on `adb shell` is a
  stalled guest, not a cable problem.

## Pitfalls

- **Never build under a path with a backtick/space/non-ASCII.** `aapt2` on Windows
  fails or silently mis-parses. `C:/dev/...` exists for exactly this reason.
- **d8 `--min-api` must be <= minSdk**, and `--lib android.jar` must be passed or
  desugaring picks the wrong java.* stubs.
- **Keep `classes.dex` stored (uncompressed)** in the zip: `zipfile.ZIP_STORED`.
  Compressed dex still runs but loads slower and breaks some `mmap` paths.
- **`resources.arsc` must be zip-aligned** — `zipalign -p -f 4` handles it; `-p`
  keeps uncompressed entries 4-byte aligned (needed for `.so`).
- **Sign after aligning.** Re-signing an aligned APK invalidates the alignment
  if you touch entries afterwards.
- **`android:exported` is mandatory** on every component with an intent-filter
  when targeting API 31+; aapt2 link fails without it.
- A debug keystore is fine for sideloading, but Google Play requires a release key
  with `--v1-signing-enabled` off and an AAB (`bundletool`), which this pipeline
  does not produce.
- **dl.google.com answers 404 to every JVM client here** (sdkmanager, Gradle,
  Tika-style fetchers) while curl works; `redirector.gvt1.com/edgedl/...` mirrors
  the same archives. Never conclude "the URL moved".

## Reference library

| File | Content |
|---|---|
| `references/pipeline-reference.md` | every tool invocation with flags, inputs/outputs, signing, versioning, multi-dex |
| `references/network-mirrors.md` | the dl.google.com 404 story, working mirrors, how to re-probe them |
| `references/recipes.md` | WebView shell, permissions, assets, splash, SQLite, notifications, intents, fonts |
| `references/alternatives.md` | apkforge, Kivy/Buildozer, Flutter CLI, Capacitor, Termux, Chaquopy — verdicts and when to switch |
| `scripts/apkbuild.py` | the builder (copy of `C:/dev/android/tools/apkbuild.py`) |
| `scripts/sdkpack.py` | curl-based SDK package installer |
| `scripts/maven.py` | dependency fetcher through mirrors |
| `scripts/newapp.py` | project scaffolder |
| `templates/starter/` | working Java starter (manifest, layout, RTL activity, icon generator) |
| `templates/starter-kotlin/` | same app in Kotlin, uses `R.*` from XML (proves the kotlinc→d8 path) |
