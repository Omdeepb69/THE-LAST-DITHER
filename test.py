from ursina import *
from sopemaru import SmackPlayer

# --- RUN APP ---
app = Ursina()

# Setup Scene
window.color = color.gray
window.title = "Sopemaru 2.5D Test"

# Ground
# Positioned at y=-0.5 so player (at 0) stands ON it not IN it
ground = Entity(model='plane', position=(0, -0.5, 0), scale=(10, 1, 10), color=color.dark_gray, texture='white_cube')

# Markers (Debug)
Entity(model='cube', position=(2, 0, 0), scale=0.5, color=color.red) # X+
Entity(model='cube', position=(0, 0, 2), scale=0.5, color=color.blue) # Z+

# Lighting
PointLight(parent=camera, position=(0, 10, -10))
AmbientLight(color=color.rgba(100, 100, 100, 1))

# Character
# Raised slightly to avoid z-fighting
hero = SmackPlayer(position=(0, 0.5, 0))

# Camera
camera.position = (0, 5, -15)
camera.look_at(hero)

# Instructions
debug_text = Text(text="Debug: ", position=(-0.45, 0.45))
Text(text="Arrow Keys to Emit Rotation\nMouse to Orbit", position=(-0.45, 0.4))

def update():
    # Rotate hero to demonstrate 4-way
    if held_keys['left arrow']:
        hero.rotation_y -= 100 * time.dt
    if held_keys['right arrow']:
        hero.rotation_y += 100 * time.dt
        
    # Orbit Camera test
    if held_keys['a']:
        camera.x -= 10 * time.dt
        camera.look_at(hero)
    if held_keys['d']:
        camera.x += 10 * time.dt
        camera.look_at(hero)
        
    debug_text.text = f"State: {hero.state} | Rot: {int(hero.rotation_y)%360}"

app.run()