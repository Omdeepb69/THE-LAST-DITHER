"""make_combat_sounds.py  -  What a blow sounds like when it lands.

    python tools/make_combat_sounds.py      # writes assets/sfx/{bite,bite_heavy,finish,charged}.wav
"""
import numpy as np

from make_sounds import T, noise, spectral, write


def env(t, a, d):
    return np.minimum(1, t / a) * np.exp(-t / d)


def thump(t, f0, f1, d):
    f = f1 + (f0 - f1) * np.exp(-t / .03)
    return np.sin(2 * np.pi * np.cumsum(f) / 22050) * env(t, .002, d)


def steel(t, base, d, seed):
    r = np.random.default_rng(seed)
    return sum(np.sin(2 * np.pi * base * k * t + r.uniform(0, 6)) * np.exp(-t / (d / (1 + i * .5))) / (1 + i) for i, k in enumerate((1, 2.76, 5.4, 8.9)))


def edge(t, lo, hi, d, seed):
    return spectral(noise(len(t), seed), lo, hi) * env(t, .001, d)


if __name__ == '__main__':
    t = T(.26)
    write('bite', thump(t, 190, 70, .05) * .9 + edge(t, 1400, 6500, .022, 1) * .5 + steel(t, 830, .05, 2) * .12, .85)
    t = T(.5)
    write('bite_heavy', thump(t, 150, 42, .13) * 1.2 + edge(t, 500, 4200, .05, 3) * .5 + steel(t, 520, .10, 4) * .14, .95)
    t = T(1.1)
    tail = spectral(noise(len(t), 5), 200, 1600) * env(t, .01, .22) * .16
    write('finish', thump(t, 120, 34, .26) * 1.3 + edge(t, 700, 7000, .05, 6) * .55 + steel(t, 392, .42, 7) * .2 + tail, .95)
    t = T(.6)
    write('charged', steel(t, 1174, .22, 8) * env(t, .02, .3) + steel(t, 1760, .16, 9) * .4 * env(t, .05, .2), .6)
