from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import random
import math
import os

# --- 1. SETUP ---
app = Ursina()

window.title = "The Last Dither - Forest"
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

    def manual_update(self, dt):
        if not self.frames: return
        
        self.frame_timer += dt
        if self.frame_timer >= 1.0 / self.current_fps:
            self.frame_timer = 0
            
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

# --- 5. CHUNK SYSTEM ---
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
        self.last_player_chunk = (9999, 9999)

    def add_entity(self, entity):
        cx = int((entity.x + self.offset) / self.chunk_size)
        cz = int((entity.z + self.offset) / self.chunk_size)
        if (cx, cz) not in self.chunks:
            self.chunks[(cx, cz)] = Chunk()
        self.chunks[(cx, cz)].entities.append(entity)
        entity.enabled = False 

    def update(self):
        if not player: return

        px = int((player.x + self.offset) / self.chunk_size)
        pz = int((player.z + self.offset) / self.chunk_size)
        
        current_chunk_coord = (px, pz)
        
        if current_chunk_coord != self.last_player_chunk:
            self.last_player_chunk = current_chunk_coord
            
            for chunk in self.active_chunks:
                chunk.active = False
                for e in chunk.entities:
                    e.enabled = False
            
            self.active_chunks = []
            
            # 5x5 Grid
            radius = 2 
            for x in range(px - radius, px + radius + 1):
                for z in range(pz - radius, pz + radius + 1):
                    if (x, z) in self.chunks:
                        chunk = self.chunks[(x, z)]
                        chunk.active = True
                        self.active_chunks.append(chunk)
                        for e in chunk.entities:
                            e.enabled = True
        
        dt = time.dt
        for chunk in self.active_chunks:
            for e in chunk.entities:
                e.manual_update(dt)

chunk_manager = ChunkManager(chunk_size=30, map_size=300)


# --- 6. GROUND & TERRAIN ---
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


# --- 7. SKY GENERATION ---
Sky(color=color.black)

# Eclipse Position
eclipse_pos = (0, 40, 50) 
eclipse_entity = SkySprite(
    folder_path='assets/eclipse',
    fps=8,
    position=eclipse_pos, 
    scale=45.0, 
    color=color.gray, 
    z=50 
)
eclipse_entity.unlit = True
eclipse_entity.set_fog_off()

# Stars - FULL SPHERE DISTRIBUTION with FORWARD BIAS
star_folder = 'assets/star'
if os.path.exists(star_folder):
    for i in range(800): # Increased to 800 for density
        theta = random.uniform(0, 2*math.pi)
        
        # Phi logic FIX:
        # standard spherical: phi from 0 (Up) to Pi (Down)
        # Ursina Z is Forward, Y is Up.
        # x = r sin(phi) cos(theta)
        # z = r sin(phi) sin(theta)
        # y = r cos(phi)
        
        # Let's use simple random vector on sphere surface then scale
        vec = Vec3(random.uniform(-1,1), random.uniform(0,1), random.uniform(-1,1)).normalized()
        
        # Bias slightly towards forward?
        # Actually, full dome is fine if dense enough.
        # But to guarantee stars BEHIND eclipse (Z+)
        if random.random() < 0.3: # 30% forced forward
             vec.z = abs(vec.z) + 0.2
             vec = vec.normalized()
        
        r = random.uniform(80, 140)
        
        # Position
        pos = vec * r
        # Adjust Y to be horizon+ using absolute
        pos.y = abs(pos.y) + 20
        
        SkySprite(
            folder_path=star_folder,
            fps=random.randint(6, 12),
            position=pos,
            scale=random.uniform(6.0, 10.0), # BIGGER (was 4.0-8.0)
            color=color.gray # DARKENED as requested
        )


# --- 8. FOREST GENERATION ---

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
            folder_path=t_folder, ping_pong=True, fps=12,
            position=(rx, y_pos + scale_y * 0.2, rz), 
            scale=scale_y, color=color.rgb(70, 70, 70) 
        )
        tree.scale_x = scale_y * 0.8
        chunk_manager.add_entity(tree)
        
    for i in range(4000):
        rx = random.uniform(-145, 145)
        rz = random.uniform(-145, 145)
        y_pos = get_mesh_height(rx, rz)
        g_folder = random.choice(grass_folders)
        scale = random.uniform(2.0, 3.5)
        grass = AnimatedEnvSprite(
            folder_path=g_folder, ping_pong=False, fps=8,
            position=(rx, y_pos + scale * 0.3, rz), 
            scale=scale, color=color.rgb(40, 40, 40)
        )
        chunk_manager.add_entity(grass)

create_forest()


# --- 9. PLAYER & NPC ---
player = FirstPersonController(model='cube', color=color.clear, speed=8, origin_y=-0.5)
player.cursor.visible = False
player.gravity = 0.5 
player.position = (0, 20, 0) 

AmbientLight(color=color.rgb(5, 5, 5)) 
lantern = PointLight(parent=player, position=(0, 2, 0), range=30, color=color.rgb(255, 230, 200))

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

# --- 10. UPDATE LOOP ---
def update():
    if player.y < -50:
        player.position = (0, 20, 0)
        player.velocity = (0,0,0)

    terrain_y = get_mesh_height(player.x, player.z)
    
    if player.y < terrain_y:
        player.y = terrain_y
        player.air_time = 0
        player.grounded = True

if __name__ == '__main__':
    app.run()