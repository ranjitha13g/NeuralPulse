"""
Generate minimal valid PNG icons for the Chrome extension.
Uses only Python builtins (struct + zlib) — no Pillow required.
"""
import struct, zlib, pathlib

ICONS_DIR = pathlib.Path(__file__).parent / "chrome-extension" / "icons"
ICONS_DIR.mkdir(parents=True, exist_ok=True)

# Brand colours (matches dashboard palette)
BG_COLOUR   = (13,  17,  23)   # #0d1117 – dark background
BLUE_COLOUR = (88, 166, 255)   # #58a6ff – accent blue

def png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

def make_png(size: int) -> bytes:
    """Create a simple square PNG with a blue circle on a dark background."""
    # Build RGBA pixel rows
    rows = []
    cx = cy = size / 2
    r_outer = size * 0.45
    r_inner = size * 0.25

    for y in range(size):
        row = bytearray()
        for x in range(size):
            dx = x - cx
            dy = y - cy
            dist = (dx*dx + dy*dy) ** 0.5
            if dist <= r_inner:
                # Inner dot – dark
                row += bytes(BG_COLOUR) + b"\xff"
            elif dist <= r_outer:
                # Ring – blue
                row += bytes(BLUE_COLOUR) + b"\xff"
            else:
                # Outer area – dark background
                row += bytes(BG_COLOUR) + b"\xff"
        rows.append(b"\x00" + bytes(row))   # filter byte 0 (None)

    raw = b"".join(rows)
    compressed = zlib.compress(raw, 9)

    png  = b"\x89PNG\r\n\x1a\n"                          # PNG signature
    png += png_chunk(b"IHDR", struct.pack(">IIBBBBB",
                     size, size, 8, 2, 0, 0, 0))          # 8-bit RGB... wait, RGBA = colour type 6
    # Rebuild IHDR properly: colour type 6 = RGBA
    ihdr = struct.pack(">II", size, size)                  # width, height
    ihdr += bytes([8, 6, 0, 0, 0])                         # bit depth=8, colour=RGBA, compress, filter, interlace
    png  = b"\x89PNG\r\n\x1a\n"
    png += png_chunk(b"IHDR", ihdr)
    png += png_chunk(b"IDAT", compressed)
    png += png_chunk(b"IEND", b"")
    return png

for size in (16, 48, 128):
    out = ICONS_DIR / f"icon{size}.png"
    out.write_bytes(make_png(size))
    print(f"Created {out}  ({out.stat().st_size} bytes)")

print("All icons generated.")
