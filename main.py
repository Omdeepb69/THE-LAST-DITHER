from panda3d.core import loadPrcFileData
# --- Panda3D performance config (must run before the window is created) ---
# Thousands of billboards create fresh transform states every frame; caching their compose results
# only bloats the state cache (frame-time hitches while it grows + a costly per-frame GC).
loadPrcFileData('', 'transform-cache 0')
# Whatever is left is collected incrementally instead of scanning the whole cache every frame.
loadPrcFileData('', 'garbage-collect-states-rate 0.05')

from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import random
import math
import os

# --- 1. SETUP ---
app = Ursina(
    title="The Last Dither",
    borderless=False,
    fullscreen=False,
    size=(1536, 864)
)

window.color = color.black
window.exit_button.visible = False
window.fps_counter.enabled = True
Texture.default_filtering = 'nearest' 

# --- 2. ENVIRONMENT SETTINGS ---
scene.fog_color = color.rgb(0, 0, 0)
scene.fog_density = 0.05 

from panda3d.core import TransparencyAttrib

def binary_alpha(entity):
    """The pixel-art sprite sheets only contain fully opaque / fully transparent pixels, so
    cheap alpha-testing looks identical to Ursina's default (sorted, two-pass) M_dual blending."""
    if entity.model:
        entity.model.setTransparency(TransparencyAttrib.M_binary)

def upright(entity):
    """Billboard that only turns about the vertical axis: sprites stay standing on the ground
    instead of tipping back (and lifting off the floor) when you look up or down."""
    entity.clearBillboard()
    entity.setBillboardAxis()

def segment_hits(a, b, cx, cz, radius, y0, y1):
    """Does the segment a->b pass through an upright cylinder? Returns the hit point or None."""
    dx, dz = b.x - a.x, b.z - a.z
    L2 = dx * dx + dz * dz or 1e-6
    t = max(0.0, min(1.0, ((cx - a.x) * dx + (cz - a.z) * dz) / L2))
    px, pz = a.x + dx * t, a.z + dz * t
    py = a.y + (b.y - a.y) * t
    if (px - cx) ** 2 + (pz - cz) ** 2 < radius * radius and y0 < py < y1:
        return Vec3(px, py, pz)
    return None

class AshMote(Entity):
    """A flake of ash or an ember lifting off something that is burning away (world space)."""
    def __init__(self, pos, ember=False, big=1.0, **kwargs):
        c = color.rgb32(255, random.randint(120, 200), 60) if ember else \
            color.rgb32(*(random.choice(((8, 8, 8), (20, 18, 18), (40, 36, 36)))))
        super().__init__(model='quad', position=pos, billboard=True, unlit=True, color=c,
                         scale=random.uniform(0.05, 0.14) * (0.7 if ember else 1) * big, **kwargs)
        spread = 0.8 * big
        self.vel = Vec3(random.uniform(-spread, spread), random.uniform(1.2, 3.2) * (1 + (big - 1) * 0.6),
                        random.uniform(-spread, spread))
        self.life = self.max_life = random.uniform(0.7, 1.6) * (1 + (big - 1) * 0.4)
    def update(self):
        dt = min(time.dt, 1 / 20)
        self.life -= dt
        if self.life <= 0:
            destroy(self)
            return
        self.position += self.vel * dt
        self.vel.x += random.uniform(-2, 2) * dt
        self.vel.y *= 1 - dt * 0.8
        self.scale *= 1 - dt * 0.6

ICHOR = [(70, 6, 22), (42, 2, 14), (12, 4, 8), (96, 12, 30)]

class Ichor(Entity):
    """A drop of a Gloomer's wine-black blood: it arcs out, splats on the ash and seeps away."""
    def __init__(self, pos, vel, **kwargs):
        super().__init__(model='quad', position=pos, billboard=True, unlit=True,
                         color=color.rgb32(*random.choice(ICHOR)), scale=random.uniform(0.06, 0.15), **kwargs)
        self.vel = vel
        self.landed = False
        self.life = 4.0
    def update(self):
        dt = min(time.dt, 1 / 20)
        self.life -= dt
        if not self.landed:
            self.vel.y -= 15 * dt
            self.position += self.vel * dt
            g = get_mesh_height(self.x, self.z)
            if self.y <= g + 0.04:
                self.y = g + 0.04
                self.landed = True
                self.scale_x *= 1.8                   # splat
                self.scale_y *= 0.6
                self.life = min(self.life, random.uniform(0.8, 1.4))
        else:
            self.scale_x *= 1 - dt * 0.5
            self.scale_y *= 1 - dt * 1.2
        if self.life <= 0:
            destroy(self)

# --- 3. ANIMATED SPRITE (PASSIVE - TREES/GRASS) ---
class AnimatedEnvSprite(Entity):
    def __init__(self, folder_path, ping_pong=False, fps=12, **kwargs):
        super().__init__(**kwargs)
        self.folder_path = folder_path
        self.ping_pong = ping_pong
        self.base_fps = fps
        self.current_fps = fps 
        self.is_alive = True
        
        self.frames = []
        self.load_frames()
        
        if not self.frames:
            self.model = 'quad'
            self.color = color.red
            return
            
        self.model = 'quad'
        self.texture = self.frames[0]
        self.billboard = True
        upright(self)
        self.collider = None 
        
        self.frame_index = random.randint(0, len(self.frames)-1)
        self.frame_timer = random.uniform(0, 1)
        self.forward_anim = True 

        # Perf: static position + raw panda textures cached (Entity property
        # access and the texture setter are very slow when done thousands of times/frame)
        self._px = self.x
        self._pz = self.z
        binary_alpha(self)
        self.tick_only = True      # animated at a fixed tick by ChunkManager
        self._mdl = self.model
        self._raw = [t._texture for t in self.frames]
        self._nframes = len(self.frames)
        self._inside = False
        self._frame_dt = 1.0 / fps
        self.frame_index = self.frame_index  # keep
        self._mdl.setTexture(self._raw[self.frame_index], 1)

    def load_frames(self):
        if not os.path.exists(self.folder_path):
            return
        files = [f for f in os.listdir(self.folder_path) if f.endswith('.png') and not f.startswith('.')]
        def extract_num(n):
            s = ''.join(filter(str.isdigit, n))
            return int(s) if s else 0
        files.sort(key=extract_num)
        for f in files:
            t = load_texture(os.path.join(self.folder_path, f))
            if t: self.frames.append(t)

    def manual_update(self, dt, player_pos):
        if not self.frames: return

        dx = self._px - player_pos.x
        dz = self._pz - player_pos.z
        d2 = dx*dx + dz*dz
        if d2 > 25600: # 160^2
            return
        # a sprite the camera is standing inside fills the screen with giant texels - hide it
        inside = d2 < (self.scale_x * 0.45) ** 2
        if inside != self._inside:
            self._inside = inside
            if inside: self._mdl.hide()
            else: self._mdl.show()

        self.frame_timer += dt
        if self.frame_timer >= self._frame_dt:
            self.frame_timer = 0

            idx = self.frame_index
            n = self._nframes
            if self.ping_pong:
                if self.forward_anim:
                    idx += 1
                    if idx >= n:
                        idx = n - 2
                        self.forward_anim = False
                else:
                    idx -= 1
                    if idx < 0:
                        idx = 1
                        self.forward_anim = True
            else:
                idx = (idx + 1) % n

            idx = max(0, min(idx, n-1))
            if idx != self.frame_index:
                self.frame_index = idx
                self._mdl.setTexture(self._raw[idx], 1)

# --- 4. ANIMATED SKY SPRITE (ALWAYS ACTIVE) ---
sky_sprites = []

