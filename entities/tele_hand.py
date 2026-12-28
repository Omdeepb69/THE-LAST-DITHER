"""
entities/tele_hand.py  –  Left hand holding the bow
"""

import math
from ursina import Entity, camera, held_keys, mouse, lerp, clamp, time as ut
from config import GameConfig as C
from utils  import load_frames, safe_dt


class TeleHand(Entity):

    def __init__(self):
        super().__init__(
            parent=camera,
            model='quad',
            scale=1.1,
            position=(-0.4, -0.9, 1.1),
            rotation=(20, -10, 0),
            origin=(0, -0.5),
            unlit=True,
        )
        self.frames     = load_frames(C.asset('left_hand', 'bow_hold'))
        self._fps       = 18
        self._timer     = 0.0
        self._idx       = 0
        self._base_pos  = self.position
        self._bob_timer = 0.0

        if self.frames:
            self.texture = self.frames[0]

    def update(self):
        dt = safe_dt(ut.dt)

        # Animation
        if self.frames:
            self._timer += dt
            if self._timer >= 1.0 / self._fps:
                self._timer = 0
                self._idx = (self._idx + 1) % len(self.frames)
                self.texture = self.frames[self._idx]

        # Sway
        try:
            mx = mouse.velocity[0] if not math.isnan(mouse.velocity[0]) else 0
            my = mouse.velocity[1] if not math.isnan(mouse.velocity[1]) else 0
        except Exception:
            mx = my = 0

        sw  = C.BOW_SWAY_AMOUNT
        t   = clamp(dt * C.BOW_SWAY_SPEED, 0, 1)
        bp  = self._base_pos

        pull = held_keys['right mouse'] or held_keys['left shift'] or held_keys['right shift']

        # Retract hand during pull
        target_z = 0.4 if pull else 1.1
        self.z = lerp(self.z, target_z, dt * 5)

        float_x = math.sin(ut.time() * 1.5) * 0.02
        float_y = math.cos(ut.time() * 2.5) * 0.02
        try:
            from ursina import player as _p
            jump_off = clamp(getattr(_p, 'air_time', 0) * 5, 0, 0.4)
        except Exception:
            jump_off = 0

        tx = bp.x - mx * sw * 5 + float_x
        ty = bp.y - my * sw * 5 + float_y - jump_off
        self.x = lerp(self.x, tx, t)
        self.y = lerp(self.y, ty, t)

        rz = lerp(self.rotation_z, mx * 20 - 10, t)
        rx = lerp(self.rotation_x, 20 - my * 10, t)
        self.rotation_z = rz
        self.rotation_x = rx

        # Bob
        is_moving = any(held_keys[k] for k in ('w', 'a', 's', 'd'))
        try:
            from ursina import player as _p
            grounded = getattr(_p, 'grounded', True)
        except Exception:
            grounded = True

        if is_moving and grounded:
            self._bob_timer += dt * C.BOW_BOB_SPEED
            self.x += math.cos(self._bob_timer) * C.BOW_BOB_AMOUNT * 0.2
            self.y += math.sin(self._bob_timer * 2) * C.BOW_BOB_AMOUNT * 0.4
