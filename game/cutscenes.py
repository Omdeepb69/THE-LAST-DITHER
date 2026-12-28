"""
cutscenes.py  -  Everything that is shown rather than played.

The voice that tells you all this is never introduced.  In the prologue she says "I was there".  In the
Under she stops using "you" for a moment.  At the bottom of it you find out what the string is made of.
"""
import math
import random

from PIL import Image
from panda3d.core import Vec2, Vec3

from .cine import SY, Cine, ease, scene   # noqa: F401
from .gfx import MeshBatch, Sheet
from .harbour import Boat

N, C, NA = '', 'The Cartographer', 'Namue'


# ── stage hands ─────────────────────────────────────────────────────────────────────────────
def dim(s, a, b, t):
    """A tint that changes over t seconds."""
    k = [0.0]

    def f(dt):
        k[0] += dt / t
        q = a + (b - a) * min(1, k[0])
        s.tint(q, q, q)
        return k[0] < 1
    return f


def slide(s, a, b, t, on=None):
    k = [0.0]

    def f(dt):
        k[0] += dt / t
        q = ease(k[0]) if t < 9 else min(1, k[0])
        p = Vec3(*a) + (Vec3(*b) - Vec3(*a)) * q
        s.move(p.x, on(p.x, p.z) if on else p.y, p.z)
        return k[0] < 1
    return f


def discs():
    from .finale import sun_sheet
    if '__sun' not in Sheet.cache:
        Sheet.cache['__sun'] = sun_sheet()
    if '__disc' not in Sheet.cache:
        im = Image.new('RGBA', (48, 48), (0, 0, 0, 0))
        for y in range(48):
            for x in range(48):
                if math.hypot(x - 23.5, y - 23.5) < 22:
                    im.putpixel((x, y), (10, 9, 12, 255))
        Sheet.cache['__disc'] = Sheet(im, 48, 48, {'idle': (0, 1, 1, True)}, 0)


def water(c, y=0.0, half=70):
    """The sea, on the set."""
    from .sea import frames
    g = c.g
    tx = frames('sea', 8)
    mb = MeshBatch(9999)
    mb.poly('sea', [(-half, y, -half), (half, y, -half), (half, y, half), (-half, y, half)], [(-half / 4, -half / 4), (half / 4, -half / 4), (half / 4, half / 4), (-half / 4, half / 4)])
    n = c.root.attachNewNode('water')
    for v in mb.flush(g.r, c.root).values():
        for q in v:
            q.reparentTo(n)
    n.setShader(g.r.sh_sea, 10)
    n.setTexture(tx[0], 20)
    n.setTwoSided(True)
    n.setShaderInputs(off=Vec2(0, 0), tint=Vec3(1, 1.02, 1.08), clip_v=0.0)
    t = [0.0]

    def f(dt):
        t[0] += dt
        n.setTexture(tx[int(t[0] * 8) % 8], 20)
        n.setShaderInput('off', Vec2(0, -t[0] * .05))
    c.each(f)


def beat(g, name, vol=.7, pitch=1.0):
    if not g.skipping:
        g.snd.play(name, vol, pitch)