class SkyAnimator(Entity):
    """Advances every SkySprite's animation in one tight loop (half of them per frame)."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.acc = [0.0, 0.0]
        self.flip = 0

    def update(self):
        dt = time.dt
        self.acc[0] += dt
        self.acc[1] += dt
        h = self.flip
        self.flip ^= 1
        d = self.acc[h]
        self.acc[h] = 0.0
        for sp in sky_sprites[h::2]:
            if not sp._raw:
                continue
            sp.frame_timer += d
            if sp.frame_timer >= sp._frame_dt:
                sp.frame_timer = 0
                sp.frame_index = (sp.frame_index + 1) % len(sp._raw)
                sp._mdl.setTexture(sp._raw[sp.frame_index], 1)

class SkySprite(Entity):
    def __init__(self, folder_path, fps=12, **kwargs):
        super().__init__(**kwargs)
        self.frames = []
        self.load_frames(folder_path)
        
        if self.frames:
            self.texture = self.frames[0]
        
        self.fps = fps
        self._frame_dt = 1.0 / fps
        self.frame_timer = random.uniform(0, 1)
        self.frame_index = random.randint(0, max(0, len(self.frames)-1))
        self.model = 'quad'
        self.unlit = True 
        self.billboard = True
        self.double_sided = True 

        try:
             self.set_fog_off()
        except:
             pass 

        binary_alpha(self)
        self._mdl = self.model
        self._raw = [t._texture for t in self.frames]
        self.ignore = True            # animated by SkyAnimator (below), not Ursina's per-entity update
        sky_sprites.append(self)

    def load_frames(self, folder):
        if not os.path.exists(folder):
            print(f"Sky asset missing: {folder}")
            return
        files = [f for f in os.listdir(folder) if f.endswith('.png')]
        def extract_num(n):
            s = ''.join(filter(str.isdigit, n))
            return int(s) if s else 0
        files.sort(key=extract_num)
        
        for f in files:
            t = load_texture(os.path.join(folder, f))
            if t: self.frames.append(t)

    def update(self):
        if not self.frames: return
        self.frame_timer += time.dt
        if self.frame_timer >= 1.0 / self.fps:
            self.frame_timer = 0
            self.frame_index = (self.frame_index + 1) % len(self.frames)
            self.texture = self.frames[self.frame_index]

# --- 5. ONIBI (ROAMING FIRE SPIRIT) ---
class Onibi(Entity):
    def __init__(self, fps=18, **kwargs): # Faster Animation
        super().__init__(**kwargs)
        self.folder_path = 'assets/onibi'
        self.frames = []
        self.load_frames()
        
        if self.frames:
            self.texture = self.frames[0]
        else:
            self.model = 'cube'
            self.color = color.orange

        self.model = 'quad'
        binary_alpha(self)
        self.scale = 3.5 
        self.billboard = True
        self.unlit = True 
        self.fps = fps
        self.frame_timer = random.uniform(0,1)
        self.frame_index = random.randint(0, max(0, len(self.frames)-1))
        
        # Movement
        self.speed = random.uniform(1.5, 3.0)
        self.spawn_pos = self.position
        self.roam_radius = 40
        self.target_pos = self.pick_target()
        self.is_alive = True
        
        # Bobbing
        self.y_offset = 0
        self.bob_speed = random.uniform(2, 4)
        
        # Glow
        # PointLight(parent=self, color=color.rgb(255, 150, 50), range=10) # Too expensive for many?

    def load_frames(self):
        if not os.path.exists(self.folder_path):
            return
        # Special check for onibi names
        files = [f for f in os.listdir(self.folder_path) if f.endswith('.png')]
        def extract_num(n):
            s = ''.join(filter(str.isdigit, n))
            return int(s) if s else 0
        files.sort(key=extract_num)
        
        for f in files:
            t = load_texture(os.path.join(self.folder_path, f))
            if t: self.frames.append(t)

    def pick_target(self):
        # Pick point within roaming radius of spawn (kept inside the valley)
        angle = random.uniform(0, 2*math.pi)
        dist = random.uniform(min(10, self.roam_radius * 0.5), self.roam_radius)
        x = self.spawn_pos.x + math.cos(angle) * dist
        z = self.spawn_pos.z + math.sin(angle) * dist
        r = math.hypot(x, z)
        if r > 112:
            x, z = x * 112 / r, z * 112 / r
        
        # Get ground height
        y = get_mesh_height(x, z) + random.uniform(3, 8) # Float high 3-8 units
        return Vec3(x, y, z)

    def manual_update(self, dt, player_pos):
        
        # 1. Animation
        if self.frames:
            self.frame_timer += dt
            if self.frame_timer >= 1.0 / self.fps:
                self.frame_timer = 0
                self.frame_index = (self.frame_index + 1) % len(self.frames)
                self.texture = self.frames[self.frame_index]
        
        # 2. Movement
        dist = distance(self.position, self.target_pos)
        if dist < 1:
            self.target_pos = self.pick_target()
        else:
            # Move towards target
            dir = (self.target_pos - self.position).normalized()
            self.position += dir * self.speed * dt
            
        # Bobbing
        self.y += math.sin(time.time() * self.bob_speed + id(self)) * 0.02

# --- 6. GLOOMER (STEALTHY PREDATOR) ---
gloomers = []

class Gloomer(Entity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.state_list = ['sleep', 'transform', 'attack']
        self.state = 'sleep'
        self.is_alive = True
        
        self.anim_frames = {
            'sleep': self.load_animation('assets/gloomer/sleep'),
            'transform': self.load_animation('assets/gloomer/transform'),
            'attack': self.load_animation('assets/gloomer/attack')
        }
        
        self.model = 'quad'
        binary_alpha(self)
        self.scale = 6
        self.billboard = True
        self.collider = 'box'
        self.color = color.rgb(60, 60, 60)
        
        self.frame_index = 0
        self.frame_timer = 0
        self.fps = 14
        self.texture = self.anim_frames[self.state][0] if self.anim_frames[self.state] else None
        
        self.speed = 4.0 # Half of player speed (8)
        self.trigger_dist = 12
        upright(self)
        # combat
        self.hp = 1                 # one arrow from the Doomstring is enough
        self.stun = 0.0
        self.knock = Vec3(0, 0, 0)
        self.flash = 0.0
        self.die_t = None
        self._fx_ready = False
        gloomers.append(self)

    # -- combat ---------------------------------------------------------------------------
    def _prep_fx(self):
        if self._fx_ready:
            return
        from arms import DISSOLVE
        self.color = color.white                 # (its old 0-255 colour would read as pure white)
        self.shader = DISSOLVE
        self.set_shader_input('dissolve', 0.0)
        self.set_shader_input('glow', 0.0)
        self.set_shader_input('tex_px', Vec2(144, 144))
        self.set_shader_input('edge_hot', Vec3(0.82, 0.12, 0.24))   # it burns at the edges in wine,
        self.set_shader_input('edge_cold', Vec3(0.12, 0.0, 0.04))   # not in fire
        self._fx_ready = True

    def hit(self, direction, point):
        """One arrow kills. The death: a hit-stop jolt, a spray of wine-black ichor,
        convulsions, then it unravels upward into smoke until nothing is left."""
        if self.die_t is not None or not self.is_alive:
            return
        self._prep_fx()
        d = Vec3(direction.x, 0, direction.z)
        d = d.normalized() if d.length() > 1e-4 else Vec3(0, 0, 1)
        self.knock = d * 6
        self.die_t = 0.0
        self.mote_t = 0.0
        self.collider = None
        if sfx:
            sfx.play_at('gloomer_death', self.world_position, vol=1.0, radius=70)
        side = Vec3(-d.z, 0, d.x)
        for _ in range(26):                                   # ichor bursts out of the wound
            v = d * random.uniform(1.5, 5) + side * random.uniform(-2.5, 2.5) + Vec3(0, random.uniform(2.5, 6), 0)
            Ichor(point + Vec3(0, 0.2, 0), v)
        story.gloomer_killed()

    def _dying(self, dt):
        t = self.die_t = self.die_t + dt
        ground = get_mesh_height(self.x, self.z)
        frames = self.anim_frames.get('attack') or []
        if t < 0.1:                                           # hit-stop: the jolt of the arrow landing
            self.scale = (6 * 1.12, 6 * 0.86, 6)
        elif t < 0.6:                                         # convulsing, thrown back by the shot
            k = (t - 0.1) / 0.5
            self.position += self.knock * dt * (1 - k)
            w = math.sin(t * 55) * (1 - k) * 0.22
            self.scale = (6 * (1 + w), 6 * (1 - w), 6)
            self.x += random.uniform(-0.1, 0.1) * (1 - k)
            if frames:                                        # it thrashes through its attack frames
                self.texture = frames[int(t * 30) % len(frames)]
            if random.random() < 0.35:
                Ichor(Vec3(self.x, ground + 0.6, self.z),
                      Vec3(random.uniform(-2, 2), random.uniform(2, 4), random.uniform(-2, 2)))
        else:                                                 # it unravels upward into the dark
            k = min(1.0, (t - 0.6) / 1.2)
            e = k * k * (3 - 2 * k)
            self.scale = (6 * (1 - 0.25 * e), 6 * (1 + 0.15 * e), 6)
            self.set_shader_input('dissolve', e * 1.05)
            self.mote_t += dt
            while self.mote_t > 0.045:
                self.mote_t -= 0.045
                AshMote(Vec3(self.x + random.uniform(-1.3, 1.3), ground + random.uniform(0.3, 2.4),
                             self.z + random.uniform(-0.5, 0.5)), ember=False, big=random.uniform(1.4, 2.6))
        self.y = ground + self.scale_y * 0.15
        if t > 1.9:                                           # gone - nothing is left behind
            self.is_alive = False
            if self in gloomers:
                gloomers.remove(self)
            destroy(self)

    def load_animation(self, folder):
        frames = []
        if not os.path.exists(folder):
            return frames
        files = sorted([f for f in os.listdir(folder) if f.endswith('.png')], 
                      key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
        for f in files:
            t = load_texture(os.path.join(folder, f))
            if t: frames.append(t)
        return frames

    def change_state(self, new_state):
        if new_state == self.state: return
        if new_state == 'transform':
            story.gloomer_woke()
            if sfx:
                sfx.play_at('gloomer_wake', self.world_position, vol=0.9, radius=40)
        self.state = new_state
        self.frame_index = 0
        self.frame_timer = 0
        if self.anim_frames[self.state]:
            self.texture = self.anim_frames[self.state][0]

    def trigger_jumpscare(self):
        if sfx:
            sfx.play('jumpscare', vol=1.0)
        # Disable player
        player.enabled = False
        player.cursor.visible = True
        
        # Create Jumpscare UI
        overlay = Entity(
            parent=camera.ui,
            model='quad',
            texture='assets/gloomer/gloomer_attack.png',
            scale=(camera.aspect_ratio, 1),
            color=color.white,
            z=-1
        )
        
        def cleanup():
            destroy(overlay)
            player.enabled = True
            player.cursor.visible = False
            
        invoke(cleanup, delay=2)

    def manual_update(self, dt, player_pos):
        if not self.is_alive or not self.enabled: return
        if not self.anim_frames[self.state]: return
        if self.die_t is not None:
            self._dying(dt)
            return
        if self.stun > 0:                           # staggered: knocked back, shuddering
            self.stun -= dt
            self.position += self.knock * dt
            self.knock *= max(0.0, 1 - dt * 6)
            w = math.sin(self.stun * 40) * self.stun * 0.35
            self.scale = (6 * (1 + w), 6 * (1 - w), 6)
            self.x += random.uniform(-0.05, 0.05) * self.stun
            self.y = get_mesh_height(self.x, self.z) + self.scale_y * 0.15
            if self.stun <= 0:
                self.scale = 6
            return
        
        # Handle Animation
        frames = self.anim_frames[self.state]
        self.frame_timer += dt
        if self.frame_timer >= 1.0 / self.fps:
            self.frame_timer = 0
            
            if self.state == 'transform':
                if self.frame_index < len(frames) - 1:
                    self.frame_index += 1
                else:
                    self.change_state('attack')
            else:
                self.frame_index = (self.frame_index + 1) % len(frames)
            
            self.texture = frames[self.frame_index]

        # Logic
        dist = distance(self.position, player_pos)
        
        if self.state == 'sleep':
            if dist < self.trigger_dist * (arms.notice_mult if arms else 1.0):
                self.change_state('transform')
        
        elif self.state in ['transform', 'attack']:
            # Reset logic: If player gets too far, go back to sleep
            if dist > 25:
                self.change_state('sleep')
                return

            if self.state == 'attack':
                # Follow player
                move_dir = (player_pos - self.position)
                move_dir.y = 0 # Stay on ground
                if move_dir.length() > 1:
                    self.position += move_dir.normalized() * self.speed * dt
                
                # Catch Logic
                if dist < 2.5:
                    self.is_alive = False
                    self.trigger_jumpscare()
                    destroy(self)
                    return

        # Always keep on ground - SINK DOWN to look like crawling
        self.y = get_mesh_height(self.x, self.z) + self.scale_y * 0.15

arms = None   # set once the player's hands exist (section 11g)
sfx = None    # the sound engine (section 11g)

# --- 7. DOOMSTRING (PLAYER WEAPON) ---
class Doomstring(Entity):
    def __init__(self, **kwargs):
        super().__init__(
            parent=camera,
            model='quad',
            scale=3.0,
            position=(0, -1.1, 1.2),
            rotation=(30, 0, 0),
            origin=(0, -0.5),
            unlit=True,
            **kwargs
        )
        self.rest_path = 'assets/doomstring/rest'
        self.pull_path = 'assets/doomstring/pulled'
        self.release_path = 'assets/doomstring/release'
        self.anim_frames = {
            'rest': self.load_frames(self.rest_path),
            'pulled': self.load_frames(self.pull_path),
            'releasing': self.load_frames(self.release_path)
        }
        
        self.state = 'rest'
        self.fps = 18
        self.frame_timer = 0
        self.frame_index = 0
        
        # Pulling/Looping logic
        self.pull_transitioned = False # Did we finish frames 1-12?
        
        # Sway settings
        self.sway_amount = 0.02
        self.sway_speed = 4
        self.base_pos = self.position
        
        # Bobbing settings
        self.bob_timer = 0
        self.bob_amount = 0.05
        self.bob_speed = 10
        
        # FOV zoom
        self.default_fov = 90
        self.target_fov = 90
        
        # Crosshair
        self.crosshair = Entity(
            parent=camera.ui,
            model='quad',
            color=color.rgb(200, 200, 200),
            scale=0.002, # very thin
            enabled=False
        )
        # Dot in center
        self.cross_dot = Entity(
            parent=self.crosshair,
            model='quad',
            color=color.rgb(255, 100, 100),
            scale=2.0
        )
        # 4 sharp lines
        for i in range(4):
            Entity(
                parent=self.crosshair,
                model='quad',
                color=color.rgb(150, 150, 150),
                scale=(10, 1),
                position=(math.cos(i*math.pi/2)*1.5, math.sin(i*math.pi/2)*1.5, 0),
                rotation_z=i*90
            )

    def load_frames(self, folder):
        frames = []
        if not os.path.exists(folder):
            return frames
        files = sorted([f for f in os.listdir(folder) if f.endswith('.png')],
                      key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
        for f in files:
            t = load_texture(os.path.join(folder, f))
            if t: frames.append(t)
        return frames

    def update(self):
        dt = time.dt
        if math.isnan(dt): dt = 0.016
        dt = min(dt, 1 / 20)   # a long hitch must not make the lerps overshoot and blow up
        
        # Self-healing position guards
        if math.isnan(self.x) or math.isnan(self.y) or math.isnan(self.z):
            self.position = (0, -1.1, 1.2)
            self.rotation = (30, 0, 0)
        
        # 0. Input & State Handling
        pull_input = (held_keys['right mouse'] or held_keys['left shift'] or held_keys['right shift']) and (arms is None or arms.bow_ready())
        
        if pull_input:
            if self.state == 'rest': # Only allow pulling from rest state (COOLDOWN)
                self.state = 'pulled'
                self.frame_index = 0
                self.frame_timer = 0
                self.pull_transitioned = False
            self.target_fov = 75 # Zoom in
            self.crosshair.enabled = True
            player.speed = 4 # Slow down movement
        else:
            if self.state == 'pulled':
                self.state = 'releasing'
                self.frame_index = 0
                self.frame_timer = 0
                self.release_phase = 1 # 1: Animating, 2: Returning
                # Fire Arrow
                Arrow(position=camera.world_position + camera.forward * 3, rotation=camera.world_rotation)
            
            if self.state == 'releasing':
                if self.release_phase == 2:
                    self.target_fov = 90
                    player.speed = 8
                    self.crosshair.enabled = False
            else:
                self.target_fov = 90 # Reset zoom
                self.crosshair.enabled = False
                player.speed = 8
            
        # 0.1 Camera FOV Smooth Lerp
        camera.fov = lerp(camera.fov, self.target_fov + (8 if getattr(player, 'sprinting', False) else 0), dt * 5)

        # 1. Animation
        frames = self.anim_frames[self.state]
        if frames:
            self.frame_timer += dt
            if self.frame_timer >= 1.0 / self.fps:
                self.frame_timer = 0
                
                if self.state == 'pulled':
                    if not self.pull_transitioned:
                        # Sequence 1 -> 12
                        self.frame_index += 1
                        if self.frame_index >= len(frames):
                            self.frame_index = 6 # Set to loop start
                            self.pull_transitioned = True
                    else:
                        # Loop 6 -> 12
                        self.frame_index += 1
                        if self.frame_index >= len(frames):
                            self.frame_index = 6
                elif self.state == 'releasing':
                    if self.release_phase == 1:
                        self.frame_index += 1
                        if self.frame_index >= len(frames):
                            self.frame_index = len(frames) - 1 # Hold last frame
                            self.release_phase = 2 # Start returning
                else:
                    # Normal rest animation
                    self.frame_index = (self.frame_index + 1) % len(frames)
                    
                self.texture = frames[self.frame_index]
        
        # 2. Sway (Fluid Movement)
        # Mouse rotation sway
        mx, my = mouse.velocity[0], mouse.velocity[1]
        if math.isnan(mx) or math.isnan(my): mx, my = 0, 0
        
        target_x = -mx * self.sway_amount * 5
        target_y = -my * self.sway_amount * 5
        
        # Safety for dt and position
        t = clamp(dt * self.sway_speed, 0, 1)
        if math.isnan(t): t = 0
        
        if self.state == 'pulled':
            target_y += 0.35 # Adjusted lift for better visibility balance
            
        self.x = lerp(self.x, self.base_pos.x + target_x, t)
        self.y = lerp(self.y, self.base_pos.y + target_y, t)

        # Added: Rotation sway + State-based tilt
        target_rotation_z = mx * 20
        target_rotation_x = 30 - my * 10
        
        if self.state == 'pulled' or (self.state == 'releasing' and self.release_phase == 1):
            target_rotation_x = 60 # Lean forward (Pointing)
        
        # If releasing Phase 2, we let it naturally lerp back to default (30)
        # We also need a way to end the 'releasing' state
        if self.state == 'releasing' and self.release_phase == 2:
            # Check if rotation/position is close enough to rest
            if abs(self.rotation_x - 30) < 1 and abs(self.y - self.base_pos.y) < 0.05:
                self.state = 'rest'
                self.frame_index = 0
                self.frame_timer = 0

        self.rotation_z = lerp(self.rotation_z, target_rotation_z, t)
        self.rotation_x = lerp(self.rotation_x, target_rotation_x, t)

        # 3. Bobbing & Floating Effect
        is_moving = any([held_keys['w'], held_keys['a'], held_keys['s'], held_keys['d'],
                         held_keys['up arrow'], held_keys['down arrow'], held_keys['left arrow'], held_keys['right arrow']])
        
        # Idle Floating (Breathing effect)
        float_x = math.sin(time.time() * 1.5) * 0.02
        float_y = math.cos(time.time() * 2.5) * 0.02
        
        # 4. Jump/Falling Sway
        jump_offset = clamp(player.air_time * 5, 0, 0.4)
        target_y = self.base_pos.y + target_y - jump_offset + float_y
        target_x = self.base_pos.x + target_x + float_x
        
        self.x = lerp(self.x, target_x, dt * self.sway_speed)
        self.y = lerp(self.y, target_y, dt * self.sway_speed)

        if is_moving and player.grounded:
            self.bob_timer += dt * self.bob_speed * (1.5 if getattr(player, 'sprinting', False) else 1.0)
            self.x += math.cos(self.bob_timer) * self.bob_amount * 0.2
            self.y += math.sin(self.bob_timer * 2) * self.bob_amount * 0.4
        else:
            self.bob_timer = lerp(self.bob_timer, 0, dt * 5)

class TeleHand(Entity):
    def __init__(self, **kwargs):
        super().__init__(
            parent=camera,
            model='quad',
            scale=1.1,
            position=(-0.4, -0.9, 1.1),
            rotation=(20, -10, 0),
            origin=(0, -0.5),
            unlit=True,
            **kwargs
        )
        self.folder_path = 'assets/left_hand/bow_hold'
        self.frames = []
        self.load_frames()
        
        self.fps = 18
        self.frame_timer = 0
        self.frame_index = 0
        
        # Sway settings
        self.sway_amount = 0.02
        self.sway_speed = 4
        self.base_pos = self.position
        
        self.bob_timer = 0
        self.bob_amount = 0.05
        self.bob_speed = 10

    def load_frames(self):
        if not os.path.exists(self.folder_path):
            return
        files = sorted([f for f in os.listdir(self.folder_path) if f.endswith('.png')],
                      key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
        for f in files:
            t = load_texture(os.path.join(self.folder_path, f))
            if t: self.frames.append(t)
        if self.frames:
            self.texture = self.frames[0]

    def update(self):
        dt = time.dt
        if math.isnan(dt): dt = 0.016
        dt = min(dt, 1 / 20)   # a long hitch must not make the lerps overshoot and blow up
        
        # Self-healing position guards
        if hasattr(self, 'x') and (math.isnan(self.x) or math.isnan(self.y) or math.isnan(self.z)):
            self.position = self.base_pos
            self.rotation = (20, -10, 0)

        # 1. Animation
        if self.frames:
            self.frame_timer += dt
            if self.frame_timer >= 1.0 / self.fps:
                self.frame_timer = 0
                self.frame_index = (self.frame_index + 1) % len(self.frames)
                self.texture = self.frames[self.frame_index]
        
        # 2. Sway (Fluid Movement)
        mx, my = mouse.velocity[0], mouse.velocity[1]
        if math.isnan(mx) or math.isnan(my): mx, my = 0, 0
        
        target_x_sway = -mx * self.sway_amount * 5
        target_y_sway = -my * self.sway_amount * 5
        
        # 2.5 State-based Retraction
        target_z = 1.1
        pull_input = (held_keys['right mouse'] or held_keys['left shift'] or held_keys['right shift']) and (arms is None or arms.bow_ready())
        # Stay retracted during release Phase 1
        is_releasing = False
        if 'doomstring' in globals() or 'doomstring' in locals():
            try:
                if doomstring.state == 'releasing' and doomstring.release_phase == 1:
                    is_releasing = True
            except: pass

        if pull_input or is_releasing:
            target_z = 0.4 # Pull hand much closer to camera (retraction)
            
        self.z = lerp(self.z, target_z, dt * 5)

        # 3. Bobbing & Floating Effect
        is_moving = any([held_keys['w'], held_keys['a'], held_keys['s'], held_keys['d'],
                         held_keys['up arrow'], held_keys['down arrow'], held_keys['left arrow'], held_keys['right arrow']])
        
        # Idle Floating (Breathing effect)
        float_x = math.sin(time.time() * 1.5) * 0.02
        float_y = math.cos(time.time() * 2.5) * 0.02
        
        # 4. Jump/Falling Sway
        jump_offset = clamp(player.air_time * 5, 0, 0.4)
        
        target_y = self.base_pos.y + target_y_sway - jump_offset + float_y
        target_x = self.base_pos.x + target_x_sway + float_x
        
        t = clamp(dt * self.sway_speed, 0, 1)
        if math.isnan(t): t = 0
        
        self.x = lerp(self.x, target_x, t)
        self.y = lerp(self.y, target_y, t)

        # Rotation sway
        target_rotation_z = mx * 20 - 10
        target_rotation_x = 20 - my * 10
        self.rotation_z = lerp(self.rotation_z, target_rotation_z, t)
        self.rotation_x = lerp(self.rotation_x, target_rotation_x, t)

        if is_moving and player.grounded:
            self.bob_timer += dt * self.bob_speed * (1.5 if getattr(player, 'sprinting', False) else 1.0)
            self.x += math.cos(self.bob_timer) * self.bob_amount * 0.2
            self.y += math.sin(self.bob_timer * 2) * self.bob_amount * 0.4
        else:
            self.bob_timer = lerp(self.bob_timer, 0, dt * 5)

# --- 7.6. EFFECTS & PROJECTILES ---
class SonicBoom(Entity):
    def __init__(self, position, rotation, **kwargs):
        super().__init__(
            model='quad',
            texture=None,
            position=position,
            scale=5,
            unlit=True,
            **kwargs
        )
        self.world_rotation = rotation
        self.folder = 'assets/effects/sonicboom'
        self.frames = []
        self.load_frames()
        self.fps = 12
        self.frame_timer = 0
        self.frame_index = 0
        if self.frames:
            self.texture = self.frames[0]

    def load_frames(self):
        if not os.path.exists(self.folder): return
        files = sorted([f for f in os.listdir(self.folder) if f.endswith('.png')],
                      key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
        for f in files:
            t = load_texture(os.path.join(self.folder, f))
            if t: self.frames.append(t)

    def update(self):
        dt = time.dt
        if math.isnan(dt): dt = 0.016
        dt = min(dt, 1 / 20)   # a long hitch must not make the lerps overshoot and blow up
        
        if math.isnan(self.x) or math.isnan(self.y) or math.isnan(self.z):
            destroy(self)
            return

        if not self.frames:
            destroy(self)
            return

        self.frame_timer += time.dt
        if self.frame_timer >= 1.0 / self.fps:
            self.frame_timer = 0
            self.frame_index += 1
            if self.frame_index >= len(self.frames):
                destroy(self)
            else:
                self.texture = self.frames[self.frame_index]

class Arrow(Entity):
    def __init__(self, position, rotation, **kwargs):
        super().__init__(
            model='cube', # Simple programmatic arrow
            color=color.white,
            scale=(0.05, 0.05, 1.5),
            position=position,
            **kwargs
        )
        self.world_rotation = rotation
        self.speed = 150
        self.distance = 0
        self.booms_spawned = 0
        self.max_booms = 5
        self.boom_interval = 10
        self.lifetime = 2.0
        
        # Initial sonic boom at 0
        self.spawn_boom()

    def spawn_boom(self):
        SonicBoom(position=self.world_position, rotation=self.world_rotation)
        self.booms_spawned += 1

    def update(self):
        dt = time.dt
        if math.isnan(dt): dt = 0.016
        dt = min(dt, 1 / 20)   # a long hitch must not make the lerps overshoot and blow up
        
        if math.isnan(self.x) or math.isnan(self.y) or math.isnan(self.z):
            destroy(self)
            return
            
        move_step = self.forward * self.speed * dt
        prev = self.world_position
        self.position += move_step
        self.distance += move_step.length()
        cur = self.world_position
        if story.arrow_hit(prev, cur):
            destroy(self)
            return
        for gl in gloomers:
            if gl.is_alive and gl.enabled and gl.die_t is None:
                g_ = get_mesh_height(gl.x, gl.z)
                hp_ = segment_hits(prev, cur, gl.x, gl.z, 1.7, g_ - 0.5, g_ + 3.6)
                if hp_ is not None:
                    gl.hit(cur - prev, hp_)
                    destroy(self)
                    return
        
        # Sequential sonic booms
        if self.booms_spawned < self.max_booms:
            if self.distance >= self.booms_spawned * self.boom_interval:
                self.spawn_boom()

        self.lifetime -= dt
        if self.lifetime <= 0:
            destroy(self)

# --- 7.5. WINDOW CONTROLS UI ---

# --- 8. CHUNK SYSTEM ---
class Chunk:
    def __init__(self):
        self.entities = []
        self.active = False

class ChunkManager(Entity):
    """Enables only the chunks around the player and drives the entities in them.

    Entities with `tick_only = True` (static animated sprites) are advanced at a fixed
    animation rate instead of every frame, and are skipped while far behind the camera.
    Everything else (roaming Onibi, Gloomers) is updated every frame."""
    def __init__(self, chunk_size=30, map_size=300, radius=2, tick_rate=14):
        super().__init__()
        self.radius = radius
        self.chunk_size = chunk_size
        self.grid_size = int(map_size / chunk_size) + 2 
        self.offset = map_size / 2
        self.chunks = {}
        self.active_chunks = []
        self.frame_list = []     # updated every frame
        self.tick_list = []      # updated at tick_rate
        self.tick_interval = 1.0 / tick_rate
        self.tick_acc = 0.0
        self.last_player_chunk = (9999, 9999)

    def add_entity(self, entity):
        cx = int((entity.x + self.offset) / self.chunk_size)
        cz = int((entity.z + self.offset) / self.chunk_size)
        if (cx, cz) not in self.chunks:
            self.chunks[(cx, cz)] = Chunk()
        self.chunks[(cx, cz)].entities.append(entity)
        entity.is_alive = getattr(entity, 'is_alive', True)
        entity.ignore = True   # driven via manual_update(); skip Ursina's update scan
        entity.enabled = False 

    def update(self):
        if not player: return

        px = int((player.x + self.offset) / self.chunk_size)
        pz = int((player.z + self.offset) / self.chunk_size)
        
        current_chunk_coord = (px, pz)
        
        if current_chunk_coord != self.last_player_chunk:
            self.last_player_chunk = current_chunk_coord

            radius = self.radius
            new_chunks = []
            for x in range(px - radius, px + radius + 1):
                for z in range(pz - radius, pz + radius + 1):
                    chunk = self.chunks.get((x, z))
                    if chunk is not None:
                        new_chunks.append(chunk)
            new_set = set(map(id, new_chunks))
            old_set = set(map(id, self.active_chunks))

            # Only touch chunks that actually changed (toggling enabled is expensive)
            for chunk in self.active_chunks:
                if id(chunk) not in new_set:
                    chunk.active = False
                    for e in chunk.entities:
                        if not e.is_alive: continue
                        try: e.enabled = False
                        except: pass
            for chunk in new_chunks:
                if id(chunk) not in old_set:
                    chunk.active = True
                    for e in chunk.entities:
                        if not e.is_alive: continue
                        try: e.enabled = True
                        except: pass

            self.active_chunks = new_chunks
            self.frame_list = []
            self.tick_list = []
            for chunk in new_chunks:
                for e in chunk.entities:
                    if not e.is_alive: continue
                    (self.tick_list if getattr(e, 'tick_only', False) else self.frame_list).append(e)

        dt = time.dt
        ppos = player.position

        for e in self.frame_list:
            if e.is_alive:
                e.manual_update(dt, ppos)

        # Fixed-rate animation tick for static sprites
        if self.tick_list:
            self.tick_acc += dt
            if self.tick_acc >= self.tick_interval:
                self.tick_acc -= self.tick_interval
                if self.tick_acc > self.tick_interval:   # long hitch: don't try to catch up
                    self.tick_acc = 0.0
                ang = math.radians(player.rotation_y)
                fx, fz = math.sin(ang), math.cos(ang)
                ppx, ppz = ppos.x, ppos.z
                tdt = self.tick_interval
                for e in self.tick_list:
                    # skip sprites well behind the camera (can't be seen)
                    if (e._px - ppx) * fx + (e._pz - ppz) * fz < -8:
                        continue
                    e.manual_update(tdt, ppos)

chunk_manager = ChunkManager(chunk_size=30, map_size=300)
# Grass is by far the most numerous sprite and is fully swallowed by the fog beyond ~50 units,
# so it uses finer cells and a tighter radius (7x7 cells of 15 => always >= 45 units drawn).
grass_manager = ChunkManager(chunk_size=15, map_size=300, radius=3)


# --- 7. GROUND & TERRAIN ---
subdivisions = 100
ground_scale = 300
cell_size = ground_scale / subdivisions 

height_grid = [[0 for _ in range(subdivisions + 1)] for _ in range(subdivisions + 1)]

# --- World layout (Stage 1: The Valley) ---
VALLEY_R    = 121            # how far from the centre the player may walk
CLIFF_R     = 127            # radius of the cliff ring
WATER_Y     = -1.2           # sea level
TEMPLE_C    = (0, 92)        # temple centre (x, z) - behind the player's start
TEMPLE_Y    = 3.5            # height of the flattened temple terrace
SPAWN_POS   = (0, -4)        # where the player wakes (by the dead campfire)
CAMPFIRE_POS = (0, 1.5)
STONE_POS   = [(-72, 22), (78, 38), (34, -44)]   # the three Lantern Stones

def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)

def land_factor(z):
    """1 on land, 0 over the open sea (the -Z end of the valley)."""
    return smoothstep(-80, -55, z)

def get_math_height(x, z):
    h = 0
    h += math.sin(x * 0.05) * 2.0
    h += math.cos(z * 0.05) * 2.0
    h += math.sin(x * 0.2 + z * 0.1) * 0.8 
    h += math.sin(x * 0.5) * math.cos(z * 0.5) * 0.5
    # soften the hollows so no inland dip drops below sea level
    if h < 1.0:
        h = 1.0 + (h - 1.0) * 0.25
    # valley rim rising into the cliffs (not on the sea side)
    rim = smoothstep(108, 140, math.hypot(x, z))
    h += rim * rim * 9 * land_factor(z)
    # flat terrace under the temple
    w = 1 - smoothstep(24, 36, math.hypot(x - TEMPLE_C[0], z - TEMPLE_C[1]))
    h = h * (1 - w) + TEMPLE_Y * w
    # sea basin
    s = 1 - smoothstep(-90, -62, z)
    h = h * (1 - s) - 8 * s
    return h

ground_model = Plane(subdivisions=(subdivisions, subdivisions))

if hasattr(ground_model, 'vertices'):
    new_verts = []
    
    for v in ground_model.vertices:
        lx, lz = v[0], v[2]
        ix = int(round((lx + 0.5) * subdivisions))
        iz = int(round((lz + 0.5) * subdivisions))
        
        wx = lx * ground_scale
        wz = lz * ground_scale
        
        y = get_math_height(wx, wz)
        
        if 0 <= ix <= subdivisions and 0 <= iz <= subdivisions:
             height_grid[ix][iz] = y
        
        new_verts.append((lx, y, lz))
        
    ground_model.vertices = new_verts
    ground_model.generate() 

ground = Entity(
    model=ground_model,
    scale=(ground_scale, 1, ground_scale),
    texture='assets/ground_ash.jpg',
    texture_scale=(50, 50), 
    color=color.rgb(5, 5, 5)
    # NOTE: no mesh collider -- ground height is looked up analytically via
    # get_mesh_height() (a 20k-triangle mesh collider cost ~7 raycasts/frame).
)

def get_mesh_height(x, z):
    gx = (x + ground_scale/2) / cell_size
    gz = (z + ground_scale/2) / cell_size
    ix = int(gx)
    iz = int(gz)
    
    if ix < 0 or ix >= subdivisions or iz < 0 or iz >= subdivisions:
        return get_math_height(x, z)
        
    rx = gx - ix
    rz = gz - iz
    
    h00 = height_grid[ix][iz]
    h10 = height_grid[ix+1][iz]
    h01 = height_grid[ix][iz+1]
    h11 = height_grid[ix+1][iz+1]
    
    h_bottom = h00 * (1-rx) + h10 * rx
    h_top = h01 * (1-rx) + h11 * rx
    h = h_bottom * (1-rz) + h_top * rz
    
    return h

def find_shore_z(x, z_start=-40, z_end=-130):
    """First z (walking toward the sea) where the ground dips under the water."""
    z = z_start
    while z > z_end:
        if get_mesh_height(x, z) < WATER_Y:
            return z
        z -= 0.5
    return None

SHORE_Z = find_shore_z(0)                     # where the pier starts
PIER_X_HALF = 1.8
PIER_START = SHORE_Z + 4
PIER_END = SHORE_Z - 24
PIER_DECK_Y = WATER_Y + 1.1
PATH_Z0, PATH_Z1 = SHORE_Z + 6, TEMPLE_C[1] - 16   # lantern path: shore -> temple gate

def path_x(z):
    """The winding lantern path from the temple gate down to the pier."""
    t = (z - PATH_Z0) / (PATH_Z1 - PATH_Z0)
    return math.sin(t * math.pi * 1.5) * 7

def on_pier(x, z):
    return abs(x) <= PIER_X_HALF and PIER_END <= z <= PIER_START

def get_walk_height(x, z):
    h = get_mesh_height(x, z)
    if on_pier(x, z):
        return max(h, PIER_DECK_Y)
    return h

def walkable(x, z):
    if on_pier(x, z):
        return True
    if math.hypot(x, z) > VALLEY_R:
        return False
    return get_mesh_height(x, z) >= WATER_Y - 0.4   # you can wet your boots, not swim

def clear_for_trees(x, z):
    if math.hypot(x, z) > 112 or z < SHORE_Z + 8:
        return False
    if math.hypot(x - TEMPLE_C[0], z - TEMPLE_C[1]) < 34:
        return False
    if math.hypot(x - SPAWN_POS[0], z - SPAWN_POS[1]) < 16:
        return False
    for sx, sz in STONE_POS:
        if math.hypot(x - sx, z - sz) < 9:
            return False
    if PATH_Z0 - 4 < z < PATH_Z1 + 4 and abs(x - path_x(z)) < 5:
        return False
    return True

def clear_for_grass(x, z):
    if math.hypot(x, z) > 120 or get_mesh_height(x, z) < WATER_Y + 0.3:
        return False
    if math.hypot(x - TEMPLE_C[0], z - TEMPLE_C[1]) < 26:
        return False
    if PATH_Z0 - 4 < z < PATH_Z1 + 4 and abs(x - path_x(z)) < 1.6:
        return False
    return True


# --- 8. SKY GENERATION ---
Sky(color=color.black)
# Stars and the eclipse are parented to a root that follows the player (like a sky dome),
# so the eclipse always hangs over the temple end and never slides behind you.
sky_root = Entity()

# Eclipse
eclipse_pos = (0, 40, 50) 
eclipse_entity = SkySprite(
    folder_path='assets/eclipse',
    fps=12,
    parent=sky_root,
    position=eclipse_pos, 
    scale=45.0, 
    color=color.gray, 
    z=50 
)
eclipse_entity.unlit = True
eclipse_entity.set_fog_off()

# Stars - Bigger and Gray
star_folder = 'assets/star'
if os.path.exists(star_folder):
    for i in range(800): 
        theta = random.uniform(0, 2*math.pi)
        
        vec = Vec3(random.uniform(-1,1), random.uniform(0,1), random.uniform(-1,1)).normalized()
        
        if random.random() < 0.3: 
             vec.z = abs(vec.z) + 0.2
             vec = vec.normalized()
        
        r = random.uniform(80, 140)
        pos = vec * r
        pos.y = abs(pos.y) + 20
        
        SkySprite(
            folder_path=star_folder,
            parent=sky_root,
            fps=random.randint(8, 16),
            position=pos,
            scale=random.uniform(6.0, 10.0), 
            color=color.gray 
        )


# --- 9. FOREST GENERATION ---

tree_folders = [
    'assets/dead_tree_1', 'assets/dead_tree_2', 
    'assets/dead_tree_3', 'assets/dead_tree_4'
]
grass_folders = [
    'assets/dead_grass_1', 'assets/dead_grass_2', 'assets/dead_grass_3'
]

def create_forest():
    print("Generating Forest...")
    
    for i in range(750):
        rx = random.uniform(-140, 140)
        rz = random.uniform(-140, 140)
        if not clear_for_trees(rx, rz): continue
        y_pos = get_mesh_height(rx, rz)
        t_folder = random.choice(tree_folders)
        scale_y = random.uniform(7, 14)
        tree = AnimatedEnvSprite(
            folder_path=t_folder, ping_pong=True, fps=14,
            position=(rx, y_pos + scale_y * 0.2, rz), 
            scale=scale_y, color=color.rgb(70, 70, 70) 
        )
        tree.scale_x = scale_y * 0.8
        chunk_manager.add_entity(tree)
        
        # Rarely spawn Gloomer near tree
        if random.random() < 0.05 and math.hypot(rx - SPAWN_POS[0], rz - SPAWN_POS[1]) > 30:
            gx = rx + random.uniform(-3, 3)
            gz = rz + random.uniform(-3, 3)
            gy = get_mesh_height(gx, gz)
            gloomer = Gloomer(position=(gx, gy, gz))
            chunk_manager.add_entity(gloomer)
        
    for i in range(4000):
        rx = random.uniform(-145, 145)
        rz = random.uniform(-145, 145)
        if not clear_for_grass(rx, rz): continue
        y_pos = get_mesh_height(rx, rz)
        g_folder = random.choice(grass_folders)
        scale = random.uniform(2.0, 3.5)
        grass = AnimatedEnvSprite(
            folder_path=g_folder, ping_pong=False, fps=14,
            position=(rx, y_pos + scale * 0.3, rz), 
            scale=scale, color=color.rgb(40, 40, 40)
        )
        grass_manager.add_entity(grass)

create_forest()

# --- 10. SPAWN ONIBI ---
def spawn_onibis():
    # One small group hovers near each Lantern Stone (they are guides), the rest wander.
    centres = [(sx + 5, sz + 5, 12) for sx, sz in STONE_POS]
    while len(centres) < 8:
        angle = random.uniform(0, 2*math.pi)
        dist = random.uniform(45, 105)
        cx, cz = math.cos(angle) * dist, math.sin(angle) * dist
        if cz > SHORE_Z + 10:
            centres.append((cx, cz, 40))
    for cx, cz, roam in centres:
        
        cy = get_mesh_height(cx, cz)
        
        # Spawn group of 3-4
        count = random.randint(3, 4)
        for j in range(count):
            ox = cx + random.uniform(-5, 5)
            oz = cz + random.uniform(-5, 5)
            oy = get_mesh_height(ox, oz) + random.uniform(3, 6)
            
            oni = Onibi(position=(ox, oy, oz))
            oni.roam_radius = roam
            oni.target_pos = oni.pick_target()
            chunk_manager.add_entity(oni)

spawn_onibis()


# --- 11. PLAYER & NPC ---
class TerrainFPC(FirstPersonController):
    """FirstPersonController whose ground check uses the height-grid instead of
    raycasting against a huge mesh collider. Movement/jump/gravity feel is the
    same as the stock controller."""
    def update(self):
        if not self.look_locked:
            self.rotation_y += mouse.velocity[0] * self.mouse_sensitivity[1]
            self.camera_pivot.rotation_x -= mouse.velocity[1] * self.mouse_sensitivity[0]
            self.camera_pivot.rotation_x = clamp(self.camera_pivot.rotation_x, -90, 90)

        fwd = (held_keys['w'] or held_keys['up arrow']) - (held_keys['s'] or held_keys['down arrow'])
        side = (held_keys['d'] or held_keys['right arrow']) - (held_keys['a'] or held_keys['left arrow'])
        self.direction = Vec3(self.forward * fwd + self.right * side).normalized()
        # sprint lasts while forward stays held; drawing the bow or backing off ends it
        if fwd <= 0 or held_keys['right mouse'] or self.controls_locked:
            self.sprinting = False

        if self.direction != Vec3(0, 0, 0) and not self.controls_locked:
            # Wall checks only matter while moving (temple walls, the gate, gloomers)
            feet_ray = raycast(self.position + Vec3(0, 0.5, 0), self.direction, traverse_target=self.traverse_target, ignore=self.ignore_list, distance=.5)
            head_ray = raycast(self.position + Vec3(0, self.height - .1, 0), self.direction, traverse_target=self.traverse_target, ignore=self.ignore_list, distance=.5)
            if not feet_ray.hit and not head_ray.hit:
                step = self.direction * time.dt * self.speed * (1.75 if self.sprinting else 1.0)
                x0, z0 = self.x, self.z
                # slide along the valley edge / shoreline instead of stopping dead
                if walkable(x0 + step.x, z0 + step.z):
                    self.x, self.z = x0 + step.x, z0 + step.z
                elif walkable(x0 + step.x, z0):
                    self.x = x0 + step.x
                elif walkable(x0, z0 + step.z):
                    self.z = z0 + step.z

        if self.gravity:
            ground_y = get_walk_height(self.x, self.z)
            dist = self.y + self.height - ground_y
            if dist <= self.height + .1:
                if not self.grounded:
                    self.land()
                self.grounded = True
                if ground_y - self.y < .5:
                    self.y = ground_y
                return
            else:
                self.grounded = False
            self.y -= min(self.air_time, dist - .05) * time.dt * 100
            self.air_time += time.dt * .25 * self.gravity

TerrainFPC.controls_locked = False
TerrainFPC.look_locked = False
TerrainFPC.sprinting = False
TerrainFPC._last_fwd_tap = -1.0

def _fpc_input(self, key):
    """Double-tap W (or Up) to sprint."""
    if key in ('w', 'up arrow') and not self.controls_locked:
        now = time.time()
        if now - self._last_fwd_tap < 0.3:
            self.sprinting = True
        self._last_fwd_tap = now
    FirstPersonController.input(self, key)
TerrainFPC.input = _fpc_input
player = TerrainFPC(model='cube', color=color.clear, speed=8, origin_y=-0.5)
player.cursor.visible = False
player.gravity = 0.5 
player.position = (SPAWN_POS[0], get_mesh_height(*SPAWN_POS) + 0.5, SPAWN_POS[1])
player.rotation_y = 0   # facing the temple and the eclipse; the sea is behind you

AmbientLight(color=color.rgb(5, 5, 5)) 
lantern = PointLight(parent=player, position=(0, 2, 0), range=30, color=color.rgb(255, 230, 200))

doomstring = Doomstring()
hand = TeleHand()

# --- DISTANCE GATES ---
# The black exponential fog (density 0.05) leaves < 1/255 of a dark sprite visible beyond ~95 units,
# so far-away static scenery is switched off entirely (saves a draw call per hidden piece).
GATE_VIEW_DIST = 95

class DistanceGate(Entity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.groups = []
        self.timer = 0.0

    def add(self, cx, cz, radius, entities):
        g = {'cx': cx, 'cz': cz, 'r2': (radius + GATE_VIEW_DIST) ** 2, 'ents': entities, 'on': True}
        self.groups.append(g)
        return g

    def refresh(self):
        px, pz = player.x, player.z
        for g in self.groups:
            dx = px - g['cx']; dz = pz - g['cz']
            on = dx * dx + dz * dz <= g['r2']
            if on != g['on']:
                g['on'] = on
                for e in g['ents']:
                    e.enabled = on

    def update(self):
        self.timer -= time.dt
        if self.timer <= 0:
            self.timer = 0.25
            self.refresh()

distance_gate = DistanceGate()

# --- 11b. ASSET HELPERS & ANIMATED PROPS ---
_frame_cache = {}

def load_anim_frames(folder):
    if folder in _frame_cache:
        return _frame_cache[folder]
    frames = []
    if not os.path.isdir(folder) and os.path.isfile(folder + '.png'):    # a single still image
        t = load_texture(folder + '.png')
        _frame_cache[folder] = [t] if t else []
        return _frame_cache[folder]
    if os.path.exists(folder):
        files = sorted([f for f in os.listdir(folder) if f.endswith('.png')],
                      key=lambda x: int(''.join(filter(str.isdigit, x)) or 0))
        for f in files:
            t = load_texture(os.path.join(folder, f))
            if t: frames.append(t)
    _frame_cache[folder] = frames
    return frames

props = []

class Prop(Entity):
    """Unlit sprite (billboard by default) whose animation is driven by PropAnimator.
    Sprites are drawn on a 144px canvas with their base ~8px above the bottom edge;
    `ground` places that base on the given height."""
    def __init__(self, folder=None, fps=10, loop=True, ground=None, billboard=True, **kwargs):
        super().__init__(model='quad', billboard=billboard, double_sided=not billboard, unlit=True, **kwargs)
        binary_alpha(self)
        if billboard:
            upright(self)
        self.raw, self.fps, self.loop, self.t, self.i, self.on_done = [], fps, loop, 0.0, 0, None
        if ground is not None:
            self.y = ground + self.scale_y * (0.5 - 8 / 144)
        if folder:
            self.play(folder, fps, loop)
        props.append(self)

    def play(self, folder, fps=None, loop=True, on_done=None):
        self.raw = [t._texture for t in load_anim_frames(folder)]
        self.fps = fps or self.fps
        self.loop, self.on_done, self.t, self.i = loop, on_done, 0.0, 0
        if self.raw:
            self.model.setTexture(self.raw[0], 1)

class PropAnimator(Entity):
    def update(self):
        dt = time.dt
        for p in props:
            if len(p.raw) < 2 or not p.enabled:
                continue
            p.t += dt
            if p.t >= 1.0 / p.fps:
                p.t = 0.0
                if p.i + 1 < len(p.raw):
                    p.i += 1
                elif p.loop:
                    p.i = 0
                else:
                    if p.on_done:
                        cb, p.on_done = p.on_done, None
                        cb()
                    continue
                p.model.setTexture(p.raw[p.i], 1)

PropAnimator()

def strip_mesh(rows):
    """Build one textured mesh from a list of strips; each strip is a list of
    (bottom Vec3, top Vec3, u, v_bottom, v_top) columns. One draw call for the lot."""
    verts, tris, uvs = [], [], []
    for strip in rows:
        for i, (b, t, u, vb, vt) in enumerate(strip):
            verts += [b, t]
            uvs += [(u, vb), (u, vt)]
            if i:
                k = len(verts) - 4
                tris += [k, k + 2, k + 1, k + 1, k + 2, k + 3]
    return Mesh(vertices=verts, triangles=tris, uvs=uvs)

# --- 11c. CLIFFS (ring of rock walls around the valley, open toward the sea) ---
CLIFF_LIGHT = Vec3(0.35, 0.8, 0.5).normalized()      # the eclipse corona, high over the temple

def cliff_relief(a, f):
    """Bulges, ledges and gullies on the rock face; f = 0 at the foot, 1 at the top."""
    r = (2.4 * math.sin(a * 29 + f * 4.1) + 1.7 * math.sin(a * 13 - f * 6.3 + 1)
         + 1.1 * math.sin(a * 61 + f * 9) + 0.8 * math.sin(a * 97 - f * 3))
    r += 1.6 * max(0.0, math.sin(f * math.pi * 3 + a * 5)) ** 6       # jutting ledges
    return r + f * 3.0                                                 # the face leans back as it rises

def build_cliffs():
    faces = load_anim_frames('assets/cliff/face')
    tops = load_anim_frames('assets/cliff/top')
    vines_tex = load_anim_frames('assets/cliff/vines')
    segs, rows = 200, 7
    layers = [(0, 1.0, 1.0), (8, 1.4, 0.55)]          # radius offset, height scale, brightness
    for li, (r_off, h_scale, bright) in enumerate(layers):
        cols = []
        for i in range(segs + 1):
            a = i / segs * 2 * math.pi
            r0 = CLIFF_R + r_off + 3 * math.sin(a * 7) + 2 * math.sin(a * 13 + 1)
            x0, z0 = math.cos(a) * r0, math.sin(a) * r0
            land = land_factor(z0)
            if land < 0.04:
                cols.append(None)
                continue
            taper = smoothstep(0.04, 0.5, land)
            base = min(get_mesh_height(x0, z0), get_math_height(x0, z0)) - 3
            if land < 0.5:
                base = min(base, WATER_Y - 3)
            hgt = (26 + 6 * math.sin(a * 5) + 4 * math.sin(a * 11 + 2)) * h_scale * taper + 2
            pts = []
            for j in range(rows + 1):
                f = j / rows
                rr = r0 + cliff_relief(a + li, f) * (0.4 + 0.6 * taper)
                pts.append(Vec3(math.cos(a) * rr, base + (4 + hgt) * f, math.sin(a) * rr))
            cols.append((a, base, pts))
        # rock faces: flat-shaded facets, one mesh per texture variant
        meshes = [dict(v=[], t=[], uv=[], c=[]) for _ in (faces or [None])]
        u_at = [0.0] * (segs + 1)
        for i in range(1, segs + 1):
            if cols[i] and cols[i - 1]:
                u_at[i] = u_at[i - 1] + (cols[i][2][0] - cols[i - 1][2][0]).length() / 6.0
        for i in range(segs):
            A, B = cols[i], cols[i + 1]
            if not A or not B:
                continue
            m = meshes[(i // 10) % len(meshes)]
            for j in range(rows):
                quad = [(A, j, u_at[i]), (B, j, u_at[i + 1]), (B, j + 1, u_at[i + 1]), (A, j + 1, u_at[i])]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    p = [quad[k][0][2][quad[k][1]] for k in tri]
                    nrm = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
                    if nrm.x * -p[0].x + nrm.z * -p[0].z < 0:
                        nrm = -nrm                                # face the valley
                    lam = max(0.0, nrm.dot(CLIFF_LIGHT))
                    fmid = (quad[tri[0]][1] + quad[tri[1]][1] + quad[tri[2]][1]) / (3 * rows)
                    sh = min(1.0, (0.45 + 0.75 * lam) * (0.6 + 0.4 * fmid) * bright)
                    col = color.rgb(sh, sh, sh * 1.02)
                    for k in tri:
                        col_, j_, u_ = quad[k]
                        pt = col_[2][j_]
                        m['v'].append(pt)
                        m['uv'].append((u_, (pt.y - col_[1]) / 12.0))
                        m['c'].append(col)
                        m['t'].append(len(m['v']) - 1)
        for ti, m in enumerate(meshes):
            if m['v']:
                Entity(model=Mesh(vertices=m['v'], triangles=m['t'], uvs=m['uv'], colors=m['c']),
                       texture=faces[ti] if faces else None, double_sided=True, unlit=True)
        # crest silhouette + patches of dead vines spilling over the lip (inner layer)
        crest, curtain, cur, curv = [], [], None, None
        for i in range(segs + 1):
            c = cols[i]
            if not c:
                cur = curv = None
                continue
            a, base, pts = c
            tp = pts[-1]
            if cur is None:
                cur = []
                crest.append(cur)
            cur.append((tp + Vec3(0, -1.5, 0), tp + Vec3(0, 6, 0), u_at[i], 0, 1))
            patch = math.sin(a * 7) + math.sin(a * 17 + 2) > 0.2
            if li == 0 and patch:
                k = 0.985
                lip = Vec3(tp.x * k, tp.y - 0.4, tp.z * k)
                if curv is None:
                    curv = []
                    curtain.append(curv)
                curv.append((lip + Vec3(0, -12, 0), lip, u_at[i] * 1.5, 0, 1))
            else:
                curv = None
        crest = [c for c in crest if len(c) > 1]
        if crest and tops:
            e = Entity(model=strip_mesh(crest), texture=tops[li % len(tops)], double_sided=True, unlit=True,
                       color=color.rgb(0.75 * bright, 0.75 * bright, 0.75 * bright))
            binary_alpha(e)
        curtain = [c for c in curtain if len(c) > 1]
        if curtain and vines_tex:
            e = Entity(model=strip_mesh(curtain), texture=vines_tex[0], double_sided=True, unlit=True)
            binary_alpha(e)

    # fallen rock gathered at the foot of the cliffs
    rng = random.Random(11)
    boulders = []
    a = 0.0
    while a < 2 * math.pi:
        a += rng.uniform(0.04, 0.09)
        rr = CLIFF_R - rng.uniform(1.5, 7)
        x, z = math.cos(a) * rr, math.sin(a) * rr
        if land_factor(z) < 0.5:
            continue
        sc = rng.uniform(3.5, 7.5)
        b = Prop(f'assets/cliff/boulder/{rng.randrange(3)}', scale=sc, position=(x, 0, z),
                 color=color.rgb32(200, 198, 194))
        b.y = get_mesh_height(x, z) - 0.3 + sc * (0.5 - 8 / 144)
        boulders.append(b)
    for k in range(0, len(boulders), 6):            # gate them in small groups by distance
        grp = boulders[k:k + 6]
        gx = sum(b.x for b in grp) / len(grp)
        gz = sum(b.z for b in grp) / len(grp)
        distance_gate.add(gx, gz, 10, grp)

build_cliffs()

# --- 11d. THE SEA, THE SHORE AND THE PIER (-Z end) ---
from panda3d.core import SamplerState, TextureStage

def shore_mesh(d0, d1, rows, lift, v_of, u_step=4.0, on_ground=True):
    """A grid that follows the real shoreline. d = distance from the waterline
    (negative = out to sea, positive = up the beach)."""
    runs, cur = [], None
    for i in range(-150, 151, 2):
        x = float(i)
        zs = find_shore_z(x, -45, -100)
        if zs is None or math.hypot(x, zs) > CLIFF_R - 3:
            cur = None
            continue
        if cur is None:
            cur = []
            runs.append(cur)
        cur.append((x, zs))
    verts, tris, uvs = [], [], []
    for run in runs:
        if len(run) < 2:
            continue
        u = 0.0
        start = len(verts)
        for ci, (x, zs) in enumerate(run):
            if ci:
                u += math.hypot(x - run[ci - 1][0], zs - run[ci - 1][1]) / u_step
            for k in range(rows + 1):
                d = d0 + (d1 - d0) * k / rows
                z = zs + d
                y = (max(get_mesh_height(x, z), WATER_Y) if on_ground else WATER_Y) + lift
                verts.append(Vec3(x, y, z))
                uvs.append((u, v_of(d)))
        for ci in range(len(run) - 1):
            for k in range(rows):
                a = start + ci * (rows + 1) + k
                b = a + rows + 1
                tris += [a, b, a + 1, a + 1, b, b + 1]
    return Mesh(vertices=verts, triangles=tris, uvs=uvs)

def border_wrap_v(tex):
    t = tex._texture
    t.setWrapV(SamplerState.WM_border_color)
    t.setBorderColor((0, 0, 0, 0))
    return t

SWASH_D0 = -2.6
SEA_PERIOD = 4.6                                     # seconds between incoming swells

def build_sea():
    sea_tex = load_anim_frames('assets/ocean/sea')
    water = Entity(model='plane', position=(0, WATER_Y, -175), scale=(520, 1, 240),
                   texture=sea_tex[0], texture_scale=(130, 60), color=color.rgb32(200, 205, 215), unlit=True)
    # dark, glossy wet sand where the waves have just been
    wet = Entity(model=shore_mesh(-0.4, 3.4, 4, 0.03, lambda d: (d + 0.4) / 3.8),
                 texture=load_texture('assets/ocean/wet_sand.png'), double_sided=True, unlit=True)
    binary_alpha(wet)
    # swells rolling in: a strip of repeating crest lines that scrolls toward the beach
    swell_tex = load_texture('assets/ocean/swell.png')
    swell = Entity(model=shore_mesh(-20, -1.2, 6, 0.03, lambda d: (d + 20) / 6.0, u_step=5.0, on_ground=False),
                   texture=swell_tex, double_sided=True, unlit=True)
    binary_alpha(swell)
    # swash: foam that runs up the sand and slides back (texture slides inside the strip)
    swash_frames = [border_wrap_v(t) for t in load_anim_frames('assets/ocean/swash')]
    swash = Entity(model=shore_mesh(SWASH_D0, 2.6, 6, 0.07, lambda d: (d - SWASH_D0) / 2.2, u_step=5.0),
                   texture=load_anim_frames('assets/ocean/swash')[0], double_sided=True, unlit=True)
    binary_alpha(swash)

    # pier: plank deck + posts down into the water
    wood = load_texture('assets/ocean/wood.png')
    length = PIER_START - PIER_END
    Entity(model='cube', texture=wood, color=color.rgb32(150, 140, 130), unlit=True,
           position=(0, PIER_DECK_Y - 0.15, (PIER_START + PIER_END) / 2),
           scale=(PIER_X_HALF * 2, 0.3, length), texture_scale=(1, length / 3))
    z = PIER_START - 1
    while z > PIER_END:
        for side in (-1, 1):
            Entity(model='cube', texture=wood, color=color.rgb32(110, 100, 95), unlit=True,
                   position=(side * (PIER_X_HALF - 0.2), WATER_Y - 0.5, z), scale=(0.35, 3.4, 0.35))
        z -= 4
    Entity(model='cube', texture=wood, color=color.rgb32(110, 100, 95), unlit=True,
           position=(PIER_X_HALF + 0.3, PIER_DECK_Y + 0.4, PIER_END + 1.5), scale=(0.4, 1.6, 0.4))
    boat = Prop(texture=load_texture('assets/ocean/boat.png'), billboard=False, scale=9,
                position=(PIER_X_HALF + 3.2, WATER_Y + 9 * (0.5 - 28 / 144) - 0.25, PIER_END + 3),
                rotation_y=90, color=color.rgb32(215, 210, 204))
    return {'water': water, 'water_frames': [t._texture for t in sea_tex], 'swell': swell,
            'swash': swash, 'swash_frames': swash_frames, 'boat': boat, 'boat_y': boat.y,
            't': 0.0, 'i': 0, 'clock': 0.0}

sea = build_sea()

def update_sea(dt):
    s = sea
    s['clock'] += dt
    t = s['clock']
    ts = TextureStage.getDefault()
    s['t'] += dt
    if s['t'] >= 1 / 8:
        s['t'] = 0.0
        s['i'] += 1
        s['water'].model.setTexture(s['water_frames'][s['i'] % len(s['water_frames'])], 1)
        s['swash'].model.setTexture(s['swash_frames'][s['i'] % len(s['swash_frames'])], 1)
    # the open water drifts slowly shoreward; the swell lines arrive once per period
    s['water'].model.setTexOffset(ts, 0, -t * 0.012)
    s['swell'].model.setTexOffset(ts, 0, -(t / SEA_PERIOD) % 1.0)
    # swash: rush up the beach (fast), hang, then slide back down and thin out
    p = (t / SEA_PERIOD + 0.15) % 1.0
    if p < 0.3:
        k = 1 - (1 - p / 0.3) ** 3
    elif p < 0.45:
        k = 1.0
    else:
        k = 1 - ((p - 0.45) / 0.55) ** 1.5
    s['swash'].model.setTexOffset(ts, 0, -(0.15 + 1.6 * k))
    g = 0.55 + 0.45 * (1.0 if p < 0.45 else max(0.0, 1 - (p - 0.45) / 0.45))
    s['swash'].color = color.rgb(g, g, g)
    s['boat'].y = s['boat_y'] + math.sin(t * 1.3) * 0.12

# --- 11e. THE SHRINE OF THE LANTERN KEEPERS (+Z end) ---
COLUMN_REF_H = 11.0          # the column texture's v spans this height (iron bands stay level)

def cylinder_mesh(radius, height, sides=14, broken=None, y0=0.0, v_scale=None, shade=1.0, cap=True):
    """Flat-shaded stone cylinder (vertex colours do the lighting, like the cliffs).
    broken: a random.Random -> jagged, snapped-off top."""
    v_scale = v_scale or COLUMN_REF_H
    tops = [height] * sides
    if broken is not None:
        tops = [height - broken.uniform(0, height * 0.22) for _ in range(sides)]
    verts, tris, uvs, cols = [], [], [], []
    def push(p, uv, c):
        verts.append(p); uvs.append(uv); cols.append(c); tris.append(len(verts) - 1)
    for k in range(sides):
        a0, a1 = k / sides * 2 * math.pi, (k + 1) / sides * 2 * math.pi
        n = Vec3(math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2))
        lam = max(0.0, n.dot(Vec3(CLIFF_LIGHT.x, 0, CLIFF_LIGHT.z).normalized()))
        sh = min(1.0, (0.5 + 0.5 * lam) * shade)
        c = color.rgb(sh, sh, sh)
        p00 = Vec3(math.cos(a0) * radius, y0, math.sin(a0) * radius)
        p10 = Vec3(math.cos(a1) * radius, y0, math.sin(a1) * radius)
        p01 = Vec3(math.cos(a0) * radius, y0 + tops[k], math.sin(a0) * radius)
        p11 = Vec3(math.cos(a1) * radius, y0 + tops[(k + 1) % sides], math.sin(a1) * radius)
        u0, u1 = k / sides * 2, (k + 1) / sides * 2
        for p_, uv in ((p00, (u0, y0 / v_scale)), (p10, (u1, y0 / v_scale)), (p11, (u1, (y0 + tops[(k + 1) % sides]) / v_scale)),
                       (p00, (u0, y0 / v_scale)), (p11, (u1, (y0 + tops[(k + 1) % sides]) / v_scale)), (p01, (u0, (y0 + tops[k]) / v_scale))):
            push(p_, uv, c)
        if cap:                                       # top: pale where it was snapped, flat if whole
            cc = color.rgb(0.95 * shade, 0.95 * shade, 0.93 * shade) if broken is None else color.rgb(0.85, 0.84, 0.8)
            ctr = Vec3(0, y0 + (sum(tops) / sides if broken is not None else height), 0)
            for p_ in (ctr, p11, p01):
                push(p_, (p_.x * 0.3, p_.z * 0.3), cc)
    return Mesh(vertices=verts, triangles=tris, uvs=uvs, colors=cols)

temple_parts = []

def build_temple():
    """A ruined shrine built from hand-drawn sprite panels (same art style as the props):
    wall panels with broken silhouettes, round billboard columns, a shrine-gate lintel."""
    cx, cz = TEMPLE_C
    ty = TEMPLE_Y
    rng = random.Random(7)
    floor_tex = load_texture('assets/temple/floor.png')

    def T(e):
        temple_parts.append(e)
        return e

    # ragged flagstone terrace (no square edge)
    n = 56
    ring = []
    for k in range(n):
        a = k / n * 2 * math.pi
        rr = 23 + 2.5 * math.sin(a * 5) + 1.5 * math.sin(a * 11 + 1) + rng.uniform(-1, 1)
        ring.append(Vec3(cx + math.cos(a) * rr, ty + 0.03, cz + math.sin(a) * rr))
    verts = [Vec3(cx, ty + 0.03, cz)] + ring
    tris = []
    for k in range(n):
        tris += [0, 1 + k, 1 + (k + 1) % n]
    uvs = [(v.x / 4, v.z / 4) for v in verts]
    T(Entity(model=Mesh(vertices=verts, triangles=tris, uvs=uvs), texture=floor_tex,
             color=color.rgb32(175, 170, 164), double_sided=True, unlit=True))

    long_w = load_anim_frames('assets/shrine/wall_long')
    short_w = load_anim_frames('assets/shrine/wall_short')
    half, wh, th = 11, 7, 1.2
    sz = cz - half
    gate_half = 2.6

    def wall(wx, wz, length, along_x, texs):
        T(Entity(position=(wx, ty + wh / 2, wz), collider='box',
                 scale=(length, wh, th) if along_x else (th, wh, length)))
        for side in (-1, 1):
            off = side * th / 2
            pos = (wx, ty + 4.35, wz + off) if along_x else (wx + off, ty + 4.35, wz)
            e = T(Entity(model='quad', texture=rng.choice(texs), position=pos, scale=(length, 9),
                         rotation_y=0 if along_x else 90, double_sided=True, unlit=True,
                         color=color.rgb32(225, 222, 216)))
            binary_alpha(e)

    wall(cx, cz + half, half * 2 + th, True, long_w)
    wall(cx - half, cz, half * 2, False, long_w)
    wall(cx + half, cz, half * 2, False, long_w)
    seg = half - gate_half
    for side in (-1, 1):
        wall(cx + side * (gate_half + seg / 2), sz, seg, True, short_w)

    col_tex = load_texture('assets/shrine/column_tex.png')

    def column(path, x, z, scale, collide=True):
        """A real round stone column (3D, so it seats into walls instead of slicing through
        them): plinth, shaft, capital - or a snapped stump with its fallen drums beside it."""
        broken = 'broken' in path
        r_ = 0.85 if scale < 12 else 1.0
        h = scale * (rng.uniform(0.3, 0.6) if broken else 0.9)
        T(Entity(model=cylinder_mesh(r_ * 1.45, 0.55, sides=12, shade=0.8), texture=col_tex,
                 position=(x, ty, z), unlit=True, double_sided=True))                        # plinth
        T(Entity(model=cylinder_mesh(r_, h, broken=rng if broken else None, y0=0.0), texture=col_tex,
                 position=(x, ty + 0.5, z), unlit=True, double_sided=True))                   # shaft
        if not broken:
            T(Entity(model=cylinder_mesh(r_ * 1.35, 0.7, sides=12, y0=0.0, shade=0.9), texture=col_tex,
                     position=(x, ty + 0.5 + h, z), unlit=True, double_sided=True))           # capital
        else:
            for k in range(rng.randint(1, 2)):                                               # fallen drums
                L = rng.uniform(1.6, 2.6)
                a = rng.uniform(0, 2 * math.pi)
                d_ = rng.uniform(2.2, 3.4)
                T(Entity(model=cylinder_mesh(r_ * 0.95, L, sides=12, y0=-L / 2), texture=col_tex,
                         position=(x + math.cos(a) * d_, ty + r_ * 0.95, z + math.sin(a) * d_),
                         rotation=(0, math.degrees(a) + rng.uniform(-30, 30), 90), unlit=True, double_sided=True))
        if collide:
            T(Entity(position=(x, ty + 3, z), scale=(r_ * 2, 6, r_ * 2), collider='box'))

    # corner columns hide the panel joins; two tall columns carry the gate lintel
    for (x, z) in ((cx - half, cz + half), (cx + half, cz + half), (cx - half, sz), (cx + half, sz)):
        column(f'assets/shrine/column_broken/{rng.randrange(3)}', x, z, rng.uniform(10, 12))
    for side in (-1, 1):
        column(f'assets/shrine/column/{rng.randrange(3)}', cx + side * (gate_half + 0.9), sz, 12.5)
    lintel = T(Entity(model='quad', texture=load_texture('assets/shrine/lintel.png'), double_sided=True,
                      position=(cx, ty + 11.0, sz), scale=(15, 4.3), unlit=True, color=color.white))
    binary_alpha(lintel)

    door_h = 10
    door = T(Entity(model='quad', texture=load_anim_frames('assets/temple/door')[0], double_sided=True,
                    position=(cx, ty + door_h / 2, sz), scale=(gate_half * 2, door_h), color=color.white,
                    unlit=True))
    door_block = T(Entity(position=(cx, ty + 4.5, sz), scale=(gate_half * 2, 9, 1.0),
                          collider='box'))

    # outer ring of columns, many fallen
    for i in range(12):
        a = i / 12 * 2 * math.pi + 0.13
        px, pz = cx + math.cos(a) * 18, cz + math.sin(a) * 18
        if pz < cz - 14 and abs(px - cx) < 7:
            continue
        if rng.random() < 0.45:
            column(f'assets/shrine/column_broken/{rng.randrange(3)}', px, pz, rng.uniform(8, 11))
            r_ = T(Prop(f'assets/shrine/rubble/{rng.randrange(3)}', scale=rng.uniform(4, 6),
                        position=(px + rng.uniform(-3, 3), 0, pz + rng.uniform(-3, 3)), color=color.white))
            r_.y = ty + r_.scale_y * (0.5 - 6 / 144)
        else:
            column(f'assets/shrine/column/{rng.randrange(3)}', px, pz, rng.uniform(10.5, 12.5))
    # rubble strewn over the terrace (outside the sanctum)
    placed = 0
    while placed < 12:
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(13, 23)
        x, z = cx + math.cos(a) * d, cz + math.sin(a) * d
        if abs(x - cx) < half + 2 and abs(z - cz) < half + 2:
            continue
        if z < cz - 13 and abs(x - cx) < 5:
            continue
        r_ = T(Prop(f'assets/shrine/rubble/{rng.randrange(3)}', scale=rng.uniform(3, 5.5),
                    position=(x, 0, z), color=color.white))
        r_.y = ty + r_.scale_y * (0.5 - 6 / 144)
        placed += 1

    # altar + the Keepers' brazier
    altar_pos = Vec3(cx, ty, cz + 3)
    T(Entity(position=(altar_pos.x, ty + 0.7, altar_pos.z), scale=(4, 1.4, 2.6),
             collider='box'))
    alt = T(Prop(None, texture=load_texture('assets/shrine/altar.png'), scale=5,
                 position=(altar_pos.x, ty + 5 * (0.5 - 6 / 144), altar_pos.z), color=color.white))
    brazier = Prop('assets/temple/brazier_cold', scale=5, position=(altar_pos.x, 0, altar_pos.z))
    brazier.y = ty + 1.22 + 5 * (0.5 - 8 / 144)
    temple_parts.append(brazier)

    # skull banners either side of the gate
    for side in (-1, 1):
        f = Prop('assets/skull_flag', fps=10, scale=9, position=(cx + side * 7, 0, sz - 2.5),
                 color=color.rgb32(200, 196, 190))
        f.y = ty + 9 * 0.45
        temple_parts.append(f)
    return {'door': door, 'door_block': door_block, 'altar': altar_pos, 'brazier': brazier, 'gate_z': sz,
            'door_y0': ty + door_h / 2, 'door_h': door_h}

temple = build_temple()
distance_gate.add(TEMPLE_C[0], TEMPLE_C[1], 30, temple_parts)

# --- 11f. THE VALLEY: campfire, Lantern Stones, the lantern path ---
campfire = Prop('assets/campfire', fps=6, scale=5, position=(CAMPFIRE_POS[0], 0, CAMPFIRE_POS[1]))
campfire.y = get_mesh_height(*CAMPFIRE_POS) + 5 * (0.5 - 8 / 144)

lantern_stones = []
for i, (sx, sz_) in enumerate(STONE_POS):
    st = Prop(f'assets/lantern_stone/{i}/dormant', scale=11, position=(sx, 0, sz_), color=color.white)
    st.y = get_mesh_height(sx, sz_) + 11 * (0.5 - 6 / 144)
    st.stone_index, st.rung = i, False
    lantern_stones.append(st)

path_lanterns = []
for i in range(11):
    t = i / 10
    z = PATH_Z1 - t * (PATH_Z1 - PATH_Z0)
    x = path_x(z) + (3.2 if i % 2 else -3.2)
    pl = Prop('assets/path_lantern/cold', scale=4.5, position=(x, 0, z), color=color.white)
    pl.y = get_mesh_height(x, z) + 4.5 * (0.5 - 8 / 144)
    path_lanterns.append(pl)

# The Cartographer: waits at the end of the pier (shown once the brazier is lit) and,
# earlier, is glimpsed among the trees.
cartographer = Prop('assets/cartographer', fps=6, scale=5, position=(0, 0, PIER_END + 1.6), enabled=False)
cartographer.y = PIER_DECK_Y + 5 * (0.5 - 6 / 144)
phantom = Prop('assets/cartographer', fps=6, scale=5, enabled=False, color=color.rgb32(120, 120, 120))

class OrbitWisp(Entity):
    """An Onibi drawn to a woken stone, circling above it."""
    def __init__(self, centre, radius, height, phase, **kwargs):
        super().__init__(model='quad', billboard=True, unlit=True, scale=2.6, **kwargs)
        binary_alpha(self)
        self.centre, self.radius, self.h, self.a = centre, radius, height, phase
        self.raw = [t._texture for t in load_anim_frames('assets/onibi')]
        self.i, self.t = random.randrange(max(1, len(self.raw))), 0.0
    def update(self):
        dt = time.dt
        self.a += dt * 0.9
        self.position = self.centre + Vec3(math.cos(self.a) * self.radius,
                                           self.h + math.sin(self.a * 2.3) * 0.5,
                                           math.sin(self.a) * self.radius)
        self.t += dt
        if self.raw and self.t > 1 / 18:
            self.t = 0
            self.i = (self.i + 1) % len(self.raw)
            self.model.setTexture(self.raw[self.i], 1)

# --- 11g. WHAT YOU HOLD (bow / lantern / map) + THE HAND INVENTORY ---
from pixel_ui import (PixelImage, PixelText, NarrationBox, ObjectiveTag, PromptTag, TitleCard,
                      build_vignette, FONT)
from arms import Arms

MAP_RECT = (22, 26, 122, 112)     # matches tools/draw_stage1_sprites.py

def paint_map(img):
    """Draw the valley onto the held parchment: the Cartographer's ink, plus where you are."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = MAP_RECT
    ink, faint, blood, ember = (44, 36, 30, 255), (120, 110, 96, 255), (90, 20, 24, 255), (214, 92, 34, 255)
    span = 136.0
    def m(x, z):
        return (x0 + (x + span) / (2 * span) * (x1 - x0), y0 + (span - z) / (2 * span) * (y1 - y0))
    # valley edge: hatched cliffs, open toward the sea
    for i in range(0, 360, 4):
        a = math.radians(i)
        x, z = math.cos(a) * CLIFF_R, math.sin(a) * CLIFF_R
        if land_factor(z) < 0.3:
            continue
        d.line([m(x, z), m(x * 1.06, z * 1.06)], fill=ink)
    # the sea: little wave strokes below the shore
    for wx in range(-110, 111, 22):
        for wz in (SHORE_Z - 12, SHORE_Z - 30):
            px_, py_ = m(wx + (wz % 11), wz)
            d.line([(px_ - 2, py_), (px_, py_ - 1), (px_ + 2, py_)], fill=faint)
    # temple (square + gate tick), pier, campfire
    tx, ty_ = m(*TEMPLE_C)
    d.rectangle([tx - 4, ty_ - 4, tx + 4, ty_ + 4], outline=ink)
    d.point((tx, ty_ + 4), fill=(214, 208, 194, 255))
    d.line([m(0, PIER_START), m(0, PIER_END)], fill=ink)
    cx_, cy_ = m(*CAMPFIRE_POS)
    d.line([(cx_ - 1, cy_ - 1), (cx_ + 1, cy_ + 1)], fill=faint)
    d.line([(cx_ + 1, cy_ - 1), (cx_ - 1, cy_ + 1)], fill=faint)
    # the lantern path, once lit
    if 'story' in globals() and story.stage in ('shore', 'ending'):
        for i in range(0, 24, 2):
            z = PATH_Z0 + (PATH_Z1 - PATH_Z0) * i / 23
            d.point(m(path_x(z), z), fill=ember)
    # the three stones: ringed circles, ember once awake
    for st in lantern_stones:
        sx, sy = m(st.x, st.z)
        col = ember if st.rung else ink
        d.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], outline=col)
        d.point((sx, sy), fill=col)
    # the Cartographer's X where his map ends
    ex, ey = m(0, PIER_END - 6)
    d.line([(ex - 2, ey - 2), (ex + 2, ey + 2)], fill=blood)
    d.line([(ex + 2, ey - 2), (ex - 2, ey + 2)], fill=blood)
    # you: a wine-red arrow pointing where you face
    ux, uy = m(player.x, player.z)
    a = math.radians(player.rotation_y)
    pts = [(ux + math.sin(a + o) * r_, uy - math.cos(a + o) * r_) for o, r_ in ((0, 4), (2.5, 3), (-2.5, 3))]
    d.polygon(pts, fill=(120, 14, 30, 255), outline=(30, 0, 8, 255))
    lbl = FONT.render('The Valley', 'ink')
    img.alpha_composite(lbl, (int((x0 + x1) / 2 - lbl.width / 2), y0 - 1))

