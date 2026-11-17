"""
pixel_ui.py  -  Hand-drawn pixel UI for The Last Dither.

Everything here is rendered into small PIL images at "logical" pixel size and shown on
camera.ui quads scaled by an integer factor, so the UI is as chunky and crisp as the sprites.

  * PixelFont   - a hand-made 5x7 font: bone-gradient letters, worn pixels, black outline,
                  drop shadow; glyphs are pre-rendered once and pasted, so text is cheap.
  * PixelText   - an Entity that shows a string; `reveal` dithers letters in one by one.
  * builders    - narration panel, objective tag, key-caps, title lettering, vignette.
"""
import math
import random

from PIL import Image, ImageDraw
from ursina import Entity, Texture, camera, window, color

# ── palette (same as the sprites) ────────────────────────────────────────────────────────
K = (0, 0, 0, 255)
BONE_TOP = (238, 232, 220)
BONE_BOT = (150, 145, 138)
EMBER_TOP = (255, 214, 140)
EMBER_BOT = (214, 92, 34)
DIM_TOP = (160, 156, 150)
DIM_BOT = (96, 94, 92)
WINE = (60, 8, 20)
STYLES = {
    'bone': (BONE_TOP, BONE_BOT),
    'ember': (EMBER_TOP, EMBER_BOT),
    'dim': (DIM_TOP, DIM_BOT),
    'ink': ((40, 34, 30), (20, 16, 14)),        # dark ink, used on the parchment
}

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def bayer(x, y):
    return (BAYER[y % 4][x % 4] + 0.5) / 16.0