# ── before ──────────────────────────────────────────────────────────────────────────────────
def prologue(c):
    g = c.g
    discs()
    g.snd.music('title', 3)
    g.fade_v = g.fade_to = 1
    # a sun
    c.stage(amb=(.5, .46, .42), sun=(.7, .6, .5), dens=.004, floor=None)
    c.shot((0, 2, -6), (0, 6.5, 20), (0, 2.6, -2), (0, 7, 20), t=26, fov=46, sway=.4)
    sun = c.actor('__sun', 0, 20, 8.0, y=3.0, glow=1.0, tint=1.0)
    yield from c.into(2.5)
    yield from c.vo(N, 'There used to be a sun.', 'I know how that sounds. But I was there. It came up every morning, and nobody ever thanked it.')
    moon = c.actor('__disc', 11, 19.6, 7.9, y=3.05, glow=1.0, tint=1.0)
    c.each(slide(moon, (11, SY + 3.05, 19.6), (0.05, SY + 3.05, 19.6), 6.5))
    yield from c.vo(N, 'Then one day the moon walked in front of it.')
    yield from c.wait(1.2)
    beat(g, 'toll', .8, .7)
    sun.show(False)
    moon.show(False)
    c.actor('dir:assets/eclipse', 0, 20, 22.0, y=3.6, glow=1.0, tint=1.0)
    g.shake(.25)
    yield from c.vo(N, 'And stopped.', pad=1.4)
    yield from c.cut(.7)
    # the table
    c.stage(amb=(.10, .09, .10), sun=(.05, .04, .04), dens=.03, floor='floor', rad=22)
    mb = MeshBatch(9999)
    mb.box('timber', -10, .72, -1.1, 10, .92, 1.1, 2)
    for x in (-9, -3, 3, 9):
        mb.box('timber', x - .15, 0, -.7, x + .15, .75, .7, 2)
    mb.flush(g.r, c.root)
    order = [15, 7, 13, 5, 3, 11, 1, 9, 12, 4, 14, 6, 0, 8, 2, 10]
    seats = []
    for k in range(16):
        x, z = -8.4 + (k % 8) * 2.4, 1.9 if k < 8 else -1.9
        s = c.actor('img:assets/props/sitter_lit.png', x, z, 2.0, tint=1.15, y=.15)
        seats.append((order[k], s, x, z))
    for k, x in enumerate((-7.5, -2.5, 2.5, 7.5)):
        c.light(f't{k}', (x, 2.4, 0), 9, (1.6, 1.05, .56))
        c.actor('dir:assets/props/candles', x, 0, .8, y=.92, glow=.6)
    c.shot((-13, 2.6, -6.5), (-4, 1.1, 0), (8, 2.3, -6.2), (3, 1.1, 0), t=26, fov=54)
    yield from c.into(.8)
    yield from c.vo(N, 'There was a little light left over. Not enough for everyone.', 'So sixteen people sat down at a table, to decide who would keep theirs.', 'They called themselves the Lantern Keepers. They measured everything twice. And they wrote down an Order.')
    yield from c.cut(.5)
    # the numbers
    for v, s, x, z in seats:
        s.tint(1.2, 1.2, 1.2)
    c.shot((0, 6.5, -9.5), (0, .8, 0), (0, 4.4, -7.5), (0, .8, .2), t=17, fov=58)
    yield from c.into(.4)
    yield ('vo', N, 'A number for every one of us. The highest go dark first.', .1)
    for n, (v, s, x, z) in enumerate(sorted(seats, key=lambda q: -q[0])):
        if v == 0:
            break
        s.tint(.13, .12, .14)
        beat(g, 'tick', .55, .7 + n * .035)
        if n in (3, 7, 11, 14):
            c.light(f't{(3, 7, 11, 14).index(n)}', (0, 0, 0), 1, None)
        if v == 15:
            yield from c.vo(N, 'Fifteen.', pad=.15)
        elif v == 14:
            yield from c.vo(N, 'Fourteen.', pad=.1)
        elif v == 13:
            yield from c.vo(N, 'Thirteen.', pad=.1)
        else:
            yield from c.wait(max(.10, .34 - n * .018))
    x0, z0 = next((x, z) for v, s, x, z in seats if v == 0)
    c.light('last', (x0, 2.2, z0), 5, (1.3, 1.0, .62))
    yield from c.wait(1.2)
    yield from c.vo(N, 'They said it didn\'t hurt.', pad=.9)
    yield from c.cut(.6)
    # the street
    c.stage(amb=(.13, .12, .14), sun=(.10, .08, .08), dens=.035, floor='cobble', rad=20)
    who = [('oshemi', -6.4), ('tobaru', -3.9), ('other', -1.5), ('half', .9), ('other', 3.4), ('oshemi', 5.8)]
    folk = [c.actor(s, x, 3 + (k % 2) * .8, 3.0, tint=1.15) for k, (s, x) in enumerate(who)]
    for k in range(3):
        c.light(f's{k}', (-5 + k * 5, 2.6, 1.6), 9, (1.5, 1.0, .56))
    c.shot((-4.6, 1.5, -4.2), (-2.5, 1.3, 3), (3.4, 1.4, -3.4), (1.6, 1.2, 3), t=22, fov=56)
    yield from c.into(.6)
    yield from c.vo(N, 'The dark ones didn\'t die, you see. They stayed exactly where they were.')
    for k, s in enumerate(folk):
        beat(g, 'snuff', .4, .8 + k * .06)
        c.each(dim(s, 1.15, .10, .5))
        if k % 2:
            c.light(f's{k // 2}', (0, 0, 0), 1, None)
        yield from c.wait(.42)
    c.light('eyes', (0, 1.8, 0), 12, (.5, .38, .5))
    yield from c.vo(N, 'They forgot their names. They forgot how to stand.')
    for s in folk:
        s.show(False)
    for k, (_, x) in enumerate(who):
        b = c.actor('gloomer', x, 2.4 - (k % 3) * .5, 2.2, 'transform', tint=3.4)
        b.play('transform', True)
    beat(g, 'growl', .7)
    yield from c.vo(N, 'And they got so hungry, for a little light.', pad=.8)
    yield from c.cut(.5)
    # nought
    c.stage(amb=(.03, .03, .035), sun=(0, 0, 0), dens=.03, floor='ash', rad=14)
    kid = c.actor('img:assets/props/sitter_lit.png', 0, 2, 1.5, tint=1.2)
    c.light('nought', (0, 1.5, 1.4), 7, (1.25, .92, .55))
    c.shot((0, 1.1, -5.5), (0, .8, 2), (0, .9, -1.6), (0, .7, 2), t=17, fov=50)
    yield from c.into(1.0)
    yield from c.vo(N, 'And the lowest number of all, nought, they gave to one person.', 'She would be the last light in the world.', pad=.8)
    yield from c.vo(N, 'That was a hundred years ago. The moon has not moved since.', pad=.6)
    c.each(dim(kid, 1.2, .2, 3))
    c.light('nought', (0, 1.5, 1.4), 4, (.4, .26, .14))
    yield from c.cut(1.6)
    g.snd.music(None, 2)
    yield from c.wait(.8)
    yield from c.vo(N, 'Wake up, Nought. You\'ve slept long enough.', pad=.3)
    beat(g, 'title_sting', .9)
    g.ui.words('THE LAST DITHER', 'I.  The Valley')
    yield from c.wait(3.4)
    g.ui.words('')


def wake(c):
    """The dead fire, and somebody who has just left."""
    g = c.g
    lv = g.lv
    F = lambda x, z: lv.floor_at(x, z, 99)   # noqa: E731
    c.leave()
    g.fade_v = g.fade_to = 1
    g.snd.music('valley', 5)
    y = F(1.6, -3.2)
    c.shot((1.7, y + .38, -3.4), (-1.2, y + .5, 1.6), (1.6, y + .42, -3.3), (-8, y + 1.4, -14), t=15, fov=60, roll=-64, sway=1.4)
    man = c.actor('dir:assets/cartographer', -3.6, -6.5, 3.3, tint=1.3)
    c.each(slide(man, (-3.6, 0, -6.5), (-11, 0, -24), 17, F))
    yield from c.into(2.6)
    yield from c.vo(N, 'Ash. A fire that ought to have gone out a long time ago.', "Somebody has put a blanket over you. It isn't yours.")
    yield from c.vo(N, 'You don\'t remember coming here. You never do.', pad=.6)
    yield from c.cut(.5)
    y = F(0, -4)
    c.shot((0, y + .7, -4.4), (0, y + .5, 1.5), (0, y + 1.62, -4), (0, y + 1.7, 6), t=5, fov=62)
    sw = c.actor('dir:assets/weapons/straightedge/idle', .5, .2, 1.15, tint=1.1, y=F(.5, .2) + .2, glow=.25)
    c.each(slide(sw, (.5, F(.5, .2) + .1, .2), (.5, F(.5, .2) + .7, -.1), 3))
    yield from c.into(.6)
    yield from c.vo(N, 'There is a sword beside you that used to be a ruler.', 'And in your left palm there is a mark, and the mark holds it up, so that you don\'t have to.')
    c.sparks(.5, F(.5, -.2) + 1.2, -.2, 14)
    beat(g, 'ember_draw', .8)
    yield from c.vo(N, 'North, up the hill, there is one lamp still burning. Somebody must be keeping it. Go and ask them who you are.')


