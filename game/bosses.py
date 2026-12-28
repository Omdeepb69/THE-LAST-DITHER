"""
bosses.py  -  The Sixteen, what became of them, and the two who were never on the list.

Each fight is built round one idea of its own:
  Doorward        the first to go dark; halfway through, he does it again
  Even Magistrate one sentence, two bodies: they must be worn down equally
  Three           a Dither like you, who is right
  Redactor        crosses things out: the floor, then your own interface
  Long Shadow     the man is gone, only his shadow is left to tell you where he stands
  Lampless Dam    (optional) every stray in Halftone is hers
  Apogee          a machine that knows how long an eclipse lasts
  Namue           she will not hurt you if she can remember who you are
  Cartographer    he can draw anything he has seen
"""
import math
import random

from panda3d.core import Vec3, Vec4

from .foes import KINDS, PPU, A, Duelist, Foe, make
from .fx import ASH, BONEC, ICHOR, INKC, LIGHTC, SPARK, Bar, Blast, Mark, Pop, Ring, Shot
from .gfx import MeshBatch, Sprite, texture, unit_quad

BOSS = {
    'doorward': dict(name='Basaru, the Doorward', title='Fifteenth of the Sixteen  -  the first to go dark', hp=760, post=170, speed=2.7, grain=420, voice='stone', radius=1.0, height=4.2, scale=1.05, tint=1.0, music='boss_door', attacks=[
        A(1, 1.0, .16, .9, 34, 4.6, 80, lunge=2.2, fn='bell', post=22), A(2, .72, .18, .8, 26, 4.8, 150, lunge=1.4, w=1.3), A(3, .62, .13, .7, 27, 5.2, 40, lunge=4.0, near=3.0),
        A(2, .55, .16, .45, 22, 4.8, 150, lunge=1.2, then=0, w=.9), A(1, 1.25, .16, 1.0, 40, 4.6, 80, 'dark', lunge=7.0, near=5, far=13, fn='bell', post=26)]),
    'mag_lit': dict(name='The Even Magistrate', title='Eighth of the Sixteen  -  exactly half', hp=520, post=130, speed=3.0, grain=0, voice='stone', radius=.8, height=3.6, tint=1.0, music='boss_even', attacks=[
        A(1, .8, .14, .8, 29, 4.3, 70, lunge=2.0), A(2, .6, .16, .6, 22, 4.4, 150, lunge=1.6, then=2, w=1.3), A(3, .5, .12, .6, 24, 5.0, 36, lunge=3.6, near=2.5)]),
    'mag_dark': dict(name='The Even Magistrate', title='', hp=520, post=130, speed=3.0, grain=560, voice='wet', radius=.8, height=3.6, tint=2.0, music='boss_even', attacks=[
        A(1, .95, .14, .8, 32, 4.3, 70, 'dark', lunge=3.4), A(2, .8, .16, .7, 25, 4.6, 170, 'dark', lunge=1.6, w=1.2), A(1, 1.0, .1, .9, 22, 20, 360, 'dark', near=5, cd=5, fn='verdict', anim='cast')]),
    'three': dict(name='Three', title='Third of the Sixteen  -  still walking', hp=600, post=105, speed=5.2, grain=600, voice='human', radius=.5, height=2.2, tint=1.5, music='boss_three', flasks=2, dodge=.36, attacks=[
        A(1, .34, .11, .28, 22, 3.4, 110, lunge=2.4, then=1, w=1.4), A(2, .42, .12, .4, 27, 3.4, 60, lunge=2.2, then=2), A(3, .3, .1, .45, 23, 4.4, 32, lunge=4.6, near=2.4), A(3, .66, .1, .7, 34, 4.8, 32, 'dark', lunge=8.5, near=4.5, far=11),
        A(3, .5, .1, .5, 20, 24, 360, near=6, cd=2.2, shot='arrow', anim='wind3', w=1.6), A(2, .3, .11, .3, 18, 3.4, 130, lunge=1.8, then=0)]),
    'redactor': dict(name='The Redactor', title='Eleventh of the Sixteen  -  there was no eleventh', hp=820, post=190, speed=2.8, grain=760, voice='paper', radius=1.5, height=4.0, scale=1.0, tint=1.1, music='boss_redact', attacks=[
        A(1, .9, .16, .7, 30, 5.0, 90, lunge=1.8), A(2, .7, .18, .7, 26, 5.4, 170, lunge=1.2), A(0, .8, .1, 1.0, 26, 40, 360, 'dark', cd=3.4, fn='strike', w=2.4, anim='cast'), A(0, 1.0, .1, 1.3, 24, 40, 360, 'dark', cd=9, fn='page', w=2, anim='cast'),
        A(3, .6, .12, .6, 24, 5.4, 40, lunge=5.0, near=4, far=10)]),
    'shadow': dict(name='The Long Shadow', title='Fourth of the Sixteen  -  asked for a little more', hp=620, post=120, speed=3.6, grain=820, voice='none', radius=.6, height=2.4, tint=1.0, music='boss_shadow', sheet='shadow_man', attacks=[
        A(1, .85, .14, .7, 30, 3.4, 90, lunge=2.0), A(2, .66, .15, .6, 24, 3.5, 150, lunge=1.4, w=1.2), A(3, .6, .12, .6, 26, 4.0, 40, lunge=4.4, near=2.6), A(1, 1.0, .12, .9, 28, 22, 360, 'dark', near=3, cd=4.5, fn='reach', anim='cast', w=1.6)]),
    'dam': dict(name='The Lampless Dam', title='Mother of strays', hp=520, post=120, speed=7.6, grain=520, voice='hound', radius=1.1, height=2.6, scale=2.1, tint=1.5, music='boss_even', sheet='hound', attacks=[
        A(1, .5, .22, .6, 28, 3.0, 80, lunge=8.0, near=2.5, far=11, w=1.4), A(1, .4, .16, .45, 20, 3.0, 110, lunge=1.6, then=0), A(1, .75, .22, .8, 34, 3.2, 90, 'dark', lunge=10.0, near=5, far=13), A(1, .9, .1, .8, 0, 30, 360, cd=16, fn='howl', near=4, w=.8)]),
    'apogee': dict(name='Apogee', title='The machine that counts the minutes', hp=900, post=150, speed=0, grain=980, voice='tick', radius=2.0, height=5.0, scale=1.15, tint=1.0, music='boss_apogee', attacks=[]),
    'namue': dict(name='Namue', title='The One before you', hp=900, post=200, speed=3.1, grain=1200, voice='wet', radius=1.0, height=4.6, scale=1.05, tint=2.6, music='boss_namue', attacks=[
        A(1, 1.0, .16, .9, 32, 4.8, 90, lunge=2.6, w=1.0), A(2, .75, .18, .7, 26, 5.2, 170, 'dark', lunge=1.6, w=1.2), A(3, .62, .13, .7, 28, 5.6, 40, lunge=5.0, near=3.5, far=9), A(1, 1.1, .1, 1.0, 24, 40, 360, 'dark', cd=8, near=4, fn='hands', anim='cast', w=1.3),
        A(1, .9, .1, .9, 22, 40, 360, 'dark', cd=11, fn='wail', anim='cast', w=1.0)]),
    'cartographer': dict(name='The Cartographer', title='Second of the Sixteen  -  he drew the order', hp=980, post=170, speed=4.2, grain=0, voice='human', radius=.7, height=3.4, tint=2.2, music='boss_carto', sheet='cartographer_fight', attacks=[
        A(1, .7, .14, .6, 32, 4.6, 80, lunge=2.8, then=1), A(2, .5, .15, .5, 25, 4.8, 160, lunge=2.0, w=1.3), A(3, .42, .11, .5, 27, 5.4, 34, lunge=5.0, near=3, far=9), A(3, .8, .11, .7, 38, 5.6, 34, 'dark', lunge=10, near=6, far=14),
        A(0, .7, .1, .7, 24, 40, 360, 'dark', cd=6, fn='line', anim='cast', w=1.4), A(0, 1.0, .1, 1.0, 0, 40, 360, cd=15, fn='recall', anim='cast', w=2.0)]),
}


