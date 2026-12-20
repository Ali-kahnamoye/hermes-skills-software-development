#!/usr/bin/env python3
"""apkbuild.py - build a signed Android APK with no Android Studio and no Gradle.

Chain:  aapt2 compile -> aapt2 link -> javac/kotlinc -> d8 -> zip -> zipalign -> apksigner

Project layout (everything except build/ can be edited):

    myapp/
      AndroidManifest.xml
      src/...                        # .java and/or .kt sources, package folders
      res/...                        # resources (layout, values, drawable, mipmap...)
      assets/...                     # optional, copied into the APK untouched
      libs/*.jar                     # optional extra jars (dexed together)
      apk.json                       # optional overrides (see DEFAULTS)

Usage:
    python apkbuild.py [project_dir] [--release] [--no-sign] [--print-cmd] [-v]

Env: ANDROID_SDK_ROOT (else C:/dev/android-sdk), JAVA_HOME (else C:/dev/jdk/jdk21),
     KOTLINC (auto-detected at C:/dev/kotlinc/bin/kotlinc.bat)

Exit code 0 only when the APK exists and apksigner verify passes.
"""
import json, os, re, shutil, subprocess, sys, time, zipfile, glob

DEFAULTS = {
    "appName": None,          # defaults to directory name
    "versionCode": 1,
    "versionName": "1.0",
    "minSdk": 26,
    "targetSdk": 36,          # clamped to the installed platform
    "javaSource": 17,
    "minify": False,          # R8 (needs libs/r8.jar or build-tools; experimental here)
    "keystore": None,         # path; auto-created debug keystore if missing
    "ksAlias": "androiddebugkey",
    "ksPass": "android",
}

SDK = os.path.abspath(os.environ.get("ANDROID_SDK_ROOT", r"C:/dev/android-sdk"))
JDK = os.path.abspath(os.environ.get("JAVA_HOME", r"C:/dev/jdk/jdk21"))
VERBOSE = "-v" in sys.argv


def log(msg, ok=True):
    print(("[ok  ] " if ok else "[err ] ") + msg, flush=True)


def die(msg):
    print("[err ] " + msg, flush=True)
    sys.exit(1)


def run(cmd, cwd=None, label=""):
    if VERBOSE:
        print("    $ " + " ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace")
    if p.returncode != 0:
        print(f"--- {label} failed (exit {p.returncode}) ---", flush=True)
        print((p.stdout or "")[-4000:])
        print((p.stderr or "")[-8000:])
        die(f"{label} failed")
    # native Android tools chatter on stderr even on success
    return p


def latest(d):
    if not os.path.isdir(d):
        return None
    items = [x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))]
    items.sort(key=lambda s: [int(n) if n.isdigit() else 0 for n in re.split(r"[.]", s)])
    return os.path.join(d, items[-1]) if items else None


def find_tools():
    bt = latest(os.path.join(SDK, "build-tools"))
    plat = latest(os.path.join(SDK, "platforms"))
    if not bt:
        die("no build-tools installed - run: python <sdk>/tools/sdkpack.py install 'build-tools;36.0.0'")
    if not plat:
        die("no platform installed - run: python <sdk>/tools/sdkpack.py install 'platforms;android-36'")
    exe = ".exe" if os.name == "nt" else ""
    bat = ".bat" if os.name == "nt" else ""
    tools = {
        "aapt2": os.path.join(bt, "aapt2" + exe),
        "d8": os.path.join(bt, "d8" + bat),
        "zipalign": os.path.join(bt, "zipalign" + exe),
        "apksigner": os.path.join(bt, "apksigner" + bat),
        "androidjar": os.path.join(plat, "android.jar"),
        "javac": os.path.join(JDK, "bin", "javac" + exe),
        "keytool": os.path.join(JDK, "bin", "keytool" + exe),
    }
    kotlinc = os.environ.get("KOTLINC") or r"C:/dev/kotlinc/bin/kotlinc.bat"
    tools["kotlinc"] = kotlinc if os.path.exists(kotlinc) else None
    for k in ("aapt2", "d8", "zipalign", "apksigner", "androidjar", "javac", "keytool"):
        if not os.path.exists(tools[k]):
            die(f"missing tool {k}: {tools[k]}")
    return tools


def api_of(platform_dir):
    return int(os.path.basename(platform_dir).split("-")[-1])


def ensure_keystore(path):
    if os.path.exists(path):
        return
    log(f"creating debug keystore {path}")
    run([T["keytool"], "-genkeypair", "-keystore", path, "-alias", CFG["ksAlias"],
         "-storepass", CFG["ksPass"], "-keypass", CFG["ksPass"], "-keyalg", "RSA",
         "-keysize", "2048", "-validity", "10000",
         "-dname", "CN=Android Debug,O=Android,C=US"], label="keytool")


