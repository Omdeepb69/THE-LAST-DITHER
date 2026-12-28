"""finale.py  -  Three ways for a picture to end."""
import math
import random

from PIL import Image
from panda3d.core import Vec3, Vec4

from .fx import LIGHTC, SPARK
from .gfx import Sheet, Sprite
from .ui import Pic, put, screen, text, tw, wrap


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


NIGHT = dict(top=(.01, .01, .018), low=(.08, .066, .07), glow=(.4, .24, .14), amb=(.3, .29, .33), sun=(.6, .54, .52), fog=(.055, .05, .058))
DAY = dict(top=(.20, .42, .72), low=(1.0, .72, .46), glow=(1.0, .8, .5), amb=(.62, .56, .54), sun=(1.15, .92, .66), fog=(.80, .62, .48))


def dawn(g, k):
    """How far the sky has opened, 0..1."""
    a = g.area
    q = {n: mix(NIGHT[n], DAY[n], k) for n in NIGHT}
    if getattr(a, 'dome_np', None):
        a.dome_np.setShaderInputs(sky_top=Vec3(*q['top']), sky_low=Vec3(*q['low']), sky_glow=Vec3(*q['glow']))
    st = getattr(a, 'stars_np', None)
    if st:
        (st.hide if k > .5 else st.show)()
    if k >= 1 and g.title_o is not None and a.ecl:
        a.ecl.hide()
    g.r.mood(q['amb'], q['sun'], a.mood['sun_dir'], q['fog'], a.mood['dens'] * (1 - .55 * k))
    g.r.set_fx(colour=round(k, 2), levels=7.0 + round(k * 9))


def sun_sheet():
    n = 48
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    from pixel_ui import bayer
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - 23.5, y - 23.5)
            if d < 17:
                im.putpixel((x, y), (255, 250, 226, 255) if d < 14 or bayer(x, y) > .5 else (255, 220, 150, 255))
            elif d < 23.5 and bayer(x, y) > (d - 17) / 6.5:
                im.putpixel((x, y), (255, 196, 110, 255))
    return Sheet(im, n, n, {'idle': (0, 1, 1, True)}, 0)


