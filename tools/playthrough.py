"""
playthrough.py  -  Carries one save from the campfire to an ending, through the real interactions.

    python tools/playthrough.py [pass|keep|remainder]

It walks nowhere (check_world.py proves the walking) and it can't lose (balance.py is for that): it is
the plot that is on trial.  Every door, notice, lever, person, travel point, boss, scene and save.
Anything that can't be done the way a player would do it raises.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import DT, g, shot, step   # noqa: E402
from game.state import State   # noqa: E402

GOAL = sys.argv[1] if len(sys.argv) > 1 else 'pass'
SHOTS = os.environ.get('SHOTS')
LOG = []


class Stuck(Exception):
    pass


def log(*a):
    print('  ', *a, flush=True)


def tick(n=1):
    for _ in range(n):
        if g.mode == 'play' and not g.p.dead:
            g.p.hp = g.st.max_hp
        step(1)


def pump(pick=0, limit=5000, until=None):
    """Read everything; choose when asked.  pick: index or a word in the option."""
    for k in range(limit):
        if until and until():
            return
        tick()
        t = g.ui.talk
        if g.script is None and not t.active and g.mode == 'play' and g.fade_v < .5 and g.fade_fn is None and not until:
            return
        if k % 3 == 0:
            if t.active and t.choices:
                opts = list(t.choices)
                want = pick
                if isinstance(pick, str):
                    want = next((i for i, o in enumerate(opts) if pick.lower() in str(o).lower()), 0)
                if want >= len(opts):
                    want = len(opts) - 1
                t.sel = want
                log('choose', opts[want])
            if t.active or g.mode == 'menu':
                g.input('e' if t.active else 'escape')
    raise Stuck(f'pump: area={g.area.id} near={g.near and g.near.label()} pos={g.p.x:.0f},{g.p.y:.0f},{g.p.z:.0f} script={g.script} mode={g.mode} talk={g.ui.talk.active} fade={g.fade_v}')


def find(what):
    for t in g.things:
        if not getattr(t, 'on', True):
            continue
        if callable(what):
            if what(t):
                return t
        else:
            lb = ''
            try:
                lb = t.label() or ''
            except Exception:   # noqa: BLE001
                pass
            if what.lower() in (str(lb) + ' ' + str(getattr(t, 'uid', '')) + ' ' + str(getattr(t, 'name', '')) + ' ' + str(getattr(t, 'key', ''))).lower():
                return t
    raise Stuck(f'no thing {what!r} in {g.area.id}: ' + ', '.join(sorted({str(t.label()) for t in g.things if t.usable()}))[:600])


def stand_by(t, tries=4):
    for _ in range(tries):
        if stand_once(t):
            return True
        fight()
    return False


def stand_once(t):
    """Somewhere a person could stand and reach it."""
    p, lv = g.p, g.lv
    for r in (1.2, 1.7, 2.2, .7, 2.8):
        for k in range(16):
            a = k / 16 * math.tau
            x, z = t.x + math.sin(a) * r, t.z + math.cos(a) * r
            y = lv.floor_at(x, z, t.y + 1.5)
            if y < -50 or abs(y - t.y) > 1.6 or not lv.free(x, z, y, p.r if hasattr(p, 'r') else .35):
                continue
            p.place(x, y, z, math.degrees(math.atan2(t.x - x, t.z - z)))
            p.pitch = 0
            tick(3)
            if g.near is t:
                return True
    return False


def press_e():
    """E, once the game is listening again."""
    while g.input_eaten > 0:
        tick()
    g.input('e')


def use(what, pick=0, settle=True):
    t = find(what)
    if not stand_by(t):
        raise Stuck(f'cannot reach {what!r} ({type(t).__name__} at {t.x:.1f},{t.y:.1f},{t.z:.1f}); near={g.near}')
    press_e()
    tick(3)
    if settle:
        pump(pick)
    return t


def go(what, to, pick=0):
    use(what, pick, settle=False)
    pump(pick, until=lambda: g.area.id == to and g.mode == 'play' and g.fade_v < .3)
    tick(20)
    pump(pick)
    log(f'-> {to}')


def boss(flag, spare=None):
    a = next(q for q in g.area._arena if q['flag'] == flag)
    ox, oy, oz = a['outside']
    g.p.place(ox, oy, oz, 0)
    tick(5)
    n = 0
    while not g.boss_on:                                      # walk in
        dx, dz = a['x'] - g.p.x, a['z'] - g.p.z
        d = math.hypot(dx, dz)
        x, z = g.p.x + dx / d * .15, g.p.z + dz / d * .15
        if not g.script:
            g.p.place(x, g.lv.floor_at(x, z, g.p.y + 1.6), z, math.degrees(math.atan2(dx, dz)))
        pump(until=lambda: True)
        tick(1)
        if g.ui.talk.active:
            g.input('e')
        n += 1
        if n > 3000:
            raise Stuck(f'{flag}: the fight never begins (d={d:.1f}) mode={g.mode} script={g.script} bs={a.get("bs")} alive={[b.alive for b in a.get("bs") or []]} p={g.p.x:.1f},{g.p.y:.1f},{g.p.z:.1f} trig={[(t.b, t.was, t.on, t.hasy) for t in g.things if type(t).__name__ == "Trigger"]}')
    tick(90)
    n = 0
    seen = set()
    while g.boss_on and not g.finale and n < 9000:
        n += 1
        tick()
        if g.script or g.ui.talk.active or g.mode != 'play':
            if n % 3 == 0 and g.ui.talk.active:
                if g.ui.talk.choices:
                    g.ui.talk.sel = 0
                g.input('e')
            if g.area.id == 'pier' and g.script:
                break
            continue
        for b in list(g.boss_on['bosses']) if g.boss_on else []:
            seen.add(b.phase)
            if spare and b.phase >= spare:                    # stand close, and put it down
                if g.mode == 'play' and not g.p.act:
                    if g.p.weapon == 'doomstring' and b.kind == 'three' and False:
                        g.input('x')
                    x, z = b.x, b.z - 3
                    g.p.place(x, g.lv.floor_at(x, z, g.p.y + 1), z, 0)
                    if not g.p.lowered:
                        g.input('q')
                continue
            if n % 12 == 0 and b.alive:
                b.hit(b.max_hp * .012, 3, b.centre(), (0, 1))
    if g.area.id != 'pier':
        pump()
        tick(260)
        pump()
        if not g.st.has(flag):
            raise Stuck(f'{flag}: fight ended but the flag is not set')
    log(f'boss {flag}: {n / 60:.0f}s of bot time, phases {sorted(seen)}')


def snap(n):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        shot(f'{SHOTS}/{n}.png')


def fight():
    """Put out whatever has followed us."""
    k = 0
    while g.in_combat() and k < 900:
        k += 1
        for f in list(g.foes):
            if f.alive and not f.boss and not getattr(f, 'peace', False) and math.hypot(f.x - g.p.x, f.z - g.p.z) < 40 and k % 10 == 0:
                f.hit(60, 20, f.centre(), (0, 1))
        tick()
    if g.in_combat():
        raise Stuck('the fight will not end: ' + str([(f.kind, f.state, f.alive, round(f.hp)) for f in g.foes if math.hypot(f.x - g.p.x, f.z - g.p.z) < 40][:8]))


def hearth(name=None):
    fight()
    t = find((lambda t: type(t).__name__ == 'Hearth' and (name is None or name in getattr(t, 'hid', ''))))
    if not stand_by(t):
        raise Stuck(f'hearth {name}: at {t.x:.1f},{t.y:.1f},{t.z:.1f} player {g.p.x:.1f},{g.p.y:.1f},{g.p.z:.1f} near={g.near and g.near.label()} usable={t.usable()} combat={g.in_combat()} mode={g.mode} act={g.p.act}')
    g.input('e')
    tick(30)
    pump()
    if name and not any(name in h for h in g.st.hearths):
        raise Stuck(f'hearth {name} not remembered: {g.st.hearths}')


def shoot(t, up):
    """Draw, hold, loose."""
    p, lv = g.p, g.lv
    while p.weapon != 'doomstring':
        w = p.weapon
        g.input('x')
        tick(40)
        if p.weapon == w:
            raise Stuck('cannot swap to the bow')
    for k in range(24):
        a = k / 24 * math.tau
        x, z = t.x + math.sin(a) * 9, t.z + math.cos(a) * 9
        y = lv.floor_at(x, z, 999)
        if y < -50 or not lv.free(x, z, y, .5) or not lv.sees(x, y + 1.6, z, t.x + math.sin(a) * 2, t.y + up, t.z + math.cos(a) * 2):
            continue
        p.place(x, y, z, math.degrees(math.atan2(t.x - x, t.z - z)))
        p.pitch = math.degrees(math.atan2(t.y + up - y - 1.6, 9))
        p.breath = g.st.max_st
        p.held['right mouse'] = 1
        tick(70)
        p.held['right mouse'] = 0
        tick(40)
        if not t.usable():
            return
    raise Stuck('the arrow never lands')


def sealed(t):
    """Is it in the arena of somebody we haven't met?"""
    return any(not g.st.has(a['flag']) and math.hypot(t.x - a['x'], t.z - a['z']) < a['rad'] + 1 for a in getattr(g.area, '_arena', []))


