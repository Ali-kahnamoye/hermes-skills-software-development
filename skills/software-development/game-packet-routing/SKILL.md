---
name: game-packet-routing
description: "Use when building game ping/latency or packet-routing tools."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux]
metadata:
  hermes:
    tags: [networking, gaming, wireguard, ping, packet-loss, riot, steam, iran, rust]
    related_skills: [rust-egui-windows-app, android-apk-cli, per-app-vpn-routing]
---

# Game packet routing / latency tools (verified on an Iranian connection)

## When to use

- the user wants a "ping/packet-loss booster" or a PacketRaft/ExitLag/WTFast-style
  tool, per-game routing, or relay selection
- you must measure real game latency and prove a relay actually helps
- you need per-game server discovery from a publisher's own API

## Per-game server discovery: what actually exists (measured)

| Publisher | Keyless source | Verdict |
|---|---|---|
| Valve (CS2 730, Dota2 570, Apex 1172470, PUBG 578080, Rust 252490, Brawlhalla 291550) | `https://api.steampowered.com/ISteamApps/GetSdrConfig/v1/?appid=N` → `pops.<code>.relays[].ipv4` + `port_range` + `typical_pings[]`; `ISteamDirectory/GetCMList/v1/?cellid=0` → CM `ip:27017` (TCP answers) | **the only keyless per-region IP:port API.** 54 POPs. Use it. |
| Riot (LoL, VALORANT) | none: `*.api.riotgames.com` 401, `riot-geo.pas.si.riotgames.com` 403/404, `status.riotgames.com` has no Statuspage JSON, `clientconfig.rpg.riotgames.com` returns `{}` | **Use the official local client API instead** (below) |
| Epic | `status.epicgames.com/api/v2/summary.json` | status only, no IPs |
| Blizzard / Supercell / Moonton / Garena / Tencent | status pages or plain hostnames | no usable API; treat as DNS-resolved hostname targets |

Riot's official local API (LCU) is the real answer for LoL:

- lockfile at `C:\Riot Games\League of Legends\lockfile`, format
  `LeagueClient:<pid>:<port>:<password>:https`
- `GET https://127.0.0.1:<port>/...` with `Authorization: Basic base64("riot:"+password)`
  and a TLS connector that accepts the self-signed cert (ureq + native-tls
  `danger_accept_invalid_certs`; rustls needs a custom verifier)
- `/riotclient/region-locale` → region (`EUW`), `/lol-gameflow/v1/gameflow-phase`
  → phase, `/lol-summoner/v1/current-summoner` → name,
  `/lol-gameflow/v1/session` → **`gameClient.serverIp` / `gameClient.serverPort`**
  while a game runs (`gameData.gameServerAddress` is usually empty!).
- LoL game servers ignore ICMP and their TCP ports, so a dead direct path is a
  *measurement*, not a bug: report it and offer a relay.

## Measuring: which probe to use per target

- ICMP via `IcmpSendEcho` (`windows-sys` `Win32_NetworkManagement_IpHelper`) —
  no admin, no raw socket.
- TCP SYN to the game's control port (27017 Valve CM, 5223 LoL chat) — works
  where ICMP is filtered and is the best generic "is this datacenter alive" test.
- UDP datagram round-trip only for servers that answer (DNS 53, STUN 19302,
  Steam CM 27017); games never echo.
- Percentiles: use **nearest rank** `idx = ceil(p/100*n)-1`; the
  `round((n-1)*p/100)` variant makes p50 of 4 samples report the 3rd value and
  will fail a sane unit test.
- Score = `p50 + 0.5*p95 + 1.5*jitter + 12*loss_pct` ranks candidate paths well.

## Free + legal relays (Iran-tested, Dec 2026)

- **Cloudflare WARP consumer**: anonymous registration
  `POST https://api.cloudflareclient.com/v0i1909051800/reg` with headers
  `User-Agent: okhttp/3.12.1`, `CF-Client-Version: a-6.10-2158` and body
  `{"key":<b64 pubkey>,"install_id":"","fcm_token":"","tos":"2021-09-01T00:00:00.000Z","model":"PC","type":"Windows","locale":"en_US"}` →
  `result.config.peers[0].public_key` (always `bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo=`),
  `interface.addresses.v4`, `client_id`.
- Endpoint IPs matter: `engage.cloudflareclient.com` resolves to
  `162.159.192.x/193.x/195.x` which are **blocked** from Iranian mobile
  networks; `188.114.96.1 … 188.114.99.1` on UDP 2408/500/1701/4500 complete a
  real WireGuard handshake and pass tunneled DNS (139–270 ms).
