"""
systems/game_manager.py  –  Central game orchestrator
=======================================================
Owns all systems and the Ursina update/input hooks.
Call initialize() once after Ursina app is created.
"""

import math
from ursina import (
    Entity, Sky, AmbientLight, PointLight,
    camera, color,
    held_keys, mouse, window, application, Vec3, scene,
)
from ursina.prefabs.first_person_controller import FirstPersonController
from config import GameConfig as C
from systems.terrain      import TerrainSystem
from systems.chunk_manager import ChunkManager
from systems.boundary     import BoundarySystem
from systems.temple       import TempleSystem
from systems.ocean        import OceanSystem
from systems.sky_system   import SkySystem
from systems.forest       import ForestSystem
from entities.doomstring  import Doomstring
from entities.tele_hand   import TeleHand
from entities.gloomer     import Gloomer


class GameManager(Entity):
    """Singleton-style manager. Inherits Entity for update() hook."""

    def __init__(self):
        super().__init__()
        self.terrain  : TerrainSystem   | None = None
        self.chunks   : ChunkManager    | None = None
        self.ocean    : OceanSystem     | None = None
        self.player   = None
        self.doomstring = None
        self.hand     = None

    # ── Boot ────────────────────────────────────────────────────────────────

    def initialize(self):
        self._setup_scene()
        self._build_terrain()
        self._build_sky()
        self._build_boundary()
        self._build_temple()
        self._build_ocean()
        self._build_forest()
        self._build_player()
        self._build_npcs()
        print("[GameManager] Initialization complete.")

    # ── Ursina hooks ────────────────────────────────────────────────────────

    def update(self):
        if not self.player or not self.terrain:
            return

        # Clamp player inside oval (hard wall)
        px, pz = self.player.x, self.player.z
        frac = math.sqrt((px / C.WORLD_HALF_X) ** 2 + (pz / C.WORLD_HALF_Z) ** 2)
        if frac > 0.97:
            # Push inward
            scale = 0.95 / frac
            self.player.x *= scale
            self.player.z *= scale

        # Prevent falling through terrain
        terrain_y = self.terrain.get_height(self.player.x, self.player.z)
        if self.player.y < terrain_y:
            self.player.y = terrain_y
            self.player.air_time = 0
            self.player.grounded = True

        # Rescue from fall-through world
        if self.player.y < -60:
            self.player.position = Vec3(*C.PLAYER_START_POS)

        # Chunk manager tick
        self.chunks.update(self.player.position)

        # Ocean animation tick
        if self.ocean:
            self.ocean.update()

    def input(self, key):
        # Fullscreen toggle
        fs_combo = (
            key == 'f11' or
            (held_keys['alt']   and key == 'enter') or
            (held_keys['meta']  and key == 'up arrow') or
            (held_keys['super'] and key == 'up arrow')
        )
        if fs_combo:
            window.fullscreen = not window.fullscreen
            window.borderless = window.fullscreen
            return

        # Minimise / release mouse
        if key == 'escape':
            mouse.locked  = False
            mouse.visible = True
            try:
                window.minimized = True
            except Exception:
                from panda3d.core import WindowProperties
                wp = WindowProperties()
                wp.setMinimized(True)
                __import__('direct.showbase.ShowBase').base.win.requestProperties(wp)
            return

        # Quit
        if key == 'shift+q':
            application.quit()

    # ── Setup helpers ───────────────────────────────────────────────────────

    def _setup_scene(self):
        scene.fog_color   = color.rgb(*C.FOG_COLOR)
        scene.fog_density = C.FOG_DENSITY

    def _build_terrain(self):
        self.terrain = TerrainSystem()
        self.terrain.build()
        self.chunks  = ChunkManager()

    def _build_sky(self):
        sky = SkySystem()
        sky.build()

    def _build_boundary(self):
        bd = BoundarySystem(self.terrain)
        bd.build()

    def _build_temple(self):
        tm = TempleSystem(self.terrain)
        tm.build()

    def _build_ocean(self):
        self.ocean = OceanSystem(self.terrain)
        self.ocean.build()

    def _build_forest(self):
        forest = ForestSystem(self.terrain, self.chunks)
        forest.build()
        # Inject terrain ref into all Gloomer entities so they can snap to ground
        for chunk in self.chunks._chunks.values():
            for e in chunk.entities:
                if isinstance(e, Gloomer):
                    e._terrain_ref = self.terrain

    def _build_player(self):
        self.player = FirstPersonController(
            model='cube',
            color=color.clear,
            speed=C.PLAYER_SPEED,
            origin_y=-0.5,
        )
        self.player.cursor.visible = False
        self.player.gravity  = C.PLAYER_GRAVITY
        self.player.position = Vec3(*C.PLAYER_START_POS)

        AmbientLight(color=color.rgb(*C.AMBIENT_COLOR))
        PointLight(
            parent=self.player,
            position=(0, 2, 0),
            range=C.LANTERN_RANGE,
            color=color.rgb(*C.LANTERN_COLOR),
        )

        self.doomstring = Doomstring()
        self.hand       = TeleHand()

    def _build_npcs(self):
        """Cartographer silhouette near the temple entrance."""
        cx, cz = C.TEMPLE_CENTER_X, C.TEMPLE_CENTER_Z - C.TEMPLE_PILLAR_RADIUS - 5
        cy = self.terrain.get_height(cx, cz) + 5

        Entity(
            model='quad',
            texture=C.asset('cartographer_silhouette.png'),
            position=(cx, cy, cz),
            scale=(5, 10),
            billboard=True,
            color=color.black,
            unlit=True,
        )
