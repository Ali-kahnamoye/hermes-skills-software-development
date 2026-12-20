# Samsung Galaxy A11 (`a11q`) — device sheet

Verified during a research + prep session; sizes below were measured from HTTP
headers / GitHub API, not from forum posts.

## Hardware and Treble facts

| Item | Value |
|---|---|
| Models | SM-A115F/DS (global), A115M (LATAM), A115U/U1 (US), A115W (Canada). CSC is per-unit — read `ro.csc.sales_code` (the surveyed phone was `MID`, Iraq); never infer it from the user's country |
| SoC | Snapdragon 450 (8× Cortex-A53 1.8 GHz, Adreno 506). RAM is SKU-dependent and **measured, not assumed** — the surveyed unit reported `MemTotal: 1853852 kB` (2 GB SKU) after the owner said "4 GB" |
| Treble arch | **`a64` = arm32_binder64, A-only.** `arm64-ab` GSIs do not boot. |
| Partition caps | `system_root` 2.6 GB, `product` 692 MB, `vendor` 522 MB |
| Last official firmware | `A115FXXS6CWK2` — One UI 4.1 / **Android 12**, patch 2023-11 |

Consequence: the stock phone is already Android 12. "Upgrade to Android 12+" is
not the win here — removing One UI's weight is. Custom ROM work on this model is
entirely GSI work.

US/Canada notes (from the Treble wiki): A115U has no unlock toggle and needs a
cross-flash to A115U1 firmware first; A115W reportedly has no OEM unlock at all.

## GSIs that fit and are known to boot

TrebleDroid / PHH **AOSP 12.1 v416** (`system-squeak-arm32_binder64-ab-*`), GitHub-hosted:

| Asset | Bytes | Notes |
|---|---|---|
| `...-ab-vanilla.img.xz` | 479,058,056 | lightest full build, no Google services |
| `...-ab-vndklite-vanilla.img.xz` | 470,059,992 | lite VNDK, best when `system` is tight |
| `...-ab-gogapps.img.xz` | 735,734,084 | Play Store + **full** GMS core; only the bundled apps are Go editions |

Measured after decompression: `vanilla` expands to 1,309,229,056 bytes (1.22 GiB)
and `gogapps` to 1,905,778,688 bytes (1.77 GiB), both inside the 2.6 GB cap. The
736 MB `gogapps` asset needs the parallel downloader on a throttled link
(`scripts/pget.py`, ~40 min at 12 streams).

Andy Yan's LineageOS 19.1 (Android 12L) and 20 (Android 13) `a64` builds are the
better daily drivers but live on SourceForge, which is unreachable from Iran
without a VPN — plan for a fallback GSI if the user has no VPN. Lineage 20 is
noticeably heavier on a Snapdragon 450; anything newer than 13 is not worth it.

## Recovery chain (GitHub-hosted, reachable)

From `github.com/3xp-l01t/Samsung-Galaxy-A115U1-Unofficial-TWRP` (raw paths):