def begin(c):
    yield from prologue(c)
    yield from wake(c)


def wake_again(c):
    g = c.g
    c.leave()
    y = g.lv.floor_at(0, -4, 99)
    c.shot((0, y + .5, -4.4), (0, y + .5, 1.5), (0, y + 1.62, -4), (0, y + 1.7, 6), t=9, fov=62)
    yield from c.into(2)
    yield from c.vo(N, 'Ash. The same ash.', 'The blanket is over you again. He has tucked in the corner this time.', 'Your hand is already holding everything it ever held. Nobody told it that it was over.')


# ── the Valley ──────────────────────────────────────────────────────────────────────────────
def stone(c, a, st, n):
    """a: the area; st: the Stone; n: how many are awake now."""
    g, lv = c.g, c.g.lv
    y = st.y
    q = math.atan2(g.p.x - st.x, g.p.z - st.z)
    P = lambda an, r, h: (st.x + math.sin(an) * r, y + h, st.z + math.cos(an) * r)   # noqa: E731
    c.shot(P(q, 7.5, 1.2), (st.x, y + 2.6, st.z), P(q + .9, 6.4, 3.4), (st.x, y + 3.2, st.z), t=8, fov=60)

    def rise(dt):
        if random.random() < dt * 40:
            c.sparks(st.x + random.uniform(-1.4, 1.4), y + .4, st.z + random.uniform(-1.4, 1.4))
    c.each(rise)
    if n == 1:
        yield from c.vo(N, 'The Keepers hid a little of the first flame in three stones. In case they were wrong.', 'One. The ground under the temple shifts its weight.')
    elif n == 2:
        yield from c.vo(N, 'Two. The ground remembers being warm.')

        def clear(an):                                        # nothing in the way of looking at him
            pts = [P(an, 4.5 + j, 0) for j in range(13)]
            return min(math.hypot(p[0] - t[0], p[2] - t[1]) for p in pts for t in a.trees)
        an = max((q + k * .3 for k in range(21)), key=clear)
        x, _, z = P(an, 17, 0)
        fy = lv.floor_at(x, z, 99)
        c.actor('dir:assets/cartographer', x, z, 3.4, y=fy, tint=1.5)
        e = P(an, 5, 0)
        ey = lv.floor_at(e[0], e[2], 99) + 1.7
        beat(g, 'whisper', .9)
        c.shot((e[0], ey, e[2]), (x, fy + 1.5, z), (e[0] + (x - e[0]) * .22, ey, e[2] + (z - e[2]) * .22), (x, fy + 1.7, z), t=7, fov=52, fov2=40)
        yield from c.vo(N, 'There. Between the trees. He has been standing there since you woke.', 'Don\'t call out. He won\'t come. He never comes until the lamps are lit.')
    else:
        gx, gz, gy = 0, a.gate.z, 3.5
        yield from c.vo(N, 'Three. And the door remembers how to open.')
        yield from c.cut(.4)
        c.shot((gx + 2.5, gy + 1.3, gz - 12), (gx, gy + 3, gz), (gx + .4, gy + 1.7, gz - 7), (gx, gy + 1.8, gz + 6), t=11, fov=60)
        yield from c.into(.4)
        a.gate.open()
        g.shake(.5)
        yield from c.wait(1.6)
        g.shake(.4)
        yield from c.vo(N, 'Basaru is behind it. He was the first to lie down.', 'Be quick with him, if you can. Be kind, if you can\'t.')


def brazier(c, a):
    from .areas.valley import TY, path_x
    g, lv = c.g, c.g.lv
    bz = a.bz + 1
    c.shot((3.2, TY + 1.9, bz - 5), (0, TY + 2.4, bz), (-1.6, TY + 2.6, bz - 6.5), (0, TY + 3.2, bz), t=6, fov=60)
    a.flame()
    yield from c.wait(.9)
    yield from c.vo(N, 'The first flame in a hundred eclipses.')
    T = 9.5
    c.shot((0, 0, 0), (0, 0, 1), t=T)
    t = [0.0]

    def fly(dt):                                              # down the hill with the lamps
        t[0] += dt
        c.t += dt
        k = ease(t[0] / T) * .55 + min(1, t[0] / T) * .45
        z = 74 - 126 * k
        x = path_x(z)
        h = 6.5 - 3.2 * k
        y = max(lv.floor_at(x, z, 99), lv.floor_at(x, z - 6, 99)) + h
        q = Vec3(path_x(z - 13), lv.floor_at(path_x(z - 13), z - 13, 99) + 1.2 + 1.4 * k, z - 13)
        from .cine import aim
        hh, pt = aim(Vec3(x, y, z), q)
        g.camera.setPos(x, y, z)
        g.camera.setHpr(hh, pt, 0)
        g.camera.fov = 74
    g.cam_script = fly
    a.show_path(True)
    yield from c.vo(N, 'One by one, down the hill, the lamps along the path remember what they are for.')
    yield from c.wait(max(.1, T - 6.4))
    a.put_carto()
    c.shot((1.6, a.pier_y + 2.0, a.pier_end + 11), (0, a.pier_y + 1.4, a.pier_end + 1), (.8, a.pier_y + 1.7, a.pier_end + 6), (0, a.pier_y + 1.6, a.pier_end + 1), t=8, fov=54)
    beat(g, 'whisper', .6)
    yield from c.vo(N, 'And at the end of the pier there is a man with a boat, who was not there before.', 'Go down to him. But listen to how he talks to you. He talks as if he knows how it goes.')


