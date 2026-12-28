"""
entities/gloomer.py  –  Stealthy crawling predator
====================================================
State machine: sleep → transform → attack
Triggers jumpscare when catching the player.
"""

import random
from ursina import Entity, Vec3, color, camera, invoke, destroy, distance
from config import GameConfig as C
from utils  import load_frames, safe_dt


class Gloomer(Entity):

    _STATES = ('sleep', 'transform', 'attack')

    def __init__(self, pos):
        super().__init__(
            model='quad',
            position=pos,
            scale=6,
            billboard=True,
            collider='box',
            color=color.rgb(55, 55, 55),
        )
        self.state     = 'sleep'
        self.is_alive  = True
        self._fps      = C.GLOOMER_FPS
        self._timer    = 0.0
        self._fidx     = 0
        self._terrain_ref = None  # set by GameManager after terrain is ready

        # Lazy-load animations
        self._anims: dict[str, list] = {
            'sleep':     load_frames(C.asset('gloomer', 'sleep')),
            'transform': load_frames(C.asset('gloomer', 'transform')),
            'attack':    load_frames(C.asset('gloomer', 'attack')),
        }

        frames = self._anims[self.state]
        if frames:
            self.texture = frames[0]

    # ── ChunkManager interface ──────────────────────────────────────────────

    def manual_update(self, _bench, player_pos: Vec3):
        if not self.is_alive:
            return

        import ursina
        dt   = safe_dt(ursina.time.dt)
        dist = distance(self.position, player_pos)

        # ── State logic ──────────────────────────────────────────────────
        if self.state == 'sleep':
            if dist < C.GLOOMER_TRIGGER_DIST:
                self._change_state('transform')

        elif self.state == 'transform':
            if dist > C.GLOOMER_RESET_DIST:
                self._change_state('sleep')
                return

        elif self.state == 'attack':
            if dist > C.GLOOMER_RESET_DIST:
                self._change_state('sleep')
                return
            # Follow player on XZ
            mv = player_pos - self.position
            mv.y = 0
            if mv.length() > 1:
                self.position += mv.normalized() * C.GLOOMER_SPEED * dt
            # Catch
            if dist < C.GLOOMER_CATCH_DIST:
                self._trigger_jumpscare()
                return

        # ── Animation ────────────────────────────────────────────────────
        frames = self._anims[self.state]
        if not frames:
            return

        self._timer += dt
        if self._timer >= 1.0 / self._fps:
            self._timer = 0
            n = len(frames)
            if self.state == 'transform':
                if self._fidx < n - 1:
                    self._fidx += 1
                else:
                    self._change_state('attack')
            else:
                self._fidx = (self._fidx + 1) % n
            if self._fidx < len(self._anims[self.state]):
                self.texture = self._anims[self.state][self._fidx]

        # Keep on ground
        if self._terrain_ref:
            self.y = self._terrain_ref.get_height(self.x, self.z) + self.scale_y * 0.15

    # ── Internal ───────────────────────────────────────────────────────────

    def _change_state(self, new_state):
        if new_state == self.state:
            return
        self.state  = new_state
        self._fidx  = 0
        self._timer = 0.0
        frames = self._anims[new_state]
        if frames:
            self.texture = frames[0]

    def _trigger_jumpscare(self):
        self.is_alive = False
        from ursina import player as _p
        try:
            _p.enabled = False
            _p.cursor.visible = True
        except Exception:
            pass

        overlay = Entity(
            parent=camera.ui,
            model='quad',
            texture=C.asset('gloomer', 'gloomer_attack.png'),
            scale=(camera.aspect_ratio, 1),
            color=color.white,
            z=-1,
        )

        def _cleanup():
            destroy(overlay)
            try:
                _p.enabled = True
                _p.cursor.visible = False
            except Exception:
                pass

        invoke(_cleanup, delay=2)
        destroy(self)
