"""
systems/terrain.py  –  Terrain mesh + heightmap lookup
=======================================================
Generates the oval-bounded landscape. The terrain rises sharply
near the oval boundary to form the cliff base. A pre-baked heightmap
grid allows O(1) height queries from anywhere in the game.
"""

import math
from ursina import Entity, Plane, color, Vec3
from config import GameConfig as C
from utils import oval_fraction


class TerrainSystem:
    """Owns the ground Entity and the heightmap lookup grid."""

    def __init__(self):
        self._cell_size = C.TERRAIN_SCALE / C.TERRAIN_SUBDIVISIONS
        self._grid: list[list[float]] = []
        self.ground: Entity | None = None

    # ── Public API ─────────────────────────────────────────────────────────

    def build(self):
        """Generate mesh + bake heightmap. Call once at startup."""
        self._grid = [
            [0.0] * (C.TERRAIN_SUBDIVISIONS + 1)
            for _ in range(C.TERRAIN_SUBDIVISIONS + 1)
        ]

        model = Plane(subdivisions=(C.TERRAIN_SUBDIVISIONS, C.TERRAIN_SUBDIVISIONS))

        if hasattr(model, 'vertices'):
            new_verts = []
            for v in model.vertices:
                lx, lz = v[0], v[2]           # normalised [-0.5, 0.5]
                wx = lx * C.TERRAIN_SCALE
                wz = lz * C.TERRAIN_SCALE

                y = self._formula(wx, wz)

                ix = int(round((lx + 0.5) * C.TERRAIN_SUBDIVISIONS))
                iz = int(round((lz + 0.5) * C.TERRAIN_SUBDIVISIONS))
                if 0 <= ix <= C.TERRAIN_SUBDIVISIONS and 0 <= iz <= C.TERRAIN_SUBDIVISIONS:
                    self._grid[ix][iz] = y

                new_verts.append((lx, y, lz))

            model.vertices = new_verts
            model.generate()

        self.ground = Entity(
            model=model,
            scale=(C.TERRAIN_SCALE, 1, C.TERRAIN_SCALE),
            texture=C.asset('ground_ash.jpg'),
            texture_scale=(45, 45),
            color=color.rgb(6, 6, 6),
            collider='mesh',
        )

    def get_height(self, x: float, z: float) -> float:
        """Bi-linear interpolated height at world position (x, z)."""
        gx = (x + C.TERRAIN_SCALE / 2) / self._cell_size
        gz = (z + C.TERRAIN_SCALE / 2) / self._cell_size
        ix, iz = int(gx), int(gz)

        if ix < 0 or ix >= C.TERRAIN_SUBDIVISIONS or iz < 0 or iz >= C.TERRAIN_SUBDIVISIONS:
            return self._formula(x, z)

        rx, rz = gx - ix, gz - iz
        h00 = self._grid[ix    ][iz    ]
        h10 = self._grid[ix + 1][iz    ]
        h01 = self._grid[ix    ][iz + 1]
        h11 = self._grid[ix + 1][iz + 1]
        return (h00 * (1 - rx) + h10 * rx) * (1 - rz) + (h01 * (1 - rx) + h11 * rx) * rz

    # ── Internal ───────────────────────────────────────────────────────────

    def _formula(self, x: float, z: float) -> float:
        """Analytic height formula used both for baking and out-of-grid fallback."""
        h  = math.sin(x * C.HEIGHT_WAVE1_FREQ) * C.HEIGHT_WAVE1_AMP
        h += math.cos(z * C.HEIGHT_WAVE2_FREQ) * C.HEIGHT_WAVE2_AMP
        h += math.sin(x * C.HEIGHT_WAVE3_FREQ + z * C.HEIGHT_WAVE3_FREQ) * C.HEIGHT_WAVE3_AMP
        h += math.sin(x * C.HEIGHT_WAVE4_FREQ) * math.cos(z * C.HEIGHT_WAVE4_FREQ) * C.HEIGHT_WAVE4_AMP

        # Raise terrain near oval boundary to sculpt cliffs
        frac = oval_fraction(x, z, C.WORLD_HALF_X, C.WORLD_HALF_Z)
        if frac > C.CLIFF_FADE_START:
            t = (frac - C.CLIFF_FADE_START) / (1.0 - C.CLIFF_FADE_START)
            t = min(t, 1.0)
            h += (t ** C.CLIFF_STEEPNESS) * C.CLIFF_HEIGHT

        return h
