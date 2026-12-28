"""
config.py  –  Central configuration for The Last Dither
All tuneable constants live here. No magic numbers in game code.
"""

import os


class GameConfig:
    # ── Window ──────────────────────────────────────────────────────────────
    WINDOW_TITLE  = "The Last Dither"
    WINDOW_SIZE   = (1536, 864)

    # ── World / Terrain ──────────────────────────────────────────────────────
    # Oval boundary (half-extents in world units)
    WORLD_HALF_X  = 160          # semi-axis along X
    WORLD_HALF_Z  = 110          # semi-axis along Z (shorter = oval)

    TERRAIN_SUBDIVISIONS = 80    # lower = faster; 80 gives good quality
    TERRAIN_SCALE        = 320   # world units the plane covers

    # Terrain height formula weights
    HEIGHT_WAVE1_FREQ  = 0.04
    HEIGHT_WAVE1_AMP   = 2.5
    HEIGHT_WAVE2_FREQ  = 0.04
    HEIGHT_WAVE2_AMP   = 2.5
    HEIGHT_WAVE3_FREQ  = 0.18
    HEIGHT_WAVE3_AMP   = 0.9
    HEIGHT_WAVE4_FREQ  = 0.45
    HEIGHT_WAVE4_AMP   = 0.4

    # Rim cliff area – terrain raised near boundary
    CLIFF_FADE_START  = 0.72     # fraction of oval radius where cliffs begin
    CLIFF_HEIGHT      = 28       # how tall the rim raises
    CLIFF_STEEPNESS   = 6        # exponent – higher = sharper cliff wall

    # Temple end  (+Z direction)
    TEMPLE_CENTER_Z   =  90
    TEMPLE_CENTER_X   =   0

    # Ocean end  (-Z direction)
    OCEAN_CENTER_Z    = -90
    OCEAN_CENTER_X    =   0
    OCEAN_WIDTH       =  60      # half-width of ocean plane
    OCEAN_DEPTH       =  30      # how far back the ocean extends

    # ── Fog ─────────────────────────────────────────────────────────────────
    FOG_COLOR   = (0, 0, 0)
    FOG_DENSITY = 0.018

    # ── Lighting ────────────────────────────────────────────────────────────
    AMBIENT_COLOR  = (8, 8, 8)
    LANTERN_COLOR  = (255, 230, 200)
    LANTERN_RANGE  = 28

    # ── Player ──────────────────────────────────────────────────────────────
    PLAYER_SPEED        = 8
    PLAYER_SPEED_PULLED = 4
    PLAYER_GRAVITY      = 0.5
    PLAYER_START_POS    = (0, 10, 0)

    # ── Chunk System ────────────────────────────────────────────────────────
    CHUNK_SIZE      = 32
    CHUNK_RADIUS    = 2          # chunks loaded around player (square)
    MAP_SIZE        = 320        # must match or exceed TERRAIN_SCALE

    # ── Forest ──────────────────────────────────────────────────────────────
    TREE_COUNT      = 600
    GRASS_COUNT     = 3000
    TREE_CLEAR_R    = 18         # no trees within this radius of origin
    TREE_SCALE_MIN  = 7
    TREE_SCALE_MAX  = 13
    GRASS_SCALE_MIN = 1.8
    GRASS_SCALE_MAX = 3.2
    GLOOMER_CHANCE  = 0.05       # prob of gloomer per tree

    # ── Onibi (fire spirits) ─────────────────────────────────────────────────
    ONIBI_GROUPS     = 8
    ONIBI_PER_GROUP  = (3, 4)
    ONIBI_DIST_MIN   = 55
    ONIBI_DIST_MAX   = 110
    ONIBI_FLOAT_MIN  = 3
    ONIBI_FLOAT_MAX  = 6
    ONIBI_SPEED_MIN  = 1.5
    ONIBI_SPEED_MAX  = 3.0

    # ── Gloomer ──────────────────────────────────────────────────────────────
    GLOOMER_SPEED        = 4.0
    GLOOMER_TRIGGER_DIST = 12
    GLOOMER_RESET_DIST   = 25
    GLOOMER_CATCH_DIST   = 2.5
    GLOOMER_FPS          = 14

    # ── Stars ────────────────────────────────────────────────────────────────
    STAR_COUNT      = 900
    STAR_RADIUS_MIN = 85
    STAR_RADIUS_MAX = 145
    STAR_SCALE_MIN  = 5.5
    STAR_SCALE_MAX  = 9.5
    STAR_FPS_MIN    = 8
    STAR_FPS_MAX    = 16

    # ── Cliffs / Boundary wall ───────────────────────────────────────────────
    CLIFF_BILLBOARD_LAYERS   = 3     # parallax depth layers
    CLIFF_SEGMENT_COUNT      = 80    # segments around the oval perimeter
    CLIFF_BILLBOARD_HEIGHT   = 18    # visual height of each cliff quad
    CLIFF_LAYER_DEPTH_STEP   = 1.2   # Z separation between parallax layers

    # ── Temple ───────────────────────────────────────────────────────────────
    TEMPLE_PILLAR_COUNT  = 8
    TEMPLE_PILLAR_RADIUS = 12
    TEMPLE_PILLAR_HEIGHT = 10

    # ── Ocean ────────────────────────────────────────────────────────────────
    OCEAN_WAVE_ROWS   = 5
    OCEAN_WAVE_SPEED  = 0.4
    OCEAN_COLOR       = (5, 10, 20)

    # ── Doomstring (bow) ──────────────────────────────────────────────────────
    BOW_DEFAULT_FOV = 90
    BOW_AIMED_FOV   = 72
    BOW_SWAY_AMOUNT = 0.02
    BOW_SWAY_SPEED  = 4
    BOW_BOB_AMOUNT  = 0.05
    BOW_BOB_SPEED   = 10

    # ── Arrow ─────────────────────────────────────────────────────────────────
    ARROW_SPEED    = 150
    ARROW_LIFETIME = 2.0
    ARROW_MAX_BOOMS = 5
    BOOM_INTERVAL   = 10

    # ── Asset paths ───────────────────────────────────────────────────────────
    ASSETS_DIR = os.path.join(".", "assets")

    @classmethod
    def asset(cls, *parts):
        return os.path.join(cls.ASSETS_DIR, *parts)
