"""things.py  -  What you can touch: hearths, doors, gifts, pages, people, veils."""
import math
import random

from panda3d.core import Vec2, Vec3, Vec4

from .fx import ASH, BONEC, ICHOR, LIGHTC, SPARK
from .gfx import Sheet, Sprite, texture, unit_quad
from .state import CHARMS, ITEMS, WEAPONS


class Thing:
    strikable = False
    height = 2.0

    def __init__(self, g, x, z, y=None, reach=2.6, radius=.6):
        self.g, self.x, self.z = g, x, z
        self.y = g.lv.floor_at(x, z, 999) if y is None else y
        self.reach, self.radius = reach, radius
        self.on = True
        g.things.append(self)

    def label(self):
        return ''

    def usable(self):
        return True

    def use(self):
        pass

    def struck(self, how):
        pass

    def update(self, dt):
        pass

    def remove(self):
        pass

    def dist(self):
        p = self.g.p
        return math.hypot(p.x - self.x, p.z - self.z)

    def drop(self):
        self.on = False
        self.remove()
        if self in self.g.things:
            self.g.things.remove(self)


class Use(Thing):
    """Anything with a label and a consequence."""

    def __init__(self, g, x, z, label, fn, y=None, reach=2.6, when=None):
        super().__init__(g, x, z, y, reach)
        self.text, self.fn, self.when = label, fn, when

    def label(self):
        return self.text() if callable(self.text) else self.text

    def usable(self):
        return self.when is None or self.when()

    def use(self):
        self.fn()


class Hearth(Thing):
    """A fire nobody is told about.  Rest, and the dark gets up again."""

    def __init__(self, g, hid, name, x, z, yaw=0, y=None, cold=('img:assets/props/hearth_cold.png', 2.2)):
        super().__init__(g, x, z, y)
        self.hid, self.name, self.yaw = hid, name, yaw
        self.lit = hid in g.st.hearths
        self.s = Sprite(g.r, 'dir:assets/props/hearth' if self.lit else cold[0], (x, self.y, z), 2.2 if self.lit else cold[1], glow=.25 if self.lit else 0)
        self.snd = None
        g.lv.pillar(x, z, .55, self.y - 1, self.y + 1)
        if self.lit:
            self.light()

    def light(self):
        self.g.r.steady[('h', self.hid)] = (Vec3(self.x, self.y + 1.4, self.z), 13, (1.5, .82, .36))

    def label(self):
        return f'Rest  -  {self.name}' if self.lit else 'Light the hearth'

    def usable(self):
        return not self.g.in_combat()

    def use(self):
        g = self.g
        if not self.lit:
            self.lit = True
            self.s.remove()
            self.s = Sprite(g.r, 'dir:assets/props/hearth', (self.x, self.y, self.z), 2.2, glow=.25)
            self.light()
            g.st.hearths.append(self.hid)
            g.st.hearth = self.hid
            g.snd.play('brazier_ignite', .9)
            g.r.flash_light((self.x, self.y + 1.5, self.z), 20, (2.2, 1.3, .6), .9)
            g.parts.burst((self.x, self.y + .8, self.z), 40, SPARK, 2.5, 6, .07, 1.3, 2, 1)
            g.ui.area_card(self.name, 'Hearth lit', 3)
            g.st.flasks = g.st.flask_max
            g.p.heal(999)
            g.save()
            return
        from .menus import hearth
        g.rest(self.hid)
        hearth(g, self)

    def update(self, dt):
        self.s.tick(dt)
        if self.lit and self.dist() < 25 and random.random() < dt * 6:
            self.g.parts.emit((self.x + random.uniform(-.3, .3), self.y + .8, self.z + random.uniform(-.3, .3)), (random.uniform(-.2, .2), random.uniform(.8, 2), random.uniform(-.2, .2)), random.choice(SPARK), .05, 1.4, -.3, 1, 1)

    def remove(self):
        self.s.remove()


