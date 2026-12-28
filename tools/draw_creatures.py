"""
draw_creatures.py  -  Everyone who lives (or doesn't) under the eclipse.

    python tools/draw_creatures.py            # all sheets -> assets/sheets/
    python tools/draw_creatures.py wickman    # just these
"""
import math
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from puppet import *            # noqa: F401,F403,E402
import puppet as pp            # noqa: E402


def dirv(a, L):
    """Unit direction from an angle measured from straight up."""
    return math.sin(math.radians(a)) * L, -math.cos(math.radians(a)) * L


# ── heads ───────────────────────────────────────────────────────────────────────────────────
def head_lantern(f, x, y, s, ps, back, lit=True):
    """The Keepers' stone lantern, worn as a head."""
    f.poly([(x - 6 * s, y + 6 * s), (x + 6 * s, y + 6 * s), (x + 4 * s, y + 9 * s), (x - 4 * s, y + 9 * s)], STONE)
    f.poly([(x - 6 * s, y - 4 * s), (x + 6 * s, y - 4 * s), (x + 6 * s, y + 6 * s), (x - 6 * s, y + 6 * s)], BONE)
    if not back:
        m = f.mask(lambda d: d.rectangle([x - 3 * s, y - 2 * s, x + 3 * s, y + 4 * s], fill=1))
        f.a[m] = (0, 0, 0, 255)
        if lit:
            f.ember(f.mask(lambda d: d.polygon([(x - 2.4 * s, y + 4 * s), (x + 2.4 * s, y + 4 * s), (x + ps['sway'] * .5, y - 2 * s)], fill=1)), x, y + 3 * s, 7 * s)
    f.poly([(x - 11 * s, y - 3 * s), (x + 11 * s, y - 3 * s), (x + 8 * s, y - 6 * s), (x + 3 * s, y - 10 * s), (x - 3 * s, y - 10 * s), (x - 8 * s, y - 6 * s)], BONE)
    f.ell(x, y - 11 * s, 2 * s, 2.6 * s, BONE)


def head_hood(f, x, y, s, ps, back, ramp=SHADE, eyes=(255, 255, 255), face=True):
    f.poly([(x - 8 * s, y + 8 * s), (x - 8 * s, y - 2 * s), (x - 4 * s, y - 9 * s), (x + 1 * s, y - 11 * s), (x + 6 * s, y - 7 * s), (x + 8 * s, y), (x + 8 * s, y + 8 * s)], ramp)
    if not back and face:
        f.ell(x, y + 1 * s, 5 * s, 6.5 * s, [K] * 6, ink=False)
        for sg in (-1, 1):
            f.dot(x + sg * 2.4 * s, y + ps['mouth'], eyes, 0 if s < 1.4 else 1)


def head_bare(f, x, y, s, ps, back, ramp=BONE, blank=False):
    f.ell(x, y, 6.4 * s, 8 * s, ramp)
    if not back and not blank:
        for sg in (-1, 1):
            f.ell(x + sg * 2.6 * s, y, 1.4 * s, 1.9 * s, [K] * 6, ink=False)
        if ps['mouth'] > .5:
            f.ell(x, y + 4.6 * s, 1.6 * s, 2.4 * s, [K] * 6, ink=False)
        else:
            f.line([(x - 2 * s, y + 4.4 * s), (x + 2 * s, y + 4.4 * s)])


# ── weapons (drawn from the hand outward) ───────────────────────────────────────────────────
def wep_pole(f, h, ps, L=58, head=None, ramp=WOOD, r=1.4, back=.38):
    a = ps['wep']
    dx, dy = dirv(a, L * ps['wlen'])
    p0, p1 = (h[0] - dx * back, h[1] - dy * back), (h[0] + dx * (1 - back), h[1] + dy * (1 - back))
    f.limb(p0, p1, r, r, ramp)
    if head:
        head(f, p1, a, ps)
    return p1


def h_crook(f, p, a, ps):
    pts = []
    for k in range(9):
        t = a + k * 30
        c = dirv(a + 90, 8)
        o = dirv(t - 90, 8)
        pts.append((p[0] + c[0] + o[0], p[1] + c[1] + o[1]))
    for q0, q1 in zip(pts, pts[1:]):
        f.limb(q0, q1, 1.6, 1.4, BONE)


def h_blade(L=22, w=4, ramp=BONE):
    def g(f, p, a, ps):
        d, n = dirv(a, L * ps['wlen']), dirv(a + 90, w)
        f.poly([(p[0] - n[0] * .5, p[1] - n[1] * .5), (p[0] + n[0], p[1] + n[1]), (p[0] + d[0] * .7 + n[0], p[1] + d[1] * .7 + n[1]), (p[0] + d[0], p[1] + d[1]), (p[0] - n[0] * .5 + d[0] * .5, p[1] - n[1] * .5 + d[1] * .5)], ramp)
    return g


def h_hammer(s=1.0, ramp=STONE):
    """A temple bell on a pole."""
    def g(f, p, a, ps):
        d, n = dirv(a, 12 * s), dirv(a + 90, 9 * s)
        f.poly([(p[0] - n[0] * .7 + d[0], p[1] - n[1] * .7 + d[1]), (p[0] + n[0] * .7 + d[0], p[1] + n[1] * .7 + d[1]), (p[0] + n[0] - d[0], p[1] + n[1] - d[1]), (p[0] - n[0] - d[0], p[1] - n[1] - d[1])], ramp)
        f.line([(p[0] + n[0] * .9 - d[0] * .5, p[1] + n[1] * .9 - d[1] * .5), (p[0] - n[0] * .9 - d[0] * .5, p[1] - n[1] * .9 - d[1] * .5)], (62, 32, 28), 2)
    return g


def h_fork(f, p, a, ps):
    for o in (-20, 0, 20):
        d = dirv(a + o, 15)
        f.limb(p, (p[0] + d[0], p[1] + d[1]), 1.4, .6, BONE)


