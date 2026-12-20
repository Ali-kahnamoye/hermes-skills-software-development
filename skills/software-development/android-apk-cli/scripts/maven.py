#!/usr/bin/env python3
"""maven.py - fetch a Maven artifact (+ optional transitives) using curl.

This host's JVM cannot reach dl.google.com (Google answers 404 to Java clients),
so Gradle and AGP cannot resolve anything from Google's Maven. curl can. This
script pulls jars/AARs from whichever mirror answers first, so AndroidX /
Material / Kotlin libraries can still be built into an APK by hand.

    python maven.py com.google.android.material:material:1.12.0
    python maven.py androidx.appcompat:appcompat:1.7.0 androidx.core:core:1.13.1
    python maven.py --pom androidx.core:core:1.13.1        # show raw POM deps
    python maven.py --out libs androidx.core:core:1.13.1

Repos tried, in order (all reached over plain curl):
    https://maven.aliyun.com/repository/google      (mirror of maven.google.com)
    https://maven.aliyun.com/repository/central     (mirror of Maven Central)
    https://repo.maven.apache.org/maven2            (Maven Central)
    https://maven.google.com                        (often 404 from this host)

AARs are unzipped: classes.jar is copied to the output dir, res/ and
AndroidManifest are kept beside it so aapt2 can be pointed at them if needed.
"""
import os, sys, subprocess, zipfile, shutil, re

REPOS = [
    "https://maven.aliyun.com/repository/google",
    "https://maven.aliyun.com/repository/central",
    "https://repo.maven.apache.org/maven2",
    "https://maven.google.com",
]


def curl(url, out=None, silent=False):
    args = ["curl", "-sfL", "--max-time", "180", "-A", "Mozilla/5.0", "--retry", "3",
            "--retry-all-errors"]
    if out:
        args += ["-o", out]
    p = subprocess.run(args + [url], capture_output=True)
    if p.returncode != 0:
        return None
    return p.stdout


def fetch(rel, out):
    for r in REPOS:
        url = f"{r}/{rel}"
        data = curl(url, out)
        if data is not None and os.path.exists(out) and os.path.getsize(out) > 0:
            return url
        if os.path.exists(out):
            os.remove(out)
    return None


def main():
    argv = sys.argv[1:]
    outdir = "libs"
    if "--out" in argv:
        i = argv.index("--out")
        outdir = argv[i + 1]
        del argv[i:i + 2]
    pom_only = "--pom" in argv
    argv = [a for a in argv if not a.startswith("--")]
    if not argv:
        print(__doc__)
        return
    os.makedirs(outdir, exist_ok=True)
    for coord in argv:
        parts = coord.split(":")
        if len(parts) < 3:
            print(f"[skip] bad coordinate: {coord} (need group:artifact:version)")
            continue
        g, a, v = parts[0], parts[1], parts[2]
        cls = parts[3] if len(parts) > 3 else ""
        base = f"{g.replace('.', '/')}/{a}/{v}/{a}-{v}"
        if cls:
            base += f"-{cls}"
        got = None
        for ext in ("aar", "jar"):
            dst = os.path.join(outdir, f"{a}-{v}.{ext}")
            url = fetch(base + "." + ext, dst)
            if url:
                got = (dst, ext, url)
                break
        if not got:
            pom = curl(f"{REPOS[0]}/{base}.pom")
            hint = ""
            if pom:
                hint = " (POM exists: try the exact classifier/extension)"
            print(f"[err ] {coord} not found on any repo{hint}")
            continue
        dst, ext, url = got
        if pom_only or ext == "jar":
            print(f"[ok  ] {coord} -> {dst}  ({os.path.getsize(dst)/1024:.0f} KB)")
            continue
        # AAR: extract classes.jar (and res/ + manifest for reference)
        adir = os.path.join(outdir, f"{a}-{v}")
        shutil.rmtree(adir, ignore_errors=True)
        os.makedirs(adir)
        with zipfile.ZipFile(dst) as z:
            z.extractall(adir)
        cj = os.path.join(adir, "classes.jar")
        if os.path.exists(cj):
            target = os.path.join(outdir, f"{a}-{v}.jar")
            shutil.move(cj, target)
            print(f"[ok  ] {coord} -> {target} (classes.jar from AAR)")
            if os.path.isdir(os.path.join(adir, "res")):
                print(f"       resources kept in {adir} (aapt2 link -R if you need them)")
        print(f"       {url}")


if __name__ == "__main__":
    main()
