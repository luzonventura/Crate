"""Genera el logo de Crate: ``crate.ico`` (Windows), ``favicon.svg`` y un PNG grande.

Sin dependencias: rasteriza la geometría con supermuestreo y escribe PNG/ICO a mano, así el
icono se puede regenerar en cualquier máquina.

    uv run python scripts/make_icon.py

El logo es de la familia de Wave: el mismo anillo con el hueco arriba a la derecha, pero con
una flecha hacia abajo en el centro (descargar), sobre un degradado morado oscuro.
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "backend" / "src" / "crate" / "app" / "assets"
ICO_PATH = ASSETS / "crate.ico"
PNG_PATH = ASSETS / "crate-256.png"
SVG_PATH = ROOT / "frontend" / "public" / "favicon.svg"

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

# Geometría en un lienzo de 256×256 (coordenadas con y hacia abajo).
CANVAS = 256.0
CORNER = 56.0
CENTER = 128.0
RING_R = 72.0
RING_STROKE = 26.0
GAP_FROM, GAP_TO = -80.0, -10.0  # grados; el hueco queda arriba a la derecha
# La flecha: un asta y dos brazos, con los extremos redondeados.
ARROW = (
    ((128.0, 98.0), (128.0, 156.0)),
    ((103.0, 131.0), (128.0, 156.0)),
    ((153.0, 131.0), (128.0, 156.0)),
)
ARROW_STROKE = 22.0

# Morado oscuro de fondo (un degradado suave de arriba abajo) y la marca en el violeta de la
# interfaz (--color-signal).
BG_TOP = (0x22, 0x12, 0x46)
BG_BOTTOM = (0x10, 0x08, 0x22)
INK = (0xA9, 0x8B, 0xFF)


def hex_color(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def strokes_for(size: int) -> tuple[float, float]:
    # En tamaños pequeños los trazos son más gruesos para que sigan leyéndose.
    extra = 0.0 if size >= 48 else (48 - size) * 0.5
    return RING_STROKE + extra, ARROW_STROKE + extra


def gap_for(size: int) -> tuple[float, float]:
    # ...y el hueco más ancho, para que los extremos redondeados no lo cierren.
    extra = 0.0 if size >= 48 else (48 - size) * 0.9
    return GAP_FROM - extra / 2, GAP_TO + extra / 2


def in_rounded_square(x: float, y: float) -> bool:
    if not (0 <= x <= CANVAS and 0 <= y <= CANVAS):
        return False
    cx = min(max(x, CORNER), CANVAS - CORNER)
    cy = min(max(y, CORNER), CANVAS - CORNER)
    return (x - cx) ** 2 + (y - cy) ** 2 <= CORNER**2


def _cap(angle: float) -> tuple[float, float]:
    rad = math.radians(angle)
    return CENTER + RING_R * math.cos(rad), CENTER + RING_R * math.sin(rad)


def _segment_distance(x: float, y: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def in_mark(x: float, y: float, strokes: tuple[float, float], gap: tuple[float, float]) -> bool:
    ring, arrow = strokes
    if any(_segment_distance(x, y, a, b) <= arrow / 2 for a, b in ARROW):
        return True
    dist = math.hypot(x - CENTER, y - CENTER)
    if abs(dist - RING_R) <= ring / 2:
        angle = math.degrees(math.atan2(y - CENTER, x - CENTER))
        if not (gap[0] < angle < gap[1]):
            return True
    return any(math.hypot(x - cx, y - cy) <= ring / 2 for cx, cy in map(_cap, gap))


def background(y: float) -> tuple[float, float, float]:
    t = min(1.0, max(0.0, y / CANVAS))
    r, g, b = (top + (bottom - top) * t for top, bottom in zip(BG_TOP, BG_BOTTOM, strict=True))
    return r, g, b


def render(size: int, samples: int = 4) -> bytes:
    """Filas RGBA (con el byte de filtro PNG «None» delante de cada una)."""
    strokes = strokes_for(size)
    gap = gap_for(size)
    scale = CANVAS / size
    total = samples * samples
    rows = bytearray()
    for py in range(size):
        rows.append(0)
        for px in range(size):
            inside = mark = 0
            for sy in range(samples):
                for sx in range(samples):
                    x = (px + (sx + 0.5) / samples) * scale
                    y = (py + (sy + 0.5) / samples) * scale
                    if in_rounded_square(x, y):
                        inside += 1
                        if in_mark(x, y, strokes, gap):
                            mark += 1
            if inside == 0:
                rows += b"\x00\x00\x00\x00"
                continue
            t = mark / inside
            bg = background((py + 0.5) * scale)
            rgb = [round(c + (i - c) * t) for c, i in zip(bg, INK, strict=True)]
            rows += bytes([*rgb, round(255 * inside / total)])
    return bytes(rows)


def png(size: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8 bits RGBA
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(render(size, 4 if size <= 256 else 2), 9))
        + chunk(b"IEND", b"")
    )


def ico(images: dict[int, bytes]) -> bytes:
    """ICO con imágenes PNG embebidas (válido desde Windows Vista)."""
    count = len(images)
    out = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    data = b""
    for size, image in images.items():
        dim = 0 if size >= 256 else size
        out += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
        data += image
    return out + data


def svg() -> str:
    start = _cap(GAP_TO)
    end = _cap(GAP_FROM)
    arrow = " ".join(f"M {a[0]:g} {a[1]:g} L {b[0]:g} {b[1]:g}" for a, b in ARROW)
    ink = hex_color(INK)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{hex_color(BG_TOP)}"/>'
        f'<stop offset="1" stop-color="{hex_color(BG_BOTTOM)}"/>'
        "</linearGradient></defs>"
        f'<rect width="256" height="256" rx="{CORNER:g}" fill="url(#bg)"/>'
        f'<g fill="none" stroke="{ink}" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="M {start[0]:.2f} {start[1]:.2f} A {RING_R:g} {RING_R:g} 0 1 1 '
        f'{end[0]:.2f} {end[1]:.2f}" stroke-width="{RING_STROKE:g}"/>'
        f'<path d="{arrow}" stroke-width="{ARROW_STROKE:g}"/>'
        "</g></svg>\n"
    )


def main() -> None:
    images = {size: png(size) for size in SIZES}
    ICO_PATH.parent.mkdir(parents=True, exist_ok=True)
    ICO_PATH.write_bytes(ico(images))
    PNG_PATH.write_bytes(images[256])
    SVG_PATH.write_text(svg(), encoding="utf-8")
    for path in (ICO_PATH, PNG_PATH, SVG_PATH):
        print(f"{path.relative_to(ROOT)}  ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
