"""
make_music.py  -  The score of The Last Dither, synthesised from nothing (numpy + ffmpeg).

    python tools/make_music.py [track ...]      # writes assets/music/*.ogg

Two rules hold the whole score together:
  * The lullaby.  Error diffusion hands light on in the shares 7, 3, 5 and 1.  Read as degrees of the
    scale those are C F A D: a phrase that ends at home.  Her mother sings it forwards.  Everyone who
    keeps the Order has it backwards, or upside down, or with a note crossed out.
  * The drums.  Bar = sixteen steps = one Bayer matrix.  A step sounds when the piece is louder than
    that step's threshold, so a fight that grows lights its steps in the order the dots light.
Every loop is rendered on a circle: tails that run off the end come back in at the start.
"""
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 32000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'music')
BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
N = {n: i for i, n in enumerate(('C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'A', 'Bb', 'B'))}


def m(name):
    return 12 * (int(name[-1]) + 1) + N[name[:-1]]


def hz(k):
    return 440.0 * 2 ** ((k - 69) / 12)


def filt(x, lo=None, hi=None, order=3, peaks=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-3
    r = np.ones_like(f)
    if hi:
        r /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        r /= np.sqrt(1 + (lo / f) ** (2 * order))
    if peaks:
        r *= sum(g * np.exp(-.5 * ((f - c) / w) ** 2) for c, w, g in peaks) + .02
    return np.fft.irfft(X * r, len(x))


def ar(n, a, r):
    e = np.ones(n)
    a, r = min(n // 2, int(a * SR)), min(n // 2, int(r * SR))
    if a:
        e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if r:
        e[-r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return e


# ── instruments: f(freq, seconds, rng) -> mono ──────────────────────────────────────────────
def pluck(f, d, r, damp=.4965, bright=5200):
    """Karplus-Strong a period at a time.  Koto when soft, shamisen when not."""
    n = int(max(d, 1.6) * SR)
    p = max(4, int(SR / f - .5))                       # the averaging adds half a sample ...
    b = filt(r.uniform(-1, 1, p * 4), hi=bright)[:p]
    out = np.empty(n + p)
    for i in range(0, n, p):
        out[i:i + p] = b
        b = damp * (b + np.roll(b, 1)) + (.5 - damp) * .4 * (np.roll(b, 2) + b)
    x = np.interp(np.arange(n) * ((p + .5) * f / SR), np.arange(n + p), out) * ar(n, .001, .25)   # ... and this takes up the rest
    k = np.arange(n) / SR
    return x + .35 * np.exp(-k * 120) * r.standard_normal(n) * .3


def sham(f, d, r):
    x = pluck(f, min(d, .7), r, .4935, 9000)
    n = len(x)
    k = np.arange(n) / SR
    skin = np.sin(2 * np.pi * (190 * k)) * np.exp(-k * 45) + filt(r.standard_normal(n), 900, 4000) * np.exp(-k * 90)
    return np.tanh(2.2 * (x * np.exp(-k * 3.2) + skin * .5))


def flute(f, d, r):
    """Breath first, note second."""
    n = int((d + .35) * SR)
    k = np.arange(n) / SR
    vib = 1 + .006 * np.sin(2 * np.pi * 4.6 * k) * np.clip((k - .35) * 1.6, 0, 1) - .035 * np.exp(-k * 13)
    ph = np.cumsum(f * vib) / SR
    x = np.sin(2 * np.pi * ph) + .22 * np.sin(4 * np.pi * ph) + .09 * np.sin(6 * np.pi * ph)
    br = filt(r.standard_normal(n), peaks=[(f, f * .05 + 20, 1), (f * 2, f * .1, .5), (f * 3.1, f * .4, .25)])
    br /= np.abs(br).max() + 1e-9
    return (x * .6 + br * (.28 + .7 * np.exp(-k * 9))) * ar(n, .06, .3)


def strings(f, d, r, hi=1900):
    n = int((d + .8) * SR)
    k = np.arange(n) / SR
    x = np.zeros(n)
    for c in (-.11, -.05, .02, .07, .12):
        ff = f * 2 ** (c / 12)
        x += 2 * ((ff * k + .0016 * np.sin(2 * np.pi * r.uniform(4, 5.5) * k + r.uniform(0, 6)) * ff / 40 + r.random()) % 1) - 1
    return filt(x, 60, min(hi, f * 7)) * ar(n, min(.5, d * .35), .8) * .35


def stab(f, d, r):
    return strings(f, d, r, 3400) * np.exp(-np.arange(int((d + .8) * SR)) / SR * 3.2) * 1.8


def choir(f, d, r, vowel='o'):
    F = dict(o=[(430, 90, 1), (820, 110, .55), (2500, 200, .1)], a=[(720, 110, 1), (1150, 130, .7), (2700, 260, .16)], m=[(260, 80, 1), (900, 200, .08)])[vowel]
    n = int((d + 1.0) * SR)
    k = np.arange(n) / SR
    x = np.zeros(n)
    for c in (-.13, -.04, .05, .12):
        ff = f * 2 ** (c / 12)
        ph = np.cumsum(ff * (1 + .005 * np.sin(2 * np.pi * r.uniform(4.4, 5.6) * k + r.uniform(0, 6)))) / SR
        x += 2 * ((ph + r.random()) % 1) - 1
    x = filt(x + r.standard_normal(n) * .12, peaks=F)
    return x / (np.abs(x).max() + 1e-9) * ar(n, min(.7, d * .4), .9) * .7


def hum(f, d, r):
    return choir(f, d, r, 'm')


def aah(f, d, r):
    return choir(f, d, r, 'a')


def bell(f, d, r):
    n = int(max(d, 5) * SR)
    k = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * q * k + r.uniform(0, 6)) * np.exp(-k / t) for q, a, t in ((.5, .5, 3.4), (1, 1, 2.6), (2, .6, 1.7), (2.76, .5, 1.1), (4.07, .28, .7), (5.4, .2, .45)))
    return x * ar(n, .002, 1) * .5


def glass(f, d, r):
    """A wet finger on the rim."""
    n = int((d + 1.2) * SR)
    k = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * k) + .5 * np.sin(2 * np.pi * f * 1.0035 * k) + .12 * np.sin(2 * np.pi * f * 2.997 * k)
    return x * ar(n, min(1.4, d * .5), 1.2) * (.8 + .2 * np.sin(2 * np.pi * r.uniform(.2, .6) * k)) * .4


def brass(f, d, r):
    n = int((d + .3) * SR)
    k = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f * (1 - .03 * np.exp(-k * 18))) / SR
    I = 3.4 * np.exp(-k * 1.4) + .9
    return np.tanh(1.5 * np.sin(ph + I * np.sin(ph + .3)) + .3 * np.sin(ph * .5)) * ar(n, .04, .3) * .7


def sub(f, d, r):
    n = int((d + .5) * SR)
    k = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * k) + .3 * np.sin(4 * np.pi * f * k) + .12 * np.sin(6 * np.pi * f * k + 1)) * ar(n, .5, .5) * .6


