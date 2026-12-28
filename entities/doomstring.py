"""
entities/doomstring.py  –  Player bow weapon (right hand)
==========================================================
Handles pull, aim, release, animation, sway, bob, and FOV zoom.
"""

import math
import random
from ursina import Entity, camera, color, held_keys, mouse, lerp, clamp, time as ut
from config import GameConfig as C
from utils  import load_frames, safe_dt
from entities.arrow import Arrow


class Doomstring(Entity):

    def __init__(self):
        super().__init__(
            parent=camera,
            model='quad',
            scale=3.0,
            position=(0, -1.1, 1.2),
            rotation=(30, 0, 0),
            origin=(0, -0.5),
            unlit=True,
        )
        self._anims = {
            'rest':      load_frames(C.asset('doomstring', 'rest')),
            'pulled':    load_frames(C.asset('doomstring', 'pulled')),
            'releasing': load_frames(C.asset('doomstring', 'release')),
        }
        self.state  = 'rest'
        self._fps   = 18
        self._timer = 0.0
        self._fidx  = 0
        self._pull_transitioned = False
        self._release_phase     = 1

        self._base_pos  = self.position
        self._bob_timer = 0.0
        self._target_fov = C.BOW_DEFAULT_FOV

        self._crosshair = self._make_crosshair()

        frames = self._anims['rest']
        if frames:
            self.texture = frames[0]

    # ── Ursina update ───────────────────────────────────────────────────────

    def update(self):
        dt   = safe_dt(ut.dt)
        pull = held_keys['right mouse'] or held_keys['left shift'] or held_keys['right shift']

        # ── State transitions ────────────────────────────────────────────
        if pull:
            if self.state == 'rest':
                self._set_state('pulled')
                self._pull_transitioned = False
            self._target_fov = C.BOW_AIMED_FOV
            self._crosshair.enabled = True
            self._get_player_speed_setter()(C.PLAYER_SPEED_PULLED)
        else:
            if self.state == 'pulled':
                self._set_state('releasing')
                self._release_phase = 1
                Arrow(
                    position=camera.world_position + camera.forward * 3,
                    rotation=camera.world_rotation,
                )
            if self.state == 'releasing' and self._release_phase == 2:
                self._target_fov = C.BOW_DEFAULT_FOV
                self._crosshair.enabled = False
                self._get_player_speed_setter()(C.PLAYER_SPEED)
            elif self.state not in ('pulled', 'releasing'):
                self._target_fov = C.BOW_DEFAULT_FOV
                self._crosshair.enabled = False
                self._get_player_speed_setter()(C.PLAYER_SPEED)

        # ── FOV lerp ──────────────────────────────────────────────────────
        camera.fov = lerp(camera.fov, self._target_fov, dt * 5)

        # ── Animation ─────────────────────────────────────────────────────
        frames = self._anims[self.state]
        if frames:
            self._timer += dt
            if self._timer >= 1.0 / self._fps:
                self._timer = 0
                self._advance_frame(frames)
                self.texture = frames[min(self._fidx, len(frames) - 1)]

        # ── Sway + bob ───────────────────────────────────────────────────
        self._apply_sway_bob(dt, pull)

    # ── Internal ───────────────────────────────────────────────────────────

    def _set_state(self, s):
        self.state  = s
        self._fidx  = 0
        self._timer = 0

    def _advance_frame(self, frames):
        n = len(frames)
        if self.state == 'pulled':
            if not self._pull_transitioned:
                self._fidx += 1
                if self._fidx >= n:
                    self._fidx = max(0, n // 2)
                    self._pull_transitioned = True
            else:
                self._fidx += 1
                if self._fidx >= n:
                    self._fidx = max(0, n // 2)
        elif self.state == 'releasing':
            if self._release_phase == 1:
                self._fidx += 1
                if self._fidx >= n:
                    self._fidx = n - 1
                    self._release_phase = 2
        else:
            self._fidx = (self._fidx + 1) % n

    def _apply_sway_bob(self, dt, pull):
        try:
            mx = mouse.velocity[0] if not math.isnan(mouse.velocity[0]) else 0
            my = mouse.velocity[1] if not math.isnan(mouse.velocity[1]) else 0
        except Exception:
            mx = my = 0

        sw   = C.BOW_SWAY_AMOUNT
        t    = clamp(dt * C.BOW_SWAY_SPEED, 0, 1)
        bp   = self._base_pos

        lift = 0.35 if (pull or self.state == 'releasing') else 0
        tx   = bp.x - mx * sw * 5
        ty   = bp.y - my * sw * 5 + lift

        float_x = math.sin(ut.time() * 1.5) * 0.02
        float_y = math.cos(ut.time() * 2.5) * 0.02
        try:
            from ursina import player as _p
            jump_off = clamp(getattr(_p, 'air_time', 0) * 5, 0, 0.4)
        except Exception:
            jump_off = 0

        tx += float_x
        ty += float_y - jump_off

        self.x = lerp(self.x, tx, t)
        self.y = lerp(self.y, ty, t)

        rot_z = lerp(self.rotation_z, mx * 20,             t)
        rot_x_target = 60 if pull else 30
        rot_x = lerp(self.rotation_x, rot_x_target - my * 10, t)
        self.rotation_z = rot_z
        self.rotation_x = rot_x

        # End releasing
        if self.state == 'releasing' and self._release_phase == 2:
            if abs(self.rotation_x - 30) < 1.2 and abs(self.y - bp.y) < 0.06:
                self._set_state('rest')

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

    def _get_player_speed_setter(self):
        def _set(speed):
            try:
                from ursina import player as _p
                _p.speed = speed
            except Exception:
                pass
        return _set

    def _make_crosshair(self):
        ch = Entity(
            parent=camera.ui,
            model='quad',
            color=color.rgb(200, 200, 200),
            scale=0.002,
            enabled=False,
        )
        Entity(parent=ch, model='quad', color=color.rgb(255, 100, 100), scale=2.0)
        for i in range(4):
            Entity(
                parent=ch,
                model='quad',
                color=color.rgb(150, 150, 150),
                scale=(10, 1),
                position=(math.cos(i * math.pi / 2) * 1.5, math.sin(i * math.pi / 2) * 1.5, 0),
                rotation_z=i * 90,
            )
        return ch