def give(g, kind, val=1, quiet=False):
    """Put something in your hand."""
    st = g.st
    if kind == 'weapon':
        st.weapons[val] = st.weapons.get(val, 0)
        d = WEAPONS[val]
        if st.slots[1] is None:
            st.slots[1] = val
        g.snd.play('gift', .9)
        g.toast(f"{d['name']}. In your hand (Tab).", val, 7)
        from .cutscenes import tale
        if not st.has('tale_' + val):                         # nothing you carry is only a thing
            st.set('tale_' + val)
            g.after(1.5, lambda: g.show(lambda c: tale(c, val)))
        return
    if kind == 'charm' and val in st.charms:                  # you have had this before
        return give(g, 'clinker', 4)
    if kind == 'charm':
        st.charms.append(val)
        if len(st.worn) < st.charm_slots:
            st.worn.append(val)
        g.snd.play('gift', .8)
        g.toast(f'{CHARMS[val][0]}. {CHARMS[val][1]}', val, 6)
        return
    if kind == 'item':
        st.items.append(val)
        g.snd.play('gift', .8)
        g.toast(f'{ITEMS[val][0]}. {ITEMS[val][1]}', ITEMS[val][2], 6)
        return
    if kind == 'ember':
        st.flask_max += 1
        st.flasks += 1
        g.snd.play('gift', .8)
        g.toast(f'A kept ember. You can carry {st.flask_max}.', 'ember', 5)
        return
    if kind == 'kindling':
        st.flask_power += 1
        g.snd.play('gift', .8)
        g.toast('Kindling. Every ember gives back more light.', 'ember', 5)
        return
    if kind == 'pocket':
        st.charm_slots += 1
        g.snd.play('gift', .8)
        g.toast('A second knot in the cord. You can wear one more charm.', 'grain', 5)
        return
    if kind == 'clinker':
        st.clinker += val
        g.snd.play('inv_take', .8)
        g.toast(f'Clinker x{val}. A smith could use it.', 'clinker')
        return
    if kind == 'grain':
        g.gain(val)
        g.snd.play('grain', .7)
        g.toast(f'{val} grain, swept into a corner.', 'grain')


class Gift(Thing):
    """Something left behind.  Taken once."""

    def __init__(self, g, uid, kind, val, x, z, y=None, words=None, only=None):
        super().__init__(g, x, z, y, 2.4)
        self.uid, self.kind, self.val, self.words, self.only = uid, kind, val, words, only
        ic = val if kind in ('weapon', 'charm') else {'ember': 'ember', 'kindling': 'ember', 'clinker': 'clinker', 'grain': 'grain', 'pocket': 'grain'}.get(kind) or (ITEMS[val][2] if kind == 'item' else 'grain')
        self.s = Sprite(g.r, f'img:assets/icons/{ic}.png', (x, self.y + .5, z), 1.0 if kind in ('weapon', 'charm') else .7, glow=.85)
        self.t = random.uniform(0, 6)

    def shown(self):
        return self.only is None or (self.only == 'dark') != self.g.p.lantern

    def usable(self):
        return self.shown()

    def label(self):
        return {'weapon': 'Take it up', 'grain': 'Gather', 'clinker': 'Take'}.get(self.kind, 'Take')

    def use(self):
        g = self.g
        g.st.gone.append(self.uid)
        give(g, self.kind, self.val)
        g.parts.burst((self.x, self.y + .9, self.z), 16, LIGHTC, 2, 3, .06, .7, 1, 1)
        if self.words:
            g.ui.say_line('', self.words)
        g.save()
        self.drop()

    def update(self, dt):
        self.t += dt
        self.s.lift = math.sin(self.t * 2) * .12
        self.s.move(self.x, self.y + .5, self.z)
        self.s.show(self.shown())
        if self.shown() and self.dist() < 18 and random.random() < dt * 5:
            self.g.parts.emit((self.x + random.uniform(-.4, .4), self.y + .3, self.z + random.uniform(-.4, .4)), (0, random.uniform(.5, 1.4), 0), (1, .95, .85), .04, 1.2, 0, 0, 1)

    def remove(self):
        self.s.remove()