# Tuned one by one with tools/balance.py, on top of the area's tier: (light, weight of its blows, stance).
TUNE = {'doorward': (1.9, .77, 1.45), 'mag_lit': (1.45, .8, 1.1), 'mag_dark': (1.45, .8, 1.1), 'dam': (1.9, .8, 1.2), 'three': (1.75, .72, 1.2), 'redactor': (1.8, .75, 1.15),
        'shadow': (2.2, .76, 1.3), 'namue': (1.6, .68, 1.15), 'apogee': (.80, .47, .85), 'cartographer': (1.48, .72, 1.15)}


class Boss(Foe):
    boss = True

    def __init__(self, g, kind, x, z, arena, y=None, yaw=180, flag=None):
        KINDS['boss_' + kind] = dict(BOSS[kind], sheet=BOSS[kind].get('sheet', kind))
        self.bkind = kind
        super().__init__(g, 'boss_' + kind, x, z, y=y, yaw=yaw)
        self.kind = kind
        k = TUNE.get(kind, (1, 1, 1))
        self.max_hp *= k[0] * 1.3                 # (a blade in quick hands does a third more than it used to)
        self.hp = self.max_hp
        self.power *= k[1]
        self.max_post *= k[2]
        self.flag = flag or 'boss_' + kind
        self.arena = arena                       # (x, z, radius)
        self.phase = 1
        self.awake = False
        self.state = 'wait'
        self.title = BOSS[kind]['title']
        self.shown_hp = 0
        self.elite = True
        self.grain = BOSS[kind]['grain']
        self.partner = None

    def s_wait(self, dt, d):
        self.sp.play('kneel')

    def s_rise(self, dt, d):
        """On their feet, and not fighting yet: somebody is still talking."""
        if self.sp.anim != 'cast' or self.sp.done:
            self.sp.play('idle')

    def unaware(self):
        return False

    def hit(self, dmg, post, at, dirv, src='melee', heavy=False):
        if not self.awake:                       # no arrows through the doorway
            self.g.snd.play_at('block', self.centre(), .5, .7, 40)
            return False
        return super().hit(dmg, post, at, dirv, src, heavy)

    def begin_fight(self):
        self.awake = True
        self.state = 'chase'
        self.t = 0
        self.think = 1.2

    def choose(self, d):
        o = []
        for i, a in enumerate(self.d['attacks']):
            if i in self.cd or d < a['near'] or d > a['far'] or a['w'] <= 0:
                continue
            w = a['w'] * (.35 if i == getattr(self, 'last', -1) else 1)
            o.append((i, w))
        if not o:
            return None
        self.last = random.choices([q[0] for q in o], [q[1] for q in o])[0]
        return self.last

    def s_chase(self, dt, d):
        g = self.g
        if g.p.dead:
            self.sp.play('idle')
            return
        g.want_nav = True
        self.face(dt)
        self.think -= dt
        if self.think <= 0:
            self.think = .1
            a = self.choose(d)
            if a is not None:
                self.begin(a)
                return
        hold = self.radius + 2.0
        dx, dz = self.toward(d)
        if d > hold:
            self.walk(dx, dz, self.d['speed'] * (1.35 if d > 10 else 1))
        else:
            self.walk(-dz * self.strafe * .6, dx * self.strafe * .6, self.d['speed'] * .5)
        self.sp.play('walk')

    def add_post(self, n):
        super().add_post(n)

    def update(self, dt):
        r = super().update(dt)
        if self.alive and self.awake:
            k = self.hp / self.max_hp
            for i, th in enumerate(getattr(self, 'phases', ())):
                if self.phase == i + 1 and k < th and self.broken <= 0:
                    self.phase = i + 2
                    self.on_phase(self.phase)
            ax, az, ar = self.arena
            q = math.hypot(self.x - ax, self.z - az)
            if q > ar - 1:
                self.x, self.z = ax + (self.x - ax) / q * (ar - 1), az + (self.z - az) / q * (ar - 1)
        return r

    def on_phase(self, n):
        pass

    def on_foe_dead_extra(self):
        pass

    def ring_pos(self, k=2.4):
        a = math.radians(self.yaw)
        return self.x + math.sin(a) * k, self.z + math.cos(a) * k


