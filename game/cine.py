"""
cine.py  -  The camera when it isn't yours.

A cutscene is a generator, like every other scene:

    def body(c):
        c.shot((0, 2, -8), (0, 1, 0), (0, 2, -4), t=6)          # from, looking at, to
        yield from c.vo('', 'Somebody has put a blanket over you.')
    g.run(scene(g, body))

  c.shot     move the camera (the words carry on over it)
  c.vo       a voiced line, with its caption; waits for the voice to finish
  c.stage    leave the world for a small dark set, for things that are remembered
  c.actor    put somebody on it

Esc skips to the end of a scene: everything it would have done still happens.
"""
import math
import random

from PIL import Image
from panda3d.core import Vec3

from .gfx import MeshBatch, Sprite
from .ui import Pic, screen

SY = 600.0                                   # the set hangs a long way above the world


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def aim(p, q):
    d = q - p
    return -math.degrees(math.atan2(d.x, d.z)), math.degrees(math.atan2(d.y, math.hypot(d.x, d.z) or 1e-4))


class Cine:
    def __init__(self, g, bars=True, talk=False):
        self.g, self.talk = g, talk
        self.t = 0.0
        self.path = None
        self.sprites, self.lights, self.root, self.fns = [], [], None, []
        self.kept = None
        self.open = True
        self.bars = []
        self.k = 0.0
        if bars:
            w, h = screen()
            n = 26 if talk else 34
            im = Image.new('RGBA', (w + 4, n), (0, 0, 0, 255))
            self.bars = [Pic(.5, 1, 0, n, .5, 1, sort=45, img=im), Pic(.5, 0, 0, -n, .5, 0, sort=45, img=im)]
            self.n = n
        self.before = (g.cine, g.cam_script, g.quiet)          # a scene can happen inside a conversation
        g.quiet = True
        g.cine = self
        if g.p:
            g.p.vmodel.root.hide()
        self.fov = g.camera.fov

    # ── the camera ─────────────────────────────────────────────────────────────────────────
    def shot(self, a, look, b=None, look2=None, t=6.0, fov=62, fov2=None, sway=1.0, roll=0.0):
        off = Vec3(0, SY, 0) if self.root else Vec3(0, 0, 0)
        a, look = Vec3(*a) + off, Vec3(*look) + off
        b = Vec3(*b) + off if b is not None else a
        look2 = Vec3(*look2) + off if look2 is not None else look
        self.path = [a, look, b, look2, max(.01, t), fov, fov2 or fov, sway, roll]
        self.t = 0.0
        self.g.cam_script = self.camera

    def eye(self):
        """Look through your own eyes."""
        self.path = None
        self.g.cam_script = None

    def camera(self, dt):
        self.t += dt
        g = self.g
        if not self.path:
            return
        a, l1, b, l2, T, f1, f2, sway, roll = self.path
        k = ease(self.t / T)
        s = self.g.real
        p = a + (b - a) * k + Vec3(math.sin(s * .7), math.sin(s * .93 + 1), math.sin(s * .57 + 2)) * .025 * sway
        q = l1 + (l2 - l1) * k
        h, pt = aim(p, q)
        tr = g.trauma ** 2
        c = g.camera
        c.setPos(p)
        c.setHpr(h + math.sin(s * 37) * tr * 1.5, pt + math.sin(s * 41) * tr * 1.5 + math.sin(s * .6) * .15 * sway, roll)
        c.fov = f1 + (f2 - f1) * k

    # ── words ──────────────────────────────────────────────────────────────────────────────
    def vo(self, who, *lines, pad=.45):
        for ln in lines:
            yield ('vo', who, ln, pad)

    def wait(self, t):
        yield ('wait', t)

    def cut(self, t=.35):
        """Out, and in again."""
        yield ('fade', 1, t)

    def into(self, t=.6):
        yield ('fade', 0, t)

    # ── the set ────────────────────────────────────────────────────────────────────────────
    def stage(self, amb=(.30, .28, .30), sun=(.5, .42, .36), sun_dir=(.4, .7, -.5), dens=.035, floor='ash', rad=15.0, sky=False, paper=False):
        g, r = self.g, self.g.r
        if self.kept is None:
            self.kept = {k: r.fx[k] for k in ('invert', 'levels', 'dread', 'colour', 'warp', 'gain') if k in r.fx}
        r.set_fx(invert=0.0, levels=7.0, dread=0.0, colour=0.0, warp=0.0)
        if self.root:
            self.strike()
        self.root = r.world.attachNewNode('set')
        self.root.setPos(0, SY, 0)
        r.mood(amb, sun, sun_dir, (.008, .007, .010), dens)
        if not sky:
            r.sky.hide()
        if floor:
            mb = MeshBatch(9999)
            n = 28
            for k in range(n):
                a0, a1 = k / n * math.tau, (k + 1) / n * math.tau
                P = [(0, 0, 0), (math.cos(a0) * rad, 0, math.sin(a0) * rad), (math.cos(a1) * rad, 0, math.sin(a1) * rad)]
                mb.poly(floor, P, [(p[0] / 3, p[2] / 3) for p in P], [(.9, .9, .9, 1), (.12, .12, .12, 1), (.12, .12, .12, 1)])
            mb.flush(r, self.root)
        self.g.r.steady.pop('self', None)

    def actor(self, sheet, x, z, size=None, anim='idle', tint=1.1, y=0.0, glow=0.0, flip=False):
        from .gfx import Sheet
        sh = Sheet.get(sheet)
        base = SY if self.root else 0.0
        s = Sprite(self.g.r, sheet, (x, y + base, z), size or sh.fh / 47, anim, tint=(tint,) * 3, glow=glow, flip=flip)
        self.sprites.append(s)
        return s

    def light(self, name, pos, rad, rgb):
        key = ('cine', name)
        if key not in self.lights:
            self.lights.append(key)
        if rgb is None:
            self.g.r.steady.pop(key, None)
        else:
            self.g.r.steady[key] = (Vec3(*pos) + Vec3(0, SY if self.root else 0, 0), rad, rgb)

    def each(self, fn):
        """fn(dt) every frame until the scene ends or it returns False."""
        self.fns.append(fn)

    def sparks(self, x, y, z, n=1):
        from .fx import SPARK
        for _ in range(n):
            self.g.parts.emit((x + random.uniform(-.2, .2), y + (SY if self.root else 0), z + random.uniform(-.2, .2)), (random.uniform(-.3, .3), random.uniform(.6, 1.8), random.uniform(-.3, .3)), random.choice(SPARK), .05, 1.4, -.3, 1, 1)

    def strike(self):
        """Take the set down."""
        g = self.g
        for s in self.sprites:
            s.remove()
        self.sprites = []
        for k in self.lights:
            g.r.steady.pop(k, None)
        self.lights, self.fns = [], []
        if self.root:
            self.root.removeNode()
            self.root = None
            g.r.sky.show()
            if g.area:
                g.area.set_mood()

    def leave(self):
        """Back to the world, but the scene goes on."""
        self.strike()
        if self.kept:
            self.g.r.set_fx(**self.kept)
            self.kept = None

    # ── every frame ────────────────────────────────────────────────────────────────────────
    def update(self, dt):
        self.k = min(1.0, self.k + dt * 2.2)
        e = 1 - (1 - self.k) ** 3
        if self.bars:
            self.bars[0].place(None, self.n * (1 - e))
            self.bars[1].place(None, -self.n * (1 - e))
        for s in self.sprites:
            s.tick(dt)
        for f in list(self.fns):
            if f(dt) is False:
                self.fns.remove(f)

    def close(self):
        if not self.open:
            return
        self.open = False
        g = self.g
        staged = bool(self.root)
        self.leave()
        for b in self.bars:
            b.remove()
        self.bars = []
        prev, cam, quiet = self.before
        if prev and not prev.open:
            prev, cam, quiet = None, None, False
        if g.cine is self:
            g.cine = prev
        g.quiet = quiet
        g.ui.caption(None)
        if prev:
            g.cam_script = cam
            return
        if g.cam_script == self.camera or staged:
            g.cam_script = None
            if g.p and g.area and self.path and not staged and not g.fade_v > .5:
                c = g.camera
                g.p.blend = [Vec3(c.getPos()), Vec3(c.getHpr()), 0.0]
        if g.p:
            g.p.vmodel.root.show()


def scene(g, body, **k):
    """Wrap a cutscene so that however it ends, the camera is given back."""
    c = Cine(g, **k)
    try:
        yield from body(c)
    finally:
        c.close()


def convo(g, npc, gen):
    """Two people talking: come a little closer, and look at whoever it is."""
    c = Cine(g, talk=True)
    try:
        p = g.camera.getPos()
        size = (getattr(npc, 's', None) or npc.sp).size
        h = min(size * .62, 1.75) if size < 4 else 2.3
        face = Vec3(npc.x, npc.y + h, npc.z)
        d = Vec3(p.x - npc.x, 0, p.z - npc.z)
        L = d.length() or 1
        d /= L
        side = Vec3(d.z, 0, -d.x)
        D = max(3.3, min(3.8, L))
        to = face + d * D + side * .7 + Vec3(0, .05, 0)
        look = face + side * -.22 - Vec3(0, .25, 0)
        a = math.radians(g.p.yaw)
        c.shot(p, p + Vec3(math.sin(a) * 4, 0, math.cos(a) * 4), to, look, t=1.3, fov=g.camera.fov, fov2=58, sway=.8)
        return (yield from gen)                           # what was decided matters to whoever asked
    finally:
        c.close()
