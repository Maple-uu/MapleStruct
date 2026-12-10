"""sRGB colour helpers and WCAG 2.x contrast (relative luminance definition from WCAG 2.2, SC 1.4.3/1.4.11)."""
from __future__ import annotations


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
        raise ValueError(f"invalid hex colour: {h!r}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    """Linear sRGB-space interpolation a→b by t∈[0,1] (simple, deterministic; not perceptual)."""
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(h: str) -> float:
    r, g, b = (_lin(c) for c in hex_to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def darken_until(color: str, bg: str, target: float, ink: str = "#000000", steps: int = 40) -> str:
    """Mix `color` toward `ink` in small steps until contrast with `bg` ≥ target. Returns first passing shade."""
    for i in range(steps + 1):
        c = mix(color, ink, i / steps)
        if contrast(c, bg) >= target:
            return c
    raise ValueError(f"cannot reach contrast {target} for {color} on {bg}")


def components(h: str) -> list[float]:
    return [round(c / 255, 4) for c in hex_to_rgb(h)]
