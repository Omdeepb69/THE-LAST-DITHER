"""peddler.py  -  Sopemaru.  He sells things, he knows the way, and he is very polite to monsters."""
import heapq
import math
import random

from panda3d.core import Vec3

from .fx import ICHOR
from .level import CS, Box
from .things import NPC

SO = 'Sopemaru'
SIZE = 176 / 47 * .82


def route(lv, a, b, limit=9000):
    """A way for somebody who floats, but not through trees.  -> [(x, z), ...]"""
    s, t = lv.cell(*a), lv.cell(*b)
    shut = {}

    def tight(c):
        if c not in shut:
            x, z = lv.at(*c)
            shut[c] = any(type(o) is not Box and o[5] and (x - o[0]) ** 2 + (z - o[1]) ** 2 < (o[2] + .75) ** 2 for o in lv.hash.get((int(x // 6), int(z // 6)), ()))
        return shut[c]
    h = lambda c: math.hypot(c[0] - t[0], c[1] - t[1])   # noqa: E731
    best, came, q, n = {s: 0.0}, {}, [(h(s), s)], 0
    while q and n < limit:
        _, c = heapq.heappop(q)
        n += 1
        if c == t:
            break
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            d = (c[0] + di, c[1] + dj)
            if not lv.passable(c[0], c[1], d[0], d[1]) or tight(d) and d != t:
                continue
            if di and dj and (not lv.passable(c[0], c[1], d[0], c[1]) or not lv.passable(c[0], c[1], c[0], d[1])):
                continue
            g = best[c] + math.hypot(di, dj)
            if g < best.get(d, 1e9):
                best[d], came[d] = g, c
                heapq.heappush(q, (g + h(d), d))
    if t not in came:
        return []
    out, c = [b], t
    while c != s:
        out.append(lv.at(*c))
        c = came[c]
    return out[::-1]


class Peddler(NPC):
    """stall: keeps shop.  lead: walks ahead and waits for you.  there: has shown you, and stands back.
    away: gone home the way smoke does."""

    def __init__(self, g, area, x, z, talk):
        super().__init__(g, SO, 'sopemaru', x, z, talk, size=SIZE, tint=1.5)
        self.area, self.stall = area, (x, z)
        self.mode, self.path, self.goal = 'stall', [], None
        self.t = self.wait_t = self.pose_t = 0.0
        self.cool = 4.0
        self.fy = self.y
        self.gone_k = 0.0
        self.said = set()

    # ── saying things ──────────────────────────────────────────────────────────────────────
    def pose(self, a, t):
        self.s.play(a, True)
        self.pose_t = t

    # ── showing the way ────────────────────────────────────────────────────────────────────
    def lead(self, goal):
        """goal: a Stone's number, or 'temple'."""
        if goal == 'temple':
            b = self.area.steps
        else:
            sx, sz = self.area.stones[goal].x, self.area.stones[goal].z
            d = math.hypot(self.x - sx, self.z - sz) or 1
            b = (sx, sz)
            for r in (9, 10, 11, 8, 12):                      # as near as he cares to come
                q = [(sx + math.sin(a) * r, sz + math.cos(a) * r) for a in [math.atan2(self.x - sx, self.z - sz) + k * .5 * s for k in range(4) for s in (1, -1)]]
                q = [p for p in q if self.g.lv.free(p[0], p[1], self.g.lv.floor_at(p[0], p[1], 99), .8)]
                if q and d > r:
                    b = q[0]
                    break
        self.path = route(self.g.lv, (self.x, self.z), b)
        if not self.path:
            return False
        self.goal, self.mode, self.wait_t = goal, 'lead', 0.0
        self.solid[5] = False
        return True

    def go_home(self):
        self.mode, self.goal, self.path = 'away', None, []

    def woken(self, n):
        """A Stone has lit up somewhere."""
        if self.mode not in ('lead', 'there'):
            return
        g = self.g
        if n < 3:
            g.ui.say_line(SO, random.choice(('Ow! Well done. Ow. The next one is this way.', "Oh, that's bright. That's very bright. I'm so pleased. This way.")))
            self.next()
        else:
            g.ui.say_line(SO, "That's all three. That's the door, then. I shan't come up, it's all lamps. I'll put the kettle on.")
            self.go_home()

    def next(self):
        """The nearest one still asleep."""
        left = [(math.hypot(s.x - self.x, s.z - self.z), s.i) for s in self.area.stones if not s.lit]
        return bool(left) and self.lead(min(left)[1])

    # ── being polite ───────────────────────────────────────────────────────────────────────
    def excuse(self):
        """He asks one of them, nicely, to stop.  For a moment it remembers its manners."""
        g = self.g
        p = g.p
        near = [f for f in g.foes if f.alive and not f.boss and not f.unaware() and f.broken <= 0 and f.state != 'stag'
                and math.hypot(f.x - self.x, f.z - self.z) < 13 and math.hypot(f.x - p.x, f.z - p.z) < 9]
        if not near:
            return
        f = min(near, key=lambda f: math.hypot(f.x - p.x, f.z - p.z))
        self.cool = 11.0
        self.pose('bow', 1.2)
        g.ui.say_line(SO, random.choice(('Excuse me.', 'I beg your pardon.', 'After you. No, after YOU.', 'So sorry, could you hold this?')))

        def stop():
            if f.alive and f.broken <= 0:
                f.stagger(1.3 if f.elite else 2.6)
                g.snd.play_at('hush', f.centre(), .8, 1.1, 30)
                g.parts.burst(f.centre(), 14, ICHOR, 2, 3, .08, .9, 2, .3)
        g.after(.4, stop)

    # ── every frame ────────────────────────────────────────────────────────────────────────
    def update(self, dt):
        g, p, lv = self.g, self.g.p, self.g.lv
        self.t += dt
        self.pose_t -= dt
        d = self.dist()
        self.s.tick(dt)
        if not self.barked and d < 11:
            self.barked = True
            g.ui.say_line(SO, 'Mind the root. And good evening.' if not g.st.has('met_sope') else 'There you are. I kept your place.')
            self.pose('bow', 1.2)
        if self.mode == 'away':
            self.gone_k += dt / 1.2
            if self.gone_k >= 1:
                self.x, self.z = self.stall
                self.y = self.fy = lv.floor_at(self.x, self.z, 99)
                self.solid[5] = True
                self.mode, self.gone_k = 'stall', 0.0
            self.s.set(dissolve=self.gone_k)
            self.s.move(self.x, self.fy + .12, self.z)
            return
        self.cool -= dt
        if g.in_combat() and self.cool <= 0 and g.mode == 'play' and not p.dead and not p.lantern:
            self.excuse()
        a = 'idle'
        if p.lantern and d < 7:                               # it goes right through him
            a = 'shy'
            if self.mode != 'stall' and d < 5:
                self.step((self.x - p.x) / max(d, .1), (self.z - p.z) / max(d, .1), 3.0, dt)
            if 'lamp' not in self.said:
                self.said.add('lamp')
                g.ui.say_line(SO, 'The lamp! The lamp, if you would. Thank you. Sorry.')
        elif self.mode == 'lead' and g.mode == 'play' and not g.in_combat():
            a = self.walk(d, dt)
        elif self.mode == 'there' and d > 45:
            self.go_home()
        elif self.mode == 'stall' and d < 5 and self.t % 9 < 1.6:
            a = 'glad'
        if self.pose_t <= 0:
            self.s.play(a)
        self.y = lv.floor_at(self.x, self.z, self.fy + 1.5)
        self.fy += (self.y - self.fy) * min(1, dt * 6)
        self.s.move(self.x, self.fy + .12, self.z)

    def step(self, dx, dz, v, dt):
        self.x, self.z = self.g.lv.slide(self.x, self.z, self.y, dx * v * dt, dz * v * dt, .3)

    def walk(self, d, dt):
        g, p = self.g, self.g.p
        if d > 70:                                            # you have other plans
            self.go_home()
            return 'idle'
        far = lambda q: math.hypot(q[0] - self.x, q[1] - self.z)   # noqa: E731
        while self.path and (far(self.path[0]) < CS * .7 or len(self.path) > 1 and far(self.path[1]) < far(self.path[0])):
            self.path.pop(0)                                  # reached, or already behind him
        if not self.path:
            self.mode = 'there'
            self.pose('bow', 1.2)
            if self.goal == 'temple':
                g.ui.say_line(SO, "Up those steps, and on the left. I'll stop here. She keeps the place so nicely lit.")
            else:
                g.ui.say_line(SO, "There it is. Draw the bow, and let it hear. I shall stand well back, if it's all the same to you.")
            return 'idle'
        tx, tz = self.path[min(1, len(self.path) - 1)]
        L = math.hypot(tx - self.x, tz - self.z) or 1
        ex, ez = self.path[-1]
        ahead = math.hypot(ex - p.x, ez - p.z) < math.hypot(ex - self.x, ez - self.z) - 2
        if d > 14 and not ahead:                              # he does not leave people behind
            self.wait_t += dt
            if self.wait_t > 9:
                self.wait_t = 0.0
                g.ui.say_line(SO, random.choice(('This way. No hurry. I mean that, there is no hurry at all.', "I'm over here. The dark one.", 'Take your time. Everyone else has.')))
            return 'idle'
        self.wait_t = 0.0
        v = 9.4 if ahead else 7.8 if d < 5 else 5.6 if d < 10 else 3.4
        ox, oz = self.x, self.z
        self.step((tx - self.x) / L, (tz - self.z) / L, v, dt)
        if math.hypot(self.x - ox, self.z - oz) < v * dt * .2:   # caught on something: he is mostly smoke anyway
            self.x += (tx - self.x) / L * v * dt * .7
            self.z += (tz - self.z) / L * v * dt * .7
        # his back to you when he is walking away from you, and he looks round now and then
        away = (tx - self.x) * (self.x - p.x) + (tz - self.z) * (self.z - p.z) > 0
        return 'back' if away and self.t % 5 > 1.4 else 'move'
