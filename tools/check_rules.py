"""check_rules.py  -  The promises: what stays dead, who has the bow, who shows you the way, and your feet.

    python tools/check_rules.py [feet|valley|sopemaru|touchpad]
"""
import math
import os
import stat
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import g, start, step   # noqa: E402
from ursina import held_keys   # noqa: E402

BAD = []


def ok(what, yes, note=''):
    print('ok  ' if yes else 'BAD ', what, note, flush=True)
    if not yes:
        BAD.append(what)


def quiet(n, empty=True):
    for _ in range(n):
        g.p.hp = g.st.max_hp
        if empty:
            g.p.iframe = 1
        step(1)


def feet():
    start('halftone', 'start', flags=dict(woke=1))
    g.queue.clear()
    p = g.p
    for f in list(g.foes):
        f.remove()
    g.foes.clear()
    step(30)
    y0 = p.y
    g.input('space')
    top, n = 0, 0
    for n in range(90):
        step(1)
        top = max(top, p.y - y0)
        if n > 5 and p.grounded:
            break
    ok('Space jumps', .9 < top < 1.3, f'{top:.2f} m high, {n / 60:.2f} s')
    ok('and you land where you left', abs(p.y - y0) < .05)
    step(30)
    g.input('left shift')
    step(4)
    g.input('left shift up')
    step(2)
    ok('a tap of Shift is a dash', p.dash_t > 0 and p.iframe > 0)
    step(60)
    g.input('left shift')
    step(30)
    g.input('left shift up')
    step(2)
    ok('Shift held is not', p.dash_t <= 0)
    step(30)
    g.input('left control')
    step(2)
    ok('Ctrl is a dash', p.dash_t > 0)
    step(60)
    yaw, x, z = p.yaw, p.x, p.z
    held_keys['w'] = held_keys['right arrow'] = 1
    step(30)
    held_keys['w'] = held_keys['right arrow'] = 0
    ok('arrow keys turn you while you walk', 30 < (p.yaw - yaw) % 360 < 120 and math.hypot(p.x - x, p.z - z) > 1, f'{(p.yaw - yaw) % 360:.0f} degrees in half a second')
    step(30)
    g.input('space')
    step(8)
    g.input('j')
    g.input('j up')
    step(4)
    ok('you can cut in the air', p.act is not None and not p.grounded)


def die():
    g.p.iframe = 0
    g.p.hp = 0
    g.p.check_death()
    for _ in range(900):
        step(1)
        if g.mode == 'play' and not g.p.dead:
            break
    g.queue.clear()
    step(60)


def valley():
    g.new_game()
    g.load('valley', 'start')
    g.mode, g.fade_v, g.fade_to = 'play', 0, 0
    g.queue.clear()
    step(20)
    ok('you wake with only the sword', list(g.st.weapons) == ['straightedge'])
    s = g.area.stones[0]
    s.struck('arrow')
    ok('no Stone wakes before you have met Oshemi', not s.lit)
    g.st.set('met_oshemi')
    ids = [f.uid for f in g.foes if f.uid and not f.elite and not f.boss][:12]
    there = lambda: sum(1 for f in g.foes if f.uid in ids and f.alive)   # noqa: E731

    def put_out():
        for f in list(g.foes):
            if f.uid in ids and f.alive:
                f.die()
        quiet(150)
        g.queue.clear()
    ok('twelve of them to begin with', there() == 12)
    put_out()
    die()
    ok('dying does not bring them back', there() == 0, f'{there()} back')
    g.save()
    g.continue_game()
    ok('nor does closing the game', there() == 0, f'{there()} back')
    g.mode = 'play'
    g.rest('valley:camp')
    ok('resting does', there() == 12)
    put_out()
    for s in g.area.stones:
        s.struck('arrow')
        for _ in range(400):
            step(1)
            if g.script is None and g.mode == 'play' and not g.queue and s.lit:
                break
    quiet(120)
    ok('three Stones are lit', g.area.woken() == 3)
    g.rest('valley:camp')
    ok('after that not even resting does', there() == 0, f'{there()} back')
    die()
    ok('and the Stones stay lit when you die', g.area.woken() == 3 and all(s.lit for s in g.area.stones) and there() == 0)
    f = next(f for f in g.foes if f.uid and not f.boss and f.alive)
    f.die()
    quiet(130)
    ok('anyone you put out later stays out too', f.uid in g.st.gone)


