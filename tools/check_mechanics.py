"""
check_mechanics.py  -  The moving parts, tried honestly.

  * The Overlit: every state of every pole you can walk to, so no shadow is ever needed to reach its own pole,
    and no combination strands you.
  * The Count: a person who can only walk rides the teeth of the clock across the pit.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import DT, g, start, step   # noqa: E402


def overlit():
    start('overlit', 'start', flags={'woke': 1})
    a, lv = g.area, g.lv
    for b in a.bridges:
        b.force(False)
    comp = {}

    def region(c):
        for r, cells in comp.items():
            if c in cells:
                return r
        comp[len(comp)] = lv.reach(c)
        return len(comp) - 1

    def near(x, z):
        i, j = lv.cell(x, z)
        for r in range(3):
            for u in range(-r, r + 1):
                for v in range(-r, r + 1):
                    if lv.passable(i + u, j + v, i + u, j + v) and not lv.nofloor[i + u, j + v]:
                        return region((i + u, j + v))
    P = [(near(p.x, p.z), p) for p in a.poles]
    ends = {id(b): (region(b.ends[0]), region(b.ends[1])) for b in a.bridges}
    mark = [near(*a.c(65, 36)), near(*a.c(17, 28))]
    from game.things import Gift, Hearth, NPC, Note, Use
    things = [(type(t).__name__, getattr(t, 'uid', '') or getattr(t, 'key', ''), near(t.x, t.z)) for t in g.things if isinstance(t, (Gift, Hearth, NPC, Note, Use))]
    tip = next(near(t.x, t.z) for t in g.things if isinstance(t, Use) and 'brass tip' in str(t.label()))
    x, z, *_ = a.spawns['start']
    s0 = (region(lv.cell(x, z)), tuple(0 for _ in P), frozenset())
    boss = near(*a.c(41, 92))
    seen, q, nxt = {s0}, [s0], {}
    while q:
        s = q.pop()
        r, ks, fl = s
        out = []
        got = set(fl)
        for i in (0, 1):
            if mark[i] == r:
                got.add(f'mark{i}')
        if {'mark0', 'mark1'} <= got:
            got.add('pole_known')
        if tip == r:
            got.add('pole_tip')
        if got != set(fl):
            out.append((r, ks, frozenset(got)))
        for i, (pr, p) in enumerate(P):
            if pr == r:
                k = ks[i]
                for _ in p.stops:
                    k = (k + 1) % len(p.stops)
                    if len(p.stops[k]) < 3 or p.stops[k][2] in fl:
                        break
                out.append((r, ks[:i] + (k,) + ks[i + 1:], fl))
            for b in p.stops[ks[i]][1]:
                u, v = ends[id(b)]
                if r in (u, v):
                    out.append((v if r == u else u, ks, fl))
        nxt[s] = out
        for n in out:
            if n not in seen:
                seen.add(n)
                q.append(n)
    regs = {s[0] for s in seen}
    bad = [t for t in things if t[2] not in regs]
    # from anywhere, can you still get to the boss?
    back = {}
    for s, o in nxt.items():
        for n in o:
            back.setdefault(n, []).append(s)
    good = {s for s in seen if s[0] == boss}
    q = list(good)
    while q:
        for n in back.get(q.pop(), []):
            if n not in good:
                good.add(n)
                q.append(n)
    print(f'overlit: {len(comp)} islands, {len(regs)} walkable to, {len(seen)} states, boss reachable {boss in regs}, stranded states {len(seen - good)}, out of reach {bad or "none"}')
    return boss in regs and not (seen - good) and not bad


def fresh():
    from game.areas.count import Plat
    start('count', 'start', flags={'woke': 1})
    for f in list(g.foes):
        f.remove()
    g.foes.clear()
    g.script = None
    return [t for t in g.things if isinstance(t, Plat)]


def walk(x, z, r=.35, limit=600):
    p = g.p
    for _ in range(limit):
        if math.hypot(x - p.x, z - p.z) < r:
            break
        p.yaw = math.degrees(math.atan2(x - p.x, z - p.z))
        p.held['w'] = 1
        g.update(DT)
    p.held['w'] = 0
    step(8)


def shore(q, end):
    """The nearest dry floor to one end of a tooth's path."""
    lv = g.lv
    x, z, y = q.pts[end]
    best = None
    for i in range(lv.nx):
        for j in range(lv.nz):
            if not lv.solid[i, j] and not lv.nofloor[i, j] and abs(lv.floor[i, j] - y) < .3:
                cx, cz = g.area.c(i, j)
                d = math.hypot(cx - x, cz - z)
                if best is None or d < best[0]:
                    best = (d, cx, cz)
    return best


def ride():
    ok = True
    for name, legs in (('left', [0, 2, 4]), ('right', [1, 3, 4])):
        pl = fresh()
        p = g.p
        for n in legs:
            q = pl[n]
            da, ax, az = shore(q, 0)
            db, bx, bz = shore(q, 1)
            sx, sz, sy = q.pts[0]
            tx, tz, ty = q.pts[1]
            if n == legs[0]:
                p.place(ax, sy, az, 0)
            else:
                walk(ax, az)
            p.hp, t = g.st.max_hp, 0
            while math.hypot(q.x - sx, q.z - sz) > .05 or (g.clock / q.period + q.phase) % 1 > .12:      # wait for it to stop here
                g.update(DT)
                t += DT
                if t > 30:
                    break
            t0 = g.clock
            walk(sx, sz, .5, 120)
            aboard = abs(p.y - q.y) < .3 and abs(p.x - q.x) < q.w / 2
            while math.hypot(q.x - tx, q.z - tz) > .05 and g.clock - t0 < 12:
                g.update(DT)
            walk(bx, bz, .5, 120)
            good = abs(p.y - ty) < .3 and p.hp > .9 * g.st.max_hp
            print(f'count: {name}: tooth {n}: aboard {aboard}, across {good}, gaps to shore {da:.1f}/{db:.1f}, {g.clock - t0:.1f}s')
            ok = ok and good
            if not good:
                break
    fresh()
    p = g.p
    x, z = g.area.c(34, 17)
    p.place(x, 0, z, 90)
    step(5)
    x, z = g.area.c(28, 22)
    p.x, p.z, p.y, p.grounded = x, z, 1, False
    step(200)
    print(f'count: after a fall: y {p.y:.1f}, light {p.hp:.0f}/{g.st.max_hp}, dead {p.dead}')
    return ok and p.y > -1 and not p.dead


if __name__ == '__main__':
    r = [overlit(), ride()]
    print('ALL WELL' if all(r) else 'BROKEN')
    sys.exit(0 if all(r) else 1)
