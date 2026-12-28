"""fx.py  -  Ash, sparks, projectiles, marks on the ground, and things that hurt."""
import math
import random

import numpy as np
from PIL import Image
from panda3d.core import Vec2, Vec3, Vec4

from .gfx import Sheet, Sprite, build_geom, pil_to_tex, texture, unit_quad

MAXP = 420


class Particles:
    """All loose specks in one draw call."""

    def __init__(self, r):
        self.r = r
        n = MAXP
        self.p = np.zeros((n, 3), np.float32)
        self.v = np.zeros((n, 3), np.float32)
        self.life = np.zeros(n, np.float32)
        self.max = np.ones(n, np.float32)
        self.size = np.zeros(n, np.float32)
        self.col = np.ones((n, 4), np.float32)
        self.g = np.zeros(n, np.float32)
        self.drag = np.zeros(n, np.float32)
        self.k = 0
        q = np.tile(np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32), (n, 1))
        idx = (np.arange(n) * 4)[:, None, None] + np.array([[0, 1, 2], [0, 2, 3]])[None]
        node = build_geom(np.zeros((n * 4, 3), np.float32), q, np.ones((n * 4, 4), np.float32), np.zeros((n * 4, 3), np.float32), idx.reshape(-1, 3), 'parts')
        from panda3d.core import OmniBoundingVolume
        node.setBounds(OmniBoundingVolume())
        node.setFinal(True)
        self.node = node
        self.np = r.world.attachNewNode(node)
        self.np.setShader(r.sh_fol, 10)
        self.np.setTexture(pil_to_tex(Image.new('RGBA', (2, 2), (255, 255, 255, 255))), 10)
        self.np.setTwoSided(True)
        self.np.setShaderInputs(frames=1.0, fps=0.0, full_bb=1.0)
        self.buf = np.zeros((n * 4, 12), np.float32)
        self.buf[:, 3:5] = q
        self.alive = 0

    def emit(self, pos, vel, col, size=.08, life=.8, g=0.0, drag=1.0, glow=0.0):
        k = self.k
        self.k = (k + 1) % MAXP
        self.p[k], self.v[k], self.life[k], self.max[k], self.size[k] = pos, vel, life, life, size
        self.col[k] = (*col, 1 - glow)
        self.g[k], self.drag[k] = g, drag

    def burst(self, pos, n, cols, speed=3.0, up=2.0, size=.09, life=.7, g=9.0, glow=0.0, dirv=None, spread=1.0, drag=1.0):
        for _ in range(n):
            a, s = random.uniform(0, math.tau), random.uniform(.3, 1) * speed * spread
            v = [math.cos(a) * s, random.uniform(.2, 1) * up, math.sin(a) * s]
            if dirv is not None:
                f = random.uniform(.4, 1.2) * speed
                v[0] += dirv[0] * f
                v[2] += dirv[1] * f
            self.emit(pos, v, random.choice(cols), size * random.uniform(.6, 1.4), life * random.uniform(.6, 1.3), g, drag, glow)

    def update(self, dt):
        a = self.life > 0
        n = int(a.sum())
        if n == 0 and self.alive == 0:
            return
        self.alive = n
        self.life[a] -= dt
        self.v[a, 1] -= self.g[a] * dt
        self.v[a] *= np.maximum(0, 1 - self.drag[a] * dt)[:, None]
        self.p[a] += self.v[a] * dt
        sz = np.where(self.life > 0, self.size * np.minimum(1, self.life / self.max * 2), 0)
        b = self.buf
        b[:, 0:3] = np.repeat(self.p, 4, 0)
        b[:, 5:9] = np.repeat(self.col, 4, 0)
        b[:, 9] = b[:, 10] = np.repeat(sz, 4)
        vd = self.node.modifyGeom(0).modifyVertexData()
        memoryview(vd.modifyArray(0)).cast('B')[:] = b.tobytes()


ASH = [(.05, .05, .05), (.1, .09, .09), (.2, .18, .18)]
BONEC = [(.9, .88, .84), (.7, .68, .66), (.45, .44, .43)]
ICHOR = [(.27, .02, .09), (.17, .01, .06), (.38, .05, .12)]
SPARK = [(1, .75, .35), (1, .45, .15), (1, .92, .7)]
INKC = [(.01, .01, .02), (.03, .03, .05), (.07, .07, .09)]
LIGHTC = [(1, 1, 1), (1, .97, .88), (.9, .88, .84)]


