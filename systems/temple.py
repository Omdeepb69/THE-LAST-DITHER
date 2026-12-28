"""
systems/temple.py  –  Procedural Ruined Temple
===============================================
Positioned at the +Z end of the oval.
Built entirely from programmatic billboard quads –
no external 3D models needed, consistent with the dithered 2D-in-3D style.

Structure:
  • Outer ring of broken pillars (some toppled)
  • Central collapsed archway / gate
  • Altar slab at the center (glowing faintly)
  • Scattered rubble & broken steps
  • Two flanking half-walls
  • Ambient glow entity (PointLight)
"""

import math
import random
from ursina import Entity, PointLight, color, Vec3, load_texture
from config import GameConfig as C
from utils import load_frames


# Colour palette for the temple (desaturated bone / ash)
_STONE_DARK  = color.rgb(28, 26, 24)
_STONE_MID   = color.rgb(42, 38, 34)
_STONE_LIGHT = color.rgb(58, 52, 46)
_MOSS        = color.rgb(20, 30, 18)
_GLOW        = color.rgb(80, 60, 30)


def _billboard(pos, scale, col, tex=None, unlit=True):
    return Entity(
        model='quad', position=pos, scale=scale,
        color=col, texture=tex,
        billboard=True, double_sided=True, unlit=unlit,
    )


