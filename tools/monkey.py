"""monkey.py  -  Somebody's little brother has the keyboard.   python tools/monkey.py <seconds per area> [seed] [areas]"""
import os
import random
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import DT, g, start   # noqa: E402
from game import menus   # noqa: E402
from game.state import CHARMS, WEAPONS   # noqa: E402

KEYS = ['left mouse down', 'left mouse up', 'space', 'left control', 'left shift', 'left shift up', 'r', 'f', 'x', '1', '2', 'q', 'g', 't', 'e', 'e', 'e', 'h', 'm', 'tab', 'escape', 'w', 's', 'a', 'd', 'enter', 'right mouse down', 'scroll up', 'up arrow', 'down arrow']


def run(area, sec, seed):
    g.quit = lambda: None                                     # it may not switch us off
    menus.window = type('W', (), {'fullscreen': False, 'aspect_ratio': 16 / 9})()       # there is no window to resize
    r = random.Random(seed)
    random.seed(seed)
    g.script, g.script_stack, g.finale = None, [], None
    ws = r.sample(list(WEAPONS), 2)
    flags = {'woke': 1, 'lantern': 1}
    if r.random() < .5:
        flags.update({k: 1 for k in ('boss_doorward', 'brazier', 'boss_mag', 'square_even', 'table', 'boss_three', 'three_spared', 'boss_redactor', 'knows_name', 'pole_known', 'pole_tip', 'saw_eclipse', 'boss_apogee')})
    start(area, 'start', flags=flags, weapons={'doomstring': 1, **{w: r.randrange(5) for w in ws}}, slots=['doomstring', ws[0]], charms=list(CHARMS), worn=r.sample(list(CHARMS), 2), grain=9000, clinker=40, items=['lens', 'pupil'])
    p, t, n = g.p, 0, 0
    last = []
    spots = [(q.x, q.z) for q in g.things + g.foes]
    while t < sec:
        t += DT
        p = g.p
        if r.random() < .05:
            for k in ('w', 'a', 's', 'd', 'shift', 'right mouse'):
                p.held[k] = r.random() < (.6 if k == 'w' else .22)
        p.yaw += r.uniform(-9, 9)
        if r.random() < .13:
            k = r.choice(KEYS)
            last = (last + [k])[-12:]
            g.input(k)
        if r.random() < .004 and g.mode == 'play' and g.lv and g.area.id == area:         # get about a bit
            x, z = r.choice(spots)
            y = g.lv.floor_at(x + 1, z - 1, 999)
            if y > -50 and g.lv.free(x + 1, z - 1, y, .4):
                p.place(x + 1, y, z - 1)
        g.update(DT)
        n += 1
    stuck = g.mode == 'scene' and g.script is None or g.mode == 'title'
    return f'{area:9} seed {seed}: {sec:.0f}s ok, mode {g.mode}, in {g.area.id}, deaths {g.st.deaths}, killed {len(g.st.names)}' + ('  << MODE STUCK' if stuck else ''), last


if __name__ == '__main__':
    sec = float(sys.argv[1]) if len(sys.argv) > 1 else 60
    s0 = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    areas = sys.argv[3].split(',') if len(sys.argv) > 3 else ['valley', 'halftone', 'drafting', 'overlit', 'under', 'count', 'pier']
    bad = 0
    for i, a in enumerate(areas):
        try:
            print(run(a, sec, s0 + i)[0], flush=True)
        except Exception:   # noqa: BLE001
            bad += 1
            print(f'{a} seed {s0 + i}: CRASH mode={g.mode}\n' + '\n'.join(traceback.format_exc().strip().split('\n')[-7:]), flush=True)
    print('MONKEY', 'found nothing' if not bad else f'broke {bad}')