arms = Arms(doomstring, hand, player, paint_map, TerrainFPC)

from sound import Sound
import arms as _arms_module
sfx = Sound(lambda: (camera.world_position, camera.right))
_arms_module.SFX = sfx

# --- 11g. STORY DIRECTOR ---
LINES_INTRO = [
    "The eclipse has not moved in a long time.",
    "Your fire went out while you slept. Only the bow still hums.",
    "Three Lantern Stones in this valley still remember the flame.",
    "Wake them with the string. Hold Right Mouse to draw, release to loose.",
    "Tab opens your hand. Q lowers whatever you are holding.",
]
LINES_RING = {
    1: ["The stone answers. Somewhere behind you, a lock gives way."],
    2: ["Two. The Onibi are gathering - they know what you are doing.",
        "...someone is watching you from the trees."],
    3: ["Three. Up at the temple, the door remembers how to open."],
}
LINES_ALTAR = ["The brazier of the Lantern Keepers. Cold for a hundred eclipses."]
LINES_LIT = ["The first flame in a hundred eclipses.",
             "Light runs down the valley like water. Follow it to the shore."]
LINES_END = [("The Cartographer", "You came further than the others, Dither."),
             ("The Cartographer", "My map ends here. Past this water, the light went under."),
             ("The Cartographer", "Get in the boat. Let's go and find where it sank.")]