def draw_smear(f, ps, J, L=50):
    s = ps.get('smear')
    if s == 'side':
        f.smear(J['chest'][0], J['chest'][1] + 14, L * .55, L * 1.05, 200, -10)
    elif s == 'over':
        f.smear(J['chest'][0] - 6, J['chest'][1] + 4, L * .5, L * 1.05, -110, 70)


# ── the general figure ──────────────────────────────────────────────────────────────────────
def person(S):
    """Build a draw function from a style dictionary."""
    w, h = S.get('w', 168), S.get('h', 148)

    def draw(ps, back, k):
        f = Fig(w, h, S.get('seed', 1))
        J = joints(w, h, ps, S)
        body, limb = S.get('body', BONE), S.get('limb', BONE)
        if S.get('split'):
            f.split = (int(J['chest'][0]), S['split'])
        if S.get('before'):
            S['before'](f, J, ps, back)
        r = S.get('lr', 3.2)
        fore = ps['fore'] > .5
        if not fore:
            draw_smear(f, ps, J, S.get('reach', 50))
        wep = S.get('weapon')
        if wep and (back or not fore):
            wep(f, J['hR'], ps)
        # legs or robe
        if S.get('legs', True):
            for sd in 'RL':
                f.limb(J['p' + sd], J['k' + sd], r * 1.2, r, limb, bright=-.12)
                f.limb(J['k' + sd], J['f' + sd], r, r * .7, limb, bright=-.12)
                f.ell(J['f' + sd][0] + (-2 if sd == 'R' else 2), J['f' + sd][1] - 1, r * 1.4, r * .7, limb)
        cx, cy = J['chest']
        tw, hw = S['tw'], S['hw']
        if S.get('robe'):
            hem = J['feet'] - S.get('hem', 2) + ps['crouch'] * .1
            sw = ps['sway'] * 1.5
            n = 7
            pts = [(cx - tw, cy), (cx + tw, cy)]
            pts += [(cx + hw * 1.0, J['hip'][1]), (cx + S['robe'] + sw, hem - 3)]
            for q in range(n):
                t = q / (n - 1)
                pts.append((cx + S['robe'] * (1 - 2 * t) + sw, hem - (4 if q % 2 else 0) - (q * 3 % 4)))
            pts += [(cx - S['robe'] + sw, hem - 3), (cx - hw * 1.0, J['hip'][1])]
            m = f.poly(pts, body)
            for q in (-.5, -.1, .35):
                f.line([(cx + q * tw, J['hip'][1] - 4), (cx + q * S['robe'] * 1.1 + sw, hem - 4)], over=m)
        else:
            m = f.poly([(cx - tw, cy), (cx + tw, cy), (J['hip'][0] + hw, J['hip'][1] + 3), (J['hip'][0] - hw, J['hip'][1] + 3)], body)
        if S.get('cracks'):
            f.cracks(m, S['cracks'], S.get('seed', 1))
        if S.get('sash'):
            y = J['hip'][1] - 3
            f.poly([(cx - hw - 1, y - 2), (cx + hw + 1, y - 2), (cx + hw + 1, y + 2), (cx - hw - 1, y + 2)], S['sash'], ink=False)
        if S.get('torso_fx'):
            S['torso_fx'](f, J, ps, back, m)
        # arms
        for sd in 'LR':
            f.limb(J['s' + sd], J['e' + sd], r * 1.15, r * .95, S.get('sleeve', limb))
            f.limb(J['e' + sd], J['h' + sd], r * .95, r * .7, limb)
            f.ell(*J['h' + sd], r * 1.05, r * 1.05, limb)
        f.ell(cx, cy + 1, tw * .9, r * 1.2, body)
        S['headf'](f, J['head'][0], J['head'][1], S.get('hs', 1.0), ps, back)
        if S.get('after'):
            S['after'](f, J, ps, back)
        if wep and fore and not back:
            wep(f, J['hR'], ps)
            draw_smear(f, ps, J, S.get('reach', 50))
        return f
    return draw


HUMAN = dict(leg=34, torso=26, sh=9, arm=15, head=9, tw=9, hw=7, neck=3)

# wickman: a Keeper's lamplighter, robe and lantern head
wickman = person(dict(HUMAN, robe=14, headf=head_lantern, weapon=lambda f, h, ps: wep_pole(f, h, ps, 62, h_crook), sash=RUST, legs=False, seed=3, cracks=2, lr=2.8))


# half: a citizen of Halftone.  One side lit, the other not.
def half_after(f, J, ps, back):
    x, y = J['head']
    if not back:
        f.dot(x + 2, y, (255, 255, 255))


half = person(dict(HUMAN, torso=24, headf=lambda f, x, y, s, ps, b: head_bare(f, x, y, s, ps, b), split=DARK, seed=8, tw=8, hw=6, arm=16, robe=9, hem=16,
                   weapon=lambda f, h, ps: wep_pole(f, h, ps, 26, h_blade(16, 5), back=.1), after=half_after))


def gate_shield(f, J, ps, back):
    """He carries his own front door."""
    g = 1 if ps['aL'][1] < -60 else 0
    x, y = J['hL'][0] - 8 - g * 10, J['hL'][1] - 18 + g * 4
    m = f.poly([(x - 15, y - 22), (x + 15, y - 22), (x + 15, y + 40), (x - 15, y + 40)], STONE, bright=.15)
    f.line([(x, y - 22), (x, y + 40)], over=m)
    f.poly([(x - 20, y - 28), (x + 20, y - 28), (x + 17, y - 22), (x - 17, y - 22)], RUST)
    f.ring(x, y, 8, K, 2)
    f.ell(x, y, 4, 4, [K] * 6, ink=False)
    f.cracks(m, 4, 5)