class Mark:
    """A flat picture on the ground: telegraphs, blood, shadows."""

    def __init__(self, g, tex, x, y, z, r, life=1.0, grow=None, rot=0.0, w=None, glow=1.0, tint=(1, 1, 1), on_end=None):
        self.g, self.life, self.max, self.grow, self.r, self.w = g, life, life, grow, r, w
        self.on_end = on_end
        self.np = g.r.world.attachNewNode('mark')
        q = unit_quad().copyTo(self.np)
        q.setPos(0, 0, .5)
        q.setP(90)
        q.setShader(g.r.sh_sprite, 10)
        q.setTexture(texture(f'assets/props/{tex}.png'), 10)
        q.setTwoSided(True)
        q.setShaderInputs(uvr=Vec4(0, 0, 1, 1), tint=Vec4(*tint, 1), local_l=Vec3(0), flash=Vec4(0), dissolve=0.0, glow=glow,
                          edge_hot=Vec3(1), edge_cold=Vec3(1), cells=Vec2(64, 64))
        self.q = q
        q.setDepthOffset(2)
        self.np.setPos(x, y + .06, z)
        self.np.setH(rot)
        self._size(r if grow is None else grow)

    def _size(self, r):
        self.np.setScale((self.w or r * 2), 1, r * 2)

    def alpha(self, a, tint=(1, 1, 1)):
        self.q.setShaderInput('tint', Vec4(*tint, a))

    def update(self, dt):
        self.life -= dt
        if self.life <= 0:
            if self.on_end:
                self.on_end()
            self.remove()
            return False
        if self.grow is not None:
            k = 1 - self.life / self.max
            self._size(self.grow + (self.r - self.grow) * k)
        else:
            self.alpha(min(1, self.life / self.max * 3))
        return True

    def remove(self):
        if self.np:
            self.np.removeNode()
            self.np = None


class Pop:
    """A one-shot sprite animation."""

    def __init__(self, g, sheet, pos, size, fps=18, tint=(1, 1, 1), glow=1.0):
        self.s = Sprite(g.r, sheet, pos, size, glow=glow, tint=tint)
        self.s.pos.y -= size * .5
        self.s._place()
        self.n, self.fps, self.t = self.s.sheet.n, fps, 0

    def update(self, dt):
        self.t += dt
        if self.t * self.fps >= self.n:
            self.s.remove()
            return False
        self.s.set_frame(self.t * self.fps / self.n)
        return True

    def remove(self):
        self.s.remove()


class Slash:
    """Where the edge went through: one bright stroke, that thins and is gone."""

    def __init__(self, g, at, angle, length=2.6, dark=False):
        r = g.r
        n = 9
        v, c = [], []
        for i in range(n):
            k = i / (n - 1) * 2 - 1
            w = (1 - k * k) * .5
            v += [(k * .5, w + k * k * .5, 0), (k * .5, -w + k * k * .5, 0)]
            q = 1 - abs(k) * .5
            c += [(.75 * q, .06 * q, .18 * q, 1) if dark else (1, .62 + .36 * q, .3 + .6 * q, 1)] * 2
        t = []
        for i in range(n - 1):
            q = i * 2
            t += [(q, q + 1, q + 2), (q + 1, q + 3, q + 2)]
        self.np = r.world.attachNewNode('slash')
        self.np.setBillboardPointEye(.35)                        # a little in front of them
        self.q = self.np.attachNewNode(build_geom(np.array(v, np.float32), np.zeros((len(v), 2), np.float32) + .5, np.array(c, np.float32), np.zeros((len(v), 3), np.float32), t, 'slash'))
        self.q.setShader(r.sh_sky, 20)
        self.q.setTexture(g.white_tex, 20)
        self.q.setShaderInput('uvr', Vec4(0, 0, 1, 1), 20)
        self.q.setTwoSided(True, 20)
        self.np.setPos(*at)
        self.q.setR(angle)
        self.len, self.t = length, 0.0
        self.update(0)

    def update(self, dt):
        self.t += dt
        k = self.t / .17
        if k >= 1:
            self.remove()
            return False
        self.q.setScale(self.len * (.85 + .35 * k), .05 * self.len * (1 - k) ** 1.5 + .004, 1)
        return True

    def remove(self):
        if self.np:
            self.np.removeNode()
            self.np = None


