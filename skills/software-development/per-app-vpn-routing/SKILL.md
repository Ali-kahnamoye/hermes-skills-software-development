---
name: per-app-vpn-routing
description: "Use when only one app should use a VPN or proxy."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, macos, linux]
metadata:
  hermes:
    tags: [vpn, proxy, split-tunneling, network, isolation]
    category: software-development
    related_skills: [verification-before-completion]
---

# Per-app VPN / proxy routing

"Use the VPN only for this one app, don't tunnel the rest of the system" is a
routing question, not a client-settings question. Configure it in the client's
per-app split tunneling, then **prove** isolation with traffic measurements —
an empty or reset filter list silently tunnels everything and looks identical in
the UI.

## When to Use

Load this when the user says "use the VPN only for this app", "don't tunnel the
whole system", "route just this downloader through it", or asks you to verify
that a VPN install does not affect other running programs. Also load it before
diagnosing "app X stopped working after I installed a VPN" — the app is most
likely outside an include list and now runs on the ISP's blocked path.

## Rules that hold for every instance

- **Connect first, then choose the mode.** Several clients only render the
  split-tunneling page (and accept the mode change) while the tunnel is up.
- **Include-list mode, keyed by executable path.** Not "bypass these apps" — the
  inverse. In bypass mode the default is tunnel-everything and every app you
  forget to list leaks into the VPN; in include mode the default is direct and
the failure mode is only "nothing is tunneled" (which you can see and fix).
- **An empty include list means EVERYTHING is tunneled.** Clients state this in
their own confirm dialog. Add the target executable in the same minute you
  switch modes; never leave the switch flipped for later.
- **The rule is path-keyed.** Moving the folder, or replacing/updating the binary,
  silently drops the rule — the app then goes out unprotected and nobody notices.
  Tell the user this, and re-add after any relocation or update.
- **Port-free beats port-bound.** Prefer path-based routing over pointing the app
  at the client's local proxy port: those ports are chosen at connect time and
  change on reconnect, and hardcoding one breaks in a week.
- **Report the side effect before the user finds it.** Apps outside the include
  list now run on the normal ISP path, so destinations that needed the VPN
  (blocked sites, blocked APIs) stop working for them. That is the request
  working as asked — say it in the same breath as "configured".

## Procedure

1. **Snapshot the baseline** so "no impact on other apps" is a measurement, not
   a claim: default route and interface metric, the physical adapter's status,
   system proxy (`ProxyEnable`/`ProxyServer` under Internet Settings), and which
   other VPN clients are installed or running.
2. **Connect the client**, note its exit IP if the UI shows one.
3. **Set split tunneling to include/allow-list mode** for the target executable's
   full path (`Add .exe` → type the path → Open, or the file picker).
4. **Probe A — egress.** From a process you did NOT include (a CLI you launch
   yourself): fetch an IP echo service. It must return the real ISP address, not
   the VPN exit.
5. **Probe B — the discriminator.** Pick a destination that is blocked on the
   direct path and reachable through the VPN. The excluded process must FAIL on
   it; the included binary must reach it. This pair is what proves isolation;
   an egress-IP check alone can pass while routing is wrong.
6. **Exercise the real job end-to-end.** Start the actual download/sync/transfer
   through the app and watch it complete — the child process the app spawns is
   what the path rule matches, so this is the only proof the user's workflow
   works.
7. **Re-check after anything that reconnects the tunnel** (see pitfalls), then
   leave a short note file next to the app recording the mode, the included
   path, and how to undo it.

```bash
# A: excluded process -> real ISP IP
curl -s -m 15 https://icanhazip.com
# B: discriminated pair
curl -s -o /dev/null -m 15 -w '%{http_code}\n' https://www.youtube.com   # excluded: 000/timeout
timeout 90 ./included-tool.exe --simulate --print '%(resolution)s' <url>     # included: succeeds
```

## Pitfalls

- **A reconnect resets the split mode.** Observed on Lantern after the tunnel
  dropped mid-session: the mode reverted from include-only to bypass and the
  whole system was tunneled again, with the UI looking superficially normal.
  Cheap triggers to watch for: heavy traffic on the same uplink (a large USB push
  alongside USB tethering), Wi-Fi/interface changes, client auto-update. After
  any of those, re-open the split-tunneling page and re-run probes A and B.
- **TUN-based clients are never fully invisible.** Even in include-only mode they
  install a default route and their own resolver, and excluded apps resolve names
  through it — answers arrive as fake IPs in `198.18.0.0/15` while the client dials
  them out on the real interface. Consequence: excluded apps still leave with the
  real IP (good) but blocked destinations stay blocked for them (expected).
  Do not "fix" this by disabling DNS; it is how the design isolates traffic.
- **Never verify with a browser or client the user has open.** You cannot tell
  which process you are measuring, and page caches hide routing. Use a fresh CLI
  process for the excluded probe and the app's own bundled binary for the
  included probe.
- **Don't stop at "the settings look right".** Two clients installed at once means
  two tunnels fight for the default route; check `Get-NetAdapter` +
  `Get-NetRoute 0.0.0.0/0` to see whose adapter actually holds metric 0 before you
  attribute an IP change to the client you configured.
- If the vendor publishes no include-list (only "bypass"), do not silently accept
  it: build the bypass list or state plainly that system-wide tunneling cannot be
  avoided with that client, and offer a proxy-only alternative.

## Product notes

- `references/lantern-windows.md` — Lantern 11 on Windows: signature-verified
  install, the Flutter UI path for include-only mode, local proxy ports, TUN/DNS
  behaviour, and where its config lives.