LINE_GLOOMER = "Something under the trees has smelled your lantern. Don't let it reach you."

class Story(Entity):
    def __init__(self):
        super().__init__()
        self.stage = 'intro'
        self.t = 0.0
        self.rung = 0
        self.queue = []
        self.line = None
        self.line_t = 0.0
        self.gloomer_warned = False
        self.door_anim = None
        self.phantom_t = 0.0
        # a permanent, faint dithered vignette frames the whole game
        self.vignette = PixelImage(build_vignette(320, 180, 0.55), px_scale=window.size[1] / 180, z=1)
        self.vignette.scale_x = max(self.vignette.scale_x, window.aspect_ratio + 0.05)
        self.fade = Entity(parent=camera.ui, model='quad', color=color.black, scale=(4, 2), z=-20)
        self.card = TitleCard('THE LAST DITHER', 'Stage I  ·  The Valley')
        self.card.alpha = 0
        self.narration = NarrationBox()
        self.objective = ObjectiveTag()
        self.prompt = PromptTag()
        TerrainFPC.controls_locked = True

    # -- narration -------------------------------------------------------------------
    def say(self, *lines):
        for ln in lines:
            self.queue.append(ln if isinstance(ln, tuple) else ('', ln))

    def _narration(self, dt):
        if arms.inventory_open:                 # the world holds its breath while you look
            self.narration.panel.enabled = self.narration.tab.enabled = False
            self.narration.caption.visible = False
            return
        if self.line is not None and not self.narration.panel.enabled:
            self.narration.show(*self.line)
        if self.line is None and self.queue:
            self.line = self.queue.pop(0)
            self.line_t = 0.0
            self.narration.show(*self.line)
        if self.line is None:
            return
        # lines waiting behind this one -> type faster and hold shorter, so narration
        # keeps up with what the player is actually doing
        rush = 1 + len(self.queue)
        self.line_t += dt * rush
        text = self.line[1]
        self.narration.set_reveal(min(len(text), self.line_t * 40))
        if self.line_t > len(text) / 40 + 2.0 + len(text) * 0.02:
            self.line = None
            if not self.queue:
                self.narration.hide()

    def busy(self):
        return self.line is not None or bool(self.queue)

    # -- hooks from gameplay -----------------------------------------------------------
    def arrow_hit(self, a, b):
        """Called by every arrow each frame with its previous/new position."""
        for st in lantern_stones:
            if st.rung:
                continue
            gx, gz = st.x, st.z
            dx, dz = b.x - a.x, b.z - a.z
            L2 = dx * dx + dz * dz or 1e-6
            t = max(0.0, min(1.0, ((gx - a.x) * dx + (gz - a.z) * dz) / L2))
            px, pz = a.x + dx * t, a.z + dz * t
            py = a.y + (b.y - a.y) * t
            ground = get_mesh_height(gx, gz)
            if (px - gx) ** 2 + (pz - gz) ** 2 < 2.0 ** 2 and ground - 0.5 < py < ground + 9:
                self.ring_stone(st)
                return True
        return False

    def ring_stone(self, st):
        st.rung = True
        self.rung += 1
        i = st.stone_index
        st.play(f'assets/lantern_stone/{i}/ring', fps=10, loop=False,
                on_done=lambda: st.play(f'assets/lantern_stone/{i}/lit', fps=6))
        base = Vec3(st.x, get_mesh_height(st.x, st.z), st.z)
        for k in range(3):
            OrbitWisp(base, 3.2, 8.5, k * 2.09)
        door_frames = load_anim_frames('assets/temple/door')
        if door_frames:
            temple['door'].texture = door_frames[min(self.rung, len(door_frames) - 1)]
        self.say(*LINES_RING[self.rung])
        sfx.play_at('stone_ring', Vec3(st.x, st.y, st.z), vol=1.0, radius=160)
        if self.rung == 2:
            self.show_phantom()
        if self.rung < 3:
            self.objective.set('Wake the Lantern Stones', self.rung)
        else:
            self.objective.set('Return to the temple')
            self.door_anim = 0.0

    def gloomer_killed(self):
        self.kills = getattr(self, 'kills', 0) + 1
        if self.kills == 1:
            self.say("It unravelled back into the dark it came from. The others will have heard that.")

    def gloomer_woke(self):
        if not self.gloomer_warned and self.stage != 'intro':
            self.gloomer_warned = True
            self.say(LINE_GLOOMER)

    def show_phantom(self):
        # stand in the player's line of sight ~32 units ahead, somewhere walkable
        for ang in (0, 25, -25, 50, -50):
            a = math.radians(player.rotation_y + ang)
            x, z = player.x + math.sin(a) * 32, player.z + math.cos(a) * 32
            if walkable(x, z) and math.hypot(x, z) < 110:
                phantom.position = (x, get_mesh_height(x, z) + 5 * (0.5 - 6 / 144), z)
                phantom.enabled = True
                self.phantom_t = 0.0
                sfx.play_at('whisper', phantom.position, vol=0.9, radius=60)
                return

    # -- input ---------------------------------------------------------------------------
    def input(self, key):
        if arms.inventory_open:
            return
        if key == 'e' and self.stage == 'temple' and self._near(temple['altar'], 4.5):
            self.light_brazier()

    def light_brazier(self):
        self.stage = 'shore'
        self.prompt.set()
        temple['brazier'].play('assets/temple/brazier_lit', fps=12)
        sfx.play('brazier_ignite', vol=0.9)
        arms.add_item('ember')
        self.say(*LINES_LIT)
        self.say("A coal of the first flame came away in your hand. (Tab)")
        self.objective.set('Follow the lanterns to the shore')
        for k, pl in enumerate(path_lanterns):
            invoke(pl.play, 'assets/path_lantern/lit', 8, delay=1.0 + k * 0.45)
            invoke(lambda p_=pl: sfx.play_at('lantern_ignite', p_.position, vol=0.8, radius=90),
                   delay=1.0 + k * 0.45)
        cartographer.enabled = True

    def _near(self, p, r):
        return (player.x - p.x) ** 2 + (player.z - p.z) ** 2 < r * r

    # -- per frame -----------------------------------------------------------------------
    def update(self):
        dt = min(time.dt, 1 / 20)       # the first frame after loading can be seconds long
        self.t += dt
        self._narration(dt)

        if self.stage == 'intro':
            t = self.t
            if not getattr(self, 'title_sounded', False) and t > 0.4:
                self.title_sounded = True
                sfx.play('title_sting', vol=0.8)
            self.fade.alpha = 1 if t < 2 else max(0.0, 1 - (t - 2) / 3)
            a = smoothstep(0.5, 1.8, t) * (1 - smoothstep(4.0, 5.5, t))
            self.card.alpha = a
            if t > 2.5:
                TerrainFPC.controls_locked = False
            if t > 5.5:
                self.fade.enabled = False
                self.stage = 'stones'
                self.say(*LINES_INTRO)
                self.objective.set('Wake the Lantern Stones', 0)

        if phantom.enabled:
            self.phantom_t += dt
            if self._near(phantom, 20) or self.phantom_t > 14:
                phantom.enabled = False

        if self.door_anim is not None:          # the door sinks into the terrace
            if self.door_anim < 2.0 <= self.door_anim + dt:
                sfx.play_at('door_grind', Vec3(TEMPLE_C[0], TEMPLE_Y + 3, temple['gate_z']), vol=1.0, radius=180)
            self.door_anim += dt
            if self.door_anim > 2.0:
                k = min(1.0, (self.door_anim - 2.0) / 3.5)
                temple['door'].y = temple['door_y0'] - (temple['door_h'] + 0.3) * k
                if k >= 1.0:
                    temple['door'].enabled = False
                    temple['door_block'].collider = None
                    temple['door_block'].enabled = False
                    self.door_anim = None
                    self.stage = 'temple'
                    self.objective.set('Enter the temple')

        if self.stage == 'temple':
            near = self._near(temple['altar'], 4.5)
            if near and not getattr(self, 'altar_seen', False):
                self.altar_seen = True
                self.say(*LINES_ALTAR)
            if near and not arms.inventory_open:
                self.prompt.set('E', 'Light the brazier')
            else:
                self.prompt.set()

        if self.stage == 'shore' and self._near(cartographer, 7.0):
            self.stage = 'ending'
            TerrainFPC.controls_locked = True
            if arms.inventory_open:
                arms.close_inventory()
            arms.hide_all()
            self.queue.clear()
            self.objective.set(None)
            self.say(*LINES_END)
            self.end_t = None

        if self.stage == 'ending' and not self.busy():
            if self.end_t is None:
                self.end_t = 0.0
                sfx.play('end_sting', vol=0.9)
                self.fade.enabled = True
                self.fade.alpha = 0
            self.end_t += dt
            self.fade.alpha = min(1.0, self.end_t / 3)
            if self.end_t > 3.5 and not getattr(self, 'end_card', False):
                self.end_card = True
                self.card.set('END OF STAGE ONE', 'Thank you for playing  ·  Shift+Q to quit')
            if self.end_t > 3.5:
                self.card.alpha = min(1.0, (self.end_t - 3.5) / 2)

