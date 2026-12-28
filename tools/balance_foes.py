"""balance_foes.py  -  One of each, one at a time, at the strength you'd have where you first meet it."""
import math
import random
import sys

import balance as B
from harness import DT, g
from game import foes as F

WHERE = {'valley': (300, 'straightedge', 0, ['gloomer', 'wickman', 'half', 'cantor', 'gatepost', 'hound', 'other']), 'halftone': (2200, 'straightedge', 1, ['half', 'folded', 'gatepost']),
         'drafting': (5500, 'halfmoon', 1, ['quillman', 'folded', 'inkling', 'tickman']), 'overlit': (12000, 'halfmoon', 3, ['afterimage', 'sunstruck', 'other']), 'count': (34000, 'halfmoon', 5, ['tickman', 'sunstruck', 'folded'])}
for area, (grain, w, plus, kinds) in WHERE.items():
    for k in kinds:
        R = []
        for seed in range(3):
            random.seed(seed)
            g.script, g.script_stack = None, []
            g.new_game()
            st = g.st
            for i in range(B.level_for(grain) - 1):
                st.stats[('light', 'edge', 'breath', 'light', 'edge')[i % 5]] += 1
            st.weapons, st.slots, st.slot = {'doomstring': 0, w: plus}, ['doomstring', w], 1
            st.flags['woke'] = 1
            g.load(area, 'start')
            g.mode, g.fade_v, g.fade_to = 'play', 0, 0
            for f in list(g.foes):
                f.remove()
            g.foes.clear()
            p = g.p
            x, z = next(((p.x + math.sin(a) * 6, p.z + math.cos(a) * 6) for a in [q * .4 for q in range(16)] if g.lv.free(p.x + math.sin(a) * 6, p.z + math.cos(a) * 6, g.lv.floor_at(p.x + math.sin(a) * 6, p.z + math.cos(a) * 6, 99), .8)), (p.x, p.z + 4))
            f = F.make(g, k, x, z)
            f.uid = None
            g.foes.append(f)
            f.wake()
            H = B.Fighter(.6, random.Random(seed))
            t, h0 = 0, st.max_hp
            st.flasks = 0
            while f.alive and not p.dead and t < 60:
                H.step([f])
                g.update(DT)
                t += DT
            R.append((not f.alive, t, 1 - max(0, p.hp) / h0))
        print(f"{area:9} {k:11} won {sum(r[0] for r in R)}/3  {sum(r[1] for r in R) / 3:5.1f}s  light lost {sum(r[2] for r in R) / 3 * 100:3.0f}%", flush=True)
