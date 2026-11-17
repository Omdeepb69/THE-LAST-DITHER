# The Last Dither

A first-person horror survival game built with [Ursina Engine](https://www.ursinaengine.org/).
You are trapped in a cursed oval valley — ruined temple behind you, black ocean ahead, cliff walls all around.

---

## Quick Start

```bash
# 1. Install Python 3.11+
# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate placeholder assets (first run only, or when assets are missing)
python tools/generate_placeholders.py

# 4. Run the game
python main.py
```

---

## Controls

| Key | Action |
|-----|--------|
| WASD / arrow keys | Move (double-tap W or Up and hold to sprint) |
| Mouse | Look |
| RMB / Left Shift | Pull bow (aim) |
| E | Interact (light the brazier) |
| Q | Lower / raise what you're holding |
| Tab | Open your hand (inventory) - A/D turn the ring, E takes an item, Tab closes |
| F11 | Toggle fullscreen |
| ESC | Release mouse / Minimise |
| Shift+Q | Quit |

---

## Project Structure

```
the_last_dither/
│
├── main.py               ← Entry point
├── config.py             ← All game constants (tweak here)
├── requirements.txt
│
├── systems/              ← High-level game systems
│   ├── game_manager.py   ← Central orchestrator (update/input hooks)
│   ├── terrain.py        ← Oval terrain mesh + heightmap
│   ├── chunk_manager.py  ← Spatial chunk loading + staggered animation updates
│   ├── boundary.py       ← Parallax cliff-wall billboards around the oval
│   ├── temple.py         ← Procedural ruined temple (+Z end)
│   ├── ocean.py          ← Animated dark ocean (-Z end)
│   ├── sky_system.py     ← Stars + eclipse dome
│   └── forest.py         ← Tree / grass / onibi / gloomer spawning
│
├── entities/             ← Individual game object classes
│   ├── env_sprite.py     ← Passive animated billboard (trees, grass)
│   ├── onibi.py          ← Roaming fire spirits
│   ├── gloomer.py        ← Crawling predator (sleep→transform→attack)
│   ├── doomstring.py     ← Player bow weapon (right hand)
│   ├── tele_hand.py      ← Left hand holding the bow
│   └── arrow.py          ← Projectile + SonicBoom effect
│
├── utils/
│   └── helpers.py        ← Frame loading, geometry, math guards
│
├── tools/
│   └── generate_placeholders.py  ← Creates stub PNGs for all asset slots
│
└── assets/               ← Your pixel-art sprites (see below)
    ├── ground_ash.jpg
    ├── cartographer_silhouette.png
    ├── dead_tree_1/      ← dead_tree_2, dead_tree_3, dead_tree_4
    ├── dead_grass_1/     ← dead_grass_2, dead_grass_3
    ├── onibi/
    ├── eclipse/
    ├── star/
    ├── gloomer/
    │   ├── sleep/
    │   ├── transform/
    │   └── attack/
    ├── doomstring/
    │   ├── rest/
    │   ├── pulled/
    │   └── release/
    ├── left_hand/
    │   └── bow_hold/
    ├── effects/
    │   └── sonicboom/
    ├── ocean/
    │   └── wave/
    └── cliff/
        ├── face/
        └── top/
```

---

## Stage 1 - The Valley

You wake by a dead campfire at the bottom of an ash valley, at the height of an eclipse that
never ends. The Lantern Keepers' temple lies behind you; a black sea lies ahead.

1. **Wake the three Lantern Stones** - shoot each with the Doomstring. Onibi hover near them.
2. **Return to the temple** - with all three awake, the sealed door sinks into the terrace.
3. **Light the brazier** on the altar (`E`). Stone lanterns light a path down to the shore.
4. **Walk the pier** to the Cartographer, who has been watching you all along.

Sleeping Gloomers lie near the trees; don't let one reach you.

### Regenerating the Stage 1 sprites

The cliffs, sea, pier, temple, Lantern Stones, campfire and Cartographer art is drawn pixel by
pixel by `tools/draw_stage1_sprites.py` (Pillow only). Edit the palette or a seed and re-run:

```bash
python tools/draw_stage1_sprites.py --sheet contact_sheet.png
```

### Sound

Every sound is synthesised by `tools/make_sounds.py` (numpy only) into `assets/sfx/`:
wind, drone and surf ambience, fire, footsteps on ash / pier boards / flagstones, the
Doomstring's creak and captured scream, the Lantern Stones' bell, the Gloomers' growl,
chitter and death, the heartbeat when one hunts you, and the ember / stone / paper sounds
of the hands and inventory. `sound.py` plays them with distance falloff and stereo pan.

```bash
python tools/make_sounds.py        # regenerate all sounds
DITHER_MUTE=1 python main.py       # run silently
```

## Adding Your Own Assets

Each subfolder holds numbered PNG files: `0.png`, `1.png`, `2.png` …  
The game sorts them numerically and plays them as animation frames.

1. Run `python tools/generate_placeholders.py` to create all folders and placeholder files.
2. Replace each placeholder with your real pixel-art PNG.
3. The game never overwrites existing files, so your art is safe.

### New asset folders: `cliff/` and `ocean/`

| Folder | Content | Recommended size |
|--------|---------|-----------------|
| `assets/cliff/face/` | Rocky wall face (tiling vertically) | 64×128 |
| `assets/cliff/top/`  | Cliff top silhouette strip | 64×32  |
| `assets/ocean/wave/` | Horizontal wave strip | 128×32 |

---

## Performance Notes

| Technique | Description |
|-----------|-------------|
| **Chunk loading** | Only entities in a 5×5 chunk grid around the player exist in the scene |
| **Staggered animation** | Active entities are split into 6 buckets; only 1 bucket animates per frame |
| **Distance culling** | `AnimatedEnvSprite` skips frame updates beyond 160 units |
| **Heightmap cache** | Terrain height is baked into a grid at startup; queries are O(1) bilinear lookup |
| **Frame pre-loading** | Each asset folder's frames are loaded once and shared across instances |
| **No mesh colliders on entities** | Only the terrain ground uses a mesh collider |

### Tuning

All counts and distances live in `config.py`:
- `TREE_COUNT`, `GRASS_COUNT` — lower these for better FPS
- `CHUNK_RADIUS` — 1 = very small view distance but fastest
- `TERRAIN_SUBDIVISIONS` — lower = faster terrain but less detail
- `FOG_DENSITY` — higher fog hides pop-in and lets you lower chunk radius

---

## World Layout

```
         +Z  (Temple end)
           ╔══════════╗
          ╔╝  CLIFFS  ╚╗
         ╔╝             ╚╗
        ║   RUINED        ║
        ║   TEMPLE        ║
        ║                 ║
        ║   FOREST        ║
        ║   (ORIGIN)      ║
        ║                 ║
        ║   DARK          ║
        ╚╗  OCEAN        ╔╝
          ╚╗            ╔╝
           ╚════════════╝
         -Z  (Ocean end)
```

---

## Licence

MIT — do whatever you want with the code. The pixel-art assets are yours.
