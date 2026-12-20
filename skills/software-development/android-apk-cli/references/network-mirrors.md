# Network reality for Android downloads from this host

Measured 2026-12-13. The machine sits behind a TUN tunnel with fake-IP DNS
(`dl.google.com` → `198.18.1.x`) and an exit node that Google sometimes answers
with a plain 404 page (1449 bytes) — **for every path**, including
`repository2-3.xml`, `platform-tools_r37.0.4-win.zip` and
`dl/android/maven2/...`.

That 404 is a *blocked host*, not a moved file. Retrying for an hour changes
nothing. Curl sometimes gets through and sometimes does not; the JVM never does.

## What actually works (probe before you plan)

```bash
probe(){ printf '%-58s ' "$1"; curl -s -o /dev/null -w '%{http_code} %{size_download}\n' \
  --max-time 15 -A 'Mozilla/5.0' -r 0-2048 "$1"; }
probe https://dl.google.com/android/repository/repository2-3.xml
probe https://redirector.gvt1.com/edgedl/android/repository/repository2-3.xml
probe https://maven.aliyun.com/repository/google/androidx/core/core/1.13.1/core-1.13.1.aar
probe https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/kotlin-stdlib/maven-metadata.xml
probe https://api.adoptium.net/v3/info/available_releases
probe https://github.com
```

Use `-r 0-2048` (range request) so a 250 MB archive costs 2 KB to test.

## Mirror table

| Need | Working host | Notes |
|---|---|---|
| SDK archives (platform-tools, build-tools, platforms, emulator, system images) | `https://redirector.gvt1.com/edgedl/android/repository/<file>` | Google's own CDN alias; same bytes, same SHA-1 as the repo XML lists |
| SDK index | `https://redirector.gvt1.com/edgedl/android/repository/repository2-3.xml` | 442 KB, refreshes weekly |
| System images index | `.../edgedl/android/repository/sys-img/android/sys-img2-3.xml` | per-tag indexes: `sys-img/google_apis/`, `sys-img/google_apis_playstore/` |
| Google Maven (AndroidX, Material, AGP) | `https://maven.aliyun.com/repository/google` | Aliyun mirror; range requests work |
| Maven Central | `https://repo.maven.apache.org/maven2` | direct, reliable |
| JDK | `https://api.adoptium.net/v3/binary/latest/21/ga/...` | redirects to GitHub assets |
| Kotlin, Gradle, misc | `https://github.com/<org>/<repo>/releases/download/...` | fastest host here (~1.5-7 MB/s) |

Dead ends measured in this session: `mirrors.cloud.tencent.com/AndroidSDK`
(no TCP), `mirrors.neusoft.edu.cn/android` (no TCP), `dl.google.cn` (no TCP),
`repo.huaweicloud.com/android` (404), `mirrors.aliyun.com/android` (404).

## Consequences for build systems

- **sdkmanager** → `Warning: Failed to download any source lists` / `IO exception
  while downloading manifest`. It is a JVM client; use `scripts/sdkpack.py`.
- **Gradle + AGP** → cannot resolve plugins or dependencies from Google Maven.
  Either point `repositories { }` at `maven.aliyun.com/repository/google` *and*
  `mavenCentral()` (works for library resolution, still fails for AGP marker
  lookups), or skip Gradle. This pipeline skips it.
- **`maven.py`** exists so a hand-built APK can still use AndroidX/Gson/etc.

## Download hygiene

Large files stall. Always resume and verify:

```bash
curl -L --retry 8 --retry-all-errors -C - --max-time 3600 -A 'Mozilla/5.0' \
     -o "$FILE" "$URL"
# then check size against the repo XML <size>, or the SHA-1 it publishes
```

Run it with `background=true` when > 100 MB; a foreground loop dies at the tool
timeout and only `-C -` gets those bytes back. `sdkpack.py` already does this and
validates the SHA-1 from `repository2-3.xml`.