def follow(s, limit):
    """Walk after him, as a person would."""
    p = g.p
    for n in range(limit * 60):
        d = math.hypot(s.x - p.x, s.z - p.z)
        if d > 6 and g.mode == 'play':
            x, z = p.x + (s.x - p.x) / d * .1, p.z + (s.z - p.z) / d * .1
            p.x, p.z, p.y = x, z, g.lv.floor_at(x, z, p.y + 2)
        quiet(1)
        if s.mode != 'lead':
            return n / 60
    return None


def sopemaru():
    start('valley', 'start', flags=dict(woke=1, seen_valley=1, met_sope=1))
    g.queue.clear()
    for f in list(g.foes):
        if not f.boss:
            f.remove()
    g.foes[:] = [f for f in g.foes if f.boss]
    s, p = g.area.sope, g.p
    p.place(s.x - 3, g.lv.floor_at(s.x - 3, s.z, 99), s.z)
    quiet(10)
    ok('he knows the way to the temple', s.lead('temple'), f'{len(s.path)} steps')
    t = follow(s, 60)
    ok('and takes you there', s.mode == 'there' and math.hypot(s.x - g.area.steps[0], s.z - g.area.steps[1]) < 4, f'{t and round(t)} s')
    g.st.set('met_oshemi')
    s.go_home()
    quiet(120)
    ok('and goes home afterwards', s.mode == 'stall' and math.hypot(s.x - s.stall[0], s.z - s.stall[1]) < 1)
    p.place(s.x - 3, g.lv.floor_at(s.x - 3, s.z, 99), s.z)
    s.next()
    left = s.path[-1]
    for i in range(3):
        k = s.goal
        t = follow(s, 90)
        st = g.area.stones[k]
        ok(f'he finds Stone {k}', s.mode == 'there' and 5 < math.hypot(s.x - st.x, s.z - st.z) < 14, f'{t and round(t)} s, stands {math.hypot(s.x - st.x, s.z - st.z):.0f} m off')
        st.struck('arrow')
        for _ in range(900):
            quiet(1)
            if s.mode != 'there':
                break
    ok('when all three are lit he goes home', s.mode in ('away', 'stall'), s.mode)
    quiet(150)
    from game.foes import make
    p.place(s.x - 4, g.lv.floor_at(s.x - 4, s.z, 99), s.z)
    f = make(g, 'wickman', s.x - 7, s.z)
    g.foes.append(f)
    f.wake()
    s.cool = 0
    held = False
    for _ in range(240):
        quiet(1)
        held = held or f.state == 'stag'
    ok('he asks a Wickman to stop, and it does', held)
    left = left and None


def touchpad():
    """With a pretend gsettings: this never touches the real one."""
    d = tempfile.mkdtemp(prefix='dither_pad_')
    val, exe = os.path.join(d, 'val'), os.path.join(d, 'gsettings')
    open(val, 'w').write('true')
    open(exe, 'w').write(f'#!/bin/sh\nif [ "$1" = get ]; then cat {val}; else printf %s "$4" > {val}; fi\n')
    os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR)
    os.environ['PATH'] = d + os.pathsep + os.environ['PATH']
    from game import touchpad as T
    now = lambda: open(val).read().strip()   # noqa: E731
    s = dict(touchpad=True)
    t = T.Touchpad(s)
    t.update(True)
    ok('while you play, the touchpad stays on', now() == 'false')
    t.update(False)
    ok('look away and your own setting is back', now() == 'true')
    t.update(True)
    s['touchpad'] = False
    t.update(True)
    ok('switched off in Options, it is left alone', now() == 'true')
    s['touchpad'] = True
    t.update(True)
    t.held = False                                             # killed, without a goodbye
    T.Touchpad(s)
    ok('and after a crash the next start puts it right', now() == 'true')
    open(val, 'w').write('false')
    T.Touchpad(s).update(True)
    ok('if you had it off already, nothing changes', now() == 'false')


if __name__ == '__main__':
    for n in sys.argv[1:] or ['feet', 'valley', 'sopemaru', 'touchpad']:
        globals()[n]()
    print('RULES', 'ALL KEPT' if not BAD else f'BROKEN: {BAD}')