- `twrp_images/twrp-3.6.0_afaneh92-a11q.tar` — 30,732,288 bytes (afaneh92's build, credited upstream)
- `other_files/vbmeta_disabled.tar` — 2,048 bytes

The repo also carries the step order: vbmeta first, factory reset, then TWRP,
then `multidisabler` in TWRP's terminal.

Both artifacts were inspected before use (recipes in
`references/verify-flash-artifacts.md`): the tar's ramdisk really is TWRP 3.6.0
(471 `TWRP` occurrences, `twres` present) and the vbmeta is an empty unsigned
`avbtool 1.1.0` image with `rollback_index` 2 — a deliberate verity-killer, not
a corrupt file. Neither tar carries an MD5 footer, so the classic `.tar.md5`
check does not apply to them.

## Operational lessons from the first flashing attempt

Every hardware route into Download Mode failed on the surveyed unit: both volume
keys + cable, `Power + Vol Down`, and the stock-recovery «Reboot to bootloader»
entry. `adb reboot download` worked on the first try. Treat adb as the primary
door for this family.

The unit then sat on *Downloading… Do not turn off target* and would not leave it:
30 s of Power (cable unplugged) and `Power + Vol Down` both did nothing, and
Odin's log flipped to `Removed!!` when the cable came out. There is no software
exit — budget for a battery drain if the keys stay deaf. Enter Download Mode only
when the flash is about to start.

The unlock prompt lives on the *warning* screen only; holding Vol+ after
"Downloading…" appears does nothing. After an unlock wipe the phone lands in Setup
Wizard with adb off, so the second Download Mode entry must be planned for (minimal
setup → enable USB debugging → `adb reboot download`).

## TWRP capabilities confirmed by unpacking the ramdisk

`system/bin/adbd` (1.5 MB), `system/bin/lptools` (94 KB) and
`system/bin/multidisabler` (4.3 KB) are all present, and the recovery binary
contains `liblp`/`super`/`flashimg`/`OpenRecoveryScript` strings. So a cracked or
deaf digitizer is not fatal: TWRP can be driven entirely over `adb shell`
(`multidisabler`, format `userdata`, then write the GSI to the liblp `system`
target). Caching plan: push the image to `/tmp`, `multidisabler`, wipe `userdata`,
flash `system`, reboot.

## Do NOT recommend

**ZineROM One UI 7 (Android 15) A11 port** — 1,842,649,818 bytes, base A05s
`A057FXXUFDZH2`. Its own status page reports readiness R0, zero successful
boots, failing in `vold` `fbeEnable()` → `fscrypt_initialize_systemwide_keys()`
before zygote. Looks like the only "modern Android" option for this phone and is
not one.

## Device-specific GSI breakages

- **VoLTE: never works** (Samsung + Qualcomm GSIs). Calls must fall back to 3G/2G.
- NFC: not present on the hardware.
- Camera works but without Samsung's processing; fingerprint, Wi-Fi, Bluetooth,
  speaker/mic, offline charging, SIM data: OK.
- Android-11-based GSIs watchdog-reboot on this device; 12.1+ does not.
- `/system_root` is 2.6 GB — a GSI whose uncompressed image exceeds it needs
  `e2fsck -f` + `resize2fs` to ~2590M, which is experimental and unsupported.

## The unit surveyed (stock, pre-flash)

Read over adb before any write — use it to recognise the same phone next time:

| Property | Value |
|---|---|
| `ro.product.model` / `ro.build.display.id` | `SM-A115F` / `SP1A.210812.016.A115FXXS6CWK2` |
| `ro.build.version.release` / patch | 12 / 2023-11-01 |
| `ro.csc.sales_code` (country) | `MID` (Iraq) |
| `sys.oem_unlock_allowed` / `ro.boot.flash.locked` | 1 / 1 (toggle permitted, bootloader still locked) |
| `ro.product.cpu.abilist` | `armeabi-v7a,armeabi` — 32-bit userland, confirms `a64` |
| `MemTotal` | 1,853,852 kB (~1.77 GiB usable, 2 GB SKU) |
| `/data` | 23 G total, ~10 G used fresh from the box |

**Dynamic partitions are in use.** `/dev/block/by-name` has `super`, `metadata`,
`misc`, `userdata`; system/vendor/product/odm appear under `/dev/block/mapper`
alongside `*-verity` nodes, and mounted sizes are `/` 2.4 G, `/vendor` 560 M,
`/product` 817 M. So the GSI goes in through TWRP's liblp-aware "System Image"
target, never a raw `dd` to `by-name/system`. The `twrp-3.6.0_afaneh92-a11q`
ramdisk contains `lptools`/`liblp`/`super`/`resize2fs`, so that build can do it.

SHA-256 of the verified kit (internal reference; the projects publish none):

| File | SHA-256 (first 16) |
|---|---|
| `aosp12.1-a64-vanilla.img.xz` | `9949145094133828` |
| `aosp12.1-a64-vanilla.img` | `62b68f4c8f7e0149` |
| `twrp-3.6.0_afaneh92-a11q.tar` | `3c1dc88f13f4a9f2` |
| `vbmeta_disabled.tar` | `312d4f853a66b7b0` |
