"""
draw_cast.py  -  Everyone who is new, on one sheet, from the game's own sprites.  Writes docs/cast.png
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from pixel_ui import FONT  # noqa: E402

W, PAD, INK = 1240, 26, (7, 6, 8)


def pose(sheet, anim, k=0, tint=1.0):
    d = json.load(open(f'assets/sheets/{sheet}.json'))
    n = d['anims'][anim][0] + k
    im = Image.open(f'assets/sheets/{sheet}.png').convert('RGBA')
    x, y = n % d['cols'] * d['fw'], n // d['cols'] * d['fh']
    im = im.crop((x, y, x + d['fw'], y + d['fh']))
    a = np.asarray(im).astype(float)
    a[..., :3] = np.clip(a[..., :3] * tint, 0, 255)
    im = Image.fromarray(a.astype('uint8'))
    return im.crop(im.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox())


def label(s, style='bone', k=2):
    im = FONT.render(s, style, jitter=False)
    return im.resize((im.width * k, im.height * k), 0)


ROWS = [
    ('PEOPLE', [('OSHEMI', 'keeps the lamps', 'oshemi', 'idle', 0, 1.2), ('TOBARU', 'the blind smith', 'tobaru', 'idle', 0, 1.2), ('THREE', 'has met you before', 'three', 'idle', 0, 1.5), ('KASEKO', 'hung by the feet', 'kaseko', 'idle', 0, 1.3)]),
    ('BOSSES', [('BASARU', 'the doorward', 'doorward', 'idle', 0, 1.1), ('EVEN MAGISTRATE', 'the lit half', 'mag_lit', 'idle', 0, 1.0), ('EVEN MAGISTRATE', 'the dark half', 'mag_dark', 'idle', 0, 2.2), ('LAMPLESS DAM', 'mother of strays', 'hound', 'idle', 0, 1.6)]),
    ('', [('THE REDACTOR', 'struck out his own name', 'redactor', 'idle', 0, 1.15), ('THE LONG SHADOW', 'wanted a little more', 'shadow_man', 'idle', 0, 1.0), ('APOGEE', 'counts the minutes', 'apogee', 'idle', 0, 1.0), ('NAMUE', 'the one before you', 'namue', 'idle', 0, 2.8)]),
    ('IN THE DARK', [(n, '', s, a, k, t) for n, s, a, k, t in [('WICKMAN', 'wickman', 'idle', 0, 1.1), ('HALF', 'half', 'idle', 0, 1.2), ('GATEPOST', 'gatepost', 'idle', 0, 1.1), ('CANTOR', 'cantor', 'idle', 0, 1.3), ('QUILLMAN', 'quillman', 'idle', 0, 1.7), ('FOLDED', 'folded', 'idle', 0, 1.1), ('AFTERIMAGE', 'afterimage', 'idle', 0, 1.0)]]),
    ('', [(n, '', s, a, k, t) for n, s, a, k, t in [('SUNSTRUCK', 'sunstruck', 'idle', 0, 1.1), ('TICKMAN', 'tickman', 'idle', 0, 1.1), ('STRAY HOUND', 'hound', 'walk', 1, 1.6), ('INKLING', 'inkling', 'idle', 0, 2.4), ('LAMP MOTH', 'moth', 'idle', 0, 1.1), ('OTHER DITHER', 'other', 'idle', 0, 1.6), ('YOUR DARK', 'shade', 'idle', 0, 2.8)]]),
]

strips = []
for head, cast in ROWS:
    ims = [pose(s, a, k, t) for _, _, s, a, k, t in cast]
    ims = [im.resize((im.width * 2, im.height * 2), 0) if n == 'LAMPLESS DAM' else im for im, (n, *_) in zip(ims, cast)]
    top = 40 if head else 6
    h = max(im.height for im in ims)
    st = Image.new('RGB', (W, top + h + (58 if cast[0][1] else 42)), INK)
    if head:
        t = label(head, 'ember')
        st.paste(t, (PAD, 8), t)
    cw = (W - 2 * PAD) / len(cast)
    # a floor glow, dithered, so that the dark ones have something to be dark against
    yy, xx = np.mgrid[0:st.height, 0:W]
    B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16
    g = np.zeros(yy.shape)
    for i, im in enumerate(ims):
        g = np.maximum(g, 1 - np.hypot((xx - PAD - (i + .5) * cw) / (cw * .56), (yy - top - h * .62) / (h * .62)))
    a = np.asarray(st).copy()
    a[(g * .62 > B[yy % 4, xx % 4] + .02) & (yy > top) & (yy < top + h)] = (50, 40, 42)
    st = Image.fromarray(a)
    for i, (im, c) in enumerate(zip(ims, cast)):
        cx = PAD + (i + .5) * cw
        y = top if c[0] == 'KASEKO' else top + (h - im.height) // 2 if c[0] == 'LAMP MOTH' else top + h - im.height
        st.paste(im, (int(cx - im.width / 2), y), im)
        for s, sty, dy, k in ((c[0], 'bone', 10, 2), (c[1], 'ember', 34, 1.0)):
            if s:
                t = label(s, sty, 2 if k == 2 else 1)
                st.paste(t, (int(cx - t.width / 2), top + h + dy), t)
    strips.append(st)

sheet = Image.new('RGB', (W, sum(s.height for s in strips) + 20), INK)
y = 10
for s in strips:
    sheet.paste(s, (0, y))
    y += s.height
os.makedirs('docs', exist_ok=True)
sheet.save('docs/cast.png')
print('docs/cast.png', sheet.size)