story = Story()

# --- 11g'. SOUND DIRECTOR: ambience, footsteps, things that hum and breathe ---
class SoundDirector(Entity):
    def __init__(self):
        super().__init__()
        self.wind = sfx.loop('amb_wind')
        self.drone = sfx.loop('amb_drone')
        self.sea = sfx.loop('amb_sea')
        self.brazier = sfx.loop('fire_big')
        self.lantern = sfx.loop('fire_loop')
        self.onibi = sfx.loop('onibi_hum')
        self.skitter = sfx.loop('gloomer_skitter')
        self.heart = sfx.loop('heartbeat')
        self.step_acc = 0.0
        self.last = Vec3(player.x, 0, player.z)
        self.was_grounded = True
        self.bow_state = doomstring.state
        self.objective = None

    def surface(self):
        if on_pier(player.x, player.z):
            return 'step_wood', 3
        if math.hypot(player.x - TEMPLE_C[0], player.z - TEMPLE_C[1]) < 23:
            return 'step_stone', 3
        return 'step_ash', 4

    def update(self):
        dt = min(time.dt, 1 / 20)
        here = Vec3(player.x, 0, player.z)
        moved = (here - self.last).length()
        self.last = here

        # footsteps: one per stride of ground covered; a heavier one on landing
        if player.grounded and moved < 3:
            self.step_acc += moved
            stride = 2.9 if player.sprinting else 2.2
            if self.step_acc >= stride:
                self.step_acc = 0.0
                name, n = self.surface()
                sfx.play_var(name, n, vol=0.42 if player.sprinting else 0.32)
                if arms.lantern_rig.enabled:                        # every step nudges the lantern
                    arms.lan_fvel += random.uniform(-25, 25)
                    arms.lan_vel += random.uniform(-20, 20)
        if player.grounded and not self.was_grounded:
            name, n = self.surface()
            sfx.play_var(name, n, vol=0.6, pitch_jitter=0.04)
        self.was_grounded = player.grounded

        # the bow: creak as it draws, scream as it looses
        st = doomstring.state
        if st != self.bow_state:
            if st == 'pulled':
                sfx.play('bow_draw', vol=0.55)
            elif st == 'releasing' and self.bow_state == 'pulled':
                sfx.play('bow_release', vol=0.85)
            self.bow_state = st

        # a soft chime whenever the objective changes
        cur = story.objective.current
        if cur != self.objective:
            if self.objective is not None and cur and cur[0]:
                sfx.play('objective', vol=0.4)
            self.objective = cur

        # ambience
        r = math.hypot(player.x, player.z)
        self.wind.set(0.26 + 0.18 * min(1.0, r / VALLEY_R))
        self.drone.set(0.16 if story.stage != 'ending' else 0.3)
        g, pan = sfx.spatial(Vec3(player.x, WATER_Y, SHORE_Z - 6), radius=55)
        self.sea.set(0.85 * g, pan)
        if story.stage in ('shore', 'ending'):
            g, pan = sfx.spatial(temple['altar'] + Vec3(0, 1.5, 0), radius=32)
            self.brazier.set(0.8 * g, pan)
        holding_lantern = arms.current == 'lantern' and arms.state in ('drawn', 'drawing')
        self.lantern.set(0.3 if holding_lantern else 0.0, 0.3)
        best = (0.0, 0.0)
        for st_ in lantern_stones:
            if st_.rung:
                g, pan = sfx.spatial(Vec3(st_.x, st_.y + 3, st_.z), radius=26)
                best = max(best, (g, pan))
        self.onibi.set(0.45 * best[0], best[1])

        # Gloomers: a skittering when one hunts you, and your heartbeat when it gets close
        hunt, near = (0.0, 0.0), 99.0
        for gl in gloomers:
            if not gl.is_alive or not gl.enabled or gl.die_t is not None:
                continue
            if gl.state in ('transform', 'attack'):
                d = math.hypot(gl.x - player.x, gl.z - player.z)
                near = min(near, d)
                if gl.state == 'attack':
                    hunt = max(hunt, sfx.spatial(gl.world_position, radius=30))
        self.skitter.set(0.75 * hunt[0], hunt[1])
        closeness = max(0.0, 1 - near / 20)
        self.heart.set(0.8 * closeness)
        if self.heart.snd is not None:
            self.heart.snd.setPlayRate(1.0 + 0.45 * closeness)

        sfx.step(dt)

