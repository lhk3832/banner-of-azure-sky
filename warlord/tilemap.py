"""전장의 칸 지도와 길 찾기. 그래픽을 모른다.

지도는 가운데를 중심으로 180도 돌리면 겹친다. 그래서 어느 쪽에서 싸워도 조건이 같다.
"""

import heapq
import math
import random
import zlib

from . import config as C

PLAIN, FOREST, MOUNTAIN, WATER, BRIDGE, ROAD = range(6)
CITY_CELLS = C.HQ_CELLS + C.FORT_CELLS
_cache = {}


def center(col, row):
    return col * C.TILE + C.TILE / 2, row * C.TILE + C.TILE / 2


def cell_at(x, y):
    return (max(0, min(C.COLS - 1, int(x // C.TILE))), max(0, min(C.ROWS - 1, int(y // C.TILE))))


def _turned(col, row):
    return C.COLS - 1 - col, C.ROWS - 1 - row


class TileMap:
    def __init__(self, war_id):
        self.theme = C.WARS[war_id]["theme"]
        self.grid = [[PLAIN] * C.COLS for _ in range(C.ROWS)]
        self._build(random.Random(zlib.crc32(war_id.encode())))

    def _put(self, col, row, kind):
        """한 칸과 그 맞은편 칸을 함께 칠한다."""
        for c, r in ((col, row), _turned(col, row)):
            if 0 <= c < C.COLS and 0 <= r < C.ROWS:
                self.grid[r][c] = kind

    def _blob(self, rng, kind, col, row, radius):
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if math.hypot(dx, dy) <= radius - rng.random() * 0.9:
                    self._put(col + dx, row + dy, kind)

    def _build(self, rng):
        forests, mountains = {"plain": (7, 3), "forest": (26, 3), "mountain": (9, 16), "river": (9, 3)}[self.theme]
        for kind, count in ((FOREST, forests), (MOUNTAIN, mountains)):
            for _ in range(count):
                self._blob(rng, kind, rng.randrange(C.COLS), rng.randrange(C.ROWS), rng.randint(2, 3))
        if self.theme == "river":                     # 왼쪽 위에서 오른쪽 아래로 흐르는 강
            for i in range(C.COLS):
                mid = (i + 0.5) * C.ROWS / C.COLS + math.sin((i - C.COLS / 2) / 6) * 3
                for row in range(int(mid - 3), int(mid + 3)):
                    self._put(i, row, WATER)
        for index, (col, row) in enumerate(CITY_CELLS):
            radius = 6 if index < 2 else 4
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 2):
                    if math.hypot(dx, dy) <= radius + 0.5:
                        self._put(col + dx, row + dy, PLAIN)
        home, foe = C.HQ_CELLS
        near, mid, far = C.FORT_CELLS
        for a, b in ((home, near), (near, mid), (home, mid), (mid, far), (far, foe), (mid, foe), (home, (44, 40)),
                     ((44, 40), far)):
            self._road(a, b)

    def _road(self, a, b):
        """성과 성을 잇는 길. 산은 뚫고 강에는 다리를 놓아 언제나 지나갈 수 있다."""
        steps = max(abs(b[0] - a[0]), abs(b[1] - a[1])) * 2
        for i in range(steps + 1):
            t = i / steps
            bend = math.sin(t * math.pi) * 2.5
            col = round(a[0] + (b[0] - a[0]) * t)
            row = round(a[1] + (b[1] - a[1]) * t + bend)
            for c, r in ((col, row), (col + 1, row), (col, row + 1)):
                if 0 <= c < C.COLS and 0 <= r < C.ROWS:
                    kind = self.grid[r][c]
                    self._put(c, r, BRIDGE if kind in (WATER, BRIDGE) else ROAD)

    def terrain(self, col, row):
        return self.grid[row][col]

    def passable(self, col, row):
        return 0 <= col < C.COLS and 0 <= row < C.ROWS and self.grid[row][col] not in (MOUNTAIN, WATER)

    def nearest_passable(self, col, row):
        for radius in range(0, max(C.COLS, C.ROWS)):
            ring = [(col + dx, row + dy) for dx in range(-radius, radius + 1) for dy in range(-radius, radius + 1)
                    if max(abs(dx), abs(dy)) == radius and self.passable(col + dx, row + dy)]
            if ring:
                return min(ring, key=lambda c: math.dist(c, (col, row)))
        return None

    def find_path(self, start, goal):
        """A*. start 를 뺀 칸 목록. 이미 거기면 [], 갈 수 없으면 None."""
        if start == goal:
            return []
        if not self.passable(*goal):
            return None
        came = {start: None}
        cost = {start: 0.0}
        queue = [(0.0, 0, start)]
        count = 0
        while queue:
            _, _, cell = heapq.heappop(queue)
            if cell == goal:
                route = []
                while cell != start:
                    route.append(cell)
                    cell = came[cell]
                return route[::-1]
            col, row = cell
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nxt = (col + dx, row + dy)
                if not self.passable(*nxt):
                    continue
                if dx and dy and not (self.passable(col + dx, row) and self.passable(col, row + dy)):
                    continue                          # 모서리를 비집고 지나가지 않는다
                kind = self.grid[nxt[1]][nxt[0]]
                step = (1.414 if dx and dy else 1.0) * {FOREST: 1 / C.FOREST_SLOW, ROAD: 0.85, BRIDGE: 0.85}.get(kind, 1.0)
                new = cost[cell] + step
                if new < cost.get(nxt, 1e18):
                    cost[nxt], came[nxt] = new, cell
                    count += 1
                    ax, ay = abs(nxt[0] - goal[0]), abs(nxt[1] - goal[1])
                    heapq.heappush(queue, (new + (max(ax, ay) + 0.414 * min(ax, ay)) * 0.85, count, nxt))
        return None


def load(war_id):
    if war_id not in _cache:
        _cache[war_id] = TileMap(war_id)
    return _cache[war_id]
