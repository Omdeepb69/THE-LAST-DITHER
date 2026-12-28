"""
foes.py  -  The people of the dark, and what they do about you.

Every attack is either LIT (a white glint: it can be turned aside with the open hand) or DARK
(a wine-red glint: it goes through the hand; be somewhere else).
"""
import math
import random

from panda3d.core import Vec3, Vec4

from .fx import ASH, BONEC, ICHOR, INKC, LIGHTC, SPARK, Blast, Mark, Pop, Ring, Shot
from .gfx import Sheet, Sprite

PPU = 47.0                       # sprite pixels per world unit


def A(n, wind, act, rec, dmg, reach, arc=80, kind='lit', lunge=0.0, near=0.0, far=None, w=1.0, post=10, cd=0.0, then=None, shot=None, hop=0.0, fn=None, track=1.0, anim=None):
    return dict(n=n, wind=wind, act=act, rec=rec, dmg=dmg, reach=reach, arc=arc, kind=kind, lunge=lunge, near=near, far=far if far is not None else reach + lunge * .8, w=w,
                post=post, cd=cd, then=then, shot=shot, hop=hop, fn=fn, track=track, anim=anim)


KINDS = {
    'wickman': dict(name='Wickman', hp=78, post=60, speed=3.0, grain=22, tint=1.0, voice='stone', attacks=[
        A(1, .72, .14, .8, 24, 3.0, lunge=1.6), A(2, .55, .16, .65, 18, 3.1, 120, lunge=1.0, then=1, w=1.3), A(3, .5, .12, .7, 20, 3.6, 40, lunge=2.6, near=2.2)]),
    'half': dict(name='Half', hp=52, post=38, speed=3.7, grain=16, tint=1.15, voice='wet', attacks=[
        A(1, .42, .12, .55, 15, 2.4, 100, lunge=1.6, w=1.4), A(2, .7, .14, .8, 25, 2.5, 60, 'dark', lunge=3.4, near=1.5), A(1, .3, .12, .5, 12, 2.4, 100, lunge=1.2, then=0, w=.8)]),
    'gatepost': dict(name='Gatepost', hp=120, post=85, speed=2.2, grain=38, tint=1.0, voice='stone', shield=True, attacks=[
        A(1, .62, .14, .75, 21, 3.7, 40, lunge=2.0), A(2, .8, .18, .9, 23, 3.5, 130), A(1, .9, .16, 1.0, 28, 3.2, 90, 'dark', lunge=5.0, near=2.5, w=.8, anim='guard', post=25)]),
    'cantor': dict(name='Cantor', hp=56, post=36, speed=2.4, grain=30, tint=1.3, voice='choir', keep=9.5, attacks=[
        A(1, .5, .14, .7, 14, 2.3, 100, w=.6), A(0, 1.0, .1, 1.1, 18, 22, 360, near=3.5, shot='note', cd=2.6, anim='cast', w=2)]),
    'quillman': dict(name='Quillman', hp=60, post=40, speed=3.4, grain=28, tint=1.7, voice='paper', keep=8.0, attacks=[
        A(2, .4, .12, .5, 16, 2.4, 100, w=.8), A(1, .62, .1, .7, 15, 20, 360, near=3.0, shot='quill', cd=1.8, w=2, anim='wind1')]),
    'folded': dict(name='Folded', hp=62, post=44, speed=4.0, grain=26, tint=1.0, voice='paper', attacks=[
        A(1, .45, .12, .5, 19, 2.9, 120, lunge=1.8, w=1.2), A(2, .55, .14, .6, 24, 3.0, 60, lunge=2.4), A(3, .38, .1, .6, 18, 3.3, 34, lunge=4.0, near=2.5)]),
    'afterimage': dict(name='Afterimage', hp=70, post=30, speed=7.4, grain=34, tint=1.0, voice='none', attacks=[A(1, .3, .12, .9, 34, 2.2, 120, 'dark')]),
    'sunstruck': dict(name='Sunstruck', hp=175, post=105, speed=2.3, grain=90, tint=1.05, voice='giant', radius=1.0, elite=True, attacks=[
        A(1, 1.05, .16, 1.2, 25, 4.0, 110, lunge=1.6, post=26, fn='slam'), A(2, .85, .2, 1.05, 20, 4.4, 160, lunge=1.0, post=20), A(1, 1.15, .1, 1.0, 20, 18, 360, 'dark', near=5, cd=5, fn='noon', anim='cast')]),
    'tickman': dict(name='Tickman', hp=84, post=56, speed=3.2, grain=36, tint=1.0, voice='tick', attacks=[
        A(1, .5, .12, .5, 24, 3.4, 60, lunge=1.8), A(2, .5, .14, .5, 21, 3.5, 130, lunge=1.0, then=0), A(3, .5, .1, .5, 22, 3.8, 34, lunge=3.0, near=2.5)]),
    'hound': dict(name='Lampless Hound', hp=38, post=24, speed=6.6, grain=14, tint=1.5, voice='hound', height=1.3, attacks=[
        A(1, .42, .2, .8, 17, 2.0, 70, lunge=5.2, near=1.5, far=6.5), A(1, .34, .14, .7, 13, 2.0, 80, lunge=1.0, w=.7)]),
    'inkling': dict(name='Inkling', hp=48, post=30, speed=2.7, grain=18, tint=2.2, voice='wet', attacks=[
        A(1, .6, .14, .7, 20, 2.6, 110, 'dark', lunge=1.6), A(1, .45, .12, .6, 14, 2.5, 100, lunge=1.0)]),
    'moth': dict(name='Lamp Moths', hp=9, post=5, speed=5.0, grain=3, tint=1.0, voice='flutter', height=.8, flyer=True, attacks=[A(1, .2, .1, .7, 5, 1.2, 180)]),
    'other': dict(name='Other Dither', hp=140, post=70, speed=4.6, grain=70, tint=1.5, voice='human', duel=True, elite=True, attacks=[
        A(1, .36, .12, .34, 17, 3.2, 110, lunge=2.0, then=1, w=1.4), A(2, .46, .13, .55, 23, 3.3, 60, lunge=2.0), A(3, .34, .1, .5, 23, 4.0, 34, lunge=4.4, near=2.5), A(3, .62, .1, .7, 30, 4.4, 34, 'dark', lunge=6.0, near=3)]),
    'shade': dict(name='Your Dark', hp=70, post=40, speed=4.0, grain=0, tint=2.4, voice='wet', attacks=[
        A(1, .42, .12, .5, 14, 3.0, 110, lunge=1.8), A(2, .56, .13, .7, 20, 3.1, 60, lunge=1.6), A(3, .5, .1, .6, 18, 3.8, 34, 'dark', lunge=4.0, near=2.5)]),
}

