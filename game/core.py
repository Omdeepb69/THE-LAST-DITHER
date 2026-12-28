"""core.py  -  The game itself: time, areas, rest, death, and everything that is only true once."""
import importlib
import math
import random

from PIL import Image
from panda3d.core import Vec3
from ursina import application, camera, held_keys, mouse, scene, window

from . import foes as F
from .fx import ASH, ICHOR, LIGHTC, SPARK, Mark, Particles, Pop
from .gfx import Renderer, pil_to_tex
from .state import State, load_settings, save_settings
from .things import NPC  # noqa: F401

# how strong the dark is, by how far you have come
TIERS = {
    'valley': dict(hp=1.0, dmg=1.0, grain=1.0, calm=1.0),
    'halftone': dict(hp=1.3, dmg=1.15, grain=1.7, calm=.9),
    'drafting': dict(hp=1.65, dmg=1.3, grain=2.6, calm=.85),
    'overlit': dict(hp=2.05, dmg=1.45, grain=4.0, calm=.8),
    'under': dict(hp=2.05, dmg=1.45, grain=4.0, calm=.8),
    'count': dict(hp=2.6, dmg=1.62, grain=6.0, calm=.72),
    'valley2': dict(hp=3.0, dmg=1.75, grain=8.0, calm=.68),
    'pier': dict(hp=3.0, dmg=1.75, grain=8.0, calm=.68),
}

SY_A = ['Hi', 'Na', 'To', 'Ku', 'Ri', 'Sa', 'Mo', 'Ha', 'Ya', 'Ko', 'Shi', 'Ta', 'Fu', 'Ai', 'Se', 'No', 'Mi', 'Tsu', 'Ka', 'O']
SY_B = ['ma', 'ru', 'ne', 'ji', 'ko', 'ta', 'so', 'ki', 'na', 'ri', 'be', 'mi', 'yo', 'ka', 'shi', 'to']
SY_C = ['', '', 'ri', 'ko', 'maru', 'e', 'suke', 'no', 'ra']
WHO = ['kept bees', 'was afraid of the sea', 'mended nets', 'sang badly, often', 'had just learned to whistle', 'owed someone money', 'never finished the wall', 'was good with animals',
       'slept late', 'carried water up the hill', 'was going to say sorry', 'collected buttons', 'planted the pines', 'could not swim', 'had two sisters', 'was winning at cards', 'burned the rice', 'waited at the pier',
       'wanted to be taller', 'cut hair', 'drew on the walls', 'told everyone it would be fine', 'was somebody\'s grandmother', 'left the door open', 'was only visiting']


