# The other "no Android Studio" routes, and when one of them wins

Verdicts are for *this* host (Windows, no Java/Android initially, Google's hosts
partially blocked) and for an app that must end up on a real phone.

## Compared

| Route | Toolchain | Local build | Verdict here |
|---|---|---|---|
| **SDK build-tools + this pipeline** | aapt2/d8/apksigner + JDK (+kotlinc) | yes, 3-10 s | **chosen** — smallest surface, offline, no daemon, any Android API |
| **Gradle + AGP** | Gradle 8/9 + AGP | yes in theory | blocked: AGP + deps come from Google Maven, unreachable from the JVM here. Also ~40 s/build. |
| **apkforge** (PyPI) | Python wrapper over aapt2/javac/kotlinc/D8/R8 + pure-Python signer | yes | same chain as ours, packaged nicely (R8/AAB support). Good if you want AAB or minification without writing scripts; needs the same SDK anyway. |
| **Kivy + Buildozer** | Python → needs Linux/WSL/Docker + NDK (~3 GB) | no (Windows) | last resort: first build downloads 1-3 GB and often breaks on version drift |
| **Flutter CLI** | Dart + engine; `flutter build apk` | yes | legitimate no-Studio path (no IDE required) but 1.5 GB+ SDK, and it still needs the Android SDK underneath. Pick it only if the user wants Flutter's UI. |
| **React Native / Expo** | Node + Metro; **EAS cloud build** | cloud | the only route that needs *zero* local Android SDK: `eas build -p android` produces an APK/AAB in the cloud. Needs an Expo account and a queue. |
| **Capacitor / Cordova** | web UI + Android SDK | yes | fine, but you still need the SDK — it is this pipeline with extra steps |
| **Termux on the phone** | clang + aapt2/d8 in Termux | on-device | amusing, not practical: no signing toolchain parity, huge friction, battery-hungry |
| **Chaquopy / Briefcase** | Gradle plugin / Gradle | yes | both call Gradle → blocked here |
| **GitHub Actions** | `ubuntu-latest` ships Android SDK + JDK | cloud CI | **best for repeatable delivery**: push repo → artifact APK. Free minutes, no local SDK, and a shareable download link. Use it once the app has a repo. |
| **Google Colab** | Linux + apt + SDK | cloud notebook | works (install JDK + cmdline-tools, run this pipeline, `files.download('app.apk')`), but session limits and 10 s of setup each time make it worse than Actions for anything recurring |

## The decision rule

1. One small app, iterate fast, phone plugged in → **this skill** (`apkbuild.py`).
2. User wants Flutter/React UI → use their toolchain, but remember it still needs
the SDK from this skill.
3. Deliverable must be reproducible/shared → put the project in a GitHub repo and
build it with Actions (workflow: `actions/setup-java@v4` + `android-actions/setup-android`
+ `./gradlew assembleRelease` or `python tools/apkbuild.py`).
4. Publishing to Play → you need an AAB + a release keystore: `apkforge` or Gradle,
and a machine that can reach Google Maven.

## What none of these fix

- Release signing identity: Play requires one key forever; losing it means a new
  package name.
- Play policy: targetSdk floor rises every year (36 in 2026), 64-bit ABIs, data
  safety forms.
- Emulator: absent on this box regardless of build route (see SKILL.md).