_glint = {}


class Foe:
    sheet_name = None
    boss = False
    unlockable = False

    def __init__(self, g, kind, x, z, y=None, yaw=None, asleep=False, uid=None, patrol=None, elite=False, **over):
        self.g, self.kind = g, kind
        d = dict(KINDS[kind], **over)
        self.d = d
        self.x, self.z = x, z
        self.y = g.lv.floor_at(x, z, 999 if y is None else y + .5)
        self.home = (self.x, self.y, self.z)
        self.uid = uid
        self.name = d['name']
        k = g.tier
        self.max_hp = self.hp = d['hp'] * k['hp'] * (1.6 if elite else 1)
        self.power = k['dmg']
        self.max_post = d['post'] * (1 + (k['hp'] - 1) * .35) * (1.3 if elite else 1)
        self.post = 0.0
        self.post_wait = 0.0
        self.grain = int(d['grain'] * k['grain'] * (2.2 if elite else 1))
        self.elite = elite or d.get('elite')
        self.sheet = Sheet.get(d.get('sheet', kind))
        self.size = self.sheet.fh / PPU * d.get('scale', 1.0) * (1.18 if elite else 1)
        self.height = d.get('height', 2.1) * d.get('scale', 1) * (1.18 if elite else 1)
        self.radius = d.get('radius', .5)
        t = d['tint']
        self.sp = Sprite(g.r, self.sheet, (x, self.y, z), self.size, tint=(t, t, t))
        self.shadow = Mark(g, 'blob', x, self.y, z, self.radius * 1.25, 9e9)
        self.shadow.max = 9e9
        self.yaw = random.uniform(0, 360) if yaw is None else yaw
        self.state = 'sleep' if asleep else 'idle'
        self.t = 0.0
        self.cd = {}
        self.atk = None
        self.broken = 0.0
        self.alive = True
        self.dying = None
        self.solid = True
        self.vx = self.vz = 0.0
        self.vy = 0.0
        self.flash_t = 0.0
        self.strafe = random.choice((-1, 1))
        self.think = random.uniform(0, .4)
        self.alert_t = 0.0
        self.patrol = patrol
        self.pi = 0
        self.last_seen = 0.0
        self.shot_n = 0
        self.fold = 1.0
        self.fold_t = 0.0
        self.glinted = False
        self.voice_t = random.uniform(2, 8)
        self.hurt_mult = 1.0
        self.lost = 0.0
        self.peace = False
        self.open_t = 0.0                    # its blow was turned: wide open
        self.chain, self.chain_t, self.steady = 0, 0.0, 0.0      # nobody can be held for ever
        self.jolt, self.jolt_x = 0.0, 0

    # ── queries ────────────────────────────────────────────────────────────────────────────
    def centre(self):
        return Vec3(self.x, self.y + min(self.height * .55, 2.6), self.z)

    def touch(self, p, r):
        return (p.x - self.x) ** 2 + (p.z - self.z) ** 2 < (self.radius + r) ** 2 and self.y - .3 < p.y < self.y + self.height + .3 and not self.intangible()

    def unaware(self):
        return self.state in ('idle', 'sleep', 'patrol')

    def intangible(self):
        return self.kind == 'folded' and self.fold < .3 and self.broken <= 0

    def dist(self):
        return math.hypot(self.g.p.x - self.x, self.g.p.z - self.z)

    def is_behind(self, x, z):
        a = math.radians(self.yaw)
        dx, dz = x - self.x, z - self.z
        L = math.hypot(dx, dz) or 1
        return (dx * math.sin(a) + dz * math.cos(a)) / L < -.35

    def face(self, dt, rate=6.0):
        p = self.g.p
        want = math.degrees(math.atan2(p.x - self.x, p.z - self.z))
        d = (want - self.yaw + 180) % 360 - 180
        self.yaw += d * min(1, dt * rate)
        return abs(d)

    # ── being hurt ─────────────────────────────────────────────────────────────────────────
    def hit(self, dmg, post, at, dirv, src='melee', heavy=False):
        g = self.g
        if not self.alive:
            return None
        if self.peace:
            self.provoke()
        L = math.hypot(*dirv) or 1
        dx, dz = dirv[0] / L, dirv[1] / L
        if self.d.get('shield') and self.broken <= 0 and self.state != 'stag' and src != 'art' and not self.is_behind(self.x - dx, self.z - dz) and not (self.state == 'attack' and self.atk['t'] > self.atk['wind']):
            self.add_post(post * (1.5 if heavy else .8))
            g.snd.play_at('block', self.centre(), .9, random.uniform(.8, .95), 40)
            g.parts.burst(at, 9, BONEC, 3, 3, .07, .4, 9, 1)
            self.wake()
            if self.broken <= 0:
                return 'blocked'
        crit = self.broken > 0
        sneak = self.unaware() and src != 'art'
        if crit and src == 'melee':
            dmg *= 2.6
            g.stop(.1)
            g.snd.play('crit', .9)
            g.parts.burst(at, 26, LIGHTC, 6, 6, .06, .6, 9, 1)
            g.r.flash_light(at, 9, (1.6, 1.5, 1.3), .3)
            self.broken = min(self.broken, .25)
            if 'c_tooth' in g.st.worn:
                g.p.heal(g.st.max_hp * .1)
        elif src == 'shot' and at.y > self.y + self.height * .78 and not self.boss:
            dmg *= 1.45
            g.snd.play('crit', .5, 1.3)
        dmg *= self.hurt_mult
        self.hp -= dmg
        self.flash_t = .11
        g.snd.play_at('hit_' + ('stone' if self.d['voice'] in ('stone', 'tick', 'giant') else 'paper' if self.d['voice'] == 'paper' else 'flesh'), self.centre(), .8, random.uniform(.88, 1.12), 40)
        cols = {'paper': BONEC, 'stone': BONEC, 'tick': SPARK, 'giant': LIGHTC}.get(self.d['voice'], ICHOR)
        g.parts.burst(at, 9 + int(min(14, dmg * .25)), cols, 3.2, 3.4, .06, .7, 13, 1 if cols is not ICHOR and cols is not BONEC else .25, (dx, dz), .6)
        g.add_fx(Pop(g, 'dir:assets/props/impact', at, .9 + dmg * .008, 26))
        if self.hp <= 0:
            self.die((dx, dz))
            return 'dead'
        if sneak:
            post *= 2
        self.wake()
        self.add_post(post)
        self.jolt = 1.0 if self.kind != 'gloomer' else 0.0
        self.jolt_x = 1 if dx * g.p.fwd()[1] - dz * g.p.fwd()[0] > 0 else -1
        kb = min(7, post * .2) * (.3 if self.boss or self.radius > .8 else 1)
        self.vx += dx * kb
        self.vz += dz * kb
        if self.broken <= 0 and not self.boss and not self.elite and (heavy or post >= 13 or self.state != 'attack'):
            if (self.state != 'attack' or self.atk['t'] < self.atk['wind'] * .7 or heavy) and (self.steady <= 0 or heavy):
                self.stagger(.32 + min(.3, post * .01))
                self.chain, self.chain_t = self.chain + 1, 1.6
                if self.chain >= 4:                              # enough: it sets its feet, and answers
                    self.chain, self.steady = 0, 2.4
                    self.stag_len = .16
                    self.cd.clear()
        return 'hit'

    def add_post(self, n):
        if self.broken > 0:
            return
        self.post += n
        self.post_wait = 1.7
        if self.post >= self.max_post:
            self.post = 0
            self.broken = 2.6 if not self.boss else 3.4
            self.atk = None
            self.state = 'stag'
            self.t = 0
            self.sp.play('stag', True)
            g = self.g
            g.snd.play('broken', .9)
            g.shake(.35)
            g.r.flash_light(self.centre(), 8, (1.5, 1.4, 1.2), .25)
            g.parts.burst(self.centre(), 18, LIGHTC, 5, 5, .08, .6, 9, 1)
            g.tip('broken', 'Broken. It cannot defend itself: cut now, and finish it.')
            self.on_broken()

    def on_broken(self):
        pass

    def parried(self, k=1.0):
        n = self.g.p.weapon == 'needle'
        self.open_t = 1.6
        self.add_post((30 if not self.boss else 24) * k)
        if self.broken <= 0 and not self.boss:
            self.stagger(1.15 if n else .85)
        elif self.broken <= 0 and self.atk:
            self.atk['t'] = self.atk['wind'] + self.atk['act']

    def stagger(self, t):
        self.atk = None
        self.state = 'stag'
        self.t = 0
        self.stag_len = t
        self.sp.play('stag', True)

    def pull(self, x, z):
        if self.boss or self.radius > .8:
            return
        self.x, self.z = self.g.lv.slide(self.x, self.z, self.y, x - self.x, z - self.z, self.radius)

    def wake(self, loud=True):
        if self.unaware():
            self.state = 'chase'
            self.t = 0
            self.alert_t = 0
            if loud:
                self.g.snd.play_at({'hound': 'growl', 'paper': 'paper_rustle', 'wet': 'gloomer_wake', 'tick': 'tick', 'choir': 'choir_hit', 'giant': 'giant'}.get(self.d['voice'], 'alert'), self.centre(), .7, random.uniform(.9, 1.1), 40)
            for f in self.g.foes:                       # the ones beside it hear
                if f is not self and f.alive and f.unaware() and not f.peace and f.state != 'sleep' and abs(f.x - self.x) + abs(f.z - self.z) < 9 and abs(f.y - self.y) < 3:
                    f.state = 'chase'
                    f.t = -.4

    def provoke(self):
        self.peace = False

    def die(self, dirv=(0, 0)):
        g = self.g
        self.alive = False
        self.hp = 0
        self.dying = 0.0
        self.atk = None
        self.solid = False
        self.sp.play('stag', True)
        self.vx, self.vz = dirv[0] * 5, dirv[1] * 5
        g.snd.play_at('foe_death', self.centre(), .8, random.uniform(.85, 1.15), 45)
        g.on_foe_dead(self)

    # ── every frame ────────────────────────────────────────────────────────────────────────
    def update(self, dt):
        g = self.g
        if self.dying is not None:
            return self.decay(dt)
        if g.lv is None:
            return True
        d = self.dist()
        if d > 46 and self.unaware() and not self.boss:
            self.sp.show(False)
            self.shadow.np.hide()
            return True
        self.sp.show()
        self.shadow.np.show()
        self.t += dt
        self.flash_t -= dt
        self.open_t -= dt
        self.steady -= dt
        self.chain_t -= dt
        if self.chain_t <= 0:
            self.chain = 0
        for k in list(self.cd):
            self.cd[k] -= dt
            if self.cd[k] <= 0:
                del self.cd[k]
        if self.post_wait > 0:
            self.post_wait -= dt
        elif self.post > 0:
            self.post = max(0, self.post - self.max_post * .16 * dt)
        if self.broken > 0:
            self.broken -= dt
            if self.broken <= 0:
                self.state = 'chase'
                self.recovered()
        elif self.peace:
            self.be_peaceful(dt, d)
        else:
            getattr(self, 's_' + self.state)(dt, d)
        self.physics(dt)
        self.show(dt)
        return True

    def recovered(self):
        pass

    def be_peaceful(self, dt, d):
        if d < 12:
            self.face(dt, 3)
        self.sp.play('idle')

    def notice(self, d):
        """Can it tell you are there?"""
        g = self.g
        r = self.d.get('sense', 15.0)
        if g.p.lantern:
            r *= 1.35
        if self.state == 'sleep':
            r = self.d.get('sleep_sense', 5.0) * (1.7 if g.p.lantern else 1) * (.55 if 'c_moth' in g.st.worn else 1)
            return d < r and abs(g.p.y - self.y) < 3
        if d > r or abs(g.p.y - self.y) > 6:
            return False
        a = math.radians(self.yaw)
        c = ((g.p.x - self.x) * math.sin(a) + (g.p.z - self.z) * math.cos(a)) / max(d, .1)
        if c < .1 and d > 3.2 and not g.heard(self.x, self.z):
            return False
        return g.lv.sees(self.x, self.y + 1.4, self.z, g.p.x, g.p.y + 1.3, g.p.z)

    def s_sleep(self, dt, d):
        self.sp.play(self.d.get('sleep_anim', 'kneel'))
        if self.t > .2:
            self.t = 0
            if self.notice(d):
                self.wake()

    def s_idle(self, dt, d):
        self.sp.play('idle')
        self.think -= dt
        if self.patrol:
            self.state = 'patrol'
        if self.think <= 0:
            self.think = .15
            if self.notice(d):
                self.alert_t += .15 * (2.2 if d < 7 else 1)
                if self.alert_t > .4:
                    self.wake()
            else:
                self.alert_t = max(0, self.alert_t - .1)

    def s_patrol(self, dt, d):
        px, pz = self.patrol[self.pi]
        L = math.hypot(px - self.x, pz - self.z)
        if L < .8:
            self.pi = (self.pi + 1) % len(self.patrol)
        else:
            self.yaw += ((math.degrees(math.atan2(px - self.x, pz - self.z)) - self.yaw + 180) % 360 - 180) * min(1, dt * 4)
            self.walk((px - self.x) / L, (pz - self.z) / L, 1.4)
        self.sp.play('walk', speed=.7)
        self.think -= dt
        if self.think <= 0:
            self.think = .15
            if self.notice(d):
                self.alert_t += .15 * (2.2 if d < 7 else 1)
                if self.alert_t > .4:
                    self.wake()

    def walk(self, dx, dz, speed):
        k = .22
        self.vx += (dx * speed - self.vx) * k
        self.vz += (dz * speed - self.vz) * k

    def toward(self, d):
        """Direction to the player: straight if visible, else along the flow field."""
        p, lv = self.g.p, self.g.lv
        if d < 14 and abs(p.y - self.y) < 1.2 and lv.sees(self.x, self.y + .9, self.z, p.x, p.y + .9, p.z):
            return (p.x - self.x) / max(d, .1), (p.z - self.z) / max(d, .1)
        s = lv.steer(self.x, self.z)
        if s:
            return s
        return (p.x - self.x) / max(d, .1), (p.z - self.z) / max(d, .1)

    def s_chase(self, dt, d):
        g = self.g
        if g.p.dead or g.mode == 'scene':
            self.sp.play('idle')
            return
        leash = self.d.get('leash', 34)
        if math.hypot(self.x - self.home[0], self.z - self.home[2]) > leash and d > 8 and not self.boss:
            self.state = 'home'
            return
        g.want_nav = True
        self.face(dt)
        self.think -= dt
        a = self.choose(d) if self.think <= 0 else None
        if self.think <= 0:
            self.think = .1
        if a is not None:
            self.begin(a)
            return
        keep = self.d.get('keep')
        sp = self.d['speed']
        if keep and d < keep - 1.5 and g.lv.sees(self.x, self.y + 1, self.z, g.p.x, g.p.y + 1, g.p.z):
            dx, dz = (self.x - g.p.x) / max(d, .1), (self.z - g.p.z) / max(d, .1)
            self.walk(dx * .8 + dz * self.strafe * .5, dz * .8 - dx * self.strafe * .5, sp * .85)
            self.sp.play('walk')
            return
        hold = keep or (2.3 + self.radius if g.has_token(self) else 5.2)
        if d > hold:
            dx, dz = self.toward(d)
            self.walk(dx, dz, sp * (1 if d < 11 else 1.25))
            self.sp.play('walk')
        else:                                                 # circle, waiting its turn
            dx, dz = (g.p.x - self.x) / max(d, .1), (g.p.z - self.z) / max(d, .1)
            if random.random() < dt * .5:
                self.strafe *= -1
            q = -.25 if d < hold - 1 else 0
            self.walk(-dz * self.strafe + dx * q, dx * self.strafe + dz * q, sp * .5)
            self.sp.play('walk', speed=.7)

    def s_home(self, dt, d):
        hx, hy, hz = self.home
        L = math.hypot(hx - self.x, hz - self.z)
        if d < 7:
            self.state = 'chase'
            return
        if L < 1 or self.t > 25:
            if L >= 1:
                self.x, self.y, self.z = self.home
            self.state = 'idle'
            self.hp = min(self.max_hp, self.hp + self.max_hp * .3)
            return
        self.walk((hx - self.x) / L, (hz - self.z) / L, self.d['speed'] * .8)
        self.yaw = math.degrees(math.atan2(hx - self.x, hz - self.z))
        self.sp.play('walk')

    def s_stag(self, dt, d):
        if self.t > getattr(self, 'stag_len', .4):
            self.state = 'chase'
            self.think = .1

    # ── attacking ──────────────────────────────────────────────────────────────────────────
    def choose(self, d):
        g = self.g
        opts = []
        see = None
        for i, a in enumerate(self.d['attacks']):
            if i in self.cd or d < a['near'] or d > a['far'] or a['w'] <= 0:
                continue
            if a['shot'] or a['far'] > 5:
                if see is None:
                    see = g.lv.sees(self.x, self.y + 1.3, self.z, g.p.x, g.p.y + 1.2, g.p.z)
                if not see:
                    continue
            elif abs(g.p.y - self.y) > 2.2:
                continue
            opts.append((i, a['w']))
        if not opts:
            return None
        if not g.take_token(self, any(self.d['attacks'][i]['shot'] for i, _ in opts)):
            return None
        return random.choices([o[0] for o in opts], [o[1] for o in opts])[0]

    def begin(self, i):
        a = dict(self.d['attacks'][i], i=i, t=0.0, done=False, glint=False)
        self.atk = a
        self.state = 'attack'
        self.t = 0
        if a['cd']:
            self.cd[i] = a['cd'] + a['wind'] + a['rec']
        self.on_begin(a)

    def on_begin(self, a):
        pass

    def glint(self, a):
        """The promise of a blow: white can be turned, wine cannot."""
        g = self.g
        dark = a['kind'] == 'dark'
        h = self.y + min(self.height * .8, 3.6)
        k = math.radians(self.yaw)
        pos = (self.x + math.sin(k) * (self.radius + .3), h, self.z + math.cos(k) * (self.radius + .3))
        g.add_fx(Pop(g, 'dir:assets/props/glint', pos, 1.7 if not dark else 2.2, 20, tint=(1, 1, 1) if not dark else (.85, .06, .2)))
        g.snd.play_at('tell_dark' if dark else 'tell_lit', self.centre(), .75, 1, 40)
        if dark:
            g.r.flash_light(pos, 5, (.9, .05, .15), .3)

    def s_attack(self, dt, d):
        a, g = self.atk, self.g
        if a is None:
            self.state = 'chase'
            return
        n = a['n']
        t0 = a['t']
        a['t'] += dt
        t = a['t']
        if t < a['wind']:
            self.face(dt, 7 * a['track'] * (1 if t < a['wind'] * .8 else .3))
            self.sp.play(a['anim'] or f'wind{n}')
            self.sp.set_frame(t / a['wind'])
            if not a['glint'] and t > a['wind'] - .36:
                a['glint'] = True
                self.glint(a)
            if a['hop'] and t > a['wind'] * .5:
                pass
        elif t < a['wind'] + a['act']:
            if t0 < a['wind']:
                self.sp.play(f'hit{n}' if n else a['anim'] or 'cast')
                g.snd.play_at('whoosh_heavy' if a['dmg'] > 28 else 'whoosh', self.centre(), .6, random.uniform(.8, .95), 30)
                if a['shot']:
                    self.shoot(a)
                    a['done'] = True
                if a['fn']:
                    getattr(self, 'f_' + a['fn'])(a)
            if n:
                self.sp.set_frame((t - a['wind']) / (a['act'] + a['rec'] * .35))
            if a['lunge']:
                k = math.radians(self.yaw)
                if d > self.radius + .9:
                    v = a['lunge'] / a['act']
                    self.x, self.z = g.lv.slide(self.x, self.z, self.y, math.sin(k) * v * dt, math.cos(k) * v * dt, self.radius)
            if not a['done']:
                self.swing(a, d)
            if self.atk is not a:                    # turned aside, or the fight just ended
                return
        else:
            if n:
                self.sp.set_frame((t - a['wind']) / (a['act'] + a['rec'] * .8))
            if t > a['wind'] + a['act'] + a['rec']:
                then = a['then']
                self.atk = None
                self.state = 'chase'
                self.think = random.uniform(.05, .5) * g.tier['calm']
                if then is not None and d < 5 and random.random() < .6:
                    self.begin(then)

    def swing(self, a, d):
        p = self.g.p
        if d > a['reach'] + .3 or abs(p.y - self.y) > 2.4 + self.height * .2:
            return
        k = math.radians(self.yaw)
        c = ((p.x - self.x) * math.sin(k) + (p.z - self.z) * math.cos(k)) / max(d, .1)
        if d > .9 and c < math.cos(math.radians(a['arc'] / 2 + 8)):
            return
        a['done'] = True
        p.hurt(a['dmg'] * self.power, a['kind'], Vec3(self.x, self.y + 1, self.z), a['post'], foe=self)

    def shoot(self, a):
        g = self.g
        src = Vec3(self.x, self.y + min(1.7, self.height * .75), self.z)
        aim = g.p.eye() - Vec3(0, .5, 0) - src
        aim.normalize()
        if a['shot'] == 'note':                              # a held note: slow, it leans toward you
            for k in (-1, 0, 1):
                an = math.radians(k * 24)
                v = Vec3(aim.x * math.cos(an) - aim.z * math.sin(an), aim.y, aim.x * math.sin(an) + aim.z * math.cos(an))
                g.add_shot(Shot(g, 'dir:assets/props/orb_lit', src, v * 7.5, a['dmg'] * self.power, 'lit', .7, 5, home=.9, trail=LIGHTC, owner=self))
            g.snd.play_at('choir_hit', src, .8, random.uniform(.9, 1.1), 50)
        elif a['shot'] == 'quill':
            for k in range(3):
                g.after(k * .13, lambda s=self: s.alive and s.broken <= 0 and s._quill(a))
        elif a['shot'] == 'dark':
            g.add_shot(Shot(g, 'dir:assets/props/orb_dark', src, aim * 9, a['dmg'] * self.power, 'dark', .8, 5, home=.6, trail=ICHOR, owner=self))

    def _quill(self, a):
        g = self.g
        src = Vec3(self.x, self.y + 1.5, self.z)
        aim = g.p.eye() - Vec3(0, .5, 0) + Vec3(g.p.vx, 0, g.p.vz) * .18 - src
        aim.normalize()
        g.add_shot(Shot(g, 'img:assets/props/quill.png', src, aim * 17, a['dmg'] * self.power * .75, 'lit', .7, 3, owner=self, hit_r=.35))
        g.snd.play_at('whoosh', src, .5, 1.4, 35)

    def f_slam(self, a):
        g = self.g
        k = math.radians(self.yaw)
        x, z = self.x + math.sin(k) * 2.6, self.z + math.cos(k) * 2.6
        g.shake(.5)
        g.snd.play_at('slam', self.centre(), .9, .9, 50)
        g.parts.burst((x, self.y + .2, z), 20, BONEC, 5, 6, .16, .7, 12, 0)
        g.add_fx(Ring(g, x, self.y, z, 8, 7.5, a['dmg'] * .5 * self.power, 'dark'))

    def f_noon(self, a):
        g = self.g
        for k in range(5):
            r, an = (0, 0) if k == 0 else (random.uniform(1.5, 4.5), random.uniform(0, math.tau))
            g.add_fx(Blast(g, g.p.x + math.cos(an) * r, g.p.z + math.sin(an) * r, 1.8, .75 + k * .16, a['dmg'] * self.power, 'ember', col=SPARK))

    # ── body ───────────────────────────────────────────────────────────────────────────────
    def physics(self, dt):
        lv = self.g.lv
        if abs(self.vx) + abs(self.vz) > .02:
            nx, nz = lv.slide(self.x, self.z, self.y, self.vx * dt, self.vz * dt, min(self.radius, .8))
            f = lv.floor_at(nx, nz, self.y)
            if f > self.y - 1.7 or self.d.get('flyer'):              # nobody walks off a ledge by accident
                self.x, self.z = nx, nz
            else:
                self.vx = self.vz = 0
                self.strafe *= -1
        fr = max(0, 1 - dt * 8)
        self.vx *= fr
        self.vz *= fr
        f = lv.floor_at(self.x, self.z, self.y)
        if self.y > f + .05:
            self.vy -= 22 * dt
            self.y = max(f, self.y + self.vy * dt)
        else:
            self.y += (f - self.y) * min(1, dt * 14)
            self.vy = 0
        for o in self.g.foes:
            if o is not self and o.alive and o.solid and self.solid:
                dx, dz = self.x - o.x, self.z - o.z
                r = self.radius + o.radius
                q = dx * dx + dz * dz
                if q < r * r and q > 1e-4 and not self.boss:
                    q = math.sqrt(q)
                    nx, nz = self.x + dx / q * (r - q) * .5, self.z + dz / q * (r - q) * .5
                    if lv.free(nx, nz, self.y, .3):
                        self.x, self.z = nx, nz

    def show(self, dt):
        s, g = self.sp, self.g
        L = g.lv.light_at(self.x, self.z)
        back = self.unaware() and self.is_behind(g.p.x, g.p.z)
        if back and s.anim in ('idle', 'walk') and 'b' + s.anim in s.sheet.anims:
            s.play('b' + s.anim)
        s.tick(dt)
        jx = random.uniform(-.05, .05) if self.flash_t > .04 else 0
        s.pos = Vec3(self.x + jx, self.y, self.z)
        if self.jolt > 0:                                       # knocked out of shape, and back
            self.jolt = max(0.0, self.jolt - dt * 5.5)
            q = self.jolt ** 2 * (.5 if self.boss else 1)
            fx, fz = g.p.fwd()
            s.pos += Vec3(fz, 0, -fx) * (self.jolt_x * .34 * q)
            s.squash(1 + .16 * q, 1 - .13 * q)
        s._place()
        f = self.flash_t > 0
        if f or getattr(self, '_wasf', False) or self.broken > 0:
            s.flash(1, 1, 1, .75) if f else s.flash(1, .8, .5, .25 + .2 * math.sin(self.t * 18)) if self.broken > 0 else s.flash(0, 0, 0, 0)
        self._wasf = f or self.broken > 0
        if self.t % .3 < dt:
            s.set(local_l=Vec3(float(L[0]), float(L[1]), float(L[2])))
        self.shadow.np.setPos(self.x, self.y + .06, self.z)

    def decay(self, dt):
        self.dying += dt
        t = self.dying
        g = self.g
        if t < .5:
            self.x, self.z = g.lv.slide(self.x, self.z, self.y, self.vx * dt, self.vz * dt, .3)
            self.vx *= 1 - dt * 5
            self.vz *= 1 - dt * 5
            w = math.sin(t * 55) * (.5 - t) * .3
            self.sp.squash(1 + w, 1 - w)
        k = max(0, (t - .3) / 1.1)
        self.sp.move(self.x, self.y, self.z)
        self.sp.flash(1, 1, 1, .8 if t < .08 else 0)
        self.sp.set(dissolve=min(1.05, k * 1.05))
        if random.random() < dt * 34 and k < 1:
            g.parts.emit((self.x + random.uniform(-.5, .5), self.y + random.uniform(.2, self.height * .9), self.z + random.uniform(-.3, .3)), (random.uniform(-.4, .4), random.uniform(1, 2.4), random.uniform(-.4, .4)), random.choice(ASH + SPARK[:1]), .1, 1.1, -.4)
        if k >= 1:
            self.remove()
            return False
        return True

    def remove(self):
        self.sp.remove()
        self.shadow.remove()