class Doorward(Boss):
    phases = (.52,)

    def f_bell(self, a):
        g = self.g
        x, z = self.ring_pos(3.0)
        g.shake(.7)
        g.snd.play_at('toll', self.centre(), 1.0, .8, 80)
        g.parts.burst((x, self.y + .2, z), 26, BONEC, 6, 7, .18, .8, 12)
        g.add_fx(Ring(g, x, self.y, z, 9.5, 15, 20 * self.power, 'dark'))
        if self.phase == 2:                               # the bell is the only thing that shows him
            g.r.flash_light((self.x, self.y + 3, self.z), 16, (1.7, .95, .45), 1.0)
            g.after(.55, lambda: self.alive and g.add_fx(Ring(g, x, self.y, z, 9.5, 15, 20 * self.power, 'dark')))

    def on_phase(self, n):
        g = self.g
        self.stagger(1.6)
        self.sp.play('kneel', True)
        g.snd.play('snuff', 1.0)
        g.ui.say_line('Basaru', "I went first. So they would see it didn't hurt.")
        g.area.lights_out(True)
        self.d['attacks'][0]['wind'] = .86
        self.d['speed'] = 3.4
        self.sp.tint(.55, .55, .6)

    def show(self, dt):
        super().show(dt)
        if self.phase == 2 and random.random() < dt * 9:
            self.g.parts.emit((self.x + random.uniform(-.3, .3), self.y + 4.0, self.z), (0, 1.3, 0), (.25, .22, .2), .14, 1.1, -.5)

    def die(self, dirv=(0, 0)):
        self.g.area.lights_out(False)
        super().die(dirv)