gatepost = person(dict(leg=32, torso=30, sh=14, arm=15, head=9, tw=14, hw=11, neck=2, stance=10, lr=4.2, headf=lambda f, x, y, s, ps, b: head_hood(f, x, y, 1.0, ps, b, RUST),
                       body=RUST, limb=BONE, weapon=lambda f, h, ps: wep_pole(f, h, ps, 74, h_blade(18, 4)), after=lambda f, J, ps, b: None if b else gate_shield(f, J, ps, b), seed=5))


# cantor: a throat that never closes
def head_cantor(f, x, y, s, ps, back):
    o = 1 + ps['mouth'] * .8
    f.poly([(x - 13, y + 11), (x + 13, y + 11), (x + 7, y + 2), (x - 7, y + 2)], RUST)
    f.ell(x, y - 2, 8, 10 + o * 2, BONE)
    if not back:
        f.ell(x, y + 1, 4 + o, 5 + o * 3, [K] * 6, ink=False)
        for k in range(-2, 3):
            f.dot(x + k * 2, y - 4 - o * 2, (255, 255, 255))
        f.line([(x - 5, y - 7), (x - 2, y - 7)])
        f.line([(x + 2, y - 7), (x + 5, y - 7)])


cantor = person(dict(HUMAN, robe=17, headf=head_cantor, legs=False, seed=11, body=SHADE, limb=BONE, tw=10, hw=9, arm=14,
                     weapon=lambda f, h, ps: wep_pole(f, h, ps, 30, h_hammer(.5, BRASS), back=.1)))


# quillman: a clerk of the Drafting House, bristling with pens
def quill_before(f, J, ps, back):
    x, y = J['chest']
    for k in range(-4, 5):
        d = dirv(k * 17 + ps['sway'] * 2, 34 - abs(k) * 2)
        f.limb((x, y + 6), (x + d[0], y + 6 + d[1]), 1, .5, WOOD)
        f.poly([(x + d[0] * .55, y + 6 + d[1] * .55), (x + d[0] * 1.05 + 3, y + 6 + d[1]), (x + d[0] * 1.15, y + 6 + d[1] * 1.15), (x + d[0] * 1.05 - 3, y + 6 + d[1])], BONE if k % 2 else SHADE)


def head_beak(f, x, y, s, ps, back):
    f.ell(x, y, 6, 7, SHADE)
    if not back:
        f.poly([(x - 3, y), (x + 3, y), (x + ps['mouth'], y + 13)], BONE)
        for sg in (-1, 1):
            f.ell(x + sg * 3, y - 2, 2.4, 2.4, BONE)
            f.dot(x + sg * 3, y - 2, K)


quillman = person(dict(HUMAN, leg=30, torso=22, arm=17, tw=7, hw=6, robe=8, hem=14, headf=head_beak, before=quill_before, body=SHADE, limb=SHADE, lr=2.3, seed=13,
                       weapon=lambda f, h, ps: wep_pole(f, h, ps, 24, h_blade(12, 2), back=.1)))


# folded: a paper person, all creases
def fold_fx(f, J, ps, back, m):
    x, y = J['chest']
    for k in range(4):
        f.line([(x - 12, y + k * 9), (x + 12, y + 5 + k * 9)], (138, 134, 126), over=m)
    f.line([(x, y), J['hip']], over=m)


def head_paper(f, x, y, s, ps, back):
    f.poly([(x - 7, y - 8), (x + 5, y - 10), (x + 8, y + 5), (x, y + 9), (x - 8, y + 5)], PAPER)
    f.line([(x + 5, y - 10), (x, y + 9)], (138, 134, 126))
    if not back:
        f.line([(x - 5, y - 2), (x - 2, y - 1)], K, 1)
        f.line([(x + 2, y - 1), (x + 5, y - 2)], K, 1)
        f.dot(x, y + 4, (150, 40, 12))


folded = person(dict(HUMAN, tw=10, hw=4, arm=17, robe=12, hem=8, legs=True, headf=head_paper, body=PAPER, limb=PAPER, lr=2.0, torso_fx=fold_fx, seed=17,
                     weapon=lambda f, h, ps: wep_pole(f, h, ps, 34, h_blade(26, 5, PAPER), PAPER, .8, .05)))


# afterimage: what is left when someone has been lit too long
def head_after(f, x, y, s, ps, back):
    f.ell(x, y, 6, 10, BONE, bright=.3)
    if not back and ps['mouth'] > .4:
        f.ell(x, y + 3, 3.4, 5.4, [K] * 6, ink=False)


afterimage = person(dict(leg=44, torso=28, sh=8, arm=22, head=11, tw=7, hw=5, neck=6, lr=2.2, headf=head_after, seed=19, cracks=5, robe=8, hem=26))


# sunstruck: too much light in one body
def sun_halo(f, J, ps, back):
    x, y = J['head']
    f.glow(x, y, 40, .7)
    for k in range(16):
        d = dirv(k * 22.5 + ps['sway'] * 3, 30 if k % 2 else 24)
        f.limb((x + d[0] * .6, y + d[1] * .6), (x + d[0], y + d[1]), 1.6, .4, BONE)


def head_sun(f, x, y, s, ps, back):
    f.ell(x, y, 15, 15, BONE, bright=.4)
    f.ell(x, y, 10, 10, [K] * 6, ink=False)
    if not back:
        f.ring(x, y, 12, (232, 112, 40), 1)


sunstruck = person(dict(w=224, h=190, leg=44, torso=42, sh=23, arm=27, head=14, tw=22, hw=14, neck=2, stance=14, hipw=9, lr=7, headf=head_sun, before=sun_halo, seed=23, cracks=8, reach=74))


# tickman: works to the second
def tick_fx(f, J, ps, back, m):
    x, y = (J['chest'][0] + J['hip'][0]) / 2, (J['chest'][1] + J['hip'][1]) / 2
    f.ell(x, y, 13, 13, BRASS)
    f.ell(x, y, 10, 10, PAPER)
    if not back:
        for k in range(12):
            d = dirv(k * 30, 8)
            f.dot(x + d[0], y + d[1], K)
        a = ps['wep'] * 2
        d, e = dirv(a, 8), dirv(a * .3 + 40, 5)
        f.line([(x, y), (x + d[0], y + d[1])])
        f.line([(x, y), (x + e[0], y + e[1])], (150, 40, 12))