# ── those who follow other rules ────────────────────────────────────────────────────────────
class Gloomer(Foe):
    """The dark ones of the Valley.  One arrow is enough.  Afterwards, think about that.
    If it gets hold of you, it is the last thing you see for a while, and then it is gone."""

    def __init__(self, g, x, z, **k):
        KINDS['gloomer'] = dict(name='Gloomer', hp=30, post=14, speed=4.3, grain=12, tint=1.0, voice='wet', height=.95, scale=2.0, radius=.7, sheet='gloomer', attacks=[
            A(1, .55, .2, .9, 24, 2.3, 90, 'lit', lunge=4.0, far=5.0)], sleep_anim='sleep', sleep_sense=12.0, leash=26)
        super().__init__(g, 'gloomer', x, z, asleep=True, **k)
        self.sp.move(self.x, self.y, self.z)
        self.sp.lift = -.55                                      # the drawing has empty paper under it: put it on the ground
        self.sp.set(glow=1.0, edge_hot=Vec3(.82, .12, .24), edge_cold=Vec3(.12, 0, .04))   # its own black, whatever the light; it burns in wine, not in fire
        self.caught = False

    def s_sleep(self, dt, d):
        self.sp.play('sleep')
        if self.t > .2:
            self.t = 0
            if self.notice(d):
                self.wake()
                self.state = 'rise'
                self.sp.play('transform', True)

    def s_rise(self, dt, d):
        self.face(dt)
        if self.t > .85:
            self.state = 'chase'

    def unaware(self):
        return self.state in ('sleep', 'idle')

    def s_idle(self, dt, d):
        self.state = 'sleep'

    def s_attack(self, dt, d):
        super().s_attack(dt, d)
        self.sp.play('attack')
        a = self.atk
        if a:
            w = math.sin(self.t * 40) * .12 if a['t'] < a['wind'] else 0
            self.sp.squash(1 + w, 1 - w + (.25 if a['wind'] < a['t'] < a['wind'] + .3 else 0))
        else:
            self.sp.squash(1, 1)

    def s_chase(self, dt, d):
        """Straight at you, along the ground.  It does not circle and it does not wait its turn."""
        self.sp.play('attack')
        if self.g.p.dead or self.g.mode == 'scene':
            return
        self.g.want_nav = True
        self.face(dt)
        self.think -= dt
        hx, _, hz = self.home
        if d > 25 or math.hypot(hx - self.x, hz - self.z) > 34:
            self.state = 'home'
            self.t = 0
            return
        if self.think <= 0 and d < 3.6 and abs(self.g.p.y - self.y) < 2.2:
            self.begin(0)
            return
        if d > 1.5:
            dx, dz = self.toward(d)
            self.walk(dx, dz, self.d['speed'])

    def die(self, dirv=(0, 0)):
        super().die(dirv)
        g = self.g
        g.snd.play_at('gloomer_death', self.centre(), 1.0, random.uniform(.92, 1.05), 70)
        g.parts.burst(self.centre(), 26, ICHOR, 4, 6, .13, 1.2, 14, .3, dirv)
        g.gloomer_unmade(self)

    def swing(self, a, d):
        n = self.g.stats['hit']
        super().swing(a, d)
        if a['done'] and self.g.stats['hit'] > n:             # not turned, not dodged: it has you
            self.caught = True
            self.alive = self.solid = False
            self.atk = None
            self.g.jumpscare()

    def update(self, dt):
        r = super().update(dt)
        if self.caught:
            if self.g.p.lock is self:
                self.g.p.lock = None
            self.remove()
            return False
        return r

    def decay(self, dt):
        """The jolt of it landing; convulsions; then it unravels upward until nothing is left."""
        self.dying += dt
        t, g, s = self.dying, self.g, self.sp
        if t < .1:
            s.squash(1.12, .86)
        elif t < .6:
            k = (t - .1) / .5
            self.x, self.z = g.lv.slide(self.x, self.z, self.y, self.vx * dt * (1 - k), self.vz * dt * (1 - k), .3)
            w = math.sin(t * 55) * (1 - k) * .22
            s.play('attack')
            s.set_frame(t * 2.5 % 1)                              # it thrashes through everything it knows
            s.squash(1 + w, 1 - w)
            if random.random() < dt * 21:
                g.parts.burst((self.x, self.y + .6, self.z), 2, ICHOR, 2, 4, .12, 1.0, 14, .3)
        else:
            k = min(1, (t - .6) / 1.2)
            e = k * k * (3 - 2 * k)
            s.squash(1 - .25 * e, 1 + .15 * e)
            s.set(dissolve=e * 1.05)
            if not self.shadow.np.isEmpty() and k < 1:
                self.shadow.np.setScale(self.radius * 2.5 * (1 - e) + .01)
            else:
                self.shadow.np.hide()
            if random.random() < dt * 22:
                g.parts.emit((self.x + random.uniform(-.6, .6), self.y + random.uniform(.2, 1.4), self.z + random.uniform(-.3, .3)), (random.uniform(-.3, .3), random.uniform(1, 2.2), random.uniform(-.3, .3)), random.choice(ASH), random.uniform(.1, .18), 1.4, -.4)
        jx = random.uniform(-.1, .1) * max(0, 1 - t / .6)
        s.move(self.x + jx, self.y, self.z)
        s.flash(0, 0, 0, 0)
        if t > 1.9:
            self.remove()
            return False
        return True