class Finale:
    def __init__(self, g, kind, boss):
        self.g, self.kind, self.b = g, kind, boss
        self.t = 0.0
        self.k = 0.0
        self.goal = 0.0
        self.speed = 1 / 34
        self.lines = []
        self.scroll = None
        self.pit, self.pit_to = g.p.pitch, 0
        self.yaw, self.yaw_to = g.p.yaw, 0
        self.pos = [g.p.x, g.p.y + 1.62, g.p.z]
        self.pos_to = [boss.x + 3.4, 1.7, boss.z - 7.5]
        self.white = 0.0
        g.ui.talk.close()
        g.cam_script = self.camera
        g.p.vmodel.root.hide()
        self.moon = None
        self.people = []
        self.gen = getattr(self, 'end_' + kind)()
        self.wait = 0.0
        self.step()
        self.over = False

    # ── stagecraft ─────────────────────────────────────────────────────────────────────────
    def camera(self, dt):
        self.pit += (self.pit_to - self.pit) * min(1, dt * .7)
        self.yaw += ((self.yaw_to - self.yaw + 180) % 360 - 180) * min(1, dt * .8)
        c = self.g.camera
        self.pos = [a + (b - a) * min(1, dt * .8) for a, b in zip(self.pos, self.pos_to)]
        c.setPos(*self.pos)
        s = self.g.trauma ** 2
        c.setHpr(-self.yaw + math.sin(self.t * 31) * s, self.pit + math.sin(self.t * 37) * s, 0)
        c.fov = c.fov + (68 - c.fov) * min(1, dt * .5)

    def step(self):
        try:
            self.wait = next(self.gen)
        except StopIteration:
            self.gen = None

    def say(self, s, y=-70, t=4.5, style='bone'):
        n = self.g.snd.voice('', s)
        t = max(t, n + .8)
        for ln in self.lines:
            ln[1] = min(ln[1], .5)
        ls = wrap(s, 340)
        W = max(tw(q) for q in ls)
        im = Image.new('RGBA', (W, 13 * len(ls)), (0, 0, 0, 0))
        for i, q in enumerate(ls):
            put(im, (W - tw(q)) // 2, i * 13, q, style)
        p = Pic(.5, .5, 0, y, sort=90, img=self.backed(im))
        p.alpha(0)
        self.lines.append([p, t, 0.0])

    @staticmethod
    def backed(im):
        """Words on a torn dark strip whose edge dithers away."""
        from pixel_ui import bayer
        px = 14
        W, H = im.width + px * 2, im.height + 8
        out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        o = out.load()
        for y in range(H):
            for x in range(W):
                e = min(x / px, (W - 1 - x) / px, (y + 1) / 5, (H - y) / 5, 1)
                if bayer(x, y) < e * .86:
                    o[x, y] = (12, 11, 16, 255)
        out.alpha_composite(im, (px, 4))
        return out

    def roll(self, blocks, speed=17):
        """blocks: list of (text, style)."""
        rows = []
        for s, st in blocks:
            for ln in (wrap(s, 330) if s else ['']):
                rows.append((ln, st))
        H = 13 * len(rows) + 4
        im = Image.new('RGBA', (340, H), (0, 0, 0, 0))
        for i, (s, st) in enumerate(rows):
            if s:
                put(im, (340 - tw(s)) // 2, i * 13, s, st)
        im = self.backed(im)
        sh = screen()[1]
        self.scroll = [Pic(.5, 0, 0, 0, .5, 1, sort=90, img=im), 0.0, speed, H + sh]
        return (H + sh) / speed

    def input(self, k):
        if self.scroll and k in ('space', 'e', 'escape', 'left mouse down', 'enter'):
            self.scroll[2] = 90
            return True
        return True

    def update(self, dt):
        g = self.g
        self.t += dt
        if self.gen:
            self.wait -= dt
            if self.scroll and self.scroll[2] >= 90 and self.wait > 0:
                self.wait -= dt * 5
            if self.wait <= 0 and self.g.snd.speak_t <= 0:     # never talk over herself
                self.step()
        if self.white > 0:
            self.white = max(0.0, self.white - dt * .3)
            g.r.set_fx(white=self.white)
        if self.k != self.goal:
            d = dt * self.speed
            self.k = min(self.goal, self.k + d) if self.goal > self.k else max(self.goal, self.k - d)
            dawn(g, self.k)
        if self.moon:
            u = min(1, self.k / .8)
            self.sun_np.show()
            self.place(self.moon, u * 34, u * 4)
        for ln in list(self.lines):
            ln[1] -= dt
            ln[2] += dt
            ln[0].alpha(min(1, ln[2] * 1.4, max(0, ln[1] * 1.4)))
            if ln[1] <= 0:
                ln[0].remove()
                self.lines.remove(ln)
        if self.scroll:
            s = self.scroll
            s[1] += dt * s[2]
            s[0].place(None, s[1])
        for q in self.people:
            q[1] += dt
            q[0].tick(dt)
            if q[1] > 0:
                q[0].alpha(min(1, q[1] / 2.5))

    def place(self, np, dx, dy):
        """The moon, dx degrees along from the sun."""
        e = self.g.area.ECL
        y = math.atan2(e[0], e[2]) + math.radians(dx)
        p = math.atan2(e[1], math.hypot(e[0], e[2])) + math.radians(dy)
        d = Vec3(math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p))
        np.setPos(d * 88)
        np.lookAt(0, 0, 0)
        np.setPos(np, 0, -.5, 0)

    def hang(self):
        """Take the painted eclipse down and hang a real one."""
        a = self.g.area
        Sheet.cache['__sun'] = sun_sheet()
        self.sun_np = a.sky_pic('__sun', a.ECL, 17, order=6)
        im = Image.new('RGBA', (48, 48), (0, 0, 0, 0))
        for y in range(48):
            for x in range(48):
                if math.hypot(x - 23.5, y - 23.5) < 22:
                    im.putpixel((x, y), (26, 24, 34, 255))
        Sheet.cache['__moon'] = Sheet(im, 48, 48, {'idle': (0, 1, 1, True)}, 0)
        self.moon = a.sky_pic('__moon', a.ECL, 15, order=7)

    def crowd(self, sheets, n=26, seed=3, tint=1.0):
        """They get up."""
        g, rnd = self.g, random.Random(seed)
        x0, z0 = g.area.c(28.5, 37)
        for k in range(n):
            a = rnd.uniform(-.75, .75) + (0 if rnd.random() < .75 else math.pi)
            r = rnd.uniform(9, 22)
            x, z = x0 + math.sin(a) * r, z0 + math.cos(a) * r
            if math.hypot(x - self.pos_to[0], z - self.pos_to[2]) < 9 or abs(x - self.b.x) < 2.5 and z < self.b.z + 3:
                z = z0 + rnd.uniform(16, 22)
            s = Sprite(g.r, rnd.choice(sheets), (x, 0, z), 3.6 + rnd.uniform(-.5, .5), 'idle', tint=(tint,) * 3)
            s.alpha(0)
            self.people.append([s, -rnd.uniform(0, 14)])

    # ── (a) keep ───────────────────────────────────────────────────────────────────────────
    def end_keep(self):
        g = self.g
        self.pit_to = 14
        g.snd.music('lullaby', 3)
        yield 1.5
        self.say('You put the lamp down by the post.')
        yield 5
        self.say('He sits. He has to do it in stages. He smells of ink, and you find you have always known that.')
        yield 6.5
        self.say('"That one there," he says, "is where you were born." He points at nothing. It is very well drawn.')
        yield 7
        self.say('Nobody gets up. Nobody lies down. It stays just as it is.')
        yield 6
        g.fade(1, 4)
        yield 5
        self.say('Ash. A fire that ought to have gone out a long time ago.', 0, 5)
        yield 5.5
        self.say("Somebody has put a blanket over you. It isn't yours.", 0, 5)
        yield 6
        yield self.credits(None)
        self.finish()

    # ── (b) let it pass ────────────────────────────────────────────────────────────────────
    def end_pass(self):
        g, st = self.g, self.g.st
        self.pit_to = 32
        g.snd.play('bow_draw', 1.0)
        yield 1.6
        g.snd.play('bow_release', 1.0)
        g.snd.play('namue_scream', 1.0)
        self.white = 1.0
        self.pos = list(self.pos_to)
        g.shake(.9)
        for _ in range(60):
            g.parts.emit((self.pos[0], self.pos[1], self.pos[2] + 1), (random.uniform(-.6, .6), random.uniform(14, 34), random.uniform(1, 5)), (1, .97, .9), .12, 2.2, 0, .3, 1)
        self.say('The string goes home. It is a long note. It has a word in it, and the word is your name.', -84, 6)
        yield 6
        self.hang()
        if g.area.ecl:
            g.area.ecl.removeNode()
            g.area.ecl = None
        g.snd.play('tick', 1.0, .5)
        self.say('The fifth minute.', -84, 4)
        self.goal = .45
        g.snd.music('dawn', 6)
        yield 11
        self.say('The sixth.', -84, 4)
        self.goal = .8
        yield 9
        self.goal = 1.0
        g.r.flash_light((self.pos[0], 10, self.pos[2] + 20), 70, (1.6, 1.3, .8), 4)
        self.say('The seventh.', -84, 4)
        yield 7
        self.pit_to = 4
        self.crowd(['oshemi_grey', 'other', 'half', 'tobaru', 'sopemaru'], 26, tint=1.25)
        self.say('They get up. It takes some of them a while to remember how.', -84, 6)
        yield 8
        self.say('Nobody cheers. Somebody asks, quite politely, what day it is.', -84, 6)
        yield 8
        self.say('He is still kneeling. He has his hat over his eyes. After a time you go and stand where your shadow will fall on him.', -84, 8)
        yield 9
        if st.has('pair_ending'):
            self.say('Up at the temple two grey people are arguing about a ladder.', -84, 6)
            yield 7
        yield self.credits('pass')
        self.finish()

    # ── (c) hand it on ─────────────────────────────────────────────────────────────────────
    def end_remainder(self):
        g = self.g
        self.pit_to = 6
        g.snd.music('dawn', 6)
        yield 1
        self.say('You do not draw the bow, and you do not put down the lamp.', -84, 5)
        yield 5.5
        self.say('"There is a bit left over," you tell him. "There always was. You wrote it down as nothing."', -84, 6)
        yield 7
        self.say('Seven to the one who is walking ahead.', -84, 4)
        g.snd.play('lullaby_note', .9, .8)
        self.goal = .16
        yield 4.2
        self.say('Three to the one behind you, and below.', -84, 4)
        g.snd.play('lullaby_note', .9, .95)
        self.goal = .28
        yield 4.2
        self.say('Five to the one straight down.', -84, 4)
        g.snd.play('lullaby_note', .9, 1.07)
        self.goal = .42
        yield 4.2
        self.say('And one to the one who is furthest, and lowest, and takes up the least room.', -84, 5)
        g.snd.play('lullaby_note', .9, 1.2)
        self.goal = .5
        self.pit_to = 24
        self.hang()
        if g.area.ecl:
            g.area.ecl.removeNode()
            g.area.ecl = None
        yield 7
        self.say('And they hand on what they cannot hold. And those do. And those do.', -84, 6)
        self.crowd(['oshemi_grey', 'oshemi', 'tobaru', 'other', 'half', 'kaseko'], 34, tint=1.1)
        self.goal = .8
        yield 8
        self.pit_to = 4
        self.say('Not one of them is bright. You can see every single face.', -84, 6)
        yield 8
        self.say('A woman comes up the beach with wet hair, looking for somebody about so high, and stops, and holds her hand a good deal higher.', -84, 9)
        self.goal = 1.0
        g.snd.play('lullaby', .8)
        yield 10
        self.say('Nobody was anybody\'s darkness. The sky, when it opens, hardly makes a difference.', -84, 7)
        yield 8
        yield self.credits('remainder')
        self.finish()

    # ── who they were ──────────────────────────────────────────────────────────────────────
    def credits(self, kind):
        st = self.g.st
        B = [('THE LAST DITHER', 'ember'), ('', 'dim'), ('', 'dim')]
        if kind and st.names:
            if kind == 'pass':
                B += [('These did not get up, because you had already been past them:', 'dim'), ('', 'dim')]
            else:
                B += [('These had been thrown out, and were handed back:', 'dim'), ('', 'dim')]
            for n, w in st.names[:80]:
                B += [(f'{n}, who {w}', 'bone')]
            if len(st.names) > 80:
                B += [(f'and {len(st.names) - 80} more', 'dim')]
        elif kind:
            B += [('Everyone got up. Everyone. You had walked the whole way with your weapon down among them.', 'bone')]
        else:
            B += [('Nobody is dead. We are told this.', 'dim'), ('They are only dark.', 'dim')]
        h = int(st.time)
        B += [('', 'dim')] * 3 + [('The Keepers', 'ember'), ('', 'dim'), ('Fifteen, Basaru, who held a door', 'bone'), ('Eleven, who was crossed out', 'bone'), ('Eight, twice', 'bone'), ('Four, Nagai, who asked for a little more', 'bone'),
                                  ('Three, Sen, ' + ('who looked left' if st.has('three_ally') else 'who was right' if st.has('three_spared') else 'who told you, and was right'), 'bone'), ('Two, who drew it', 'bone'),
                                  ('One, Namue, ' + ('who was held' if st.has('namue_kept') else 'who waited'), 'bone'), ('Nought, Iri', 'bone')]
        B += [('', 'dim')] * 2 + [(f'You were out {st.deaths} times.' if st.deaths else 'You never once went out.', 'dim'), (f'You turned {self.g.stats["parried"]} blows with an open hand.', 'dim'), (f'It took {h // 3600} hours and {h % 3600 // 60} minutes.', 'dim'),
                                  ('The eclipse took seven.', 'dim')]
        B += [('', 'dim')] * 3 + [('Drawn, dithered and played by', 'dim'), ('Omdeep Borkar', 'bone'), ('', 'dim'), ('Thank you for carrying it this far.', 'ember')]
        if kind != 'remainder':
            B += [('', 'dim')] * 2 + [('(There was some left over.)', 'faint')]
        return self.roll(B) + 1

    def finish(self):
        g, st = self.g, self.g.st
        st.ending = self.kind
        e = st.flags.setdefault('endings', [])
        if self.kind not in e:
            e.append(self.kind)
        st.set('ending_seen')
        st.hearth = 'valley:pier'
        g.mode = 'play'
        g.save()

        def go():
            self.remove()
            g.finale = None
            g.cam_script = None
            g.script = None
            g.script_stack = []
            g.p.vmodel.root.show()
            g.r.set_fx(white=0, colour=0, levels=7.0)
            g.to_title()
        g.fade(1, 3, go)

    def remove(self):
        for q in self.people:
            q[0].remove()
        for ln in self.lines:
            ln[0].remove()
        self.lines, self.people = [], []
        if self.scroll:
            self.scroll[0].remove()
            self.scroll = None
