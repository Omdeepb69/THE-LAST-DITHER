"""
entities/onibi.py  –  Roaming fire spirit
==========================================
Float + bob + roam within a radius of their spawn point.
Receives manual_update() from ChunkManager.
"""

import math
import random
from ursina import Entity, Vec3, color
from config import GameConfig as C
from utils  import safe_dt


class Onibi(Entity):

    def __init__(self, frames, pos):
        super().__init__(
            model='quad',
            position=pos,
            scale=3.5,
            billboard=True,
            unlit=True,
            color=color.white,
        )
        self.frames   = frames
        self._timer   = random.uniform(0, 1)
        self._idx     = random.randint(0, max(0, len(frames) - 1))
        self._fps     = 18
        self.is_alive = True

        if frames:
            self.texture = frames[self._idx]

        # Roaming
        self._speed      = random.uniform(C.ONIBI_SPEED_MIN, C.ONIBI_SPEED_MAX)
        self._spawn_pos  = Vec3(*pos)
        self._roam_r     = 40
        self._target     = self._pick_target()

        # Bobbing
        self._bob_speed  = random.uniform(2, 4)
        self._bob_phase  = random.uniform(0, 6.28)

    # ── ChunkManager interface ──────────────────────────────────────────────

    def manual_update(self, _bench, player_pos):
        import ursina
        dt = safe_dt(ursina.time.dt)

        # Animation
        if self.frames:
            self._timer += dt
            if self._timer >= 1.0 / self._fps:
                self._timer = 0
                self._idx   = (self._idx + 1) % len(self.frames)
                self.texture = self.frames[self._idx]

        # Roam
        d = (self._target - self.position)
        d.y = 0
        if d.length() < 1.5:
            self._target = self._pick_target()
        else:
            mv = d.normalized() * self._speed * dt
            self.position += mv

        # Bob
        self.y += math.sin(ursina.time.time * self._bob_speed + self._bob_phase) * 0.015

    # ── Internal ───────────────────────────────────────────────────────────

    def _pick_target(self):
        from systems.terrain import TerrainSystem   # late import to avoid circular
        angle = random.uniform(0, 2 * math.pi)
        dist  = random.uniform(10, self._roam_r)
        tx    = self._spawn_pos.x + math.cos(angle) * dist
        tz    = self._spawn_pos.z + math.sin(angle) * dist
        # Approximate ground height using the global terrain (accessed via import)
        ty    = self._spawn_pos.y + random.uniform(-2, 2)
        return Vec3(tx, ty, tz)
