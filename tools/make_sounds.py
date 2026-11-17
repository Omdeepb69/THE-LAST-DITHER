"""
make_sounds.py  -  Procedural sound design for The Last Dither (numpy only).

Every sound in the game is synthesised here, so it's reproducible and tweakable:

    python tools/make_sounds.py          # writes assets/sfx/*.wav  (22.05 kHz, 16-bit, mono)

The palette: dead wind and a low drone for the valley, surf timed to the 4.6 s swells,
fire for the lantern and brazier, ash/wood/stone footsteps, the Doomstring's creak and
its captured scream, the Lantern Stones' bell, the Gloomers' growl, chitter and death,
and small ember/stone/paper sounds for the hands and the inventory.
"""
import math
import os
import wave

import numpy as np

SR = 22050
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'sfx')
rng = np.random.default_rng(7)


# ── building blocks ─────────────────────────────────────────────────────────────────────────
def T(sec):
    return np.arange(int(sec * SR)) / SR


def noise(n, seed=None):
    r = np.random.default_rng(seed) if seed is not None else rng
    return r.standard_normal(n)


def spectral(x, lo=None, hi=None, order=4, tilt=0.0, peaks=None):
    """Filter in the frequency domain (circular -> perfect for seamless loops)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-3
    r = np.ones_like(f)
    if hi:
        r /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        r /= np.sqrt(1 + (lo / f) ** (2 * order))
    if tilt:
        r *= (f / 100.0) ** (-tilt)
    if peaks:
        pk = np.zeros_like(f)
        for (fc, bw, g) in peaks:
            pk += g * np.exp(-0.5 * ((f - fc) / bw) ** 2)
        r *= pk
    return np.fft.irfft(X * r, len(x))


def norm(x, peak=1.0):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def phase(freq):
    """freq: scalar or per-sample array -> running phase in cycles."""
    if np.isscalar(freq):
        return None
    return np.cumsum(freq) / SR


def sine(freq, t=None):
    if np.isscalar(freq):
        return np.sin(2 * np.pi * freq * t)
    return np.sin(2 * np.pi * phase(freq))


def saw(freq, t=None):
    ph = freq * t if np.isscalar(freq) else phase(freq)
    return 2 * (ph % 1.0) - 1


def env(n, a=0.005, d=0.2, sustain=0.0):
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-4))
    return e * (sustain + (1 - sustain) * np.exp(-np.maximum(0, t - a) / d))


def glide(f0, f1, n, curve=1.0):
    k = np.linspace(0, 1, n) ** curve
    return f0 + (f1 - f0) * k


def distort(x, k=3.0):
    return np.tanh(k * x) / np.tanh(k)


def place(buf, x, at, wrap=False):
    i = int(at * SR)
    if wrap:
        idx = (np.arange(len(x)) + i) % len(buf)
        np.add.at(buf, idx, x)
    else:
        j = min(len(buf), i + len(x))
        if j > i:
            buf[i:j] += x[: j - i]
    return buf


def fade_edges(x, ms=8):
    n = int(SR * ms / 1000)
    if n and len(x) > 2 * n:
        x[:n] *= np.linspace(0, 1, n)
        x[-n:] *= np.linspace(1, 0, n)
    return x


def crackle(sec, count, seed=0, bright=3000):
    """Random little pops: the sound of embers."""
    r = np.random.default_rng(seed)
    buf = np.zeros(int(sec * SR))
    for _ in range(count):
        ln = int(SR * r.uniform(0.002, 0.02))
        pop = spectral(r.standard_normal(ln + 64), lo=bright * r.uniform(0.6, 1.4))[:ln] * env(ln, 0.0005, r.uniform(0.002, 0.008))
        place(buf, pop * r.uniform(0.2, 1.0) ** 2, r.uniform(0, sec), wrap=True)
    return buf


def bell(f0, sec, ratios=(0.5, 1, 2.0, 2.76, 3.0, 4.07, 5.4), decay=2.5, seed=0):
    t = T(sec)
    out = np.zeros_like(t)
    r = np.random.default_rng(seed)
    for i, rt in enumerate(ratios):
        a = 1.0 / (1 + i * 0.6)
        d = decay / (1 + 0.45 * i * rt / 2)
        out += a * np.sin(2 * np.pi * f0 * rt * t + r.uniform(0, 6.28)) * np.exp(-t / d)
    strike = spectral(noise(len(t), seed), lo=1500) * env(len(t), 0.0005, 0.01)
    return out + strike * 0.3


def karplus(f0, sec, damp=0.996, seed=0):
    """Plucked string (Karplus-Strong)."""
    n = int(sec * SR)
    p = max(2, int(SR / f0))
    r = np.random.default_rng(seed)
    buf = r.uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        j = i % p
        v = buf[j]
        out[i] = v
        buf[j] = damp * 0.5 * (v + buf[(j + 1) % p])
    return out


def loopable_lfo(sec, cycles, phase0=0.0):
    t = T(sec)
    return np.sin(2 * np.pi * cycles * t / sec + phase0)


def seamless(x, ms=60):
    """Crossfade the tail into the head so a loop has no click at the seam."""
    n = int(SR * ms / 1000)
    head, tail = x[:n].copy(), x[-n:]
    k = np.linspace(0, 1, n)
    x = x[:-n].copy()
    x[:n] = head * k + tail * (1 - k)
    return x


def write(name, x, peak=0.9):
    os.makedirs(OUT, exist_ok=True)
    x = np.clip(norm(x, peak), -1, 1)
    data = (x * 32767).astype('<i2').tobytes()
    with wave.open(os.path.join(OUT, name + '.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)
    print(f'  {name:22s} {len(x) / SR:5.2f}s')


# ── ambience (all seamless loops) ─────────────────────────────────────────────────────────
def amb_wind():
    L = 20.0
    n = int(L * SR)
    body = spectral(noise(n, 1), hi=420, tilt=0.6)
    gust = 0.55 + 0.25 * loopable_lfo(L, 3) + 0.2 * loopable_lfo(L, 7, 1.3)
    whistle = spectral(noise(n, 2), peaks=[(820, 35, 1.0), (1230, 25, 0.5)])
    wl = np.maximum(0, loopable_lfo(L, 2, 0.4)) ** 3
    x = norm(body) * gust + norm(whistle) * 0.18 * wl
    write('amb_wind', x, 0.9)


def amb_drone():
    L = 24.0
    t = T(L)
    x = np.zeros_like(t)
    for f, a in ((55, 1.0), (55.25, 0.8), (82.5, 0.55), (110, 0.35), (164.75, 0.18), (41.25, 0.5)):
        f = round(f * L) / L                                # integer cycles -> clean loop
        x += a * np.sin(2 * np.pi * f * t)
    x *= 0.75 + 0.25 * loopable_lfo(L, 2)
    breath = spectral(noise(len(t), 3), lo=200, hi=900) * (0.5 + 0.5 * loopable_lfo(L, 3, 2.0))
    write('amb_drone', seamless(norm(x) + norm(breath) * 0.12), 0.8)


def amb_sea():
    P = 4.6                                                 # one swell, as on screen
    L = 2 * P
    n = int(L * SR)
    rumble = norm(spectral(noise(n, 4), hi=180)) * 0.35
    out = rumble.copy()
    for k in range(2):
        t0 = k * P
        m = int(P * SR)
        crash = norm(spectral(noise(m, 10 + k), lo=250, hi=3800)) * env(m, 0.12, 0.7)
        wash = norm(spectral(noise(m, 20 + k), lo=120, hi=1400))
        tt = np.arange(m) / SR
        wash *= np.clip((tt - 0.4) / 0.8, 0, 1) * np.exp(-np.maximum(0, tt - 1.2) / 1.4) * 0.7
        hiss = norm(spectral(noise(m, 30 + k), lo=3000)) * np.clip((tt - 1.0) / 0.5, 0, 1) * np.exp(-np.maximum(0, tt - 1.5) / 1.0) * 0.15
        place(out, crash + wash + hiss, t0, wrap=True)
    write('amb_sea', out, 0.9)


def fire_loop(name='fire_loop', L=6.0, seed=5, rumble_hi=320, pops=90):
    n = int(L * SR)
    rumble = norm(spectral(noise(n, seed), hi=rumble_hi)) * (0.6 + 0.4 * loopable_lfo(L, 5) * loopable_lfo(L, 3, 1.0))
    hiss = norm(spectral(noise(n, seed + 1), lo=2500)) * 0.06
    pops_ = norm(crackle(L, pops, seed + 2)) * 0.9
    write(name, seamless(rumble * 0.6 + hiss + pops_), 0.85)


def onibi_hum():
    L = 6.0
    t = T(L)
    n = len(t)
    breath = norm(spectral(noise(n, 8), peaks=[(480, 40, 1.0), (1450, 70, 0.6), (2600, 90, 0.25)]))
    tone = np.sin(2 * np.pi * round(220 * L) / L * t) * (0.6 + 0.4 * loopable_lfo(L, 30))
    write('onibi_hum', seamless(breath * (0.7 + 0.3 * loopable_lfo(L, 2)) + tone * 0.25), 0.7)


def gloomer_skitter():
    L = 2.0
    n = int(L * SR)
    r = np.random.default_rng(9)
    buf = np.zeros(n)
    t = 0.0
    while t < L:
        burst = r.integers(3, 9)
        for _ in range(burst):
            ln = int(SR * 0.003)
            c = spectral(r.standard_normal(ln + 64), lo=1800, hi=5200)[:ln] * env(ln, 0.0003, 0.0012)
            place(buf, c * r.uniform(0.4, 1.0), t, wrap=True)
            t += r.uniform(0.012, 0.03)
        t += r.uniform(0.08, 0.3)
    growl = norm(spectral(noise(n, 11), hi=220)) * (0.5 + 0.5 * loopable_lfo(L, 18))
    write('gloomer_skitter', norm(buf) + growl * 0.45, 0.8)


def heartbeat():
    L = 1.2
    out = np.zeros(int(L * SR))
    for at, a in ((0.0, 1.0), (0.27, 0.7)):
        m = int(0.25 * SR)
        f = glide(72, 42, m, 0.6)
        thump = sine(f) * env(m, 0.004, 0.07) + norm(spectral(noise(m, 12), hi=140)) * env(m, 0.002, 0.03) * 0.5
        place(out, thump * a, at)
    write('heartbeat', out, 0.9)


# ── one-shots ─────────────────────────────────────────────────────────────────────────────
def footsteps():
    for k in range(4):                                       # crunching ash
        m = int(0.2 * SR)
        r = np.random.default_rng(100 + k)
        body = spectral(r.standard_normal(m), lo=90, hi=1600 + 300 * k) * env(m, 0.004, 0.05)
        grains = crackle(0.2, 14, 200 + k, bright=2200) * np.exp(-np.arange(m) / SR / 0.06)
        write(f'step_ash_{k}', fade_edges(norm(body) + norm(grains) * 0.6), 0.8)
    for k in range(3):                                       # hollow pier boards
        m = int(0.28 * SR)
        f = glide(150 + 12 * k, 105, m)
        x = sine(f) * env(m, 0.002, 0.08) + 0.5 * np.sin(2 * np.pi * (320 + 20 * k) * T(0.28)) * env(m, 0.001, 0.035)
        x += norm(spectral(noise(m, 300 + k), lo=600)) * env(m, 0.0005, 0.01) * 0.4
        write(f'step_wood_{k}', fade_edges(x), 0.8)
    for k in range(3):                                       # flagstones
        m = int(0.16 * SR)
        x = norm(spectral(noise(m, 400 + k), lo=1200, hi=6000)) * env(m, 0.0003, 0.012)
        x += 0.35 * np.sin(2 * np.pi * (880 + 70 * k) * T(0.16)) * env(m, 0.0005, 0.03)
        x += norm(spectral(noise(m, 410 + k), hi=300)) * env(m, 0.002, 0.03) * 0.5
        write(f'step_stone_{k}', fade_edges(x), 0.75)


def bow_draw():
    sec = 0.9
    n = int(sec * SR)
    out = np.zeros(n)
    t, i = 0.0, 0
    while t < sec:
        rate = 22 + 55 * (t / sec) ** 1.4
        ln = int(SR * 0.004)
        fc = 650 + 500 * t / sec
        c = spectral(noise(ln + 128, 500 + i), peaks=[(fc, 90, 1.0), (fc * 2.1, 120, 0.4)])[:ln] * env(ln, 0.0003, 0.0015)
        place(out, c * (0.4 + 0.6 * t / sec), t)
        t += 1.0 / rate
        i += 1
    tension = sine(glide(170, 260, n)) * np.linspace(0, 1, n) ** 2 * 0.15
    write('bow_draw', fade_edges(norm(out) + tension), 0.7)


def bow_release():
    sec = 1.4
    n = int(sec * SR)
    out = np.zeros(n)
    tw = karplus(98, 0.9, seed=1)
    place(out, norm(tw) * 0.7 * env(len(tw), 0.0005, 0.35), 0.0)
    m = int(0.62 * SR)                                       # the captured scream
    f = np.concatenate([glide(650, 1500, int(0.07 * SR), 0.5), glide(1500, 260, m - int(0.07 * SR), 0.7)])
    f *= 1 + 0.03 * np.sin(2 * np.pi * 38 * np.arange(m) / SR)
    scream = saw(f)
    scream = spectral(scream, peaks=[(800, 120, 1.0), (1250, 160, 0.8), (2600, 260, 0.45), (3400, 300, 0.2)])
    scream = distort(norm(scream), 2.5) * env(m, 0.008, 0.22)
    place(out, scream * 0.75, 0.02)
    w = int(0.45 * SR)                                       # whoosh: bright -> dark
    nb = norm(spectral(noise(w, 601), lo=1500))
    nd = norm(spectral(noise(w, 602), lo=200, hi=900))
    k = np.linspace(0, 1, w)
    whoosh = (nb * (1 - k) + nd * k) * np.sin(np.pi * k) ** 1.5
    place(out, whoosh * 0.6, 0.0)
    b = int(0.35 * SR)                                       # the boom
    place(out, sine(glide(70, 32, b, 0.5)) * env(b, 0.003, 0.12) * 0.9, 0.0)
    write('bow_release', fade_edges(out), 0.95)


def stone_ring():
    x = bell(196, 4.6, decay=2.8, seed=2)
    x += 0.5 * bell(98, 4.6, ratios=(1, 2.0, 3.0), decay=3.5, seed=3)
    x += norm(crackle(4.6, 18, 77)) * 0.05 * np.exp(-T(4.6) / 1.5)
    write('stone_ring', fade_edges(x), 0.9)


def gloomer_wake():
    sec = 1.7
    n = int(sec * SR)
    t = T(sec)
    jitter = 1 + 0.06 * norm(spectral(noise(n, 700), hi=12))
    f1 = 62 * jitter
    g = saw(f1) + 0.6 * saw(f1 * 1.51)
    g = spectral(g, hi=650) * (0.6 + 0.4 * np.sin(2 * np.pi * 11 * t))
    g = distort(norm(g), 3.0) * np.clip(t / 0.6, 0, 1) * np.exp(-np.maximum(0, t - 1.0) / 0.4)
    hiss = norm(spectral(noise(n, 701), lo=2500)) * np.clip(t / 1.2, 0, 1) * np.exp(-np.maximum(0, t - 1.2) / 0.3) * 0.35
    write('gloomer_wake', fade_edges(g + hiss), 0.85)


def gloomer_death():
    sec = 2.3
    n = int(sec * SR)
    out = np.zeros(n)
    m = int(0.75 * SR)                                       # the shriek
    f = np.concatenate([glide(380, 1700, int(0.1 * SR), 0.5), glide(1700, 240, m - int(0.1 * SR), 0.8)])
    f *= 1 + 0.06 * np.sin(2 * np.pi * 21 * np.arange(m) / SR)
    s = saw(f) + 0.5 * saw(f * 1.007)
    s = spectral(s, peaks=[(900, 150, 1.0), (1450, 200, 0.9), (2800, 300, 0.5)])
    s = distort(norm(s), 4.0) * env(m, 0.004, 0.25)
    place(out, s * 0.8, 0.0)
    r = np.random.default_rng(800)
    for k in range(7):                                       # wet splatter
        ln = int(SR * r.uniform(0.03, 0.08))
        blob = norm(spectral(r.standard_normal(ln), hi=900)) * sine(glide(320, 110, ln)) * env(ln, 0.001, 0.025)
        place(out, blob * r.uniform(0.3, 0.7), 0.05 + r.uniform(0, 0.5))
    h = int(1.6 * SR)                                        # unravelling hiss, rising and thinning
    k = np.linspace(0, 1, h)
    hs = norm(spectral(noise(h, 801), lo=400, hi=2000)) * (1 - k) + norm(spectral(noise(h, 802), lo=3000)) * k
    hs *= np.sin(np.pi * k) ** 0.8
    place(out, hs * 0.45, 0.6)
    write('gloomer_death', fade_edges(out), 0.95)


def jumpscare():
    sec = 1.9
    n = int(sec * SR)
    t = T(sec)
    x = np.zeros(n)
    for f in (233, 247, 277, 311, 466, 494):
        x += saw(f * (1 + 0.004 * np.sin(2 * np.pi * 6 * t)), t)
    x = distort(norm(spectral(x, hi=3500)), 3.0)
    x += norm(spectral(noise(n, 900), lo=500)) * 0.8
    rise = saw(glide(800, 2200, n), None)
    x += distort(norm(spectral(rise, peaks=[(1500, 300, 1.0), (2600, 300, 0.6)])), 2) * 0.4
    write('jumpscare', fade_edges(x * env(n, 0.002, 0.6)), 1.0)


def ember_sweeps():
    for name, up in (('holster', False), ('draw', True)):
        sec = 0.7 if not up else 0.85
        n = int(sec * SR)
        k = np.linspace(0, 1, n)
        kk = k if up else 1 - k
        sweep = norm(spectral(noise(n, 1000 + up), lo=2000)) * kk + norm(spectral(noise(n, 1010 + up), lo=200, hi=800)) * (1 - kk)
        sweep *= np.sin(np.pi * k) ** 1.2
        pops = norm(crackle(sec, 26, 1020 + up)) * 0.5
        x = sweep * 0.7 + pops
        if up:                                               # the string settles: a low thrum
            m = int(0.4 * SR)
            th = sine(glide(90, 82, m)) * env(m, 0.01, 0.15) * (1 + 0.3 * np.sin(2 * np.pi * 30 * np.arange(m) / SR))
            place(x, th * 0.7, sec - 0.42)
        write(f'ember_{name}', fade_edges(x), 0.75)


def inventory():
    sec = 0.9
    n = int(sec * SR)
    t = T(sec)
    for name, up in (('inv_open', True), ('inv_close', False)):
        g = glide(1, 1.06, n) if up else glide(1.06, 0.97, n)
        chord = sine(523.25 * g) + 0.7 * sine(784 * g) + 0.3 * sine(1046.5 * g)
        e = (np.clip(t / 0.25, 0, 1) * np.exp(-np.maximum(0, t - 0.25) / 0.3)) if up else np.exp(-t / 0.25)
        air = norm(spectral(noise(n, 1100 + up), lo=1500, hi=5000)) * e * 0.25
        write(name, fade_edges(norm(chord) * e * 0.6 + air), 0.55)
    m = int(0.07 * SR)
    tick = norm(spectral(noise(m, 1200), lo=1800, hi=7000)) * env(m, 0.0003, 0.008) + 0.4 * np.sin(2 * np.pi * 1350 * T(0.07)) * env(m, 0.0005, 0.015)
    write('inv_tick', fade_edges(tick), 0.5)
    m = int(0.9 * SR)
    take = sine(glide(110, 98, m)) * env(m, 0.005, 0.3) + 0.4 * bell(784, 0.9, ratios=(1, 2.0, 3.0), decay=0.4, seed=4)[:m]
    write('inv_take', fade_edges(take), 0.6)
    m = int(0.5 * SR)
    nope = sine(glide(220, 180, m)) * env(m, 0.004, 0.12) + norm(crackle(0.5, 20, 1300)) * 0.4
    write('inv_nope', fade_edges(nope), 0.5)


def map_rustle():
    sec = 0.6
    n = int(sec * SR)
    r = np.random.default_rng(1400)
    out = np.zeros(n)
    t = 0.0
    while t < sec - 0.05:
        ln = int(SR * r.uniform(0.02, 0.07))
        b = norm(spectral(r.standard_normal(ln), lo=1800, hi=7000)) * env(ln, 0.003, r.uniform(0.01, 0.03))
        place(out, b * r.uniform(0.3, 1.0), t)
        t += r.uniform(0.015, 0.06)
    write('map_rustle', fade_edges(out), 0.55)


def lantern_creak():
    for k in range(2):
        sec = 0.35
        n = int(sec * SR)
        t = T(sec)
        f = (1250 + 180 * k) * (1 + 0.05 * np.sin(2 * np.pi * 23 * t)) * glide(1.0, 0.9, n)
        sq = sine(f) * np.sin(np.pi * np.clip(t / sec, 0, 1)) ** 2
        clink = bell(2300 + 300 * k, sec, ratios=(1, 1.37, 2.1), decay=0.08, seed=10 + k)[:n]
        write(f'lantern_creak_{k}', fade_edges(sq * 0.5 + clink * 0.3), 0.4)


def door_grind():
    sec = 4.6
    n = int(sec * SR)
    t = T(sec)
    rough = 0.6 + 0.4 * norm(spectral(noise(n, 1500), hi=8))
    rumble = norm(spectral(noise(n, 1501), hi=160)) * rough
    grit = norm(spectral(noise(n, 1502), lo=700, hi=2200)) * np.clip(norm(spectral(noise(n, 1503), hi=20)), 0, 1)
    body = (rumble + grit * 0.4) * np.clip(t / 0.3, 0, 1) * np.clip((4.1 - t) / 0.3, 0, 1)
    m = int(0.6 * SR)
    thud = sine(glide(60, 30, m, 0.5)) * env(m, 0.003, 0.2) + norm(spectral(noise(m, 1504), hi=200)) * env(m, 0.002, 0.08)
    out = place(body, thud * 1.4, 4.05)
    write('door_grind', fade_edges(out), 0.9)


def ignite(name='brazier_ignite', f0=110, sec=1.6, seed=1600, gain=1.0):
    n = int(sec * SR)
    t = T(sec)
    whoomp = sine(glide(f0, f0 * 0.36, n, 0.4)) * env(n, 0.03, 0.3)
    roar = norm(spectral(noise(n, seed), hi=900)) * np.clip(t / 0.06, 0, 1) * np.exp(-t / 0.5)
    pops = norm(crackle(sec, 40, seed + 1)) * np.exp(-t / 0.9) * 0.5
    write(name, fade_edges((whoomp + roar * 0.8 + pops) * gain), 0.85)


def chimes():
    sec = 1.8
    out = np.zeros(int(sec * SR))
    place(out, bell(659, 1.6, ratios=(1, 2.0, 3.0, 4.2), decay=0.7, seed=20), 0.0)
    place(out, bell(988, 1.5, ratios=(1, 2.0, 3.0), decay=0.6, seed=21) * 0.8, 0.12)
    write('objective', fade_edges(out), 0.45)
    sec = 2.0                                               # the phantom: a reversed breath
    n = int(sec * SR)
    k = np.linspace(0, 1, n)
    br = norm(spectral(noise(n, 22), peaks=[(450, 50, 1.0), (1300, 80, 0.7), (2500, 120, 0.3)]))
    write('whisper', fade_edges(br * k ** 2.5 * np.exp(-np.maximum(0, k - 0.9) * 30)), 0.6)


def stingers():
    sec = 5.0
    t = T(sec)
    n = len(t)
    boom = sine(glide(55, 28, n, 0.3)) * env(n, 0.005, 0.8)
    pad = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((55, 1), (55.4, 0.8), (82.5, 0.6), (110, 0.4), (164.8, 0.2)))
    pad *= np.clip(t / 2.0, 0, 1) * np.exp(-np.maximum(0, t - 3.0) / 0.8)
    write('title_sting', fade_edges(boom + norm(pad) * 0.6), 0.9)
    sec = 6.5
    t = T(sec)
    n = len(t)
    b = bell(130.8, sec, decay=3.5, seed=30)
    pad = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((65.4, 1), (98, 0.7), (130.8, 0.5), (196, 0.25)))
    pad *= np.clip(t / 2.5, 0, 1) * np.exp(-np.maximum(0, t - 4.0) / 1.0)
    wind = norm(spectral(noise(n, 31), lo=200, hi=1200)) * np.sin(np.pi * np.clip(t / sec, 0, 1))
    write('end_sting', fade_edges(norm(b) * 0.6 + norm(pad) * 0.6 + wind * 0.25), 0.9)
    m = int(0.25 * SR)                                       # an arrow burying itself in the ash
    thud = sine(glide(120, 60, m)) * env(m, 0.002, 0.05) + norm(spectral(noise(m, 32), hi=1200)) * env(m, 0.001, 0.03)
    write('arrow_thud', fade_edges(thud), 0.6)


def main():
    print('synthesising ->', os.path.normpath(OUT))
    amb_wind(); amb_drone(); amb_sea()
    fire_loop('fire_loop', 6.0, 5, 320, 90)
    fire_loop('fire_big', 6.0, 50, 220, 160)
    onibi_hum(); gloomer_skitter(); heartbeat()
    footsteps(); bow_draw(); bow_release(); stone_ring()
    gloomer_wake(); gloomer_death(); jumpscare()
    ember_sweeps(); inventory(); map_rustle(); lantern_creak()
    door_grind()
    ignite('brazier_ignite', 110, 1.6, 1600, 1.0)
    ignite('lantern_ignite', 220, 0.8, 1700, 0.6)
    chimes(); stingers()


if __name__ == '__main__':
    main()