class Magistrate(Boss):
    """Two bodies, one sentence.  Whoever is ahead lends to whoever is behind."""

    def link(self, other):
        self.partner = other
        other.partner = self

    def s_chase(self, dt, d):
        o = self.partner
        if o and o.alive and o.state == 'attack' and d < 12 and random.random() > .012:   # they take turns, mostly
            self.face(dt)
            dx, dz = (self.g.p.x - self.x) / max(d, .1), (self.g.p.z - self.z) / max(d, .1)
            q = -.5 if d < 7 else .3
            self.walk(-dz * self.strafe + dx * q, dx * self.strafe + dz * q, self.d['speed'] * .7)
            self.sp.play('walk', speed=.7)
            return
        super().s_chase(dt, d)

    def update(self, dt):
        o = self.partner
        if self.awake and self.alive and o:
            if o.alive and self.kind == 'mag_lit':
                gap = self.hp - o.hp
                self.g.balance = gap / self.max_hp
                if abs(gap) > self.max_hp * .2:
                    rich, poor = (self, o) if gap > 0 else (o, self)
                    poor.hp = min(rich.hp, poor.hp + self.max_hp * .055 * dt)
                    if random.random() < dt * 26:
                        a, b = rich.centre(), poor.centre()
                        v = (b - a) * 1.1
                        self.g.parts.emit(a, v, (1, .97, .9) if rich is self else (.4, .04, .12), .12, .9, 0, 0, 1)
                    if not getattr(self, 'warned', False):
                        self.warned = True
                        self.g.ui.say_line('The Magistrate', 'UNEVEN. The one shall lend to the other.')
            elif not o.alive and o.dying is not None:
                self.alone = getattr(self, 'alone', 9.0) - dt
                if self.hp > self.max_hp * .12 and self.alone <= 0:
                    self.alone = 9.0
                    self.hp *= .5
                    self.g.snd.play('choir_hit', .9)
                    self.g.ui.say_line('The Magistrate', 'HALF OF WHAT I HAVE. That is the law.')
                    o.revive(self.hp)
        return super().update(dt)

    def die(self, dirv=(0, 0)):
        o = self.partner
        if o and o.alive:                       # it falls, but the sentence isn't finished
            self.alive = False
            self.hp = 0
            self.dying = 0
            self.solid = False
            self.sp.play('kneel', True)
            self.g.snd.play('broken', .9)
            o.alone = 9.0
            self.g.toast('One has fallen. The other will share what it has.', None)
            if self.g.p.lock is self:
                self.g.p.lock = o
            return
        super().die(dirv)
        if o:
            o.gone = True

    gone = False

    def decay(self, dt):
        o = self.partner
        if o and o.alive and not self.gone:
            self.sp.tick(dt)
            if random.random() < dt * 8:
                self.g.parts.emit(self.centre(), (0, 1.4, 0), (.6, .58, .55), .1, 1, 0)
            return True
        return super().decay(dt)

    def revive(self, hp):
        self.alive, self.dying, self.hp, self.solid = True, None, hp, True
        self.state, self.t, self.broken, self.post = 'chase', 0, 0, 0
        self.sp.set(dissolve=0.0)
        self.sp.squash(1, 1)
        self.g.parts.burst(self.centre(), 26, LIGHTC, 5, 5, .1, .8, 3, 1)

    def f_verdict(self, a):
        g = self.g
        n = 6
        a0 = random.uniform(0, math.tau)
        for k in range(n):
            an = a0 + k / n * math.tau
            g.add_fx(Blast(g, g.p.x + math.cos(an) * 3.4, g.p.z + math.sin(an) * 3.4, 1.7, .9 + k * .13, 24 * self.power, 'dark'))
        g.add_fx(Blast(g, g.p.x, g.p.z, 1.7, 1.9, 26 * self.power, 'dark'))


class Three(Duelist, Boss):
    """She has worked out what happens if you go dark."""
    phases = (.55, .25)

    def __init__(self, g, kind, x, z, arena, **k):
        Boss.__init__(self, g, kind, x, z, arena, **k)
        self.flasks = 2
        self.evade = 0
        self.calm = 0.0

    def update(self, dt):
        self.evade -= dt
        g = self.g
        if self.alive and self.awake and self.phase >= 2 and g.p.lowered and not g.p.act and self.dist() < 14 and g.mode == 'play':
            self.calm += dt
            if self.state == 'attack' and self.atk['t'] < self.atk['wind'] * .6:
                self.atk = None
                self.state = 'chase'
            if self.calm > .9:
                self.sp.play('guard')
                self.vx = self.vz = 0
                self.face(dt)
                self.show(dt)
                if self.calm > 3.2:
                    g.spare_three(self)
                return True
        else:
            self.calm = max(0, self.calm - dt * 2)
        return Boss.update(self, dt)

    def s_chase(self, dt, d):
        if self.flasks > 0 and self.hp < self.max_hp * .5 and d > 5 and not self.cd.get('fl'):
            self.flasks -= 1
            self.cd['fl'] = 14
            self.state = 'drink'
            self.t = 0
            self.sp.play('cast', True)
            self.g.snd.play_at('drink', self.centre(), .9, 1, 40)
            return
        Boss.s_chase(self, dt, d)

    def s_drink(self, dt, d):
        if self.t > 1.15:
            self.hp = min(self.max_hp, self.hp + self.max_hp * .16)
            self.state = 'chase'

    def on_phase(self, n):
        g = self.g
        if n == 2:
            g.ui.say_line('Three', "You don't even know what you're holding up, do you?")
        else:
            g.ui.say_line('Three', 'Put it DOWN, Zero. Just put it down.')
            self.d['speed'] = 5.9

    def shoot(self, a):
        g = self.g
        n = 1 if self.phase == 1 else 3
        for k in range(n):
            def fire(s=self):
                if not s.alive or s.broken > 0:
                    return
                src = Vec3(s.x, s.y + 1.5, s.z)
                aim = g.p.eye() - Vec3(0, .45, 0) + Vec3(g.p.vx, 0, g.p.vz) * .2 - src
                aim.normalize()
                g.add_shot(Shot(g, 'dir:assets/props/orb_lit', src, aim * 24, a['dmg'] * s.power, 'lit', .45, 3, trail=[(1, 1, 1), (.5, .1, .2)], owner=s))
                g.snd.play_at('bow_release', src, .5, 1.15, 50)
            g.after(k * .28, fire)


