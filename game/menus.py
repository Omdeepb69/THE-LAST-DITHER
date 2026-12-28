"""menus.py  -  The hearth, the shop, the forge, the pause.  All of them are one Panel."""
import os

from ursina import window

from .state import CHARMS, SAVE_DIR, WEAPONS, State, level_cost, save_settings
from .things import give

STATS = [('light', 'Light', 'How much of you there is.'), ('breath', 'Breath', 'How long you can keep moving.'), ('edge', 'Edge', 'How deep anything you hold will cut.'), ('string', 'Voice', 'How hard the Doomstring screams, and how long it can go on.')]


def options(g):
    s = g.settings

    def adj(k, step, lo, hi):
        def f(d):
            s[k] = round(max(lo, min(hi, s[k] + d * step)), 2)
            g.snd.master = s['volume']
            g.snd.music_vol = s['music']
            g.snd.voice_vol = s['voice']
            g.r.set_fx(gain=s['bright'])
            save_settings(s)
        return f

    def flip(k):
        def f(d=1):
            s[k] = not s[k]
            save_settings(s)
        return f

    def full(d=1):
        window.fullscreen = not window.fullscreen

    def rows():
        bar = lambda v, hi: '|' * int(v / hi * 10 + .5)   # noqa: E731
        r = [('sens', 'Look speed', .1, .2, 3), ('fov', 'Field of view', 5, 70, 110), ('bright', 'Brightness', .1, .6, 1.8), ('volume', 'Sound', .1, 0, 1), ('music', 'Music', .1, 0, 1), ('voice', 'Voices', .05, 0, 1), ('shake', 'Screen shake', .25, 0, 1.5)]
        out = [dict(label=n, right=f'<  {s[k]:g}  >', adj=adj(k, st, lo, hi)) for k, n, st, lo, hi in r]
        out += [dict(label='Invert look', right='yes' if s['invert_y'] else 'no', act=flip('invert_y'), adj=flip('invert_y')),
                dict(label='Lighter blows', right='yes' if s['gentle'] else 'no', act=flip('gentle'), adj=flip('gentle')),
                dict(label='Blows turn toward them', right='yes' if s['assist'] else 'no', act=flip('assist'), adj=flip('assist')),
                dict(label='Touchpad while running', right='on' if s['touchpad'] else 'off', act=flip('touchpad'), adj=flip('touchpad')),
                dict(label='Fullscreen', right='yes' if window.fullscreen else 'no', act=full, adj=full)]
        return out
    g.ui.panel('Options', rows, width=270, detail=False, foot='A / D change     Esc back')


KEYS = [('W A S D', 'move'), ('Shift, or tap W twice', 'run'), ('Space', 'jump. A blow from the air lands harder'), ('Tap Shift, Ctrl, Z', 'slip aside: nothing touches you for a moment'), ('Arrow keys', 'look around without a mouse'), ('J, C, left button', 'cut    (keep it held: the longer, the heavier)'), ('... running, or out of a slip', 'a different cut'), ('... at someone BROKEN', 'finish it'), ('L, B', 'heavy cut'), ('K, V, right button', 'guard, turn a WHITE blow at the last instant'), ('J or K, with the bow', 'hold to draw, let go to loose'),
        ('F', "the weapon's art, paid for in voice"), ('R', 'drink an ember'), ('G', 'raise or lower the lantern'), ('Q', 'lower your weapon. It means something'), ('1 to 9', 'each weapon has its own number'), ('X, wheel', 'the last one, the next one'), ('Middle button, T', 'hold your gaze on one of them'),
        ('E', 'speak, take, open'), ('H', 'ask the small light the way'), ('Tab', 'what you carry'), ('M', 'the map'), ('F11', 'fullscreen')]


def controls(g):
    g.ui.panel('Hand and Feet', lambda: [dict(label=a, right=b) for a, b in KEYS], width=400, detail=False)


def pause(g):
    st = g.st

    def quit_title():
        g.ui.close_all()
        g.save()
        g.to_title()

    def rows():
        return [dict(label='Go on', act=lambda: g.ui.pop(), desc=''), dict(label='Options', act=lambda: options(g)), dict(label='Hand and Feet', act=lambda: controls(g)), dict(label='What you are', act=lambda: status(g)),
                dict(label='Leave for now', act=quit_title), dict(label='Quit', act=lambda: g.quit())]
    t = int(st.time)
    g.ui.panel('Held Still', rows, width=210, detail=False, foot=f'{t // 3600}h {t % 3600 // 60:02d}m    out {st.deaths} times')