def carried(c):
    """The first time you go out."""
    g = c.g
    g.fade_v = g.fade_to = 1
    yield from c.wait(.5)
    beat(g, 'step_ash_1', .6, .7)
    yield from c.vo(C, 'There. There. Up we come.', pad=.3)
    home = g.area.id == 'valley'
    if home:                                                  # over his shoulder, looking back at where you were
        F = lambda x, z: g.lv.floor_at(x, z, 99)   # noqa: E731
        c.leave()
        c.shot((-3.6, F(-3.6, -7) + 1.9, -7), (-9, F(-9, -20) + .2, -20), (-.6, F(-.6, -4.6) + 1.8, -4.6), (-7, F(-7, -18) + .2, -18), t=9, fov=58, roll=24, sway=2.6)
        yield from c.into(1.4)
    beat(g, 'step_ash_2', .6, .7)
    yield from c.vo(C, 'You don\'t weigh anything.', pad=.5)
    beat(g, 'step_ash_0', .5, .7)
    if home:
        yield from c.cut(1.2)
        c.leave()
        y = F(1.6, -3.2)
        c.shot((1.7, y + .38, -3.4), (-1.2, y + .5, 1.6), (1.6, y + .42, -3.3), (.2, y + .6, 1.6), t=14, fov=60, roll=-50, sway=1)
        yield from c.into(2)
    yield from c.vo(N, 'Somebody puts you down by the fire. When you open your eyes there is nobody there.', 'You left your dark behind, where you fell. It is holding what you dropped. You can fight it. You could also just lower the sword.')
    if home:
        yield from c.cut(.5)
        c.eye()
    yield from c.into(1.2)


FERRY = {
    'halftone': [(C, 'Halftone. A pretty town, from the water.'), (C, 'It is best from the water.'), (N, 'He rows without looking where he is going. He has done this before.')],
    'drafting': [(C, 'I used to work there. In the big house, with the windows. I drew.'), (C, "There is nothing in it now. If you find papers, they're old papers."), (C, 'You could also not go. I say that to everyone.')],
    'overlit': [(C, 'Cover your eyes when I tell you.'), (C, 'We thought it was used up, you know. The light. We thought it had to go somewhere useful.'), (N, 'His hands are shaking on the oars. It isn\'t the cold.')],
}


def ferry(c, where):
    g = c.g
    yield from c.cut(.6)
    c.stage(amb=(.22, .21, .26), sun=(.2, .17, .16), dens=.012, floor=None, sky=True)
    water(c)
    b = Boat(g.r, c.root, 0, 0, 0, 90, light=True)
    b.key = None                                              # the set has its own lamp
    man = c.actor('dir:assets/cartographer', 1.7, 0, 3.3, tint=1.1, y=-.6)       # sitting: the boards hide the rest of him
    kid = c.actor('img:assets/props/sitter.png', -.5, 0, 1.55, tint=1.5, y=.7)

    def bob(dt):
        b.update(dt)
        q = b.world(*b.LAMP)
        c.light('lamp', tuple(q), 9, (1.2, .74, .36))
        man.move(1.7 + math.sin(b.t * 1.5) * .10, SY - .6 + b.up, 0)
        kid.move(-.5, SY + .62 + b.up, 0)
    c.each(bob)
    c.shot((-6, 1.5, -8.5), (0, 1.2, 0), (2.4, 1.1, -5.6), (.3, 1.2, 0), t=16, fov=52)
    g.snd.ambience({'amb_sea': .7, 'amb_wind': .3})
    yield from c.into(.9)
    yield from c.wait(.6)
    for who, ln in FERRY[where]:
        yield from c.vo(who, ln)
    yield from c.cut(.8)


# ── coming to a place ───────────────────────────────────────────────────────────────────────
ARRIVE = {
    'halftone': ('II.  Halftone', ['Halftone. Half its windows lit and half of them dark, and never two the same side by side.', 'They were proud of it. From far enough away, they said, you can\'t see the pattern. You only see grey.',
                                   'Nobody asked the people what they could see from inside it.']),
    'drafting': ('III.  The Drafting House', ['The Drafting House. This is where it was drawn.', 'Everyone you have ever met was a mark on a page in here, first.', 'You know this place. You know which drawer had the sweets in it. Don\'t you?']),
    'overlit': ('IV.  The Overlit', ['This is where it went. All the light they took from people. Nobody ever used it.', 'Mind the edges. Only shade will hold you here. Turn the poles, and walk where their shadows fall.']),
    'under': ('V.  The Under', ['Go quietly. This is where they put the ones who were already dark.', 'They aren\'t dead. Nobody is dead. They are only waiting for somebody to say their names.', 'I don\'t like it down here. I\'ll keep talking, if you don\'t mind.']),
    'count': ('VI.  The Count', ['The Count. He built it so that he would know when the dark would end.', 'And then he used it to make sure that it didn\'t.']),
    'pier': ('VII.  The Last of the Map', ['This is as far as he ever drew.', 'He will offer to carry you. He means it. That is the worst thing about him.']),
}
#            from: (di, height, dj) relative to where you stand, looking at (di, h, dj)
CRANE = {
    'halftone': [((0, 15, -10), (0, 4, 26)), ((0, 5, -3), (0, 3, 24))],
    'drafting': [((-5, 1.4, 3), (0, 9, 26)), ((4, 2.4, 6), (0, 6, 26))],
    'overlit': [((0, 17, -8), (0, 0, 30)), ((0, 5, -2), (0, 1, 26))],
    'under': [((0, 2.9, -.5), (0, .4, 12)), ((0, 1.7, 3), (0, 1.2, 16))],
    'count': [((0, 1.4, 0), (0, 2.2, 14)), ((0, 1.8, 7), (0, 4.5, 24))],
    'pier': [((0, 6, -5), (0, 1, 30)), ((0, 2, 0), (0, 2, 30))],
}


