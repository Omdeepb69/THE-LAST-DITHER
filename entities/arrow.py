"""
entities/arrow.py  –  Projectile + SonicBoom effect
"""

import math
from ursina import Entity, color, Vec3, destroy, time as ut
from config import GameConfig as C
from utils  import load_frames, safe_dt


class SonicBoom(Entity):
    _frames: list = []  # class-level cache – loaded once

    def __init__(self, position, rotation):
        if not SonicBoom._frames:
            SonicBoom._frames = load_frames(C.asset('effects', 'sonicboom'))

        super().__init__(
            model='quad',
            position=position,
            scale=5,
            unlit=True,
            billboard=True,
        )
        self.world_rotation = rotation
        self._frames = SonicBoom._frames
        self._fps    = 12
        self._timer  = 0.0
        self._idx    = 0
        if self._frames:
            self.texture = self._frames[0]

    def update(self):
        dt = safe_dt(ut.dt)
        if not self._frames:
            destroy(self)
            return
        self._timer += dt
        if self._timer >= 1.0 / self._fps:
            self._timer = 0
            self._idx  += 1
            if self._idx >= len(self._frames):
                destroy(self)
            else:
                self.texture = self._frames[self._idx]


class Arrow(Entity):
    def __init__(self, position, rotation):
        super().__init__(
            model='cube',
            color=color.white,
            scale=(0.05, 0.05, 1.5),
            position=position,
        )
        self.world_rotation = rotation
        self._speed    = C.ARROW_SPEED
        self._dist     = 0.0
        self._lifetime = C.ARROW_LIFETIME
        self._booms    = 0
        SonicBoom(position=self.world_position, rotation=self.world_rotation)
        self._booms = 1

    def update(self):
        dt = safe_dt(ut.dt)
        step = self.forward * self._speed * dt
        self.position += step
        self._dist    += step.length()
        self._lifetime -= dt

        if self._booms < C.ARROW_MAX_BOOMS and self._dist >= self._booms * C.BOOM_INTERVAL:
            SonicBoom(position=self.world_position, rotation=self.world_rotation)
            self._booms += 1

        if self._lifetime <= 0:
            destroy(self)