def status(g):
    st = g.st

    def rows():
        r = [dict(label=n, right=str(st.stats[k]), desc=d) for k, n, d in STATS]
        r += [dict(label=WEAPONS[w]['name'], right=f'+{v}', icon=w, desc=f"{WEAPONS[w]['trait']}\n\nArt: {WEAPONS[w]['art']}. {WEAPONS[w]['art_desc']}") for w, v in st.weapons.items()]
        r += [dict(label=CHARMS[c][0], right='worn' if c in st.worn else '', icon=c, desc=CHARMS[c][1]) for c in st.charms]
        return r
    g.ui.panel('What You Are', rows, width=220, sub=lambda: f'level {st.level}')


def level_up(g):
    st = g.st

    def up(k):
        def f():
            st.grain -= level_cost(st.level)
            st.stats[k] += 1
            g.p.hp, g.p.breath, g.p.scream = st.max_hp, st.max_st, st.max_scream
            g.snd.play('level', .8)
            g.save()
        return f

    def rows():
        c = level_cost(st.level)
        ok = st.grain >= c
        show = {'light': lambda: f'{st.max_hp} > {st.max_hp + 9}', 'breath': lambda: f'{st.max_st} > {st.max_st + 6}', 'edge': lambda: f"cuts x{1 + .055 * st.stats['edge']:.2f} > x{1 + .055 * (st.stats['edge'] + 1):.2f}",
                'string': lambda: f"arrows x{1 + .055 * st.stats['string']:.2f} > x{1 + .055 * (st.stats['string'] + 1):.2f}"}
        return [dict(label=n, right=str(st.stats[k]), desc=f'{d}\n\n{show[k]()}\n\nCosts {c} grain.', act=up(k), on=ok) for k, n, d in STATS]
    g.ui.panel('Put It Back', rows, width=180, sub=lambda: f'{st.grain} / {level_cost(st.level)} grain')


def charms(g):
    st = g.st

    def tog(c):
        def f():
            if c in st.worn:
                st.worn.remove(c)
            elif len(st.worn) < st.charm_slots:
                st.worn.append(c)
            else:
                g.toast('The cord is full. Take one off first.')
        return f

    def rows():
        return [dict(label=CHARMS[c][0], right='worn' if c in st.worn else '', icon=c, desc=CHARMS[c][1], act=tog(c)) for c in st.charms] or [dict(label='Nothing on the cord yet', on=False, desc='Charms are kept by the dead, the strong, and one shopkeeper.')]
    g.ui.panel('The Cord', rows, width=210, sub=lambda: f'{len(st.worn)} of {st.charm_slots}')


HEARTHS = {}


def travel(g, here):
    from .areas import HEARTH_NAMES
    st = g.st

    def go(h):
        def f():
            g.ui.close_all()
            st.hearth = h
            g.travel(h.split(':')[0], h)
        return f

    def rows():
        return [dict(label=HEARTH_NAMES[h][0], right=HEARTH_NAMES[h][1], act=go(h), on=h != here) for h in HEARTH_NAMES if h in st.hearths]
    g.ui.panel('From Fire to Fire', rows, width=300, detail=False)


def hearth(g, h):
    st = g.st

    def rows():
        r = [dict(label='Put grain back in', desc=f'Grow stronger. You hold {st.grain}; it asks for {level_cost(st.level)}.', act=lambda: level_up(g)), dict(label='The cord', desc='Choose which charms you wear.', act=lambda: charms(g)),
             dict(label='Sit a while', desc='Everything you put out has got up again. That is how it works, with fires.', act=lambda: g.ui.pop())]
        if len(st.hearths) > 1:
            r.insert(2, dict(label='From fire to fire', desc='Go to another hearth you have lit.', act=lambda: travel(g, h.hid)))
        return r
    g.snd.play('rest', .8)
    g.ui.panel(h.name, rows, width=190, foot='W / S choose    E take    Esc leave', sub=lambda: f'{st.grain} grain')