class Note(Thing):
    """A page, a scratch, a stone with writing on it."""

    def __init__(self, g, key, x, z, y=None, prop='note', label='Read', only=None, size=1.0):
        super().__init__(g, x, z, y, 2.5)
        self.key, self.text, self.only = key, label, only
        self.s = Sprite(g.r, f'img:assets/props/{prop}.png', (x, self.y + .02, z), size, glow=.2) if prop else None

    def usable(self):
        return self.only is None or (self.only == 'dark') != self.g.p.lantern

    def label(self):
        return self.text

    def use(self):
        from .story import LORE
        g = self.g
        new = self.key not in g.st.lore
        if new:
            g.st.lore.append(self.key)
        t, b = LORE[self.key][:2]
        g.ui.page(t, b, key=self.key, on_close=(lambda: g.area.read(self.key)) if new else None)

    def update(self, dt):
        if self.s and self.only:
            self.s.show(self.usable())

    def remove(self):
        if self.s:
            self.s.remove()


class Door(Thing):
    """A slab that sinks, slides or swings when its reason is satisfied.
    need: callable -> True, or a string saying why not.  side: +1/-1 opens only from that side (a shortcut)."""

    def __init__(self, g, uid, x0, z0, x1, z1, y, h=4.0, tex='boards', need=None, label='Open', once=True, side=None, how='down', col=(1, 1, 1, 1), auto=False, why=None, on_open=None):
        super().__init__(g, (x0 + x1) / 2, (z0 + z1) / 2, y, 3.0 + max(abs(x1 - x0), abs(z1 - z0)) * .3)
        self.uid, self.need, self.text, self.side, self.how, self.h, self.why, self.on_open = uid, need, label, side, how, h, why, on_open
        self.wide_x = abs(x1 - x0) > abs(z1 - z0)
        self.np = g.lv.dynamic(lambda b: b.box(tex, x0 - self.x, 0, z0 - self.z, x1 - self.x, h, z1 - self.z, 2.0, col))
        self.np.setPos(self.x, y, self.z)
        self.c = g.lv.collider(x0, y, z0, x1, y + h, z1)
        self.k = 0.0
        self.opening = False
        self.auto = auto
        if uid in g.st.gone:
            self.k = 1.0
            self.opening = True
            self.c.on = False
            self.pose()

    def usable(self):
        return not self.opening and not self.auto

    def label(self):
        return self.text

    def use(self):
        g = self.g
        if self.side:
            d = (g.p.z - self.z) if self.wide_x else (g.p.x - self.x)
            if d * self.side < 0:
                g.toast('It is barred from the other side.')
                g.snd.play('inv_nope', .4)
                return
        if self.need is not None:
            r = self.need() if callable(self.need) else self.need in g.st.items
            if r is not True:
                g.toast(r if isinstance(r, str) and r else self.why or 'It does not move.')
                g.snd.play('inv_nope', .4)
                return
        self.open()

    def open(self, quiet=False):
        if self.opening:
            return
        self.opening = True
        g = self.g
        if self.uid:
            g.st.gone.append(self.uid)
        if not quiet:
            g.snd.play_at('door_grind', Vec3(self.x, self.y + 1, self.z), 1.0, 1, 70)
            g.shake(.2)
        if self.side:
            g.toast('A way through, from now on.')
        if self.on_open:
            self.on_open()
        g.save()

    def pose(self):
        if self.how == 'down':
            self.np.setY(self.y - self.k * (self.h + .1))
        elif self.how == 'up':
            self.np.setY(self.y + self.k * (self.h - .4))
        else:
            q = self.k * 1.9
            self.np.setPos(self.x + (q if self.wide_x else 0), self.y, self.z + (0 if self.wide_x else q))

    def update(self, dt):
        if self.opening and self.k < 1:
            self.k = min(1, self.k + dt / 1.6)
            self.pose()
            if self.k > .55:
                self.c.on = False
            if random.random() < dt * 30:
                self.g.parts.emit((self.x + random.uniform(-1, 1), self.y + .1, self.z + random.uniform(-1, 1)), (random.uniform(-1, 1), random.uniform(.3, 1), random.uniform(-1, 1)), (.4, .39, .38), .1, .7, 1)

    def remove(self):
        self.np.removeNode()