class Shot:
    """A projectile.  side = 'foe' hurts the player, 'player' hurts foes."""

    def __init__(self, g, sheet, pos, vel, dmg, kind='lit', size=.8, life=5.0, home=0.0, side='foe', light=None, post=8, grav=0.0, hit_r=.55, on_hit=None, wait=0.0, trail=None, pierce=False, owner=None):
        self.g, self.vel, self.dmg, self.kind, self.life, self.home, self.side = g, Vec3(*vel), dmg, kind, life, home, side
        self.s = Sprite(g.r, sheet, pos, size, glow=1.0)
        self.pos = Vec3(*pos)
        self.size, self.post, self.grav, self.hit_r, self.on_hit, self.wait = size, post, grav, hit_r, on_hit, wait
        self.trail, self.pierce, self.owner, self.seen = trail, pierce, owner, set()
        self.light = light
        self.place()

    def place(self):
        self.s.move(self.pos.x, self.pos.y - self.size * .5, self.pos.z)

    def update(self, dt):
        g = self.g
        self.life -= dt
        self.s.tick(dt)
        if self.life <= 0:
            self.remove()
            return False
        if self.wait > 0:
            self.wait -= dt
            if self.wait <= 0 and self.home:
                sp = self.vel.length() or 9
                d = g.p.eye() - Vec3(0, .4, 0) - self.pos
                d.normalize()
                self.vel = d * sp
            return True
        if self.home and self.side == 'foe':
            d = g.p.eye() - Vec3(0, .4, 0) - self.pos
            sp = self.vel.length()
            if d.length() > 2.5:
                d.normalize()
                self.vel = self.vel + d * self.home * dt * sp
                self.vel.normalize()
                self.vel = self.vel * sp
        self.vel.y -= self.grav * dt
        n = max(1, int(self.vel.length() * dt / .5))
        for _ in range(n):
            self.pos += self.vel * (dt / n)
            if self.side == 'foe':
                e = g.p.eye()
                if math.hypot(self.pos.x - e.x, self.pos.z - e.z) < self.hit_r + .35 and e.y - 1.9 < self.pos.y < e.y + .5:
                    r = g.p.hurt(self.dmg, self.kind, self.pos - self.vel * .3, self.post, projectile=True)
                    if r == 'parry':
                        self.side = 'player'                       # sent back where it came from
                        t = self.owner
                        d = (t.centre() - self.pos) if t and t.alive else -self.vel
                        d.normalize()
                        self.vel = d * max(16, self.vel.length() * 1.6)
                        self.dmg = g.st.power('crook') * 2
                        self.home = 0
                        self.grav = 0
                        self.life = 3
                        return True
                    if r != 'miss':
                        self.pop()
                        return False
            else:
                for f in g.foes:
                    if f.alive and f not in self.seen and f.touch(self.pos, self.hit_r):
                        self.seen.add(f)
                        f.hit(self.dmg, self.post, self.pos, (self.vel.x, self.vel.z), src='shot')
                        if self.on_hit:
                            self.on_hit(f)
                        if not self.pierce:
                            self.pop()
                            return False
            if g.lv.blocks_point(self.pos.x, self.pos.y, self.pos.z):
                if self.on_hit:
                    self.on_hit(None)
                self.pop()
                return False
        if self.trail and random.random() < dt * 40 and (self.pos - g.p.eye()).length() > 2.5:      # (not in your face)
            g.parts.emit(self.pos, (random.uniform(-.4, .4), random.uniform(0, .6), random.uniform(-.4, .4)), random.choice(self.trail), .07, .5, 0, 1, 1)
        self.place()
        return True

    def pop(self):
        self.g.parts.burst(self.pos, 10, ICHOR if self.kind == 'dark' else LIGHTC, 3, 2, .08, .4, 5, 1)
        self.remove()

    def remove(self):
        self.s.remove()