sound_director = SoundDirector()

# --- 11h. PERFORMANCE TWEAKS ---
SkyAnimator()

# Static decor has no update()/input(): stop Ursina visiting it every frame.
for _e in scene.entities:
    if not hasattr(_e, 'update') and not hasattr(_e, 'input') and not _e.scripts:
        _e.ignore = True

# The dev-only entity/collider counters scan every entity once a second (visible hitch).
for _c in (window.entity_counter, window.collider_counter):
    _c.enabled = False

# Keep Python's cyclic GC from repeatedly rescanning the ~100k long-lived objects built above.
import gc
gc.collect()
gc.freeze()
gc.set_threshold(50000, 20, 100)

# Entities Ursina never needs to visit again can leave its per-frame scan list entirely.
scene.entities[:] = [_e for _e in scene.entities if not _e.ignore]


# Mouse picking (hover/click raycasts) isn't used by this game but traverses the whole scene
# every frame. Keep only the mouse-look velocity part.
def _fast_mouse_update():
    m = mouse
    if not m.enabled or not m._mouse_watcher.has_mouse() or m._locked_mouse_last_frame:
        m.velocity = Vec3(0, 0, 0)
        m._locked_mouse_last_frame = False
        return
    m.moving = m.x + m.y != m.prev_x + m.prev_y
    if m.moving:
        if m.locked:
            m.velocity = m.position
            m.position = (0, 0)
        else:
            m.velocity = Vec3(m.x - m.prev_x, (m.y - m.prev_y) / window.aspect_ratio, 0)
    else:
        m.velocity = Vec3(0, 0, 0)
    if m.left or m.right or m.middle:
        m.delta = Vec3(m.x - m.start_x, m.y - m.start_y, 0)
    m.prev_x = m.x
    m.prev_y = m.y
