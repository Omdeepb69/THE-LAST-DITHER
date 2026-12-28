"""player.py  -  You: movement, breath, the guard, the dash, and what the hand is holding up."""
import math
import random

import numpy as np
from panda3d.core import Vec2, Vec3, Vec4
from ursina import held_keys, mouse

from .fx import ICHOR, LIGHTC, SPARK, Arrow, Pop, Shot, Slash
from .gfx import Sheet, build_geom, unit_quad
from .state import WEAPON_KEYS, WEAPONS

EYE = 1.62


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def eout(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3

JUMP = 7.2                                                  # just over a metre
HOLD, FULL = .2, 1.15                                       # held this long a cut turns heavy; this long, and it is as heavy as it gets
BITE = .42                                                  # how far into the swing the edge is when it reaches them
CUT, WARD, HEAVY = ('j', 'c'), ('k', 'v'), ('l', 'b')       # the keys that do what the mouse does


class Player:
    def __init__(self, g):
        self.g = g
        self.st = g.st
        self.x = self.y = self.z = 0.0
        self.yaw = self.pitch = 0.0
        self.vy = 0.0
        self.grounded = True
        self.hp = self.st.max_hp
        self.breath = self.st.max_st
        self.breath_wait = 0.0
        self.scream = self.st.max_scream
        self.vx = self.vz = 0.0
        self.dash_t = 0.0
        self.dash_d = (0, 0)
        self.iframe = 0.0
        self.guard = False
        self.guard_t = 9.0
        self.guard_broken = 0.0
        self.parry_anim = 0.0
        self.hurt_t = 9.0
        self.stagger = 0.0
        self.act = None                    # current attack
        self.combo = 0
        self.combo_t = 0.0
        self.buffer = None
        self.hold_t = 0.0                  # how long attack has been held
        self.charging = False
        self.draw_t = 0.0                  # bow
        self.drink_t = 0.0
        self.lowered = False
        self.swap_t = 0.0
        self.swap_to = None
        self.lantern = False
        self.lock = None
        self.bob = 0.0
        self.step_acc = 0.0
        self.sprinting = False
        self.last_fwd = -9.0
        self.dead = False
        self.air_t = 0.0                    # since you last stood on something
        self.shift_t = -9.0
        self.turn = [0.0, 0.0]              # the arrow keys
        self.kick = Vec2(0, 0)
        self.blend = None
        self.minutes = 0                   # Seven Minutes stacks
        self.honed = 0.0                   # a turned blow, waiting in the Straightedge
        self.minutes_t = 0.0
        self.halo_t = 0.0
        self.halo_hit = {}
        self.ring_out = None               # thrown corona
        self.still_t = 0.0
        self.fall_from = None
        self.safe = None
        self.turned = 0
        self.comb_used = False
        self.held = {}                     # injected keys (tests)
        self.want = None                   # a weapon asked for while the hand was busy
        self.look = Vec2(0, 0)
        self.edge = 0.0                    # you slipped a blow by a hair: the next cut knows it
        self.dash_at = -9.0
        self.punch = self.zoom = 0.0
        self.seek = None                   # who this blow is for
        self.vmodel = Hands(self)

    # ── helpers ────────────────────────────────────────────────────────────────────────────
    @property
    def weapon(self):
        w = self.st.slots[self.st.slot]
        return w or 'doomstring'

    @property
    def wdef(self):
        return WEAPONS[self.weapon]

    def key(self, *ks):
        return any(held_keys[k] or self.held.get(k) for k in ks)

    def eye(self):
        return Vec3(self.x, self.y + EYE, self.z)

    def fwd(self):
        a = math.radians(self.yaw)
        return math.sin(a), math.cos(a)

    def aim(self):
        a, p = math.radians(self.yaw), math.radians(self.pitch)
        return Vec3(math.sin(a) * math.cos(p), math.sin(p), math.cos(a) * math.cos(p))

    def busy(self):
        return self.act or self.dash_t > 0 or self.stagger > 0 or self.drink_t > 0 or self.swap_t > 0

    def spend(self, n):
        self.breath = max(-15, self.breath - n)
        self.breath_wait = .55 if self.breath > 0 else 1.1

    def place(self, x, y, z, yaw=None):
        self.x, self.y, self.z = x, y, z
        self.vy = 0
        self.grounded = True
        self.fall_from = None
        self.safe = (x, y, z)
        if yaw is not None:
            self.yaw, self.pitch = yaw, 0

    # ── input ─────────────────────────────────────────────────────────────────────────────
    def input(self, k):
        g = self.g
        if self.dead:
            return
        # every blow has a key as well as a mouse button (two sets: one for each hand)
        if k in CUT or k in (CUT[0] + ' up', CUT[1] + ' up'):
            if self.weapon == 'doomstring' and not self.lowered:      # with the bow it is the string: see update()
                self.charging = False
                return
            k = 'left mouse up' if k.endswith(' up') else 'left mouse down'
        elif k in WARD:
            k = 'right mouse down'
        elif k in HEAVY:
            if self.lowered:
                k = 'left mouse down'
            else:
                self.charging = False
                self.buffer = ('heavy', .3)
                return
        if k == 'left mouse down':
            self.hold_t = 0.0
            self.charging = True
            if self.lowered:
                self.lowered = False
                self.charging = False
                g.snd.play('ember_draw', .5)
            else:
                self.buffer = ('light', .4)                      # at once; whether it is a heavy one shows by the time the blade is back
        elif k == 'left mouse up':
            self.charging = False
        elif k == 'space':
            self.buffer = ('jump', .16)
        elif k in ('left control', 'right control', 'z'):
            self.buffer = ('dash', .22)
        elif k in ('left shift', 'right shift'):
            self.shift_t = g.real
        elif k in ('left shift up', 'right shift up'):            # a tap is a dash; held, it is a run
            if g.real - self.shift_t < .2:
                self.buffer = ('dash', .22)
        elif k == 'r':
            self.buffer = ('drink', .3)
        elif k == 'f':
            self.buffer = ('art', .3)
        elif k == 'right mouse down':
            if self.lowered:
                self.lowered = False
                g.snd.play('ember_draw', .5)
            elif self.weapon != 'doomstring':
                self.guard_t = 0.0
        elif k == 'x':
            self.draw_weapon(self.st.slots[1 - self.st.slot])
        elif k in ('scroll up', 'scroll down'):
            own = [w for w in WEAPON_KEYS if w in self.st.weapons]
            i = own.index(self.want or self.weapon)
            self.draw_weapon(own[(i + (1 if k == 'scroll down' else -1)) % len(own)])
        elif k in '123456789' and len(k) == 1:
            w = WEAPON_KEYS[int(k) - 1]
            if w in self.st.weapons:
                self.draw_weapon(w)
            else:
                g.ui.hud.belt_t = 2.6
                g.snd.play('inv_nope', .3)
        elif k == 'q':
            if not self.act:
                self.lowered = not self.lowered
                g.snd.play('ember_holster' if self.lowered else 'ember_draw', .5)
                self.vmodel.embers()
        elif k == 'g':
            if self.st.has('lantern'):
                self.lantern = not self.lantern
                g.snd.play('lantern_ignite' if self.lantern else 'lantern_creak_0', .45, pan=.3)
        elif k in ('middle mouse down', 't'):
            self.toggle_lock()
        elif k == 'w':
            if g.clock - self.last_fwd < .28:
                self.sprinting = True
            self.last_fwd = g.clock

    def draw_weapon(self, w):
        """Into your hand, as soon as the hand is free.  The one you were holding waits behind it (X)."""
        self.g.ui.hud.belt_t = 2.6
        self.want = w if w and w != self.weapon else None
        self.reach()

    def reach(self):
        w, st = self.want, self.st
        if not w or self.act or self.swap_t > 0 or self.dead:
            return
        self.want = None
        if w not in st.slots:
            st.slots[1 - st.slot] = w
        self.swap(st.slots.index(w))

    def swap(self, slot):
        if slot == self.st.slot or not self.st.slots[slot] or self.act or self.swap_t > 0:
            return
        self.st.slot = slot
        self.swap_t = .34
        self.lowered = False
        self.draw_t = 0
        self.combo = 0
        self.vmodel.equip()
        self.g.snd.play('ember_draw', .5)

    def toggle_lock(self):
        if self.lock:
            self.lock = None
            return
        best, bv = None, .55
        e, a = self.eye(), self.aim()
        for f in self.g.foes:
            if not f.alive or f.unlockable:
                continue
            d = f.centre() - e
            L = d.length()
            if L > 26:
                continue
            v = d.dot(a) / max(L, .1) - L * .006
            if v > bv and self.g.lv.sees(e.x, e.y, e.z, f.x, f.y + 1.2, f.z):
                best, bv = f, v
        self.lock = best
        if best:
            self.g.snd.play('inv_tick', .5)

    # ── being hurt ─────────────────────────────────────────────────────────────────────────
    def hurt(self, dmg, kind='lit', src=None, post=10, projectile=False, foe=None, unblockable=False):
        """Returns 'miss' | 'parry' | 'block' | 'hit'."""
        g = self.g
        if self.dead or g.mode not in ('play',) or g.god:
            return 'miss'
        if g.settings['gentle']:
            dmg *= .6
        if self.iframe > 0:
            if self.dash_t > 0 and self.edge < .9 and (foe is not None or projectile):       # by a hair
                self.edge = 1.3
                self.breath = min(self.st.max_st, self.breath + 10)
                self.punch = max(self.punch, 4)
                if g.foe_rate == 1:
                    g.slow(.35, 1.1 if 'c_seven' in self.st.worn else .32)
                g.snd.play('hush', .5 if 'c_seven' in self.st.worn else .3, 1.2)
                self.vmodel.embers()
                g.tip('hair', 'You slipped it by a hair. The next cut goes deeper.')
            g.stats['dodged'] += 1
            return 'miss'
        facing = True
        if src is not None:
            dx, dz = src.x - self.x, src.z - self.z
            L = math.hypot(dx, dz) or 1
            fx, fz = self.fwd()
            facing = (dx * fx + dz * fz) / L > .15 or L < .4
        if self.guard and facing and not unblockable and self.guard_broken <= 0:
            if self.guard_t < .2 and kind == 'lit':
                self.parry_anim = .34
                self.honed = 3.5
                self.breath = min(self.st.max_st, self.breath + 18)
                self.scream = min(self.st.max_scream, self.scream + 12)
                self.iframe = .25
                g.stop(.11)
                g.shake(.35)
                g.snd.play('parry', .95, random.uniform(.96, 1.05))
                f = self.fwd()
                at = (self.x + f[0] * .9, self.y + 1.45, self.z + f[1] * .9)
                g.parts.burst(at, 24, LIGHTC + SPARK, 5, 5, .06, .5, 9, 1)
                g.r.flash_light(at, 9, (1.6, 1.5, 1.3), .25)
                g.stats['parried'] += 1
                if foe:
                    foe.parried(1.5 if 'c_bell' in self.st.worn else 1.0)
                return 'parry'
            if kind == 'lit':
                cost = dmg * (.45 if 'c_door' in self.st.worn else .95)
                self.spend(cost)
                self.hp -= dmg * .14
                self.kick.y -= 3
                g.shake(.25)
                g.snd.play('block', .8, random.uniform(.9, 1.1))
                g.parts.burst((self.x + self.fwd()[0] * .8, self.y + 1.3, self.z + self.fwd()[1] * .8), 8, BONE_, 3, 3, .06, .4, 9, 1)
                if self.breath <= 0:
                    self.guard_broken = 1.0
                    self.stagger = .55
                    g.snd.play('guard_break', .9)
                    g.shake(.6)
                self.check_death()
                return 'block'
        if 'c_sun' in self.st.worn:
            dmg *= 1.15
        self.hp -= dmg
        self.hurt_t = 0.0
        self.iframe = .35
        self.act = None
        self.charging = False
        self.drink_t = 0.0
        self.draw_t = 0.0
        self.minutes = 0
        if dmg > 16:
            self.stagger = .3 if dmg < 34 else .45
        if src is not None:
            dx, dz = self.x - src.x, self.z - src.z
            L = math.hypot(dx, dz) or 1
            k = min(9, dmg * .22)
            self.vx += dx / L * k
            self.vz += dz / L * k
        g.stop(.05)
        g.shake(min(1.0, .3 + dmg / 55))
        g.snd.play('hurt', .9, random.uniform(.92, 1.06))
        g.stats['hit'] += 1
        self.check_death()
        return 'hit'

    def check_death(self):
        if self.hp <= 0 and not self.dead:
            if 'c_comb' in self.st.worn and not self.comb_used:
                self.comb_used = True
                self.hp = self.st.max_hp * .3
                self.iframe = 1.6
                self.g.toast('A comb is drawn through your hair. You do not go out.', 'c_comb')
                self.g.snd.play('lullaby_note', .9)
                self.g.r.flash_light((self.x, self.y + 1.5, self.z), 12, (2, 1.8, 1.4), .8)
                return
            self.hp = 0
            self.dead = True
            self.g.on_player_dead()

    # ── attacking ──────────────────────────────────────────────────────────────────────────
    def try_actions(self):
        if not self.buffer:
            return
        kind = self.buffer[0]
        g, st = self.g, self.st
        if kind == 'jump':
            can = (not self.act or self.act['t'] > self.act['wind'] + self.act['act']) and self.dash_t <= 0 and self.stagger <= 0 and self.drink_t <= 0
            if can and self.breath > 0 and (self.grounded or self.air_t < .1 and self.vy <= 0):
                self.buffer = None
                self.jump()
            return
        if kind == 'dash':
            can = (not self.act or self.act['t'] > self.act['wind'] + self.act['act'] or self.act['t'] < self.act['wind'] and not self.act.get('finish')) and self.dash_t <= 0 and self.stagger <= .12 and self.swap_t < .2
            if can and self.breath > 0 and self.grounded:
                self.buffer = None
                self.act = None
                self.drink_t = 0
                self.start_dash()
            return
        late = 0 < self.dash_t < .1 and not self.act and self.stagger <= 0 and self.swap_t <= 0 and self.drink_t <= 0
        if self.busy() and not (kind in ('light', 'heavy') and (late or self.act and self.act['t'] > self.act['wind'] + self.act['act'] + self.act['rec'] * .34)):
            return
        if self.lowered and kind in ('light', 'heavy', 'art'):
            self.lowered = False
        if kind in ('light', 'heavy'):
            if self.breath <= 0:
                return
            if self.weapon == 'doomstring' and kind == 'heavy':
                kind = 'light'
            if self.wdef.get('thrown') and self.ring_out:
                return
            self.buffer = None
            self.swing(kind)
        elif kind == 'drink':
            self.buffer = None
            if st.flasks > 0 and self.hp < st.max_hp:
                self.drink_t = .95
                g.snd.play('drink', .7)
            elif st.flasks <= 0:
                g.snd.play('inv_nope', .4)
        elif kind == 'art':
            self.buffer = None
            self.art()

    def jump(self):
        self.act = None
        self.vy = JUMP
        self.grounded = False
        self.air_t = 1.0
        self.fall_from = self.y
        L = math.hypot(self.vx, self.vz)
        if L > 7.4:                                               # a running jump, not a flight
            self.vx, self.vz = self.vx / L * 7.4, self.vz / L * 7.4
        if self.g.in_combat():
            self.spend(9)
        self.kick.y += 1.2
        self.g.snd.play('dash', .3, random.uniform(1.25, 1.4))
        self.g.footstep(.35)
        for _ in range(6):
            self.g.parts.emit((self.x + random.uniform(-.3, .3), self.y + .08, self.z + random.uniform(-.3, .3)), (random.uniform(-1.4, 1.4), random.uniform(.3, 1), random.uniform(-1.4, 1.4)), (.35, .34, .33), .1, .45, 2)

    def start_dash(self):
        fx, fz = self.fwd()
        f = self.key('w') - self.key('s')
        s = self.key('d') - self.key('a')
        if not f and not s:
            f = -1
        dx, dz = fx * f + fz * s, fz * f - fx * s
        L = math.hypot(dx, dz) or 1
        self.dash_d = (dx / L, dz / L)
        self.dash_t = .3
        self.dash_at = self.g.clock
        self.iframe = max(self.iframe, .27)
        self.spend(10 if 'c_zero' in self.st.worn else 20)
        self.g.snd.play('dash', .6, random.uniform(.94, 1.06))
        self.kick.x += s * 2.2
        for _ in range(7):
            self.g.parts.emit((self.x, self.y + .15, self.z), (-self.dash_d[0] * 2 + random.uniform(-1, 1), random.uniform(.5, 1.6), -self.dash_d[1] * 2 + random.uniform(-1, 1)), (.35, .34, .33), .12, .5, 2)

    def swing(self, kind):
        d, g = self.wdef, self.g
        blade = self.weapon != 'doomstring' and not d.get('thrown')
        own = self.charging and kind in ('light', 'heavy') and blade
        base = d['lights'][0]
        f = self.finishable() if blade else None
        if f:                                                     # they have nothing left to hold up
            s = dict(base, path='thrust', wind=.2, act=.12, rec=.36, dmg=2.5, post=1.0, stam=0, reach=4.4 + f.radius, arc=80, step=2, finish=f)
            kind, own, self.combo = 'heavy', False, 0
            f.broken = max(f.broken, 1.0)
            self.iframe, self.zoom = .8, .5
            g.slow(.2, .55)
        elif kind == 'heavy':
            s = dict(d['heavy'])
            self.combo = 0
        elif blade and self.grounded and g.clock - self.dash_at < .5:      # out of a slip
            s = dict(base, path='thrust', wind=base['wind'] * .7, rec=base['rec'] * 1.1, dmg=1.3, post=base['post'] * 1.4, reach=base['reach'] + .4, arc=60, step=3.0)
            self.combo, self.dash_at = 1, -9.0
        elif blade and self.grounded and self.sprinting:                   # with a run behind it
            s = dict(base, path='over', wind=base['wind'] * 1.3, act=.14, rec=base['rec'] * 1.4, dmg=1.6, post=base['post'] * 1.9, stam=base['stam'] * 1.3, reach=base['reach'] + .3, arc=75, step=3.4)
            self.combo = 1
        else:
            if self.combo_t <= 0 and not self.act:                # (one cut may still be running into the next)
                self.combo = 0
            s = dict(d['lights'][self.combo % len(d['lights'])])
            self.combo = (self.combo + 1) % len(d['lights'])
        s.update(t=0.0, hit=set(), kind=kind, struck=False, own=own)
        if not self.grounded and blade and not f:                 # with your weight behind it
            s['dmg'], s['post'], s['path'] = s['dmg'] * 1.3, s['post'] * 1.6, 'over'
        self.seek = f or (self.mark() if blade else None)
        if self.seek:                                             # as far as they are, and no further
            q = self.seek
            gap = math.hypot(q.x - self.x, q.z - self.z) - q.radius - 1.9
            far = clamp(gap, 0, s['step'] + 1.5)
            for k in (.5, 1.0):                                   # never off an edge
                dx, dz = (q.x - self.x) * k, (q.z - self.z) * k
                if g.lv.floor_at(self.x + dx, self.z + dz, self.y) < self.y - 1.4:
                    far = min(far, s['step'])
            s['step'] = far
        if self.weapon == 'halfmoon':
            self.turned += 1
            s['dark'] = self.turned % 2 == 0 or kind == 'heavy'
        self.act = s
        self.spend(s['stam'])
        self.vmodel.start(s)

    def finishable(self):
        fx, fz = self.fwd()
        for f in self.g.foes:
            if f.alive and f.broken > .05 and abs(f.y - self.y) < 2.5:
                dx, dz = f.x - self.x, f.z - self.z
                L = math.hypot(dx, dz)
                if L < f.radius + 3.6 and (dx * fx + dz * fz) / max(L, .1) > .4:
                    return f

    def mark(self):
        """Whoever you most likely mean."""
        if self.lock and self.lock.alive:
            return self.lock if self.lock.dist() < 6.5 + self.lock.radius else None
        if not self.g.settings.get('assist', True):
            return None
        fx, fz = self.fwd()
        best, bv = None, 9e9
        for f in self.g.foes:
            if not f.alive or f.unlockable or f.peace or f.intangible() or abs(f.y - self.y) > 2.5:
                continue
            dx, dz = f.x - self.x, f.z - self.z
            L = math.hypot(dx, dz)
            c = (dx * fx + dz * fz) / max(L, .1)
            if L > 5.2 + f.radius or c < .5:
                continue
            v = L + (1 - c) * 6
            if v < bv and self.g.lv.sees(self.x, self.y + 1.2, self.z, f.x, max(f.y + .9, self.y + .6), f.z):
                best, bv = f, v
        return best

    def weigh(self, a, dt):
        """The key is still down.  A cut becomes a heavy one; a heavy one goes on gathering.  True while the blade waits."""
        g = self.g
        if not self.charging or not a.get('own') or a['t'] >= a['wind']:
            return False
        if a['kind'] == 'light':
            if self.hold_t >= HOLD:
                h = dict(self.wdef['heavy'])
                h.update(t=min(self.hold_t, h['wind'] * .5), hit=set(), kind='heavy', struck=False, own=True)
                self.spend(max(0, h['stam'] - a['stam']))
                self.combo, self.act = 0, h
                self.vmodel.start(h)
                return True
            return a['t'] + dt >= a['wind']
        if a['t'] + dt < a['wind']:
            return False
        if self.hold_t < FULL:
            return True
        self.charging = False                                      # as heavy as it gets: it goes
        a['full'] = True
        g.snd.play('charged', .6)
        self.punch = 5
        return False

    def damage(self, s, f):
        g, st = self.g, self.st
        dmg = st.power(self.weapon) * s['dmg']
        if self.weapon == 'trimmer' and (f.broken > 0 or f.is_behind(self.x, self.z)):
            dmg *= 2
        elif f.is_behind(self.x, self.z) and f.unaware():
            dmg *= 2.2
        if self.weapon == 'minutes':
            dmg *= 1 + .09 * self.minutes
        if self.weapon == 'straightedge' and self.honed > 0:
            dmg *= 1.5
            self.honed = 0
            f.open_t = 0
            g.snd.play('crit', .5, 1.3)
        if 'c_even' in st.worn:
            dmg *= 1 + .5 * (1 - clamp(self.hp / st.max_hp))
        if 'c_sun' in st.worn and s['kind'] == 'heavy':
            dmg *= 1.3
        if f.open_t > 0 and f.broken <= 0:                        # you turned their blow: they are wide open
            dmg *= 1.4
            f.open_t = 0
        if self.edge > 0:
            dmg *= 1.35
            self.edge = 0
            g.snd.play('crit', .35, 1.5)
        post = 11 * s['post'] * (1.25 if self.weapon == 'clapper' else 1.0)
        return dmg, post

    def strike(self, s):
        """The active frames: who is in the way?"""
        g = self.g
        fx, fz = self.fwd()
        for f in list(g.foes):
            if not f.alive or f in s['hit'] or f.intangible():
                continue
            dx, dz = f.x - self.x, f.z - self.z
            L = math.hypot(dx, dz)
            if L > s['reach'] + f.radius or f.y > self.y + 2.6 + f.height * .3 or f.y + f.height < self.y - .8:
                continue
            c = (dx * fx + dz * fz) / max(L, .01)
            if L > f.radius + .7 and c < math.cos(math.radians(s['arc'] / 2 + math.degrees(math.atan2(f.radius, max(L, .3))) * .8)):
                continue
            if not g.lv.sees(self.x, self.y + 1.2, self.z, f.x, max(f.y + .9, self.y + .6), f.z):
                continue
            s['hit'].add(f)
            dmg, post = self.damage(s, f)
            k = 1.0
            at = Vec3(f.x - dx / max(L, .01) * f.radius * .7, max(f.y + min(f.height * .6, 1.5), self.y + .8), f.z - dz / max(L, .01) * f.radius * .7)
            side = {'slashR': -1, 'slashL': 1, 'spin': -1}.get(s['path'], 0)
            heavy, was = s['kind'] == 'heavy', f.broken > 0
            r = f.hit(dmg, post, at, (fx + fz * side * .5, fz - fx * side * .5), src='melee', heavy=heavy)
            if r == 'blocked':
                g.stop(.05)
                self.kick.x += random.choice((-3, 3))
                continue
            self.scream = min(self.st.max_scream, self.scream + 7)
            big = heavy or s['dmg'] > 1.45
            g.stop((.10 if big else .06) + .015 * min(3, s['post']) + (.05 if r == 'dead' else 0))
            g.shake(.14 + .11 * s['post'])
            self.kick.x += side * (3.4 if big else 2.2)
            self.kick.y += {'over': -3.4, 'thrust': 1.6}.get(s['path'], 0)
            self.punch = max(self.punch, 7 if big else 3.5)
            g.snd.play('bite_heavy' if big else 'bite', .75, random.uniform(.92, 1.08))
            g.add_fx(Slash(g, at, {'slashR': -38, 'slashL': 38, 'over': 84, 'thrust': -6, 'spin': -8}.get(s['path'], 15) + random.uniform(-7, 7), (2.5 if big else 1.8) * (1.35 if f.boss else 1), dark=s.get('dark')))
            if s.get('finish') is f or was and heavy:
                g.stop(.2)
                g.snd.play('finish', .9)
                self.heal(self.st.max_hp * .06)
                g.add_fx(Slash(g, at, 58, 3.0))
            if s.get('dark') or s.get('drain'):
                self.heal(dmg * .12)
            if self.weapon == 'minutes' and self.minutes < 7:
                self.minutes += 1
                self.minutes_t = 7.0
                g.snd.play('tick', .5, .8 + self.minutes * .07)
        if not s['struck']:
            s['struck'] = True
            a = self.aim()
            g.lv_strike(self.x + a.x * 1.6, self.y + EYE + a.y * 1.6, self.z + a.z * 1.6, s['reach'])

    def heal(self, n):
        self.hp = min(self.st.max_hp, self.hp + n)

    def art(self):
        g, d, w = self.g, self.wdef, self.weapon
        if self.scream < d['art_cost']:
            g.snd.play('inv_nope', .4)
            g.ui.hud.poke('scream')
            return
        self.scream -= d['art_cost']
        fx, fz = self.fwd()
        g.snd.play('art', .8)
        if w == 'doomstring':
            self.loose(2.4, pierce=True)
        elif w == 'straightedge':
            self.dash_d, self.dash_t, self.iframe = (fx, fz), .2, .26
            self.act = dict(WEAPONS[w]['heavy'], wind=.12, act=.2, rec=.28, reach=5.6, arc=60, dmg=2.5, post=2.4, step=2, t=0.0, hit=set(), kind='art', struck=False, path='thrust')
            self.vmodel.start(self.act)
        elif w == 'crook':
            self.act = dict(WEAPONS['crook']['lights'][0], t=0.0, hit=set(), kind='art', struck=True, path='hook')
            self.vmodel.start(self.act)
            best, bd = None, 9.0
            for f in g.foes:
                L = math.hypot(f.x - self.x, f.z - self.z)
                if f.alive and L < bd and ((f.x - self.x) * fx + (f.z - self.z) * fz) / max(L, .1) > .8:
                    best, bd = f, L
            if best:
                best.pull(self.x + fx * 1.7, self.z + fz * 1.7)
                best.hit(self.st.power(w) * 1.2, 30, best.centre(), (-fx, -fz), src='art', heavy=True)
                g.stop(.08)
        elif w == 'trimmer':
            self.dash_d = (fx, fz)
            self.dash_t = .26
            self.iframe = .4
            self.act = dict(WEAPONS[w]['heavy'], wind=.06, act=.24, rec=.2, reach=3, arc=300, dmg=2.0, post=2.0, t=0.0, hit=set(), kind='art', struck=False)
            self.vmodel.start(self.act)
        elif w == 'clapper':
            self.act = dict(WEAPONS[w]['heavy'], wind=.45, t=0.0, hit=set(), kind='art', struck=False, path='over')
            self.vmodel.start(self.act)

            def toll():
                g.snd.play('toll', 1.0)
                g.shake(.9)
                from .fx import Mark
                g.add_fx(Mark(g, 'ring_ember', self.x, self.y, self.z, 8, .5, grow=1))
                for f in g.foes:
                    if f.alive and math.hypot(f.x - self.x, f.z - self.z) < 7.5 and abs(f.y - self.y) < 3:
                        f.hit(self.st.power(w) * .8, 48, f.centre(), (f.x - self.x, f.z - self.z), src='art', heavy=True)
            g.after(.5, toll)
        elif w == 'needle':
            for k in range(3):
                g.after(k * .16, lambda: (not self.dead) and self._plot())
        elif w == 'halfmoon':
            self.act = dict(WEAPONS[w]['heavy'], wind=.16, dmg=2.2, t=0.0, hit=set(), kind='art', struck=False, drain=True, dark=True)
            self.vmodel.start(self.act)
        elif w == 'corona':
            self.halo_t = 5.0
            self.halo_hit = {}
            self.halo = Pop(g, 'img:assets/weapons/corona.png', self.eye(), 1.6)
        elif w == 'minutes':
            g.slow(.12, 3.2)
            g.snd.play('hush', .9)
            g.r.set_fx(white=.35)

    def _plot(self):
        self.act = dict(WEAPONS['needle']['lights'][0], wind=.04, act=.07, rec=.1, dmg=1.15, post=1.2, reach=4.8, arc=34, step=2.5, t=0.0, hit=set(), kind='art', struck=False)
        self.vmodel.start(self.act)

    def loose(self, k, pierce=False):
        """Let the string go.  k 0..1 is the draw (above 1: the art)."""
        g = self.g
        a = self.aim()
        if self.lock and self.lock.alive:
            a = self.lock.centre() - self.eye()
            a.normalize()
        full = k >= .98
        dmg = self.st.power('doomstring') * (.55 + .75 * min(1, k)) * (1.9 if pierce else 1.35 if full else 1)
        p = self.eye() + a * .9
        s = Arrow(g, p, a, dmg, post=9 + 14 * min(k, 1.4), pierce=pierce)
        s.on_hit = lambda f: g.arrow_landed(s, f)
        g.add_shot(s)
        g.snd.play('bow_release', .85, 1.0 if full else 1.12)
        g.shake(.2 + .2 * min(k, 1.5))
        self.kick.y += 2.5
        self.vmodel.released()

    # ── every frame ────────────────────────────────────────────────────────────────────────
    def update(self, dt, raw):
        g, st = self.g, self.st
        lv = g.lv
        control = g.mode == 'play' and not self.dead
        self.honed = max(0.0, self.honed - dt)
        self.edge = max(0.0, self.edge - dt)
        self.punch *= max(0, 1 - raw * 9)
        self.zoom = max(0.0, self.zoom - raw)
        self.hurt_t += raw
        for k in ('iframe', 'guard_broken', 'parry_anim', 'stagger', 'swap_t', 'combo_t', 'minutes_t'):
            v = getattr(self, k)
            if v > 0:
                setattr(self, k, v - dt)
        if self.minutes_t <= 0:
            self.minutes = 0
        # look ------------------------------------------------------------------------------
        if control:
            m = mouse.velocity
            for i, (a, b, v) in enumerate((('right arrow', 'left arrow', 165), ('up arrow', 'down arrow', 95))):     # without a mouse at all
                self.turn[i] += ((self.key(a) - self.key(b)) * v - self.turn[i]) * min(1, raw * 12)
            self.look += Vec2(self.turn[0], self.turn[1]) * raw * g.settings['sens']
            sens = 105 * g.settings['sens']
            mx, my = m[0] * sens + self.look.x, m[1] * sens * (-1 if g.settings['invert_y'] else 1) + self.look.y
            self.look = Vec2(0, 0)
            if self.lock:
                f = self.lock
                if not f.alive or math.hypot(f.x - self.x, f.z - self.z) > 32:
                    self.lock = None
                else:
                    c = f.centre()
                    ty = math.degrees(math.atan2(c.x - self.x, c.z - self.z))
                    d = (ty - self.yaw + 180) % 360 - 180
                    self.yaw += d * min(1, raw * 11)
                    L = math.hypot(c.x - self.x, c.z - self.z)
                    tp = math.degrees(math.atan2(c.y - .1 - (self.y + EYE), max(L, 1)))
                    self.pitch += (clamp(tp, -40, 40) - self.pitch) * min(1, raw * 9)
                    self.yaw += mx * .15
            else:
                self.yaw = (self.yaw + mx) % 360
                self.pitch = clamp(self.pitch + my, -84, 84)
            self.vmodel.sway(mx, my)
            q = self.seek
            if q and not self.lock and self.act and q.alive and self.act['t'] < self.act['wind'] + self.act['act'] * .5:
                if abs(mx) > 2.2:                                  # you meant somewhere else
                    self.seek = None
                else:
                    d = (math.degrees(math.atan2(q.x - self.x, q.z - self.z)) - self.yaw + 180) % 360 - 180
                    if abs(d) > 5:
                        self.yaw = (self.yaw + math.copysign(min(abs(d) - 4, 330 * raw), d)) % 360
        # movement --------------------------------------------------------------------------
        fw = sd = 0
        if control and self.stagger <= 0:
            fw = self.key('w') - self.key('s')
            sd = self.key('d') - self.key('a')
        fx, fz = self.fwd()
        wx, wz = fx * fw + fz * sd, fz * fw - fx * sd
        L = math.hypot(wx, wz)
        bow_drawn = self.draw_t > 0
        want_guard = control and self.key('right mouse', *WARD) and self.weapon != 'doomstring' and not self.lowered and not self.act and self.dash_t <= 0 and self.drink_t <= 0 and self.guard_broken <= 0 and self.stagger <= 0
        if want_guard and not self.guard:
            self.guard_t = min(self.guard_t, .02)
        self.guard = want_guard
        self.guard_t += dt
        if fw <= 0 or self.guard or bow_drawn or self.breath <= 0 or self.act:
            self.sprinting = False
        if fw > 0 and self.key('left shift') and self.breath > 5 and not self.guard and not bow_drawn and not self.act:
            self.sprinting = True
        speed = 5.6
        if self.sprinting:
            speed = 9.2
        if self.guard:
            speed = 3.2
        if bow_drawn:
            speed = 3.4
        if self.drink_t > 0:
            speed = 2.6
        if self.act:
            speed = 3.6 if self.act['t'] < self.act['wind'] + self.act['act'] else 4.6
        if self.lowered:
            speed = min(speed * 1.05, 9.6)
        speed *= getattr(g.area, 'wade', 1.0)
        tx, tz = (wx / L * speed, wz / L * speed) if L > .01 else (0, 0)
        k = min(1, dt * (13 if self.grounded else 3))
        self.vx += (tx - self.vx) * k
        self.vz += (tz - self.vz) * k
        mvx, mvz = self.vx, self.vz
        if self.dash_t > 0:
            self.dash_t -= dt
            q = 15.5 * (.45 + .55 * clamp(self.dash_t / .3))
            mvx, mvz = self.dash_d[0] * q, self.dash_d[1] * q
        if self.act and self.act['wind'] * .6 < self.act['t'] < self.act['wind'] + self.act['act']:
            q = self.act['step'] / (self.act['act'] + self.act['wind'] * .4)
            t = self.seek or self.lock
            if not (t and math.hypot(t.x - self.x, t.z - self.z) < t.radius + 1.3):
                mvx += fx * q
                mvz += fz * q
        moving = math.hypot(mvx, mvz)
        ox, oz = self.x, self.z
        if moving > .01:
            nx, nz = lv.slide(self.x, self.z, self.y, mvx * dt, mvz * dt)
            for f in g.foes:                                     # bodies are solid
                if f.alive and f.solid and self.dash_t <= 0:
                    dx, dz = nx - f.x, nz - f.z
                    r = f.radius + .35
                    d2 = dx * dx + dz * dz
                    if d2 < r * r and abs(f.y - self.y) < f.height:
                        d = math.sqrt(d2) or .01
                        px, pz = f.x + dx / d * r, f.z + dz / d * r
                        if lv.free(px, pz, self.y):
                            nx, nz = px, pz
            self.x, self.z = nx, nz
        gone = math.hypot(self.x - ox, self.z - oz)
        # gravity ---------------------------------------------------------------------------
        gy = lv.floor_at(self.x, self.z, self.y)
        if self.vy > 0 or self.y > gy + .06 and not (self.grounded and self.y - gy < .6):
            if self.grounded:
                self.fall_from = self.y
                self.air_t = 0.0
            self.grounded = False
            self.air_t += dt
            self.vy -= 24 * dt
            ny = self.y + self.vy * dt
            if self.vy > 0 and not lv.free(self.x, self.z, ny):       # something overhead
                ny, self.vy = self.y, 0.0
            self.y = max(gy, ny)
            self.fall_from = max(self.y if self.fall_from is None else self.fall_from, self.y)
            if self.y <= gy and self.vy <= 0:
                self.land(gy)
        else:
            if not self.grounded:
                self.land(gy)
            self.grounded = True
            self.y += (gy - self.y) * min(1, dt * 16) if abs(gy - self.y) < .8 else gy - self.y
            self.vy = 0
            i, j = lv.cell(self.x, self.z)
            if lv.inside(i, j) and not lv.nofloor[i, j]:
                self.safe = (self.x, self.y, self.z)
        if self.y < lv.kill_y and not self.dead:
            self.fell()
        # footsteps and bob -----------------------------------------------------------------
        if self.grounded:
            self.bob += gone * 1.35
            self.step_acc += gone
            if self.step_acc > (3.0 if self.sprinting else 2.2) and self.dash_t <= 0:
                self.step_acc = 0
                g.footstep(.42 if self.sprinting else .28)
                g.noise(self.x, self.z, 9 if self.sprinting else 4 if not self.guard else 2)
        # breath ----------------------------------------------------------------------------
        if self.sprinting and gone > 0 and g.in_combat():
            self.spend(13 * dt)
            self.breath_wait = .3
        if self.breath_wait > 0:
            self.breath_wait -= dt
        elif self.breath < st.max_st and not self.act:
            self.breath = min(st.max_st, self.breath + (24 if self.guard else 52) * dt)
        base = st.max_scream * .5
        if self.scream < base:
            self.scream = min(base, self.scream + (4.2 if 'c_thread' in st.worn else 2.2) * dt)
        # drinking --------------------------------------------------------------------------
        if self.drink_t > 0:
            b = self.drink_t
            self.drink_t -= dt
            if b > .4 >= self.drink_t:
                st.flasks -= 1
                self.heal(46 + 16 * st.flask_power + st.max_hp * .12)
                g.snd.play('ember_draw', .8, .8)
                g.r.flash_light(self.eye(), 8, (1.4, .8, .35), .5)
                g.parts.burst((self.x + fx * .6, self.y + 1.2, self.z + fz * .6), 14, SPARK, 1.4, 3, .05, .7, 1, 1)
                if 'c_remainder' in st.worn:
                    for f in g.foes:
                        if f.alive and math.hypot(f.x - self.x, f.z - self.z) < 5:
                            f.hit(28 + 10 * st.flask_power, 20, f.centre(), (f.x - self.x, f.z - self.z), src='art')
        # the bow ---------------------------------------------------------------------------
        if self.weapon == 'doomstring' and control and not self.lowered and self.swap_t <= 0:
            if self.key('right mouse', *WARD, *CUT) and not self.busy():
                if self.draw_t == 0:
                    if not self.vmodel.bow_ready():
                        pass
                    elif self.scream < 8:
                        if g.clock - getattr(self, '_nope', -9) > .8:
                            self._nope = g.clock
                            g.snd.play('inv_nope', .4)
                            g.ui.hud.poke('scream')
                    else:
                        g.snd.play('bow_draw', .55)
                        self.draw_t = .001
                else:
                    self.draw_t += dt
            elif self.draw_t > 0:
                if self.draw_t > .03 and not self.busy():
                    k = clamp((self.draw_t - .1) / .75)
                    self.scream = max(0, self.scream - 14)
                    self.loose(k)
                self.draw_t = 0.0
        else:
            self.draw_t = 0.0
        # attacks ---------------------------------------------------------------------------
        if self.charging:
            self.hold_t += raw
            if self.hold_t > .26 and not self.buffer and not self.busy() and self.breath > 0 and self.weapon != 'doomstring':
                self.buffer = ('heavy', .3)
                if self.wdef.get('thrown'):
                    self.charging = False
        if self.buffer:
            self.buffer = (self.buffer[0], self.buffer[1] - raw)
            if self.buffer[1] <= 0:
                self.buffer = None
        if control:
            self.try_actions()
        if self.act:
            a = self.act
            before = a['t']
            if self.weigh(a, dt):
                a = self.act
                a['t'] = before = min(a['t'] + dt, a['wind'] - 1e-4)
            else:
                a['t'] += dt
                if before < a['wind'] <= a['t'] and a.get('own') and a['kind'] == 'heavy':
                    k = clamp((self.hold_t - a['wind']) / (FULL - a['wind']))
                    a['dmg'], a['post'] = a['dmg'] * (1 + .5 * k), a['post'] * (1 + .4 * k)
            if before < a['wind'] <= a['t'] and a['path'] != 'throw':
                g.snd.play('whoosh_heavy' if a['dmg'] * self.wdef['power'] > 44 or a['kind'] == 'heavy' else 'whoosh', .55, random.uniform(.92, 1.1))
                g.noise(self.x, self.z, 6)
            if a['path'] == 'throw' and before < a['wind'] <= a['t']:
                self.throw(a)
            elif a['wind'] + a['act'] * BITE <= a['t'] and before < a['wind'] + a['act'] and a['path'] not in ('throw', 'hook'):
                self.strike(a)
            if a['t'] >= a['wind'] + a['act'] + a['rec']:
                self.act = None
                self.combo_t = .45
        self._corona(dt)
        self.camera(raw, moving)
        self.reach()
        self.vmodel.update(dt, raw, moving)

    def throw(self, a):
        g = self.g
        d = self.aim()
        if self.lock and self.lock.alive:
            d = self.lock.centre() - self.eye()
            d.normalize()
        dmg, post = self.st.power('corona') * a['dmg'], 11 * a['post']
        s = Shot(g, 'img:assets/weapons/corona.png', self.eye() + d * .6 - Vec3(0, .2, 0), d * 21, dmg, size=1.3, life=6, side='player', post=post, hit_r=.75, pierce=True, trail=LIGHTC)
        s.reach, s.back, s.t = a['reach'], False, 0.0
        base = s.update

        def fly(dt):
            s.t += dt
            if not s.back and (s.t * 21 > s.reach or g.lv.blocks_point(*(s.pos + s.vel * .06))):
                s.back = True
                s.seen = set()
            if s.back:
                e = self.eye() - Vec3(0, .4, 0)
                v = e - s.pos
                if v.length() < 1.0:
                    self.ring_out = None
                    g.snd.play('catch', .6)
                    s.remove()
                    return False
                v.normalize()
                s.vel = v * 25
                s.pos += s.vel * dt
                s.life = 5
                for f in g.foes:
                    if f.alive and f not in s.seen and f.touch(s.pos, s.hit_r):
                        s.seen.add(f)
                        f.hit(dmg, post, s.pos, (s.vel.x, s.vel.z), src='shot')
                        self.scream = min(self.st.max_scream, self.scream + 5)
                s.place()
                return True
            if not base(dt):
                self.ring_out = None
                return False
            return True
        s.update = fly
        self.ring_out = s
        g.add_shot(s)
        g.snd.play('whoosh', .7, 1.3)

    def _corona(self, dt):
        if self.halo_t <= 0:
            return
        g = self.g
        self.halo_t -= dt
        a = g.clock * 6
        x, z = self.x + math.cos(a) * 2.3, self.z + math.sin(a) * 2.3
        self.halo.s.move(x, self.y + .5, z)
        for f in g.foes:
            if f.alive and math.hypot(f.x - x, f.z - z) < f.radius + .9 and g.clock - self.halo_hit.get(f, -9) > .5 and abs(f.y - self.y) < 2.5:
                self.halo_hit[f] = g.clock
                f.hit(self.st.power('corona') * .9, 9, f.centre(), (f.x - self.x, f.z - self.z), src='art')
        if self.halo_t <= 0:
            self.halo.remove()

    def land(self, gy):
        self.grounded = True
        self.y = gy
        if self.fall_from is not None:
            h = self.fall_from - gy
            if h > .8:
                self.g.footstep(min(1, .3 + h * .1))
                self.kick.y -= min(9, h * 1.4)
            if h > 7.5 and self.g.mode == 'play' and not self.g.god:
                self.hp -= (h - 7) * 11
                self.hurt_t = 0
                self.g.snd.play('hurt', .8)
                self.check_death()
        self.fall_from = None
        self.vy = 0

    def fell(self):
        """Off the edge of the world: it costs you, but it sets you back on your feet."""
        g = self.g
        self.hp -= self.st.max_hp * .34
        self.hurt_t = 0
        g.snd.play('hurt', .8)
        if self.hp <= 0:
            if self.safe:
                self.x, self.y, self.z = self.safe
            self.hp = 0
            self.dead = True
            g.on_player_dead()
            return
        g.blink()
        self.x, self.y, self.z = self.safe
        self.vy = self.vx = self.vz = 0
        self.dash_t = 0
        self.grounded = True
        self.fall_from = None

    def camera(self, raw, moving):
        g = self.g
        cam = g.camera
        self.kick *= max(0, 1 - raw * 9)
        t = clamp(moving / 6)
        by = math.sin(self.bob * 2) * .045 * t if self.grounded else 0
        bx = math.cos(self.bob) * .03 * t if self.grounded else 0
        s = g.trauma ** 2 * g.settings['shake']
        c = g.clock * 37
        sx, sy, sr = (math.sin(c) + math.sin(c * 1.7)) * s * 1.4, (math.sin(c * 1.3 + 2) + math.sin(c * 2.1)) * s * 1.4, math.sin(c * 1.1 + 4) * s * 2.4
        dash = -math.sin(clamp(self.dash_t / .3) * math.pi) * .16 if self.dash_t > 0 else 0
        h = EYE + by + dash
        roll = sr + self.kick.x * .7 + (self.dash_d[0] * self.fwd()[1] - self.dash_d[1] * self.fwd()[0]) * (3.2 * clamp(self.dash_t / .3))
        if self.dead:
            self.dead_t = getattr(self, 'dead_t', 0) + raw
            k = ease(self.dead_t / 1.4)
            h -= 1.25 * k
            roll += 26 * k
        else:
            self.dead_t = 0
        fx, fz = self.fwd()
        cam.setPos(self.x + fz * bx, self.y + h, self.z - fx * bx)
        cam.setHpr(-(self.yaw + sx), self.pitch + self.kick.y + sy, roll)
        if self.blend:                                        # coming back from somebody else's eyes
            b = self.blend
            b[2] += raw / .45
            k = ease(b[2])
            q, w = cam.getPos(), cam.getHpr()
            cam.setPos(b[0] + (q - b[0]) * k)
            cam.setHpr(b[1].x + ((w.x - b[1].x + 180) % 360 - 180) * k, b[1].y + (w.y - b[1].y) * k, b[1].z + (w.z - b[1].z) * k)
            if b[2] >= 1:
                self.blend = None
        aim = self.vmodel.aiming()
        fov = g.settings['fov'] + (7 if self.sprinting and moving > 6 else 0) - (15 if aim else 0) + (5 if self.dash_t > 0 else 0) - self.punch - (16 if self.zoom > 0 else 0)
        cur = g.camera.fov
        if abs(cur - fov) > .05:
            g.camera.fov = cur + (fov - cur) * min(1, raw * (5 if self.weapon == 'doomstring' else 22 if self.punch > .5 or self.zoom > 0 else 9))


BONE_ = [(.9, .88, .84), (.7, .68, .66)]


# ── the viewmodel ───────────────────────────────────────────────────────────────────────────
# x, y, z: where the handle hangs (there is only the one arm; the mark in its palm holds the rest up).  r: the blade leans right.  p: it points away from you.
REST = dict(x=.62, y=-.43, z=1.32, r=-14, p=24, h=-6)
RUN = dict(x=.60, y=-.50, z=1.16, r=-34, p=50, h=-10)          # it flies ahead of you, point first
GUARD = dict(x=.60, y=-.50, z=1.15, r=-58, p=4, h=8)
PATHS = {                      # [wind-up pose, strike pose A, strike pose B]
    'slashR': [dict(x=.80, y=-.35, z=1.2, r=28, p=34, h=0), dict(x=.22, y=-.50, z=1.35, r=-12, p=72, h=0), dict(x=-.55, y=-.72, z=1.2, r=-80, p=52, h=0)],
    'slashL': [dict(x=-.55, y=-.35, z=1.2, r=-38, p=34, h=0), dict(x=.05, y=-.50, z=1.35, r=12, p=72, h=0), dict(x=.95, y=-.72, z=1.2, r=78, p=52, h=0)],
    'over': [dict(x=.50, y=-.22, z=1.2, r=-22, p=-4, h=0), dict(x=.2, y=-.38, z=1.35, r=-2, p=64, h=0), dict(x=.08, y=-1.0, z=1.5, r=-4, p=98, h=0)],
    'thrust': [dict(x=.55, y=-.75, z=.75, r=22, p=58, h=0), dict(x=.16, y=-.42, z=1.55, r=4, p=76, h=-4), dict(x=.1, y=-.36, z=1.95, r=2, p=80, h=-3)],
    'spin': [dict(x=.95, y=-.50, z=1.1, r=58, p=40, h=0), dict(x=.1, y=-.50, z=1.4, r=-10, p=78, h=0), dict(x=-.95, y=-.58, z=1.1, r=-96, p=48, h=0)],
    'bash': [dict(x=.1, y=-1.2, z=1.0, r=0, p=0, h=0), dict(x=0, y=-.9, z=1.7, r=0, p=50, h=0), dict(x=0, y=-1.0, z=1.6, r=0, p=40, h=0)],
    'throw': [dict(x=.9, y=-.5, z=.9, r=40, p=-10, h=-20), dict(x=.3, y=-.3, z=1.8, r=0, p=60, h=0), dict(x=.2, y=-.3, z=2.6, r=0, p=70, h=0)],
    'hook': [dict(x=.4, y=-.6, z=.9, r=10, p=40, h=0), dict(x=.1, y=-.4, z=2.2, r=0, p=76, h=0), dict(x=.2, y=-.8, z=1.0, r=10, p=40, h=0)],
}


def curve(P, n=5):
    """A smooth line through a few points: [(position, u)], u running 0..len-1."""
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(n):
            t = k / n
            out.append(((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t * t * t) * .5, i + t))
    out.append((P[-1], len(P) - 1.0))
    return out


def pmix(a, b, t):
    return {k: a[k] + (b[k] - a[k]) * t for k in a}


PALM = Vec3(-.054, .665, 0)            # the mark, on the open hand
MASS = {'clapper': .72, 'minutes': .82, 'halfmoon': .9, 'trimmer': 1.3, 'needle': 1.25, 'corona': 1.15}      # how briskly each one answers


class Hands:
    def __init__(self, p):
        self.p, self.g = p, p.g
        r = p.g.r
        self.root = r.vm.attachNewNode('hands')
        self.hand_s = Sheet.get('dir:assets/left_hand/bow_hold')
        self.hand = self._quad(self.hand_s, 1.1)
        self.blade = {k: Sheet.get(f'dir:assets/weapons/straightedge/{k}') for k in ('idle', 'charge', 'hot')}
        self.twirl = 0.0
        self.still = 0.0
        self.bond = None                                # the threads between the mark and the weapon
        self.mid = Vec3(0, 0, 0)                        # where they sag, and how fast that is moving
        self.midv = Vec3(0, 0, 0)
        self.vel = {k: 0.0 for k in REST}
        self.frm, self.was = dict(REST), None           # where the weapon was when this blow began
        self.lead = [0.0, 0.0, 0.0]
        self.grip = 0.0
        self.rule = []
        self.weap = None
        self.sheet = None
        self.bow = {k: Sheet.get(f'dir:assets/doomstring/{k}') for k in ('rest', 'pulled', 'release')}
        self.cur = dict(REST)
        self.t = 0.0
        self.sw = Vec2(0, 0)
        self.bow_st, self.bow_i, self.bow_t, self.looped, self.phase = 'rest', 0, 0.0, False, 1
        self.bw = [0.0, -1.1, 30.0, 0.0]                # the bow: x, y, how far it leans, how far it rolls
        self.hd = [-.4, -.9, 1.1]                       # the open hand
        self.bob_t = self.air = 0.0
        self.fov = 90.0
        self.act = None
        self.hide_k = 0.0
        self.smear = None
        self.lan_s = Sheet.get('dir:assets/items/hanging_lantern')
        self.lan = self._quad(self.lan_s, .62, origin=.92)
        self.lan.hide()
        self.lan_a = self.lan_v = 0.0
        self.lan_k = 0.0
        self.flask = self._quad(Sheet.get('img:assets/icons/ember.png'), .42)
        self.flask.hide()
        self.motes = []
        self.trail = []
        self.equip()

    def _quad(self, sheet, size, origin=0.0):
        n = self.root.attachNewNode('v')
        q = unit_quad().copyTo(n)
        q.setScale(size * sheet.fw / sheet.fh, size, 1)
        q.setY(-origin * size)
        q.setShader(self.g.r.sh_sprite, 10)
        q.setTexture(sheet.tex, 10)
        q.setTwoSided(True)
        q.setShaderInputs(uvr=sheet.uvr(0), tint=Vec4(1, 1, 1, 1), local_l=Vec3(0), flash=Vec4(0), dissolve=0.0, glow=1.0,
                          edge_hot=Vec3(1, .86, .52), edge_cold=Vec3(.92, .36, .1), cells=Vec2(sheet.fw / 2, sheet.fh / 2))
        q.setDepthTest(False)
        q.setDepthWrite(False)
        q.setBin('fixed', 10)
        n.setPythonTag('q', q)
        return n

    def equip(self):
        if self.weap:
            self.weap.removeNode()
        w = self.p.weapon
        if w == 'doomstring':
            self.sheet = self.bow['rest']
            self.weap = self._quad(self.sheet, 3.0)
        else:
            self.sheet = self.blade['idle'] if w == 'straightedge' else Sheet.get(f'img:assets/weapons/{w}.png')
            size = {'trimmer': 1.25, 'clapper': 1.5, 'minutes': 1.62, 'needle': 1.6, 'straightedge': 1.62, 'corona': 1.15, 'halfmoon': 1.45, 'crook': 1.5}.get(w, 1.55)
            self.weap = self._quad(self.sheet, size, origin=.13 if w != 'corona' else .583)
        self.wname = w
        self.twirl = 1.0 if w not in ('doomstring', 'corona') else 0.0
        self.still = 0.0
        self.bow_st, self.bow_i, self.bow_t = 'rest', 0, 0.0
        self.bw = [0.0, -1.1, 30.0, 0.0]

    def embers(self):
        for _ in range(12):
            self.motes.append([Vec3(random.uniform(-.1, .7), random.uniform(-.7, -.2), 1.2), Vec3(random.uniform(-.3, .3), random.uniform(.2, .7), 0), random.uniform(.3, .8)])

    def start(self, act):
        self.act = act

    def released(self):
        self.bow_st, self.bow_i, self.bow_t, self.phase = 'release', 0, 0.0, 1

    def bow_ready(self):
        """The string has to come back before it can be drawn again."""
        return self.bow_st != 'release' or self.phase == 2

    def aiming(self):
        return self.wname == 'doomstring' and (self.p.draw_t > 0 or not self.bow_ready())

    def _bow(self, p, raw, moving):
        """The Doomstring, moving exactly as it did in the first version of the game: it rises and tips
        forward as it is pulled, trembles through its last six frames while held, kicks, and settles."""
        if p.draw_t > 0:
            if self.bow_st != 'pulled':
                self.bow_st, self.bow_i, self.bow_t, self.looped = 'pulled', 0, 0.0, False
        elif self.bow_st == 'pulled':
            self.bow_st, self.bow_i = 'rest', 0
        sh = self.bow[self.bow_st]
        self.bow_t += raw
        if self.bow_t >= 1 / 18:
            self.bow_t = 0.0
            self.bow_i += 1
            if self.bow_st == 'pulled':
                if self.bow_i >= sh.n:
                    self.bow_i = 6
            elif self.bow_st == 'release':
                if self.bow_i >= sh.n:
                    self.bow_i, self.phase = sh.n - 1, 2
            else:
                self.bow_i %= sh.n
        x, y, lean, roll = self.bw
        tx, ty, tl = self.sw.x * .3, -1.1 + self.sw.y * .3, 30 - self.sw.y * 40
        if self.bow_st == 'pulled' or self.bow_st == 'release' and self.phase == 1:
            tl = 60
        k = clamp(raw * 4)
        if self.bow_st == 'pulled':
            y += (ty + .35 - y) * k
            ty += .35
        else:
            y += (ty - y) * k
        x += (tx - x) * k
        x += (tx + math.sin(self.t * 1.5) * .02 - x) * k
        y += (ty - self.air + math.cos(self.t * 2.5) * .02 - y) * k
        lean += (tl - lean) * k
        roll += (-self.sw.x * 60 - roll) * k
        if self.bow_st == 'release' and self.phase == 2 and abs(lean - 30) < 1 and abs(y + 1.1) < .05:
            self.bow_st, self.bow_i, self.bow_t = 'rest', 0, 0.0
        if moving > .5 and p.grounded:
            x += math.cos(self.bob_t) * .01 * raw * 60
            y += math.sin(self.bob_t * 2) * .02 * raw * 60
        self.bw = [x, y, lean, roll]
        return self.bow[self.bow_st], min(self.bow_i, self.bow[self.bow_st].n - 1)

    def sway(self, mx, my):
        self.sw += Vec2(-mx * .01, -my * .01)

    def update(self, dt, raw, moving):
        p, g = self.p, self.g
        self.t += raw
        t = self.t
        self.sw *= max(0, 1 - raw * 8)
        self.sw.x, self.sw.y = clamp(self.sw.x, -.25, .25), clamp(self.sw.y, -.2, .2)
        k = clamp(moving / 6) if p.grounded else 0
        bx, by = math.cos(p.bob) * .035 * k, abs(math.sin(p.bob)) * -.045 * k
        fl = math.sin(t * 1.5) * .012
        L = g.lv.light_at(p.x, p.z) if g.lv else (0, 0, 0)
        b = clamp(.88 + (L[0] + L[1]) * .12 + (.1 if p.lantern else 0), 0, 1.08)
        hurt = clamp(1 - p.hurt_t / .3)
        tint = Vec4(b + hurt * .3, b * (1 - hurt * .6), b * (1 - hurt * .5), 1)
        # the hand ----------------------------------------------------------------------------
        hq = self.hand.getPythonTag('q')
        hq.setShaderInput('uvr', self.hand_s.uvr(int(t * 14) % self.hand_s.n))
        hq.setShaderInput('tint', tint)
        # it hangs where it always hung: a little left of the middle, tipped outwards
        self.air = clamp(self.air + raw * 1.2, 0, .4) if not p.grounded else 0.0
        self.bob_t = self.bob_t + raw * (15 if p.sprinting else 10) if moving > .5 and p.grounded else self.bob_t * (1 - min(1, raw * 5))
        HX, HY, HZ = -.4, -.9, 1.1
        gx, gy, gz, gr = HX, HY, HZ, -10
        if self.aiming():
            gz = .4                                           # drawn right back, as if it held the string
        sp = 5
        if p.guard or p.parry_anim > 0:
            q = eout(p.guard_t / .12)
            gx, gy, gz, gr, sp = HX + .10 * q, HY + .16 * q, HZ - .16 * q, -10 - 2 * q, 16
            if p.parry_anim > 0:
                gz -= .3 * math.sin(p.parry_anim / .34 * math.pi)
                hq.setShaderInput('flash', Vec4(1, .95, .8, clamp(p.parry_anim * 3)))
            else:
                hq.setShaderInput('flash', Vec4(0, 0, 0, 0))
        else:
            hq.setShaderInput('flash', Vec4(0, 0, 0, 0))
        if p.drink_t > 0:
            q = math.sin(clamp((.95 - p.drink_t) / .95) * math.pi)
            gx, gy, sp = gx + .2 * q, gy + .34 * q, 14
        lx, ly, lr = self._conduct(p, raw)
        gx, gy, gr = gx + lx, gy + ly, gr + lr
        if p.act and self.wname != 'doomstring':
            sp = max(sp, 13)
        hx, hy, hz = self.hd
        m, mz = clamp(raw * max(4, sp if sp > 5 else 4)), clamp(raw * sp)
        hx += (gx + self.sw.x * .3 + math.sin(t * 1.5) * .02 - hx) * m
        hy += (gy + self.sw.y * .3 - self.air + math.cos(t * 2.5) * .02 - hy) * m
        hz += (gz - hz) * mz
        if moving > .5 and p.grounded:
            hx += math.cos(self.bob_t) * .01 * raw * 60
            hy += math.sin(self.bob_t * 2) * .02 * raw * 60
        self.hd = [hx, hy, hz]
        self.hand.setPos(hx, hy, hz)
        self.hand.setHpr(10, -20, gr - self.sw.x * 30)
        # the eye narrows with the string, and what it holds comes nearer with it
        fv = self.fov + ((75 if self.aiming() else 90) - self.fov) * min(1, raw * 5)
        if abs(fv - self.fov) > .001:
            self.fov = fv
            g.r.vm_lens.setFov(fv)
        if p.drink_t > 0:
            self.flask.show()
            self.flask.setPos(self.hand.getPos() + Vec3(.05, .72, -.02))
            self.flask.setR(-60 * clamp((.95 - p.drink_t) / .5))
        else:
            self.flask.hide()
        # the weapon --------------------------------------------------------------------------
        hidden = p.lowered or p.drink_t > .1 or (g.mode != 'play' and g.mode != 'menu')
        self.hide_k = clamp(self.hide_k + raw * (4 if hidden else -4))
        wq = self.weap.getPythonTag('q')
        lit = 2.6 if self.wname == 'doomstring' else 1.0          # dark wood on a dark hill: it needs its own light
        wq.setShaderInput('tint', Vec4(tint.x * lit, tint.y * lit, tint.z * lit, 1))
        dis = max(self.hide_k, clamp(p.swap_t / .3))
        wq.setShaderInput('dissolve', dis)
        if self.wname == 'doomstring':
            sh, i = self._bow(p, raw, moving)
            if sh is not self.sheet:
                self.sheet = sh
                wq.setTexture(sh.tex, 10)
            wq.setShaderInput('uvr', sh.uvr(i))
        else:
            tgt, sp = dict(REST), 11
            if p.act is not self.was:
                self.was, self.frm = p.act, dict(self.cur)
            if p.act:
                tgt, sp = self._act(p.act), 60
            elif p.guard:
                tgt, sp = dict(GUARD), 18
                if p.parry_anim > 0:
                    tgt['z'] += .22 * math.sin(p.parry_anim / .34 * math.pi)
                    tgt['r'] += 16
            elif p.charging and p.hold_t > .12:
                tgt = pmix(REST, PATHS[p.wdef['heavy']['path']][0], clamp(p.hold_t * 1.6))
                j = .006 * clamp(p.hold_t - .5)
                tgt['x'] += random.uniform(-j, j) * 3
            elif p.sprinting and moving > 6:
                tgt, sp = dict(RUN), 7
                st = p.bob                                    # a slow figure of eight, one loop to two strides
                tgt['x'] += math.sin(st) * .045
                tgt['y'] += math.sin(st * 2) * .028
                tgt['r'] += math.sin(st) * 5
                tgt['p'] += math.sin(st * 2 + .6) * 3
            else:                                             # it is never quite still
                tgt['r'] += math.sin(t * 1.1) * 1.6
                tgt['p'] += math.sin(t * .8 + 1) * 1.8
            if self.wname == 'straightedge':
                self._count(p, wq, t)
            if self.wname == 'corona':
                tgt = dict(tgt, y=tgt['y'] + .38)
                if p.ring_out or p.halo_t > 0:
                    self.weap.hide()
                else:
                    self.weap.show()
            dark = p.act and p.act.get('dark')
            wq.setShaderInput('flash', Vec4(.45, .03, .1, .55) if dark else Vec4(1, .8, .4, .12 * p.minutes / 1.4) if p.minutes else Vec4(0, 0, 0, 0))
        drop = self.hide_k * .5 + clamp(p.swap_t / .34) * .5
        c = self.cur
        if self.wname == 'doomstring':
            x, y, lean, roll = self.bw
            z = 1.2
            if p.act:                                         # a shove with the wood of it
                a = p.act
                j = math.sin(clamp(a['t'] / (a['wind'] + a['act'] + a['rec'])) ** .7 * math.pi)
                y, z, lean = y + .22 * j, z + .5 * j, lean + 12 * j
            self.weap.setPos(x, y - drop, z)
            self.weap.setHpr(0, -lean, roll)
        else:
            c = self._float(p, tgt, sp, raw)
            run = p.sprinting and moving > 6
            q = .35 if run else 1.0
            self.weap.setPos(c['x'] + bx * 1.3 * q + self.sw.x * 1.4, c['y'] + by * 1.2 * q + fl * 2.2 - drop + self.sw.y * 1.3, c['z'])
            self.weap.setHpr(c['h'] - self.sw.x * 30, -c['p'] + self.sw.y * 24, c['r'] + self.sw.x * 34)
        self._hold(p, raw, moving, fl)
        self._trail(p, raw)
        # the lantern -------------------------------------------------------------------------
        self.lan_k = clamp(self.lan_k + raw * (3 if p.lantern and not p.dead else -4))
        if self.lan_k > 0:
            self.lan.show()
            acc = -self.sw.x * 240 + math.cos(p.bob) * 26 * k
            self.lan_v += (-self.lan_a * 34 - self.lan_v * 2.2 + acc) * min(raw, .03)
            self.lan_a = clamp(self.lan_a + self.lan_v * min(raw, .03) * 8, -40, 40)
            self.lan.setPos(-.98 + self.sw.x, .62 - .7 * (1 - ease(self.lan_k)) + fl * 2 + by, 1.25)
            self.lan.setR(self.lan_a)
            self.lan.getPythonTag('q').setShaderInput('uvr', self.lan_s.uvr(int(t * 10) % self.lan_s.n))
        else:
            self.lan.hide()
        # sparks ------------------------------------------------------------------------------
        for mo in self.motes:
            mo[2] -= raw
            mo[0] += mo[1] * raw
        self.motes = [m_ for m_ in self.motes if m_[2] > 0]
        self._draw_motes()

    def _count(self, p, wq, t):
        """The marks along the blade: a light climbing them, or as many as the blow has been held for."""
        a = p.act
        if a and a.get('own') and p.charging and a['kind'] == 'heavy' and a['t'] < a['wind']:
            hot = p.hold_t > FULL - .12
        else:
            hot = p.honed > 0 or p.edge > 0 or p.minutes or (a and a['t'] > a['wind'] * .8 and (a.get('kind') != 'light' or a.get('path') == 'thrust'))
        if hot:
            sh, i = self.blade['hot'], int(t * 16) % self.blade['hot'].n
        elif p.charging and p.hold_t > .12:
            sh = self.blade['charge']
            i = min(sh.n - 1, int((p.hold_t - .1) * 26))
        else:
            sh = self.blade['idle']
            i = int(t * 9) % sh.n
        if sh is not self.sheet:
            self.sheet = sh
            wq.setTexture(sh.tex, 10)
        wq.setShaderInput('uvr', sh.uvr(i))
        if hot and random.random() < .25 or sh is self.blade['charge'] and i >= 16 and random.random() < .4:
            at = self.g.r.vm.getRelativePoint(self.weap, Vec3(.08, random.uniform(.2, 1.2), 0))
            self.motes.append([at, Vec3(random.uniform(-.1, .2), random.uniform(.2, .5), 0), random.uniform(.2, .5)])

    def _hold(self, p, raw, moving, fl):
        """No hand is on it.  It hangs from the mark by a thread of embers, and now and then turns over."""
        quiet = not (p.act or p.guard or p.charging or p.sprinting or moving > .5 or p.g.combat_t > 0 or p.lowered)
        self.still = self.still + raw if quiet else 0.0
        if self.still > 11:
            self.still = 0.0
            self.twirl = 1.0
        if p.act or p.guard:
            self.twirl = 0.0
        if self.twirl > 0:
            self.twirl = max(0, self.twirl - raw / .62)
            self.weap.setR(self.weap.getR() - 360 * ease(self.twirl))
        self._bond(p, raw)

    def _float(self, p, tgt, sp, raw):
        """Nothing is holding it, so it never simply stops: it arrives a little late, goes a little past,
        and comes back.  In a blow it goes exactly where it is sent."""
        c, v = self.cur, self.vel
        if p.act:
            n = pmix(c, tgt, min(1, raw * sp))
            for k in c:
                v[k] = clamp((n[k] - c[k]) / max(raw, .004), -9 if k in 'xyz' else -400, 9 if k in 'xyz' else 400) * .35
            self.cur = n
            return n
        w = {18: 17.0, 7: 7.5}.get(sp, 9.5) * MASS.get(self.wname, 1.0)
        z = .82 if p.guard else .58
        n = max(1, math.ceil(raw / .012))
        d = raw / n
        for _ in range(n):
            for k in c:
                v[k] += ((tgt[k] - c[k]) * w * w - v[k] * 2 * z * w) * d
                c[k] += v[k] * d
        return c

    def _conduct(self, p, raw):
        """The hand does with an inch what the weapon does with a yard, and does it first."""
        x = y = r = 0.0
        a = p.act
        if self.wname == 'doomstring':
            pass
        elif a:
            P, t = PATHS[a['path']], a['t'] + .05                 # (a moment ahead of the blow)
            if t < a['wind']:
                q, A, B = eout(t / a['wind']), REST, P[0]
            elif t < a['wind'] + a['act']:
                q, A, B = (t - a['wind']) / a['act'], P[0], P[2]
            else:
                q, A, B = ease(((t - a['wind'] - a['act']) / a['rec'] - .2) / .8), P[2], REST
            f = lambda k: A[k] + (B[k] - A[k]) * clamp(q) - REST[k]   # noqa: E731
            x, y, r = f('x') * .17, f('y') * .22, clamp(f('r') * .22, -22, 22)
            if a['path'] in ('over', 'thrust', 'hook'):
                y += .10 * math.sin(clamp(t / (a['wind'] + a['act'])) * math.pi)
        elif p.charging and p.hold_t > .12:                       # it takes some holding back
            q = clamp(p.hold_t * 1.4)
            x, y, r = -.03 * q + random.uniform(-1, 1) * .006 * q, .10 * q + random.uniform(-1, 1) * .006 * q, -9 * q
        elif p.sprinting:
            x, y, r = math.sin(p.bob) * .02, .05 + math.sin(p.bob * 2) * .014, 6 + math.sin(p.bob) * 3
        else:                                                     # fingers over a string nobody else can see
            x, y, r = math.sin(self.t * .9) * .008, math.sin(self.t * 1.3 + 1) * .010, math.sin(self.t * .8) * 2.2
        k = min(1, raw * (22 if a else 7))
        self.lead = [q + (n - q) * k for q, n in zip(self.lead, (x, y, r))]
        return self.lead

    def _bond(self, p, raw):
        """Two threads of light out of the mark.  They cross and cross again on the way over, wind round the
        handle, and lag behind when it moves."""
        if self.bond:
            self.bond.removeNode()
            self.bond = None
        vm = self.g.r.vm
        on = self.wname != 'doomstring' and self.hide_k < .5 and p.hp > 0 and not (self.wname == 'corona' and (p.ring_out or p.halo_t > 0))
        self.grip = clamp(self.grip + raw * (3.2 if on and p.swap_t <= .12 else -7))
        a, b = vm.getRelativePoint(self.hand, PALM), self.weap.getPos()
        want = (a + b) * .5 + Vec3(0, .10, 0)
        if (self.mid - want).length() > 1.4 or self.grip <= 0:
            self.mid, self.midv = Vec3(want), Vec3(0, 0, 0)
        d = min(raw, .03)
        self.midv += ((want - self.mid) * 120 - self.midv * 11) * d
        self.mid += self.midv * d
        if self.grip <= 0:
            return
        busy = bool(p.act or p.charging or p.guard or p.honed > 0)
        t, reach = self.t, ease(self.grip)
        Q, C = [], []
        hot, warm, low = (1, .86, .58, 1), (.95, .50, .18, 1), (.55, .15, .10, 1)

        def bit(u, v, w, col):                                    # one short stroke
            dx, dy = v.x - u.x, v.y - u.y
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * w, dx / L * w
            Q.extend(((u.x + nx, u.y + ny, u.z), (u.x - nx, u.y - ny, u.z), (v.x - nx, v.y - ny, v.z), (v.x + nx, v.y + ny, v.z)))
            C.extend((col,) * 4)
        # across
        m2 = self.mid * 2 - (a + b) * .5
        N = 34
        amp = (.030 if busy else .042) * (1 + .25 * math.sin(t * 1.7))
        flow = t * (2.6 if busy else .8)
        dirn = b - a
        L = math.hypot(dirn.x, dirn.y) or 1
        px, py = -dirn.y / L, dirn.x / L
        for s_ in (0, 1):
            last = None
            for i in range(int(N * reach) + 1):
                u = i / N
                w_ = math.sin(u * math.pi)
                q = a * ((1 - u) ** 2) + m2 * (2 * u * (1 - u)) + b * (u * u)
                off = math.sin(u * 11 - t * (9 if busy else 3.2) + s_ * math.pi) * amp * w_ ** .7
                q = Vec3(q.x + px * off, q.y + py * off, q.z)
                if last is not None:
                    beat = (u * 3.2 - flow + s_ * .31) % 1            # light goes along it in pulses, from the hand
                    if beat < .22:
                        bit(last, q, .0072 if busy else .0060, hot)
                    elif beat < .5:
                        bit(last, q, .0046, warm)
                    elif (i + s_) % 2 or busy:
                        bit(last, q, .0030, low)
                last = q
        # round the handle
        if reach >= 1:
            r0 = .115 if self.wname != 'corona' else .27
            M = self.weap.getMat(vm)
            for s_ in (0, 1):
                last = None
                for i in range(15):
                    u = i / 14
                    an = u * math.tau * 1.25 + t * (7 if busy else 2.2) + s_ * math.pi
                    h_ = (-.10 + .22 * u) if self.wname != 'corona' else 0.0
                    loc = Vec3(math.cos(an) * r0, h_ if self.wname != 'corona' else math.sin(an) * r0, 0)
                    q = Vec3(M.xformPoint(loc))
                    front = self.wname == 'corona' or math.sin(an) > -.1      # the far side is behind it
                    if last is not None and front:
                        bit(last, q, .0066 if u > .7 or busy else .0046, hot if (u + t * .9) % 1 < .3 else warm)
                    last = q
        # the mark itself: its ring lights and turns
        M = self.hand.getMat(vm)
        for i in range(12):
            a0 = i / 12 * math.tau + t * (1.6 if busy else .45)
            P = [M.xformPoint(PALM + Vec3(math.cos(x) * .125, math.sin(x) * .040, 0)) for x in (a0, a0 + .30)]
            if i % 3 != 2:
                bit(P[0], P[1], .0050, hot if busy or (i + int(t * 6)) % 6 == 0 else warm)
        if random.random() < raw * (26 if busy else 7):               # and gives off a little
            self.motes.append([a + Vec3(random.uniform(-.09, .09), 0, 0), Vec3(random.uniform(-.05, .05), random.uniform(.12, .34), 0), random.uniform(.3, .8)])
        if p.sprinting and random.random() < raw * 22:                 # sparks blown back past you
            self.motes.append([Vec3(b.x, b.y, b.z) + Vec3(random.uniform(-.05, .05), random.uniform(-.05, .1), 0), Vec3(random.uniform(.1, .5), random.uniform(-.3, .1), -.9), random.uniform(.2, .5)])
        n = len(Q)
        if not n:
            return
        k = np.arange(0, n, 4)[:, None, None]
        node = build_geom(np.array(Q, np.float32), np.full((n, 2), .5, np.float32), np.array(C, np.float32), np.zeros((n, 3), np.float32),
                          (k + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3), 'bond')
        nn = self.bond = self.root.attachNewNode(node)
        nn.setShader(self.g.r.sh_sky, 20)
        nn.setTexture(self.g.white_tex, 20)
        nn.setShaderInput('uvr', Vec4(0, 0, 1, 1))
        nn.setDepthTest(False)
        nn.setDepthWrite(False)
        nn.setBin('fixed', 11)
        nn.setTwoSided(True)

    def _act(self, a):
        P = PATHS[a['path']]
        t = a['t']
        if t < a['wind']:
            return pmix(self.frm, P[0], eout(t / a['wind']))
        t -= a['wind']
        if t < a['act']:
            k = t / a['act']
            return pmix(P[0], P[1], k * 2) if k < .5 else pmix(P[1], P[2], k * 2 - 1)
        k = (t - a['act']) / a['rec']
        return pmix(P[2], REST, ease((k - .3) / .7))

    def _trail(self, p, raw):
        """The pale crescent the blade leaves in the air."""
        a = p.act
        if a and self.wname != 'doomstring' and a['wind'] * .9 < a['t'] < a['wind'] + a['act'] + .05 and a['path'] != 'throw':
            reach = {'trimmer': .78, 'straightedge': 1.38, 'clapper': 1.25, 'crook': 1.25}.get(self.wname, 1.38)
            tip = self.g.r.vm.getRelativePoint(self.weap, Vec3(0, reach, 0))
            mid = self.g.r.vm.getRelativePoint(self.weap, Vec3(0, reach * .5, 0))
            if tip.z > .55:
                self.trail.append((tip, mid, a.get('dark')))
            self.trail = self.trail[-7:]
            if self.wname == 'straightedge' and tip.z > .55:
                self.rule.append([tip, mid, .34])
                if random.random() < .5:
                    self.motes.append([Vec3(tip), Vec3(random.uniform(-.4, .4), random.uniform(-.1, .5), 0), random.uniform(.2, .5)])
        elif self.trail:
            self.trail = self.trail[2:]
        self._ruled(raw)
        if self.smear:
            self.smear.removeNode()
            self.smear = None
        if len(self.trail) > 1:
            v, c = [], []
            dk = self.trail[-1][2]
            pts = list(zip([q[0] for q in curve([q[0] for q in self.trail])], [q[0] for q in curve([q[1] for q in self.trail])]))
            n = len(pts)
            for i, (a_, b_) in enumerate(pts):
                e = i / (n - 1)
                lo = a_ + (b_ - a_) * (.05 + (.75 if self.wname == 'straightedge' else .5) * e * e)
                v += [tuple(a_), tuple(lo)]
                col = (.5, .05, .14, 1) if dk else (1, .42 + .5 * e, .12 + .7 * e * e, 1) if self.wname == 'straightedge' else (.55 + .45 * e, .53 + .45 * e, .5 + .42 * e, 1)
                c += [col, col]
            tri = []
            for i in range(n - 1):
                q = i * 2
                tri += [(q, q + 1, q + 2), (q + 1, q + 3, q + 2)]
            nn = self.root.attachNewNode(build_geom(np.array(v, np.float32), np.zeros((len(v), 2), np.float32), np.array(c, np.float32), np.zeros((len(v), 3), np.float32), tri))
            nn.setShader(self.g.r.sh_sky, 20)
            nn.setTexture(self.g.white_tex, 20)
            nn.setShaderInput('uvr', Vec4(0, 0, 1, 1))
            nn.setDepthTest(False)
            nn.setBin('fixed', 9)
            nn.setTwoSided(True)
            self.smear = nn

    def _ruled(self, raw):
        """It cannot help it: every cut leaves a ruled line in the air, with the marks on it."""
        if getattr(self, 'ruled', None):
            self.ruled.removeNode()
            self.ruled = None
        for q in self.rule:
            q[2] -= raw
        self.rule = [q for q in self.rule if q[2] > 0][-26:]
        if len(self.rule) < 2:
            return
        v, c, tri = [], [], []
        T = curve([q[0] for q in self.rule], 6)
        M = [q[0] for q in curve([q[1] for q in self.rule], 6)]
        L = [q[2] for q in self.rule]
        line = [(a, m, L[int(u)]) for (a, u), m in zip(T, M)]
        for i, (a, m, life) in enumerate(line):
            e = clamp(life / .34)
            d = m - a
            col = (1, .35 + .5 * e, .08 + .5 * e * e, 1)
            v += [tuple(a), tuple(a + d * (.006 + .02 * e))]
            c += [col, col]
            if i:
                q = i * 2
                tri += [(q - 2, q - 1, q), (q - 1, q + 1, q)]
        n = len(v)
        for i in range(3, len(line), 3):                      # the marks
            a, m, life = line[i]
            if life > .06:
                d, s = m - a, line[i - 1][0] - a
                s = s * (.012 / max(.001, s.length()))
                L = .30 if i % 15 == 0 else .15
                v += [tuple(a), tuple(a + s), tuple(a + d * L), tuple(a + d * L + s)]
                c += [(1, .75, .4, 1)] * 4
                tri += [(n, n + 1, n + 2), (n + 1, n + 3, n + 2)]
                n += 4
        nn = self.root.attachNewNode(build_geom(np.array(v, np.float32), np.zeros((len(v), 2), np.float32), np.array(c, np.float32), np.zeros((len(v), 3), np.float32), tri))
        nn.setShader(self.g.r.sh_sky, 20)
        nn.setTexture(self.g.white_tex, 20)
        nn.setShaderInput('uvr', Vec4(0, 0, 1, 1))
        nn.setDepthTest(False)
        nn.setBin('fixed', 9)
        nn.setTwoSided(True)
        self.ruled = nn

    def _draw_motes(self):
        if not hasattr(self, 'mnodes'):
            self.mnodes = []
            for _ in range(24):
                q = unit_quad().copyTo(self.root)
                q.setShader(self.g.r.sh_sky, 20)
                q.setTexture(self.g.white_tex, 20)
                q.setShaderInput('uvr', Vec4(0, 0, 1, 1))
                q.setDepthTest(False)
                q.setBin('fixed', 12)
                q.setTwoSided(True)
                q.hide()
                self.mnodes.append(q)
        for i, q in enumerate(self.mnodes):
            if i < len(self.motes):
                m = self.motes[i]
                q.show()
                q.setPos(m[0])
                q.setScale(.014)
                q.setColorScale(1, .7 if m[2] > .3 else .35, .3 if m[2] > .3 else .1, 1)
            else:
                q.hide()