def notes():
    """Read every notice within the law."""
    k = 0
    for t in [t for t in g.things if type(t).__name__ == 'Note']:
        if t.usable() and not sealed(t) and stand_by(t):
            g.input('e')
            tick(4)
            pump()
            k += 1
    log(f'read {k} notices in {g.area.id}')


def gifts():
    k = bad = 0
    for t in [t for t in g.things if type(t).__name__ == 'Gift']:
        if t.usable() and not sealed(t):
            if stand_by(t):
                g.input('e')
                tick(4)
                pump()
                k += 1
            else:
                bad += 1
    log(f'took {k} things in {g.area.id}' + (f', {bad} not standable' if bad else ''))


# ── the plot ────────────────────────────────────────────────────────────────────────────────
def ember(k):
    if GOAL == 'remainder':
        n = {'k7': 7, 'k3': 3, 'k5': 5, 'k1': 1}[k]
        g.st.flasks = 12                                      # a player goes back and forth to a hearth
        use(lambda t: getattr(t, 'uid', '') == k or 'kneel' in str(t.label()).lower() or 'Kneeler' in str(getattr(t, 'name', '')), settle=False)
        pump('Give', until=lambda: g.st.given.get(k, 0) >= n)
        pump('Leave')
        if g.st.given.get(k) != n:
            raise Stuck(f'kneeler {k}: {g.st.given}')
        log('kneeler', k, dict(g.st.given))


