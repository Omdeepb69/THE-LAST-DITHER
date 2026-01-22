from ursina import *
import math
import os
from PIL import Image

# --- RUNTIME CHARACTER ---

class SmackPlayer(Entity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        # LOGIC Setup
        self.state = 'front'
        self.base_path = 'assets/sopemaru'
        self.directions = ['front', 'back', 'left', 'right']
        
        self.fps = 18
        self.frame_timer = 0
        self.current_frame_index = 0
        
        # Visual Component (Child Entity)
        # This renders the sprite and handles Billboarding
        self.visual = Entity(parent=self, model='quad', texture=None, billboard=True)
        # Adjust scale of visual separately so Logic Entity can be scaled 1,1,1
        self.visual.scale = (2, 2)
        
        self.anim_frames = {}
        
        print("Loading Textures...")
        for d in self.directions:
            dir_path = os.path.join(self.base_path, d)
            if not os.path.exists(dir_path):
                self.anim_frames[d] = []
                continue
            
            files = os.listdir(dir_path)
            # Filter for pngs
            valid_files = [f for f in files if f.endswith('.png') and not f.endswith('meta')]
            
            # Sort helper
            def extract_num(n):
                s = ''.join(filter(str.isdigit, n))
                return int(s) if s else 0
            
            valid_files.sort(key=extract_num)
            
            loaded = []
            for f in valid_files:
                p = os.path.join(dir_path, f)
                t = load_texture(p) 
                if t: loaded.append(t)
                else: print(f"Err loading {p}")
            
            self.anim_frames[d] = loaded
            print(f"Loaded {len(loaded)} for {d} (First: {valid_files[0] if valid_files else 'None'})")

        if self.anim_frames.get('front'):
            self.visual.texture = self.anim_frames['front'][0]
        else:
            self.visual.model = 'cube'
            self.visual.color = color.red
            self.visual.scale = (1,1,1)

    def update(self):
        # 1. Animation Logic
        if self.anim_frames.get(self.state):
            frames = self.anim_frames[self.state]
            if frames:
                self.frame_timer += time.dt
                if self.frame_timer >= 1/self.fps:
                    self.frame_timer = 0
                    self.current_frame_index = (self.current_frame_index + 1) % len(frames)
                    self.visual.texture = frames[self.current_frame_index]
        
        if not camera: return
        
        # 2. Angle Logic
        # Compare System Rotation (self.rotation_y) vs Camera Angle
        
        to_cam = camera.world_position - self.world_position
        cam_angle = math.degrees(math.atan2(to_cam.x, to_cam.z))
        
        my_angle = self.rotation_y
        rel_angle = (cam_angle - my_angle + 360) % 360
        
        # Mapping:
        # 180 (Z-) is Front
        # 90 (X+) is Right
        # 0 (Z+) is Back
        # 270 (X-) is Left
        
        new_state = 'front'
        
        if 45 <= rel_angle < 135:
            new_state = 'right'
        elif 135 <= rel_angle < 225:
            new_state = 'front'
        elif 225 <= rel_angle < 315:
            new_state = 'left'
        else:
            new_state = 'back'

        if new_state != self.state:
            if self.anim_frames.get(new_state):
                self.state = new_state