class Redactor(Boss):
    phases = (.66, .33)

    def f_strike(self, a):
        g = self.g
        p = g.p
        base = math.atan2(p.x - self.x, p.z - self.z)
        n = 2 + self.phase
        for k in range(n):
            ang = -base + (random.uniform(-.25, .25) if k == 0 else random.uniform(-1.4, 1.4))
            g.after(k * .34, lambda ang=ang: self.alive and g.add_fx(Bar(g, g.p.x, g.p.z, ang, 26, 2.1, .72, 26 * self.power, y=self.y)))

    def f_page(self, a):
        """The whole page, line by line.  Stand between the lines."""
        g = self.g
        ax, az, ar = self.arena
        off = random.uniform(0, 2)
        turn = random.random() < .5
        for k in range(-4, 5):
            u = k * 4.2 + off
            x, z = (ax + u, az) if turn else (ax, az + u)
            g.after(abs(k) * .1, lambda x=x, z=z: self.alive and g.add_fx(Bar(g, x, z, 0 if turn else math.pi / 2, ar * 2, 2.0, 1.15, 28 * self.power, y=self.y)))
        if self.phase >= 3:
            for k in range(-4, 5):
                u = k * 4.2 + off
                x, z = (ax, az + u) if turn else (ax + u, az)
                g.after(.95 + abs(k) * .1, lambda x=x, z=z: self.alive and g.add_fx(Bar(g, x, z, math.pi / 2 if turn else 0, ar * 2, 2.0, 1.15, 28 * self.power, y=self.y)))

    def on_phase(self, n):
        g = self.g
        self.stagger(1.2)
        if n == 2:
            g.ui.say_line('The Redactor', 'You have no need of THAT.')
            g.ui.hud.redact = {'hp', 'breath'}
        else:
            g.ui.say_line('The Redactor', 'Nor do I need to be named.')
            g.ui.hud.redact = {'hp', 'breath', 'boss', 'scream', 'lock', 'flask'}
            self.d['speed'] = 3.6
        g.snd.play('slam', 1.0)
        g.shake(.6)

    def die(self, dirv=(0, 0)):
        self.g.ui.hud.redact = set()
        super().die(dirv)


class LongShadow(Boss):
    """You cannot see him.  You can see where he keeps the light from landing."""
    phases = (.6, .28)

    def __init__(self, g, kind, x, z, arena, **k):
        super().__init__(g, kind, x, z, arena, **k)
        self.shadow.np.hide()
        self.lay = []
        self.suns = [0.0]
        for _ in range(3):
            s = Sprite(g.r, 'shadow_man', (x, self.y, z), self.size, billboard=False, glow=1.0, tint=(1, 1, 1))
            s.np.setShaderInput('tint', Vec4(.95, .95, .95, 1))         # drawn on inverted paper: bright here is black there
            s.set(flash=Vec4(.98, .98, .98, 1))
            s.np.setDepthOffset(3)
            s.show(False)
            self.lay.append(s)
        self.sun_a = 0.0

    def show(self, dt):
        g = self.g
        self.sun_a += dt * (.16 if self.phase == 1 else .34)
        near = g.p.lantern and self.dist() < 5
        vis = self.broken > 0 or near or self.flash_t > 0 or not self.awake
        self.sp.show(True)
        self.sp.tick(dt)
        self.sp.move(self.x, self.y, self.z)
        self.sp.alpha(.8 if self.broken > 0 else .32 if vis else .0)
        self.sp.flash(1, 1, 1, .8 if self.flash_t > 0 else 0)
        self.shadow.np.hide()
        n = {1: 1, 2: 2, 3: 3}[self.phase]
        long = {1: 1.0, 2: 1.15, 3: 1.35}[self.phase]
        for i, s in enumerate(self.lay):
            on = i < n
            s.show(on)
            if not on:
                continue
            if s.anim != self.sp.anim:
                s.play(self.sp.anim, True)
            s.i = self.sp.i
            s._show()
            a = self.sun_a + i * math.tau / 3 * (1 if i < 2 else -1)
            s.np.setPos(self.x, self.y + .08 + i * .01, self.z)
            s.np.setHpr(math.degrees(a), 0, 0)
            s.np.setP(-90)
            w = self.size * s.sheet.fw / s.sheet.fh
            s.np.setScale(w, self.size * long, 1)

    def shadow_dirs(self):
        n = self.phase
        out = []
        for i in range(n):
            q = self.lay[i].np.getRelativePoint(self.lay[i].np, Vec3(0, 0, 0))   # noqa: F841
            v = self.g.r.world.getRelativeVector(self.lay[i].np, Vec3(0, 1, 0))
            L = math.hypot(v.x, v.z) or 1
            out.append((v.x / L, v.z / L))
        return out

    def f_reach(self, a):
        """The shadow is longer than the man, and it has hands."""
        g = self.g
        for dx, dz in self.shadow_dirs():
            for k in range(5):
                q = 2.4 + k * 2.2
                g.after(k * .09, lambda x=self.x + dx * q, z=self.z + dz * q: self.alive and g.add_fx(Blast(g, x, z, 1.5, .55, 24 * self.power, 'dark', y=self.y)))
        if self.phase >= 2:
            g.after(.5, lambda: self.alive and g.add_fx(Blast(g, g.p.x, g.p.z, 2.0, .7, 24 * self.power, 'dark')))

    def on_phase(self, n):
        g = self.g
        g.ui.say_line('The Long Shadow', 'A little more. Only a little more light.' if n == 2 else 'I was standing HERE. I was RIGHT HERE.')
        g.r.set_fx(white=.9)
        g.shake(.5)
        g.snd.play('choir_hit', 1.0)
        a = random.uniform(0, math.tau)
        self.x, self.z = g.lv.slide(self.arena[0], self.arena[1], self.y, math.cos(a) * 7, math.sin(a) * 7)
        self.stagger(.9)

    def remove(self):
        for s in self.lay:
            s.remove()
        super().remove()

    def decay(self, dt):
        for s in self.lay:
            if s.np:
                s.np.setSx(s.np, max(.01, 1 - dt * 3))
        self.sp.alpha(1)
        return super().decay(dt)