def write_file(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def main():
    global T, CFG
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    proj = os.path.abspath(args[0] if args else os.getcwd())
    if not os.path.isdir(proj):
        die(f"not a directory: {proj}")
    t0 = time.time()
    build = os.path.join(proj, "build")
    gen = os.path.join(build, "gen")
    cls = os.path.join(build, "classes")
    for d in (build, gen, cls):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(gen, exist_ok=True)
    os.makedirs(cls, exist_ok=True)

    T = find_tools()
    cfg_path = os.path.join(proj, "apk.json")
    CFG = dict(DEFAULTS)
    if os.path.exists(cfg_path):
        CFG.update(json.load(open(cfg_path, encoding="utf-8")))
    CFG["appName"] = CFG["appName"] or os.path.basename(proj)
    platform = latest(os.path.join(SDK, "platforms"))
    CFG["targetSdk"] = min(int(CFG["targetSdk"]), api_of(platform))

    manifest = os.path.join(proj, "AndroidManifest.xml")
    res = os.path.join(proj, "res")
    src = os.path.join(proj, "src")
    assets = os.path.join(proj, "assets")
    libs = os.path.join(proj, "libs")

    # ---------- 1. resources ----------
    t = time.time()
    reszip = os.path.join(build, "res.zip")
    if os.path.isdir(res):
        run([T["aapt2"], "compile", "--dir", res, "-o", reszip], label="aapt2 compile")
    log(f"aapt2 compile        {time.time()-t:5.1f}s")

    # ---------- 2. link -> base.apk + R.java ----------
    t = time.time()
    base = os.path.join(build, "base.apk")
    cmd = [T["aapt2"], "link", "-o", base, "-I", T["androidjar"],
           "--manifest", manifest, "--java", gen,
           "--min-sdk-version", str(CFG["minSdk"]),
           "--target-sdk-version", str(CFG["targetSdk"]),
           "--version-code", str(CFG["versionCode"]),
           "--version-name", str(CFG["versionName"]),
           "--auto-add-overlay"]
    if os.path.exists(reszip):
        cmd += ["-R", reszip]
    if os.path.isdir(assets):
        cmd += ["-A", assets]
    run(cmd, label="aapt2 link")
    log(f"aapt2 link           {time.time()-t:5.1f}s")

    # ---------- 3. compile sources ----------
    t = time.time()
    java_files = glob.glob(os.path.join(src, "**", "*.java"), recursive=True)
    kt_files = glob.glob(os.path.join(src, "**", "*.kt"), recursive=True)
    gen_files = glob.glob(os.path.join(gen, "**", "*.java"), recursive=True)

    # Kotlin needs R (and any other generated java) as *classes* on its classpath,
    # so the generated sources are javac'ed first when a Kotlin source is present.
    if gen_files and kt_files:
        run([T["javac"], "-nowarn", "-Xlint:-options", "-encoding", "UTF-8",
             "-source", str(CFG["javaSource"]), "-target", str(CFG["javaSource"]),
             "-classpath", os.pathsep.join([T["androidjar"], cls]),
             "-d", cls] + gen_files, label="javac (generated R)")
        java_files += gen_files
        gen_compiled = True
    else:
        gen_compiled = False
        java_files += gen_files
    if not java_files and not kt_files:
        die(f"no sources under {src}")

    # Kotlin next (javac can then see Kotlin classes and vice versa via the same dir)
    ktlibs = []
    if kt_files:
        if not T["kotlinc"]:
            die("Kotlin sources found but kotlinc not installed (set KOTLINC)")
        kout = os.path.join(build, "kotlin-classes")
        os.makedirs(kout, exist_ok=True)
        ktargs = ["-nowarn", "-jvm-target", "17",
                  "-classpath", os.pathsep.join([T["androidjar"], cls]),
                  "-d", kout] + kt_files
        if os.name == "nt":
            # kotlinc.bat splits the ";"-joined -classpath into separate args (cmd.exe
            # treats ';' as a separator, Python only quotes args containing spaces).
            # Drive the compiler main class with java.exe instead: no cmd layer.
            kroot = os.path.dirname(os.path.dirname(os.path.abspath(T["kotlinc"])))
            kjar = os.path.join(kroot, "lib", "kotlin-compiler.jar")
            javaexe = os.path.join(JDK, "bin", "java.exe")
            cmd = [javaexe, "-cp", kjar, "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler"] + ktargs
        else:
            cmd = [T["kotlinc"]] + ktargs
        # stderr carries warnings; kotlinc returns 0 unless real errors
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
        if p.returncode != 0:
            print((p.stdout or "")[-4000:]); print((p.stderr or "")[-8000:])
            die("kotlinc failed")
        for f in glob.glob(os.path.join(kout, "**", "*"), recursive=True):
            if os.path.isfile(f):
                dst = os.path.join(cls, os.path.relpath(f, kout))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(f, dst)
        log(f"kotlinc ({len(kt_files)} files)  {time.time()-t:5.1f}s")
    if java_files:
        # NOTE: -bootclasspath is illegal for -source/-target > 8, so android.jar goes on
        # the classpath. javac then type-checks java.* against the JDK's own modules; d8
        # desugars down to minSdk. Keep javaSource <= 17: d8 accepts up to Java 17 bytecode.
        cp = os.pathsep.join([T["androidjar"], cls] + (glob.glob(os.path.join(libs, "*.jar")) if os.path.isdir(libs) else []))
        cmd = [T["javac"], "-nowarn", "-Xlint:-options", "-encoding", "UTF-8",
               "-source", str(CFG["javaSource"]), "-target", str(CFG["javaSource"]),
               "-classpath", cp, "-d", cls,
               "-sourcepath", os.pathsep.join([src, gen])] + java_files
        run(cmd, label="javac")
        log(f"javac ({len(java_files)} files)   {time.time()-t:5.1f}s")

    # ---------- 4. dex ----------
    t = time.time()
    dexdir = os.path.join(build, "dex")
    os.makedirs(dexdir, exist_ok=True)
    class_files = glob.glob(os.path.join(cls, "**", "*.class"), recursive=True)
    if not class_files:
        die("no .class files produced")
    jars = glob.glob(os.path.join(libs, "*.jar")) if os.path.isdir(libs) else []
    if kt_files and T["kotlinc"]:
        # Android has no Kotlin VM: kotlin-stdlib must be dexed into the APK.
        kroot = os.path.dirname(os.path.dirname(os.path.abspath(T["kotlinc"])))
        for j in ("kotlin-stdlib.jar",):
            p = os.path.join(kroot, "lib", j)
            if os.path.exists(p):
                jars.append(p)
            else:
                die(f"kotlin stdlib not found at {p}")
    run([T["d8"], "--release", "--min-api", str(CFG["minSdk"]),
         "--lib", T["androidjar"], "--output", dexdir] + class_files + jars, label="d8")
    log(f"d8 -> dex            {time.time()-t:5.1f}s")

    # ---------- 5. repack apk with dex ----------
    t = time.time()
    unsigned = os.path.join(build, "unsigned.apk")
    shutil.copy2(base, unsigned)
    with zipfile.ZipFile(unsigned, "a", zipfile.ZIP_DEFLATED) as z:
        dex = os.path.join(dexdir, "classes.dex")
        if not os.path.exists(dex):
            die("d8 produced no classes.dex")
        zi = zipfile.ZipInfo("classes.dex", date_time=(1980, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_STORED      # store dex uncompressed: faster startup
        z.writestr(zi, open(dex, "rb").read())
    log(f"pack classes.dex     {time.time()-t:5.1f}s")

    # ---------- 6. zipalign ----------
    t = time.time()
    aligned = os.path.join(build, "aligned.apk")
    run([T["zipalign"], "-p", "-f", "4", unsigned, aligned], label="zipalign")
    log(f"zipalign             {time.time()-t:5.1f}s")

    # ---------- 7. sign ----------
    stem = CFG["appName"] if re.fullmatch(r"[A-Za-z0-9._-]+", CFG["appName"] or "") else os.path.basename(proj)
    out_name = f"{re.sub(r'[^A-Za-z0-9._-]', '_', stem)}-{CFG['versionName']}.apk"
    final = os.path.join(build, out_name)
    if "--no-sign" in sys.argv:
        shutil.copy2(aligned, final)
        log("skipped signing (--no-sign)")
    else:
        t = time.time()
        ks = CFG["keystore"] or os.path.join(proj, "debug.keystore")
        ensure_keystore(ks)
        run([T["apksigner"], "sign", "--ks", ks, "--ks-key-alias", CFG["ksAlias"],
             "--ks-pass", "pass:" + CFG["ksPass"], "--key-pass", "pass:" + CFG["ksPass"],
             "--out", final, aligned], label="apksigner sign")
        v = run([T["apksigner"], "verify", final], label="apksigner verify")
        log(f"apksigner sign       {time.time()-t:5.1f}s")

    size = os.path.getsize(final) / 1024
    log(f"BUILT {out_name}  ({size:.0f} KB, {time.time()-t0:.1f}s total)")
    print(final)
    return final


if __name__ == "__main__":
    main()