def head_tick(f, x, y, s, ps, back):
    f.limb((x, y + 8), (x, y + 2), 2, 2, BRASS)
    f.poly([(x - 6, y + 2), (x + 6, y + 2), (x + 4, y - 9), (x - 4, y - 9)], BRASS)
    if not back:
        f.dot(x, y - 3, (255, 238, 190), 1)


def clockhand(f, h, ps):
    wep_pole(f, h, ps, 54, h_blade(20, 6, BRASS), BRASS, 1.8, .15)


tickman = person(dict(HUMAN, leg=34, torso=30, sh=14, tw=10, hw=6, headf=head_tick, body=BRASS, limb=BRASS, torso_fx=tick_fx, weapon=clockhand, lr=2.4, seed=29, arm=16))


# other: a Dither like you
def other_style(cloak, w=None, eyes=(255, 255, 255), limb=BONE, **k):
    def cape(f, J, ps, back):
        x, y = J['chest']
        s = ps['sway'] * 2
        f.poly([(x - 12, y + 2), (x + 12, y + 2), (x + 19 + s, J['feet'] - 12), (x + 9 + s, J['feet'] - 6), (x + s, J['feet'] - 14), (x - 9 + s, J['feet'] - 7), (x - 19 + s, J['feet'] - 12)], cloak, bright=-.25)

    def sig(f, J, ps, back):
        hx, hy = J['hL']
        f.ring(hx, hy, 3, (150, 40, 12))
    return person(dict(HUMAN, leg=36, tw=10, hw=6, sleeve=cloak, body=cloak, limb=limb, before=cape, after=sig, sash=RUST,
                       headf=lambda f, x, y, s, ps, b: head_hood(f, x, y, 1.0, ps, b, cloak, eyes), weapon=w, seed=31, **k))


other = other_style(SHADE, lambda f, h, ps: wep_pole(f, h, ps, 52, h_blade(24, 4), back=.15))
shade = other_style(DARK, lambda f, h, ps: wep_pole(f, h, ps, 52, h_blade(24, 4, DARK), DARK, back=.15), limb=DARK)
three = other_style(WINE, lambda f, h, ps: wep_pole(f, h, ps, 60, h_blade(30, 3), BRASS, 1.2, .12), eyes=(255, 214, 140))


# ── bosses built on the same bones ──────────────────────────────────────────────────────────
def door_fx(f, J, ps, back, m):
    f.cracks(m, 7, 9)
    x, y = J['chest']
    f.ring(x, y + 16, 9, K, 2)
    f.ell(x, y + 16, 5, 5, [K] * 6, ink=False)
    for k in range(12):
        a, b = dirv(k * 30, 11), dirv(k * 30, 14)
        f.line([(x + a[0], y + 16 + a[1]), (x + b[0], y + 16 + b[1])])


def door_after(f, J, ps, back):
    for sd, sg in (('R', -1), ('L', 1)):
        x, y = J['s' + sd]
        f.poly([(x - 13, y + 7), (x - 11, y - 5), (x, y - 10), (x + 11, y - 5), (x + 13, y + 7)], STONE, bright=.1)


doorward = person(dict(w=296, h=240, leg=50, torso=52, sh=30, arm=30, head=20, tw=30, hw=20, neck=2, stance=17, hipw=10, lr=8.5, body=STONE, limb=BONE, robe=26, hem=18, sash=RUST,
                       headf=lambda f, x, y, s, ps, b: head_lantern(f, x, y, 2.0, ps, b), torso_fx=door_fx, after=door_after, reach=92,
                       weapon=lambda f, h, ps: wep_pole(f, h, ps, 112, h_hammer(2.0), WOOD, 3), seed=37))


def mag_head(dark):
    def g(f, x, y, s, ps, back):
        R = DARK if dark else BONE
        f.poly([(x - 10, y + 12), (x + 10, y + 12), (x + 9, y - 8), (x - 9, y - 8)], R)
        f.poly([(x - 24, y - 8), (x + 24, y - 8), (x + 13, y - 13), (x - 13, y - 13)], R)
        f.poly([(x - 9, y - 13), (x + 9, y - 13), (x + 9, y - 24), (x - 9, y - 24)], R)
        if not back:
            c = (255, 255, 255) if dark else K
            f.line([(x - 6, y), (x - 2, y)], c, 2)
            f.line([(x + 2, y), (x + 6, y)], c, 2)
            f.line([(x, y - 6), (x, y + 10)], c)
    return g


def scales(dark):
    def g(f, J, ps, back):
        x, y = J['hL']
        R = DARK if dark else BONE
        tilt = ps['sway'] * 2 + (6 if dark else -6)
        f.limb((x - 16, y - 4 - tilt), (x + 16, y - 4 + tilt), 1.2, 1.2, BRASS)
        for sg in (-1, 1):
            q = (x + sg * 16, y - 4 + sg * tilt)
            f.line([q, (q[0] - 5, q[1] + 14)])
            f.line([q, (q[0] + 5, q[1] + 14)])
            f.poly([(q[0] - 8, q[1] + 14), (q[0] + 8, q[1] + 14), (q[0] + 4, q[1] + 18), (q[0] - 4, q[1] + 18)], R)
    return g


def magistrate(dark):
    R = DARK if dark else BONE
    return person(dict(w=248, h=208, leg=52, torso=44, sh=17, arm=25, head=16, tw=17, hw=13, neck=2, lr=4.6, body=R, limb=R, robe=24, legs=False, headf=mag_head(dark), after=scales(dark),
                       weapon=lambda f, h, ps: wep_pole(f, h, ps, 84, h_blade(40, 9, R), BRASS, 2, .12), sash=RUST, reach=78, seed=41, cracks=0 if dark else 4))


