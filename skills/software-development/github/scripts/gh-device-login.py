#!/usr/bin/env python3
"""GitHub OAuth device-flow login for the gh CLI, using Python's TLS stack.

Why Python: on Windows the bundled curl speaks schannel, which randomly fails or hangs the TLS
handshake to github.com on filtered networks, so a curl poller dies mid-login. Python's OpenSSL is
steady. The token is never printed and never reaches argv (it is piped to `gh auth login --with-token`
on stdin).

Usage:  python3 gh-device-login.py [scopes]        default: repo,read:org,gist,workflow

Run it as a BACKGROUND process and relay CODE/URL to the user the moment it prints:
    CODE: XXXX-XXXX
    URL:  https://github.com/login/device
Then watch for the final lines: LOGIN: <login> / IDENTITY: <name> <email> / LOGIN_COMPLETE.
Exit codes: 0 success, 1 expired/denied/network, 2 logged in but identity could not be read.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

CLIENT_ID = "178c6fc778ccc68e1d6a"  # gh CLI's public OAuth client id


def gh_exe():
    """Absolute gh path: PATH is stale in long-lived shells right after install."""
    hit = shutil.which("gh")
    if hit:
        return hit
    cands = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "gh", "bin", "gh.exe"),
        r"C:\ProgramData\hermes\bin\gh.exe",
        "/usr/bin/gh",
        "/usr/local/bin/gh",
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return "gh"


def post(url, fields, timeout=25):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def run(gh, args, stdin=None):
    return subprocess.run([gh, *args], input=stdin, text=True, capture_output=True, timeout=90)


def api(gh, *args, tries=3):
    """`gh api` right after --with-token occasionally returns empty: retry."""
    for i in range(tries):
        r = run(gh, ["api", *args])
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
        time.sleep(2)
    return ""


def finish(gh, token):
    r = run(gh, ["auth", "login", "--with-token"], stdin=token)
    print("GH_LOGIN_OK" if r.returncode == 0 else "GH_LOGIN_FAILED " + r.stderr.strip()[:200], flush=True)
    run(gh, ["auth", "setup-git"])

    login = api(gh, "user", "--jq", ".login")
    uid = api(gh, "user", "--jq", ".id")
    name = api(gh, "user", "--jq", ".name // empty")
    email = api(gh, "user", "--jq", ".email // empty")
    if not login:
        print("IDENTITY_UNSET: `gh api user` returned nothing", flush=True)
        return 2

    name = name or login
    email = email or f"{uid}+{login}@users.noreply.github.com"
    for k, v in (("user.name", name), ("user.email", email), ("init.defaultBranch", "main")):
        subprocess.run(["git", "config", "--global", k, v], capture_output=True, timeout=30)
    print("LOGIN:", login, flush=True)
    print("IDENTITY:", name, email, flush=True)
    print("LOGIN_COMPLETE", flush=True)
    return 0


def main():
    scopes = sys.argv[1] if len(sys.argv) > 1 else "repo,read:org,gist,workflow"
    gh = gh_exe()
    try:
        d = post("https://github.com/login/device/code", {"client_id": CLIENT_ID, "scope": scopes})
    except Exception as e:
        print("REQUEST_FAILED", type(e).__name__, str(e)[:200], flush=True)
        return 1

    device_code = d["device_code"]
    print("CODE:", d["user_code"], flush=True)
    print("URL: ", d.get("verification_uri_complete") or "https://github.com/login/device", flush=True)
    print(f"(expires in ~{d.get('expires_in', 900) // 60} min; polling every {d.get('interval', 5)}s)", flush=True)

    interval = max(5, int(d.get("interval", 5)))
    fails, start = 0, time.time()
    while time.time() - start < 780:
        time.sleep(interval)
        try:
            p = post("https://github.com/login/oauth/access_token", {
                "client_id": CLIENT_ID,
                "device_code": device_code,
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            })
        except Exception as e:  # transient drop: keep polling, never die on one bad packet
            fails += 1
            print(f"poll_error={fails} {type(e).__name__}", flush=True)
            if fails >= 30:
                print("NETWORK_STUCK", flush=True)
                return 1
            continue
        fails = 0

        if "access_token" in p:
            return finish(gh, p["access_token"])
        err = p.get("error", "")
        if err == "authorization_pending":
            print("pending", flush=True)
        elif err == "slow_down":
            interval += 5
            print(f"slow_down interval={interval}", flush=True)
        elif err in ("expired_token", "bad_verification_code"):
            print("CODE_EXPIRED", flush=True)
            return 1
        elif err == "access_denied":
            print("USER_DENIED", flush=True)
            return 1
        else:
            print("UNEXPECTED", json.dumps(p)[:200], flush=True)
            return 1
    print("LOCAL_TIMEOUT", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
