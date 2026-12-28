"""
entities/env_sprite.py  –  Passive animated environment sprite
===============================================================
Trees, grass etc.  Receives manual_update() from ChunkManager.
Animation is distance-gated: no update beyond ANIM_CULL_DIST.
"""

import math
import random
from ursina import Entity, Vec3
from utils  import safe_dt

_ANIM_CULL_DIST_SQ = 160 ** 2   # skip animation beyond this (squared)


class AnimatedEnvSprite(Entity):
    """Lightweight animated billboard. Pre-loaded frames passed in."""

    __slots__ = (
        'frames', 'ping_pong', 'base_fps', '_timer',
        '_idx', '_forward', 'is_alive',
    )

    def __init__(self, frames, ping_pong, fps, pos, scale_xy, col):
        super().__init__(
            model='quad',
            position=pos,
            scale=scale_xy,
            color=col,
            billboard=True,
            collider=None,
        )
        self.frames    = frames
        self.ping_pong = ping_pong
        self.base_fps  = fps
        self._timer    = random.uniform(0, 1)
        self._idx      = random.randint(0, max(0, len(frames) - 1))
        self._forward  = True
        self.is_alive  = True

        if frames:
            self.texture = frames[self._idx]

    # ── ChunkManager interface ──────────────────────────────────────────────

    def manual_update(self, _bench_dt, player_pos: Vec3):
        if not self.frames:
            return

        # Distance gate – skip animation for far-away sprites
        dx = self.x - player_pos.x
        dz = self.z - player_pos.z
        if dx * dx + dz * dz > _ANIM_CULL_DIST_SQ:
            return

        import ursina
        dt = safe_dt(ursina.time.dt)
        self._timer += dt
        spf = 1.0 / self.base_fps
        if self._timer < spf:
            return
        self._timer = 0

        old = self._idx
        n   = len(self.frames)

        if self.ping_pong:
            if self._forward:
                self._idx += 1
                if self._idx >= n:
                    self._idx = n - 2
                    self._forward = False
            else:
                self._idx -= 1
                if self._idx < 0:
                    self._idx = 1
                    self._forward = True
        else:
            self._idx = (self._idx + 1) % n

        self._idx = max(0, min(self._idx, n - 1))
        if self._idx != old:
            self.texture = self.frames[self._idx]