def earn(name, weapon):
    """Beat somebody with a name; keep what they carried."""
    f = next((f for f in g.foes if f.name == name), None)
    if f is None and weapon in g.st.weapons:                  # came looking for us already
        log('already earned', weapon)
        return
    if f is None:
        raise Stuck(f'{name} is not here')
    g.p.place(f.x, g.lv.floor_at(f.x, f.z - 3, f.y + 1.5), f.z - 3, 0)
    n = 0
    while f.alive and n < 4000:
        n += 1
        if n % 12 == 0:
            f.hit(12, 3, f.centre(), (0, 1))
        tick()
    tick(200)
    pump()
    if weapon not in g.st.weapons or not g.st.has('tale_' + weapon):
        raise Stuck(f'{name} did not leave the {weapon}, or nobody said whose it was')
    log('earned', weapon, 'from', name)


def valley():
    g.new_game()
    g.load('valley', 'start')
    g.mode, g.fade_v, g.fade_to = 'play', 0, 0
    tick(60)
    pump()
    hearth('camp')
    # the way out is shut until the place is finished
    if g.area.carto is not None or any(getattr(t, 'name', '') == 'The Cartographer' for t in g.things):
        raise Stuck('you can sail away before doing anything')
    use('Look at the water')
    if sorted(g.st.weapons) != ['straightedge']:
        raise Stuck(f'you should wake with a sword and nothing else: {g.st.weapons}')
    s = g.area.stones[0]
    s.struck('arrow')
    if s.lit:
        raise Stuck('a Stone woke before anybody told you what it was')
    if any(type(t).__name__ == 'Gift' and t.kind == 'weapon' for t in g.things):
        raise Stuck('a weapon is lying on the ground')
    use('Oshemi')
    if 'doomstring' not in g.st.weapons:
        raise Stuck('Oshemi kept the bow')
    if 'trimmer' in g.st.weapons:
        raise Stuck('Oshemi gives the trimmers away for nothing')
    use('Sopemaru', 'nothing')
    for i, s in enumerate(g.area.stones):
        shoot(s, 3.0)
        tick(200)
        pump()
        if not g.st.has(f'stone{i}'):
            raise Stuck(f'stone {i} did not wake')
    use('Oshemi')
    earn('Haro', 'crook')
    if 'trimmer' not in g.st.weapons:
        raise Stuck('no trimmers')
    notes(), gifts()
    tick(400)
    hearth('temple')
    boss('boss_doorward')
    snap('a_doorward')
    use('Light the brazier')
    tick(600)
    pump()
    go('Cartographer', 'halftone')


