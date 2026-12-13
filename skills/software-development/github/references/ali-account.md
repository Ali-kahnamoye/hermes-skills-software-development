# Ali's GitHub setup (account Ali-kahnamoye)

This user's GitHub home account. Use these facts instead of rediscovering them.

## Environment (verified on this box)

| Item | Value |
|---|---|
| GitHub account | `Ali-kahnamoye` |
| `gh` binary | `%LOCALAPPDATA%\Programs\gh\bin\gh.exe` (user dir is `C:\Users\nightmare` + backtick) |
| `gh` version | 2.106.1 (installed from the release zip, **not** winget — the MSI installer fails with error 1622 on this box) |
| PATH | `%LOCALAPPDATA%\Programs\gh\bin` is persisted on the **user** PATH; existing shells need `export PATH="$PATH:$LOCALAPPDATA/Programs/gh/bin"` |
| Auth store | `gh auth login --with-token` via GitHub OAuth device flow (gh public client id `178c6fc778ccc68e1d6a`), scopes `repo,read:org,gist,workflow` |
| git identity | `user.name` = `Ali-kahnamoye`, `user.email` = `368307443+Ali-kahnamoye@users.noreply.github.com` (the account has **no** public name/email — GitHub's id+login noreply address is what links commits to it) |
| Default branch | `main` (`git config --global init.defaultBranch main`) |
| Verified | 2026-12-13: repositories `idm-rs` (public, release `v1.0.0`) and `hermes-sandbox` created, pushed and read back from the API |

## Git credentials — the backtick trap (READ BEFORE ANY PUSH)

The bundled git (`%LOCALAPPDATA%\hermes\tools\git-*\`) ships a **system-level**
`credential.helper = !"C:/Users/nightmare`/…/git-credential-manager.exe"`. Because that path contains a
backtick and git hands the value to `sh -c` inside **double** quotes, every fetch/push dies with:

```
…git-credential-manager.exe get: -c: line 1: unexpected EOF while looking for matching ``'
fatal: could not read Username for 'https://github.com'
```

Fix that is in place (do not undo it):

1. Hardlink `gh.exe` to a backtick-free path (same binary, no 42 MB copy):
   `New-Item -ItemType HardLink -Path C:\ProgramData\hermes\bin\gh.exe -Target "$env:LOCALAPPDATA\Programs\gh\bin\gh.exe"`
2. In `~/.gitconfig`, a **helper list** where the empty value resets the broken system helper:
   ```
   [credential]
       helper =
       helper = !C:/ProgramData/hermes/bin/gh.exe auth git-credential
   ```
   (`git config --global --add credential.helper ''` then `--add credential.helper '!C:/ProgramData/hermes/bin/gh.exe auth git-credential'`)
3. `http.sslBackend = openssl` — Windows schannel randomly fails the TLS handshake to github.com
   from Iran; OpenSSL (and Python) work. Same reason curl-based polling was replaced by
   `scripts/gh-device-login.py`-style Python polling.

Sanity check after any config change: `git ls-remote https://github.com/Ali-kahnamoye/<repo>.git`
must list refs (an empty repo legitimately prints nothing, exit 0).

**Iran network reality:** `github.com` API/HTML is reachable (~0.5 s) but release-asset downloads
(`objects.githubusercontent.com`) crawl at ~35 KB/s and time out. Prefix any release/binary download
with `https://gh-proxy.com/` (measured 735 KB/s) — `https://ghfast.top/` also works but is slower.
`/dev/null` as a curl output target errors with `client returned ERROR on write` under MSYS; always
write to a real file in `$TMPDIR`. MSYS `tar` cannot open `.zip` — use `unzip`.

## Preflight for any GitHub task

```bash
export PATH="$PATH:$LOCALAPPDATA/Programs/gh/bin"   # only needed in old shells
gh auth status || echo "NOT AUTHENTICATED"
```

If not authenticated, run `bash scripts/gh-device-login.sh` **as a background process**
(`terminal(background=true, notify=true)`); it prints the `https://github.com/login/device` URL plus the
8-char code, polls, pipes the token into `gh auth login --with-token`, runs `gh auth setup-git`, and
exits with `LOGIN_COMPLETE`. Start it in the background so the code reaches the user while the poll
runs, and never echo the token. No `gh` binary at all → `bash scripts/gh-install-windows.sh`.

## Working style with this user

- Write to them in Persian (Farsi); keep code, commit messages, repo slugs and branch names in English.
- **Do NOT publish every project.** A repo is created only for the things the user explicitly asked to
  put on GitHub. Building something is not permission to publish it — if they didn't say "on GitHub",
  leave it local.
- Every repo that *is* created is public (standing instruction) — never ask again.
- **Never delete** a repo, branch, tag, release, file or commit unless the user asked for that exact
  deletion. When in doubt, make it private/archive instead of deleting.

## The recurring job: publish a local project

The user builds projects with Hermes and wants each one on GitHub. Default flow:

```bash
cd /path/to/project            # bash builtin cd, then native tools get C:/... paths
# 1. never publish junk or secrets
[ -f .gitignore ] || write one (venv/, __pycache__/, node_modules/, *.exe, dist/, .env, data/)
grep -ril "api[_-]key\|token\|password" --include=*.py --include=*.js . | head
# 2. init + first commit
git init -b main
git add -A && git commit -m "feat: initial commit"
# 3. create the remote and push in one shot
gh repo create <repo-name> --public --source . --remote origin --push \
   --description "<one line>"        # ALWAYS public for this user
```

- **Every repo is public** — the user's standing instruction (2026-12-13). Do not ask again and do not
  default to private. Before pushing, still scan for secrets (private keys, tokens, `.env`), because
  public means the world can read the first commit forever.
- Repo names: lowercase-with-hyphens; ask before using a Persian/space-containing name.
- README: write one, in Persian for Persian-language projects, English otherwise, unless told.
- A README that links images or files from an ignored build dir renders broken on GitHub: copy
  screenshots into `docs/screenshots/`, fix the links, and strip absolute local paths (`G:\...`) from
  the docs before the first commit.
- Later pushes: `git add -A && git commit -m "<conventional message>" && git push`.
- Verify after pushing: `gh repo view <owner>/<repo> --json name,visibility,defaultBranchRef,pushedAt`
  and `git status -sb` — never claim "pushed" without the remote read-back.
- `gh repo create <name> --source . --push` is **two** actions: the repo can be created and the push
  still fail (credential helper broken, TLS drop). The remote then already exists — fix the helper and
  run `git push -u origin main`; do not create the repo a second time.
- `gh` is a native binary: `--source`, `--notes-file` and release-asset paths must be Windows paths
  (`C:/…`, `G:/…`) or repo-relative. MSYS paths (`/tmp/x`, `/g/x`) are passed through verbatim and fail
  with "no matches found" / "cannot find the path".

## Every change to a PUBLISHED project ships a NEW VERSION (standing instruction, 2026-12-13)

Scope: projects the user explicitly asked to publish on GitHub. For those, every requested change must
come out as a new published version — not just a commit. Run the whole loop inside the same job:

1. Implement the change and re-run the project's own verification (`--selftest`, tests, a real use).
2. Bump the version where the project declares it (`Cargo.toml` / `package.json` / `pyproject.toml`).
   Semver: patch = fix, minor = new feature, major = breaking/behaviour change.
3. Rebuild the artifact **from the committed tree** and re-verify it.
4. Commit + push to `main`; the message names the version (`feat(v1.1.0): …`).
5. Tag + publish the release with the artifact attached:
   `gh release create vX.Y.Z <artifact> --title "<Project> vX.Y.Z" --notes-file <notes>`
   (repos with no binary still get a tag + notes-only release).
6. Read back: `gh release view vX.Y.Z --json tagName,name,assets` and
   `gh repo view <owner>/<repo> --json pushedAt` — never claim "published" without this.
7. Report the release URL + the asset's sha256 to the user.

Release notes: 3–6 bullets of what actually changed, plus the artifact hash and any "must do" step
(rebuild, reinstall the extension, re-run the installer).

## Repos published so far (source of truth on disk in the 3rd column)

| Repo | Visibility | Local path / notes |
|---|---|---|
| `Ali-kahnamoye/idm-rs` | public | `G:\overal\idm-rs` — Rust/egui segmented download manager, 47 files / ~12k lines, tag `v1.0.0` + release asset `IDM-RS.exe` (sha256 `0a43eef6…7b07`). `target/`, `dist/`, `browser-ext/key.pem` (private key) are gitignored; README screenshots live in `docs/screenshots/`. |
| ~~`hermes-sandbox`~~ | deleted 2026-12-13 | scratch repo used to verify auth/push; its removal required the `delete_repo` scope, which the token now carries (`gh repo delete <owner>/<repo> --yes`) |

## When `gh api` dies with TLS handshake timeouts

Go's HTTP client intermittently fails the handshake to api.github.com from this network while
Python's OpenSSL stack succeeds. Retry once or twice; if it keeps failing, do the REST call from
Python: `gh auth token | python script.py`, with `Authorization: Bearer $TOKEN` read from stdin
(never argv). Visibility changes need
`gh repo edit <owner>/<repo> --visibility public --accept-visibility-change-consequences`.

## Useful reads for this user

```bash
gh repo list Ali-kahnamoye --limit 30        # what exists already
gh repo view Ali-kahnamoye/<repo> --web      # hand them the browser link
gh browse -R Ali-kahnamoye/<repo>            # open current dir/ repo in browser
```

## Pitfalls seen here

- `winget install GitHub.cli` → MSI installer exits 1622 (installer log-file failure). Use
  `scripts/gh-install-windows.sh` instead of retrying winget.
- A bare `curl -o /dev/null` fails under MSYS; write to `$TMPDIR/probe.bin`.
- GitHub device codes expire in 15 min; `interval` starts at 5 s and must be raised by 5 s on `slow_down`.
- Two attempts died mid-flow: the poller must retry dropped requests (30 consecutive failures before
  giving up) and the user's 15-minute window is per code — regenerate only when they are at the browser.
- `gh repo delete` needs the `delete_repo` scope, which the default login scopes lack: run the device
  flow again with `repo,read:org,gist,workflow,delete_repo` (or `gh auth refresh -h github.com -s delete_repo`).
- Identity written right after login can land **empty** if the `gh api user` reads race the new token:
  always `git config --global user.name` afterwards and re-set both fields if blank.
- This box's `$HOME` is `C:\Users\nightmare\`` (backtick!). Quote every path that contains it, and
  never paste it inside a double-quoted PowerShell string (backtick = PS escape char) — use single quotes.
