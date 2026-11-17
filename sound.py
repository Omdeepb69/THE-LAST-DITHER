"""
sound.py  -  Small sound engine for The Last Dither.

Panda3D AudioSounds are loaded once and pooled (no per-play file searching), one-shots can be
placed in the world (distance falloff + stereo pan from the camera), and loops fade smoothly
toward a target volume/pan every frame.  Set DITHER_MUTE=1 to silence everything (tests).
"""
import math
import os
import random

from panda3d.core import Filename

SFX_DIR = os.path.join('assets', 'sfx')


class Loop:
    def __init__(self, snd):
        self.snd = snd
        self.vol = 0.0
        self.target = 0.0
        self.pan = 0.0
        self.target_pan = 0.0

    def set(self, vol, pan=None):
        self.target = vol
        if pan is not None:
            self.target_pan = pan

    def step(self, dt, master):
        if self.snd is None:
            return
        k = min(1.0, dt * 3.0)
        self.vol += (self.target - self.vol) * k
        self.pan += (self.target_pan - self.pan) * k
        self.snd.setVolume(max(0.0, self.vol) * master)
        self.snd.setBalance(max(-1.0, min(1.0, self.pan)))


class Sound:
    def __init__(self, listener):
        """listener(): -> (position Vec3, right Vec3) of the ears (the camera)."""
        self.listener = listener
        self.mute = bool(os.environ.get('DITHER_MUTE'))
        self.master = 0.9
        self.pools = {}
        self.loops = []
        from direct.showbase.ShowBaseGlobal import base
        self.base = base

    # ── loading ────────────────────────────────────────────────────────────────────────────
    def _load(self, name):
        path = os.path.join(SFX_DIR, name + '.wav')
        if self.mute or not os.path.exists(path):
            return None
        return self.base.loader.loadSfx(Filename.fromOsSpecific(os.path.abspath(path)))

    def _next(self, name, copies=3):
        pool = self.pools.get(name)
        if pool is None:
            pool = [[self._load(name) for _ in range(copies)], 0]
            self.pools[name] = pool
        snds, i = pool
        pool[1] = (i + 1) % len(snds)
        return snds[i]

    # ── playback ───────────────────────────────────────────────────────────────────────────
    def play(self, name, vol=1.0, pitch=1.0, pan=0.0):
        snd = self._next(name)
        if snd is None:
            return None
        snd.stop()
        snd.setVolume(max(0.0, vol) * self.master)
        snd.setPlayRate(pitch)
        snd.setBalance(max(-1.0, min(1.0, pan)))
        snd.play()
        return snd

    def spatial(self, pos, radius=45.0):
        ear, right = self.listener()
        d = pos - ear
        dist = d.length()
        gain = max(0.0, 1.0 - dist / radius) ** 2
        pan = 0.0
        if dist > 0.5:
            pan = (d.x * right.x + d.z * right.z) / dist * 0.85
        return gain, pan

    def play_at(self, name, pos, vol=1.0, pitch=1.0, radius=45.0):
        gain, pan = self.spatial(pos, radius)
        if gain < 0.01:
            return None
        return self.play(name, vol * gain, pitch, pan)

    def play_var(self, prefix, count, vol=1.0, pitch_jitter=0.08):
        return self.play(f'{prefix}_{random.randrange(count)}', vol,
                         1.0 + random.uniform(-pitch_jitter, pitch_jitter))

    def loop(self, name):
        snd = self._load(name)
        if snd is not None:
            snd.setLoop(True)
            snd.setVolume(0.0)
            snd.play()
        lp = Loop(snd)
        self.loops.append(lp)
        return lp

    def step(self, dt):
        for lp in self.loops:
            lp.step(dt, self.master)
