# Pipeline reference — every command, flag and artifact

Captured from real runs on build-tools 36.0.0 / JDK 21 / Kotlin 2.5.0.

## 1. Resources

```bash
BT=C:/dev/android-sdk/build-tools/36.0.0
$BT/aapt2.exe compile --dir myapp/res -o myapp/build/res.zip
```

`--dir` walks the whole `res/` tree and writes a zip of `.flat` files. A single bad
XML fails the whole compile — read the file name in the error, aapt2 reports the
source, not the output.

```bash
$BT/aapt2.exe link -o myapp/build/base.apk \
  -I C:/dev/android-sdk/platforms/android-36/android.jar \
  --manifest myapp/AndroidManifest.xml \
  --java myapp/build/gen \
  --min-sdk-version 26 --target-sdk-version 36 \
  --version-code 1 --version-name 1.0.0 \
  --auto-add-overlay \
  -R myapp/build/res.zip \
  -A myapp/assets
```

| flag | why |
|---|---|
| `-I android.jar` | the framework resource table; mandatory |
| `--java gen` | writes `gen/<pkg>/R.java` — javac needs it |
| `--min/--target-sdk-version` | without these the manifest values are used but NOT injected into the binary manifest |
| `--version-code/--version-name` | overrides the manifest; keep them in `apk.json` so upgrades work |
| `-R` (repeatable) | one per compiled resource zip **or per dependency AAR's res** |
| `-A assets` | copies `assets/` verbatim into the APK |
| `--auto-add-overlay` | lets an app resource override a library resource of the same name |

`aapt2 link` output already contains `AndroidManifest.xml`, `resources.arsc`
and `res/`, but **no dex** — that is the only thing left to add.

## 2. Java

```bash
javac -nowarn -Xlint:-options -encoding UTF-8 -source 17 -target 17 \
  -classpath "android.jar;build/classes;libs/*" \
  -d build/classes -sourcepath "src;build/gen" \
  $(find src build/gen -name '*.java')
```

`-bootclasspath android.jar` is rejected for `-source/-target` above 8
(`error: option --boot-class-path not allowed with target 17`). Put android.jar on
`-classpath` instead: javac then resolves `android.*` from it and `java.*` from the
JDK modules. d8 desugars whatever it emitted down to `--min-api`.

## 3. Kotlin

```bash
C:/dev/kotlinc/bin/kotlinc.bat -nowarn -jvm-target 17 \
  -classpath android.jar -d build/kotlin-classes $(find src -name '*.kt')
```

Then copy `build/kotlin-classes/**` into `build/classes` so both languages end up in
one d8 input set. kotlinc writes warnings to stderr and still exits 0 — check the
exit code, never the stream.

### Two things that must happen before kotlinc runs

1. **`R` has to be compiled first.** aapt2 emits `R.java`, and Kotlin cannot read
   Java sources — it needs `R.class` on its `-classpath`. So: `javac R.java` →
   `kotlinc -classpath android.jar;build/classes` → `javac` the app's Java (if any).
   Without this: `unresolved reference 'R'` on every `R.layout.*`.
2. **Do not call `kotlinc.bat` with a `;`-joined classpath.** cmd.exe splits the
   argument at `;`, so the compiler sees two separate args and reports
   `error: source entry is not a Kotlin file: ...\android.jar` followed by the
   real `unresolved reference` errors. Quote-wrapping the argument makes the batch
   file fail differently (`"" was unexpected at this time`). Drive the main class
   directly instead:

```bash
"$JAVA_HOME/bin/java" -cp C:/dev/kotlinc/lib/kotlin-compiler.jar \
  org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -nowarn -jvm-target 17 \
  -classpath "android.jar;build/classes" -d build/kotlin-classes src/**/*.kt
```

It is also faster: no batch/preloader startup.

## 4. Dex

```bash
d8 --release --min-api 26 --lib android.jar \
   --output build/dex \
   build/classes/**/*.class libs/*.jar kotlinc/lib/kotlin-stdlib.jar
```

- `--lib android.jar` gives d8 the framework signatures it needs for desugaring.
- `--min-api` decides which API polyfills get injected; it must not exceed the
  manifest's minSdk or the app crashes with `NoSuchMethodError` on old devices.
- Many classes in, one `classes.dex` out. If the app exceeds 64K methods d8 emits
  `classes2.dex` automatically — that is fine (multidex is native on API 21+).
- R8 (`$BT/r8.bat` or `sdkmanager/cmdline-tools/bin/r8.bat`) is the minifier; skip
  it until the app is real, it needs keep-rules or it strips your entry points.

## 5. Pack, align, sign

```python
# python, not zip -u: preserves entry order and lets us store the dex uncompressed
with zipfile.ZipFile("build/unsigned.apk", "a", zipfile.ZIP_DEFLATED) as z:
    zi = zipfile.ZipInfo("classes.dex", date_time=(1980, 1, 1, 0, 0, 0))
    zi.compress_type = zipfile.ZIP_STORED
    z.writestr(zi, open("build/dex/classes.dex", "rb").read())
```

```bash
$BT/zipalign.exe -p -f 4 build/unsigned.apk build/aligned.apk
$BT/apksigner.bat sign --ks myapp/debug.keystore --ks-key-alias androiddebugkey \
  --ks-pass pass:android --key-pass pass:android \
  --out build/app-1.0.0.apk build/aligned.apk
$BT/apksigner.bat verify --print-certs build/app-1.0.0.apk
```

Keystore generation (no Studio needed):

```bash
"$JAVA_HOME/bin/keytool" -genkeypair -keystore debug.keystore -alias androiddebugkey \
  -storepass android -keypass android -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Android Debug,O=Android,C=US"
```

The debug keystore is fine forever for sideloaded apps. Its key is public
(pass `android`), so never publish an app signed with it.

## Versioning and upgrades

`versionCode` must increase for every install-over (downgrade → 
`INSTALL_FAILED_VERSION_DOWNGRADE`). Same package name + same (or a release) key =
upgrade in place; a different key means "app not installed" until it is uninstalled.

## What the output should look like

```
[ok  ] aapt2 compile          0.1s
[ok  ] aapt2 link             0.4s
[ok  ] javac (2 files)        2.7s
[ok  ] d8 -> dex              2.6s
[ok  ] pack classes.dex       0.0s
[ok  ] zipalign               0.1s
[ok  ] apksigner sign         3.4s
[ok  ] BUILT notes-1.0.0.apk  (29 KB, 9.3s total)
```

A 29 KB APK is normal for a widget-only app with no libraries. Kotlin pushes it to
~1.4 MB (stdlib), Material adds ~1 MB of resources.