def lerp_rgb(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ── the font: 5x7 capitals, digits, punctuation (narrow glyphs keep their own width) ───────
_G = {
    'A': ".###.|#...#|#...#|#####|#...#|#...#|#...#", 'B': "####.|#...#|#...#|####.|#...#|#...#|####.",
    'C': ".###.|#...#|#....|#....|#....|#...#|.###.", 'D': "####.|#...#|#...#|#...#|#...#|#...#|####.",
    'E': "#####|#....|#....|####.|#....|#....|#####", 'F': "#####|#....|#....|####.|#....|#....|#....",
    'G': ".###.|#...#|#....|#.###|#...#|#...#|.####", 'H': "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    'I': ".###.|..#..|..#..|..#..|..#..|..#..|.###.", 'J': "..###|...#.|...#.|...#.|...#.|#..#.|.##..",
    'K': "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#", 'L': "#....|#....|#....|#....|#....|#....|#####",
    'M': "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#", 'N': "#...#|#...#|##..#|#.#.#|#..##|#...#|#...#",
    'O': ".###.|#...#|#...#|#...#|#...#|#...#|.###.", 'P': "####.|#...#|#...#|####.|#....|#....|#....",
    'Q': ".###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#", 'R': "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    'S': ".####|#....|#....|.###.|....#|....#|####.", 'T': "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    'U': "#...#|#...#|#...#|#...#|#...#|#...#|.###.", 'V': "#...#|#...#|#...#|#...#|#...#|.#.#.|..#..",
    'W': "#...#|#...#|#...#|#.#.#|#.#.#|#.#.#|.#.#.", 'X': "#...#|#...#|.#.#.|..#..|.#.#.|#...#|#...#",
    'Y': "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..", 'Z': "#####|....#|...#.|..#..|.#...|#....|#####",
    '0': ".###.|#...#|#..##|#.#.#|##..#|#...#|.###.", '1': "..#..|.##..|..#..|..#..|..#..|..#..|.###.",
    '2': ".###.|#...#|....#|...#.|..#..|.#...|#####", '3': "####.|....#|....#|.###.|....#|....#|####.",
    '4': "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.", '5': "#####|#....|####.|....#|....#|#...#|.###.",
    '6': ".###.|#....|#....|####.|#...#|#...#|.###.", '7': "#####|....#|...#.|..#..|.#...|.#...|.#...",
    '8': ".###.|#...#|#...#|.###.|#...#|#...#|.###.", '9': ".###.|#...#|#...#|.####|....#|....#|.###.",
    '.': ".|.|.|.|.|.|#", ',': "..|..|..|..|..|.#|#.", "'": "#|#|.|.|.|.|.", '"': "#.#|#.#|...|...|...|...|...",
    '-': "...|...|...|###|...|...|...", '!': "#|#|#|#|#|.|#", '?': ".###.|#...#|....#|...#.|..#..|.....|..#..",
    ':': ".|#|.|.|.|#|.", ';': "..|.#|..|..|..|.#|#.", '(': ".#|#.|#.|#.|#.|#.|.#", ')': "#.|.#|.#|.#|.#|.#|#.",
    '/': "....#|...#.|...#.|..#..|.#...|.#...|#....", '[': "##|#.|#.|#.|#.|#.|##", ']': "##|.#|.#|.#|.#|.#|##",
    '+': ".....|..#..|..#..|#####|..#..|..#..|.....", '·': ".|.|.|#|.|.|.",
}
GLYPH_H = 7
SPACE_W = 3
TRACK = 1


class PixelFont:
    """Pre-renders each glyph per style (with wear, outline and shadow) and pastes them."""

    def __init__(self):
        self.shapes = {}
        for ch, rows in _G.items():
            rows = rows.split('|')
            self.shapes[ch] = (len(rows[0]), [(x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == '#'])
        self.cache = {}
        self.reveal_masks = {}

    def glyph(self, ch, style, variant):
        key = (ch, style, variant)
        if key in self.cache:
            return self.cache[key]
        w, pts = self.shapes.get(ch, self.shapes['?'])
        top, bot = STYLES[style]
        rng = random.Random(hash((ch, variant)) & 0xffff)
        im = Image.new('RGBA', (w + 3, GLYPH_H + 3), (0, 0, 0, 0))
        px = im.load()
        body = set((x + 1, y + 1) for x, y in pts)
        carved = style == 'ink'                   # ink letters are cut into a surface: no outline
        for (x, y) in ([] if carved else body):   # shadow (down-right) then outline
            for dx, dy in ((1, 1), (2, 2)):
                if (x + dx, y + dy) not in body:
                    px[x + dx, y + dy] = (0, 0, 0, 200)
        for (x, y) in ([] if carved else body):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + dx, y + dy) not in body:
                    px[x + dx, y + dy] = K
        for (x, y) in body:
            t = (y - 1) / (GLYPH_H - 1)
            c = lerp_rgb(top, bot, max(0.0, min(1.0, t * 0.85 + (bayer(x, y) - 0.5) * 0.3)))
            if rng.random() < 0.07:               # worn, eroded pixel
                c = lerp_rgb(bot, (40, 38, 36), 0.5)
            px[x, y] = c + (255,)
        self.cache[key] = im
        return im

    def width(self, text):
        w = 0
        for ch in text:
            w += SPACE_W + TRACK if ch == ' ' else self.shapes.get(ch, self.shapes['?'])[0] + TRACK
        return max(1, w - TRACK) + 3

    def _mask(self, w, h, level):
        key = (w, h, level)
        if key not in self.reveal_masks:
            m = Image.new('L', (w, h), 0)
            p = m.load()
            for y in range(h):
                for x in range(w):
                    if bayer(x, y) < level:
                        p[x, y] = 255
            self.reveal_masks[key] = m
        return self.reveal_masks[key]

    def render(self, text, style='bone', reveal=None, jitter=True):
        """reveal: None = all; float n = n letters fully shown, the next one dithering in."""
        text = text.upper()
        img = Image.new('RGBA', (self.width(text), GLYPH_H + 3), (0, 0, 0, 0))
        x = 0
        for i, ch in enumerate(text):
            if ch == ' ':
                x += SPACE_W + TRACK
                continue
            if reveal is not None and i >= reveal:
                part = reveal - i
                if part <= 0:
                    break
            g = self.glyph(ch, style, i % 3)
            yoff = 1 if jitter and (i * 7 + len(text)) % 11 == 0 else 0     # hand-cut irregularity
            if reveal is not None and i + 1 > reveal:
                lvl = max(0.0, min(1.0, reveal - i))
                img.paste(g, (x, yoff), self._mask(g.width, g.height, lvl))
            else:
                img.alpha_composite(g, (x, yoff))
            x += self.shapes.get(ch, self.shapes['?'])[0] + TRACK
        return img


FONT = PixelFont()


def ui_scale():
    """Screen pixels per logical UI pixel (integer, so the art stays crisp)."""
    return max(2, int(window.size[1] / 288))


class PixelImage(Entity):
    """A camera.ui quad showing a PIL image at integer pixel scale."""

    def __init__(self, image=None, anchor=(0, 0), px_scale=None, **kwargs):
        super().__init__(parent=camera.ui, model='quad', origin=anchor, **kwargs)
        self.px_scale = px_scale
        self.image_size = (1, 1)
        if image is not None:
            self.set_image(image)

    def set_image(self, img):
        self.texture = Texture(img)
        self.texture.filtering = None
        k = (self.px_scale or ui_scale()) / window.size[1]
        self.scale = (img.width * k, img.height * k)
        self.image_size = img.size


class PixelText(PixelImage):
    def __init__(self, text='', style='bone', px_scale=None, **kwargs):
        self._text, self._style, self._reveal = None, style, None
        super().__init__(px_scale=px_scale, **kwargs)
        self.text = text

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, value):
        if value != self._text:
            self._text = value
            self._reveal = None
            self._redraw()

    @property
    def reveal(self):
        return self._reveal

    @reveal.setter
    def reveal(self, value):
        q = None if value is None else round(value * 3) / 3     # 3 dither steps per letter
        if q != self._reveal:
            self._reveal = q
            self._redraw()

    def set_style(self, style):
        if style != self._style:
            self._style = style
            self._redraw()

    def _redraw(self):
        if not self._text:
            self.visible = False
            return
        self.visible = True
        self.set_image(FONT.render(self._text, self._style, self._reveal))