def halftone():
    hearth()
    use('Tobaru', 'nothing')
    notes(), gifts()
    lamps = [t for t in g.things if type(t).__name__ == 'Lamp' and str(getattr(t, 'uid', '')).startswith('sq')]
    from itertools import product
    for combo in product((0, 1), repeat=len(lamps)):          # a player reasons; a machine tries them all
        if g.st.has('square_even'):
            break
        for L, w in zip(lamps, combo):
            if bool(L.lit) != bool(w) and not g.st.has('square_even'):
                if not stand_by(L):
                    raise Stuck(f'square lamp at {L.x:.1f},{L.y:.1f},{L.z:.1f} usable={L.usable()} near={g.near and g.near.label()} combat={g.in_combat()} mode={g.mode}')
                g.input('e')
                tick(2)
    if not g.st.has('square_even'):
        raise Stuck('the square will not be even')
    tick(200)
    pump()
    ember('k3')
    boss('boss_mag')
    snap('b_magistrate')
    go('Cartographer', 'drafting', 'Drafting')


def drafting():
    hearth()
    notes(), gifts()
    from game.areas.drafting import Plate
    pl = [t for t in g.things if isinstance(t, Plate) and not t.fixed]
    log('blank plates', len(pl))
    want = {}
    for t in pl:
        want[t] = getattr(t, 'want', None)
    B = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for t in pl:
        for _ in range(20):
            if g.st.has('table') or t.val == B[t.r][t.c_]:
                break
            if not stand_by(t):
                raise Stuck('plate')
            g.input('e')
            tick(2)
            pump()
    if not g.st.has('table'):
        raise Stuck('the table is not set: ' + str([(t.r, t.c_, t.val) for t in pl]))
    tick(150)

    boss('boss_three', 2 if GOAL != 'keep' else None)
    log('three spared', g.st.has('three_spared'))
    boss('boss_redactor')
    tick(60)
    use(lambda t: getattr(t, 'key', '') == 'd_zero')
    pump()
    if not g.st.has('knows_name'):
        raise Stuck('no name')
    if g.st.has('three_spared'):
        use('Three')
    use('Pull the page')
    tick(120)
    go('Cartographer', 'overlit', 'white')


def overlit():
    hearth()
    notes(), gifts()
    from game.areas import overlit as O
    for b in g.area.bridges:
        b.force(True)
    for k in range(2):
        use(lambda t, k=k: 'sun-weight' in str(t.label()) and abs(t.x - [g.area.c(65, 36), g.area.c(17, 28)][k][0]) < 14)
    if not g.st.has('pole_known'):
        raise Stuck('pole')
    ember('k7')
    use('brass tip')
    earn('Ametsu', 'corona')
    boss('boss_shadow')
    snap('d_shadow')
    if 'lens' not in g.st.items:
        raise Stuck('no lens')
    go('Cartographer', 'drafting', 'Drafting')