class Folded(Foe):
    """Paper.  Edge-on, there is nothing there to hit.  Wait for it to open."""

    def update(self, dt):
        r = super().update(dt)
        if self.alive:
            if self.state == 'attack' or self.broken > 0 or self.unaware():
                want = 1.0
            else:
                self.fold_t += dt
                c = self.fold_t % 3.4
                want = .06 if c > 1.7 else 1.0
                if abs(want - self.fold) > .8:
                    self.g.snd.play_at('paper_rustle', self.centre(), .5, random.uniform(.9, 1.3), 30)
            self.fold += (want - self.fold) * min(1, dt * 14)
            self.sp.squash(max(.05, self.fold), 1)
        return r


class Afterimage(Foe):
    """It only moves while nobody is looking."""

    def seen(self):
        g = self.g
        dx, dz = self.x - g.p.x, self.z - g.p.z
        d = math.hypot(dx, dz)
        fx, fz = g.p.fwd()
        return (dx * fx + dz * fz) / max(d, .1) > .62 and g.lv.sees(g.p.x, g.p.y + 1.6, g.p.z, self.x, self.y + 1.6, self.z)

    def s_idle(self, dt, d):
        self.sp.play('idle')
        if d < 20 and self.t > .2:
            self.t = 0
            if self.g.lv.sees(self.x, self.y + 1.4, self.z, self.g.p.x, self.g.p.y + 1.3, self.g.p.z):
                self.state = 'chase'

    def s_chase(self, dt, d):
        g = self.g
        if g.p.dead:
            return
        g.want_nav = True
        self.face(1, 1)
        if self.seen():
            self.vx = self.vz = 0
            if not getattr(self, 'froze', False):
                self.froze = True
                if d < 9:
                    g.snd.play_at('scrape', self.centre(), .7, random.uniform(.9, 1.1), 25)
                self.sp.play('wind1' if d < 5 else 'cast' if random.random() < .4 else 'idle', True)
                self.sp.set_frame(random.random())
            self.near_t = getattr(self, 'near_t', 0) + dt if d < 2.6 else 0
            if self.near_t > 1.5:                      # it will not be stared down forever
                self.near_t = 0
                self.begin(0)
            return
        self.froze = False
        if d < 2.0:
            self.begin(0)
            return
        dx, dz = self.toward(d)
        self.walk(dx, dz, self.d['speed'])

    def show(self, dt):
        super().show(dt)
        if self.state == 'chase':
            self.sp.t = 0