# ── builders ───────────────────────────────────────────────────────────────────────────────
def _curl(px, w, h, x, y, ang, length, rng):
    fx, fy, bend = float(x), float(y), 0.0
    for _ in range(length):
        bend = bend * 0.8 + rng.uniform(-0.15, 0.15)
        ang += bend
        fx += math.cos(ang); fy += math.sin(ang)
        if 0 <= int(fx) < w and 0 <= int(fy) < h:
            px[int(fx), int(fy)] = K
    rad, a, turn = 2.2, ang, rng.choice((-1, 1))
    for _ in range(9):
        a += 0.75 * turn; rad *= 0.85
        fx += math.cos(a) * rad * 0.8; fy += math.sin(a) * rad * 0.8
        if 0 <= int(fx) < w and 0 <= int(fy) < h:
            px[int(fx), int(fy)] = K


def _sigil(px, cx, cy, r, col):
    for a in range(0, 360, 6):
        t = math.radians(a)
        px[int(round(cx + math.cos(t) * r)), int(round(cy + math.sin(t) * r))] = col
    for a in range(0, 360, 45):
        t = math.radians(a)
        px[int(round(cx + math.cos(t) * (r + 2))), int(round(cy + math.sin(t) * (r + 2)))] = col
    for dy in range(-r + 2, r - 1):
        for dx in range(-r + 2, r - 1):
            if dx * dx + dy * dy < (r - 1.5) ** 2:
                px[cx + dx, cy + dy] = K