# (the Cartographer has his own tool: draw_cartographer.py)


# Namue: the One before you
def namue_before(f, J, ps, back):
    x, y = J['head']
    for k in range(-9, 10):                       # hair to the floor
        s = math.sin(k * 1.7) * 5
        f.line([(x + k * 1.6, y - 6), (x + k * 4 + s, y + 50), (x + k * 6 + s + ps['sway'] * 3, y + 118 + (k * 7 % 13))], K, 4)
        f.line([(x + k * 1.6 - 1, y - 6), (x + k * 4 + s - 1, y + 50), (x + k * 6 + s + ps['sway'] * 3 - 1, y + 112 + (k * 7 % 13))], (37, 37, 38), 1)


def head_namue(f, x, y, s, ps, back):
    f.ell(x, y, 13, 17, DARK, bright=.25)
    if not back:
        for sg in (-1, 1):
            f.ell(x + sg * 5, y - 1, 2.6, 3.4, [(255, 255, 255)] * 6, ink=False)
        f.line([(x - 5, y + 4), (x - 5, y + 13)], (120, 116, 110))
        f.line([(x + 5, y + 4), (x + 5, y + 11)], (120, 116, 110))
        if ps['mouth'] > .4:
            f.ell(x, y + 10, 4, 5, [K] * 6, ink=False)
    for k in range(-3, 4):
        f.line([(x + k * 4, y - 17 + abs(k)), (x + k * 5, y + (2 if abs(k) == 3 else -8))], K, 3)


def namue_hands(f, J, ps, back):
    for sd, sg in (('R', -1), ('L', 1)):
        x, y = J['h' + sd]
        for k in range(-2, 3):
            f.limb((x, y), (x + sg * 4 + k * 7, y + 24 - abs(k) * 3), 2.2, .8, DARK, bright=.2)
    x, y = J['chest']
    f.ell(x, y + 14, 5, 6, [(23, 0, 10), (42, 4, 16), (88, 24, 34), (120, 44, 48), (120, 44, 48), (150, 60, 60)])


namue = person(dict(w=288, h=232, leg=64, torso=54, sh=22, arm=40, head=20, tw=20, hw=14, neck=6, lr=6, body=DARK, limb=DARK, robe=44, legs=False, headf=head_namue, before=namue_before, after=namue_hands, reach=104, seed=47))
namue_lit = person(dict(w=288, h=232, leg=64, torso=54, sh=22, arm=40, head=20, tw=20, hw=14, neck=6, lr=6, body=BONE, limb=BONE, robe=44, legs=False, reach=104, seed=47,
                        headf=lambda f, x, y, s, ps, b: (f.ell(x, y, 13, 17, BONE), [f.line([(x + g * 5 - 3, y), (x + g * 5, y + 2), (x + g * 5 + 3, y)]) for g in (-1, 1)], f.line([(x - 3, y + 9), (x, y + 10), (x + 3, y + 9)]),
                                                         [f.line([(x + k * 4, y - 17 + abs(k)), (x + k * 5, y + (2 if abs(k) == 3 else -9))], K, 3) for k in range(-3, 4)]),
                        before=namue_before, after=lambda f, J, ps, b: f.glow(J['chest'][0], J['chest'][1] + 14, 60, .5)))


# The Redactor: strikes things out
def redactor(ps, back, k):
    f = Fig(312, 240, 53)
    cx, cy = 156 + ps['lean'], 128 + ps['hy'] * 2 + ps['crouch'] * .6
    r = np.random.default_rng(5)
    for i in range(26):
        a = i / 26 * math.tau
        L = 46 + r.uniform(0, 34)
        x, y = cx + math.cos(a) * L * .9, cy + math.sin(a) * L * .72
        w = r.uniform(16, 40)
        jx = math.sin(k * 1.4 + i) * 3
        f.poly([(x - w + jx, y - 5), (x + w + jx, y - 5), (x + w + jx, y + 5), (x - w + jx, y + 5)], [K, K, (8, 8, 8), (12, 12, 12), (16, 16, 16), (25, 25, 25)])
    f.ell(cx, cy, 40, 46, PAPER)
    m = f.ell(cx, cy, 38, 44, PAPER, ink=False)
    for q in range(-7, 8):
        w = 30 - abs(q) * 2 - (q * 5 % 9)
        f.line([(cx - w, cy + q * 6), (cx + w, cy + q * 6)], (95, 95, 95) if q % 3 else K, 1 if q % 3 else 4, over=m)
    if not back:
        o = 7 + ps['mouth'] * 7
        f.ell(cx, cy - 6, 15, o, [K] * 6)
        f.ell(cx + ps['head'], cy - 6, 4, min(o, 5), EMBER + [EMBER[-1]], ink=False)
    J = joints(312, 240, ps, dict(leg=60, torso=40, sh=42, arm=34, head=1))
    for sd in 'LR':
        f.limb((cx + (-34 if sd == 'R' else 34), cy + 6), J['e' + sd], 4, 3.4, DARK, bright=.2)
        f.limb(J['e' + sd], J['h' + sd], 3.4, 3, DARK, bright=.2)
        for q in range(-2, 3):
            f.limb(J['h' + sd], (J['h' + sd][0] + q * 5, J['h' + sd][1] + 14), 1.6, .8, BONE)
    p = wep_pole(f, J['hR'], ps, 96, None, WOOD, 3, .15)
    d, n = dirv(ps['wep'], 28), dirv(ps['wep'] + 90, 8)
    f.poly([(p[0] - n[0], p[1] - n[1]), (p[0] + n[0], p[1] + n[1]), (p[0] + n[0] * .8 + d[0] * .6, p[1] + n[1] * .8 + d[1] * .6), (p[0] + d[0], p[1] + d[1]), (p[0] - n[0] * .8 + d[0] * .6, p[1] - n[1] * .8 + d[1] * .6)], [K, K, K, (16, 16, 16), (25, 25, 25), (37, 37, 37)])
    draw_smear(f, ps, J, 96)
    return f