class Tickman(Foe):
    """Works to the second.  Its blows only ever land on the beat, and so should your guard."""
    BEAT = .75

    def begin(self, i):
        a = self.d['attacks'][i]
        b = self.BEAT
        hit = self.g.clock + a['wind']
        w = a['wind'] + (math.ceil(hit / b) * b - hit)
        super().begin(i)
        self.atk['wind'] = w if w > .42 else w + b

    def s_chase(self, dt, d):
        super().s_chase(dt, d)
        k = self.g.clock % self.BEAT
        if k > .3:
            self.vx *= .5
            self.vz *= .5
        if k < dt:
            self.g.snd.play_at('tick', self.centre(), .35, 1, 22)


class Inkling(Foe):
    """A puddle, until it isn't.  Cut in two, it stays two.  Lantern light shows its eyes."""

    def __init__(self, g, kind, x, z, small=False, **k):
        super().__init__(g, kind, x, z, **k)
        self.small = small
        self.state = 'puddle' if not small else 'chase'
        if small:
            self.sp.size *= .68
            self.sp._scale()
            self.hp = self.max_hp = self.max_hp * .45
            self.height *= .7
            self.grain //= 3

    def unaware(self):
        return self.state in ('puddle', 'idle', 'sleep')

    def s_idle(self, dt, d):
        self.state = 'puddle'

    def s_puddle(self, dt, d):
        self.sp.play('puddle')
        self.sp.alpha(1.0 if self.g.p.lantern else .55)
        if d < 4.4 and abs(self.g.p.y - self.y) < 2:
            self.wake()
            self.state = 'rise'
            self.t = 0
            self.sp.alpha(1)
            self.sp.play('rise', True)

    def s_rise(self, dt, d):
        self.face(dt)
        if self.t > .5:
            self.state = 'chase'

    def die(self, dirv=(0, 0)):
        super().die(dirv)
        g = self.g
        g.parts.burst(self.centre(), 20, INKC, 4, 5, .14, .8, 12)
        if not self.small and g.p.weapon != 'halfmoon':
            for s in (-1, 1):
                x, z = g.lv.slide(self.x, self.z, self.y, -dirv[1] * s * 1.2, dirv[0] * s * 1.2, .4)
                f = Inkling(g, 'inkling', x, z, small=True)
                f.vx, f.vz = -dirv[1] * s * 5, dirv[0] * s * 5
                f.uid = None
                g.foes.append(f)


