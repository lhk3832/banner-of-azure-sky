"""육각 칸 지도: 지형, 좌표, 길찾기. 그래픽과 네트워크를 모른다."""

import heapq
import math
import random

from . import config as C

PLAIN, FOREST, MOUNTAIN, RIVER, BRIDGE = range(5)


def center(col, row):
    return C.HEX_W * (col + 0.5 * (row & 1)) + C.HEX_W / 2, C.HEX * (1.5 * row + 1)


def cell_at(x, y):
    """점이 속한 칸 (가장 가까운 중심)."""
    row = int(round((y / C.HEX - 1) / 1.5))
    best = None
    for r in (row - 1, row, row + 1):
        if 0 <= r < C.ROWS:
            col = int(round((x - C.HEX_W / 2) / C.HEX_W - 0.5 * (r & 1)))
            col = max(0, min(C.COLS - 1, col))
            cx, cy = center(col, r)
            d = (cx - x) ** 2 + (cy - y) ** 2
            if best is None or d < best[0]:
                best = (d, col, r)
    return best[1], best[2]


def neighbors(col, row):
    odd = ((1, 0), (-1, 0), (1, -1), (0, -1), (1, 1), (0, 1))
    even = ((1, 0), (-1, 0), (0, -1), (-1, -1), (0, 1), (-1, 1))
    for dc, dr in (odd if row & 1 else even):
        c, r = col + dc, row + dr
        if 0 <= c < C.COLS and 0 <= r < C.ROWS:
            yield c, r


def hex_distance(a, b):
    def cube(p):
        x = p[0] - (p[1] - (p[1] & 1)) // 2
        return x, p[1], -x - p[1]

    ax, ay, az = cube(a)
    bx, by, bz = cube(b)
    return max(abs(ax - bx), abs(ay - by), abs(az - bz))


def _turned(x, y, turns):
    """가운데를 중심으로 120도씩 돌린 점."""
    a = math.radians(120 * turns)
    dx, dy = x - C.CENTER[0], y - C.CENTER[1]
    return (C.CENTER[0] + dx * math.cos(a) - dy * math.sin(a),
            C.CENTER[1] + dx * math.sin(a) + dy * math.cos(a))


def river_segments():
    """(이름, 한쪽 끝, 가운데, 다른 끝)."""
    out = []
    for name, angle in C.RIVERS:
        mid = C.around(C.RIVER_RADIUS, angle)
        tx, ty = -math.sin(math.radians(angle)), math.cos(math.radians(angle))
        out.append((name, (mid[0] - tx * C.RIVER_HALF_LEN, mid[1] - ty * C.RIVER_HALF_LEN), mid,
                    (mid[0] + tx * C.RIVER_HALF_LEN, mid[1] + ty * C.RIVER_HALF_LEN)))
    return out


def _build():
    rng = random.Random(3)
    grid = [[PLAIN] * C.COLS for _ in range(C.ROWS)]
    cities = [(c[2], c[3]) for c in C.CITIES]

    def near_city(cell, limit):
        return any(hex_distance(cell, city) <= limit for city in cities)

    def paint(x, y, kind, keep, chance):
        """한 자리를 정하고 세 나라 쪽에 똑같이 칠한다."""
        rolls = [rng.random() for _ in range(7)]
        for turns in range(3):
            tx, ty = _turned(x, y, turns)
            if not (0 <= tx < C.MAP_W and 0 <= ty < C.MAP_H):
                continue
            col, row = cell_at(tx, ty)
            for roll, cell in zip(rolls, [(col, row), *neighbors(col, row)]):
                if roll < chance and not near_city(cell, keep):
                    grid[cell[1]][cell[0]] = kind

    for _ in range(26):                                       # 숲
        paint(rng.uniform(0, C.MAP_W), rng.uniform(0, C.MAP_H), FOREST, 1, 0.55)
    for radius, angle in ((520, -150), (1250, -125), (1300, -175), (1500, -60)):
        paint(*C.around(radius, angle), MOUNTAIN, 2, 0.8)
    for row in range(C.ROWS):                                 # 강과 다리
        for col in range(C.COLS):
            x, y = center(col, row)
            for _, a, mid, b in river_segments():
                dx, dy = b[0] - a[0], b[1] - a[1]
                t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
                if math.hypot(x - a[0] - dx * t, y - a[1] - dy * t) < 56 and not near_city((col, row), 1):
                    bridge = math.hypot(x - mid[0], y - mid[1]) < C.BRIDGE_HALF
                    grid[row][col] = BRIDGE if bridge else RIVER
    return grid

TERRAIN = _build()


def terrain(col, row):
    return TERRAIN[row][col]


def passable(col, row):
    return TERRAIN[row][col] not in (MOUNTAIN, RIVER)


def find_path(start, goal):
    """칸 단위 A*. 시작 칸을 뺀 경로. 갈 수 없으면 None."""
    if not passable(*goal):
        return None
    if start == goal:
        return []
    frontier = [(0, 0, start)]
    came = {start: None}
    cost = {start: 0.0}
    count = 0
    while frontier:
        _, _, cur = heapq.heappop(frontier)
        if cur == goal:
            path = []
            while cur != start:
                path.append(cur)
                cur = came[cur]
            return path[::-1]
        for nxt in neighbors(*cur):
            if not passable(*nxt):
                continue
            step = cost[cur] + (1.6 if TERRAIN[nxt[1]][nxt[0]] == FOREST else 1.0)
            if step < cost.get(nxt, math.inf):
                cost[nxt] = step
                came[nxt] = cur
                count += 1
                heapq.heappush(frontier, (step + hex_distance(nxt, goal), count, nxt))
    return None