class Game:
    def __init__(self, base):
        self.base = base
        self.camera = camera
        self.settings = load_settings()
        self.r = Renderer(base, camera, scene, window)
        self.white_tex = pil_to_tex(Image.new('RGBA', (2, 2), (255, 255, 255, 255)))
        from sound import Sound
        self.snd = Sound(self.ears)
        self.snd.master = self.settings['volume']
        self.snd.music_vol = self.settings['music']
        self.snd.voice_vol = self.settings['voice']
        self.st = State()
        self.clock = 0.0
        self.real = 0.0
        self.mode = 'title'
        self.before_menu = 'title'
        self.foes, self.shots, self.fxs, self.things, self.timers = [], [], [], [], []
        self.lv = None
        self.area = None
        self.p = None
        self.parts = None
        self.trauma = 0.0
        self.stop_t = 0.0
        self.scare_t = 0.0                  # a Gloomer has you: nothing else moves
        self.slow_t, self.slow_k = 0.0, 1.0
        self.foe_rate = 1.0
        self.god = False
        self.quiet = False
        self.want_nav = False
        self.balance = 0.0
        self.tokens = {}
        self.stats = dict(dodged=0, parried=0, hit=0)
        self.noises = []
        self.downed = set()                 # foes killed since the last rest
        self.fade_t, self.fade_to, self.fade_fn = 1.0, 1.0, None
        self.fade_v = 1.0
        self.white_v = 0.0
        self.script = None
        self.wait_t = 0.0
        self.hits = 0.0
        self.near = None
        self.cam_script = None
        self.cine = None                    # the scene being played, if it has a camera
        self.skipping = False
        self.brisk = False                  # tests: every cutscene is skipped as it begins
        self.queue = []                     # cutscenes waiting for a quiet moment
        self.tier = TIERS['valley']
        self.light_v = 0.0
        self.dead_t = 0.0
        self.boss_on = None
        self.combat_t = 0.0
        self.input_eaten = 0
        self.guide = None
        self.finale = None
        self.title_o = None
        from .ui import UI
        UI(self)
        base.camLens.setNearFar(.08, 420)

    # ── small services everybody uses ───────────────────────────────────────────────────────
    def ears(self):
        q = self.base.cam.getQuat(self.base.render)
        return self.base.cam.getPos(self.base.render), q.xform(Vec3(1, 0, 0))

    def add_fx(self, f):
        self.fxs.append(f)
        return f

    def add_shot(self, s):
        self.shots.append(s)
        return s

    def after(self, t, fn, real=False):
        self.timers.append([t, fn, real])

    def tip(self, key, words):
        """Said once, the first time it matters."""
        if self.mode == 'play' and not self.st.has('tip_' + key):
            self.st.set('tip_' + key)
            self.toast(words, 'ember', 5)

    def shake(self, k):
        self.trauma = min(1.0, self.trauma + k)

    def stop(self, t):
        self.stop_t = max(self.stop_t, t)

    def slow(self, k, t):
        """Everyone but you."""
        self.foe_rate, self.slow_t = k, t

    def toast(self, s, ic=None, t=3.6):
        self.ui.toast(s, ic, t)

    def noise(self, x, z, r):
        self.noises.append([x, z, r, .3])

    def heard(self, x, z):
        return any((n[0] - x) ** 2 + (n[1] - z) ** 2 < n[2] ** 2 for n in self.noises)

    def footstep(self, vol):
        s = self.area.surface_at(self.p.x, self.p.z) if self.area else 'stone'
        n = {'ash': 4, 'stone': 3, 'wood': 3, 'water': 3, 'paper': 3}.get(s, 3)
        self.snd.play(f'step_{s}_{random.randrange(n)}', vol, random.uniform(.9, 1.1))

    def in_combat(self):
        return self.combat_t > 0

    def has_token(self, f):
        return f in self.tokens

    def take_token(self, f, ranged=False):
        """Only so many come at once.  The rest circle, and wait."""
        if f in self.tokens:
            self.tokens[f] = 2.4
            return True
        n = sum(1 for k in self.tokens if k.d.get('keep') is None) if not ranged else sum(1 for k in self.tokens if k.d.get('keep'))
        if n >= (2 if not ranged else 2):
            return False
        self.tokens[f] = 2.4
        return True

    def lv_strike(self, x, y, z, reach):
        """The blade meets the world."""
        for t in self.things:
            if t.strikable and t.on and math.hypot(t.x - self.p.x, t.z - self.p.z) < reach + t.radius and abs(t.y - self.p.y) < 3:
                fx, fz = self.p.fwd()
                d = math.hypot(t.x - self.p.x, t.z - self.p.z) or 1
                if ((t.x - self.p.x) * fx + (t.z - self.p.z) * fz) / d > .5:
                    t.struck('melee')
                    return
        if self.lv.blocks_point(x, y, z):
            self.parts.burst((x, y, z), 6, SPARK, 2.5, 2.5, .05, .35, 9, 1)
            self.snd.play('hit_stone', .35, random.uniform(1.1, 1.3))

    def arrow_landed(self, s, f):
        p = s.pos
        self.snd.play_at('arrow_thud', p, .7, random.uniform(.9, 1.1), 60)
        self.noise(p.x, p.z, 12)
        for t in self.things:
            if t.strikable and t.on and math.hypot(t.x - p.x, t.z - p.z) < t.radius + 1.0 and t.y - 1 < p.y < t.y + t.height + 1:
                t.struck('arrow')
                return

    # ── grain, names, the ones you lose ─────────────────────────────────────────────────────
    def gain(self, n):
        if 'c_quill' in self.st.worn:
            n = int(n * 1.25)
        self.st.grain += n

    def jumpscare(self):
        self.scare_t = 2.0
        self.p.iframe = max(self.p.iframe, 1.0)               # and a breath, once it lets go
        self.p.buffer = None
        self.snd.play('jumpscare', 1.0)
        self.ui.scare()

    def on_foe_dead(self, f):
        self.tokens.pop(f, None)
        self.combat_t = min(self.combat_t, 1.5)
        if self.p.lock is f:
            self.p.lock = None
        if f.uid:
            self.downed.add(f.uid)
            if f.elite and not f.boss and f.uid not in self.st.gone:
                self.st.gone.append(f.uid)
        if f.grain:
            n = f.grain
            for k in range(min(7, 2 + n // 20)):
                self.after(.35 + k * .05, lambda c=f.centre(): self.parts.burst(c, 1, LIGHTC, 2, 3, .07, .9, 0, 1))
            self.after(.6, lambda: (self.gain(n), self.snd.play('grain', .35, random.uniform(.95, 1.1))))
        if f.boss:
            self.boss_down(f)
        elif random.random() < (.05 if not f.elite else 1) and self.st.flasks < self.st.flask_max and f.kind not in ('moth',):
            self.st.flasks += 1
            self.toast('An ember, still warm.', 'ember', 2.2)
        if self.area:
            self.area.on_foe_dead(f)

    def gloomer_unmade(self, f):
        """It was somebody.  The game knows who.  It doesn't tell you yet."""
        st = self.st
        st.snuffed += 1
        rnd = random.Random(f'{f.uid}{st.snuffed}')
        st.names.append([rnd.choice(SY_A) + rnd.choice(SY_B) + rnd.choice(SY_C), rnd.choice(WHO)])
        if not st.has('gloom1'):
            st.set('gloom1')
            self.after(1.8, lambda: self.ui.say_line('', 'It came apart like wet paper. For a moment it sounded like breath.'))
        elif st.snuffed == 12:
            self.after(1.8, lambda: self.ui.say_line('', 'They never look at you. They look at what you carry.'))

    def shade_back(self, n, kind):
        st = self.st
        st.shade = None
        self.gain(n) if not kind else setattr(st, 'grain', st.grain + n)
        if kind:
            st.flags['embraced'] = st.flags.get('embraced', 0) + 1
            self.snd.play('lullaby_note', .8)
            self.toast(f'You take back {n} grain, and what was holding it.', 'grain')
        else:
            self.toast(f'You take back {n} grain.', 'grain')
        self.save()

    # ── pauses, fades, scripts ──────────────────────────────────────────────────────────────
    def fade(self, to, t=.6, fn=None):
        self.fade_to, self.fade_t, self.fade_fn = to, max(.01, t), fn

    def blink(self):
        self.fade_v = 1.0
        self.fade(0, .5)

    def run(self, gen, quiet=True):
        """Play a scene written as a generator."""
        self.script_stack = getattr(self, 'script_stack', [])
        if self.script:
            self.script_stack.append(self.script)
        self.script = gen
        self.wait_t = 0
        self.wait_on = None
        self.p.lock = None if quiet else self.p.lock
        if self.mode == 'play':
            self.mode = 'scene'
        self.p.draw_t = 0
        self.p.charging = False
        self.p.guard = False
        self.step_script(None)

    def show(self, body, then=None, **k):
        """A cutscene, as soon as nothing else is going on."""
        self.queue.append((body, then, k))

    def next_scene(self):
        if not self.queue or self.script or self.scare_t > 0 or self.mode != 'play' or self.finale or self.p.dead:
            return
        from .cine import scene as cut
        body, then, k = self.queue.pop(0)

        def sc():
            yield from cut(self, body, **k)
            if then:
                then()
        self.run(sc())
        if self.brisk:
            self.skip()

    def speak(self, who, s):
        """Say it out loud.  Returns how long it takes."""
        n = self.snd.voice(who, s) if not self.skipping else self.snd.known(who, s) and 0
        return n or 1.1 + len(s) * .055

    def stop_script(self):
        q = ([self.script] if self.script else []) + getattr(self, 'script_stack', [])
        self.script, self.script_stack = None, []
        for s in q:
            s.close()
        self.skipping = False
        self.snd.hush()

    def skip(self):
        """Run to the next thing that needs you.  Whatever the scene would have done, it does."""
        self.skipping = True
        self.snd.hush()
        n = 0
        while self.script and self.wait_on in (None, 'say', 'vo', 'wait', 'fade') and n < 900:
            n += 1
            if self.wait_on == 'fade':
                self.fade_v = self.fade_to
            self.step_script(None)
        self.skipping = False

    def step_script(self, val):
        try:
            y = self.script.send(val)
        except StopIteration:
            self.script = None
            self.ui.talk.close()
            if self.script_stack:
                self.script = self.script_stack.pop()
                self.wait_on = None
                self.wait_t = 0
                return
            if self.mode == 'scene':
                self.mode = 'play'
                self.input_eaten = .15
            return
        kind = y[0]
        self.wait_on = kind
        if kind != 'vo':
            self.ui.caption(None)
        if kind == 'say':
            self.ui.talk.say(y[1], y[2])
        elif kind == 'vo':
            self.ui.talk.close()
            t = self.speak(y[1], y[2])
            self.wait_t = t + y[3]
            self.ui.caption(y[1], y[2], t)
        elif kind == 'ask':
            self.ui.talk.ask(y[1])
        elif kind == 'wait':
            self.ui.talk.close()
            self.wait_t = y[1]
        elif kind == 'fade':
            self.ui.talk.close()
            self.wait_t = y[2]
            self.fade(y[1], y[2])
        elif kind == 'until':
            self.ui.talk.close()
            self.wait_fn = y[1]

    def update_script(self, dt):
        if not self.script:
            return
        k = self.wait_on
        t = self.ui.talk
        if k in ('say', 'ask'):
            if t.done:
                t.done = False
                self.step_script(t.sel if k == 'ask' else None)
        elif k in ('wait', 'fade', 'vo'):
            self.wait_t -= dt
            if self.wait_t <= 0:
                self.step_script(None)
        elif k == 'until':
            if self.wait_fn():
                self.step_script(None)
        else:
            self.step_script(None)

    def menu(self, on):
        if on:
            if self.mode != 'menu':
                self.before_menu = self.mode
            self.mode = 'menu'
            mouse.locked = False
        elif self.mode == 'menu':
            self.mode = self.before_menu
            if self.mode in ('play', 'scene'):                # a scene may have begun or ended behind it
                self.mode = 'scene' if self.script else 'play'
            mouse.locked = self.mode in ('play', 'scene')
            self.input_eaten = .12

    # ── going places ────────────────────────────────────────────────────────────────────────
    def clear(self):
        if self.cine:
            self.cine.close()
        self.snd.hush()
        for lst in (self.foes, self.shots, self.fxs, self.things):
            for o in list(lst):
                o.remove()
            lst.clear()
        self.timers.clear()
        self.queue.clear()
        self.tokens.clear()
        self.r.steady.clear()
        self.r.lights.clear()
        self.boss_on = None
        self.ui.hud.bosses = []
        self.ui.hud.redact = set()
        if self.area:
            self.area.leave()
        if self.lv:
            self.lv.destroy()
            self.lv = None
        self.r.sky.getChildren().detach()
        self.r.build_sky_cam()
        self.guide = None

    def load(self, area, spawn='start', at=None):
        """Build a place and stand you in it."""
        self.scare_t = 0.0
        self.ui.unscare()
        self.clear()
        self.r.set_fx(invert=0.0, dread=0.0, colour=0.0, warp=0.0, gain=1.0 * self.settings['bright'], levels=7.0, ink=1.0)
        self.tier = dict(TIERS.get(area, TIERS['valley']))
        w = self.st.waking
        if w:                                                 # it has been dreaming about you, too
            self.tier.update(hp=self.tier['hp'] + 1.7 * w, dmg=self.tier['dmg'] + .55 * w, grain=self.tier['grain'] + 6 * w, calm=self.tier['calm'] * .92)
        m = importlib.import_module(f'.areas.{area}', __package__)
        self.st.area = area
        self.area = m.Area(self)
        if self.p is None:
            from .player import Player
            self.p = Player(self)
        if self.parts is None:
            self.parts = Particles(self.r)
        self.area.make()
        p = self.p
        p.lock = None
        p.act = None
        if at is None:
            at = self.area.spawns.get(spawn) or self.area.spawns['start']
        x, z, yaw = at[:3]
        y = self.lv.floor_at(x, z, at[3] if len(at) > 3 else 999)
        p.place(x, y, z, yaw)
        p.dead = False
        self.put_shade()
        if self.mode == 'title':
            return
        self.area.enter(spawn)
        self.quiet = False
        if f'seen_{area}' not in self.st.flags:
            self.st.set(f'seen_{area}')
            from .cutscenes import ARRIVE, arrive
            if area in ARRIVE:
                self.show(lambda c: arrive(c, area))
            elif self.st.waking:
                self.after(1.0, lambda: self.ui.area_card(self.area.name, self.area.subtitle))
        self.snd.ambience(self.area.ambience)
        self.snd.music(self.area.music, 2.5)

    def travel(self, area, spawn='start', at=None, t=.8, then=None):
        if self.fade_fn:
            return
        self.mode = 'scene'

        def go():
            self.load(area, spawn, at)
            self.save()
            self.mode = 'play'
            mouse.locked = True
            self.fade(0, 1.1)
            if then:
                then()
        self.fade(1, t, go)

    def put_shade(self):
        s = self.st.shade
        if s and s[0] == self.st.area:
            f = F.Shade(self, s[1], s[3], s[4], y=s[2])
            self.foes.append(f)
            f.uid = None

    def respawn_foes(self):
        for f in list(self.foes):
            f.remove()
        self.foes.clear()
        self.downed.clear()
        self.tokens.clear()
        for s in list(self.shots):
            s.remove()
        self.shots.clear()
        self.area.populate()
        self.put_shade()

    def rest(self, hid):
        """Sit.  Everything you put out gets up again."""
        st, p = self.st, self.p
        st.hearth = hid
        if hid not in st.hearths:
            st.hearths.append(hid)
        p.hp, p.breath, p.scream = st.max_hp, st.max_st, st.max_scream
        p.comb_used = False
        st.flasks = st.flask_max
        self.respawn_foes()
        self.save()

    def save(self):
        if self.mode != 'title' and not self.god:
            self.st.down = sorted(self.downed)
            self.st.save()

    # ── dying ───────────────────────────────────────────────────────────────────────────────
    def on_player_dead(self):
        st, p = self.st, self.p
        st.deaths += 1
        self.mode = 'dead'
        self.dead_t = 0.0
        self.snd.play('snuff', 1.0)
        self.snd.music(None, 1.2)
        self.shake(.6)
        x, y, z = p.safe or (p.x, p.y, p.z)
        if self.boss_on:                                    # your dark waits outside the arena
            x, y, z = self.boss_on['outside']
        if st.grain > 0:
            st.shade = [st.area, x, y, z, st.grain]
        st.grain = 0
        for f in self.foes:
            f.atk = None
        if self.area:
            self.area.on_death()
        word = 'YOU WENT OUT'
        self.after(1.1, lambda: self.ui.words(word, random.choice(self.area.death_lines) if st.deaths > 1 else 'Your dark half stays where you fell. It is holding what you dropped.'), True)
        self.after(4.4, self.revive, True)

    def revive(self):
        def go():
            self.ui.words('')
            area, _ = self.st.hearth.split(':')              # (what you put out stays out: only resting wakes it)
            self.load(area, self.st.hearth)
            p, st = self.p, self.st
            p.hp, p.breath, p.scream = st.max_hp, st.max_st, st.max_scream
            p.comb_used = False
            p.hurt_t = 9
            st.flasks = st.flask_max
            self.save()
            self.mode = 'play'
            self.fade(0, 1.4)
            if st.deaths == 1:
                from .cutscenes import carried
                self.show(carried)
            self.area.after_death()
        self.fade(1, .8, go)

    # ── bosses ──────────────────────────────────────────────────────────────────────────────
    def start_boss(self, bosses, outside, music, on_win, cage=()):
        """The veil closes behind you."""
        self.boss_on = dict(bosses=bosses, outside=outside, win=on_win, cage=cage)
        self.ui.hud.bosses = bosses
        self.snd.music(music, .6)
        for v in cage:
            v.close()
        for b in bosses:
            b.begin_fight()
        if bosses[0].title:
            self.ui.area_card(bosses[0].name.replace(',', ''), bosses[0].title, 3.6)

    def boss_down(self, b):
        bo = self.boss_on
        if not bo or any(q.alive for q in bo['bosses']):
            return
        self.boss_on = None
        self.st.set(b.flag)
        self.st.set('win_time_' + b.kind, round(self.st.time))
        self.snd.music(None, .4)
        self.snd.play('boss_down', 1.0)
        self.slow_t, self.foe_rate = 1.4, .25
        self.stop(.16)
        self.shake(.9)
        self.white_v = .8
        for f in self.foes:
            if f.alive and not f.boss:
                f.grain = 0
                f.die()
        for s in list(self.shots):
            s.remove()
        self.shots.clear()

        def done():
            for v in bo['cage']:
                v.open()
            self.ui.hud.bosses = []
            self.ui.hud.redact = set()
            self.snd.music(self.area.music, 4)
            from .cutscenes import MEMORY, memory

            def fin():
                bo['win']()
                self.save()
            if b.flag in MEMORY:
                self.show(lambda c: memory(c, b.flag), fin)
            else:
                fin()
        self.after(2.6, done)

    # story moments the bosses ask for: handled by the area that owns them
    def small_light_stirs(self):
        self.area.call('small_light_stirs')

    def embrace_namue(self, b):
        self.area.call('embrace', b)

    def spare_three(self, b):
        self.area.call('spare', b)

    def carto_falls(self, b):
        self.area.call('falls', b)

    # ── input ───────────────────────────────────────────────────────────────────────────────
    def input(self, k):
        if k == 'f11':
            window.fullscreen = not window.fullscreen
            return
        if self.input_eaten > 0 and k in ('e', 'space', 'left mouse down', 'enter', 'escape', 'right mouse down', 'q'):
            return
        if self.script and self.mode == 'scene' and not self.finale and not self.ui.panels:
            if k == 'escape':
                self.skip()
                return
            if self.wait_on == 'vo' and k in ('e', 'space', 'enter', 'left mouse down') and self.wait_t > .1:
                self.snd.hush()
                self.wait_t = .05
                return
        if self.ui.input(k):
            return
        if self.scare_t > 0 and not k.endswith(' up'):
            return
        if self.finale and self.finale.input(k):
            return
        if self.mode != 'play':
            return
        if k == 'escape':
            from .menus import pause
            pause(self)
        elif k == 'tab':
            self.ui.open_ring()
        elif k == 'm':
            self.ui.open_map()
        elif k == 'h':
            self.area.guide_me()
        elif k == 'e':
            if self.near and not self.p.act:
                self.near.use()
        else:
            self.p.input(k)

    # ── every frame ─────────────────────────────────────────────────────────────────────────
    def update(self, raw):
        raw = min(raw, .05)
        self.real += raw
        self.input_eaten = max(0, self.input_eaten - raw)
        # fades and flashes
        if self.fade_v != self.fade_to:
            d = raw / self.fade_t
            self.fade_v = min(self.fade_to, self.fade_v + d) if self.fade_to > self.fade_v else max(self.fade_to, self.fade_v - d)
        elif self.fade_fn:
            fn, self.fade_fn = self.fade_fn, None
            fn()
        self.white_v = max(0, self.white_v - raw * .9)
        w = max(self.white_v, self.r.fx['white'] - raw * .9 if not self.finale else self.r.fx['white'])
        self.r.set_fx(fade=self.fade_v, white=max(0, w))
        self.ui.update(raw)
        self.snd.step(raw)
        for t in list(self.timers):
            if self.mode == 'menu':
                break
            t[0] -= raw if t[2] else raw * (0 if self.stop_t > 0 else 1)
            if t[0] <= 0 and t in self.timers:
                self.timers.remove(t)
                t[1]()
        self.update_script(raw)
        self.next_scene()
        if self.title_o:
            self.title_o.update(raw)
            return
        if self.mode == 'menu' or self.mode == 'title' and not self.lv:
            self.r.update(raw if self.mode != 'menu' else 0)
            return
        if self.mode in ('play', 'scene', 'dead'):
            self.st.time += raw
        dt = raw
        if self.stop_t > 0:
            self.stop_t -= raw
            dt = raw * .04
        if self.scare_t > 0:
            self.scare_t -= raw
            if self.mode == 'play':
                dt = 0.0
        if self.slow_t > 0:
            self.slow_t -= raw
            if self.slow_t <= 0:
                self.foe_rate = 1.0
        self.clock += dt
        self.trauma = max(0, self.trauma - raw * 1.5)
        p = self.p
        if p and self.mode != 'title':
            if self.cam_script is None:
                p.update(dt, raw)
            else:
                self.cam_script(raw)
        fdt = dt * self.foe_rate
        for n in self.noises:
            n[3] -= dt
        self.noises = [n for n in self.noises if n[3] > 0]
        for f in list(self.tokens):
            self.tokens[f] -= fdt
            if self.tokens[f] <= 0 or not f.alive or f.state in ('idle', 'home'):
                del self.tokens[f]
        self.want_nav = False
        fight = False
        if self.cine:
            self.cine.update(raw)
            fdt = 0 if not self.cine.talk else fdt
        for f in list(self.foes):
            if f not in self.foes:
                continue
            if not f.update(fdt) and f in self.foes:
                self.foes.remove(f)
            elif f.alive and not f.unaware() and not f.peace and f.state not in ('home',) and f.kind != 'moth' and f.dist() < 22:
                fight = True
        self.combat_t = 3.0 if fight else max(0, self.combat_t - dt)
        if self.want_nav and self.lv:
            self.lv.flow(p.x, p.z)
        self.shots[:] = [s for s in self.shots if s.update(fdt if s.side == 'foe' else dt)]
        self.fxs[:] = [x for x in self.fxs if x.update(fdt)]
        if self.parts:
            self.parts.update(dt)
        # things in reach
        best, bd = None, 9e9
        if p and self.lv:
            fx, fz = p.fwd()
            for t in list(self.things):
                t.update(dt)
                if self.mode == 'play' and t.on and t.usable():
                    dx, dz = t.x - p.x, t.z - p.z
                    d = math.hypot(dx, dz)
                    if d < t.reach and abs(t.y - p.y) < 2.6 and (d < .9 or (dx * fx + dz * fz) / d > .35):
                        if d < bd:
                            best, bd = t, d
            self.near = best
            self.lv.update(dt, p.x, p.z)
            self.area.update(dt)
        self.ui.prompt(*(('E', best.label()) if best else (None,)))
        # light you carry
        if p:
            self.light_v += ((1.0 if p.lantern else 0.0) - self.light_v) * min(1, raw * 6)
            a = math.radians(p.yaw)
            k = self.light_v
            own = .34 if not self.area or not self.area.bright else 0
            self.r.steady['self'] = (Vec3(p.x + math.sin(a) * .5, p.y + 1.7, p.z + math.cos(a) * .5), 7 + 9 * k, (own + 1.15 * k, own * .98 + .82 * k, own * .95 + .46 * k))
        h = max(0, 1 - p.hurt_t / .42) * .62 if p else 0
        lowk = max(0, .3 - p.hp / self.st.max_hp) if p and self.mode != 'title' else 0
        self.r.set_fx(hurt=round(max(h, lowk * 1.35 * (.75 + .25 * math.sin(self.real * 5))), 2))
        if lowk > 0 and self.mode == 'play' and int(self.real / .9) != int((self.real - raw) / .9):
            self.snd.play('heartbeat', .5)
        if self.finale:
            self.finale.update(raw)
        self.r.update(dt)
        if self.mode == 'dead':
            self.dead_t += raw

    # ── beginnings ──────────────────────────────────────────────────────────────────────────
    def new_game(self, st=None):
        self.st = st or State()
        if self.p:
            self.p.st = self.st
            self.p.vmodel.equip()
            self.p.hp = self.st.max_hp
            self.p.lantern = False
        self.ui.hud.grain_shown = 0
        self.downed.clear()

    def continue_game(self):
        s = State.load()
        if not s:
            return False
        self.st = s
        if self.p:
            self.p.st = s
            self.p.vmodel.equip()
        self.ui.hud.grain_shown = s.grain
        area, _ = s.hearth.split(':')
        self.downed.clear()
        self.downed.update(s.down)
        self.load(area, s.hearth)
        self.p.hp, self.p.breath, self.p.scream = s.max_hp, s.max_st, s.max_scream
        return True

    def quit(self):
        save_settings(self.settings)
        self.save()
        application.quit()

    def to_title(self):
        from .menus import title
        from .title import scene
        self.fade_v = self.fade_to = 1.0
        self.fade_fn = None
        self.mode = 'title'
        self.stop_script()
        self.finale = None
        self.ui.words('')
        self.ui.objective(None)
        self.title_o = scene(self)
        self.fade(0, 2.2)
        title(self)
        self.mode = 'menu'
        self.before_menu = 'title'

    def leave_title(self):
        if self.title_o:
            self.title_o.remove()
            self.title_o = None
