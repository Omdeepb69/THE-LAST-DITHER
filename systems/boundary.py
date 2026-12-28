"""
systems/boundary.py  –  Oval cliff-wall boundary
==================================================
Generates parallax-layered billboard quads around the oval perimeter
to create the illusion of 3D rocky cliff walls using flat pixel-art
sprites — consistent with the game's dithered aesthetic.

"Edge shift" effect:
  Three layers of slightly offset quad-strips are placed at different
  depths from the oval rim. As the player rotates, each layer shifts
  slightly differently in screen-space, creating the same parallax
  depth cue that the tree billboards use — but for walls.

Assets used (all fall back to procedural colour if missing):
  assets/cliff/face_N.png  –  several tiling rocky-face frames
  assets/cliff/top_N.png   –  cliff top silhouette frames
"""

import math
import random
import os
from ursina import Entity, color, Vec3
from config import GameConfig as C
from utils import load_frames, oval_point


class BoundarySystem:
    def __init__(self, terrain_system):
        self._terrain = terrain_system
        self._entities: list[Entity] = []

    # ── Public ─────────────────────────────────────────────────────────────

    def build(self):
        """Spawn all cliff-wall billboards around the oval."""
        face_frames  = load_frames(C.asset('cliff', 'face'))
        top_frames   = load_frames(C.asset('cliff', 'top'))

        face_tex = face_frames[0] if face_frames else None
        top_tex  = top_frames[0]  if top_frames  else None

        face_col = color.rgb(22, 22, 22)
        top_col  = color.rgb(15, 15, 15)

        seg   = C.CLIFF_SEGMENT_COUNT
        d_ang = (2 * math.pi) / seg

        for i in range(seg):
            angle = i * d_ang
            self._place_segment(angle, d_ang, face_tex, top_tex, face_col, top_col)

    # ── Internal ───────────────────────────────────────────────────────────

    def _place_segment(self, angle, arc, face_tex, top_tex, face_col, top_col):
        """Place one arc segment: N parallax layers + top cap."""
        layers = C.CLIFF_BILLBOARD_LAYERS
        step   = C.CLIFF_LAYER_DEPTH_STEP

        # Mid-point of the arc on the oval rim
        mx, mz = oval_point(angle + arc * 0.5, C.WORLD_HALF_X, C.WORLD_HALF_Z)
        ground_y = self._terrain.get_height(mx, mz)

        # Segment width ≈ arc length
        seg_w = math.sqrt(
            (C.WORLD_HALF_X * math.cos(angle + arc) - C.WORLD_HALF_X * math.cos(angle)) ** 2 +
            (C.WORLD_HALF_Z * math.sin(angle + arc) - C.WORLD_HALF_Z * math.sin(angle)) ** 2
        ) * 1.15   # slight overlap to avoid gaps

        # Direction pointing inward (normal of the wall faces the player)
        inward_x = -math.cos(angle + arc * 0.5)
        inward_z = -math.sin(angle + arc * 0.5)

        # Height varies slightly per segment for natural look
        wall_h = C.CLIFF_BILLBOARD_HEIGHT + math.sin(angle * 3.7) * 3 + math.cos(angle * 7.1) * 2

        for layer in range(layers):
            # Each layer is pushed slightly inward (towards player) and upward
            push = layer * step
            lx = mx + inward_x * push
            lz = mz + inward_z * push
            ly = ground_y + (wall_h / 2)

            # Slightly different height per layer for parallax shimmer
            h_offset = layer * 1.5

            e = Entity(
                model='quad',
                texture=face_tex,
                position=Vec3(lx, ly + h_offset, lz),
                scale=(seg_w + layer * 0.8, wall_h + h_offset),
                color=face_col,
                billboard=True,
                double_sided=True,
                unlit=True,
            )
            # Slight tint variation per layer: outermost is darkest
            darkness = max(5, 22 - layer * 5)
            e.color = color.rgb(darkness, darkness - 2, darkness - 2)
            self._entities.append(e)

        # Top cap – a thinner quad sitting on top of the outer layer
        top_x = mx
        top_z = mz
        top_y = ground_y + wall_h + 1.0

        cap = Entity(
            model='quad',
            texture=top_tex,
            position=Vec3(top_x, top_y, top_z),
            scale=(seg_w * 1.05, 4.5),
            color=top_col,
            billboard=True,
            double_sided=True,
            unlit=True,
        )
        self._entities.append(cap)

        # Rock rubble cluster at base (small quads) – every 3rd segment
        if int(angle / (2 * math.pi / C.CLIFF_SEGMENT_COUNT)) % 3 == 0:
            self._place_rubble(mx, mz, ground_y, inward_x, inward_z)

    def _place_rubble(self, bx, bz, by, nx, nz):
        """Scatter small dark rock quads at cliff base."""
        for _ in range(random.randint(2, 5)):
            ox = bx + nx * random.uniform(1, 4) + random.uniform(-2, 2)
            oz = bz + nz * random.uniform(1, 4) + random.uniform(-2, 2)
            oy = self._terrain.get_height(ox, oz)
            s  = random.uniform(0.8, 2.2)
            Entity(
                model='quad',
                color=color.rgb(random.randint(12, 25), random.randint(10, 20), random.randint(10, 20)),
                position=Vec3(ox, oy + s * 0.4, oz),
                scale=s,
                billboard=True,
                unlit=True,
            )