def forge(g):
    st = g.st
    cost = [1, 2, 4, 6, 9, 13, 18]

    def up(w):
        def f():
            n = st.weapons[w]
            st.clinker -= cost[n]
            st.grain -= 60 * (n + 1) * (n + 1)
            st.weapons[w] += 1
            g.snd.play('forge', .9)
            g.save()
        return f

    def rows():
        out = []
        for w, n in st.weapons.items():
            d = WEAPONS[w]
            if n >= len(cost):
                out.append(dict(label=f"{d['name']} +{n}", icon=w, on=False, right='done', desc='"I can\'t do better than that. Nobody can. I checked."'))
                continue
            gr = 60 * (n + 1) * (n + 1)
            out.append(dict(label=f"{d['name']} +{n}", icon=w, right=f'{cost[n]} clinker', on=st.clinker >= cost[n] and st.grain >= gr, act=up(w),
                            desc=f"Cuts {round(st.power(w))}, after: {round(d['power'] * (1 + .14 * (n + 1)) * st.power(w) / (d['power'] * (1 + .14 * n)))}.\n\nCosts {cost[n]} clinker and {gr} grain.\n\n{d['trait']}"))
        return out
    g.ui.panel("Tobaru's Bench", rows, width=230, sub=lambda: f'{st.clinker} clinker  {st.grain} grain')


STOCK = [('charm', 'c_moth', 180, None), ('clinker', 2, 160, 'a'), ('ember', 1, 420, None), ('charm', 'c_quill', 520, 'boss_doorward'), ('clinker', 3, 520, 'b'), ('kindling', 1, 900, 'boss_mag'), ('charm', 'c_door', 760, 'boss_mag'),
         ('clinker', 5, 1500, 'c'), ('ember', 1, 2200, 'boss_redactor'), ('pocket', 1, 2600, 'boss_redactor'), ('clinker', 10, 4800, 'd'), ('charm', 'c_seven', 3000, 'boss_shadow'), ('kindling', 1, 5200, 'saw_eclipse')]
GATE = {'a': None, 'b': 'boss_doorward', 'c': 'boss_redactor', 'd': 'boss_shadow'}


def shop(g):
    st = g.st
    names = {'clinker': lambda v: f'Clinker x{v}', 'ember': lambda v: 'A Kept Ember', 'kindling': lambda v: 'Kindling', 'pocket': lambda v: 'A Knot in the Cord', 'charm': lambda v: CHARMS[v][0]}
    descs = {'clinker': lambda v: 'What is left when a light burns right down. Tobaru uses it.', 'ember': lambda v: 'You can carry one more.', 'kindling': lambda v: 'Every ember gives back more light.', 'pocket': lambda v: 'You can wear one more charm.', 'charm': lambda v: CHARMS[v][1]}

    def buy(i, k, v, p):
        def f():
            st.grain -= p
            st.gone.append(f'shop{i}')
            give(g, k, v)
            g.save()
        return f

    def rows():
        out = []
        for i, (k, v, p, need) in enumerate(STOCK):
            need = GATE.get(need, need)
            if f'shop{i}' in st.gone or need and not st.has(need):
                continue
            p = p // 2 if st.has('pair_ending') else p
            out.append(dict(label=names[k](v), right=str(p), icon=v if k == 'charm' else {'clinker': 'clinker', 'ember': 'ember', 'kindling': 'ember'}.get(k, 'grain'), desc=descs[k](v), on=st.grain >= p, act=buy(i, k, v, p)))
        return out or [dict(label='Sold out', on=False, desc='"I am out of other people\'s things. I feel rather light."')]
    g.ui.panel('Other People\'s Things', rows, width=230, sub=lambda: f'{st.grain} grain')


def title(g):
    from .title import begin

    def rows():
        s = os.path.exists(State.path())
        r = []
        if s:
            r.append(dict(label='Go on', act=lambda: begin(g, True)))
            q = State.load()
            if q and q.ending:
                n = ['third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth'][min(q.waking, 6)]
                r.append(dict(label=f'Wake up the forty-{n} time', act=lambda: begin(g, False, True)))
        r.append(dict(label='Wake up' if not s else 'Wake up again, from the start', act=lambda: (confirm(g) if s else begin(g, False))))
        r += [dict(label='Options', act=lambda: options(g)), dict(label='Hand and Feet', act=lambda: controls(g)), dict(label='Quit', act=lambda: g.quit())]
        return r
    p = g.ui.panel('', rows, back=False, width=230, detail=False)
    return p


def confirm(g):
    from .title import begin
    g.ui.panel('This lets the old one go out', lambda: [dict(label='Keep it', act=lambda: g.ui.pop()), dict(label='Let it go. Begin again', act=lambda: begin(g, False))], width=260, detail=False)