def row_in(c, title, lines):
    """Halftone, from the water: you are sitting in the stern, and it comes to you."""
    g, a = c.g, c.g.area
    b, man = a.boat, a.carto.s
    home, stood = (b.x, b.z, b.yaw), Vec3(man.pos)
    T, t = 23.0, [0.0]

    def go(dt):
        t[0] = min(T, t[0] + dt)
        k = 1 - (1 - t[0] / T) ** 1.9                          # he stops rowing long before she stops moving
        w = (1 - k) ** 1.5
        b.place(home[0] + 7 * w + 1.1 * math.sin(k * 5) * w, home[1] - 58 * (1 - k), -7 * w * math.cos(k * 4))
        man.move(*(b.world(-.36, -.6, 1.0 + .10 * math.sin(t[0] * 1.6) * min(1, 3 * (1 - k)))))
        eye, to = b.world(.30, 1.62, -2.1), b.world(.10, 1.9, 9)
        q = ease((t[0] - T + 6) / 6)                           # and at the end you look up at the gate
        to = to + (Vec3(home[0] - 3.2, 1.7, home[1] + 8) - to) * q
        c.path = [eye, to, eye, to, 1.0, 66, 66, .5, 0.0]
        return True
    try:
        go(0)
        c.t, g.cam_script = 0.0, c.camera
        c.each(go)
        yield from c.wait(3.0)
        n, sub = title.split('.  ')
        g.ui.area_card(sub, 'Chapter ' + n, 4.2)
        yield from c.wait(3.6)
        yield from c.vo(N, *lines)
        while t[0] < T and not g.skipping:
            yield from c.wait(.2)
        yield from c.cut(.5)
    finally:
        if go in c.fns:
            c.fns.remove(go)
        b.place(*home)
        man.move(stood.x, stood.y, stood.z)
    c.eye()
    yield from c.into(.7)


def arrive(c, area):
    g, p = c.g, c.g.p
    title, lines = ARRIVE[area]
    if area == 'halftone' and getattr(g.area, 'boat', None):
        yield from row_in(c, title, lines)
        return
    (a, la), (b, lb) = CRANE[area]
    s, k = math.sin(math.radians(p.yaw)), math.cos(math.radians(p.yaw))
    P = lambda q: (p.x + q[0] * k + q[2] * s, p.y + q[1], p.z - q[0] * s + q[2] * k)   # noqa: E731
    c.shot(P(a), P(la), P(b), P(lb), t=5 * len(lines) + 3, fov=68)
    yield from c.wait(.7)
    n, sub = title.split('.  ')
    g.ui.area_card(sub, 'Chapter ' + n, 4.2)
    yield from c.wait(3.4)
    yield from c.vo(N, *lines)


def home(c):
    """The Valley, once he knows that you know."""
    g, p = c.g, c.g.p
    y = p.y
    c.shot((p.x + 3, y + 5, p.z - 9), (p.x, y + 2, p.z + 14), (p.x + 1, y + 2.4, p.z - 4), (p.x, y + 2, p.z + 18), t=11)
    yield from c.vo(N, 'Home. Look what he has done to it.', 'He knows that you know. He has put everything he has left between you and the end of that pier.', 'Go and get him, Iri.')


# ── the Sixteen: before ─────────────────────────────────────────────────────────────────────
BAS, MAG, RED, SHA, APO, TH = 'Basaru', 'The Magistrate', 'The Redactor', 'The Long Shadow', 'Apogee', 'Three'
MEET = {
    'doorward': [(N, 'Fifteen. He went first, so that the others would see it was safe.'), (BAS, 'You\'re lit. Nobody lit comes through here. That\'s the rule. That\'s the whole of the rule.')],
    'mag': [(N, 'Eight. The one in the middle. He promised everybody that he would be fair.'), (MAG, 'The court is sitting. The court has been sitting for a hundred years. Approach, and be halved.')],
    'redactor': [(N, 'Eleven. There was no Eleven. That is what it says, if you look him up.'), (RED, 'You are not in the record. I would know. I took you out.')],
    'shadow': [(N, 'Four. His name was Nagai. He asked for a little more than his share, and they gave it to him.'), (SHA, 'Don\'t stand there. Please. You\'re in my light.')],
    'apogee': [(N, 'It was only ever a clock. It has been told to hold its breath for a hundred years.'), (APO, 'FOURTH MINUTE.')],
    'namue': [(N, 'Stop. Wait. Don\'t go in yet.'), (N, 'One. She wouldn\'t lie down. It took four of them to hold her, and he was one of the four.'), (N, 'Iri, I should have told you whose voice this is.'), (N, 'He took the scream out of her and strung a bow with it. And I\'ve been talking to you out of it ever since.'),
              (N, 'So this is me. And that, in there, is the rest of me. Don\'t be frightened of her. I am, a bit.')],
}


def rise(bs):
    """They notice you."""
    for q in bs:
        q.state = 'rise'
        q.sp.play('cast', True)


