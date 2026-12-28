"""
balance.py  -  A fighter with human hands: it presses the real buttons, sees things late, and gets it wrong.

    python tools/balance.py doorward,three [trials] [skill 0..1]

For each boss it takes the strength a player should have on arrival (from the grain actually lying about in
the world) and reports how often it wins, how long that takes, and what it cost.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import DT, g   # noqa: E402
from game.state import WEAPONS, level_cost   # noqa: E402

#        area        flag               grain so far  weapon      plus flasks power
STAGE = {
    'doorward': ('valley', 'boss_doorward', 900, 'straightedge', 0, 3, 0),
    'mag': ('halftone', 'boss_mag', 3400, 'straightedge', 2, 5, 0),
    'dam': ('halftone', 'boss_dam', 3000, 'crook', 1, 5, 0),
    'three': ('drafting', 'boss_three', 6800, 'halfmoon', 2, 6, 1),
    'redactor': ('drafting', 'boss_redactor', 8200, 'halfmoon', 3, 7, 1),
    'shadow': ('overlit', 'boss_shadow', 15000, 'halfmoon', 4, 8, 1),
    'namue': ('under', 'boss_namue', 24000, 'needle', 4, 9, 2),
    'apogee': ('count', 'boss_apogee', 42000, 'halfmoon', 5, 10, 2),
    'cartographer': ('pier', 'boss_cartographer', 60000, 'minutes', 3, 11, 3),
}


WAKING = int(os.environ.get('WAKING', 0))


def level_for(grain):
    n = 1
    while grain >= level_cost(n):
        grain -= level_cost(n)
        n += 1
    return n


class Fighter:
    """skill: chance of answering any one threat properly."""

    def __init__(self, skill, r):
        self.k, self.r = skill, r
        self.plan = {}                                       # threat -> will it answer?
        self.press = 0
        self.side = 1
        self.react = .24

    def will(self, key, k=None):
        if key not in self.plan:
            self.plan[key] = self.r.random() < (self.k if k is None else k)
        return self.plan[key]

    def keys(self, **k):
        g.p.held.update({'w': 0, 's': 0, 'a': 0, 'd': 0, 'right mouse': 0})
        for a, v in k.items():
            g.p.held[{'rmb': 'right mouse'}.get(a, a)] = v

    def dash(self, d):
        self.keys(**{d: 1})
        g.p.input('left control')

    def step(self, bs):
        p, st = g.p, g.st
        alive = [b for b in bs if b.alive]
        if not alive:
            return
        b = min(alive, key=lambda q: q.dist())
        yaw = math.degrees(math.atan2(b.x - p.x, b.z - p.z))
        dy = (yaw - p.yaw + 180) % 360 - 180
        p.yaw += max(-7, min(7, dy))
        d = b.dist()
        self.press -= DT
        W = WEAPONS[p.weapon]
        reach = min(4.2, W['lights'][0]['reach']) + b.radius * .6
        # what is coming?
        threat = None
        for q in alive:
            a = q.atk
            if q.state == 'attack' and a and a['t'] < a['wind'] and a['t'] > min(self.react, a['wind'] * .6):
                tti = a['wind'] - a['t'] + .03
                if q.dist() < a.get('reach', 4) + 1.2 + a.get('lunge', 0) * .5 and tti < .17 and a.get('reach', 4) < 12:
                    threat = (id(a), a.get('kind', 'lit'))
        for fx in g.fxs:
            n = type(fx).__name__
            if n == 'Blast' and fx.t < .16 and math.hypot(p.x - fx.x, p.z - fx.z) < fx.r + .5:
                threat = threat or (id(fx), 'dark')
            elif n == 'Bar' and not fx.hot and fx.t < .16 and fx.inside(p.x, p.z):
                threat = threat or (id(fx), 'dark')
            elif n == 'Ring' and not fx.done and 0 < math.hypot(p.x - fx.x, p.z - fx.z) - fx.rad < fx.speed * .14 + .7:
                threat = threat or (id(fx), 'dark')
        if b.kind == 'apogee' and b.awake and b.broken <= 0:       # the hands come round
            px, pz = p.x - b.x, p.z - b.z
            for i in range(b.n_arms()):
                an = b.arm + i * math.tau / b.n_arms() + b.spin * .12
                f_, s_ = px * math.sin(an) + pz * math.cos(an), px * math.cos(an) - pz * math.sin(an)
                if 1.5 < f_ and abs(s_) < .55 + abs(b.spin) * f_ * .1:
                    threat = threat or ((i, int(g.clock / 1.0)), 'arm')
        for s in g.shots:
            if s.side == 'foe' and s.wait <= 0 and math.hypot(p.x - s.pos.x, p.z - s.pos.z) < (2.2 if s.size > 1 else 3.4):
                threat = threat or (id(s), 'moon' if s.kind == 'lit' and s.size > 1 else 'dark')
        if threat and p.dash_t <= 0:
            if self.will(threat[0]):
                if threat[1] in ('lit', 'moon') and self.will(('p', threat[0]), .3 if threat[1] == 'lit' else .75) and not p.act:
                    self.keys(rmb=1)
                    if not p.guard:
                        p.input('right mouse down')
                    return
                self.side = self.r.choice((-1, 1))
                if b.kind == 'apogee':                      # through the hand, not along with it
                    self.side = 1 if b.spin > 0 else -1
                if p.breath > 5:
                    self.dash('a' if self.side < 0 else 'd')
                return
        # walk out of anything drawn on the floor
        for fx in g.fxs:
            if type(fx).__name__ in ('Blast', 'Bar') and getattr(fx, 't', 0) > .16 and (fx.inside(p.x, p.z) if type(fx).__name__ == 'Bar' else math.hypot(p.x - fx.x, p.z - fx.z) < fx.r + .5) and self.will(('w', id(fx))):
                self.keys(**{'d' if self.side > 0 else 'a': 1})
                return
        if b.kind == 'apogee':
            self.side = -1 if b.spin > 0 else 1              # and otherwise walk round with the clock
        winding = b.state == 'attack' and b.atk and b.atk['t'] < b.atk['wind'] + b.atk['act']
        if p.hp < st.max_hp * .5 and st.flasks > 0 and not winding and p.drink_t <= 0 and self.press <= 0 and (d > 5 or b.state in ('stag', 'attack') or p.hp < st.max_hp * .3):
            p.input('r')
            self.press = 1.1
            self.keys(s=1)
            return
        if p.drink_t > 0:
            self.keys(s=1)
            return
        if d > reach:
            self.keys(w=1, **({'d': 1} if self.side > 0 else {'a': 1}) if self.r.random() < .4 else {})
            return
        self.keys()
        open_ = b.broken > 0 or b.state in ('stag',) or (b.state == 'attack' and b.atk and b.atk['t'] > b.atk['wind'] + b.atk['act']) or (not winding and self.r.random() < .05 + .05 * self.k)
        if open_ and self.press <= 0 and p.breath > 26 and not p.guard:
            p.input('left mouse down')
            p.input('left mouse up')
            self.press = .2 + self.r.random() * .1
        elif not open_ and p.breath < 60:
            self.keys(s=1)
        elif not open_:
            self.keys(**{'d' if self.side > 0 else 'a': 1})


def fight(kind, skill, seed, limit=260):
    area, flag, grain, weapon, plus, flasks, fpow = STAGE[kind]
    r = random.Random(seed)
    random.seed(seed)
    g.new_game()
    g.script, g.script_stack, g.finale = None, [], None
    st = g.st
    st.waking = WAKING
    if WAKING:                                                # everything from last time
        grain, weapon, plus, flasks, fpow = grain * 7 * WAKING + 60000, 'minutes', 5, 12, 3
    n = level_for(grain) - 1
    for i in range(n):
        st.stats[('light', 'edge', 'breath', 'light', 'edge')[i % 5]] += 1
    st.weapons = {'doomstring': 0, weapon: plus}
    st.slots, st.slot = ['doomstring', weapon], 1
    st.flask_max = st.flasks = flasks
    st.flask_power = fpow
    st.flags.update({'woke': 1, flag + '_met': 1, 'table': 1, 'boss_three': kind != 'three' and 1 or 0, 'square_even': 1, 'seen_' + area: 1})
    g.load(area, 'start')
    g.mode, g.fade_v, g.fade_to, g.god = 'play', 0, 0, False
    g.queue.clear()
    a = next(q for q in g.area._arena if q['flag'] == flag)
    for f in list(g.foes):
        if not f.boss:
            f.remove()
            g.foes.remove(f)
    x, z = a['x'], a['z'] - min(9, a['rad'] - 3)
    g.p.place(x, g.lv.floor_at(x, z, 999), z, 0)
    g.p.hp = st.max_hp
    a['go']()
    g.stats.update(hit=0, parried=0, dodged=0)
    F = Fighter(skill, r)
    t = 0
    low = 1.0
    by = {}
    was = g.p.hp
    while t < limit and g.boss_on and not g.p.dead:
        F.step(a['bs'])
        g.update(DT)
        t += DT
        if g.p.hp < was - 1:
            lab = next((f"{b.state}:{b.atk.get('fn') or b.atk.get('shot') or b.atk.get('n')}" if b.atk else b.state for b in a['bs'] if b.alive), 'after')
            by[lab] = by.get(lab, 0) + was - g.p.hp
        was = g.p.hp
        low = min(low, g.p.hp / st.max_hp)
        if g.finale or g.script:
            break
    won = not g.p.dead and t < limit and (kind == 'cartographer' or not any(b.alive for b in a['bs']))   # he is never killed: he sits down
    left = sum(b.hp for b in a['bs']) / sum(b.max_hp for b in a['bs'])
    return dict(won=won, t=t, left=left, flasks=flasks - st.flasks, hits=g.stats['hit'], parry=g.stats['parried'], dodge=g.stats['dodged'], lvl=n + 1, by=by)


if __name__ == '__main__':
    kinds = list(STAGE) if len(sys.argv) < 2 or sys.argv[1] == 'all' else sys.argv[1].split(',')
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    skills = [float(sys.argv[3])] if len(sys.argv) > 3 else [.55, .8]
    for k in kinds:
        for s in skills:
            R = [fight(k, s, i + int(os.environ.get('SEED', 0))) for i in range(N)]
            by = {}
            for q in R:
                for a, v in q['by'].items():
                    by[a] = by.get(a, 0) + v / N
            m = lambda f: sum(q[f] for q in R) / N   # noqa: E731
            print(f"{k:13} L{R[0]['lvl']:<3} skill {s:.2f}  won {sum(q['won'] for q in R)}/{N}  {m('t'):5.0f}s  boss left {m('left') * 100:3.0f}%  flasks {m('flasks'):4.1f}  hits {m('hits'):4.1f}  parry {m('parry'):4.1f}  dodged {m('dodge'):4.1f}  "
                  + ' '.join(f'{a}={v:.0f}' for a, v in sorted(by.items(), key=lambda q: -q[1])[:4]), flush=True)