class Arrow(Shot):
    """What the Doomstring lets go of: one white line, faster than its own noise, with five rings opening
    behind it where the air gave way."""
    SPEED, BOOMS, EVERY = 150.0, 5, 10.0

    def __init__(self, g, pos, d, dmg, post=8, pierce=False):
        self.g, self.vel, self.dmg, self.kind, self.life, self.home, self.side = g, Vec3(*d) * self.SPEED, dmg, 'lit', 2.0, 0.0, 'player'
        self.pos = Vec3(*pos)
        self.size, self.post, self.grav, self.hit_r, self.on_hit, self.wait = .05, post, 0.0, .3, None, 0.0
        self.trail, self.pierce, self.owner, self.seen, self.light = None, pierce, None, set(), None
        self.dir, self.gone, self.booms = Vec3(*d), 0.0, 0
        self.s = Line(g, 1.5, .05)
        self.place()
        self.boom()

    def boom(self):
        self.g.add_fx(Pop(self.g, 'dir:assets/effects/sonicboom', self.pos + self.dir * 2.1, 5.0, 12))
        self.booms += 1

    def place(self):
        self.s.move(self.pos, self.dir)

    def update(self, dt):
        was = Vec3(self.pos)
        alive = Shot.update(self, dt)
        self.gone += (self.pos - was).length()
        if alive and self.booms < self.BOOMS and self.gone >= self.booms * self.EVERY:
            self.boom()
        return alive


class Line:
    """A thin white bar, lit by nothing but itself."""

    def __init__(self, g, length, w):
        r = g.r
        q = w / 2
        v = [(-q, 0, 0), (q, 0, 0), (q, 0, 1), (-q, 0, 1), (0, -q, 0), (0, q, 0), (0, q, 1), (0, -q, 1)]
        n = len(v)
        self.np = r.world.attachNewNode(build_geom(np.array(v, np.float32) * np.array([1, 1, length], np.float32), np.zeros((n, 2), np.float32) + .5, np.ones((n, 4), np.float32),
                                                   np.zeros((n, 3), np.float32), [[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]], 'arrow'))
        self.np.setShader(r.sh_sky, 20)
        self.np.setTexture(g.white_tex, 20)
        self.np.setColorScale(1, 1, 1, 1)
        self.np.setShaderInput('uvr', Vec4(0, 0, 1, 1), 20)
        self.np.setTwoSided(True, 20)

    def move(self, pos, d):
        self.np.setPos(pos)
        self.np.lookAt(self.np.getParent(), pos + d)

    def tick(self, dt):
        pass

    def remove(self):
        self.np.removeNode()


class Ring:
    """A wave running out along the ground.  Dash through it."""

    def __init__(self, g, x, y, z, speed=9.0, rmax=16.0, dmg=24, kind='dark', r0=.5, gap=None, tex=None):
        self.g, self.x, self.y, self.z, self.speed, self.rmax, self.dmg, self.kind, self.rad = g, x, y, z, speed, rmax, dmg, kind, r0
        self.gap = gap                              # (angle, half width) safe opening
        self.done = False
        self.m = Mark(g, tex or ('ring_dark' if kind == 'dark' else 'ring_lit'), x, y, z, r0, 99)

    def update(self, dt):
        self.rad += self.speed * dt
        if self.rad > self.rmax:
            self.m.remove()
            return False
        self.m._size(self.rad)
        self.m.alpha(min(1, (self.rmax - self.rad) / 4))
        for _ in range(2):
            a = random.uniform(0, math.tau)
            self.g.parts.emit((self.x + math.cos(a) * self.rad, self.y + .1, self.z + math.sin(a) * self.rad), (0, random.uniform(1, 3), 0), random.choice(ICHOR if self.kind == 'dark' else LIGHTC), .1, .4, 4, 1, 1)
        p = self.g.p
        d = math.hypot(p.x - self.x, p.z - self.z)
        if not self.done and abs(d - self.rad) < .7 and abs(p.y - self.y) < 1.2:
            if self.gap:
                a = math.atan2(p.z - self.z, p.x - self.x)
                if abs((a - self.gap[0] + math.pi) % math.tau - math.pi) < self.gap[1]:
                    return True
            if p.hurt(self.dmg, self.kind, Vec3(self.x, self.y, self.z), 10) != 'miss':
                self.done = True
        return True

    def remove(self):
        self.m.remove()