class DarkDoor(Thing):
    """Only there while you cannot see it properly.  Bring a light and it is a wall again.  (lit=True: the reverse.)"""

    def __init__(self, g, x0, z0, x1, z1, y, h=3.4, tex='brick', lit=False):
        super().__init__(g, (x0 + x1) / 2, (z0 + z1) / 2, y)
        self.lit = lit
        self.np = g.lv.dynamic(lambda b: b.box(tex, x0 - self.x, 0, z0 - self.z, x1 - self.x, h, z1 - self.z, 2.0))
        self.np.setPos(self.x, y, self.z)
        self.c = g.lv.collider(x0, y, z0, x1, y + h, z1)
        self.v = 1.0

    def usable(self):
        return False

    def update(self, dt):
        p = self.g.p
        solid = p.lantern != self.lit
        if self.c.on != solid:
            if solid and self.c.x0 - .5 < p.x < self.c.x1 + .5 and self.c.z0 - .5 < p.z < self.c.z1 + .5:
                return
            self.c.on = solid
            self.np.show() if solid else self.np.hide()
            if self.dist() < 14:
                self.g.snd.play_at('hush', Vec3(self.x, self.y + 1, self.z), .5, 1.3, 20)

    def remove(self):
        self.np.removeNode()


class Veil(Thing):
    """Grey air.  Someone is on the other side of it."""

    def __init__(self, g, x, z, w=4, axis='x', y=None, h=4.4, shut=False):
        super().__init__(g, x, z, y)
        self.np = g.lv.root.attachNewNode('veil')
        sh = Sheet.get('dir:assets/props/veil')
        self.sh = sh
        n = max(1, round(w / 3))
        self.q = []
        for k in range(n):
            q = unit_quad().copyTo(self.np)
            q.setScale(w / n, h, 1)
            q.setX((k + .5) * w / n - w / 2)
            q.setShader(g.r.sh_sprite, 10)
            q.setTexture(sh.tex, 10)
            q.setTwoSided(True)
            q.setShaderInputs(uvr=sh.uvr(0), tint=Vec4(.85, .84, .82, .8), local_l=Vec3(0), flash=Vec4(0), dissolve=0.0, glow=.8, edge_hot=Vec3(1), edge_cold=Vec3(1), cells=Vec2(32, 32))
            self.q.append(q)
        self.np.setPos(x, self.y, z)
        if axis == 'z':
            self.np.setH(90)
        t = .4
        self.c = g.lv.collider(x - (w / 2 if axis == 'x' else t), self.y - 1, z - (t if axis == 'x' else w / 2), x + (w / 2 if axis == 'x' else t), self.y + h, z + (t if axis == 'x' else w / 2))
        self.t = 0
        self.shut = True
        if not shut:
            self.open(True)

    def usable(self):
        return False

    def close(self):
        self.shut = True
        self.np.show()
        self.c.on = True

    def open(self, quiet=False):
        self.shut = False
        self.np.hide()
        self.c.on = False

    def update(self, dt):
        if self.shut:
            self.t += dt
            i = int(self.t * 9) % self.sh.n
            for k, q in enumerate(self.q):
                q.setShaderInput('uvr', self.sh.uvr((i + k * 2) % self.sh.n))

    def remove(self):
        self.np.removeNode()


class NPC(Thing):
    """Somebody.  talk() returns a generator scene."""
    strikable = True

    def __init__(self, g, name, sheet, x, z, talk, size=None, y=None, anim='idle', tint=1.05, near=None, bark=None, glow=0.0, light=None):
        super().__init__(g, x, z, y, 3.0)
        self.name, self.talk, self.near_fn, self.bark = name, talk, near, bark
        sh = Sheet.get(sheet)
        self.s = Sprite(g.r, sh, (x, self.y, z), size or sh.fh / 47, anim, tint=(tint,) * 3, glow=glow)
        L = g.lv.light_at(x, z)
        self.s.set(local_l=Vec3(*[float(v) for v in L]))
        self.solid = g.lv.pillar(x, z, .45, self.y - 1, self.y + 2)
        self.barked = False
        self.hurt = 0

    def label(self):
        return f'Speak  -  {self.name}'

    def usable(self):
        return not self.g.in_combat()

    def use(self):
        s = self.talk()
        if s:
            from .cine import convo
            self.g.run(convo(self.g, self, s))

    def struck(self, how):
        if self.g.clock - self.hurt > 4:
            self.hurt = self.g.clock
            self.g.ui.say_line(self.name, random.choice(('Careful with that.', 'I would rather you did not.', 'Is that how you say hello?')))
            self.g.snd.play('hit_paper', .3)

    def update(self, dt):
        self.s.tick(dt)
        if self.bark and not self.barked and self.dist() < 9:
            self.barked = True
            self.g.ui.say_line(self.name, self.bark() if callable(self.bark) else self.bark)

    def remove(self):
        self.s.remove()
        self.solid[5] = False


