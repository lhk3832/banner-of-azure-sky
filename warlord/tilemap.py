"""전장의 칸 지도와 길 찾기. 그래픽을 모른다.

지도는 가운데를 중심으로 180도 돌리면 겹친다. 그래서 어느 쪽에서 싸워도 조건이 같다.
"""

import heapq
import math
import random
import zlib

from . import config as C

PLAIN, FOREST, MOUNTAIN, WATER, BRIDGE, ROAD, FARM, VILLAGE = range(8)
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

    def _ridge(self, rng, kind, length):
        """산줄기나 긴 숲띠."""
        col, row = rng.randrange(C.COLS), rng.randrange(C.ROWS)
        angle = rng.random() * math.tau
        for _ in range(length):
            self._blob(rng, kind, int(col), int(row), rng.randint(1, 2))
            angle += rng.uniform(-0.6, 0.6)
            col += math.cos(angle) * 2
            row += math.sin(angle) * 2

    def _build(self, rng):
        # 숲 덩어리, 산 덩어리, 산줄기, 호수, 논밭, 마을
        forests, hills, ridges, lakes, farms, villages = {
            "plain": (14, 4, 1, 2, 12, 7), "autumn": (18, 6, 2, 1, 9, 5), "steppe": (5, 7, 4, 1, 2, 3),
            "forest": (46, 5, 2, 2, 4, 4), "mountain": (16, 22, 7, 1, 3, 3), "river": (16, 4, 1, 3, 8, 6),
            "lake": (18, 4, 1, 9, 7, 5)}[self.theme]
        for kind, count in ((FOREST, forests), (MOUNTAIN, hills)):
            for _ in range(count):
                self._blob(rng, kind, rng.randrange(C.COLS), rng.randrange(C.ROWS), rng.randint(2, 3))
        for _ in range(ridges):
            self._ridge(rng, MOUNTAIN, rng.randint(5, 9))
        for _ in range(lakes):
            self._blob(rng, WATER, rng.randrange(C.COLS), rng.randrange(C.ROWS), rng.randint(2, 4))
        if self.theme == "river":                     # 왼쪽 위에서 오른쪽 아래로 흐르는 강
            for i in range(C.COLS):
                mid = (i + 0.5) * C.ROWS / C.COLS + math.sin((i - C.COLS / 2) / 7) * 5
                for row in range(int(mid - 3), int(mid + 3)):
                    self._put(i, row, WATER)
        for kind, count in ((FARM, farms), (VILLAGE, villages)):
            for _ in range(count):
                col, row = rng.randrange(4, C.COLS - 4), rng.randrange(4, C.ROWS - 4)
                for dx in range(rng.randint(3, 5) if kind == FARM else 3):
                    for dy in range(rng.randint(2, 4) if kind == FARM else 2):
                        if self.grid[row + dy][col + dx] in (PLAIN, FOREST):
                            self._put(col + dx, row + dy, kind)
        for index, (col, row) in enumerate(CITY_CELLS):
            radius = 6 if index < 2 else 4
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 2):
                    if math.hypot(dx, dy) <= radius + 0.5:
                        self._put(col + dx, row + dy, PLAIN)
        home = C.HQ_CELLS[0]
        fort = dict(zip(C.FORT_IDS, C.FORT_CELLS))
        for a, b in ((home, fort["fa"]), (home, fort["fc"]), (fort["fa"], fort["fd"]), (fort["fa"], fort["fm"]),
                     (fort["fc"], fort["fm"]), (fort["fd"], fort["fg"])):
            self._road(a, b, rng.uniform(-7, 7), rng.uniform(-3.5, 3.5))   # 전쟁마다 길의 굽이가 다르다

    def _road(self, a, b, curve, wobble):
        """성과 성을 잇는 길. 산은 뚫고 강에는 다리를 놓아 언제나 지나갈 수 있다."""
        steps = max(abs(b[0] - a[0]), abs(b[1] - a[1])) * 2
        for i in range(steps + 1):
            t = i / steps
            bend = math.sin(t * math.pi) * curve + math.sin(t * math.tau) * wobble
            steep = abs(b[1] - a[1]) > abs(b[0] - a[0])      # 길에 가로지르는 방향으로 굽힌다
            col = max(0, min(C.COLS - 2, round(a[0] + (b[0] - a[0]) * t + (bend if steep else 0))))
            row = max(0, min(C.ROWS - 2, round(a[1] + (b[1] - a[1]) * t + (0 if steep else bend))))
            for c, r in ((col, row), (col + 1, row), (col, row + 1)):
                if 0 <= c < C.COLS and 0 <= r < C.ROWS:
                    kind = self.grid[r][c]
                    self._put(c, r, BRIDGE if kind in (WATER, BRIDGE) else ROAD)

    def terrain(self, col, row):
        return self.grid[row][col]

    def map_dry(self, col, row):
        """지도 안의 뭍인가."""
        return 0 <= col < C.COLS and 0 <= row < C.ROWS and self.grid[row][col] not in (WATER, BRIDGE)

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
