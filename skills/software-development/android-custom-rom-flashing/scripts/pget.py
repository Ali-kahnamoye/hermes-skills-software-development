import os, sys, time, threading, urllib.request
"""Parallel, resumable, ranged downloader for throttled GitHub release assets.

Usage: python pget.py URL OUT_PATH TOTAL_BYTES WORKERS
Splits the file into WORKERS equal byte ranges, keeps each in OUT_PATH.parts/,
resumes from whatever is already on disk, then assembles OUT_PATH and exits 0
only when the assembled size equals TOTAL_BYTES.

Get TOTAL_BYTES first from a HEAD:
  curl -sIL -A 'Mozilla/5.0' "$URL" | grep -i '^content-length' | tail -1
Measured on one throttled asset: 1 stream 63 KB/s, 6 streams 170 KB/s,
12 streams 290 KB/s. Above ~12 the gain flattens; do not go past 16.
"""

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "Chrome/126 Safari/537.36")


def fetch_range(url, path, start, end, stop_flag):
    have = os.path.getsize(path) if os.path.exists(path) else 0
    pos = start + have
    if pos > end:
        return
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Range": f"bytes={pos}-{end}",
        "Accept-Encoding": "identity",
    })
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "ab") as f:
        while not stop_flag[0]:
            chunk = r.read(262144)
            if not chunk:
                return
            f.write(chunk)


def worker(url, path, start, end, stop_flag, wid):
    tries = 0
    while not stop_flag[0]:
        have = os.path.getsize(path) if os.path.exists(path) else 0
        if start + have > end:
            return
        try:
            fetch_range(url, path, start, end, stop_flag)
        except Exception as e:                      # noqa: BLE001 - network flake
            tries += 1
            print(f"[w{wid}] {type(e).__name__} {str(e)[:60]} (try {tries})", flush=True)
            time.sleep(min(2 + tries, 10))
            if tries > 200:
                return


def main():
    url, out, total, w = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    parts = out + ".parts"
    os.makedirs(parts, exist_ok=True)
    per = total // w
    bounds, paths = [], []
    for i in range(w):
        s = i * per
        e = total - 1 if i == w - 1 else (i + 1) * per - 1
        bounds.append((s, e))
        paths.append(os.path.join(parts, f"part{i:02d}"))
    stop = [False]
    ths = [threading.Thread(target=worker,
                            args=(url, paths[i], bounds[i][0], bounds[i][1], stop, i),
                            daemon=True) for i in range(w)]
    for t in ths:
        t.start()
    t0 = time.time()
    while any(t.is_alive() for t in ths):
        time.sleep(10)
        done = sum(os.path.getsize(p) if os.path.exists(p) else 0 for p in paths)
        rate = done / max(time.time() - t0, 1)
        print(f"{done}/{total} = {done * 100 / total:.1f}%  "
              f"{rate / 1024:.0f} KB/s  eta {(total - done) / max(rate, 1) / 60:.0f} min",
              flush=True)
        if done >= total:
            break
    done = sum(os.path.getsize(p) if os.path.exists(p) else 0 for p in paths)
    if done != total:
        print(f"INCOMPLETE {done}/{total} (rerun to resume)", flush=True)
        return 1
    with open(out, "wb") as f:
        for p in paths:
            with open(p, "rb") as g:
                while True:
                    b = g.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
    print(f"ASSEMBLED {out} {os.path.getsize(out)} bytes", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