def taiko(f, d, r):
    n = int(1.5 * SR)
    k = np.arange(n) / SR
    ph = np.cumsum(f * (1 + 1.6 * np.exp(-k * 28))) / SR
    x = np.sin(2 * np.pi * ph) * np.exp(-k * 4.6) + .5 * np.sin(2 * np.pi * ph * 1.59) * np.exp(-k * 9)
    return np.tanh(1.7 * (x + filt(r.standard_normal(n), 200, 2500) * np.exp(-k * 42) * .8))


def rim(f, d, r):
    n = int(.22 * SR)
    k = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * k) + .6 * np.sin(2 * np.pi * f * 1.83 * k)) * np.exp(-k * 52) + filt(r.standard_normal(n), 1800) * np.exp(-k * 170) * .7


def tock(f, d, r):
    n = int(.16 * SR)
    k = np.arange(n) / SR
    return np.sin(2 * np.pi * f * k) * np.exp(-k * 95) + filt(r.standard_normal(n), 3000) * np.exp(-k * 420)


def shaker(f, d, r):
    n = int(.12 * SR)
    k = np.arange(n) / SR
    return filt(r.standard_normal(n), 4500) * np.exp(-k * 38) * np.minimum(1, k * 160) * .8


def gong(f, d, r):
    n = int(7 * SR)
    k = np.arange(n) / SR
    x = np.zeros(n)
    for q in (1, 1.48, 1.99, 2.43, 2.9, 3.7, 4.6, 5.9, 7.1):
        x += np.sin(2 * np.pi * f * q * k + r.uniform(0, 6)) * np.exp(-k * (.35 + .22 * q)) * np.minimum(1, k * 14 / q) / q ** .5
    return x * .4 * ar(n, .002, 1.5)


