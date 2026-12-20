#!/usr/bin/env python3
"""newapp.py - scaffold a buildable Android project from the starter template.

    python newapp.py myapp              # Java starter, package com.example.myapp
    python newapp.py myapp --kotlin     # Kotlin starter
    python newapp.py myapp --pkg ir.alikah.myapp --name "برنامه من"

The result builds immediately:

    python apkbuild.py myapp
"""
import os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TEMPLATE = os.path.join(SKILL, "templates", "starter")


def carve(template, dest, pkg, appname, kotlin):
    if os.path.exists(dest):
        sys.exit(f"[err] {dest} already exists")
    shutil.copytree(template, dest,
                    ignore=shutil.ignore_patterns("build", "*.keystore", "*.apk"))
    src = os.path.join(dest, "src")
    # mirror the package into a directory tree, drop the template's old tree
    old_pkg_dir = None
    for root, dirs, files in os.walk(src):
        for f in files:
            if f.endswith((".java", ".kt")):
                old_pkg_dir = root
                break
    texts = []
    for root, dirs, files in os.walk(dest):
        for f in files:
            if f.endswith((".java", ".kt", ".xml", ".json")):
                texts.append(os.path.join(root, f))
    # the template's own package, taken from its manifest, is what must be rewritten
    old_pkg = "com.alikah.notes"
    man = os.path.join(dest, "AndroidManifest.xml")
    m = re.search(r'package="([^"]+)"', open(man, encoding="utf-8").read())
    if m:
        old_pkg = m.group(1)
    for p in texts:
        s = open(p, encoding="utf-8").read()
        s = s.replace(old_pkg, pkg)
        open(p, "w", encoding="utf-8", newline="\n").write(s)
    if old_pkg_dir:
        newdir = os.path.join(src, *pkg.split("."))
        os.makedirs(newdir, exist_ok=True)
        for f in os.listdir(old_pkg_dir):
            os.replace(os.path.join(old_pkg_dir, f), os.path.join(newdir, f))
        # remove the empty template package tree
        d = old_pkg_dir
        while d.rstrip("/\\") != src.rstrip("/\\"):
            try:
                os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)
    cfg = os.path.join(dest, "apk.json")
    s = open(cfg, encoding="utf-8").read()
    s = re.sub(r'"appName":\s*"[^"]*"', '"appName": "%s"' % appname, s)
    s = re.sub(r'"appId":\s*"[^"]*"', '"appId": "%s"' % pkg, s) if '"appId"' in s else s
    open(cfg, "w", encoding="utf-8", newline="\n").write(s)
    # strings.xml app_name
    sp = os.path.join(dest, "res", "values", "strings.xml")
    s = open(sp, encoding="utf-8").read()
    s = re.sub(r'name="app_name">[^<]*<', 'name="app_name">%s<' % appname, s)
    open(sp, "w", encoding="utf-8", newline="\n").write(s)
    return dest


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        print(__doc__)
        return
    name = args[0]
    pkg = "com.example." + re.sub(r"[^a-z0-9]", "", name.lower())
    appname = name
    kotlin = "--kotlin" in sys.argv
    if "--pkg" in sys.argv:
        pkg = sys.argv[sys.argv.index("--pkg") + 1]
    if "--name" in sys.argv:
        appname = sys.argv[sys.argv.index("--name") + 1]
    dest = os.path.abspath(name)
    if kotlin:
        # the starter template is Java; the Kotlin starter lives beside it
        tpl = os.path.join(SKILL, "templates", "starter-kotlin")
        if os.path.isdir(tpl):
            TEMPLATE_ = tpl
        else:
            TEMPLATE_ = TEMPLATE
    else:
        TEMPLATE_ = TEMPLATE
    globals()["TEMPLATE"] = TEMPLATE_
    carve(TEMPLATE_, dest, pkg, appname, kotlin)
    print(f"[ok  ] created {dest}")
    print(f"       package {pkg}")
    print(f"       build: python {os.path.join(SKILL, 'scripts', 'apkbuild.py')} {dest}")


if __name__ == "__main__":
    main()
