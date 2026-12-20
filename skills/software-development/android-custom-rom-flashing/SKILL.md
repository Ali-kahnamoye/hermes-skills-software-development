---
name: android-custom-rom-flashing
description: "Use when flashing a ROM/GSI or installing APKs over adb."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [Android, GSI, Treble, Samsung, Odin, TWRP, ROM]
    related_skills: [blocked-page-recovery, verification-before-completion]
---

# Android Custom ROM / GSI Flashing

Replacing a phone's OS with a GSI (or device ROM): choose it with verified sizes,
flash it without bricking, keep a way back. The user picks the ROM; you own the
facts, the files, and the rollback plan.

## When to Use

Load this when the user asks which custom ROM / Android version runs on their
phone, asks you to download a ROM, or wants you to unlock a bootloader and flash
it over USB (Samsung/Odin/TWRP, GSI, "make my slow phone faster with Android 12+").
Also load it before answering "is there a way back?" — rollback is designed
before the first write, not after it.

## Rules that hold for every instance

- **Architecture first.** Cheap/older phones are usually a 64-bit SoC with a
  32-bit userland: they need an `arm32_binder64` GSI (named `a64`, `a64_bvN`,
  `a64_bgN`) and are A-only. An `arm64-ab` image will silently never boot. Get
  the architecture from the device page in the Treble wiki
  (`raw.githubusercontent.com/TadiT7/treble_experimentations_wiki/master/<Device>.md`)
  or Treble Info on the phone — never from the SoC being 64-bit.
- **Check the partition ceiling.** The GSI's uncompressed `system` image must fit
  `system_root` (a 2.6 GB system partition is normal on 2020-era budget phones).
  Prefer the `vndklite` variant when space is tight.
- **Never promise "no bugs".** List the device-level breakages up front. On
  Samsung + Qualcomm GSIs VoLTE never works, so calls fall back to 3G/2G — on a
  network that has shut 3G down, that is a phone you cannot call from. Banking /
  Play-Integrity apps may refuse to run on an unlocked bootloader.
- **Knox is permanent.** Unlocking a Samsung bootloader trips Knox forever:
  Samsung Pass, Secure Folder and Wallet stop working and OTA stops. Say this
  before the first write, not after.
- **Correct the "just enable USB debugging" assumption.** Samsung flashes over
  Download mode + Odin; adb is not the transport, and unlocking wipes all data.
  Say both plainly instead of agreeing with the user's mental model.