# ── the desk ────────────────────────────────────────────────────────────────────────────────
class Song:
    def __init__(self, name, bpm, beats, verb=.35, size=2.6, seed=1, damp=4200):
        self.name, self.spb = name, 60 / bpm
        self.n = int(beats * self.spb * SR)
        self.dry, self.wet = np.zeros((2, self.n)), np.zeros((2, self.n))
        self.r = np.random.default_rng(seed)
        self.verb, self.size, self.damp = verb, size, damp
        self.beats, self.cache = beats, {}

    def __call__(self, ins, at, note, dur=1.0, vel=.5, pan=0.0, wet=1.0, hum=.006):
        f = hz(m(note) if isinstance(note, str) else note)
        key = (ins.__name__, round(f, 2), round(dur, 3), self.r.integers(2))
        x = self.cache.get(key)
        if x is None:
            x = ins(f, dur * self.spb, self.r)
            self.cache[key] = x
        i = int((at * self.spb + self.r.normal(0, hum)) * SR) % self.n
        x = x[:self.n]
        k = self.n - i
        a = (pan + 1) * np.pi / 4
        for c, g in ((0, np.cos(a)), (1, np.sin(a))):
            for b, w in ((self.dry, 1.0), (self.wet, wet)):
                b[c, i:i + len(x)] += x[:k] * (vel * g * w)
                if len(x) > k:
                    b[c, :len(x) - k] += x[k:] * (vel * g * w)

    def line(self, ins, at, notes, vel=.5, pan=0.0, up=0, gate=1.0, wet=1.0):
        """notes: 'C5:1.5 F5:1.5 -:1' """
        for w in notes.split():
            n, d = w.split(':')
            if n != '-':
                self(ins, at, m(n) + up, float(d) * gate, vel * (1 + self.r.normal(0, .05)), pan, wet)
            at += float(d)
        return at

    def chord(self, ins, at, notes, dur, vel=.3, spread=.5, up=0):
        q = notes.split()
        for i, n in enumerate(q):
            self(ins, at, m(n) + up, dur, vel, -spread + 2 * spread * i / max(1, len(q) - 1))

    def grid(self, ins, bar, note, light, vel=.6, pan=0.0, step=.25, rot=0, steps=16, wet=.6):
        """One bar of the Order: a step sounds if there is enough light for it."""
        for s in range(steps):
            t = BAYER[(s + rot) % 16]
            if t < light * 16:
                self(ins, bar + s * step, note, step, vel * (1 - .5 * t / 16), pan, wet, .003)

    def done(self, gain=.9, cut=None):
        n = self.n
        k = np.arange(min(n, int(self.size * 1.6 * SR))) / SR
        out = self.dry.copy()
        for c in (0, 1):
            ir = np.zeros(n)
            h = np.random.default_rng(90 + c).standard_normal(len(k)) * np.exp(-k * 6.9 / self.size) * np.minimum(1, k * 60)
            ir[:len(k)] = filt(h, 180, self.damp, 1)
            ir /= np.sqrt((ir ** 2).sum())
            out[c] += np.fft.irfft(np.fft.rfft(self.wet[c]) * np.fft.rfft(ir), n) * self.verb
        if cut is not None:
            out *= cut
        out -= out.mean(axis=1, keepdims=True)
        rms = np.sqrt((out ** 2).mean())
        out = np.tanh(out / rms * .16 * gain * 1.1)
        os.makedirs(OUT, exist_ok=True)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.wav')
            with wave.open(p, 'wb') as w:
                w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
                w.writeframes((np.clip(out.T, -1, 1) * 32700).astype('<i2').tobytes())
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-c:a', 'libvorbis', '-q:a', '4', os.path.join(OUT, self.name + '.ogg')], check=True)
        print(f'{self.name:12} {n / SR:6.1f}s  peak {np.abs(out).max():.2f}')


# ── the tune ────────────────────────────────────────────────────────────────────────────────
M = 'C5:1.5 F5:1.5 A4:1.5 D5:4.5'                                   # seven, three, five, one
A1 = M + ' G4:1 A4:1 C5:1 A4:3 -:3'                                 # 18 beats
A2 = M + ' F5:1 E5:1 C5:1 D5:3 -:3'
B1 = 'F5:1.5 G5:1.5 A5:3 G5:1 F5:1 D5:1 C5:3 A4:1.5 C5:1.5 D5:1 F5:1 C5:1 A4:3'     # 21 -> padded to 24
REV = 'D5:4.5 A4:1.5 F5:1.5 C5:1.5'
CH = ['D3 A3 F4', 'Bb2 F3 D4', 'F3 C4 A4', 'C3 G3 E4', 'G2 D3 Bb3', 'A2 E3 C4']


def major(s):
    return s.replace('C5', 'C#5').replace('F5', 'F#5').replace('F4', 'F#4').replace('C4', 'C#4').replace('Bb', 'B').replace('C3', 'A2').replace('F3', 'F#3')


def lullaby():
    s = Song('lullaby', 76, 90, .5, 3)
    s.line(pluck, 0, A1, .55, -.1), s.line(pluck, 18, A2, .55, -.1), s.line(pluck, 36, B1, .5, .1), s.line(pluck, 60, A2, .5, -.1)
    for i, c in enumerate([0, 0, 1, 2, 5, 3, 0, 0, 1, 2, 3, 0, 2, 2, 4, 4, 1, 1, 5, 5, 0, 0, 1, 2, 3, 0, 0, 0, 0, 0]):
        for j, n in enumerate(CH[c].split()):
            s(pluck, i * 3 + j, m(n), 2, .24, .35 * (j - 1))
    s.line(hum, 60, A2, .16, 0, -12)
    s.done(.75)


