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
        self.collider = None 
        
        self.frame_index = random.randint(0, len(self.frames)-1)
        self.frame_timer = random.uniform(0, 1)
        self.forward_anim = True 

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
        
        # 160 is the new rendering radius (5x increase)
        dist_sq = (self.x - player_pos.x)**2 + (self.z - player_pos.z)**2
        if dist_sq > 25600: # 160^2
            return

        self.frame_timer += dt
        if self.frame_timer >= 1.0 / self.current_fps:
            self.frame_timer = 0
            
            old_index = self.frame_index
            if self.ping_pong:
                if self.forward_anim:
                    self.frame_index += 1
                    if self.frame_index >= len(self.frames):
                        self.frame_index = len(self.frames) - 2
                        self.forward_anim = False
                else:
                    self.frame_index -= 1
                    if self.frame_index < 0:
                        self.frame_index = 1
                        self.forward_anim = True
            else:
                self.frame_index = (self.frame_index + 1) % len(self.frames)
                
            self.frame_index = max(0, min(self.frame_index, len(self.frames)-1))
            if self.frame_index != old_index:
                self.texture = self.frames[self.frame_index]

# --- 4. ANIMATED SKY SPRITE (ALWAYS ACTIVE) ---
class SkySprite(Entity):
    def __init__(self, folder_path, fps=12, **kwargs):
        super().__init__(**kwargs)
        self.frames = []
        self.load_frames(folder_path)
        
        if self.frames:
            self.texture = self.frames[0]
        
        self.fps = fps
        self.frame_timer = random.uniform(0, 1)
        self.frame_index = random.randint(0, len(self.frames)-1)
        self.model = 'quad'
        self.unlit = True 
        self.billboard = True
        self.double_sided = True 

        try:
             self.set_fog_off()
        except:
             pass 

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
        # Pick point within roaming radius of spawn
        angle = random.uniform(0, 2*math.pi)
        dist = random.uniform(10, self.roam_radius)
        x = self.spawn_pos.x + math.cos(angle) * dist
        z = self.spawn_pos.z + math.sin(angle) * dist
        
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
        self.state = new_state
        self.frame_index = 0
        self.frame_timer = 0
        if self.anim_frames[self.state]:
            self.texture = self.anim_frames[self.state][0]

    def trigger_jumpscare(self):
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
            if dist < self.trigger_dist:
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
        
        # Self-healing position guards
        if math.isnan(self.x) or math.isnan(self.y) or math.isnan(self.z):
            self.position = (0, -1.1, 1.2)
            self.rotation = (30, 0, 0)
        
        # 0. Input & State Handling
        pull_input = held_keys['right mouse'] or held_keys['left shift'] or held_keys['right shift']
        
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
        camera.fov = lerp(camera.fov, self.target_fov, dt * 5)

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
        is_moving = any([held_keys['w'], held_keys['a'], held_keys['s'], held_keys['d']])
        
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
            self.bob_timer += dt * self.bob_speed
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
        pull_input = held_keys['right mouse'] or held_keys['left shift'] or held_keys['right shift']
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
        is_moving = any([held_keys['w'], held_keys['a'], held_keys['s'], held_keys['d']])
        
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
            self.bob_timer += dt * self.bob_speed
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
        
        if math.isnan(self.x) or math.isnan(self.y) or math.isnan(self.z):
            destroy(self)
            return
            
        move_step = self.forward * self.speed * dt
        self.position += move_step
        self.distance += move_step.length()
        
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
    def __init__(self, chunk_size=30, map_size=300):
        super().__init__()
        self.chunk_size = chunk_size
        self.grid_size = int(map_size / chunk_size) + 2 
        self.offset = map_size / 2
        self.chunks = {}
        self.active_chunks = []
        self.cached_active_entities = [] # List of buckets
        self.update_bucket_count = 4
        self.current_bucket = 0
        self.last_player_chunk = (9999, 9999)

    def add_entity(self, entity):
        cx = int((entity.x + self.offset) / self.chunk_size)
        cz = int((entity.z + self.offset) / self.chunk_size)
        if (cx, cz) not in self.chunks:
            self.chunks[(cx, cz)] = Chunk()
        self.chunks[(cx, cz)].entities.append(entity)
        entity.is_alive = getattr(entity, 'is_alive', True)
        entity.enabled = False 

    def update(self):
        if not player: return

        px = int((player.x + self.offset) / self.chunk_size)
        pz = int((player.z + self.offset) / self.chunk_size)
        
        current_chunk_coord = (px, pz)
        
        if current_chunk_coord != self.last_player_chunk:
            self.last_player_chunk = current_chunk_coord
            
            # Deactivate old chunks
            for chunk in self.active_chunks:
                chunk.active = False
                for e in chunk.entities:
                    if not e.is_alive: continue
                    try: e.enabled = False
                    except: pass
            
            self.active_chunks = []
            self.cached_active_entities = [[] for _ in range(self.update_bucket_count)]
            
            # Activate new chunks (5x5 Grid - Restore visuals)
            radius = 2 
            entity_count = 0
            for x in range(px - radius, px + radius + 1):
                for z in range(pz - radius, pz + radius + 1):
                    if (x, z) in self.chunks:
                        chunk = self.chunks[(x, z)]
                        chunk.active = True
                        self.active_chunks.append(chunk)
                        for e in chunk.entities:
                            if not e.is_alive: continue
                            try: e.enabled = True
                            except: pass
                            # Spread entities across buckets
                            self.cached_active_entities[entity_count % self.update_bucket_count].append(e)
                            entity_count += 1
        
        # Update all active entities every frame (NOT time-sliced)
        # But animations within manual_update will check distance to player
        dt = time.dt
        ppos = player.position
        for bucket in self.cached_active_entities:
            for e in bucket:
                if e.is_alive:
                    e.manual_update(dt, ppos)