class TempleSystem:
    def __init__(self, terrain_system):
        self._terrain = terrain_system
        self._entities: list[Entity] = []

    def build(self):
        cx, cz = C.TEMPLE_CENTER_X, C.TEMPLE_CENTER_Z
        cy = self._terrain.get_height(cx, cz)

        self._build_pillars(cx, cy, cz)
        self._build_archway(cx, cy, cz)
        self._build_altar(cx, cy, cz)
        self._build_walls(cx, cy, cz)
        self._build_steps(cx, cy, cz)
        self._build_rubble(cx, cy, cz)
        self._add_glow(cx, cy + 3, cz)

    # ── Components ──────────────────────────────────────────────────────────

    def _build_pillars(self, cx, cy, cz):
        r = C.TEMPLE_PILLAR_RADIUS
        n = C.TEMPLE_PILLAR_COUNT
        for i in range(n):
            angle = (i / n) * 2 * math.pi
            px = cx + math.cos(angle) * r
            pz = cz + math.sin(angle) * r
            py = self._terrain.get_height(px, pz)

            # Randomly toppled?
            toppled = random.random() < 0.35
            if toppled:
                # Horizontal log
                h = random.uniform(5, 9)
                e = Entity(
                    model='cube',
                    color=_STONE_MID,
                    position=Vec3(px, py + 0.4, pz),
                    scale=(h, 0.9, 0.9),
                    rotation_y=random.uniform(0, 360),
                    unlit=True,
                )
            else:
                # Standing pillar – stack of billboard quads for depth
                height = C.TEMPLE_PILLAR_HEIGHT + random.uniform(-2, 2)
                # Break it at random point
                break_h = random.uniform(0.4, 0.9) * height
                self._pillar_segment(Vec3(px, py + break_h / 2, pz), 1.4, break_h, _STONE_MID)
                # Broken top
                self._pillar_segment(
                    Vec3(px + random.uniform(-0.3, 0.3),
                         py + break_h + random.uniform(0.5, 1.5),
                         pz + random.uniform(-0.3, 0.3)),
                    1.2, random.uniform(1, 2), _STONE_DARK,
                )
                # Moss patches
                if random.random() < 0.6:
                    self._pillar_segment(Vec3(px, py + break_h * 0.3, pz), 1.5, break_h * 0.4, _MOSS)

    def _pillar_segment(self, pos, width, height, col):
        """A pair of crossed quads for fake 3D pillar."""
        for rot in (0, 90):
            e = Entity(
                model='quad',
                color=col,
                position=pos,
                scale=(width, height),
                rotation_y=rot,
                double_sided=True,
                unlit=True,
            )
            self._entities.append(e)

    def _build_archway(self, cx, cy, cz):
        """Central collapsed gate – two partial arch sides + fallen lintel."""
        h = 12
        w = 4
        gap = 5  # half-gap between pillars

        for side in (-1, 1):
            px = cx + side * gap
            py = self._terrain.get_height(px, cz)
            # Arch side pillar
            self._pillar_segment(Vec3(px, py + h * 0.5, cz), w, h, _STONE_DARK)
            # Arch top fragment (broken)
            top_h = random.uniform(3, 5)
            top_x = cx + side * (gap * 0.5)
            Entity(
                model='quad',
                color=_STONE_MID,
                position=Vec3(top_x, py + h - 1, cz),
                scale=(gap + w * 0.5, top_h),
                rotation_y=0,
                double_sided=True,
                unlit=True,
            )

        # Fallen lintel slab on the ground
        Entity(
            model='cube',
            color=_STONE_DARK,
            position=Vec3(cx, cy + 0.3, cz + 1),
            scale=(gap * 2 + w, 0.5, 1.2),
            rotation_y=random.uniform(-8, 8),
            unlit=True,
        )

    def _build_altar(self, cx, cy, cz):
        """Central altar: raised platform + obelisk."""
        # Platform
        Entity(
            model='cube',
            color=_STONE_DARK,
            position=Vec3(cx, cy + 0.3, cz),
            scale=(4, 0.6, 4),
            unlit=True,
        )
        # Central obelisk (crossed quads)
        for rot in (0, 90):
            Entity(
                model='quad',
                color=_STONE_LIGHT,
                position=Vec3(cx, cy + 4, cz),
                scale=(1.2, 7),
                rotation_y=rot,
                double_sided=True,
                unlit=True,
            )
        # Glowing rune on altar face (simple bright quad)
        Entity(
            model='quad',
            color=_GLOW,
            position=Vec3(cx, cy + 0.8, cz - 1.8),
            scale=(1.2, 0.8),
            billboard=False,
            unlit=True,
        )

    def _build_walls(self, cx, cy, cz):
        """Two flanking half-walls with gaps and crumble."""
        for side in (-1, 1):
            wx = cx + side * (C.TEMPLE_PILLAR_RADIUS + 4)
            wy = self._terrain.get_height(wx, cz)
            # Main wall section
            for seg in range(3):
                sx = wx
                sz = cz - 4 + seg * 4
                sy = self._terrain.get_height(sx, sz)
                broken = random.random() < 0.4
                wh = random.uniform(3, 6) if not broken else random.uniform(1, 3)
                Entity(
                    model='quad',
                    color=_STONE_MID,
                    position=Vec3(sx, sy + wh / 2, sz),
                    scale=(4.2, wh),
                    rotation_y=90,
                    double_sided=True,
                    unlit=True,
                )

    def _build_steps(self, cx, cy, cz):
        """Concentric approaching steps on the south (player-side) face."""
        for s in range(4):
            sz = cz - C.TEMPLE_PILLAR_RADIUS - 2 - s * 1.8
            sy = self._terrain.get_height(cx, sz) + s * 0.28
            Entity(
                model='cube',
                color=_STONE_DARK,
                position=Vec3(cx, sy, sz),
                scale=(C.TEMPLE_PILLAR_RADIUS * 2 - s * 3, 0.28, 1.4),
                unlit=True,
            )

    def _build_rubble(self, cx, cy, cz):
        """Scattered rocks and broken column fragments around temple."""
        for _ in range(40):
            rx = cx + random.uniform(-C.TEMPLE_PILLAR_RADIUS - 5, C.TEMPLE_PILLAR_RADIUS + 5)
            rz = cz + random.uniform(-C.TEMPLE_PILLAR_RADIUS - 5, C.TEMPLE_PILLAR_RADIUS + 5)
            ry = self._terrain.get_height(rx, rz)
            s  = random.uniform(0.3, 1.6)
            Entity(
                model='cube',
                color=color.rgb(
                    random.randint(18, 38),
                    random.randint(16, 34),
                    random.randint(14, 30),
                ),
                position=Vec3(rx, ry + s * 0.4, rz),
                scale=(s, s * random.uniform(0.4, 1.0), s * random.uniform(0.5, 1.2)),
                rotation_y=random.uniform(0, 360),
                unlit=True,
            )

    def _add_glow(self, x, y, z):
        PointLight(
            position=Vec3(x, y, z),
            color=color.rgb(90, 65, 30),
            range=22,
        )