def meet(c, a):
    """Crossing the line: who is it that gets up?"""
    g, p = c.g, c.g.p
    bs = a['bs']
    k = 'mag' if a['kind'].startswith('mag') else a['kind']
    cx, cz = sum(b.x for b in bs) / len(bs), sum(b.z for b in bs) / len(bs)
    b = bs[0]
    d = Vec3(p.x - cx, 0, p.z - cz)
    L = d.length() or 1
    d /= L
    s = Vec3(d.z, 0, -d.x)
    h = {'apogee': 6.2, 'dam': 1.3, 'three': 1.5, 'cartographer': 1.9}.get(k, 2.9)
    y = b.y
    B = Vec3(cx, y, cz)
    far, close = min(L, 13), {'three': 3.4, 'dam': 4.4, 'cartographer': 4.6, 'apogee': 11}.get(k, 6.4) + (math.hypot(bs[0].x - bs[-1].x, bs[0].z - bs[-1].z) * .75)
    for q in bs:
        def tick(dt, q=q):
            q.sp.tick(dt)
        c.each(tick)
    q1, q2 = B + d * far + Vec3(0, 1.6, 0), B + d * (close + 3) + s * 1.6 + Vec3(0, .9, 0)
    c.shot(q1, B + Vec3(0, h * .5, 0), q2, B + Vec3(0, h * .55, 0), t=6.5, fov=62)
    g.snd.music(None, 1.5)
    lines = MEET.get(k, [])
    for i, (who, ln) in enumerate(lines):
        if who and who != N or (k == 'namue' and i == 3):
            rise(bs)
            beat(g, 'giant' if k not in ('three', 'apogee') else 'tick', .7, .8)
            g.shake(.3)
            c.shot(B + d * (close + 1) - s * .8 + Vec3(0, .7, 0), B + Vec3(0, h * .8, 0), B + d * close - s * .3 + Vec3(0, .8, 0), B + Vec3(0, h, 0), t=6, fov=58)
        yield from c.vo(who, ln)
    if a['intro']:
        rise(bs)
        c.shot(B + d * (close + 1.6) + Vec3(0, 1.5, 0), B + Vec3(0, h, 0), B + d * close + s * .4 + Vec3(0, 1.5, 0), B + Vec3(0, h, 0), t=9, fov=56)
        yield from a['intro'](g)


# ── ... and after ───────────────────────────────────────────────────────────────────────────
def _line(c, n, z=3.4, tint=.9):
    for k in range(n):
        c.actor(('oshemi', 'other', 'tobaru', 'half')[k % 4], 3.4 + k * 1.25, z + (k % 2) * .5, 2.7, tint=tint * (1 - k * .07))


def m_doorward(c):
    c.stage(floor='floor', amb=(.16, .15, .17), sun=(.12, .09, .08))
    s = c.actor('doorward', -1.2, 3, 5.0, 'kneel', tint=1.2)
    _line(c, 6)
    c.light('a', (-1.6, 2.6, .8), 8, (1.1, .72, .4))
    c.shot((-3.6, 1.2, -3.6), (-1, 1.7, 3), (1.4, 1.3, -3), (.8, 1.6, 3), t=22, fov=54)
    yield from c.into(.8)
    yield from c.vo(N, 'He lay down on that floor with two hundred people watching. He smiled the whole time, because they were frightened.', 'Then the dark came up over him like a blanket, and it was only then he understood that it was going to be for ever.')
    c.each(dim(s, 1.2, .16, 2))
    c.light('a', (-1.6, 2.6, .8), 6, (.35, .22, .12))
    yield from c.vo(N, 'He couldn\'t tell them. He\'d stopped being able to. So they saw him smile, and they got in line.', pad=.8)


def m_mag(c):
    c.stage(floor='floor', amb=(.14, .14, .16), sun=(.1, .1, .1))
    c.actor('mag_lit', -1.7, 3, 4.4, tint=1.1)
    c.actor('mag_dark', 1.7, 3, 4.4, tint=1.6)
    c.actor('oshemi', -4.6, 4, 2.6, tint=1.0)
    c.actor('img:assets/props/sitter.png', 4.6, 3.6, 1.4, tint=1.2)
    c.light('a', (-3.4, 2.4, 1), 7.5, (1.2, .84, .5))
    c.shot((-4.6, 1.3, -3.6), (-2.6, 1.6, 3), (4.2, 1.2, -3.2), (2.6, 1.4, 3), t=19, fov=54)
    yield from c.into(.8)
    yield from c.vo(N, 'He had a wife on the lit side of the street and a son on the dark side. The law said he could only live with one of them.', 'So he sent for the knife. He wasn\'t being cruel. He only wanted to be at home twice.', pad=.8)


def m_redactor(c):
    c.stage(floor='paper_text', amb=(.2, .19, .2), sun=(.2, .18, .16))
    c.actor('img:assets/props/desk.png', 0, 2.4, 1.9, tint=1.0)
    s = c.actor('quillman', 0, 3.2, 3.2, tint=1.5)
    c.light('a', (-1, 2.2, 1), 8, (1.1, .8, .5))
    c.shot((3.4, 1.5, -3.4), (0, 1.3, 3), (.6, 1.4, -.6), (0, 1.5, 3), t=18, fov=54)
    yield from c.into(.8)
    yield from c.vo(N, 'He stood up at that table and said the sums were wrong. He was the only one who did.', 'So they gave him a choice. He could go into the dark, or he could go into the archive, and cross out what he\'d said.')
    c.each(dim(s, 1.5, .1, 2.4))
    yield from c.vo(N, 'He started with his own name. He thought that if nobody had said it, nobody could be blamed for not listening.', pad=.8)


def m_shadow(c):
    c.stage(floor='sand', amb=(.24, .22, .22), sun=(.3, .22, .16))
    discs()
    c.actor('__sun', 0, 26, 6, y=.6, glow=1.0, tint=1.0)
    c.actor('img:assets/props/sitter.png', -.6, 4, 1.9, tint=1.4)
    c.light('a', (0, 2, 8), 12, (1.3, .8, .4))
    c.shot((2.8, 1.5, -4.2), (0, 1.4, 6), (.8, 1.3, -1.4), (-.2, 1.5, 8), t=15, fov=52)
    yield from c.into(.8)
    yield from c.vo(N, 'He used to sit on the harbour wall at the end of the day, until the sun had gone, and his shadow had gone with it.', 'He said it was the only time he felt he was all in one place.', pad=.9)


