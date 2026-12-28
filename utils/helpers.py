"""
utils/helpers.py  –  Pure utility functions (no Ursina imports at module level)
"""

import math
import os
from functools import lru_cache


# ── Frame-loading ────────────────────────────────────────────────────────────

def sorted_png_files(folder: str) -> list[str]:
    """Return .png filenames in a folder sorted numerically."""
    if not os.path.isdir(folder):
        return []
    files = [f for f in os.listdir(folder) if f.lower().endswith('.png') and not f.startswith('.')]

    def _num(name):
        digits = ''.join(filter(str.isdigit, name))
        return int(digits) if digits else 0

    return sorted(files, key=_num)


def load_frames(folder: str):
    """Load all PNG textures from *folder*, sorted numerically. Returns list."""
    from ursina import load_texture
    frames = []
    for fname in sorted_png_files(folder):
        t = load_texture(os.path.join(folder, fname))
        if t:
            frames.append(t)
    return frames


# ── Geometry helpers ─────────────────────────────────────────────────────────

def oval_point(angle: float, half_x: float, half_z: float, r_frac: float = 1.0):
    """Return (x, z) on an oval at *angle* (radians), scaled by r_frac."""
    return (
        math.cos(angle) * half_x * r_frac,
        math.sin(angle) * half_z * r_frac,
    )


def inside_oval(x: float, z: float, half_x: float, half_z: float) -> bool:
    """True when (x, z) is inside the oval."""
    return (x / half_x) ** 2 + (z / half_z) ** 2 < 1.0


def oval_fraction(x: float, z: float, half_x: float, half_z: float) -> float:
    """0 = centre, 1 = edge of oval."""
    return math.sqrt((x / half_x) ** 2 + (z / half_z) ** 2)


# ── Math guards ───────────────────────────────────────────────────────────────

def safe_dt(dt: float, fallback: float = 0.016) -> float:
    return fallback if (math.isnan(dt) or dt <= 0 or dt > 0.2) else dt


def safe_vec(v, fallback=(0.0, 0.0, 0.0)):
    """Return v if all components are finite, else fallback."""
    try:
        if any(math.isnan(c) or math.isinf(c) for c in (v.x, v.y, v.z)):
            from ursina import Vec3
            return Vec3(*fallback)
    except Exception:
        from ursina import Vec3
        return Vec3(*fallback)
    return v