- **Reachability flips within the hour** on the same connection: UDP to those
  ports gets DPI-dropped while ICMP and TCP:443 to the same IPs stay healthy.
  Never hardcode "works"; probe every run and show the verdict.
- VPN Gate: DNS-poisoned/unreachable from Iran (vpngate.net → 10.10.34.35).
- Proton free: unreachable. Windscribe free: TCP 443 reachable but needs its client.
- Public SOCKS5 lists: no UDP ASSOCIATE → useless for games, and using someone's
  private keys/servers is illegal. Exclude.
- Self-hosted is the reliable path: ship a small UDP relay the user runs on any
  free tier (Oracle Always Free / Fly.io) with a token + duplication.

## Userspace WireGuard without a driver (the trick that made testing possible)

`boringtun` 0.6 + a plain `UdpSocket` gives a full WG handshake and lets you
send crafted IPv4 packets inside the tunnel — no admin, no TUN, no wintun:

- `Tunn::new(boringtun::x25519::StaticSecret::from(k), x25519::PublicKey::from(pk), None, None, 0, None)`
  (use `boringtun::x25519`, not your own `x25519-dalek`, or the types mismatch)
- start with `encapsulate(&[], out)` → `WriteToNetwork` = handshake initiation
- success test: `tunn.stats().0.is_some()` (there is **no** `is_established()`)
- wrap every `decapsulate` in a helper returning owned bytes (`Step::Net/Tunnel/Done/Err`) —
  the `&mut out` borrow otherwise fights the retransmit loop
- build IPv4/UDP and IPv4/ICMP packets yourself (checksum helper) and ping the
  *game server* inside the tunnel: that measures the relay path without the game
  cooperating.

Installing the tunnel for the game's own traffic still needs one admin step
(`wireguard.exe /installtunnelservice <conf>`); keep `AllowedIPs` down to the
game's server IPs so only that traffic takes the relay (split tunnel).

## Android

- Same Rust engine cross-compiles for `aarch64-linux-android` (NDK r27c).
  `ring`'s build script needs `CC_aarch64_linux_android` and
  `AR_aarch64_linux_android` exported or it exits 101.
- Put the binary at `jni/lib/arm64-v8a/lib<name>.so`; apkbuild packs it and the
  Java shell runs it from `getApplicationInfo().nativeLibraryDir`.
- No root → no ICMP (use TCP/UDP probes); but hand-built ICMP *inside* a
  WireGuard tunnel works, because the app creates the packet itself.
- On a POCO F4 GT (HyperOS) the phone's own mobile path blocked WARP UDP ports
  even while TCP 443 and UDP to STUN/DNS worked — expect per-device variance.

## Multi-app routing (several games at once)

WireGuard on Windows accepts many tunnels, but **not two interfaces with the same
inner address** — the second service exits with code 5010 and the tunnel silently
stays stopped. `wireguard.exe` also returns success for `installtunnelservice`
while the service later fails, so always read `Get-Service WireGuardTunnel$*`.

Working design (verified): group sessions by relay endpoint and give **each group
one tunnel** whose `AllowedIPs` is the union of every app's `/32` server IPs, named
neutrally (`raftroute`, `raftroute2`), never per game. Re-sync the whole set on any
add/remove (install needed groups, uninstall `raftroute*` + legacy per-game names).
Ingest: pre-flight a handshake before installing — a blocked relay that gets
installed black-holes the game's own traffic.

## UI/UX that made this app usable

- One primary action per screen (Connect). Everything else is secondary or hidden
  behind an Advanced toggle; a 3-step flow (game → path → connect) beats a sidebar
  of five pages.
- Progressive disclosure: collapse the game grid to a single row after the pick.
- Show one big number plus one plain sentence ("relay is 28 ms faster than direct") —
  not a table of p50/p95/jitter/loss. Captions above values, 8pt spacing, 44px hit
targets, keyboard parity (Enter / F5 / Esc).
- Tokens in one module (surfaces, text ramp, semantic colours, spacing, radii, type
  scale); no raw hex in views. Swiss dark: navy surfaces + one trust-blue primary,
  green only for good/connected, red only for destructive/failure.

## Honesty rules this domain forces

- Say which protocol produced each number, and mark "timeout" targets instead of
  inventing latency.
- Separate "single hop for a game that is not restricted" (LoL) from "two-stage
  path that also restores access" (VALORANT/Fortnite/Overwatch/Wild Rift).
- Show reachability live; free public relays have no SLA.