# ── beasts and small things ─────────────────────────────────────────────────────────────────
def hound(kind, k, n):
    f = Fig(144, 96, 59)
    t = k / max(1, n) * math.tau
    lunge = {'wind': -8, 'hit': 10}.get(kind, 0)
    crouch = {'wind': 9, 'hit': 2, 'stag': 8}.get(kind, 0)
    y = 48 + crouch + (math.sin(t * 2) * 2 if kind == 'walk' else math.sin(t))
    x = 72 + lunge
    for i, (lx, ph) in enumerate(((-26, 0), (-18, 2.2), (18, 3.1), (26, 5))):
        s = math.sin(t + ph) * 11 if kind == 'walk' else (14 if lx > 0 else -12) if kind == 'hit' else 0
        kn = (x + lx + s * .4, y + 20)
        f.limb((x + lx * .85, y + 6), kn, 5, 3, DARK, bright=.1)
        f.limb(kn, (x + lx + s, 88 - (max(0, math.cos(t + ph)) * 6 if kind == 'walk' else 0)), 2.6, 2, DARK, bright=.1)
    f.limb((x + 30, y), (x - 26, y - 4), 11, 14, DARK, bright=.1)
    f.limb((x + 34, y - 4), (x + 58, y - 16 + math.sin(t) * 5), 3, 1, DARK)
    for q in range(6):                               # a lit spine: someone's light, badly put back
        f.limb((x - 22 + q * 9, y - 14 + abs(q - 2)), (x - 20 + q * 9, y + 4), 1.4, .8, BONE)
    hx, hy = x - 46, y - 10 + (4 if kind == 'wind' else 0)
    f.limb((x - 28, y - 6), (hx + 6, hy), 9, 8, DARK, bright=.1)
    f.poly([(hx + 10, hy - 9), (hx - 10, hy - 4), (hx - 20, hy + 1), (hx - 18, hy + 5), (hx + 8, hy + 7)], BONE)
    if kind in ('hit', 'wind'):
        f.poly([(hx + 6, hy + 8), (hx - 16, hy + 14), (hx - 14, hy + 18), (hx + 6, hy + 14)], BONE)
        for q in range(5):
            f.dot(hx - 14 + q * 4, hy + 8, (255, 255, 255))
    f.dot(hx - 3, hy - 2, (232, 112, 40), 1)
    f.poly([(hx + 6, hy - 8), (hx + 12, hy - 20), (hx + 14, hy - 6)], DARK)
    return f


def inkling(kind, k, n):
    f = Fig(112, 112, 61)
    t = k / max(1, n) * math.tau
    rise = {'puddle': 0, 'rise': (k + 1) / n, 'idle': 1, 'walk': 1, 'wind': 1.15, 'hit': .8, 'stag': .7}[kind]
    INK = [K, K, (6, 6, 8), (12, 12, 14), (20, 20, 24), (40, 42, 50)]
    f.ell(56, 102, 34 + math.sin(t) * 2, 5, INK)
    if rise < .05:
        f.dot(48, 101, (255, 255, 255))
        f.dot(62, 101, (255, 255, 255))
        return f
    top = 102 - 66 * rise
    pts = []
    for q in range(9):
        a = q / 8
        w = 9 + 20 * a ** 1.5 + math.sin(a * 9 + t) * 2.4
        pts.append((56 - w, top + (102 - top) * a))
    f.poly(pts + [(112 - p[0], p[1]) for p in reversed(pts)], INK)
    f.ell(56 + math.sin(t) * 2, top, 12, 13, INK)
    for sg in (-1, 1):
        a = {'wind': 2.6, 'hit': .5}.get(kind, 1.1) + math.sin(t + sg) * .15
        e = (56 + sg * (12 + math.sin(a) * 20), top + 20 - math.cos(a) * -20)
        g = (e[0] + sg * math.sin(a * .7) * 20, e[1] + math.cos(a * 1.1) * 20)
        f.limb((56 + sg * 10, top + 18), e, 5, 4, INK)
        f.limb(e, g, 4, 2, INK)
        f.limb(g, (g[0], g[1] + 9), 1.6, .7, INK)
        f.ell(56 + sg * 4.5 + math.sin(t) * 2, top - 1, 2.4, 3, [(255, 255, 255)] * 6, ink=False)
    if kind in ('hit', 'wind'):
        f.ell(56, top + 8, 4, 5, [(255, 255, 255)] * 6, ink=False)
    return f


def moth(k):
    f = Fig(48, 48, 67)
    w = [18, 12, 5, 12][k]
    for sg in (-1, 1):
        f.poly([(24, 20), (24 + sg * w, 10), (24 + sg * w * 1.05, 24), (24 + sg * w * .6, 34), (24, 28)], PAPER)
        if w > 8:
            f.dot(24 + sg * w * .6, 18, K, 1)
    f.limb((24, 16), (24, 32), 2.4, 1.6, SHADE)
    f.dot(23, 15, (232, 112, 40))
    f.dot(26, 15, (232, 112, 40))
    return f


