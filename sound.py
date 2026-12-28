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


# ── music and ambience (streamed .ogg, cross-faded) ─────────────────────────────────────────
MUSIC_DIR = os.path.join('assets', 'music')


class _Track:
    def __init__(self, snd, name):
        self.snd, self.name, self.vol, self.target, self.rate = snd, name, 0.0, 1.0, 1.0


def _stream(self, name):
    if self.mute or not name:
        return None
    path = os.path.join(MUSIC_DIR, name + '.ogg')
    if not os.path.exists(path):
        return None
    s = self.base.loader.loadMusic(Filename.fromOsSpecific(os.path.abspath(path)))
    s.setLoop(True)
    s.setVolume(0.0)
    s.play()
    return s


def _music(self, name, fade=2.0):
    """Cross-fade to a track; None is silence, which is also a choice."""
    if name == self.now:
        return
    self.now = name
    for t in self.tracks:
        t.target, t.rate = 0.0, 1 / max(.05, fade)
    if name:
        s = _stream(self, name)
        t = _Track(s, name)
        t.rate = 1 / max(.05, fade)
        self.tracks.append(t)


def _ambience(self, names):
    """{name: volume} of looping beds."""
    names = names or {}
    for n, lp in self.beds.items():
        lp.set(names.get(n, 0.0))
    for n, v in names.items():
        if n not in self.beds:
            self.beds[n] = self.loop(n)
        self.beds[n].set(v)


_old_step, _old_init = Sound.step, Sound.__init__


def _step(self, dt):
    _old_step(self, dt)
    for t in list(self.tracks):
        d = dt * t.rate
        t.vol = min(t.target, t.vol + d) if t.target > t.vol else max(t.target, t.vol - d)
        if t.snd:
            t.snd.setVolume(t.vol * self.music_vol * self.duck)
        if t.vol <= 0 and t.target == 0:
            if t.snd:
                t.snd.stop()
            self.tracks.remove(t)


def _init(self, listener):
    _old_init(self, listener)
    self.tracks, self.now, self.music_vol, self.beds, self.duck = [], None, .7, {}, 1.0


Sound.__init__, Sound.step, Sound.music, Sound.ambience = _init, _step, _music, _ambience


# ── voices: one file for each line, named after who says it and what it is ──────────────────
VOICE_DIR = os.path.join('assets', 'voice')


def voice_key(who, text):
    import hashlib
    return hashlib.sha1(f'{who}|{text}'.encode()).hexdigest()[:14]


def _known(self, who, text):
    """Is there a recording?  (Keeps a list of the ones there aren't, for the tests.)"""
    if not any(c.isalnum() for c in text):
        return None
    path = os.path.join(VOICE_DIR, voice_key(who, text) + '.ogg')
    if not os.path.exists(path):
        self.unvoiced.add((who, text))
        return None
    return path


def _voice(self, who, text):
    """Speak a line.  Returns its length in seconds, or 0 if nobody recorded it."""
    self.hush()
    path = self.known(who, text)
    if not path or self.mute or self.voice_vol <= 0:
        return 0
    s = self.base.loader.loadSfx(Filename.fromOsSpecific(os.path.abspath(path)))
    s.setVolume(self.voice_vol)
    s.play()
    self.speaking, self.speak_t = s, s.length() + .15
    return s.length()


def _hush(self):
    if self.speaking:
        self.speaking.stop()
        self.speaking, self.speak_t = None, 0


_step2, _init2 = Sound.step, Sound.__init__


def _step3(self, dt):
    if self.speak_t > 0:                                  # everything else leans back while somebody talks
        self.speak_t -= dt
        if self.speak_t <= 0:
            self.speaking = None
    want = .42 if self.speaking else 1.0
    self.duck += (want - self.duck) * min(1, dt * 4)
    _step2(self, dt)


def _init3(self, listener):
    _init2(self, listener)
    self.voice_vol, self.speaking, self.speak_t, self.unvoiced = .95, None, 0, set()


Sound.known = _known
Sound.voice, Sound.hush, Sound.step, Sound.__init__ = _voice, _hush, _step3, _init3
