"""
arms.py  -  What the Dither holds: equip / holster animations and the hand inventory.

  Q    lower / raise what you hold (the bow burns away into embers and re-forms; the hand stays)
  TAB  open your hand: the camera leans in a little and your belongings rise out of the palm
       sigil and orbit above it on a ring that turns in depth.  A/D (or arrows / wheel) turn the ring,
       E takes the front item in hand, TAB closes.

Items
  Doomstring      the bow
  Hand Lantern    pushes the fog back - but sleeping Gloomers notice you from further away
  Torn Map        the Cartographer's map; your position is drawn on it live
  Keeper's Ember  (after the brazier) - a key item, too hot to hold
"""
import math
import random

from PIL import Image
from ursina import (Entity, Shader, Vec2, Vec3, Texture, camera, color, destroy, held_keys,
                    load_texture, mouse, scene, time, window)

from pixel_ui import PixelText, PixelImage, build_hint, build_vignette, build_tab, ui_scale

# ── shader: sprites burn away pixel-block by pixel-block, with an ember rim ──────────────
DISSOLVE = Shader(name='dither_dissolve', language=Shader.GLSL, vertex='''#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
}
''', fragment='''#version 140
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform float dissolve;
uniform float glow;
uniform vec2 tex_px;
uniform vec3 edge_hot;
uniform vec3 edge_cold;
in vec2 uv;
out vec4 fragColor;
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
    vec4 c = texture(p3d_Texture0, uv);
    if (c.a < 0.5) discard;
    c.rgb *= min(p3d_ColorScale.rgb, vec3(1.0));     // old 0-255 style colours must not blow out to white
    vec2 cell = floor(uv * tex_px / 2.0);
    float n = hash(cell) * 0.65 + uv.y * 0.35;          // tops go first, like ash lifting off
    float t = dissolve * 1.3 - 0.15;
    if (n < t) discard;
    float e = (n - t) / 0.07;
    if (e < 1.0) c.rgb = mix(edge_hot, edge_cold, e);
    c.rgb = mix(c.rgb, c.rgb * vec3(1.3, 0.85, 0.6) + vec3(0.1, 0.03, 0.0), glow);
    c.a = 1.0;
    fragColor = c;
}
''', default_input={'dissolve': 0.0, 'glow': 0.0, 'tex_px': Vec2(144, 144),
                   'edge_hot': Vec3(1.0, 0.86, 0.52), 'edge_cold': Vec3(0.92, 0.36, 0.1)})


def ease_out_back(t, s=1.70158):
    t = max(0.0, min(1.0, t)) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease_in_back(t, s=1.70158):
    t = max(0.0, min(1.0, t))
    return t * t * ((s + 1) * t - s)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = max(0.0, min(1.0, t))
    return t * t * t


def clamp01(t):
    return max(0.0, min(1.0, t))


def raw_frames(textures):
    return [t._texture for t in textures]


SFX = None          # set by main.py once the sound engine exists


def _sfx(name, **kw):
    if SFX is not None:
        SFX.play(name, **kw)


class EmberMote(Entity):
    """A spark that lifts off a burning-away sprite."""

    def __init__(self, pos, **kwargs):
        super().__init__(parent=camera, model='quad', position=pos, unlit=True,
                         scale=random.uniform(0.008, 0.018),
                         color=color.rgb32(255, random.randint(150, 220), 90), **kwargs)
        self.setBin('fixed', 70)
        self.setDepthTest(False)
        self.setDepthWrite(False)
        self.vel = Vec3(random.uniform(-0.25, 0.25), random.uniform(0.15, 0.55), 0)
        self.life = self.max_life = random.uniform(0.35, 0.8)

    def update(self):
        dt = time.dt
        self.life -= dt
        if self.life <= 0:
            destroy(self)
            return
        self.position += self.vel * dt
        self.vel.x += random.uniform(-1, 1) * dt
        k = self.life / self.max_life
        if k < 0.4:
            self.color = color.rgb32(150, 40, 12)


def ember_burst(centre, n=12, spread=(0.35, 0.3)):
    for _ in range(n):
        EmberMote(centre + Vec3(random.uniform(-spread[0], spread[0]), random.uniform(-spread[1], spread[1]), 0))


class Item:
    def __init__(self, key, name, desc, icon_paths, equippable=True):
        self.key, self.name, self.desc = key, name, desc
        self.icon_paths = icon_paths
        self.icon = None
        self.equippable = equippable