- **Give the user's own steps as a numbered checklist**, one action per line,
  each with what the screen will show next, and put the single point of no
  return (the unlock long-press) in its own step after a backup confirmation.
  Hardware key presses are the only thing you cannot do for them, so make those
  unmissable. When they ask about a menu entry ("should I pick Reboot to
  bootloader?"), answer yes/no plus the correct alternative — not a tutorial.
- **Plan the return to Download mode before you leave it.** Unlocking wipes the
  phone and with it adb's authorization, so `adb reboot download` is gone after
  the wipe until Developer options are re-enabled by hand. Decide the way back
  (key combo first, minimal setup + USB debugging second) while the phone is
  still authorized.
- **Every number is measured.** Download sizes come from a GitHub API asset list
  or a `Content-Length` HEAD in this session. Anything unverified is labelled
  unverified, not rounded off from memory.

## Phase 0 — facts from the phone

Two sources, in this order: the device, then the user. With USB debugging on and
the phone booted, everything Phase 0 needs is one `adb shell` away — and it is
ground truth, whereas users misremember specs (a phone described as "4 GB RAM"
measured `MemTotal: 1853852 kB`):

```bash
adb -s <SERIAL> shell "getprop ro.product.model; getprop ro.build.display.id; \
  getprop ro.build.version.release; getprop ro.csc.sales_code; \
  getprop sys.oem_unlock_allowed; getprop ro.boot.flash.locked; \
  getprop ro.product.cpu.abilist; cat /proc/meminfo | head -1; df -h /data | tail -1"
```

`sys.oem_unlock_allowed=1` means the toggle can be enabled, `ro.boot.flash.locked=1`
means it is still locked, an `abilist` of `armeabi-v7a,armeabi` confirms the
32-bit userland (hence `a64`), and `ro.csc.sales_code` is the CSC the rollback
firmware must match. If adb is not installed, a GitHub-hosted portable ADB bundle (a release zip that
carries `adb.exe` + `AdbWinApi.dll`) is enough; unpack it and only trust it if
`adb version` prints a real Google build (`Android Debug Bridge version 1.0.41`,
`Version 35.x`). If adb is unavailable, ask the user for model + CSC
(Settings → About phone → software information) and **whether `OEM unlocking`
exists in Developer options**. Missing toggle = 7 days of network-connected
uptime before it appears; some carrier variants never allow it — that is a hard
stop, not a puzzle.

Then look up the last official firmware (SamFrew / SamMobile device page). A
user complaining that their phone is slow "on its old Android" is frequently
already on the final release — then the goal is a *lighter* ROM of the same or
newer Android, and you should say so instead of selling an upgrade.

## Phase 1 — build a real candidate set

Only projects that publish the right architecture count. Verify from asset
names: `system-squeak-arm32_binder64-ab-*` (TrebleDroid/PHH AOSP 12.1 v416) and
Andy Yan's LineageOS `a64` builds are the a64 ecosystem; `arm64-ab`-only
projects (ponces' AOSP/PE/Evo) are useless on an a64 phone no matter how good
their reputation.

Sizes and community signal in one call:

```bash
curl -sL 'https://api.github.com/repos/<owner>/<repo>/releases?per_page=3'
# -> assets[].name, assets[].size (bytes), assets[].download_count
```

`download_count` is the cheapest evidence of what actually boots on real
hardware. For unauthenticated API use keep under ~60 calls/hour; READMEs come
from `raw.githubusercontent.com` (no quota) and file sizes from a HEAD.

Device-specific "ports" are usually repacked GSIs. Check the project's own
status page for a boot claim; a port whose tracker reports "0% boot / readiness
R0" is not a candidate however new its Android version is.

Deliver a table — ROM | Android | download size | boot status on this device |
host and whether that host answers — and let the user choose before downloading.

## Phase 2 — host triage, then download

Probe every host you intend to use with one HEAD before you promise a file:

```bash
curl -sIL --max-time 20 -A 'Mozilla/5.0' "$URL" | grep -iE '^(HTTP/|content-length)'
```

Blocked-host handling belongs to `blocked-page-recovery`; the rule here is that
**the download plan must be built only on hosts that answered in this session**.
Prefer GitHub release assets: content-addressed, resumable, and usually reachable
where ROM forums and SourceForge are not. Never fetch a system image through a
generic proxy relay or an ad-wrapped file host — supply-chain risk on a boot
image is total.

Throttled or unstable links reset mid-transfer. Resume instead of restarting:

```bash
for i in $(seq 1 20); do
  curl -sL -C - --retry 4 --retry-delay 3 --retry-all-errors -A 'Mozilla/5.0' \
       -o "$FILE" "$URL"
  [ "$(stat -c%s "$FILE")" = "$EXPECTED" ] && break
  sleep 3
done
```

Run it in the background when the file is large, and report progress in bytes
("75% of 479,058,056") rather than in intent. Verify the final size (and a hash
when the project publishes one) before calling the file ready.

GitHub release assets throttle **per connection**, not per IP: one stream measured
63 KB/s, six streams 170 KB/s, twelve streams 290 KB/s on the same asset. When a
single connection crawls, split the file into ranged parts instead of waiting:

```bash
python scripts/pget.py "$URL" "$OUT" "$TOTAL_BYTES" 12   # parts/, resumes, assembles
```

Put any long retry loop in a script file (write_file) and run it with
background=true; a foreground loop dies at the command timeout mid-transfer, and
only `curl -C -` gets those bytes back.

## Phase 3 — flash (Samsung with Odin)

### Enter Download Mode with software, not fingers

On a Samsung unit whose buttons are unreliable (worn keys, cracked digitizer),
hardware combos fail and the user is left guessing. Enable USB debugging once and
use `adb -s <serial> reboot download` — it worked first try on the A11 where every
key combo had failed. Verify the arrival from the host side instead of asking:
the device re-enumerates as `VID_04E8 & PID_685D` («SAMSUNG Mobile USB CDC
Composite Device»).

**Download Mode has no software exit.** Once the screen reads *Downloading… Do not
turn off target* the bootloader ignores the power key; there is no adb, no Odin
"reset", and no command that reboots it. The only exits are a hardware force-off
(unplug the cable first, then hold Power, then Power+Vol Down, for 15–30 s each)
or draining the battery. Therefore: never park a phone in Download Mode while you
go do something else, and finish every flash in one session.

**The unlock prompt exists only on the warning screen.** Hold Vol+ ~7 s *before*
"Downloading…" appears; once it does, the window is gone and the phone has to be
power-cycled and re-entered. Say this to the user explicitly — otherwise they
hold Vol+ on the wrong screen and conclude the unlock is broken.

**After an unlock wipe, ask for nothing but adb.** The wipe reboots into Setup
Wizard with USB debugging off, so plan a second entry: walk the user through the
minimal setup (skip accounts, no PIN), have them enable USB debugging, then take
over with `adb reboot download`. Keys are the fallback, never the plan.

### Chain both tars in one session

Uncheck Odin's **Auto Reboot** and flash `vbmeta_disabled.tar` (AP) and the TWRP
tar (AP) back to back while the phone stays in Download Mode. One entry, one exit.
If Auto Reboot is left on, the first flash reboots the phone and the user has to
win the button lottery again.

Before pressing Start, confirm Odin's own log says `Added!!` and the ID:COM cell
shows a port; a later `Removed!!` means the device dropped and Start will fail.

1. `OEM unlocking` on. Getting into Download mode: hold **both volume keys
   first, then plug the USB cable**; if that never lands on the warning screen,
   stop guessing combos — with USB debugging on, `adb -s <SERIAL> reboot
   download` is deterministic and is what actually gets there. The stock
   recovery menu is not Download mode, and its "Reboot to bootloader" entry is a
   Samsung dead end (no fastboot on these SoCs).
2. Unlocking is hardware-only: long-press Vol+ ~7 s on the warning screen and
   confirm. Nothing over USB can do this step, and it wipes the phone.
3. Odin with **Auto Reboot unchecked**, then chain both tars inside the single
   Download-mode session you already have: AP = `vbmeta_disabled.tar` → Start →
   wait for PASS → Reset → AP = TWRP `.tar` → Start. Chaining matters because
   every extra Download-mode entry is another round of hardware-button roulette
   for the user.
4. TWRP: Advanced → Terminal → `multidisabler`, then `Wipe → Format Data`
   (removes file-based encryption; the GSI bootloops without it). Do everything
   after that over adb — TWRP runs adbd, so a cracked or dead digitizer cannot
   block the job.
5. Flash the GSI as **system image** through TWRP's liblp-aware "Install Image →
   System Image", not as a zip. Check for dynamic partitions first: `super` in
   `/dev/block/by-name` with `system`/`vendor`/`product` under `/dev/block/mapper`
   means there is no raw `by-name/system` to `dd` onto, and a raw write either
   fails or corrupts super. Trust TWRP with this only if its ramdisk carries
   `lptools`/`liblp` (grep it — see `references/verify-flash-artifacts.md`).
6. First boot on an SD450-class chip takes 5–15 minutes with a black screen —
   do not interrupt it.
7. If the user needs Google: `vanilla` GSIs ship no GMS at all, so pick the
   `gogapps` asset when they say they need Google services — it carries Play
   Store plus the **full** GMS core, only the bundled apps are the lightweight
   Go editions, and the rest installs from Play Store. First Play Store launch
   usually says "Device isn't Play Protect certified": register the GSF ID at
   `google.com/android/uncertified` and it settles. Play Integrity
   BASIC may pass; DEVICE/STRONG never will on an unlocked bootloader + GSI, so
   Google Pay and integrity-checking banking apps are the ones that break.

Two ways people brick here: flashing a recovery or firmware built for a sibling
model (A11 / M11 share a family name, not partitions), and letting the battery
drop mid-flash. Both are avoidable; neither is recoverable by waiting.

## Phase 4 — rollback, in order of preference

1. **TWRP partition dump of THIS phone, taken before flashing** — `boot`,
   `system`, `vendor`, `dtbo`, `vbmeta`, `product` to the PC or SD card. Exact,
   model-matched, and needs no download. This is the real answer to "can I go
   back?".
2. **Official firmware (model + CSC) via Odin** — the clean reset. Verify the
   firmware host answers *before* promising it: Samsung's FUS update servers feed
   SamFirm/Bifrost/Smart Switch recovery, so when FUS is blocked, none of those
   tools work either. Probe both endpoints rather than assuming:

```bash
nslookup fota-cloud-dn.ospserver.net          # NXDOMAIN = FUS DNS-poisoned
curl -s -o /dev/null -w '%{http_code}\n' --max-time 15 \
     https://cloud-neofussvr.sslcs.cdngc.net/ # 000 = TCP blocked
```

   A blocked FUS also kills Smart Switch's emergency-recovery firmware download,
   and the third-party mirror sites that do load (SamFrew, SamMobile) gate the
   actual files behind an account. In that situation step 1 stops being a
   nicety — the TWRP dump is the only rollback actually in hand, so say that to
   the user instead of "you can always reflash stock".
3. Heimdall only where Odin cannot run (Linux/macOS); its support for 2020+
   Samsung bootloaders is uneven, so treat it as a fallback, not a plan.

Say plainly that hard-brick odds are low (Download mode usually survives) but not
zero, and that Knox stays tripped after any rollback.

## Pitfalls

- Verify what is inside the artifacts, not just their sizes — see
  `references/verify-flash-artifacts.md`. A tar republished from a random repo
  can be a stock recovery under a TWRP filename, and `vbmeta` headers are
  **big-endian**: a little-endian parse reports "flags 0" and "version 16777216"
  on a perfectly good file, or hides that verification is still enabled.
- A forum post's file size is hearsay; re-measure.
- Do not model your answer on the user's framing ("Android 12+") before checking
  what the phone already runs — it may already be on Android 12 and the real win
  is debloating.
- If a `clarify` round times out, do not idle: download the lightest,
  most-compatible option as a fallback, verify its size, and keep the choice
  open in the next message.
- **When more than one phone is connected, prove which one you are driving.**
  Resolve the serial first — `adb devices -l` for the model string, plus the
  Windows portable-device registry (`HKLM:\SOFTWARE\Microsoft\Windows\Portable
  Devices\Devices` → `FriendlyName`, e.g. "Galaxy A11") — and pass `-s <SERIAL>`
  on every adb call. In Download mode a Samsung enumerates as `VID_04E8 &
  PID_685D` ("SAMSUNG Mobile USB CDC Composite Device") and shows in Odin as
  `0:[COMxx] Added!!`; a Xiaomi/POCO (`VID_2717`) never enters Odin's port list,
  so leaving it plugged in for USB tethering cannot mis-target the flash.
- **Drive Odin's file slots, not its tab strip.** The Log/Options/Pit tabs are
  not in the accessibility tree, and coordinate-guessing them burns captures;
  the user is sitting at the machine, so ask them for the single toggle you need
  (Options → uncheck Auto Reboot) and keep automation to AP selection and Start.
  Confirm `Added!!` for the right COM in the log before pressing Start.
- Device sheets for specific phones live in `references/` (start with
  `references/galaxy-a11-a11q.md`); add a sheet per device family rather than
  bloating this file. `scripts/pget.py` is the parallel resumable downloader used
  in Phase 2; `references/verify-flash-artifacts.md` holds the tar/boot-image/
  vbmeta inspection recipes. Sideloading an app (`adb install`, the MIUI
  `INSTALL_FAILED_USER_RESTRICTED` block, the push-to-Download fallback) and
  where to get a portable adb when the SDK host is intercepted are in
  `references/adb-app-install.md` — read it before promising an `adb install`.
