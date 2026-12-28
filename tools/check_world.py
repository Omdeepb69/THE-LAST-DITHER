"""check_world.py  -  Builds a place, draws it from above, and proves that everything in it can be walked to.

    python tools/check_world.py halftone out.png
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[1:]
from harness import g, start   # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402

from game.things import Door, Gift, Hearth, Note, NPC, Trigger, Use, Veil, Exit, DarkDoor, Lamp   # noqa: E402

ALL = ['boss_doorward', 'boss_mag', 'boss_dam', 'boss_three', 'boss_redactor', 'boss_shadow', 'boss_namue', 'boss_apogee']


def check(area, out=None, flags=None, K=9):
    start(area, 'start', flags=flags or {'woke': 1})
    lv = g.lv
    for b in lv.boxes:                       # doors and shadow bridges count as open
        pass
    on = {}
    for t in g.things:
        if isinstance(t, (Door, DarkDoor, Veil)):
            t.c.on = False
    for b in getattr(g.area, 'bridges', []):
        b.force(True)
    x, z, *_ = g.area.spawns['start']
    seen = lv.reach(lv.cell(x, z))
    extra = getattr(g.area, 'links', lambda: [])()
    ch = True
    while ch:
        ch = False
        for a, b in extra:
            if a in seen and b not in seen:
                seen |= lv.reach(b)
                ch = True
    bad = []

    def near(x, z, r=1):
        i, j = lv.cell(x, z)
        return any((i + a, j + b) in seen for a in range(-r, r + 1) for b in range(-r, r + 1))
    for t in g.things:
        if isinstance(t, (Trigger,)):
            continue
        if not near(t.x, t.z):
            bad.append((type(t).__name__, getattr(t, 'uid', None) or getattr(t, 'key', None) or getattr(t, 'name', None) or getattr(t, 'text', ''), lv.cell(t.x, t.z)))
    for f in g.foes:
        if not near(f.x, f.z, 0) or f.y < -50:
            bad.append(('foe', f.kind, lv.cell(f.x, f.z), round(f.y, 1)))
    for k, s in g.area.spawns.items():
        if not near(s[0], s[1], 0):
            bad.append(('spawn', k, lv.cell(s[0], s[1])))
    n = sum(1 for i in range(lv.nx) for j in range(lv.nz) if not lv.solid[i, j] and not lv.nofloor[i, j])
    print(f'{area}: {n} floor cells, {len(seen)} reached, {len(g.foes)} foes, {len(g.things)} things; unreachable: {bad or "none"}')
    if out:
        im = Image.new('RGB', (lv.nx * K, lv.nz * K), (12, 12, 14))
        d = ImageDraw.Draw(im)
        for i in range(lv.nx):
            for j in range(lv.nz):
                if lv.solid[i, j]:
                    continue
                q = (i * K, (lv.nz - 1 - j) * K, i * K + K - 1, (lv.nz - j) * K - 1)
                L = lv.lit[i, j]
                f = lv.floor[i, j]
                c = (20, 10, 40) if lv.nofloor[i, j] else tuple(int(min(255, 60 + f * 9 + v * 110)) for v in L)
                if (i, j) not in seen and not lv.nofloor[i, j]:
                    c = (150, 20, 40)
                d.rectangle(q, fill=tuple(max(0, v) for v in c))

        def m(x, z):
            return (x - lv.ox) / 2 * K, (lv.nz - (z - lv.oz) / 2) * K
        for c in lv.cyls:
            a, b = m(c[0], c[1])
            d.ellipse((a - 3, b - 3, a + 3, b + 3), outline=(120, 120, 130))
        cols = {Hearth: (255, 140, 40), Gift: (255, 255, 120), Note: (240, 240, 240), NPC: (90, 220, 255), Use: (120, 255, 160), Exit: (120, 255, 160), Door: (255, 90, 255), DarkDoor: (150, 60, 255), Veil: (200, 200, 255), Lamp: (255, 200, 120)}
        for t in g.things:
            if type(t) in cols:
                a, b = m(t.x, t.z)
                d.rectangle((a - 4, b - 4, a + 4, b + 4), fill=cols[type(t)])
        for f in g.foes:
            a, b = m(f.x, f.z)
            d.ellipse((a - 4, b - 4, a + 4, b + 4), fill=(230, 40, 60))
            d.text((a + 5, b - 5), f.kind[:4], fill=(255, 150, 150))
        im.save(out)
    return bad


if __name__ == '__main__':
    check(ARGS[0], ARGS[1] if len(ARGS) > 1 else None)
