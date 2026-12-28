"""
systems/sky_system.py  –  Stars, Eclipse, Sky
==============================================
Stars are distributed in a full dome covering the entire oval,
including toward the horizon so the sky always feels inhabited.
"""

import math
import random
from ursina import Entity, Sky, color, Vec3
from config import GameConfig as C
from utils import load_frames


class SkySystem:

    def build(self):
        Sky(color=color.black)
        self._build_eclipse()
        self._build_stars()

    # ── Components ──────────────────────────────────────────────────────────

    def _build_eclipse(self):
        frames = load_frames(C.asset('eclipse'))
        e = _SkySprite(
            frames=frames,
            fps=12,
            position=Vec3(0, 50, 80),
            scale=48.0,
            col=color.gray,
        )

    def _build_stars(self):
        frames = load_frames(C.asset('star'))
        if not frames:
            return

        # Distribute using Fibonacci sphere sampling for even coverage
        # Bias toward the horizon ring so the oval sky-wall looks full
        count = C.STAR_COUNT

        for i in range(count):
            # Stratified random – spiral distribution
            theta = math.acos(1 - 2 * (i + 0.5) / count)
            phi   = math.pi * (1 + math.sqrt(5)) * i

            # Bias elevation: push many stars toward horizon
            elev_bias = 0.25  # fraction tilted down
            adjusted_theta = theta * (math.pi * 0.5 / math.pi) + math.pi * elev_bias
            adjusted_theta = min(adjusted_theta, math.pi * 0.85)  # never below horizon

            r = random.uniform(C.STAR_RADIUS_MIN, C.STAR_RADIUS_MAX)

            # Oval-shaped sky distribution (matches world oval)
            sx = math.sin(adjusted_theta) * math.cos(phi) * r * (C.WORLD_HALF_X / 120)
            sy = abs(math.cos(adjusted_theta)) * r + 20
            sz = math.sin(adjusted_theta) * math.sin(phi) * r * (C.WORLD_HALF_Z / 120)

            fps  = random.randint(C.STAR_FPS_MIN, C.STAR_FPS_MAX)
            scl  = random.uniform(C.STAR_SCALE_MIN, C.STAR_SCALE_MAX)
            _SkySprite(frames=frames, fps=fps, position=Vec3(sx, sy, sz), scale=scl, col=color.gray)


class _SkySprite(Entity):
    """Billboard sky sprite with simple frame animation. Always visible."""

    def __init__(self, frames, fps, position, scale, col):
        super().__init__(
            model='quad',
            position=position,
            scale=scale,
            color=col,
            billboard=True,
            double_sided=True,
            unlit=True,
        )
        self._frames  = frames
        self._fps     = fps
        self._timer   = random.uniform(0, 1)
        self._idx     = random.randint(0, max(0, len(frames) - 1))

        if frames:
            self.texture = frames[self._idx]

        try:
            self.set_fog_off()
        except Exception:
            pass

    def update(self):
        if not self._frames:
            return
        self._timer += __import__('ursina').time.dt
        if self._timer >= 1.0 / self._fps:
            self._timer = 0
            self._idx = (self._idx + 1) % len(self._frames)
            self.texture = self._frames[self._idx]