class Arms(Entity):
    def __init__(self, doomstring, hand, player, paint_map, controls):
        super().__init__()
        self.bow, self.hand, self.player = doomstring, hand, player
        self.paint_map = paint_map
        self.controls = controls                 # the controller class (controls_locked / look_locked)
        self.notice_mult = 1.0                   # Gloomer wake distance multiplier
        self.fog_target = 0.05
        self.inventory_open = False
        self.input_enabled = True

        # rigs: parents we animate, so the bow/hand keep their own sway logic underneath
        self.bow_rig = Entity(parent=camera)
        self.hand_rig = Entity(parent=camera)
        self.bow.parent = self.bow_rig
        self.hand.parent = self.hand_rig
        for e in (self.bow, self.hand):
            e.shader = DISSOLVE
            e.set_shader_input('edge_hot', Vec3(1.0, 0.86, 0.52))
            e.set_shader_input('edge_cold', Vec3(0.92, 0.36, 0.1))
            e.set_shader_input('dissolve', 0.0)
            e.set_shader_input('glow', 0.0)
            e.set_shader_input('tex_px', Vec2(144, 144))

        # held lantern
        # no hand holds it: the sigil in the left palm keeps it aloft, like it does the bow
        self.lantern_rig = Entity(parent=camera, enabled=False)
        self.lan_home = Vec3(0.22, 0.15, 0.78)
        self.lan_pivot = Entity(parent=self.lantern_rig, position=self.lan_home)
        self.lantern = Entity(parent=self.lan_pivot, model='quad', unlit=True, scale=0.6, origin=(0, 0.42))
        self._prep(self.lantern)
        self.lantern_frames = raw_frames(_frames('assets/items/hanging_lantern'))
        self.lantern.texture = _frames('assets/items/hanging_lantern')[0]
        self.lan_ang = self.lan_vel = 0.0
        self.lan_fang = self.lan_fvel = 0.0
        self.lan_off = Vec2(0, 0)
        self.lan_offv = Vec2(0, 0)
        self.lan_thread = [self._dot(54) for _ in range(14)]
        self.lan_t, self.lan_i = 0.0, 0

        # held map
        self.map_rig = Entity(parent=camera, enabled=False)
        # carried low so you can see where you're going; hold Right Mouse to raise it and read
        self.map = Entity(parent=self.map_rig, model='quad', unlit=True, scale=0.62,
                          position=(0, -0.47, 0.9), rotation_x=32)
        self.map_read = 0.0
        self.map_hint = PixelImage(build_hint([('RMB', 'read the map')]), x=window.aspect_ratio / 2 - 0.17, y=-0.46, z=-1, enabled=False)
        self._prep(self.map)
        self.map_base = Image.open('assets/items/held_map.png').convert('RGBA')
        self.map_t = 0.0
        self._refresh_map()

        self.items = [
            Item('doomstring', 'Doomstring', 'A bow strung with a captured scream.',
                 _folder_pngs('assets/doomstring/rest')),
            Item('lantern', 'Hand Lantern', 'It pushes the fog back. Sleeping things notice.',
                 ['assets/items/icon_lantern.png']),
            Item('map', 'Torn Map', 'The Cartographer\'s hand. It ends at the water.',
                 ['assets/items/icon_map.png']),
        ]
        self.current = 'doomstring'
        self.state = 'drawn'                     # drawn / holstered / holstering / drawing
        self.anim = None

        # inventory pieces (built once, hidden)
        self.ring = []
        self.sel = 0.0
        self.sel_target = 0
        self.sel_vel = 0.0
        self.inv_p = 0.0
        self.inv_dir = 0
        self.inv_t = 0.0
        self.pending = None
        self.shake = 0.0
        self.scrim = Entity(parent=camera.ui, model='quad', color=color.rgba32(0, 0, 0, 150),
                            scale=(4, 2), z=0.6, enabled=False)
        self.vignette = PixelImage(build_vignette(320, 180, 0.9), px_scale=window.size[1] / 180,
                                   z=0.5, enabled=False)
        self.medal_tex = load_texture('assets/items/medallion.png')
        self.desc_panel = PixelImage(z=0.05, enabled=False)
        # a thread of embers rising from the palm sigil to what you are choosing
        self.thread = [self._dot(61) for _ in range(18)]
        self.plaque = PixelImage(z=-1, enabled=False)
        self.vignette.scale_x = max(self.vignette.scale_x, window.aspect_ratio + 0.05)
        self.inv_desc = PixelText('', style='bone', y=0.35, z=-1, enabled=False)
        self.inv_hint = PixelImage(build_hint([('A', 'turn'), ('D', 'turn'), ('E', 'take in hand'), ('TAB', 'close')]),
                                   y=-0.44, z=-1, enabled=False)
        self.shown_sel = None
        self.desc_reveal = 0.0

    # ── helpers ───────────────────────────────────────────────────────────────────────────
    def _dot(self, bin_order):
        d = Entity(parent=camera, model='quad', unlit=True, enabled=False, scale=0.01,
                   color=color.rgb32(214, 92, 34))
        d.setBin('fixed', bin_order)
        d.setDepthTest(False)
        d.setDepthWrite(False)
        return d

    def _prep(self, e, bin_order=55):
        e.shader = DISSOLVE
        e.set_shader_input('edge_hot', Vec3(1.0, 0.86, 0.52))
        e.set_shader_input('edge_cold', Vec3(0.92, 0.36, 0.1))
        e.set_shader_input('dissolve', 0.0)
        e.set_shader_input('glow', 0.0)
        e.set_shader_input('tex_px', Vec2(144, 144))
        e.setBin('fixed', bin_order)
        e.setDepthTest(False)
        e.setDepthWrite(False)

    def item(self, key):
        for it in self.items:
            if it.key == key:
                return it

    def add_item(self, key):
        if key == 'ember' and not self.item('ember'):
            self.items.append(Item('ember', "Keeper's Ember",
                                   'The first flame, still warm. Something in the sea wants it back.',
                                   _folder_pngs('assets/items/ember'), equippable=False))

    def rig(self, key):
        return {'doomstring': self.bow_rig, 'lantern': self.lantern_rig, 'map': self.map_rig}[key]

    def sprites(self, key):
        return {'doomstring': [self.bow], 'lantern': [self.lantern], 'map': [self.map]}[key]

    def bow_ready(self):
        return self.current == 'doomstring' and self.state == 'drawn' and not self.inventory_open

    def busy(self):
        return self.anim is not None

    def _refresh_map(self):
        img = self.map_base.copy()
        self.paint_map(img)
        self.map.texture = Texture(img)

    # ── holster / draw ────────────────────────────────────────────────────────────────────
    def holster(self, fast=False):
        if self.state != 'drawn' or self.anim:
            return
        if self.current == 'doomstring':
            if self.bow.state == 'pulled':       # lowering the bow must not loose an arrow
                self.bow.state = 'rest'
            self.bow.crosshair.enabled = False
        self.state = 'holstering'
        _sfx('ember_holster', vol=0.55 if not fast else 0.35)
        self.anim = {'kind': 'holster', 't': 0.0, 'dur': 0.32 if fast else 0.55, 'item': self.current, 'burst': False}

    def draw(self, key=None):
        if self.state != 'holstered' or self.anim:
            return
        self.current = key or self.current
        rig = self.rig(self.current)
        rig.enabled = True
        if self.current == 'doomstring':
            self.bow.enabled = True
            self.bow.state = 'rest'
        rig.y = -0.9
        for s in self.sprites(self.current):
            s.set_shader_input('dissolve', 1.0)
        self.state = 'drawing'
        _sfx('ember_draw', vol=0.6)
        if self.current == 'lantern':
            _sfx('lantern_ignite', vol=0.45, pan=0.3)
        elif self.current == 'map':
            _sfx('map_rustle', vol=0.5)
        self.anim = {'kind': 'draw', 't': 0.0, 'dur': 0.8, 'item': self.current, 'burst': False}

    def hide_all(self):
        """Instant: used by cutscenes."""
        self.anim = None
        for k in ('doomstring', 'lantern', 'map'):
            self.rig(k).enabled = False
        self.hand_rig.enabled = False
        self.state = 'holstered'
        self.input_enabled = False

    def _run_anim(self, dt):
        a = self.anim
        a['t'] += dt
        p = clamp01(a['t'] / a['dur'])
        key = a['item']
        rig = self.rig(key)
        sprites = self.sprites(key)
        if a['kind'] == 'holster':
            rig.y = -1.15 * ease_in_back(p, 2.2)
            rig.x = 0.22 * ease_in(p)
            rig.rotation_z = 38 * ease_in(p)
            rig.rotation_x = -18 * ease_in(p)
            for s in sprites:
                s.set_shader_input('dissolve', clamp01((p - 0.15) / 0.75))
            self._jiggle_hand(a['t'], p)
            if not a['burst'] and p > 0.3:
                a['burst'] = True
                ember_burst(Vec3(rig.x, rig.y - 0.1, 1.1), 14)
            if p >= 1:
                rig.enabled = False
                if key == 'doomstring':
                    self.bow.enabled = False
                self._jiggle_hand(0, 1)
                for s in sprites:
                    s.set_shader_input('dissolve', 0.0)
                rig.position = (0, 0, 0)
                rig.rotation = (0, 0, 0)
                self.state = 'holstered'
                self.anim = None
                self._apply_item_effects()
        else:   # draw
            self._jiggle_hand(a['t'], p)
            q = clamp01((p - 0.12) / 0.7)
            rig.y = -0.9 * (1 - ease_out_back(q, 2.0))
            rig.rotation_z = -30 * (1 - ease_out_back(q, 2.4))
            rig.x = 0
            rig.rotation_x = 0
            for s in sprites:
                s.set_shader_input('dissolve', 1 - clamp01((p - 0.08) / 0.55))
            if not a['burst'] and p > 0.15:
                a['burst'] = True
                ember_burst(Vec3(0.1, -0.35, 1.1), 18, (0.4, 0.15))
            if p > 0.8:                               # the string thrums as it settles
                rig.rotation_z += math.sin(a['t'] * 70) * 2.5 * (1 - p) * 5
            if p >= 1:
                rig.position = (0, 0, 0)
                rig.rotation = (0, 0, 0)
                self._jiggle_hand(0, 1)
                for s in sprites:
                    s.set_shader_input('dissolve', 0.0)
                self.state = 'drawn'
                self.anim = None
                self._apply_item_effects()

    def _jiggle_hand(self, t, p):
        """The hand stays put; it just gives a small startled shake that settles."""
        k = (1 - p) ** 1.5
        self.hand_rig.rotation_z = math.sin(t * 34) * 4.0 * k
        self.hand_rig.x = math.sin(t * 27 + 1.3) * 0.012 * k
        self.hand_rig.y = -0.025 * math.sin(p * math.pi) + math.sin(t * 41) * 0.008 * k

    def _apply_item_effects(self):
        drawn = self.state == 'drawn'
        lantern = drawn and self.current == 'lantern'
        self.notice_mult = 1.7 if lantern else 1.0
        self.fog_target = 0.03 if lantern else 0.05

    # ── inventory ─────────────────────────────────────────────────────────────────────────
    def _snap_anim(self):
        while self.anim:
            self._run_anim(10.0)

    def open_inventory(self):
        if self.inventory_open:
            return
        self._snap_anim()
        self.inventory_open = True
        self.was_drawn = self.state in ('drawn', 'drawing')
        if self.state == 'drawn':
            self.holster(fast=True)
        self.inv_dir = 1
        self.inv_t = 0.0
        self.pending = None
        _sfx('inv_open', vol=0.5)
        self.controls.controls_locked = True
        self.controls.look_locked = True
        n = len(self.items)
        cur = [i for i, it in enumerate(self.items) if it.key == self.current]
        self.sel = self.sel_target = cur[0] if cur else 0
        self.sel_vel = 0.0
        for e in self.ring:
            destroy(e)
        self.ring = []
        for it in self.items:
            plate = Entity(parent=camera, model='quad', unlit=True, texture=self.medal_tex, scale=0.3)
            self._prep(plate, bin_order=62)
            icon = Entity(parent=plate, model='quad', unlit=True, scale=0.6, z=-0.01)
            if it.icon_paths:
                tex, _ = cropped(it.icon_paths)
                icon.texture = tex[0]
                plate.icon_frames = raw_frames(tex) if len(tex) > 1 else None
                self._prep(icon, bin_order=63)
                icon.set_shader_input('tex_px', Vec2(tex[0]._texture.getXSize(), tex[0]._texture.getYSize()))
            else:
                plate.icon_frames = None
                self._prep(icon, bin_order=63)
            plate.icon = icon
            plate.item = it
            plate.ft, plate.fi = 0.0, 0
            self.ring.append(plate)
        self.vignette.enabled = True
        self.scrim.enabled = True
        for d in self.thread:
            d.enabled = True
        for t in (self.inv_desc, self.inv_hint, self.plaque, self.desc_panel):
            t.enabled = True
        self.shown_sel = None

    def close_inventory(self, take=None):
        if not self.inventory_open or self.inv_dir == -1:
            return
        self.inv_dir = -1
        self.pending = take
        _sfx('inv_take' if take else 'inv_close', vol=0.5)

    def _finish_close(self):
        self.inventory_open = False
        for e in self.ring:
            destroy(e)
        self.ring = []
        self.vignette.enabled = False
        self.scrim.enabled = False
        for d in self.thread:
            d.enabled = False
        for t in (self.inv_desc, self.inv_hint, self.plaque, self.desc_panel):
            t.enabled = False
        self.hand.set_shader_input('glow', 0.0)
        self.controls.controls_locked = False
        self.controls.look_locked = False
        if self.pending:
            self.current = self.pending
            self._draw_when_ready = True
        elif self.was_drawn:
            self._draw_when_ready = True

    def _inventory_update(self, dt):
        self.inv_t += dt
        self.inv_p = clamp01(self.inv_p + self.inv_dir * dt / 0.55)
        p = self.inv_p
        if self.inv_dir == -1 and p <= 0:
            self._finish_close()
            return

        # the items rise out of the real hand's palm; the hand itself is left exactly where it is
        from panda3d.core import Point3
        palm = Vec3(*camera.getRelativePoint(self.hand, Point3(0.05, 0.62, 0)))
        self.mote_t = getattr(self, 'mote_t', 0.0) + dt
        if self.inv_dir == 1 and p > 0.5 and self.mote_t > 0.14:   # sparks drift up off the palm sigil
            self.mote_t = 0.0
            EmberMote(palm + Vec3(random.uniform(-0.04, 0.04), 0.02, -0.05))

        # the hand warms while it holds its memories
        self.hand.set_shader_input('glow', (0.18 + 0.07 * math.sin(self.inv_t * 3.1)) * p)

        # ring spring
        k, c = 90.0, 13.0
        for _ in range(4):                      # small fixed sub-steps: stable even through a hitch
            h = dt / 4
            self.sel_vel += ((self.sel_target - self.sel) * k - self.sel_vel * c) * h
            self.sel += self.sel_vel * h
        n = len(self.ring)
        ep = ease_out(p)
        centre = palm + Vec3(0.3, 0.38, 0.45)
        ctr = palm + (centre - palm) * ep
        rx, rz, tilt = 0.44 * ep, 0.3 * ep, 0.05 * ep
        spin = (1 - ep) * -math.pi * 1.5
        self.shake = max(0.0, self.shake - dt * 3)
        sel_i = int(round(self.sel)) % n

        def on_ring(th, lift=0.0):
            return ctr + Vec3(math.sin(th) * rx, -math.cos(th) * tilt + lift, -math.cos(th) * rz)

        order = []
        sel_plate = None
        for i, e in enumerate(self.ring):
            th = (i - self.sel) * 2 * math.pi / n + spin
            front = (math.cos(th) + 1) / 2
            is_sel = i == sel_i
            pos = on_ring(th)
            if is_sel:
                pos += Vec3(math.sin(self.inv_t * 40) * 0.02 * self.shake, math.sin(self.inv_t * 2.6) * 0.01, 0)
                sel_plate = e
            e.position = pos
            e.rotation_z = math.sin(self.inv_t * 1.3 + i) * 2
            # the chosen medallion slowly turns in the air, catching the light
            e.rotation_y = math.sin(self.inv_t * 1.6) * 28 if is_sel else math.degrees(math.sin(th)) * 0.35
            e.icon.rotation_z = math.sin(self.inv_t * 1.7 + i * 2) * 3
            e.scale = (0.13 + 0.24 * front ** 1.3) * (0.4 + 0.6 * ep)
            v = int(70 + 185 * front ** 2)
            e.color = color.rgb32(v, v, v)
            e.icon.color = color.rgb32(v, v, v)
            appear = 1 - clamp01(p * 1.4 - i * 0.08)
            for part in (e, e.icon):
                part.set_shader_input('dissolve', appear)
            e.set_shader_input('glow', (0.12 + 0.08 * math.sin(self.inv_t * 4)) if is_sel and p > 0.9 else 0.0)
            order.append((front, e))
            if e.icon_frames:
                e.ft += dt
                if e.ft > 1 / 8:
                    e.ft = 0
                    e.fi = (e.fi + 1) % len(e.icon_frames)
                    e.icon.model.setTexture(e.icon_frames[e.fi], 1)
        for rank, (_, e) in enumerate(sorted(order, key=lambda o: o[0])):
            e.setBin('fixed', 62 + rank * 2)
            e.icon.setBin('fixed', 63 + rank * 2)

        # a thread of embers flowing up from the palm sigil to the chosen medallion
        if sel_plate is not None:
            top = sel_plate.position - Vec3(0, sel_plate.scale_y * 0.45, 0)
            L = len(self.thread)
            for k_, d in enumerate(self.thread):
                t = (k_ / L + self.inv_t * 0.55) % 1.0
                pos = palm + (top - palm) * t
                pos += Vec3(math.sin(t * math.pi * 2 + self.inv_t * 3) * 0.025 * math.sin(t * math.pi), 0, 0)
                d.position = pos
                d.scale = (0.006 + 0.006 * math.sin(t * math.pi)) * ep
                g_ = math.sin(t * math.pi)
                d.color = color.rgb32(int(150 + 105 * g_), int(40 + 150 * g_ * g_), int(12 + 80 * g_ ** 3))
                d.visible = p > 0.5

        # name plaque + description, hovering just above the ring
        if sel_i != self.shown_sel:
            self.shown_sel = sel_i
            it = self.ring[sel_i].item
            self.plaque.set_image(build_tab(it.name))
            self.inv_desc.text = it.desc + ('' if it.equippable else '  (key item)')
            from pixel_ui import build_panel, FONT
            self.desc_panel.set_image(build_panel(FONT.width(self.inv_desc.text.upper()) + 70, 22, seed=sel_i + 3))
            self.desc_reveal = 0.0
        self.desc_reveal += dt * 45
        self.inv_desc.reveal = min(len(self.inv_desc.text), self.desc_reveal * 1.4)
        ux, uy = _to_ui(ctr + Vec3(0, rx * 0.0 + 0.27 * ep, 0))
        k_ = ui_scale() / window.size[1]
        self.plaque.position = (ux, uy + 0.065)
        self.inv_desc.position = (ux + 12 * k_, uy)        # clear of the sigil on the panel
        self.desc_panel.position = (ux, uy)
        a = clamp01(p * 1.5)
        for t in (self.plaque, self.inv_desc, self.inv_hint, self.desc_panel):
            t.alpha = a
        self.scrim.alpha = 0.22 * ep

    # ── per frame ────────────────────────────────────────────────────────────────────────
    def input(self, key):
        if not self.input_enabled:
            return
        if self.inventory_open:
            if self.inv_dir != 1:
                return
            if key in ('a', 'left arrow', 'scroll up'):
                self.sel_target -= 1
                _sfx('inv_tick', vol=0.45, pitch=random.uniform(0.95, 1.05))
            elif key in ('d', 'right arrow', 'scroll down'):
                self.sel_target += 1
                _sfx('inv_tick', vol=0.45, pitch=random.uniform(0.95, 1.05))
            elif key in ('e', 'enter', 'left mouse down'):
                it = self.ring[int(round(self.sel)) % len(self.ring)].item
                if it.equippable:
                    self.close_inventory(take=it.key)
                else:
                    self.shake = 1.0
                    _sfx('inv_nope', vol=0.5)
                    self.inv_desc.text = 'It is far too hot to hold.'
                    self.desc_reveal = 0
            elif key == 'tab':
                self.close_inventory()
            return
        if self.controls.controls_locked:
            return
        if key == 'tab':
            self.open_inventory()
        elif key == 'q':
            if self.state == 'drawn':
                self.holster()
            elif self.state == 'holstered':
                self.draw()

    def update(self):
        dt = min(time.dt, 1 / 20)
        if self.anim:
            self._run_anim(dt)
        if self.inventory_open:
            self._inventory_update(dt)
        elif getattr(self, '_draw_when_ready', False) and not self.anim and self.state == 'holstered':
            self._draw_when_ready = False
            self.draw(self.current)

        bow_active = self.current == 'doomstring' and self.state in ('drawn', 'drawing') and self.bow.enabled
        if not bow_active or self.inventory_open:
            # the bow normally owns speed / FOV; when it is put away, we do
            reading = self.current == 'map' and self.state == 'drawn' and self.map_read > 0.5
            self.player.speed = 4 if reading else 8
            target = 80 if self.inventory_open else (98 if getattr(self.player, 'sprinting', False) else 90)
            camera.fov += (target - camera.fov) * min(1.0, dt * 6)

        scene.fog_density += (self.fog_target - scene.fog_density) * min(1.0, dt * 2)

        # lantern: the handle is held almost still by the sigil, close to the eye; the body
        # hangs from it and swings like a real pendulum - sideways when you turn or strafe,
        # fore and aft when you speed up or stop, nudged by every footstep
        lan_on = self.lantern_rig.enabled
        if lan_on:
            self.lan_t += dt
            if self.lan_t > 1 / 10 and self.lantern_frames:
                self.lan_t = 0
                self.lan_i = (self.lan_i + 1) % len(self.lantern_frames)
                self.lantern.model.setTexture(self.lantern_frames[self.lan_i], 1)
            tt = time.time()
            # how the body (and so the handle) is accelerating, seen from the camera
            pos = Vec3(self.player.x, 0, self.player.z)
            prev = getattr(self, '_lan_prev_pos', pos)
            self._lan_prev_pos = pos
            vel = (pos - prev) / max(dt, 1e-4)
            r, f = camera.right, camera.forward
            v_lat = vel.x * r.x + vel.z * r.z
            v_fwd = vel.x * f.x + vel.z * f.z
            pv = getattr(self, '_lan_prev_v', (v_lat, v_fwd))
            self._lan_prev_v = (v_lat, v_fwd)
            a_lat = (v_lat - pv[0]) / max(dt, 1e-4)
            a_fwd = (v_fwd - pv[1]) / max(dt, 1e-4)
            yaw_rate = mouse.velocity[0] / max(dt, 1e-4)
            pitch_rate = mouse.velocity[1] / max(dt, 1e-4)
            # the handle drifts only a little (the sigil holds it), with a slow hover
            tx = -mouse.velocity[0] * 2.5 + math.sin(tt * 0.9) * 0.004
            ty = -mouse.velocity[1] * 2.0 + math.sin(tt * 1.4) * 0.008
            sub = 4
            h = dt / sub
            for _ in range(sub):
                ax = (tx - self.lan_off.x) * 120 - self.lan_offv.x * 16
                ay = (ty - self.lan_off.y) * 120 - self.lan_offv.y * 16
                self.lan_offv = Vec2(self.lan_offv.x + ax * h, self.lan_offv.y + ay * h)
                self.lan_off = Vec2(self.lan_off.x + self.lan_offv.x * h, self.lan_off.y + self.lan_offv.y * h)
                # sideways swing (degrees): gravity pulls it back, inertia flings it out
                self.lan_vel += (-self.lan_ang * 30 - self.lan_vel * 1.6
                                 + a_lat * 2.2 + yaw_rate * 30 - ax * 40) * h
                self.lan_ang += self.lan_vel * h
                # fore / aft swing
                self.lan_fvel += (-self.lan_fang * 30 - self.lan_fvel * 1.8
                                  - a_fwd * 2.4 + pitch_rate * 18) * h
                self.lan_fang += self.lan_fvel * h
            self.lan_ang = max(-55, min(55, self.lan_ang))
            self.lan_fang = max(-35, min(35, self.lan_fang))
            self.lan_pivot.position = self.lan_home + Vec3(self.lan_off.x, self.lan_off.y, 0)
            self.lan_pivot.rotation_z = self.lan_ang
            self.lan_pivot.rotation_x = self.lan_fang
            # a creak from the handle when the swing turns hard
            sgn = 1 if self.lan_vel > 0 else -1
            if sgn != getattr(self, '_lan_sgn', sgn) and abs(self.lan_ang) > 9 and \
                    tt - getattr(self, '_creak_t', 0) > 0.45:
                self._creak_t = tt
                _sfx('lantern_creak_' + str(random.randrange(2)), vol=min(0.5, abs(self.lan_ang) / 40), pan=0.4)
            self._lan_sgn = sgn

        # a thread of embers from the palm sigil to the lantern's handle
        show_thread = lan_on and self.state == 'drawn' and not self.inventory_open
        if show_thread:
            from panda3d.core import Point3
            palm = Vec3(*camera.getRelativePoint(self.hand, Point3(0.05, 0.62, 0)))
            top = self.lan_pivot.position + Vec3(0, 0.02, -0.02)
            self.hand.set_shader_input('glow', 0.1 + 0.05 * math.sin(time.time() * 3))
            L = len(self.lan_thread)
            for k_, d in enumerate(self.lan_thread):
                t = (k_ / L + time.time() * 0.45) % 1.0
                pos = palm + (top - palm) * t
                pos += Vec3(0, math.sin(t * math.pi) * 0.06, 0)          # a gentle arc between them
                pos += Vec3(math.sin(t * 9 + time.time() * 3) * 0.008, 0, 0)
                d.position = pos
                g_ = math.sin(t * math.pi)
                d.scale = 0.004 + 0.005 * g_
                d.color = color.rgb32(int(150 + 105 * g_), int(40 + 140 * g_ * g_), int(12 + 70 * g_ ** 3))
        if show_thread != getattr(self, '_thread_on', False):
            self._thread_on = show_thread
            for d in self.lan_thread:
                d.enabled = show_thread
            if not show_thread and not self.inventory_open:
                self.hand.set_shader_input('glow', 0.0)

        if self.map_rig.enabled:
            self.map_t += dt
            if self.map_t > 0.2:
                self.map_t = 0
                self._refresh_map()
            want = 1.0 if (held_keys['right mouse'] or held_keys['left shift']) and self.state == 'drawn' \
                and not self.inventory_open else 0.0
            before = self.map_read
            self.map_read += (want - self.map_read) * min(1.0, dt * 7)
            if (before < 0.5) != (self.map_read < 0.5):
                _sfx('map_rustle', vol=0.4, pitch=random.uniform(0.95, 1.1))
            r = self.map_read
            e = r * r * (3 - 2 * r)
            walk = held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d']
            sway = math.sin(time.time() * 9) * 0.01 * (1 - e) if walk else 0.0
            self.map.y = -0.47 + 0.37 * e + math.sin(time.time() * 1.4) * 0.006 + abs(sway)
            self.map.x = sway * 0.6
            self.map.rotation_x = 32 * (1 - e)
            self.map.scale = 0.62 + 0.06 * e
        show_hint = self.map_rig.enabled and self.state == 'drawn' and self.map_read < 0.3 \
            and not self.inventory_open and self.input_enabled
        if show_hint != self.map_hint.enabled:
            self.map_hint.enabled = show_hint


