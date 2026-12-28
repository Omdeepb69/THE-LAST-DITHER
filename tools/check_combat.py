"""check_combat.py  -  Does a fight feel the way it was meant to?  Measured, with real key presses.

    python tools/check_combat.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import g, start, step   # noqa: E402
from game import foes as F   # noqa: E402

BAD = []


def ok(what, yes, note=''):
    print('ok  ' if yes else 'BAD ', what, note, flush=True)
    if not yes:
        BAD.append(what)


def ring(kind='wickman', dist=2.6, off=0, calm=True, hp=None):
    """One of them, in the middle of the square."""
    start('halftone', 'boat', flags=dict(woke=1, seen_halftone=1, met_carto=1))
    g.queue.clear()
    g.god, g.settings['assist'] = False, True
    g.slow_t, g.foe_rate = 0.0, 1.0
    for f in list(g.foes):
        f.remove()
    g.foes.clear()
    p = g.p
    p.held.clear()
    p.dash_t = p.iframe = p.stagger = p.edge = p.honed = 0.0
    p.act = p.buffer = p.lock = None
    p.charging = p.lowered = False
    p.hp, p.breath = g.st.max_hp, g.st.max_st
    p.place(0, g.lv.floor_at(0, 11, 99), 11, 0)
    g.st.slot = 0
    p.vmodel.equip()
    step(50)
    a = math.radians(off)
    f = F.make(g, kind, p.x + math.sin(a) * dist, p.z + math.cos(a) * dist, yaw=180)
    f.uid = None
    if calm:
        f.d['attacks'] = []
    if hp:
        f.hp = f.max_hp = hp
    g.foes.append(f)
    f.wake()
    return p, f


def tap(n=5, after=0):
    g.input('j')
    step(n)
    g.input('j up')
    step(after)


def until(cond, n=120):
    for k in range(n):
        if cond():
            return k
        step(1)
    return None


def lands(frames):
    p, f = ring()
    h, k = f.hp, 0
    g.input('j')
    while f.hp == h and k < 90:
        k += 1
        step(1)
        if k == frames:
            g.input('j up')
    return k


def main():
    a, b = lands(4), lands(9)
    ok('a cut lands within 0.22 s of the key, however you tap it', max(a, b) <= 13, f'{a / 60 * 1000:.0f} ms for a quick tap, {b / 60 * 1000:.0f} ms for a slow one')
    p, f = ring(hp=900)
    seen = []
    for _ in range(4):
        tap(4)
        until(lambda: p.act and p.act['struck'], 40)
        seen.append(p.act and p.act['path'])
        g.input('j')
        step(2)
        g.input('j up')
        until(lambda: p.act and not p.act['struck'], 40)
    ok('four quick cuts are four different ones', seen[:4] == ['slashR', 'slashL', 'slashR', 'thrust'], seen)
    for off, want in ((0, True), (45, True), (58, True), (100, False)):
        p, f = ring(off=off, dist=3)
        h = f.hp
        tap(4, 40)
        ok(f'someone {off} degrees to the side is {"found" if want else "left alone"}', (f.hp < h) == want)
    p, f = ring(off=58, dist=3)
    g.settings['assist'] = False
    h = f.hp
    tap(4, 40)
    ok('unless that is switched off', f.hp == h and abs(p.yaw) < .01)
    # heavy
    hurt = []
    for hold in (22, 45, 200):
        p, f = ring(hp=900)
        g.input('j')
        k = until(lambda: f.hp < 900, hold)
        g.input('j up')
        until(lambda: f.hp < 900)
        hurt.append(900 - f.hp)
    ok('the longer it is held, the heavier; and it goes by itself in the end', hurt[0] < hurt[1] < hurt[2] and k is not None, [round(h) for h in hurt])
    p, f = ring()
    g.input('j')
    step(30)
    p.held['a'] = 1
    g.input('left control')
    step(3)
    ok('you can always slip out of a blow you are holding', p.dash_t > 0 and p.act is None)
    # out of a slip, out of a run
    p, f = ring(dist=6)
    p.held['w'] = 1
    g.input('left control')
    step(9)
    p.held['w'] = 0
    tap(4, 1)
    until(lambda: p.act, 30)
    ok('out of a slip it is a thrust', p.act and p.act['path'] == 'thrust')
    p, f = ring(dist=9)
    p.held.update({'w': 1, 'left shift': 1})
    step(24)
    tap(4, 1)
    p.held.clear()
    ok('out of a run it comes from above', p.act and p.act['path'] == 'over')
    # broken
    p, f = ring(hp=300)
    f.add_post(999)
    tap(4)
    until(lambda: f.hp < 300)
    ok('someone broken is finished, not just cut', 300 - f.hp > 130, f'{300 - f.hp:.0f} damage')
    # by a hair
    p, f = ring(calm=False)
    f.d['attacks'] = [dict(F.KINDS['wickman']['attacks'][0])]
    until(lambda: f.atk and f.atk['t'] > f.atk['wind'] - .08, 300)
    h = p.hp
    p.held['a'] = 1
    g.input('left control')
    until(lambda: p.edge > 0, 30)
    ok('slipping a blow by a hair slows them and sharpens you', p.edge > 0 and g.foe_rate < 1 and p.hp == h)
    # turned
    p, f = ring(calm=False, hp=300)
    f.d['attacks'] = [dict(F.KINDS['wickman']['attacks'][0])]
    until(lambda: f.atk and f.atk['t'] > f.atk['wind'] - .06, 300)
    p.held['right mouse'] = 1
    g.input('right mouse down')
    until(lambda: f.open_t > 0, 30)
    ok('a turned blow leaves them open', f.open_t > 0 and p.hp == g.st.max_hp)
    # nobody is a dummy
    p, f = ring(calm=False, hp=2000)
    g.god = True
    answered = False
    for _ in range(420):
        if not p.act or p.act['struck']:
            g.input('j')
            g.input('j up')
        p.breath = 90
        f.post = 0
        step(1)
        answered = answered or bool(f.atk and f.atk['t'] > f.atk['wind'])
    ok('hit them for ever and they answer', answered)
    g.god = False
    print('COMBAT', 'ALL WELL' if not BAD else f'BROKEN: {BAD}')


if __name__ == '__main__':
    main()