def under():
    use('Climb down', settle=False)
    pump(until=lambda: g.area.id == 'under' and g.mode == 'play' and g.fade_v < .3)
    log('-> under')
    hearth('grate')
    notes()
    use('Kaseko')
    use('Kaseko')
    for k, n in (('n1', 'Mikori'), ('n2', 'Jobe'), ('n3', 'Setsu')):
        use(lambda t, k=k: k in str(getattr(t, 'uid', '')) and type(t).__name__ == 'Door', n)
        tick(150)
        if f'under:{k}' not in g.st.gone:
            raise Stuck('name door ' + k)
    gifts()
    ember('k5')
    use('Draw the bolt')
    use('Tie the rope')
    hearth('deep')
    boss('boss_namue', 3 if GOAL != 'keep' else None)
    log('kept', g.st.has('namue_kept'), 'light gone', g.st.has('light_gone'))
    if 'pupil' not in g.st.items:
        raise Stuck('no pupil')
    go('iron stair', 'count')


def count():
    hearth('foot')
    notes(), gifts()
    ember('k1')
    use('Set the two lenses')
    tick(150)
    hearth('top')
    boss('boss_apogee')
    use('Take off the brake')
    if not g.st.has('saw_eclipse') or 'minutes' not in g.st.weapons:
        raise Stuck('the model did nothing')
    if g.st.has('three_spared'):
        t = use(lambda t: type(t).__name__ == 'NPC' and t.name == 'Three')
        log('ally', g.st.has('three_ally'))
    go('way down to the shore', 'valley')


def ending():
    use('Oshemi')
    notes()
    go('Cartographer', 'pier')
    hearth('end')
    boss('boss_cartographer')
    pick = {'pass': 0, 'keep': 1, 'remainder': 2}[GOAL]
    pump(pick, until=lambda: g.finale is not None)
    if g.finale.kind != GOAL:
        raise Stuck(f'wanted {GOAL}, got {g.finale.kind}')
    k = 0
    while g.finale and k < 30000:
        k += 1
        step(1)
        if k % 40 == 0:
            g.input('space')
    s = State.load()
    log('ending', s.ending, 'grain', s.grain, 'deaths', s.deaths, 'names', len(s.names), 'title', g.mode)
    g.ui.close_all()
    g.leave_title()
    g.continue_game()
    tick(60)
    log('continued in', g.area.id)
    from game.title import begin
    lv = g.st.level
    ws = sorted(g.st.weapons)
    g.fade_v = g.fade_to = 0
    g.to_title()
    tick(60)
    if not any('forty-third' in str(q.get('label')) for q in g.ui.panels[-1].rows):
        raise Stuck('no second waking offered')
    begin(g, False, True)
    tick(200)
    pump()
    if g.st.waking != 1 or sorted(g.st.weapons) != ws or g.st.has('boss_doorward') or g.area.id != 'valley':
        raise Stuck('the second waking is wrong')
    log('woke again: level', g.st.level, 'weapons', len(g.st.weapons), 'enemy strength', g.tier['hp'])


if __name__ == '__main__':
    try:
        CK = os.environ.get('CHECKPOINTS')                     # a folder: resume with FROM=<stage>
        first = os.environ.get('FROM', 'valley')
        on = False
        for f in (valley, halftone, drafting, overlit, under, count, ending):
            n = f.__name__
            if n == first:
                on = True
                if n != 'valley':
                    d = json.load(open(f'{CK}/{GOAL}_{n}.json'))
                    g.new_game()
                    for k, v in d['st'].items():
                        setattr(g.st, k, v)
                    g.load(d['area'], d['spawn'])
                    g.mode, g.fade_v, g.fade_to = 'play', 0, 0
                    tick(30)
                    pump()
            if not on:
                continue
            if CK and n != 'valley':
                os.makedirs(CK, exist_ok=True)
                json.dump(dict(st=g.st.__dict__, area=g.area.id, spawn='boat' if 'boat' in g.area.spawns else 'start'), open(f'{CK}/{GOAL}_{n}.json', 'w'))
            print(n, flush=True)
            f()
        print('FINISHED', GOAL, '| lines with no recording:', len(g.snd.unvoiced))
        for q in sorted(g.snd.unvoiced):
            print('   NO VOICE', q)
    except Stuck as e:
        print('STUCK', e)
        sys.exit(1)