class Moth(Foe):
    """A lamp is all they want.  Put it away and they forget you."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fly = random.uniform(.6, 2.2)
        self.ph = random.uniform(0, 9)
        self.solid = False

    def update(self, dt):
        if self.dying is not None:
            return self.decay(dt * 2.5)
        g, p = self.g, self.g.p
        d = self.dist()
        self.t += dt
        self.flash_t -= dt
        if d > 40:
            return True
        self.ph += dt
        lure = p.lantern and d < 18 and abs(p.y - self.y) < 5
        if lure and self.state != 'on':
            self.state = 'on'
            g.snd.play_at('flutter', self.centre(), .6, random.uniform(.9, 1.2), 25)
        if not lure:
            self.state = 'idle'
        if lure:
            a = self.ph * 2.6
            tx, tz = p.x + math.cos(a) * 1.0 - self.x, p.z + math.sin(a) * 1.0 - self.z
            sp = 6
            if d < 1.6 and not self.cd.get('b'):
                self.cd['b'] = 1.4
                p.hurt(5 * self.power, 'lit', Vec3(self.x, self.y, self.z), 2)
        else:
            a = self.ph * .8
            tx, tz = self.home[0] + math.cos(a) * 2.2 - self.x, self.home[2] + math.sin(a * 1.3) * 2.2 - self.z
            sp = 2.5
        self.cd = {k: v - dt for k, v in self.cd.items() if v > dt}
        L = math.hypot(tx, tz) or 1
        self.x, self.z = g.lv.slide(self.x, self.z, self.y, tx / L * sp * dt, tz / L * sp * dt, .2)
        f = g.lv.floor_at(self.x, self.z, self.y + 1)
        want = f if not lure else p.y
        self.y += (want - self.y) * min(1, dt * 3)
        self.sp.lift = self.fly + math.sin(self.ph * 5) * .3
        self.sp.tick(dt)
        self.sp.move(self.x, self.y, self.z)
        self.shadow.np.hide()
        return True

    def centre(self):
        return Vec3(self.x, self.y + self.fly, self.z)

    def touch(self, p, r):
        return (p - self.centre()).length() < r + .5


class Duelist(Foe):
    """Someone who fights the way you do: steps back, turns blows, drinks when she can."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.flasks = self.d.get('flasks', 1)
        self.evade = 0.0

    def hit(self, dmg, post, at, dirv, src='melee', heavy=False):
        if self.alive and self.broken <= 0 and self.state == 'chase' and not self.cd.get('ev') and random.random() < self.d.get('dodge', .42):
            self.cd['ev'] = 1.5
            s = random.choice((-1, 1))
            L = math.hypot(*dirv) or 1
            self.vx, self.vz = (dirv[0] * .5 - dirv[1] * s) / L * 17, (dirv[1] * .5 + dirv[0] * s) / L * 17
            self.evade = .22
            self.g.snd.play_at('dash', self.centre(), .6, 1.1, 30)
            return 'blocked'
        return super().hit(dmg, post, at, dirv, src, heavy)

    def intangible(self):
        return self.evade > 0

    def update(self, dt):
        self.evade -= dt
        return super().update(dt)

    def s_chase(self, dt, d):
        if self.flasks > 0 and self.hp < self.max_hp * .38 and d > 5:
            self.flasks -= 1
            self.state = 'drink'
            self.t = 0
            self.sp.play('cast', True)
            self.g.snd.play_at('drink', self.centre(), .9, 1, 40)
            return
        super().s_chase(dt, d)

    def s_drink(self, dt, d):
        if self.t > 1.0:
            self.hp = min(self.max_hp, self.hp + self.max_hp * .34)
            self.g.parts.burst(self.centre(), 14, SPARK, 1.5, 3, .06, .7, 1, 1)
            self.state = 'chase'