class Dam(Boss):
    phases = (.5,)

    def f_howl(self, a):
        g = self.g
        g.snd.play_at('howl', self.centre(), 1.0, .8, 80)
        g.shake(.3)
        if sum(1 for f in g.foes if f.alive and f.kind == 'hound') < 3:
            for k in range(2):
                an = random.uniform(0, math.tau)
                x, z = g.lv.slide(self.arena[0], self.arena[1], self.y, math.cos(an) * (self.arena[2] - 3), math.sin(an) * (self.arena[2] - 3))
                f = make(g, 'hound', x, z)
                f.state = 'chase'
                f.grain = 0
                g.foes.append(f)

    def on_phase(self, n):
        self.d['speed'] = 8.8
        self.begin(3)


class Apogee(Boss):
    """An orrery that has been showing the same minute for a hundred years, and is tired of it."""
    phases = (.7, .4)

    def __init__(self, g, kind, x, z, arena, **k):
        super().__init__(g, kind, x, z, arena, **k)
        self.solid = True
        self.hover = 2.6
        self.arm = 0.0
        self.spin = .6
        self.arms = []
        self.moons = []
        self.wait = 3.0
        self.move = 0
        self.minute = 0
        self.armhit = 0.0
        self.eye = Sprite(g.r, 'apogee', (x, self.y, z), self.size)
        self.eye.show(False)
        for i in range(3):
            n = g.r.world.attachNewNode('arm')
            mb = MeshBatch(9999)
            L = arena[2] - 1.5
            mb.cyl('brass', 0, 0, 1.5, .16, L - 1.5, .1, sides=6, axis='z', scale=1.5)
            mb.cyl('brass', 0, -.55, L - .6, .75, 1.1, sides=10, axis='y', scale=1.5)
            mb.cyl('brass', 0, -.55, L * .55, .5, 1.1, sides=10, axis='y', scale=1.5)
            mb.flush(g.r, n)
            n.setPos(x, self.y + .75, z)
            n.hide()
            self.arms.append(n)

    def n_arms(self):
        return {1: 1, 2: 2, 3: 3}[self.phase]

    def centre(self):
        return Vec3(self.x, self.y + self.hover + 1.4, self.z)

    def touch(self, p, r):
        return (p - self.centre()).length() < 2.0 + r

    def s_wait(self, dt, d):
        self.sp.play('idle')

    def s_stag(self, dt, d):
        if self.t > getattr(self, 'stag_len', .4):
            self.state = 'chase'

    def hit(self, dmg, post, at, dirv, src='melee', heavy=False):
        if self.broken <= 0 and src == 'melee' and self.hover > 1.4:
            return super().hit(dmg * .55, post * .7, at, dirv, src, heavy)
        return super().hit(dmg, post, at, dirv, src, heavy)

    def s_chase(self, dt, d):
        g = self.g
        self.sp.play('idle', speed=.6 + self.phase * .3)
        self.wait -= dt
        if self.wait > 0:
            return
        self.move = (self.move + 1) % 4
        self.minute = min(7, self.minute + 1)
        g.snd.play('tick', .9, .7)
        k = self.move
        if k == 0:                                  # moons: white ones can be sent home
            n = 2 + self.phase
            for i in range(n):
                a = i / n * math.tau
                src = Vec3(self.x + math.cos(a) * 4, self.y + 4.4, self.z + math.sin(a) * 4)
                g.add_shot(Shot(g, 'dir:assets/props/orb_lit', src, Vec3(0, 0, .01) if False else Vec3(math.cos(a), 0, math.sin(a)) * 13, 26 * self.power, 'lit', 1.3, 9, home=.7, wait=.9 + i * .45, trail=LIGHTC, owner=self, post=20))
            self.wait = 3.6
        elif k == 1:                                # tides: rings with one way through
            for i in range(self.phase + 1):
                g.after(i * .95, lambda: self.alive and (g.add_fx(Ring(g, self.x, self.y, self.z, 8.5, self.arena[2], 24 * self.power, 'dark', r0=2)), g.snd.play_at('toll', self.centre(), .8, 1.2, 60)))
            self.wait = 2.6 + self.phase * .8
        elif k == 2:                                # reversal
            self.spin = -self.spin
            g.snd.play_at('door_grind', self.centre(), .6, 1.4, 60)
            self.wait = 2.0
        else:                                       # the sky, falling on the beat
            for i in range(5 + self.phase * 2):
                def fall():
                    if not self.alive:
                        return
                    q, an = random.uniform(0, 3.5), random.uniform(0, math.tau)
                    g.add_fx(Blast(g, g.p.x + math.cos(an) * q, g.p.z + math.sin(an) * q, 1.9, .75, 24 * self.power, 'ember', y=self.y, col=SPARK, sound='slam'))
                g.after(i * .375, fall)
            self.wait = 3.4

    def on_phase(self, n):
        g = self.g
        g.snd.play('toll', 1.0, .6)
        g.shake(.8)
        g.ui.say_line('Apogee', 'FOURTH MINUTE. FOURTH MINUTE. FOURTH MINUTE.' if n == 2 else 'fifth?')
        self.spin = math.copysign(abs(self.spin) + .09, self.spin)
        self.stagger(1.0)

    def on_broken(self):
        self.g.ui.poke_line = None

    def update(self, dt):
        if not self.awake and self.alive:
            self.sp.tick(dt)
        want = .1 if self.broken > 0 else 2.6
        self.hover += (want - self.hover) * min(1, dt * 3)
        self.sp.lift = self.hover
        r = super().update(dt)
        self.sp._place()
        g = self.g
        on = self.awake and self.alive
        if on and self.broken <= 0:
            self.arm += self.spin * dt * (.45 if self.move == 0 and self.wait > 0 else 1)      # it holds its breath for the moons
        self.armhit -= dt
        for i, n in enumerate(self.arms):
            vis = i < self.n_arms() and self.alive
            n.show() if vis else n.hide()
            if not vis:
                continue
            a = self.arm + i * math.tau / self.n_arms()
            n.setH(-math.degrees(a))
            if on and self.broken <= 0 and self.armhit <= 0:
                px, pz = g.p.x - self.x, g.p.z - self.z
                fx, fz = math.sin(a), math.cos(a)
                f, s = px * fx + pz * fz, px * fz - pz * fx
                if 1.5 < f < self.arena[2] and abs(s) < .55 and g.p.y < self.y + 1:
                    if g.p.hurt(20 * self.power, 'dark', Vec3(g.p.x - fz * s, self.y + 1, g.p.z + fx * s), 12) != 'miss':
                        self.armhit = 1.3
        return r

    def physics(self, dt):
        self.vx = self.vz = 0

    def remove(self):
        for n in self.arms:
            n.removeNode()
        self.arms = []
        self.eye.remove()
        super().remove()


