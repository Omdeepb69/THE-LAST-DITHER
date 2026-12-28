"""check_arenas.py  -  Can you get out of a boss fight?

    python tools/check_arenas.py [area,area...]

Floods outwards from every boss with the veils shut and every door open, on foot and jumping.  It must not
reach the place you came in from.  With the veils open it must: otherwise the check itself is broken.
"""
import math
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import g, start   # noqa: E402
from game.things import Door   # noqa: E402

JUMP, Q = 1.15, .4
AREAS = ['valley', 'halftone', 'drafting', 'overlit', 'under', 'count', 'pier']


def flood(lv, x, y, z, up, reach):
    seen, dq = {(0, 0): y}, deque([(0, 0)])
    while dq:
        c = dq.popleft()
        yy = seen[c]
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c[0] + d[0], c[1] + d[1])
            if n in seen or abs(n[0]) * Q > reach or abs(n[1]) * Q > reach:
                continue
            nx, nz = x + n[0] * Q, z + n[1] * Q
            for h in (0, up) if up else (0,):
                if lv.free(nx, nz, yy + h):
                    f = lv.floor_at(nx, nz, yy + h)
                    if f > -30:
                        seen[n] = f
                        dq.append(n)
                        break
    return seen


def main(areas):
    bad = 0
    for area in areas:
        start(area, 'start', flags=dict(woke=1, met_oshemi=1, stone0=1, stone1=1, stone2=1))
        g.queue.clear()
        for t in g.things:
            if isinstance(t, Door):
                t.c.on = False
        for a in getattr(g.area, '_arena', []):
            ox, oy, oz = a['outside']
            y = g.lv.floor_at(a['x'], a['z'], a['outside'][1] + 1.5)
            res = []
            for shut, up in ((False, 0), (True, 0), (True, JUMP)):
                for v in a['gates']:
                    v.close() if shut else v.open()
                s = flood(g.lv, a['x'], y, a['z'], up, max(a['rad'], abs(ox - a['x']), abs(oz - a['z'])) + 8)
                res.append(any(math.hypot(a['x'] + c[0] * Q - ox, a['z'] + c[1] * Q - oz) < 1 for c in s))
            ok = res == [True, False, False]
            bad += not ok
            print(f'arena {area}/{a["kind"]}: open {"leads out" if res[0] else "IS NOT CONNECTED"}, shut {"LEAKS" if res[1] else "holds"}, shut and jumping {"LEAKS" if res[2] else "holds"}', flush=True)
            for v in a['gates']:
                v.open()
    print('ARENAS', 'ALL HOLD' if not bad else f'{bad} WRONG')


if __name__ == '__main__':
    main(sys.argv[1].split(',') if len(sys.argv) > 1 else AREAS)