class Shade(Duelist):
    """The dark half of you, left where you went out.  It is holding what you dropped."""

    def __init__(self, g, x, z, grain, y=None):
        super().__init__(g, 'shade', x, z, y=y, dodge=.2, flasks=0, hp=46 + g.st.level * 3)
        self.held = grain
        self.state = 'idle'
        self.met = 0.0

    def s_idle(self, dt, d):
        self.sp.play('kneel')
        if d < 7:
            self.g.snd.play_at('whisper', self.centre(), .6, 1, 25)
            self.state = 'chase'

    def update(self, dt):
        g = self.g
        if self.alive and g.p.lowered and self.dist() < 2.4 and not g.p.act:     # lower what you hold, and it comes home
            self.met += dt
            self.vx = self.vz = 0
            self.atk = None
            self.sp.play('idle')
            self.face(dt)
            self.show(dt)
            self.sp.alpha(max(0, 1 - self.met / 1.2))
            if self.met > 1.2:
                self.alive = False
                g.p.heal(g.st.max_hp * .5)
                g.shade_back(self.held, True)
                self.remove()
                return False
            return True
        if self.alive and g.p.lowered and self.dist() < 6 and self.state == 'attack' and self.atk['t'] < self.atk['wind'] * .5:
            self.atk = None                                                      # it hesitates
            self.state = 'chase'
            self.think = .8
        self.met = 0
        return super().update(dt)

    def die(self, dirv=(0, 0)):
        super().die(dirv)
        self.g.shade_back(self.held, False)


CLASSES = {'folded': Folded, 'afterimage': Afterimage, 'tickman': Tickman, 'inkling': Inkling, 'moth': Moth, 'other': Duelist}


def make(g, kind, x, z, **k):
    if kind == 'gloomer':
        return Gloomer(g, x, z, **k)
    return CLASSES.get(kind, Foe)(g, kind, x, z, **k)
