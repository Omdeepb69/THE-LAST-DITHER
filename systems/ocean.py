"""
systems/ocean.py  –  Dark Horror Ocean
========================================
Positioned at the -Z end of the oval.
Uses layered animated-sprite wave rows + a flat dark water plane.
The ocean opens naturally through a gap in the cliff at -Z.

Wave rows: each row is a billboard Entity with an animated texture
(assets/ocean/wave_N.png). Rows scroll their texture_offset forward
each frame to simulate flowing waves.

Foam sprites: small billboard quads randomly drifting, fading.
"""

import math
import random
from ursina import Entity, color, Vec3, time as utime
from config import GameConfig as C
from utils import load_frames


_WATER_COL    = color.rgb(*C.OCEAN_COLOR)
_FOAM_COL     = color.rgb(35, 40, 50)
_SURFACE_COL  = color.rgb(4, 8, 16)


class OceanSystem:
    def __init__(self, terrain_system):
        self._terrain = terrain_system
        self._wave_rows: list[_WaveRow] = []
        self._foam: list[_FoamDrift] = []

    def build(self):
        cx = C.OCEAN_CENTER_X
        cz = C.OCEAN_CENTER_Z

        # ── Base water plane ──────────────────────────────────────────────
        wy = self._terrain.get_height(cx, cz) - 0.6
        Entity(
            model='plane',
            color=_SURFACE_COL,
            position=Vec3(cx, wy, cz),
            scale=(C.OCEAN_WIDTH * 2, 1, C.OCEAN_DEPTH * 2),
            texture='white_cube',
            texture_scale=(8, 8),
            unlit=True,
        )

        # ── Wave rows ─────────────────────────────────────────────────────
        wave_frames = load_frames(C.asset('ocean', 'wave'))
        for i in range(C.OCEAN_WAVE_ROWS):
            rz = cz - C.OCEAN_DEPTH * 0.5 + i * (C.OCEAN_DEPTH / max(1, C.OCEAN_WAVE_ROWS - 1))
            ry = self._terrain.get_height(cx, rz) - 0.2 + i * 0.05
            row = _WaveRow(
                frames=wave_frames,
                pos=Vec3(cx, ry, rz),
                width=C.OCEAN_WIDTH * 2 + 10,
                row_index=i,
            )
            self._wave_rows.append(row)

        # ── Foam drifts ───────────────────────────────────────────────────
        for _ in range(18):
            fx = cx + random.uniform(-C.OCEAN_WIDTH, C.OCEAN_WIDTH)
            fz = cz + random.uniform(-C.OCEAN_DEPTH, C.OCEAN_DEPTH)
            fy = self._terrain.get_height(fx, fz) - 0.1
            self._foam.append(_FoamDrift(Vec3(fx, fy, fz), cx, cz))

        # ── Shore fog / mist strips ───────────────────────────────────────
        for i in range(6):
            mx = cx + random.uniform(-C.OCEAN_WIDTH * 0.6, C.OCEAN_WIDTH * 0.6)
            mz = cz - C.OCEAN_DEPTH * 0.3 + i * 3
            my = self._terrain.get_height(mx, mz) + 0.8
            Entity(
                model='quad',
                color=color.rgb(8, 10, 14),
                position=Vec3(mx, my, mz),
                scale=(random.uniform(12, 22), random.uniform(2, 4)),
                billboard=True,
                unlit=True,
                alpha=0.35,
            )

    def update(self):
        for row in self._wave_rows:
            row.tick()
        for foam in self._foam:
            foam.tick()


class _WaveRow:
    """Single horizontal wave billboard that animates its texture."""

    def __init__(self, frames, pos, width, row_index):
        self._frames   = frames
        self._frame_i  = random.randint(0, max(0, len(frames) - 1))
        self._timer    = random.uniform(0, 1)
        self._fps      = 10 + row_index
        # Phase offset so rows don't animate in sync
        self._phase    = row_index * 0.18
        self._scroll_x = 0.0
        self._speed    = C.OCEAN_WAVE_SPEED * (0.8 + row_index * 0.1)

        dark = max(4, 12 - row_index * 2)
        self.entity = Entity(
            model='quad',
            texture=frames[0] if frames else None,
            position=pos,
            scale=(width, 2.5 + row_index * 0.3),
            color=color.rgb(dark, dark + 3, dark + 8),
            billboard=True,
            double_sided=True,
            unlit=True,
        )

    def tick(self):
        dt = utime.dt
        if not self._frames:
            return
        self._timer += dt
        if self._timer >= 1.0 / self._fps:
            self._timer = 0
            self._frame_i = (self._frame_i + 1) % len(self._frames)
            self.entity.texture = self._frames[self._frame_i]


class _FoamDrift:
    """Small bright foam quad that bobs and drifts."""

    def __init__(self, pos, ocean_cx, ocean_cz):
        self._base_y = pos.y
        self._speed  = random.uniform(0.3, 1.0)
        self._phase  = random.uniform(0, 6.28)
        self._ocean_cx = ocean_cx
        self._ocean_cz = ocean_cz

        s = random.uniform(1.5, 4.0)
        self.entity = Entity(
            model='quad',
            color=_FOAM_COL,
            position=pos,
            scale=s,
            billboard=True,
            unlit=True,
        )

    def tick(self):
        t = utime.time()
        self.entity.y = self._base_y + math.sin(t * self._speed + self._phase) * 0.25
        # Drift slightly in X
        self.entity.x += math.cos(t * 0.2 + self._phase) * 0.003
        # Wrap back into ocean area
        if abs(self.entity.x - self._ocean_cx) > C.OCEAN_WIDTH:
            self.entity.x = self._ocean_cx + random.uniform(-C.OCEAN_WIDTH, C.OCEAN_WIDTH)