def title():
    s = Song('title', 60, 96, .6, 4.5, 2)
    for b in range(0, 96, 16):
        s(sub, b, 'D2', 15, .34)
        s.chord(strings, b + 4, ('D3 A3 D4', 'D3 A3 Eb4', 'D3 Bb3 D4')[b // 16 % 3], 10, .12)
    for b in (0, 32, 64):
        s.line(pluck, b + 2, M, .5, -.2)
    s.line(flute, 14, 'A4:3 G4:1 Eb4:2 D4:6', .24, .3), s.line(flute, 46, 'D5:4 C5:1 A4:1 Bb4:2 A4:5', .24, .3), s.line(flute, 78, 'A4:2 C5:2 D5:8', .2, .3)
    for b in (12, 44, 76):
        s(bell, b, 'D4', 6, .16, .5)
    s(gong, 0, 'D2', 6, .3)
    s.done(.8)


def valley():
    s = Song('valley', 56, 128, .6, 4.5, 3)
    for b in range(0, 128, 16):
        s(sub, b, 'D2', 15, .36), s(strings, b + 3, 'D3', 11, .09, -.4), s(strings, b + 6, ('A3', 'Bb3', 'G3', 'A3')[b // 16 % 4], 9, .09, .4)
    P = ['D5:2 C5:.5 A4:3.5', 'A4:1 Bb4:1 A4:.5 G4:1.5 Eb4:1 D4:4', 'D4:.5 Eb4:.5 G4:1 A4:4', 'G4:1.5 A4:.5 C5:2 D5:4 C5:1 A4:3', 'Eb5:1 D5:3 C5:1 A4:3', 'A4:2 G4:.5 Eb4:.5 D4:6']
    for b, k in ((4, 0), (20, 1), (40, 2), (52, 3), (76, 4), (92, 1), (108, 5)):
        s.line(flute, b, P[k], .3, .2)
    r = s.r
    for b in range(0, 128, 2):
        if r.random() < .42:
            s(pluck, b + r.choice([0, .5, 1]), r.choice([m(x) for x in ('D3', 'A3', 'D4', 'Eb4', 'G4', 'A4', 'C5')]), 3, r.uniform(.14, .3), r.uniform(-.7, .7))
    s.line(pluck, 66, M, .34, -.3)
    for b in (0, 47, 94):
        s(bell, b, 'D4', 6, .11, .6), s(taiko, b + 8, 26, 1, .22, 0, 1.6)
    s.done(.8)


def halftone():
    """Two halves that never sound together."""
    s = Song('halftone', 74, 128, .42, 2.8, 4)
    L = [['D3', 'A3', 'D4', 'F4'], ['Bb2', 'F3', 'D4', 'F4'], ['G2', 'D3', 'Bb3', 'D4'], ['A2', 'E3', 'C4', 'E4']]
    R = [['A4', 'D5', 'E5', 'F5'], ['F4', 'Bb4', 'D5', 'F5'], ['G4', 'Bb4', 'D5', 'G5'], ['E4', 'A4', 'C5', 'E5']]
    for bar in range(32):
        k, b = bar // 2 % 4, bar * 4
        lit = .30 + .3 * (bar % 16) / 16
        for q in range(16):
            t = BAYER[q]
            if t < lit * 16:
                w = (q ^ (q >> 2)) & 1
                s(pluck, b + q * .25, (R if w else L)[k][(q * 3 + bar) % 4], .8, .34 - .012 * t, .75 if w else -.75)
        if bar % 2 == 0:
            s(sub, b, m(L[k][0]) - 0, 7, .22)
        s.grid(rim, b, 84, .12, .12, .2)
    for b, w in ((32, 'A4:3 F4:1 G4:2 E4:2 D4:6'), (64, 'D5:3 C5:1 A4:2 G4:2 A4:6'), (96, 'F4:2 E4:2 D4:4 C4:2 D4:6')):
        s.line(choir, b, w, .16, 0)
    s.line(bell, 48, 'D5:8 A4:8', .12, .4), s.line(bell, 112, 'F5:8 D5:8', .12, -.4)
    s.done(.8)


def drafting():
    """Five beats, and somebody typing."""
    s = Song('drafting', 92, 160, .3, 1.8, 5)
    C = [('D3', 'F4 A4 C5'), ('D3', 'F4 A4 C5'), ('Bb2', 'F4 A4 D5'), ('Bb2', 'F4 A4 D5'), ('G2', 'F4 Bb4 D5'), ('A2', 'E4 G4 C#5'), ('D3', 'F4 A4 C5'), ('A2', 'E4 G4 C#5')]
    for bar in range(32):
        b = bar * 5
        bass, up = C[bar % 8]
        for q in (0, 3):
            s(pluck, b + q, bass, 2, .42, -.2)
        for i, q in enumerate((1, 2, 4)):
            s(pluck, b + q, up.split()[i], .7, .22, .3)
        for q in range(20):
            if s.r.random() < (.2 if bar % 8 < 6 else .5):
                s(tock, b + q * .25, 100 + int(s.r.integers(4)), .1, .09, .6)
        if bar % 8 == 7:
            s(bell, b + 4, 'A6', 2, .07, .7)
    s.line(flute, 40, 'D5:4.5 A4:1.5 F5:1.5 C5:2.5 A4:5 -:5', .22, .1), s.line(flute, 60, 'D5:4.5 A4:1.5 F5:1.5 C#5:7.5', .22, .1)
    s.line(strings, 80, 'D4:10 F4:10 G4:10 A4:10', .13, 0), s.line(strings, 120, 'A4:10 Bb4:10 G4:10 E4:10', .13, 0)
    s.line(sham, 120, 'D5:4.5 A4:1.5 F5:1.5 C5:2.5 -:10 D5:4.5 A4:1.5 F5:1.5 C5:2.5', .14, .4)
    s.done(.75)


def overlit():
    """No bass anywhere.  There is nothing underneath."""
    s = Song('overlit', 50, 96, .8, 6, 6, 9000)
    for b, n in ((0, 'D6'), (10, 'A5'), (22, 'Eb6'), (34, 'D6'), (46, 'G5'), (56, 'A5'), (66, 'Eb6'), (78, 'D6'), (86, 'C6')):
        s(glass, b, n, 14, .2, s.r.uniform(-.7, .7))
        s(glass, b + 3, m(n) + 1 if n == 'D6' else m(n) + 7, 7, .05, s.r.uniform(-.7, .7))
    s.line(bell, 8, 'F6:1.5 C6:1.5 A6:1.5 D6:5', .1, .2), s.line(bell, 56, 'D6:1.5 A6:1.5 C6:1.5 F6:5', .1, -.2)
    for b in (4, 28, 41, 72, 90):
        s(pluck, b, s.r.choice(['D5', 'A5', 'Eb5']), 3, .22, s.r.uniform(-.6, .6))
    s.line(aah, 36, 'D5:6 Eb5:4 D5:6', .08, 0)
    s.done(.6)


def under():
    s = Song('under', 52, 108, .85, 6.5, 7, 2600)
    for b in range(0, 108, 18):
        s(sub, b, ('D2', 'D2', 'Bb1', 'G1', 'A1', 'D2')[b // 18], 17, .42)
    s.line(hum, 6, A1, .3, -.15, -12), s.line(hum, 54, A2, .3, .15, -12)
    s.line(hum, 57, M, .12, .6, -5)
    for _ in range(26):
        s(bell, s.r.uniform(0, 108), int(s.r.choice([86, 89, 93, 96, 98])), 1, s.r.uniform(.01, .045), s.r.uniform(-.9, .9), 2.4)
    for b in (0, 36, 72):
        s(gong, b, 'D2', 6, .16)
    s.line(strings, 84, 'D3:8 C3:4 D3:10', .12, 0)
    s.done(.75)


def count():
    """Sixty to the minute, and it is always the same one."""
    s = Song('count', 60, 112, .35, 2.4, 8)
    for b in range(112):
        s(tock, b, 91 if b % 2 else 86, .1, .3, -.3 if b % 2 else .3, 1, 0)
    O = ['D4', 'A4', 'F4', 'D5', 'A4', 'E4', 'C5']
    for i in range(int(112 / .5)):
        a = .1 + .1 * abs(((i * .5) % 56) / 28 - 1)
        s(pluck, i * .5, m(O[i % 7]) + (12 if (i // 7) % 8 == 7 else 0) - (2 if (i // 56) % 2 else 0), .5, a, .5 * np.sin(i * .7), 1, .001)
    for b in range(0, 112, 14):
        s(brass, b, ('D2', 'C2', 'Bb1', 'A1')[b // 14 % 4], 5, .15, 0)
        s(gong, b, ('D3', 'C3', 'Bb2', 'A2')[b // 14 % 4], 5, .13, 0)
    s.line(strings, 28, 'D4:4.5 A3:1.5 F4:1.5 C4:6.5 D4:4.5 A3:1.5 F4:1.5 Bb3:6.5', .16, 0), s.line(strings, 84, 'F4:7 E4:7 D4:7 C#4:7', .16, 0)
    s.done(.75)


def pier():
    s = Song('pier', 58, 96, .6, 4, 9)
    for b, c in zip(range(0, 96, 12), (0, 1, 4, 5, 0, 2, 1, 5)):
        s.chord(strings, b, CH[c], 11, .11)
        s(sub, b, m(CH[c].split()[0]) - 12, 11, .2)
    s.line(pluck, 6, M + ' G4:1 A4:1 C5:1 A4:4', .44, -.1), s.line(pluck, 42, 'D5:4.5 A4:1.5 F5:1.5 C5:5', .4, .1), s.line(pluck, 66, M, .4, 0)
    s.line(flute, 24, 'D5:3 C5:1.5 A4:1.5 G4:6', .2, .3), s.line(flute, 82, 'A4:3 G4:1.5 F4:1.5 E4:6', .2, .3)
    s.done(.7)


def drums(s, bar, light, low=38, snap=.0, vel=.75):
    s.grid(taiko, bar, low - 12, light * .42, vel, 0)
    s.grid(taiko, bar, low - 5, max(0, light - .45), vel * .6, .3, rot=5)
    s.grid(rim, bar, 86, light * .62 + snap, vel * .28, -.35, rot=2)
    s.grid(shaker, bar, 60, light, vel * .14, .4, rot=3)


def boss_door():
    s = Song('boss_door', 100, 128, .32, 2.2, 10)
    riff = ['D2:1 D2:.5 Eb2:.5 D2:1 A1:1', 'D2:1 D2:.5 F2:.5 Eb2:1 D2:1', 'Bb1:1 Bb1:.5 C2:.5 D2:1 F2:1', 'A1:1 A1:.5 Bb1:.5 A1:1 G1:1']
    for bar in range(32):
        b, w = bar * 4, bar // 8
        drums(s, b, (.45, .65, .5, .9)[w])
        s.line(brass, b, riff[bar % 4], .34, 0, 0, .8, .7)
        if w in (1, 3):
            s.chord(stab, b, ('D4 A4 D5', 'D4 Bb4 D5', 'F4 Bb4 D5', 'E4 A4 C#5')[bar % 4], .8, .3)
            s.chord(stab, b + 2.5, ('D4 A4 Eb5', 'F4 Bb4 D5', 'D4 F4 Bb4', 'E4 G4 C#5')[bar % 4], .6, .24)
    s.line(choir, 64, 'D4:8 Eb4:8 F4:8 E4:8', .3, 0), s.line(choir, 96, 'A4:6 Bb4:2 A4:8 F4:4 G4:4 E4:8', .32, 0)
    s.line(sham, 64, ' '.join(['D4:.5 Eb4:.5 A4:.5 D5:.5 A4:.5 Eb4:.5 G4:.5 A4:.5'] * 8), .2, .4)
    s.done(1.0)


def boss_even():
    s = Song('boss_even', 126, 160, .3, 2, 11)
    for bar in range(40):
        b, w = bar * 4, bar // 8
        drums(s, b, (.4, .6, .75, .5, .95)[w], 40)
        root = ('D', 'D', 'Bb', 'A')[bar // 2 % 4]
        for q in range(16):
            side = (q ^ (q >> 2)) & 1
            n = {'D': ('D3 F3 A3 D4', 'A4 D5 F5 E5'), 'Bb': ('Bb2 D3 F3 Bb3', 'F4 Bb4 D5 F5'), 'A': ('A2 C#3 E3 A3', 'E4 A4 C#5 E5')}[root][side].split()
            if BAYER[q] < (6 + 2 * w):
                s(sham if side else pluck, b + q * .25, n[(q + bar) % 4], .25, .26 if side else .42, .8 if side else -.8, .6, .002)
        s(brass, b, root + ('2' if root == 'D' else '1'), 2.5, .24)
    s.line(aah, 64, 'D5:8 C5:4 Bb4:4 A4:16', .26, -.4), s.line(choir, 96, 'D4:8 Eb4:4 F4:4 E4:16', .26, .4)
    s.line(aah, 128, 'F5:6 E5:2 D5:8 Bb4:8 A4:8', .24, -.3), s.line(choir, 128, 'A3:6 Bb3:2 D4:8 F4:8 E4:8', .26, .3)
    s.done(1.0)


def boss_three():
    """She counts in three.  So does the whole band."""
    s = Song('boss_three', 152, 192, .24, 1.5, 12)
    lick = ['D4:.5 D4:.5 A4:.5 G4:.5 F4:.5 G4:.5', 'A4:1 D5:.5 C5:.5 A4:.5 G4:.5', 'F4:.5 F4:.5 C5:.5 Bb4:.5 A4:.5 F4:.5', 'E4:1 G4:.5 F4:.5 E4:.5 C#4:.5']
    top = ['D5:1.5 F5:1.5 E5:.5 D5:.5 C5:.5 A4:1.5', 'A4:.5 C5:.5 D5:1 -:.5 F5:.5 G5:1.5 F5:1.5', 'A5:1 G5:.5 F5:.5 D5:1 C5:1 D5:2']
    for bar in range(64):
        b, w = bar * 3, bar // 16
        s.line(sham, b, lick[bar % 4], .5, -.15, 0 if w % 2 == 0 else 0, .9, .5)
        s(taiko, b, 26, 1, .6)
        if w:
            s(taiko, b + 1.5, 33, 1, .4, .2), s(rim, b + 2, 86, .2, .24, -.4), s(rim, b + 2.5, 88, .2, .2, .4)
        if w == 3:
            for q in range(6):
                s(shaker, b + q * .5, 60, .1, .14, .5)
        s(pluck, b, ('D2', 'D2', 'Bb1', 'A1')[bar % 4], 2, .5, 0)
    for k, b in enumerate((48, 60, 72, 84, 144, 156, 168, 180)):
        s.line(flute, b, top[k % 3], .34, .3)
    s.line(strings, 96, 'D4:12 F4:12 G4:12 A4:12', .22, 0), s.line(strings, 144, 'A4:12 Bb4:12 G4:12 E4:12', .22, 0)
    s.done(1.0)


def boss_redact():
    """Finished, then struck out."""
    s = Song('boss_redact', 112, 128, .3, 2, 13)
    for bar in range(32):
        b, w = bar * 4, bar // 8
        drums(s, b, (.5, .7, .55, .9)[w], 37, .1)
        for q in range(8):
            s(stab, b + q * .5, ('D3', 'D3', 'Eb3', 'D3', 'G#3', 'D3', 'Eb3', 'C#3')[q], .4, .34, .25 * (-1) ** q)
        s(brass, b, ('D2', 'D2', 'Eb2', 'G#1')[bar % 4], 3.4, .26)
        for q in range(16):
            if s.r.random() < .3:
                s(tock, b + q * .25, 98, .1, .2, .6)
    s.line(choir, 32, 'D5:4.5 A4:1.5 F5:1.5 -:8.5 D5:4.5 A4:1.5 -:10', .32, 0), s.line(choir, 96, 'D5:4.5 A4:1.5 F5:1.5 -:8.5 D5:4.5 -:1.5 F5:1.5 -:8.5', .34, 0)
    cut = np.ones(s.n)
    g = int(80)
    for bar in range(2, 32):
        for q in range(16):
            if s.r.random() < .055 + .05 * (bar // 8 == 3):
                a, e = int((bar * 4 + q * .25) * s.spb * SR), int((bar * 4 + q * .25 + s.r.choice([.25, .5])) * s.spb * SR)
                cut[a:e] = 0
    cut = np.convolve(cut, np.ones(g) / g, 'same')
    s.done(1.0, cut)


def boss_shadow():
    s = Song('boss_shadow', 72, 96, .7, 5, 14, 7000)
    for bar in range(24):
        b, w = bar * 4, bar // 6
        s(taiko, b, 21, 1, .95, 0, 1.4), s(taiko, b + 2.75, 24, 1, .5, .1, 1.4)
        if w:
            s(taiko, b + 3.25, 28, 1, .45, -.2)
            s.grid(rim, b, 80, .2 + .12 * w, .22, .4)
        if w > 1:
            s.grid(taiko, b, 33, .3, .3, -.3, rot=5)
        s(glass, b, ('D6', 'Eb6', 'C6', 'D6')[bar % 4], 4, .12, .5), s(glass, b, ('A5', 'A5', 'G5', 'G#5')[bar % 4], 4, .12, -.5)
        s(brass, b, ('D2', 'D2', 'Bb1', 'G#1')[bar % 4], 2.2, .3)
    s.line(aah, 24, 'D5:3 A5:1 C5:1 F5:7 D5:3 A5:1 C5:1 G#5:7', .22, 0), s.line(aah, 48, 'A4:4 Bb4:4 C5:4 C#5:4 D5:8', .26, 0), s.line(strings, 72, 'D4:4 Eb4:4 F4:4 G4:4 G#4:4 A4:4', .3, 0)
    s.done(1.0)


def boss_apogee():
    """Seven, over and over, looking for the fifth."""
    s = Song('boss_apogee', 138, 168, .32, 2, 15)
    O = ['D4', 'A4', 'F4', 'D5', 'A4', 'E4', 'C5']
    for bar in range(48):
        b, w = bar * 3.5, bar // 12
        for q in range(7):
            s(tock, b + q * .5, 91 if q else 98, .1, .32 if q == 0 else .16, .4 * (-1) ** q, 1, .001)
            s(pluck, b + q * .5, m(O[q]) - (0, 0, 4, 5)[bar % 4], .5, .36, .3 * (-1) ** q, .6, .001)
            if w > 1:
                s(sham, b + q * .5 + .25, m(O[(q * 3 + bar) % 7]) + 12, .25, .14, -.5)
        s(taiko, b, 26, 1, .75), s(taiko, b + 2, 26, 1, .5)
        if w:
            s(taiko, b + 1, 33, 1, .4, .3), s(rim, b + 2.5, 86, .1, .3, -.3), s(rim, b + 3, 88, .1, .24, .3)
        if w != 2:
            s(brass, b, ('D2', 'D2', 'Bb1', 'A1')[bar % 4], 2.6, .3)
        if bar % 4 == 0:
            s(bell, b, 'D5', 4, .2, 0)
    s.line(aah, 42, 'D5:14 C5:14 Bb4:7 A4:7', .24, 0), s.line(strings, 84, 'D4:7 F4:7 G4:7 A4:7 Bb4:7 C5:7', .28, 0), s.line(aah, 126, 'F5:14 E5:14 D5:7 C#5:7', .28, 0)
    s.done(1.0)


def boss_namue():
    """The same tune.  She has been singing it into the water."""
    s = Song('boss_namue', 112, 180, .6, 4.5, 16, 3600)
    prog = [0, 0, 1, 2, 5, 3]
    for bar in range(60):
        b, w = bar * 3, bar // 12
        c = CH[prog[bar % 6]].split()
        s(taiko, b, 24, 1, (.35, .55, .3, .65, .4)[w], 0, 1)
        if w in (1, 3):
            s(taiko, b + 2, 31, 1, .35, .2), s(rim, b + 1, 80, .1, .14, -.4)
            for q in range(6):
                s(stab, b + q * .5, m(c[(0, 1, 2, 1, 2, 1)[q]]), .4, .24, .3 * (-1) ** q)
        else:
            for q in range(3):
                s(pluck, b + q, c[q], 1.5, .32, .3 * (q - 1))
        s(sub, b, m(c[0]) - 12, 2.8, .2)
    s.line(hum, 0, A1, .42, 0), s.line(aah, 18, A2, .34, 0)
    s.line(aah, 36, A1, .42, -.1), s.line(aah, 54, A2, .42, .1), s.line(strings, 36, A1, .24, .3, -12), s.line(strings, 54, A2, .24, .3, -12)
    s.line(hum, 72, B1, .45, 0), s.line(pluck, 72, B1, .3, .2)
    s.line(aah, 108, A1, .42, 0), s.line(aah, 126, A2, .42, 0), s.line(aah, 108, A1, .2, -.5, 12), s.line(brass, 108, REV, .2, .4, -24)
    s.line(hum, 144, A2, .42, 0), s.line(hum, 162, A2, .3, 0, -12)
    s.done(.95)


def boss_carto():
    """He has it backwards.  By the end he has nearly remembered."""
    s = Song('boss_carto', 116, 192, .34, 2.6, 17)
    roots = [('D2', 'D3 A3 D4 F4'), ('Bb1', 'Bb2 F3 Bb3 D4'), ('G1', 'G2 D3 G3 Bb3'), ('A1', 'A2 E3 A3 C#4')]
    for bar in range(48):
        b, w = bar * 4, bar // 8
        lo, ar_ = roots[bar // 2 % 4]
        light = (.3, .5, .7, .35, .8, 1.0)[w]
        drums(s, b, light, 38)
        q4 = ar_.split()
        for q in range(16):
            if BAYER[q] < light * 16:
                s(stab, b + q * .25, q4[(q * 5 + bar) % 4], .22, .27, .4 * (-1) ** q, .5, .002)
        s(brass, b, lo, 3, .24)
    s.line(strings, 32, REV.replace(':4.5', ':5.5') + ' D5:4 Bb4:2 A4:4 -:6 D5:4 C#5:2', .3, 0)
    s.line(aah, 64, 'D5:4 A4:4 F5:4 C5:4 D5:4 Bb4:4 G4:4 A4:4', .3, 0)
    s.line(pluck, 96, 'D5:4 A4:4 F5:4 C5:4', .5, 0), s.line(pluck, 112, 'C5:4 F5:4 A4:4 C#5:4', .5, 0)
    s.line(aah, 128, 'D5:4 A4:4 F5:4 C5:4 Bb4:4 D5:4 G5:4 E5:4', .32, 0), s.line(strings, 128, 'D4:8 F4:8 G4:8 A4:8', .22, 0)
    s.line(aah, 160, 'C5:4 F5:4 A4:4 D5:4 C5:4 F5:4 A5:4 C#5:4', .4, 0), s.line(strings, 160, 'C5:4 F5:4 A4:4 D5:4 C5:4 F5:4 A5:4 C#5:4', .24, .2, -12)
    s.done(1.0)


def dawn():
    s = Song('dawn', 70, 144, .55, 4, 18, 7000)
    G = ['D3 A3 F#4', 'G2 D3 B3', 'D3 A3 F#4', 'A2 E3 C#4', 'B2 F#3 D4', 'G2 D3 B3']
    for i in range(48):
        b, w = i * 3, i // 12
        c = G[(0, 0, 1, 2, 3, 0, 4, 4, 5, 2, 3, 0)[i % 12]].split()
        for q in range(3):
            s(pluck, b + q, c[q], 2, .24 + .03 * w, .35 * (q - 1))
        if w:
            s.chord(strings, b, ' '.join(c), 3, .05 + .035 * w)
            s(sub, b, m(c[0]) - 12, 2.9, .1 + .04 * w)
        if w > 1:
            s(taiko, b, 26, 1, .16 * (w - 1), 0, 1.6)
            s(glass, b, m(c[2]) + 24, 3, .05, .4)
    for k, b in enumerate((0, 36, 72, 108)):
        for j, t in ((0, A1), (18, A2)):
            t = major(t)
            s.line(pluck, b + j, t, .42, -.1)
            if k > 0:
                s.line(hum if k == 1 else aah, b + j, t, .14 + .05 * k, .1)
            if k > 1:
                s.line(strings, b + j, t, .16, .25), s.line(flute, b + j, t, .14, -.4, 12)
    s.done(.85)


TRACKS = [lullaby, title, valley, halftone, drafting, overlit, under, count, pier, boss_door, boss_even, boss_three, boss_redact, boss_shadow, boss_apogee, boss_namue, boss_carto, dawn]

if __name__ == '__main__':
    want = sys.argv[1:]
    for f in TRACKS:
        if not want or f.__name__ in want:
            f()