_cache = {}
_crop_cache = {}


def _to_ui(cam_point):
    """Camera-space point -> camera.ui coordinates (for UI that follows something in 3D)."""
    from direct.showbase.ShowBaseGlobal import base
    from panda3d.core import Point2, Point3
    p3 = base.cam.getRelativePoint(camera, Point3(*cam_point))
    p2 = Point2()
    base.camLens.project(p3, p2)
    return p2.x * window.aspect_ratio / 2, p2.y / 2


def cropped(paths):
    """Load PNGs, crop them all to their shared content box and pad to a square, so a
    sprite drawn in the corner of its canvas can be centred and sized properly."""
    key = tuple(paths)
    if key in _crop_cache:
        return _crop_cache[key]
    ims = [Image.open(p).convert('RGBA') for p in paths]
    box = None
    for im in ims:
        b = im.getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    out = []
    for im in ims:
        c = im.crop(box) if box else im
        side = max(c.width, c.height) + 2
        sq = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        sq.paste(c, ((side - c.width) // 2, (side - c.height) // 2))
        t = Texture(sq)
        t.filtering = None
        out.append(t)
    _crop_cache[key] = (out, (box[2] - box[0], box[3] - box[1]) if box else (144, 144))
    return _crop_cache[key]


def _folder_pngs(folder):
    import os
    if not os.path.exists(folder):
        return []
    files = sorted([f for f in os.listdir(folder) if f.endswith('.png')],
                   key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
    return [os.path.join(folder, f) for f in files]


def _frames(folder):
    import os
    if folder in _cache:
        return _cache[folder]
    out = []
    if os.path.exists(folder):
        files = sorted([f for f in os.listdir(folder) if f.endswith('.png')],
                       key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
        for f in files:
            t = load_texture(os.path.join(folder, f))
            if t:
                out.append(t)
    _cache[folder] = out
    return out