class Blast:
    """A marked place that erupts after a moment."""

    def __init__(self, g, x, z, r, delay, dmg, kind='dark', y=None, col=None, sheet=None, size=4.0, sound='burst', fn=None):
        self.g, self.x, self.z, self.r, self.t, self.dmg, self.kind = g, x, z, r, delay, dmg, kind
        self.y = g.lv.floor_at(x, z, g.p.y + 4) if y is None else y
        self.col = col or (ICHOR if kind == 'dark' else LIGHTC)
        self.sheet, self.size, self.sound, self.fn = sheet, size, sound, fn
        t = 'ring_dark' if kind == 'dark' else 'ring_lit' if kind == 'lit' else 'ring_ember'
        self.m = Mark(g, t, x, self.y, z, r, delay + .05, grow=r * .3)

    def update(self, dt):
        self.t -= dt
        self.m.update(dt)
        if self.t > 0:
            return True
        g = self.g
        g.parts.burst((self.x, self.y + .2, self.z), 22, self.col, self.r * 1.3, 7, .16, .6, 12, 1)
        g.r.flash_light((self.x, self.y + 1.5, self.z), self.r * 3, (1, .8, .6) if self.kind != 'dark' else (.7, .1, .2), .3)
        if self.sheet:
            g.add_fx(Pop(g, self.sheet, (self.x, self.y + self.size * .4, self.z), self.size, 14))
        g.snd.play_at(self.sound, Vec3(self.x, self.y, self.z), .8, random.uniform(.9, 1.1), 40)
        p = g.p
        if math.hypot(p.x - self.x, p.z - self.z) < self.r + .2 and abs(p.y - self.y) < 2.2:
            p.hurt(self.dmg, self.kind, Vec3(self.x, self.y, self.z), 14)
        if self.fn:
            self.fn()
        self.remove()
        return False

    def remove(self):
        self.m.remove()


class Bar:
    """A long rectangle on the ground that is struck out: the Redactor's correction."""

    def __init__(self, g, x, z, ang, length, width, delay, dmg, kind='dark', y=None, stay=0.0, tex='ink'):
        self.g, self.x, self.z, self.a, self.L, self.w, self.t, self.dmg, self.kind, self.stay = g, x, z, ang, length, width, delay, dmg, kind, stay
        self.y = g.p.y if y is None else y
        self.delay = delay
        self.hot = False
        self.np = g.r.world.attachNewNode('bar')
        self.np.setPos(x, self.y + .07, z)
        self.np.setH(math.degrees(ang))
        from .gfx import MeshBatch
        mb = MeshBatch(9999)
        self.mk = self.np.attachNewNode('m')
        c = (.5, .05, .12, 0) if kind == 'dark' else (1, 1, 1, 0)
        mb.poly('soot' if kind == 'dark' else 'plaster', [(-width / 2, 0, -length / 2), (width / 2, 0, -length / 2), (width / 2, 0, length / 2), (-width / 2, 0, length / 2)], [(0, 0), (1, 0), (1, length / 4), (0, length / 4)], c)
        mb.flush(g.r, self.mk)
        self.mk.setDepthOffset(2)
        self.slab = None

    def inside(self, px, pz):
        dx, dz = px - self.x, pz - self.z
        # world position into the bar's frame
        v = self.np.getRelativeVector(self.g.r.world, Vec3(dx, 0, dz))
        return abs(v.x) < self.w / 2 + .3 and abs(v.z) < self.L / 2 + .3

    def update(self, dt):
        self.t -= dt
        g = self.g
        if not self.hot:
            k = 1 - max(0, self.t) / self.delay
            self.mk.setScale(max(.05, k), 1, 1)
            if self.t <= 0:
                self.hot = True
                from .gfx import MeshBatch
                mb = MeshBatch(9999)
                mb.box('ink' if self.kind == 'dark' else 'white', -self.w / 2, 0, -self.L / 2, self.w / 2, .9, self.L / 2, 3, (1, 1, 1, 1) if self.kind == 'dark' else (4, 4, 4, 0))
                self.slab = self.np.attachNewNode('s')
                mb.flush(g.r, self.slab)
                g.shake(.25)
                g.snd.play_at('slam', Vec3(self.x, self.y, self.z), .7, random.uniform(.9, 1.15), 50)
                if self.inside(g.p.x, g.p.z) and abs(g.p.y - self.y) < 1.5:
                    g.p.hurt(self.dmg, self.kind, Vec3(self.x, self.y, self.z), 16)
                self.t = .35 + self.stay
            return True
        if self.t < .35:
            self.slab.setSy(max(.02, self.t / .35))
        elif self.stay and self.inside(g.p.x, g.p.z) and abs(g.p.y - self.y) < 1.2:
            g.p.hurt(self.dmg * .5, self.kind, Vec3(self.x, self.y, self.z), 5)
        if self.t <= 0:
            self.remove()
            return False
        return True

    def remove(self):
        if self.np:
            self.np.removeNode()
            self.np = None