def apogee(k, open_=False):
    """The heart of the orrery: a black sun in brass rings."""
    f = Fig(224, 224, 83)
    c = 112
    t = k / 6 * math.tau
    for i, (rx, ry, a) in enumerate(((100, 30, .4), (88, 40, -.7), (74, 60, 1.3))):
        for q in range(48):
            u = q / 48 * math.tau
            if math.sin(u) > 0:
                continue
            x, y = math.cos(u) * rx, math.sin(u) * ry * math.cos(t * .5 + i)
            f.ell(c + x * math.cos(a) - y * math.sin(a), c + x * math.sin(a) + y * math.cos(a), 3, 3, BRASS)
    for q in range(24):
        d = dirv(q * 15 + k * 2.5, 66 if q % 2 else 58)
        f.limb((c + d[0] * .7, c + d[1] * .7), (c + d[0], c + d[1]), 3, .8, BONE)
    f.ell(c, c, 46, 46, BRASS)
    f.ell(c, c, 38, 38, [K] * 6)
    if open_:
        f.ember(f.mask(lambda d: d.ellipse([c - 24, c - 24, c + 24, c + 24], fill=1)), c, c, 26)
    else:
        for q in range(7):
            d = dirv(q * 51.4, 28)
            f.ell(c + d[0], c + d[1], 3.4, 3.4, [(255, 190, 90)] * 6 if q <= k % 7 and q < 4 else [(62, 40, 18)] * 6, ink=False)
        f.ell(c, c, 5, 5, [(255, 238, 190)] * 6, ink=False)
    for i, (rx, ry, a) in enumerate(((100, 30, .4), (88, 40, -.7), (74, 60, 1.3))):
        for q in range(48):
            u = q / 48 * math.tau
            if math.sin(u) <= 0:
                continue
            x, y = math.cos(u) * rx, math.sin(u) * ry * math.cos(t * .5 + i)
            f.ell(c + x * math.cos(a) - y * math.sin(a), c + x * math.sin(a) + y * math.cos(a), 3, 3, BRASS)
        x, y = math.cos(t + i * 2) * rx, abs(math.sin(t + i * 2)) * ry * math.cos(t * .5 + i)
        f.ell(c + x * math.cos(a) - y * math.sin(a), c + x * math.sin(a) + y * math.cos(a), 7, 7, BONE)
    return f


def shadow_man(ps, back, k):
    """Lies on the ground: a flat black figure, drawn tall."""
    S = dict(w=208, h=272, leg=92, torso=66, sh=13, arm=44, head=18, tw=13, hw=9, neck=5, lr=4)
    B = [K] * 6
    f = Fig(208, 272, 1)
    J = joints(208, 272, ps, S)
    for sd in 'RL':
        f.limb(J['p' + sd], J['k' + sd], 6, 5, B)
        f.limb(J['k' + sd], J['f' + sd], 5, 3, B)
        f.limb(J['s' + sd], J['e' + sd], 5, 4, B)
        f.limb(J['e' + sd], J['h' + sd], 4, 3, B)
        for q in range(-2, 3):
            f.limb(J['h' + sd], (J['h' + sd][0] + q * 4, J['h' + sd][1] + 16), 1.5, .8, B)
    c, h = J['chest'], J['hip']
    f.poly([(c[0] - 15, c[1]), (c[0] + 15, c[1]), (h[0] + 10, h[1] + 4), (h[0] - 10, h[1] + 4)], B)
    f.ell(*J['head'], 10, 14, B)
    f.poly([(J['head'][0] - 22, J['head'][1] - 8), (J['head'][0] + 22, J['head'][1] - 8), (J['head'][0], J['head'][1] - 26)], B)
    return f


# ── people you can talk to ──────────────────────────────────────────────────────────────────
def oshemi(k, grey=False):
    """The last lamplighter: kneeling, a small lamp in her lap."""
    f = Fig(128, 128, 71)
    s = [0, 1, 1, 0][k]
    R = STONE if grey else BONE
    m = f.poly([(64 - 12, 62 + s), (64 + 12, 62 + s), (64 + 20, 96), (64 + 34, 120), (64 - 34, 120), (64 - 20, 96)], R)
    for q in (-14, -4, 8, 18):
        f.line([(64 + q * .5, 78), (64 + q * 1.6, 118)], over=m)
    f.poly([(64 - 15, 84 + s), (64 + 15, 84 + s), (64 + 15, 89 + s), (64 - 15, 89 + s)], RUST, ink=False)
    f.poly([(64 - 13, 60 + s), (64 - 15, 40 + s), (64 - 6, 28 + s), (64 + 6, 28 + s), (64 + 15, 40 + s), (64 + 13, 60 + s)], R, bright=-.1)
    f.ell(64, 46 + s, 8, 10, R, bright=.2)
    f.line([(58, 46 + s), (62, 46 + s)])
    f.line([(66, 46 + s), (70, 46 + s)])
    f.line([(62, 52 + s), (66, 52 + s)])
    for sg in (-1, 1):
        f.limb((64 + sg * 13, 66 + s), (64 + sg * 18, 84 + s), 4.4, 4, R)
        f.limb((64 + sg * 18, 84 + s), (64 + sg * 7, 98), 4, 2.6, R)
    f.poly([(56, 98), (72, 98), (70, 112), (58, 112)], STONE)
    mm = f.mask(lambda d: d.rectangle([59, 101, 69, 109], fill=1))
    f.ember(mm, 64, 107, 10)
    f.poly([(53, 98), (75, 98), (68, 92), (60, 92)], STONE)
    f.glow(64, 104, 30, .35)
    return f


def tobaru(k):
    """The founder who cast the sixteen lamps."""
    ps = [dict(BASE, aR=(120, 160), wep=-10, aL=(30, -40)), dict(BASE, aR=(130, 170), wep=-20, aL=(30, -40), hy=-1), dict(BASE, crouch=5, aR=(40, -20), wep=120, aL=(30, -40), hy=2), dict(BASE, crouch=4, aR=(45, -10), wep=110, aL=(30, -40))][k]

    def hd(f, x, y, s, p, b):
        f.ell(x, y, 8, 9, SHADE, bright=.25)
        f.poly([(x - 8, y - 3), (x + 8, y - 3), (x + 8, y + 1), (x - 8, y + 1)], RUST)     # blindfold
        f.poly([(x - 7, y + 4), (x + 7, y + 4), (x + 3, y + 17), (x - 4, y + 15)], BONE)
    d = person(dict(leg=30, torso=30, sh=15, arm=16, head=10, tw=15, hw=12, neck=1, stance=9, lr=5, body=RUST, limb=SHADE, headf=hd, seed=73, robe=14, hem=14,
                    weapon=lambda f, h, p: wep_pole(f, h, p, 34, h_hammer(.8), back=.1)))
    return d(ps, False, k)