class Namue(Boss):
    phases = (.6, .2)

    def __init__(self, g, kind, x, z, arena, **k):
        super().__init__(g, kind, x, z, arena, **k)
        self.hush = 0.0
        self.hush_cd = 0.0
        self.end = 0.0

    def f_hands(self, a):
        g = self.g
        for k in range(4 + self.phase * 2):
            def up():
                if self.alive:
                    g.add_fx(Blast(g, g.p.x + g.p.vx * .35, g.p.z + g.p.vz * .35, 1.5, .8, 24 * self.power, 'dark', y=self.y, col=INKC + ICHOR, sheet='img:assets/props/sitter.png', size=2.4))
            g.after(k * .42, up)

    def f_wail(self, a):
        g = self.g
        g.snd.play_at('wail', self.centre(), 1.0, 1, 90)
        gap = random.uniform(-math.pi, math.pi)
        for k in range(1 + self.phase):
            g.after(k * .8, lambda k=k: self.alive and g.add_fx(Ring(g, self.x, self.y, self.z, 9, self.arena[2] + 2, 24 * self.power, 'dark')))

    def update(self, dt):
        g, p = self.g, self.g.p
        self.hush_cd -= dt
        if self.alive and self.awake and self.phase < 3 and p.weapon == 'doomstring' and p.draw_t > .45 and self.hush_cd <= 0 and self.dist() < 24:
            self.hush, self.hush_cd = 3.4, 22           # the string knows this voice.  So does she.
            self.atk = None
            self.state = 'stag'
            self.stag_len = 3.4
            self.t = 0
            self.sp.play('kneel', True)
            g.snd.play('lullaby', .9)
            if not g.st.has('hush_seen'):
                g.st.set('hush_seen')
                g.ui.say_line('', 'The string will not scream at her. It hums.')
        if self.hush > 0:
            self.hush -= dt
        if self.phase == 3 and self.alive:
            return self.last_moment(dt)
        return super().update(dt)

    def on_phase(self, n):
        g = self.g
        if n == 2:
            g.ui.say_line('Namue', '...Iri?')
            g.snd.play('lullaby_note', .9)
            g.small_light_stirs()
            self.stagger(2.2)
            self.sp.play('kneel', True)
        else:
            self.atk = None
            self.t = 0
            for s in list(g.shots):
                s.remove()
            g.shots.clear()
            g.snd.music(None, 2.0)
            g.ui.say_line('Namue', 'Oh. You got so tall.')

    def last_moment(self, dt):
        """She has stopped.  What happens now is up to you."""
        g, p = self.g, self.g.p
        self.sp.play('kneel')
        self.t += dt
        self.flash_t -= dt
        self.post = 0
        self.broken = 0
        self.show(dt)
        self.solid = True
        if p.lowered and self.dist() < 5 and not p.act:
            self.end += dt
            if self.end > 1.6:
                g.embrace_namue(self)
        return True

    def hit(self, dmg, post, at, dirv, src='melee', heavy=False):
        if self.phase == 3 and self.alive:
            if self.t < 2.5:
                return 'blocked'
            self.g.st.set('namue_slain')
            self.hp = 0
            self.die(dirv)
            return 'dead'
        return super().hit(dmg, post, at, dirv, src, heavy)


