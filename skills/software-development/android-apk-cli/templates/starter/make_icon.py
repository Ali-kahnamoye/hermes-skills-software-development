#!/usr/bin/env python3
"""make_icon.py - generate launcher PNGs with no design tool.

    python make_icon.py myapp/res                 # brand blue, 3 note bars
    python make_icon.py myapp/res --color 0F9D58 --glyph bars

Writes res/mipmap-{m,h,xh,xxh,xxxh}dpi/ic_launcher.png (48/72/96/144/192 px):
a rounded square with a vertical gradient and a simple white glyph. Pure
stdlib (zlib + struct), so it runs anywhere Python does.

Replace the output with real art later; the manifest only needs
@mipmap/ic_launcher to exist.
"""
import os, sys, zlib, struct


def png(path, size, c1, c2, glyph="bars"):
    W = H = size
    radius = int(size * 0.22)
    rows = []
    for y in range(H):
        row = bytearray()
        for x in range(W):
            cx = cy = None
            if x < radius and y < radius:
                cx, cy = radius, radius
            elif x >= W - radius and y < radius:
                cx, cy = W - radius - 1, radius
            elif x < radius and y >= H - radius:
                cx, cy = radius, H - radius - 1
            elif x >= W - radius and y >= H - radius:
                cx, cy = W - radius - 1, H - radius - 1
            if cx is not None and (x - cx) ** 2 + (y - cy) ** 2 > radius * radius:
                row += b"\x00\x00\x00\x00"
                continue
            t = x / W * 0.5 + y / H * 0.5
            r = int(c1[0] * (1 - t) + c2[0] * t)
            g = int(c1[1] * (1 - t) + c2[1] * t)
            b = int(c1[2] * (1 - t) + c2[2] * t)
            m = size * 0.2
            if glyph == "bars":
                bar_h, gap = size * 0.078, size * 0.062
                top = size * 0.5 - bar_h * 1.5 - gap
                widths = (1.0, 0.72, 0.86)
                for i in range(3):
                    y0 = top + i * (bar_h + gap)
                    y1 = y0 + bar_h
                    x1 = W - m
                    x0 = x1 - (W - 2 * m) * widths[i]
                    if y0 <= y <= y1 and x0 <= x <= x1:
                        r, g, b = 255, 255, 255
            elif glyph == "dot":
                if (x - W / 2) ** 2 + (y - H / 2) ** 2 < (size * 0.26) ** 2:
                    r, g, b = 255, 255, 255
            row += bytes((r, g, b, 255))
        rows.append(bytes(row))

    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0)
    blob = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(blob)
    return len(blob)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return
    res = os.path.abspath(args[0])
    hexc = "1F6FEB"
    glyph = "bars"
    if "--color" in sys.argv:
        hexc = sys.argv[sys.argv.index("--color") + 1].lstrip("#")
    if "--glyph" in sys.argv:
        glyph = sys.argv[sys.argv.index("--glyph") + 1]
    c2 = tuple(int(hexc[i:i + 2], 16) for i in (0, 2, 4))
    c1 = tuple(max(0, int(v * 0.55)) for v in c2)
    for folder, px in [("mipmap-mdpi", 48), ("mipmap-hdpi", 72), ("mipmap-xhdpi", 96),
                       ("mipmap-xxhdpi", 144), ("mipmap-xxxhdpi", 192)]:
        p = os.path.join(res, folder, "ic_launcher.png")
        n = png(p, px, c1, c2, glyph)
        print(f"{p}  {n} bytes")


if __name__ == "__main__":
    main()
