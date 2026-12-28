"""
systems/forest.py  –  Forest + environment spawner
====================================================
Spawns trees, grass, gloomers, and onibi into the chunk manager.
All entities are registered (not enabled) at spawn time.
Respects the oval boundary – nothing spawns outside it.
"""

import math
import random
from ursina import Vec3
from config import GameConfig as C
from utils import inside_oval
from entities.env_sprite   import AnimatedEnvSprite
from entities.onibi        import Onibi
from entities.gloomer      import Gloomer


class ForestSystem:
    def __init__(self, terrain_system, chunk_manager):
        self._terrain = terrain_system
        self._chunks  = chunk_manager

    def build(self):
        self._spawn_trees()
        self._spawn_grass()
        self._spawn_onibi()

    # ── Trees ───────────────────────────────────────────────────────────────

    def _spawn_trees(self):
        tree_folders = [
            C.asset('dead_tree_1'), C.asset('dead_tree_2'),
            C.asset('dead_tree_3'), C.asset('dead_tree_4'),
        ]

        # Pre-load folder lists once (avoids repeated os.listdir per entity)
        from utils import load_frames
        tree_frame_cache: dict[str, list] = {}
        for folder in tree_folders:
            tree_frame_cache[folder] = load_frames(folder)

        attempts = 0
        spawned  = 0
        while spawned < C.TREE_COUNT and attempts < C.TREE_COUNT * 5:
            attempts += 1
            rx = random.uniform(-(C.WORLD_HALF_X - 8), C.WORLD_HALF_X - 8)
            rz = random.uniform(-(C.WORLD_HALF_Z - 8), C.WORLD_HALF_Z - 8)

            if not inside_oval(rx, rz, C.WORLD_HALF_X - 8, C.WORLD_HALF_Z - 8):
                continue
            if math.hypot(rx, rz) < C.TREE_CLEAR_R:
                continue
            # Keep trees away from temple and ocean zones
            if math.hypot(rx - C.TEMPLE_CENTER_X, rz - C.TEMPLE_CENTER_Z) < 22:
                continue
            if math.hypot(rx - C.OCEAN_CENTER_X, rz - C.OCEAN_CENTER_Z) < 22:
                continue

            folder = random.choice(tree_folders)
            sy = C.TREE_SCALE_MIN + random.random() * (C.TREE_SCALE_MAX - C.TREE_SCALE_MIN)
            ry = self._terrain.get_height(rx, rz) + sy * 0.2

            from ursina import color
            tree = AnimatedEnvSprite(
                frames=tree_frame_cache[folder],
                ping_pong=True,
                fps=14,
                pos=Vec3(rx, ry, rz),
                scale_xy=(sy * 0.8, sy),
                col=color.rgb(65, 65, 65),
            )
            self._chunks.register(tree)
            spawned += 1

            # Occasionally spawn a gloomer beside this tree
            if random.random() < C.GLOOMER_CHANCE:
                gx = rx + random.uniform(-3, 3)
                gz = rz + random.uniform(-3, 3)
                gy = self._terrain.get_height(gx, gz)
                g  = Gloomer(pos=Vec3(gx, gy, gz))
                self._chunks.register(g)

    # ── Grass ───────────────────────────────────────────────────────────────

    def _spawn_grass(self):
        grass_folders = [
            C.asset('dead_grass_1'), C.asset('dead_grass_2'), C.asset('dead_grass_3'),
        ]
        from utils import load_frames
        grass_cache: dict[str, list] = {}
        for folder in grass_folders:
            grass_cache[folder] = load_frames(folder)

        from ursina import color
        attempts = 0
        spawned  = 0
        while spawned < C.GRASS_COUNT and attempts < C.GRASS_COUNT * 3:
            attempts += 1
            rx = random.uniform(-(C.WORLD_HALF_X - 5), C.WORLD_HALF_X - 5)
            rz = random.uniform(-(C.WORLD_HALF_Z - 5), C.WORLD_HALF_Z - 5)

            if not inside_oval(rx, rz, C.WORLD_HALF_X - 5, C.WORLD_HALF_Z - 5):
                continue

            folder = random.choice(grass_folders)
            s  = C.GRASS_SCALE_MIN + random.random() * (C.GRASS_SCALE_MAX - C.GRASS_SCALE_MIN)
            ry = self._terrain.get_height(rx, rz) + s * 0.3

            grass = AnimatedEnvSprite(
                frames=grass_cache[folder],
                ping_pong=False,
                fps=14,
                pos=Vec3(rx, ry, rz),
                scale_xy=(s, s),
                col=color.rgb(38, 38, 38),
            )
            self._chunks.register(grass)
            spawned += 1

    # ── Onibi ───────────────────────────────────────────────────────────────

    def _spawn_onibi(self):
        from utils import load_frames
        onibi_frames = load_frames(C.asset('onibi'))

        for _ in range(C.ONIBI_GROUPS):
            angle  = random.uniform(0, 2 * math.pi)
            dist   = random.uniform(C.ONIBI_DIST_MIN, C.ONIBI_DIST_MAX)
            gcx    = math.cos(angle) * dist
            gcz    = math.sin(angle) * dist

            if not inside_oval(gcx, gcz, C.WORLD_HALF_X - 5, C.WORLD_HALF_Z - 5):
                continue

            gcy = self._terrain.get_height(gcx, gcz)
            count = random.randint(*C.ONIBI_PER_GROUP)

            for _ in range(count):
                ox = gcx + random.uniform(-5, 5)
                oz = gcz + random.uniform(-5, 5)
                oy = self._terrain.get_height(ox, oz) + random.uniform(C.ONIBI_FLOAT_MIN, C.ONIBI_FLOAT_MAX)
                oni = Onibi(frames=onibi_frames, pos=Vec3(ox, oy, oz))
                self._chunks.register(oni)