mouse.update = _fast_mouse_update

# --- 12. UPDATE LOOP ---
def update():
    if player.y < -50:
        player.position = (SPAWN_POS[0], get_mesh_height(*SPAWN_POS) + 2, SPAWN_POS[1])
        player.velocity = (0,0,0)

    terrain_y = get_walk_height(player.x, player.z)
    
    if player.y < terrain_y:
        player.y = terrain_y
        player.air_time = 0
        player.grounded = True

    # the sky dome follows the player
    sky_root.x, sky_root.z = player.x, player.z

    # the sea: swells, swash, drifting water, the boat
    update_sea(min(time.dt, 1 / 20))

def input(key):
    # Fullscreen
    is_fullscreen_combo = (
        key == 'f11' or 
        (held_keys['alt'] and key == 'enter') or 
        (held_keys['meta'] and key == 'up arrow') or
        (held_keys['super'] and key == 'up arrow')
    )
    
    if is_fullscreen_combo:
        window.fullscreen = not window.fullscreen
        window.borderless = window.fullscreen
        return

    # Minimize
    if key == 'escape':
        mouse.locked = False
        mouse.visible = True
        try:
            window.minimized = True
        except:
            from panda3d.core import WindowProperties
            wp = WindowProperties()
            wp.setMinimized(True)
            base.win.requestProperties(wp)
        return
        
    # Close
    if key == 'shift+q':
        application.quit()

if __name__ == '__main__':
    app.run()