def build_panel(w, h, seed=1):
    """Ragged slab of dark ash-stone: dithered torn ends, broken bone rule lines,
    vine curls at the corners, an eclipse sigil at the left."""
    rng = random.Random(seed)
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(h):
        for x in range(w):
            edge = min(x, w - 1 - x) / 26.0                 # torn, dithered ends
            rag = (math.sin(y * 1.7 + seed) + math.sin(y * 0.6)) * 0.12
            if edge + rag < bayer(x, y) * 0.9 + 0.05:
                continue
            v = 14 + int(6 * math.sin(x * 0.07 + y * 0.3) * (bayer(x, y) - 0.5))
            px[x, y] = (v, v - 1, v + 1, 232)
    for y in (2, h - 3):                                     # broken rule lines
        for x in range(24, w - 24):
            if rng.random() < 0.9 and (x // 9 + y) % 7:
                px[x, y] = (150, 145, 138, 255)
                px[x, y + 1] = K
    for (x, y, ang) in ((26, 2, 3.4), (w - 27, 2, -0.3), (26, h - 3, 2.8), (w - 27, h - 3, 0.3)):
        _curl(px, w, h, x, y, ang, 10, rng)
    _sigil(px, 34, h // 2, 6, (194, 190, 182, 255))
    return img


def build_tab(text, style='ember'):
    t = FONT.render(text, style)
    w, h = t.width + 12, t.height + 6
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(h):
        for x in range(w):
            if (x in (0, w - 1) and 1 < y < h - 2) or (y in (0, h - 1) and 1 < x < w - 2):
                px[x, y] = (150, 60, 24, 255)
            elif 0 < x < w - 1 and 0 < y < h - 1:
                px[x, y] = (18, 10, 8, 235)
    img.alpha_composite(t, (6, 3))
    return img


def build_keycap(letter):
    """A small worn bone key-stone with the key carved into it."""
    t = FONT.render(letter, 'ink')
    w, h = max(13, t.width + 6), 13
    img = Image.new('RGBA', (w, h + 2), (0, 0, 0, 0))
    px = img.load()
    for y in range(h + 2):
        for x in range(w):
            corner = (x in (0, w - 1)) and (y in (0, h - 1, h, h + 1))
            if corner:
                continue
            if y >= h:
                px[x, y] = (70, 66, 62, 255)                # the key's front face
            elif x in (0, w - 1) or y in (0,):
                px[x, y] = K
            else:
                v = 0.75 - y / h * 0.35 + (bayer(x, y) - 0.5) * 0.2
                c = lerp_rgb((120, 116, 110), (232, 226, 214), max(0, min(1, v)))
                px[x, y] = c + (255,)
    img.alpha_composite(t, ((w - t.width) // 2 + 1, 2))
    return img


def build_hint(pairs):
    """[key] label   [key] label ..."""
    parts = []
    for key, label in pairs:
        parts.append(build_keycap(key))
        parts.append(FONT.render(' ' + label + '   ', 'dim'))
    w = sum(p.width for p in parts)
    h = max(p.height for p in parts)
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    x = 0
    for p in parts:
        img.alpha_composite(p, (x, (h - p.height) // 2))
        x += p.width
    return img


def build_objective(text, progress=None, total=3):
    """Hanging tag: eclipse sigil, the objective, and socket diamonds for progress."""
    t = FONT.render(text, 'bone')
    extra = 0 if progress is None else total * 9 + 6
    w, h = t.width + 30 + extra + 22, 17
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(h):
        for x in range(w):
            fade = (w - x) / 22.0
            if fade < bayer(x, y) * 1.0:
                continue
            px[x, y] = (10, 9, 11, 205)
    for x in range(w - 20):
        if (x // 5) % 5:
            px[x, h - 1] = (120, 116, 110, 255)
    _sigil(px, 9, h // 2, 5, (210, 204, 194, 255))
    img.alpha_composite(t, (20, 4))
    if progress is not None:
        x0 = 20 + t.width + 6
        for i in range(total):
            cx, cy = x0 + i * 9 + 3, h // 2
            lit = i < progress
            for dy in range(-3, 4):
                for dx in range(-3 + abs(dy), 4 - abs(dy)):
                    edge = abs(dx) + abs(dy) == 3
                    if lit:
                        c = (255, 214, 140) if abs(dx) + abs(dy) < 2 else (214, 92, 34)
                    else:
                        c = (120, 116, 110) if edge else (0, 0, 0)
                    px[cx + dx, cy + dy] = c + (255,)
    return img


def build_title(text, block=4, seed=3):
    """Huge eroded lettering that dissolves into dither toward its base."""
    small = FONT.render(text, 'bone', jitter=False)
    w, h = small.size
    img = small.resize((w * block, h * block), Image.NEAREST)
    px = img.load()
    rng = random.Random(seed)
    W, H = img.size
    for y in range(H):
        t = y / H
        for x in range(W):
            r, g, b, a = px[x, y]
            if not a or (r, g, b) == (0, 0, 0):
                continue
            if t > 0.55 and bayer(x // 2, y // 2) < (t - 0.55) * 2.2:   # dithered dissolve at the base
                px[x, y] = (0, 0, 0, 0)
                continue
            shade = 1 - t * 0.45 + (bayer(x, y) - 0.5) * 0.25
            px[x, y] = tuple(int(c * shade) for c in (238, 232, 220)) + (255,)
    for _ in range(int(W / 14)):                             # hairline cracks through the letters
        x, y = rng.randrange(W), rng.randrange(H // 2)
        for _ in range(rng.randint(5, 14)):
            if 0 <= x < W and 0 <= y < H and px[x, y][3] and px[x, y][:3] != (0, 0, 0):
                px[x, y] = K
            y += 1
            x += rng.choice((-1, 0, 1))
    for _ in range(int(W / 30)):                             # wine drips
        x = rng.randrange(W)
        col = [y for y in range(H) if px[x, y][3] and px[x, y][:3] != (0, 0, 0)]
        if col:
            y0 = col[-1]
            for y in range(y0, min(H, y0 + rng.randint(3, 10))):
                px[x, y] = WINE + (255,)
    return img


def build_vignette(w=320, h=180, strength=1.0):
    """Ordered-dither vignette (pixels are fully black or fully clear - it IS a dither)."""
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(h):
        for x in range(w):
            dx = (x - w / 2) / (w / 2)
            dy = (y - h / 2) / (h / 2)
            d = math.sqrt(dx * dx * 0.62 + dy * dy * 0.62)    # ~1.1 in the corners, ~0.8 mid-edge
            v = max(0.0, (d - 0.78) / 0.42) * strength
            if bayer(x, y) < v:
                px[x, y] = (0, 0, 0, 255)
    return img


# ── composite widgets used by the story ─────────────────────────────────────────────────────
from ursina import time as _time   # noqa: E402


class NarrationBox:
    """Caption panel at the bottom of the screen; the text dithers in letter by letter."""

    def __init__(self, y=-0.4):
        self.y = y
        self.panel = PixelImage(y=y, z=0.2, enabled=False)
        self.tab = PixelImage(anchor=(-0.5, -0.5), z=0.1, enabled=False)
        self.caption = PixelText('', y=y, z=0.0)
        self._key = None

    def show(self, speaker, text):
        k = ui_scale() / window.size[1]
        tw = FONT.width(text.upper())
        w = max(260, tw + 74)
        if self._key != w:
            self._key = w
            self.panel.set_image(build_panel(w, 30, seed=w))
        self.panel.enabled = True
        self.caption.x = 10 * k                       # leave room for the sigil on the left
        self.caption.text = text
        self.caption.reveal = 0
        if speaker:
            self.tab.set_image(build_tab(speaker))
            self.tab.position = (-w / 2 * k + 30 * k, self.y + 13 * k)
            self.tab.enabled = True
        else:
            self.tab.enabled = False

    def set_reveal(self, n):
        self.caption.reveal = n

    def hide(self):
        self.panel.enabled = self.tab.enabled = False
        self.caption.text = ''


class ObjectiveTag(Entity):
    """Top-left tag; slides in and dithers when the objective changes."""

    def __init__(self):
        super().__init__()
        self.img = PixelImage(anchor=(-0.5, 0.5), z=0.0, enabled=False)
        self.t = 1.0
        self.current = None

    def set(self, text, progress=None):
        key = (text, progress)
        if key == self.current:
            return
        self.current = key
        if not text:
            self.img.enabled = False
            return
        self.img.set_image(build_objective(text, progress))
        self.img.enabled = True
        self.t = 0.0

    def update(self):
        if not self.img.enabled:
            return
        self.t = min(1.0, self.t + _time.dt * 2.5)
        e = 1 - (1 - self.t) ** 3
        left = -window.aspect_ratio / 2
        self.img.position = (left + 0.012 - (1 - e) * 0.25, 0.488)
        self.img.alpha = e


class PromptTag:
    def __init__(self, y=-0.27):
        self.img = PixelImage(y=y, z=0.0, enabled=False)
        self.key = None

    def set(self, key=None, label=None):
        if (key, label) == self.key:
            return
        self.key = (key, label)
        if not key:
            self.img.enabled = False
            return
        self.img.set_image(build_hint([(key, label)]))
        self.img.enabled = True


class TitleCard:
    def __init__(self, title, sub, y=0.06):
        self.title = PixelImage(y=y, z=-21)
        self.sub = PixelText(sub, style='dim', y=y - 0.1, z=-21)
        self.set(title, sub)

    def set(self, title, sub):
        self.title.set_image(build_title(title))
        self.title.px_scale = None
        self.sub.text = sub

    @property
    def alpha(self):
        return self.title.alpha

    @alpha.setter
    def alpha(self, a):
        self.title.alpha = a
        self.sub.alpha = a