chunk_manager = ChunkManager(chunk_size=30, map_size=300)


# --- 7. GROUND & TERRAIN ---
subdivisions = 100
ground_scale = 300
cell_size = ground_scale / subdivisions 

height_grid = [[0 for _ in range(subdivisions + 1)] for _ in range(subdivisions + 1)]

def get_math_height(x, z):
    h = 0
    h += math.sin(x * 0.05) * 2.0
    h += math.cos(z * 0.05) * 2.0
    h += math.sin(x * 0.2 + z * 0.1) * 0.8 
    h += math.sin(x * 0.5) * math.cos(z * 0.5) * 0.5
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
    color=color.rgb(5, 5, 5), 
    collider='mesh' 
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


# --- 8. SKY GENERATION ---
Sky(color=color.black)

# Eclipse
eclipse_pos = (0, 40, 50) 
eclipse_entity = SkySprite(
    folder_path='assets/eclipse',
    fps=12,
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
        if distance((0,0,0), (rx, 0, rz)) < 15: continue 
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
        if random.random() < 0.05:
            gx = rx + random.uniform(-3, 3)
            gz = rz + random.uniform(-3, 3)
            gy = get_mesh_height(gx, gz)
            gloomer = Gloomer(position=(gx, gy, gz))
            chunk_manager.add_entity(gloomer)
        
    for i in range(4000):
        rx = random.uniform(-145, 145)
        rz = random.uniform(-145, 145)
        y_pos = get_mesh_height(rx, rz)
        g_folder = random.choice(grass_folders)
        scale = random.uniform(2.0, 3.5)
        grass = AnimatedEnvSprite(
            folder_path=g_folder, ping_pong=False, fps=14,
            position=(rx, y_pos + scale * 0.3, rz), 
            scale=scale, color=color.rgb(40, 40, 40)
        )
        chunk_manager.add_entity(grass)

create_forest()

# --- 10. SPAWN ONIBI ---
def spawn_onibis():
    for i in range(8): # 8 Groups
        # Random distant center
        angle = random.uniform(0, 2*math.pi)
        dist = random.uniform(60, 120) # Distant
        cx = math.cos(angle) * dist
        cz = math.sin(angle) * dist
        
        cy = get_mesh_height(cx, cz)
        
        # Spawn group of 3-4
        count = random.randint(3, 4)
        for j in range(count):
            ox = cx + random.uniform(-5, 5)
            oz = cz + random.uniform(-5, 5)
            oy = get_mesh_height(ox, oz) + random.uniform(3, 6)
            
            oni = Onibi(position=(ox, oy, oz))
            chunk_manager.add_entity(oni)

spawn_onibis()


# --- 11. PLAYER & NPC ---
player = FirstPersonController(model='cube', color=color.clear, speed=8, origin_y=-0.5)
player.cursor.visible = False
player.gravity = 0.5 
player.position = (0, 20, 0) 

AmbientLight(color=color.rgb(5, 5, 5)) 
lantern = PointLight(parent=player, position=(0, 2, 0), range=30, color=color.rgb(255, 230, 200))

doomstring = Doomstring()
hand = TeleHand()

cartographer = Entity(
    model='quad',
    texture='assets/cartographer_silhouette.png',
    position=(0, 10, 50),
    scale=(5, 10),
    billboard=True,
    color=color.black,
    unlit=True 
)
Entity(parent=cartographer, model='quad', scale=(0.1, 0.05), position=(0.2, 0.3, -0.1), color=color.white, unlit=True)
Entity(parent=cartographer, model='quad', scale=(0.1, 0.05), position=(-0.2, 0.3, -0.1), color=color.white, unlit=True)

# --- 12. UPDATE LOOP ---
def update():
    if player.y < -50:
        player.position = (0, 20, 0)
        player.velocity = (0,0,0)

    terrain_y = get_mesh_height(player.x, player.z)
    
    if player.y < terrain_y:
        player.y = terrain_y
        player.air_time = 0
        player.grounded = True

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