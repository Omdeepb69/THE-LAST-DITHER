"""
systems/chunk_manager.py  –  Spatial chunk system
===================================================
Entities are assigned to grid cells at spawn time.
Only cells within CHUNK_RADIUS of the player are active.
Active entities receive manual_update() calls spread across
UPDATE_BUCKETS buckets so not every entity updates every frame.
"""

from __future__ import annotations
import time as _time
from config import GameConfig as C


class _Chunk:
    __slots__ = ('entities', 'active')

    def __init__(self):
        self.entities: list = []
        self.active: bool = False


class ChunkManager:
    UPDATE_BUCKETS = 6      # spread animation updates across N frames

    def __init__(self):
        self._cell: float = C.CHUNK_SIZE
        self._offset: float = C.MAP_SIZE / 2
        self._chunks: dict[tuple[int, int], _Chunk] = {}
        self._active_chunks: list[_Chunk] = []
        self._buckets: list[list] = [[] for _ in range(self.UPDATE_BUCKETS)]
        self._bucket_idx: int = 0
        self._last_pchunk: tuple[int, int] = (99999, 99999)

    # ── Public API ─────────────────────────────────────────────────────────

    def register(self, entity) -> None:
        """Add *entity* to the appropriate chunk. Entity starts disabled."""
        cx = int((entity.x + self._offset) / self._cell)
        cz = int((entity.z + self._offset) / self._cell)
        key = (cx, cz)
        if key not in self._chunks:
            self._chunks[key] = _Chunk()
        self._chunks[key].entities.append(entity)
        entity.is_alive = getattr(entity, 'is_alive', True)
        try:
            entity.enabled = False
        except Exception:
            pass

    def update(self, player_pos) -> None:
        """Call every frame from the game update loop."""
        px = int((player_pos.x + self._offset) / self._cell)
        pz = int((player_pos.z + self._offset) / self._cell)
        coord = (px, pz)

        # ── Rebuild active set when player crosses chunk boundary ──
        if coord != self._last_pchunk:
            self._last_pchunk = coord
            self._deactivate_all()
            self._activate_around(px, pz)

        # ── Staggered animation updates ──
        self._bucket_idx = (self._bucket_idx + 1) % self.UPDATE_BUCKETS
        bucket = self._buckets[self._bucket_idx]
        dt = _time.perf_counter()   # unused; entities read ursina time.dt
        # Pass player_pos so entities can do distance-gated work
        for e in bucket:
            if getattr(e, 'is_alive', False):
                try:
                    e.manual_update(dt, player_pos)
                except Exception:
                    pass

    # ── Internal ───────────────────────────────────────────────────────────

    def _deactivate_all(self):
        for chunk in self._active_chunks:
            chunk.active = False
            for e in chunk.entities:
                if not getattr(e, 'is_alive', False):
                    continue
                try:
                    e.enabled = False
                except Exception:
                    pass
        self._active_chunks.clear()
        self._buckets = [[] for _ in range(self.UPDATE_BUCKETS)]

    def _activate_around(self, px: int, pz: int):
        r = C.CHUNK_RADIUS
        idx = 0
        for x in range(px - r, px + r + 1):
            for z in range(pz - r, pz + r + 1):
                chunk = self._chunks.get((x, z))
                if chunk is None:
                    continue
                chunk.active = True
                self._active_chunks.append(chunk)
                for e in chunk.entities:
                    if not getattr(e, 'is_alive', False):
                        continue
                    try:
                        e.enabled = True
                    except Exception:
                        pass
                    self._buckets[idx % self.UPDATE_BUCKETS].append(e)
                    idx += 1