class Trigger(Thing):
    """A place that notices you."""

    def __init__(self, g, x0, z0, x1, z1, fn, uid=None, y=None, repeat=False):
        super().__init__(g, (x0 + x1) / 2, (z0 + z1) / 2, 0 if y is None else y)
        self.b = (x0, z0, x1, z1)
        self.fn, self.uid, self.repeat, self.hasy = fn, uid, repeat, y is not None
        self.was = False
        if uid and uid in g.st.gone:
            self.on = False

    def usable(self):
        return False

    def update(self, dt):
        if not self.on or self.g.mode != 'play':
            return
        p = self.g.p
        x0, z0, x1, z1 = self.b
        inn = x0 < p.x < x1 and z0 < p.z < z1 and (not self.hasy or abs(p.y - self.y) < 3)
        if inn and not self.was:
            if self.uid:
                self.g.st.gone.append(self.uid)
            if not self.repeat:
                self.on = False
            self.fn()
        self.was = inn


class Lamp(Thing):
    """A lamp that can be lit and put out."""
    strikable = True
    height = 4.0

    def __init__(self, g, uid, x, z, lit=False, sheet='streetlamp', size=4.6, y=None, rad=11, on_change=None, rgb=(1.3, .85, .45), can=lambda: True):
        super().__init__(g, x, z, y, 2.6, .5)
        self.uid, self.lit, self.size, self.rad, self.rgb, self.on_change, self.can = uid, lit, size, rad, rgb, on_change, can
        self.a = Sprite(g.r, 'dir:assets/props/streetlamp', (x, self.y, z), size, glow=.35)
        self.b = Sprite(g.r, 'img:assets/props/streetlamp_dead.png', (x, self.y, z), size)
        g.lv.pillar(x, z, .25, self.y - 1, self.y + size)
        self.show()

    def show(self):
        self.a.show(self.lit)
        self.b.show(not self.lit)
        k = ('lamp', id(self))
        if self.lit:
            self.g.r.steady[k] = (Vec3(self.x, self.y + self.size * .75, self.z), self.rad, self.rgb)
        else:
            self.g.r.steady.pop(k, None)

    def set(self, on, quiet=False):
        if on == self.lit:
            return
        self.lit = on
        self.show()
        if not quiet:
            self.g.snd.play_at('lantern_ignite' if on else 'snuff', Vec3(self.x, self.y + 2, self.z), .8, 1, 50)
        if self.on_change and not quiet:
            self.on_change(self)

    def usable(self):
        return self.can()

    def label(self):
        return 'Snuff it' if self.lit else 'Light it'

    def use(self):
        self.set(not self.lit)

    def struck(self, how):
        if self.can():
            self.set(not self.lit)

    def update(self, dt):
        self.a.tick(dt)

    def remove(self):
        self.a.remove()
        self.b.remove()


class Exit(Thing):
    """The way to somewhere else."""

    def __init__(self, g, x, z, label, area, spawn, y=None, need=None, reach=3.0, why=''):
        super().__init__(g, x, z, y, reach)
        self.text, self.to, self.need, self.why = label, (area, spawn), need, why

    def label(self):
        return self.text

    def usable(self):
        return not self.g.boss_on

    def use(self):
        if self.need and not self.need():
            self.g.toast(self.why)
            self.g.snd.play('inv_nope', .4)
            return
        self.g.snd.play('whoosh', .4, .7)
        self.g.travel(*self.to)
