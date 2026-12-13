# Verifying ROM / recovery artifacts before they touch the phone

Sizes prove the transfer finished; these checks prove the file is what its name
says. Run them after any download, before Phase 3.

## GSI system image (`.img.xz`)

Decompressing *is* the integrity check — xz carries CRC64 per block and `lzma`
raises on corruption. Nothing else is needed unless the project published a
SHA-256 (most GSI releases do not; then label your hash "internal reference").

```python
import lzma, shutil, os
with lzma.open(xz, "rb") as fin, open(img, "wb") as fout:
    shutil.copyfileobj(fin, fout, 1 << 22)
print(os.path.getsize(img))          # must be < system_root cap (2.6 GB is typical)
```

Keep the raw `.img`: TWRP flashes an image, not an `.xz`. If the uncompressed
size is over the partition cap, do not "try anyway" — switch to the `vndklite`
variant (smaller VNDK) before reaching for `resize2fs`.

## Samsung AP tars (`.tar`, `.tar.md5`)

Open it and read the member names — that is the ground truth:

```python
import tarfile
with tarfile.open(path) as tf:
    print([(m.name, m.size) for m in tf.getmembers()])
```

`recovery.img` + `vbmeta.img` for an unlock kit; a whole set of `.img.lz4` for
full firmware.

`.tar.md5` files carry the MD5 of the payload in the **last 1024 bytes**
(`md5sum(data[:-1024])` must equal `data[-1024:-1008]`). Many republished Samsung
tars are plain `.tar` with that trailing block present but zeroed — a mismatch
there means "no signature", not "corrupt file". Fall back to content checks.

## Is that recovery really TWRP?

A random repo can rename a stock recovery to `twrp-*.tar`. Check the ramdisk:

```python
import struct, gzip
rec = member_bytes("recovery.img")
assert rec[:8] == b"ANDROID!"
k, ka, rs, ra, ss, sa, ta, page, hdrver, osv = struct.unpack("<10I", rec[8:48])
start = page + ((k + page - 1) // page) * page    # NOT page + align + page
ram = gzip.decompress(rec[start:start + rs])
print(ram.count(b"TWRP"), ram.count(b"twres"))    # real TWRP: hundreds
```

Real TWRP 3.6 on this class of device: ~471 `TWRP` occurrences, ~260 `twres`, a
`3.6.0` version string. A stock Samsung recovery shows a Samsung build name in
the header name field (`SRPSJ…`) and zero TWRP hits.

## vbmeta

The header is **big-endian** (`avb_vbmeta_header` in libavb is network order).
Parsing it little-endian is the classic mistake: it yields `version 16777216`
and `flags 0`, hiding that verification was never disabled.

```python
import struct
assert vb[:4] == b"AVB0"
major, minor = struct.unpack(">II", vb[4:12])
algo = struct.unpack(">I", vb[28:32])[0]        # 0 = AVB_ALGORITHM_TYPE_NONE
rollback = struct.unpack(">Q", vb[116:124])[0]
flags = struct.unpack(">I", vb[124:128])[0]     # bit0 hashtree, bit1 verification
```

A usable "vbmeta_disabled" for Odin on these Samsungs is an **empty, unsigned**
vbmeta: all offsets/sizes 0, `algo 0`, `rollback_index` 2, flags 0, followed by
the string `avbtool 1.1.0`. There is no descriptor to verify, which is what makes
it safe to flash in place of the stock signed one — it is not corrupt because
flags are 0.

## Then record the manifest

Per file: bytes + SHA-256 + source URL + what it is used for, written next to the
files. Future sessions compare against it instead of re-downloading 700 MB to
re-measure.