def m_three(c):
    c.stage(floor='cobble', amb=(.13, .13, .15), sun=(.1, .09, .09))
    c.actor('three', -.7, 3, 3.6, tint=1.5)
    c.actor('oshemi', .8, 3.1, 2.6, tint=.8)
    c.light('a', (-.4, 2.3, 1), 7, (1.0, .7, .42))
    c.shot((-3, 1.4, -2.8), (0, 1.3, 3), (1.6, 1.4, -1.8), (0, 1.4, 3), t=13, fov=54)
    yield from c.into(.8)
    yield from c.vo(N, 'Sen walked them down, one at a time, two hundred of them. She could tell you what every hand felt like.', 'She was right about you, you know. She was right about nearly all of it.', pad=.9)


def m_name(c):
    """The clean copy.  Who drew it, and for whom."""
    g = c.g
    yield from c.cut(.5)
    g.snd.music('lullaby', 3)
    c.stage(floor='boards', amb=(.17, .16, .17), sun=(.16, .12, .1))
    c.actor('img:assets/props/desk.png', 1.9, 3.2, 1.9, tint=1.0)
    man = c.actor('dir:assets/cartographer', 1.7, 3.8, 3.3, tint=1.15)
    wife = c.actor('namue_lit', -1.7, 3.5, 4.2, tint=1.1)
    kid = c.actor('img:assets/props/sitter_lit.png', -.1, 2.6, 1.35, tint=1.2)
    c.light('a', (0, 2.3, 1.2), 8.5, (1.2, .8, .46))
    c.shot((0, 1.2, -4.6), (0, 1.3, 3), (0, 1.1, -1.2), (0, 1.1, 3), t=36, fov=54)
    yield from c.into(1.0)
    yield from c.vo(N, 'Iri.', 'You try it out loud. It fits in your mouth like a tooth that has always been there.')
    yield from c.vo(N, 'He had a wife, and he had a little girl. And he had exactly one number left that was safe.', 'He gave you nought. And he gave the next one, one, to me. ... To her. To your mother.', 'So that they could be together, for very nearly all of it.')
    c.each(dim(wife, 1.1, .08, 3))
    yield from c.vo(N, 'He drew the map. He rowed the boat. He asked if you were warm enough.', pad=1.0)
    c.each(dim(kid, 1.2, .5, 2))
    c.each(dim(man, 1.15, .3, 3))
    yield from c.wait(1.0)


def m_namue(c):
    g = c.g
    kept = g.st.has('namue_kept')
    c.stage(floor='sand', amb=(.16, .16, .2), sun=(.12, .1, .1))
    c.actor('namue_lit', .6, 3.2, 4.3, tint=1.15)
    c.actor('img:assets/props/sitter_lit.png', -.7, 2.9, 1.35, tint=1.2)
    c.light('a', (-.3, 2, 1), 7, (1.1, .84, .58))
    c.shot((-3.0, 1.4, -4.2), (0, 1.7, 3), (.8, 1.4, -2.7), (.1, 1.8, 3), t=24, fov=54)
    yield from c.into(1.0)
    if kept:
        yield from c.vo(N, 'Oh. There I am.', 'I\'d forgotten I had hands. You used to fall asleep holding this one. This finger. You wouldn\'t let go of it, and I had to sit there until morning.')
    else:
        yield from c.vo(N, 'It\'s all right. It\'s all right, love. That part of me was so tired.', 'You didn\'t do anything wrong. You couldn\'t have known what my hands looked like. You were six.')
    yield from c.vo(N, 'There\'s still the string. I\'ll stay as long as there\'s a string.', 'Now. Let\'s go and have a word with your father.', pad=.8)


def m_apogee(c):
    c.stage(floor='brass', amb=(.2, .18, .14), sun=(.2, .16, .1))
    c.actor('apogee', 0, 4.5, 5.5, 'kneel', tint=.8)
    c.actor('dir:assets/cartographer', -2.8, 2.8, 3.2, tint=.9)
    c.light('a', (-1.4, 2.4, 1), 8, (1.1, .78, .4))
    c.shot((2.8, 2.0, -6), (-1, 2.4, 4), (-.4, 1.9, -4), (-1.2, 2.3, 4), t=19, fov=54)
    yield from c.into(.8)
    yield from c.vo(N, 'He built it to be honest. That was the whole point of it. It would count the minutes, and it wouldn\'t lie.', 'And in the fourth minute he put his hand flat on the pendulum, and stood there, and couldn\'t think how to take it away again.', pad=.8)


LAST = {'boss_doorward': (BAS, "It didn't hurt. That's true. I never told them what it did instead."), 'boss_mag': (MAG, 'Let it be entered. That we were. The same man.'), 'boss_shadow': (SHA, 'Is it evening? Oh, thank goodness. Is it evening?'),
        'boss_apogee': (APO, 'may i stop now'), 'boss_three': (TH, 'Oh. ...It really does go quiet.'), 'boss_namue': (NA, "Good girl. That's... good. Wrap up warm.")}
UNSAID = {'boss_three': 'three_spared', 'boss_namue': 'namue_kept'}          # they are still here to say it themselves
MEMORY = dict(boss_doorward=m_doorward, boss_mag=m_mag, boss_redactor=m_redactor, boss_shadow=m_shadow, boss_three=m_three, boss_namue=m_namue, boss_apogee=m_apogee)


def memory(c, flag):
    if flag in LAST and not c.g.st.has(UNSAID.get(flag, '-')):
        yield from c.vo(*LAST[flag], pad=.9)
    yield from c.cut(.5)
    yield from MEMORY[flag](c)
    yield from c.cut(.7)
    c.leave()
    c.eye()
    yield from c.into(.7)


def named(c):
    """Reading the clean copy."""
    yield from m_name(c)
    yield from c.cut(1.0)
    c.leave()
    c.eye()
    yield from c.into(1.0)
    yield from c.vo(N, 'Under the page there is a shaft. It smells of cold water. And there is still the boat. It goes to where the light went.')