def kaseko(k):
    """Hangs by her ankles from the cistern roof, comfortable."""
    f = Fig(112, 160, 79)
    s = [0, 1, 2, 1][k]
    cx = 56 + s
    f.line([(56, 0), (cx, 34)], (120, 116, 110), 2)
    f.limb((cx - 3, 34), (cx - 5, 66), 3, 4, SHADE)
    f.limb((cx + 3, 34), (cx + 5, 66), 3, 4, SHADE)
    f.poly([(cx - 9, 62), (cx + 9, 62), (cx + 12, 102), (cx - 12, 102)], SHADE, bright=.1)
    f.poly([(cx - 9, 62), (cx + 9, 62), (cx + 15, 50), (cx - 15, 50)], SHADE)
    f.ell(cx, 114, 7, 9, STONE, bright=.2)
    f.line([(cx - 4, 114), (cx - 2, 114)])
    f.line([(cx + 2, 114), (cx + 4, 114)])
    f.line([(cx - 3, 109), (cx, 107), (cx + 3, 109)])
    for q in range(-4, 5):
        f.line([(cx + q, 121), (cx + q * 2 + s, 144 - abs(q) * 2)], (170, 167, 162) if q % 2 else (95, 95, 95), 2)
    for sg in (-1, 1):
        f.limb((cx + sg * 10, 98), (cx + sg * 20, 112), 3, 2.6, SHADE)
        f.limb((cx + sg * 20, 112), (cx + sg * 10, 124), 2.6, 2, SHADE)
    return f


def simple(name, fn, anims, w, h, base):
    """anims: {name: (args list, fps, loop)} for hand-rolled creatures."""
    A = {k: ([(k0, i, len(a)) for i, k0 in enumerate(a)], fps, loop, False) for k, (a, fps, loop) in anims.items()}
    return sheet(name, lambda p, b, k: fn(*p), A, w, h, base)


STD = {
    'wickman': (wickman, 168, 148, ('over', 'side', 'thr')), 'half': (half, 168, 148, ('side', 'over', 'thr')), 'gatepost': (gatepost, 168, 148, ('thr', 'side', 'over')),
    'cantor': (cantor, 168, 148, ('side',)), 'quillman': (quillman, 168, 148, ('thr', 'side')), 'folded': (folded, 168, 148, ('side', 'over', 'thr')),
    'afterimage': (afterimage, 168, 148, ('over',)), 'sunstruck': (sunstruck, 224, 190, ('over', 'side')), 'tickman': (tickman, 168, 148, ('over', 'side', 'thr')),
    'other': (other, 168, 148, ('side', 'over', 'thr')), 'shade': (shade, 168, 148, ('side', 'over', 'thr')), 'three': (three, 168, 148, ('side', 'over', 'thr')),
    'doorward': (doorward, 296, 240, ('over', 'side', 'thr')), 'mag_lit': (magistrate(False), 248, 208, ('over', 'side', 'thr')), 'mag_dark': (magistrate(True), 248, 208, ('over', 'side', 'thr')),
    'namue': (namue, 288, 232, ('over', 'side', 'thr')), 'namue_lit': (namue_lit, 288, 232, ('side',)),
    'redactor': (redactor, 312, 240, ('over', 'side', 'thr')), 'shadow_man': (shadow_man, 208, 272, ('over', 'side', 'thr')),
}
SMALL = {
    'hound': (hound, 144, 96, 6, {'idle': (['idle'] * 4, 5, True), 'walk': (['walk'] * 6, 12, True), 'wind1': (['wind'] * 2, 0, False), 'hit1': (['hit'] * 2, 0, False), 'stag': (['stag'] * 2, 6, False)}),
    'inkling': (inkling, 112, 112, 6, {'idle': (['idle'] * 4, 6, True), 'walk': (['walk'] * 4, 8, True), 'puddle': (['puddle'] * 2, 2, True), 'rise': (['rise'] * 5, 10, False), 'wind1': (['wind'] * 2, 0, False), 'hit1': (['hit'] * 2, 0, False), 'stag': (['stag'] * 2, 6, False)}),
}


def job(name):
    if name in STD:
        fn, w, h, atk = STD[name]
        return sheet(name, fn, frames_std(atk, back=name not in ('redactor', 'shadow_man', 'namue_lit')), w, h, 6)
    if name in SMALL:
        fn, w, h, base, an = SMALL[name]
        return simple(name, fn, an, w, h, base)
    four = lambda fn: {'idle': ([0, 1, 2, 3], 4, True, False)}
    if name == 'apogee':
        return sheet(name, lambda p, b, k: apogee(p % 10, p >= 10), {'idle': ([0, 1, 2, 3, 4, 5], 7, True, False), 'stag': ([10, 11], 6, True, False), 'kneel': ([0], 0, False, False)}, 224, 224, 0)
    if name == 'moth':
        return sheet(name, lambda p, b, k: moth(p), {'idle': ([0, 1, 2, 3], 14, True, False)}, 48, 48, 10)
    if name == 'oshemi':
        return sheet(name, lambda p, b, k: oshemi(p), four(0), 128, 128, 7)
    if name == 'oshemi_grey':
        return sheet(name, lambda p, b, k: oshemi(p, True), four(0), 128, 128, 7)
    if name == 'tobaru':
        return sheet(name, lambda p, b, k: tobaru(p), {'idle': ([0, 1, 2, 3], 3, True, False)}, 168, 148, 6)
    if name == 'kaseko':
        return sheet(name, lambda p, b, k: kaseko(p), four(0), 112, 160, 0)


ALL = list(STD) + list(SMALL) + ['apogee', 'moth', 'oshemi', 'oshemi_grey', 'tobaru', 'kaseko']

if __name__ == '__main__':
    todo = sys.argv[1:] or ALL
    with Pool(min(6, os.cpu_count() or 2)) as p:
        for n, c in p.imap_unordered(job, todo):
            print(f'  {n:20s} {c} frames')
