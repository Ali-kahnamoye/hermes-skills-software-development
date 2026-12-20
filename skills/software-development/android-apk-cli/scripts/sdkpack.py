#!/usr/bin/env python3
"""sdkpack.py - install Android SDK packages without sdkmanager.

Why: on some networks the JVM cannot reach dl.google.com (Google answers 404 to
Java/sdkmanager/Gradle), while curl works fine. This tool does what
`sdkmanager --install` does, but downloads with curl.

Usage:
  python sdkpack.py list                            # list available packages
  python sdkpack.py list build-tools                # filter
  python sdkpack.py install build-tools;36.0.0 platforms;android-36 platform-tools
  python sdkpack.py installed                       # show what is in the SDK dir

Environment:
  ANDROID_SDK_ROOT (default C:/dev/android-sdk)
  SDKPACK_CACHE    (default <sdk>/../dl)
"""
import os, re, sys, json, hashlib, shutil, subprocess, zipfile, time
import xml.etree.ElementTree as ET

SDK = os.path.abspath(os.environ.get("ANDROID_SDK_ROOT", r"C:/dev/android-sdk"))
CACHE = os.path.abspath(os.environ.get("SDKPACK_CACHE", os.path.join(SDK, "..", "dl")))
REPO_PATH = "android/repository/repository2-3.xml"
# Ordered mirrors. dl.google.com answers 404 to this host's tunnel node part of
# the time; redirector.gvt1.com is Google's own CDN alias and usually survives.
BASES = [
    "https://dl.google.com/",
    "https://redirector.gvt1.com/edgedl/",
]
REPO_FILE = os.path.join(CACHE, "repository2-3.xml")

# package path -> on-disk directory
def pkg_dir(path: str) -> str:
    kind, _, ver = path.partition(";")
    return os.path.join(SDK, kind.replace("platforms", "platforms"), ver) if ver else os.path.join(SDK, kind)

def curl(args, retries=5):
    """Run curl with browser UA; the host TLS stack is the one that works."""
    base = ["curl", "-L", "--fail", "-A", "Mozilla/5.0", "--retry", str(retries),
            "--retry-delay", "2", "--retry-all-errors", "--connect-timeout", "20"]
    for attempt in range(retries):
        p = subprocess.run(base + args, capture_output=True)
        if p.returncode == 0:
            return True, p.stdout
        time.sleep(2)
    return False, (p.stderr or b"")[-400:]

def get(path_rel, dest, partial=False):
    """Download path_rel from the first mirror that answers with a real file."""
    last = None
    for base in BASES:
        url = base + path_rel
        args = ["--max-time", "3600"]
        if partial:
            args += ["-C", "-"]
        args += ["-o", dest, url]
        ok, err = curl(args)
        if ok and os.path.getsize(dest) > 0:
            return url
        last = err
    return None

def fetch_repo(force=False):
    os.makedirs(CACHE, exist_ok=True)
    fresh = os.path.exists(REPO_FILE) and (time.time() - os.path.getmtime(REPO_FILE) < 7 * 86400)
    if force or not fresh:
        url = get(REPO_PATH, REPO_FILE)
        if not url:
            if os.path.exists(REPO_FILE):
                print("[warn] repo refresh failed, using cached copy", file=sys.stderr)
            else:
                sys.exit(f"[error] cannot download {REPO_PATH} from any mirror")
    return ET.parse(REPO_FILE).getroot()

def packages(root):
    out = []
    for p in root.iter("remotePackage"):
        path = p.get("path") or ""
        rev = p.find("revision")
        def g(tag, node=rev):
            e = node.find(tag) if node is not None else None
            return (e.text or "").strip() if e is not None else ""
        ver = ".".join(x for x in (g("major"), g("minor"), g("micro")) if x)
        if rev is not None and g("preview") == "true":
            ver += "-preview " + (g("preview", rev) or "")
        best = None
        for a in p.findall("archives/archive"):
            host = a.find("host-os")
            host = host.text if host is not None else "any"
            if host not in ("windows", "any"):
                continue
            arch = a.find("host-arch")
            arch = arch.text if arch is not None else "any"
            if arch not in ("x64", "any"):
                continue
            url = a.find("complete/url")
            size = a.find("complete/size")
            sha = a.find("complete/checksum")
            if url is None:
                continue
            best = dict(url=url.text, size=int(size.text) if size is not None else 0,
                        sha1=sha.text if sha is not None else None,
                        host=host, arch=arch)
            break
        if best:
            best.update(path=path, version=ver, channel="(preview)" if p.get("channel") == "channel-3" else "")
            out.append(best)
    out.sort(key=lambda x: x["path"])
    return out

def sha1sum(fn):
    h = hashlib.sha1()
    with open(fn, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def install(pkg):
    root = fetch_repo()
    pkgs = packages(root)
    matches = [p for p in pkgs if p["path"] == pkg]
    if not matches:
        fuzzy = [p for p in pkgs if p["path"].startswith(pkg.partition(";")[0])]
        print(f"[error] no package '{pkg}'. Candidates: "
              + ", ".join(sorted({p['path'] for p in fuzzy})[:12]))
        return False
    p = matches[0]
    dest = pkg_dir(p["path"])
    if os.path.isdir(dest) and os.path.exists(os.path.join(dest, "source.properties")):
        print(f"[skip] {p['path']} already installed at {dest}")
        return True
    os.makedirs(CACHE, exist_ok=True)
    name = p["url"].split("/")[-1]
    zf = os.path.join(CACHE, name)
    need = p["size"]
    if not (os.path.exists(zf) and os.path.getsize(zf) == need):
        print(f"[get ] {p['path']} {p['version']}  ({need/1e6:.1f} MB)", flush=True)
        url = get("android/repository/" + name, zf, partial=True)
        if not url:
            print("[error] download failed on every mirror")
            return False
        print(f"[ok  ] downloaded from {url.split('/')[2]}")
    if p["sha1"] and sha1sum(zf) != p["sha1"]:
        print("[error] checksum mismatch, deleting archive")
        os.remove(zf)
        return False
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zf) as z:
        z.extractall(dest)
    # Google's archives wrap everything in one top-level folder; flatten it.
    entries = [e for e in os.listdir(dest) if e not in ("source.properties", "package.xml")]
    if len(entries) == 1 and os.path.isdir(os.path.join(dest, entries[0])):
        inner = os.path.join(dest, entries[0])
        for e in os.listdir(inner):
            shutil.move(os.path.join(inner, e), os.path.join(dest, e))
        os.rmdir(inner)
    print(f"[ok  ] {p['path']} -> {dest}")
    return True

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "list":
        root = fetch_repo()
        flt = sys.argv[2] if len(sys.argv) > 2 else ""
        for p in packages(root):
            if flt and flt not in p["path"]:
                continue
            print(f"{p['path']:38} {p['version']:14} {p['size']/1e6:8.1f} MB")
    elif cmd == "installed":
        print(f"SDK: {SDK}")
        for kind in sorted(os.listdir(SDK)):
            kd = os.path.join(SDK, kind)
            if not os.path.isdir(kd) or kind in ("cmdline-tools", "tools"):
                continue
            for v in sorted(os.listdir(kd)):
                if os.path.exists(os.path.join(kd, v, "source.properties")):
                    print(f"  {kind};{v}")
    elif cmd == "install":
        ok = all([install(x) for x in sys.argv[2:]])
        sys.exit(0 if ok else 1)
    elif cmd == "refresh":
        fetch_repo(force=True)
        print("repo refreshed")
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