def model(c):
    """Taking off the brake."""
    g, a, p = c.g, c.g.area, c.g.p
    M = Vec3(a.mx, a.my, a.mz)
    e = Vec3(p.x, p.y + 1.7, p.z)
    d = M - e
    c.shot(e, M, e + d * .22 + Vec3(0, .6, 0), M, t=9, fov=62, fov2=50)
    yield from c.vo(N, 'You take off the brake.')
    for lo, ln, t in ((4, 'Fifth minute. The little moon goes on. Nothing holds it.', 3.2), (5, 'Sixth minute.', 3.2), (6, 'Seventh minute. A bead of brass light, on the far edge, and then the whole of the little sun.', 3.0)):
        a.run_model(lo, lo + 1)
        yield from c.wait(t)
        yield from c.vo(N, ln)
    e2 = e + d * .22 + Vec3(0, .6, 0)
    c.shot(e2, M, e + d * .1, M - Vec3(0, .6, 0), t=12, fov=50, fov2=64)
    yield from c.vo(N, 'It takes about as long as boiling an egg.', pad=1.0)
    yield from c.vo(N, 'All of them. All of it. For this.', pad=1.2)


# ── what you carry, and whose it was ────────────────────────────────────────────────────────
WEAPON_TALE = {
    'straightedge': ('It was beside you when you woke.', ['It was a ruler first. A man used it to draw the Order: every line, every box, and every name inside its box.', 'The night he finished, he took it down to the grindstone and put an edge on it. He never drew with it again.',
                     'The numbers along it go from nought to fifteen. Nought is almost worn away. Somebody kept putting his thumb there.']),
    'doomstring': ('Oshemi kept it for you, under the lamp oil.', ['The string is one long sound. Somebody was asked to lie down in the dark, and said no, for as long as she had breath.', 'He kept it. He never could throw anything away.', 'When you draw it, you may feel it pull towards you. Don\'t be frightened. It knows you.']),
    'trimmer': ('Oshemi put it in your hand, for waking the first Stone.', ['Oshemi has trimmed the wick on Tide Street nine thousand times. You cut away the black, so that the light can stand up straight.', 'On the last night they borrowed these, to cut the names off the list. She asked for them back.', 'She washed them. She has been washing them for a hundred years.']),
    'crook': ('Taken from Haro, the last lamplighter.', ['Haro lit the valley road for forty years. When his number came up, he asked if he could finish the road first.', 'They said yes. It was a kindness, or a joke. He has been finishing it ever since.', 'You put out the last lamplighter, love. The least you can do is carry the hook.']),
    'clapper': ('Taken from Basaru, who kept the door.', ['When a number was called, they rang the temple bell. Basaru held the rope.', 'After the two hundredth he climbed up and tore the bell down with his hands, so that nobody could be called again.', 'They called them by voice, after that. He stood at the door, and let them past.']),
    'halfmoon': ('Taken from the Even Magistrate.', ['Halftone was proud of how fair it was. One blade for the rice, and the same blade for the people.', 'The Magistrate cut himself down the middle with it, to show that it could be done without hating anybody.', 'Neither half has slept.']),
    'needle': ('From Three, whose name was Sen.', ['A compass has two legs. One of them stands still. The other goes all the way round, and comes back to where it started.', 'Sen pulled hers apart on the day she read what the Order was for. She said, I\'m not going round again.', 'And then she went round again. Forty-one times. Looking for you.']),
    'corona': ('Taken from Ametsu, who looked up.', ['Ametsu was told not to look. She was nineteen, and it was the only thing in the sky.', 'The ring burned itself into her, and then it burned itself out of her, and then it was a thing that you could hold.', 'She wasn\'t guarding it. She was only still trying to see.']),
    'minutes': ('Taken off the Count, with the brake.', ['This is the hand that should have gone round.', 'Seven minutes. That\'s all it was ever going to be. Long enough to be frightened, and hold somebody\'s hand, and laugh about it afterwards.', 'He stopped it at four. You\'re holding the other three.']),
}


def tale(c, w):
    """The thing itself, turning in the dark, and who had it before you."""
    from .state import WEAPONS
    g = c.g
    where, lines = WEAPON_TALE[w]
    yield from c.cut(.4)
    c.stage(floor=None, amb=(.5, .48, .5), sun=(.4, .36, .34), dens=.02)
    pic = {'doomstring': 'dir:assets/doomstring/rest', 'straightedge': 'dir:assets/weapons/straightedge/idle'}.get(w, f'img:assets/weapons/{w}.png')
    s = c.actor(pic, 0, 2, 1.5 if w == 'straightedge' else 1.75 if w not in ('corona', 'doomstring') else 1.5 if w == 'corona' else 2.2, tint=1.15 if w != 'doomstring' else 2.4, glow=.25 if w != 'doomstring' else .8, y=.55 if w != 'doomstring' else .75)
    t = [0.0]
    y0 = s.pos.y

    def f(dt):
        t[0] += dt
        s.move(0, y0 + math.sin(t[0] * 1.4) * .06, 2)
        if random.random() < dt * 26:
            c.sparks(random.uniform(-.3, .3), .1, 1.7 if w != 'doomstring' else 2.6)
    c.each(f)
    c.light('a', (0, .2, .9), 5, (1.2, .6, .25))
    c.shot((.6, 1.1, -1.9), (0, 1.2, 2), (-.3, 1.3, -.9), (0, 1.25, 2), t=20, fov=62)
    g.ui.area_card(WEAPONS[w]['name'], where, 5.5)
    beat(g, 'gift', .9)
    yield from c.into(.5)
    yield from c.wait(1.6)
    yield from c.vo(N, *lines)
    yield from c.cut(.5)
    c.leave()
    c.eye()
    yield from c.into(.5)