class Echo:
    """A drawing of someone you have already fought: one blow, then it runs."""

    def __init__(self, g, sheet, x, z, y, power, kind):
        self.g, self.x, self.z, self.y, self.kind, self.power = g, x, z, y, kind, power
        from .gfx import Sheet
        s = Sheet.get(sheet)
        self.sp = Sprite(g.r, s, (x, y, z), s.fh / PPU * 1.05, tint=(.0, .0, .0))
        self.sp.set(flash=Vec4(.04, .04, .06, .8), edge_hot=Vec3(.3, .3, .35), edge_cold=Vec3(.02, .02, .04))
        self.t = 0.0
        self.hit = False
        g.parts.burst((x, y + 1, z), 24, INKC, 4, 6, .16, .8, 10)
        g.snd.play_at('paper_rustle', Vec3(x, y, z), 1, .7, 50)

    def update(self, dt):
        self.t += dt
        g, w = self.g, .95
        if self.t < w:
            self.sp.play('wind1')
            self.sp.set_frame(self.t / w)
            self.sp.set(dissolve=max(0, 1 - self.t * 3))
        else:
            self.sp.play('hit1')
            self.sp.set_frame((self.t - w) / .3)
            if not self.hit:
                self.hit = True
                g.shake(.5)
                g.snd.play_at('toll' if self.kind == 'ring' else 'slam', Vec3(self.x, self.y, self.z), .9, .8, 60)
                if self.kind == 'ring':
                    g.add_fx(Ring(g, self.x, self.y, self.z, 9.5, 14, 22 * self.power, 'dark'))
                elif self.kind == 'blast':
                    for k in range(6):
                        a = k / 6 * math.tau
                        g.add_fx(Blast(g, g.p.x + math.cos(a) * 3.2, g.p.z + math.sin(a) * 3.2, 1.6, .7 + k * .1, 22 * self.power, 'dark', y=self.y))
                else:
                    a = math.atan2(g.p.x - self.x, g.p.z - self.z)
                    for k in (-.35, 0, .35):
                        g.add_fx(Bar(g, self.x + math.sin(a + k) * 9, self.z + math.cos(a + k) * 9, -(a + k), 20, 1.8, .55, 24 * self.power, y=self.y))
            self.sp.set(dissolve=min(1.05, max(0, (self.t - w - .25) * 1.6)))
        if self.t > w + 1:
            self.remove()
            return False
        return True

    def remove(self):
        self.sp.remove()


class Cartographer(Boss):
    phases = (.68, .34, .06)

    def f_line(self, a):
        g = self.g
        n = 1 + self.phase
        for k in range(n):
            def ln(k=k):
                if self.alive:
                    an = -math.atan2(g.p.x - self.x, g.p.z - self.z) + (k - (n - 1) / 2) * .5
                    g.add_fx(Bar(g, (self.x + g.p.x) / 2, (self.z + g.p.z) / 2, an, 30, 1.7, .65, 25 * self.power, y=self.y, stay=1.2 if self.phase > 1 else 0))
            g.after(k * .25, ln)

    def f_recall(self, a):
        g = self.g
        if self.phase < 2:
            self.f_line(a)
            return
        cast = [('doorward', 'ring'), ('mag_dark', 'blast'), ('redactor', 'bar'), ('other', 'bar')]
        for k in range(1 if self.phase == 2 else 2):
            sh, kind = random.choice(cast)
            an = random.uniform(0, math.tau)
            ax, az, ar = self.arena
            g.after(k * .8, lambda sh=sh, kind=kind, an=an: self.alive and g.add_fx(Echo(g, sh, ax + math.cos(an) * ar * .55, az + math.sin(an) * ar * .55, self.y, self.power, kind)))

    def on_phase(self, n):
        g = self.g
        if n == 2:
            self.stagger(1.4)
            g.ui.say_line('The Cartographer', 'I have drawn everyone who ever tried. Look.')
        elif n == 3:
            self.stagger(1.6)
            self.d['speed'] = 5.0
            g.ui.say_line('The Cartographer', 'No ink left. There is always more dark.')
            g.r.fog_density(1.8)
        else:
            self.awake = False
            self.state = 'wait'
            self.atk = None
            g.carto_falls(self)

    def hit(self, dmg, post, at, dirv, src='melee', heavy=False):
        if self.phase >= 4 or not self.awake:
            return 'blocked'
        r = None
        if self.hp - dmg * (2.6 if self.broken > 0 else 1) <= self.max_hp * .05:
            self.hp = self.max_hp * .055
            self.broken = 0
            self.phase = 4
            self.on_phase(4)
            return 'hit'
        r = super().hit(dmg, post, at, dirv, src, heavy)
        return r


CLS = {'doorward': Doorward, 'mag_lit': Magistrate, 'mag_dark': Magistrate, 'three': Three, 'redactor': Redactor, 'shadow': LongShadow, 'dam': Dam, 'apogee': Apogee, 'namue': Namue, 'cartographer': Cartographer}


def make_boss(g, kind, x, z, arena, **k):
    return CLS[kind](g, kind, x, z, arena, **k)
