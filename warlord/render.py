"""전장을 도트 그림으로 그린다. 서버에서 받은 상태만 보고 그린다."""

import math
import random
import zlib

import pygame

from . import art
from . import cinema
from . import duel as duel_scene
from . import config as C
from . import tilemap
from .pixel import (CREAM, GOLD, GREEN, H, INK, MUTED, RED, W, bar, button, panel, shade, text, width, wrap)
from .tutorial import STEPS, TARGET

TOP = 18                                     # 위쪽 알림 띠의 높이
CAM_X = (0, C.MAP_W - W)
CAM_Y = (-TOP, C.MAP_H - H)
ROSTER_W = 104
MINI_W, MINI_H = 100, 60


_FACES = {}


def once_big(name, faction):
    key = (name, faction, art.ERA)
    if key not in _FACES:
        _FACES[key] = pygame.transform.scale(art.portrait(name, faction), (78, 78))
    return _FACES[key]


class GameView:
    """서버 상태를 받아 부드럽게 움직이도록 보간하고 알림을 관리한다."""

    def __init__(self):
        self.state = None
        self.pos = {}            # 부대 id -> [x, y, 목표 x, 목표 y]
        self.fx = []             # [남은시간, x, y, 나라, 이름]
        self.cine = None         # 계략 장면: {t, title, text, who, faction, zone}
        self.zones = []          # [남은시간, 전체시간, 종류, x, y, 반지름, 이름]  도술·계략의 효과
        self.log = []            # [문장, 색, 남은시간]
        self.banner = None       # [문장, 색, 남은시간]
        self.clock = 0.0

    def apply(self, state):
        self.state = state
        seen = set()
        for a in state["a"]:
            seen.add(a["id"])
            p = self.pos.get(a["id"])
            if p is None or math.hypot(a["x"] - p[2], a["y"] - p[3]) > 120:
                self.pos[a["id"]] = [a["x"], a["y"], a["x"], a["y"]]
            else:
                p[2], p[3] = a["x"], a["y"]
        for key in [k for k in self.pos if k not in seen]:
            del self.pos[key]
        for e in state["ev"]:
            self._event(e)

    def say(self, value, color, life=9.0):
        self.log.append([value, color, life])
        del self.log[:-4]

    def _event(self, e):
        kind = e[0]
        if kind == "msg":
            self.say(e[1], shade(C.FACTION_COLORS[e[2]], 1.6) if e[2] is not None else GOLD)
        elif kind == "chat":
            self.say(f"[{e[1]}] {e[3]}", shade(C.FACTION_COLORS[e[2]], 1.7), 14.0)
        elif kind == "die":
            self.fx.append([2.4, e[1], e[2], e[3], e[4]])
        elif kind == "fx":
            _, what, x, y, r, secs, title, words, who, faction, cine, story = e
            life = max(2.0, min(float(secs), 7.0))
            zone = [life, life, what, x, y, r, title] if r else None
            if cine and not self.cine:                      # 싸움이 멈추고 장면이 나온 뒤에 효과가 펼쳐진다
                state = self.state
                team = next((a["tm"] for a in state["a"] if a["f"] == faction), None)
                target = state["me"] if team == state["foe"] else state["foe"]       # 효과를 받는 쪽
                self.cine = {"t": 0.0, "title": title, "story": story, "who": who, "faction": faction, "zone": zone,
                             "kind": what, "text": words, "target": target}
            else:
                if zone:
                    self.zones.append(zone)
                self.banner = [title, (255, 214, 120), 3.0]
        elif kind == "capture":
            self.banner = [f"{e[5] if len(e) > 5 else C.FACTION_NAMES[e[3]]}, {e[4]} 점령!", shade(C.FACTION_COLORS[e[3]], 1.6), 2.6]

    def update(self, dt):
        self.clock += dt
        if self.cine:
            self.cine["t"] += dt
            ready = C.CINE_IN + C.CINE_PANELS * C.CINE_PANEL
            if self.cine["zone"] and self.cine["t"] >= ready:
                self.zones.append(self.cine["zone"])
                self.cine["zone"] = None
            if self.cine["t"] >= C.CINE_TOTAL:
                self.cine = None
        k = 1 - math.exp(-dt * 9)
        for uid, p in self.pos.items():
            tx, ty = p[2], p[3]
            p[0] += (tx - p[0]) * k
            p[1] += (ty - p[1]) * k
        for f in self.fx:
            f[0] -= dt
        self.fx = [f for f in self.fx if f[0] > 0]
        for z in self.zones:
            z[0] -= dt
        self.zones = [z for z in self.zones if z[0] > 0]
        for line in self.log:
            line[2] -= dt
        self.log = [line for line in self.log if line[2] > 0]
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None


GROUNDS = {"plain": (132, 158, 78), "autumn": (164, 142, 74), "steppe": (172, 154, 104), "forest": (104, 140, 70),
           "mountain": (146, 144, 92), "river": (120, 156, 86), "lake": (112, 156, 104)}


def paint_map(war_id):
    """전장 바닥 전체를 한 장으로 그린다. (그림, 물 칸 목록)"""
    tiles = tilemap.load(war_id)
    theme = tiles.theme
    image = pygame.Surface((C.MAP_W, C.MAP_H))
    rng = random.Random(zlib.crc32(war_id.encode()) + 5)
    ground = GROUNDS[theme]
    size = C.TILE
    image.fill(ground)

    def spot(margin=0):
        return rng.randrange(margin, C.MAP_W - margin), rng.randrange(margin, C.MAP_H - margin)

    zones = [shade(ground, 0.9), shade(ground, 1.1), (ground[0] + 18, ground[1] + 2, ground[2] - 14),
             (ground[0] - 14, ground[1] + 8, ground[2] + 6)]
    for _ in range(90):                                      # 넓게 번지는 땅 빛깔
        x, y = spot()
        color = rng.choice(zones)
        for _ in range(9):
            w, h = rng.randint(40, 110), rng.randint(20, 54)
            pygame.draw.ellipse(image, color, (x + rng.randint(-70, 70), y + rng.randint(-40, 40), w, h))
    for _ in range(1800):                                    # 얼룩
        x, y = spot()
        base = image.get_at((x, y))[:3]
        pygame.draw.ellipse(image, shade(base, rng.choice((0.92, 1.08))), (x, y, rng.randint(10, 30), rng.randint(5, 14)))
    for _ in range(12000):                                   # 풀포기
        x, y = spot()
        color = shade(image.get_at((x, y))[:3], rng.choice((0.76, 1.24)))
        pygame.draw.line(image, color, (x, y), (x, y - 2))
        pygame.draw.line(image, color, (x + 2, y), (x + 3, y - 2))
    petals = [(244, 232, 150), (240, 240, 230), (236, 150, 140), (176, 156, 232)]
    for _ in range(130):                                     # 들꽃 무리
        x, y = spot(10)
        color = rng.choice(petals)
        for _ in range(rng.randint(3, 9)):
            px, py = x + rng.randint(-9, 9), y + rng.randint(-6, 6)
            pygame.draw.rect(image, color, (px, py, 2, 2))
            pygame.draw.line(image, (70, 110, 56), (px, py + 2), (px, py + 3))

    water = []
    wet = (tilemap.WATER, tilemap.BRIDGE)
    cells = [(col, row, tiles.terrain(col, row)) for row in range(C.ROWS) for col in range(C.COLS)]
    for col, row, kind in cells:
        x, y = col * size, row * size
        if kind in wet:
            water.append((x, y))
            pygame.draw.rect(image, (66, 122, 156), (x, y, size, size))
            for dx, dy, side in ((0, -1, (x, y, size, 3)), (0, 1, (x, y + size - 3, size, 3)),
                                 (-1, 0, (x, y, 3, size)), (1, 0, (x + size - 3, y, 3, size))):
                c, rr = col + dx, row + dy
                if 0 <= c < C.COLS and 0 <= rr < C.ROWS and tiles.terrain(c, rr) not in wet:
                    pygame.draw.rect(image, (196, 178, 128), side)
        elif kind == tilemap.FOREST:
            pygame.draw.rect(image, shade(ground, 0.82), (x, y, size, size))
        elif kind == tilemap.FARM:                           # 논밭: 이랑
            crop = [(186, 160, 78), (116, 158, 66), (146, 112, 72)][(col // 4 + row // 3) % 3]
            pygame.draw.rect(image, crop, (x, y, size, size))
            for i in range(1, size, 4):
                pygame.draw.line(image, shade(crop, 0.74), (x, y + i), (x + size - 1, y + i))
                for px in range(x + 1, x + size, 5):
                    image.set_at((px, y + i + 1), shade(crop, 1.36))
            pygame.draw.rect(image, (128, 102, 68), (x, y, size, size), 1)
    road = [(c * size + size // 2 + rng.randint(-2, 2), rr * size + size // 2 + rng.randint(-2, 2))
            for c, rr, kind in cells if kind == tilemap.ROAD]
    for radius, color in ((13, shade((188, 162, 112), 0.86)), (11, (188, 162, 112))):
        for point in road:
            pygame.draw.circle(image, color, point, radius)
    for x, y in road:
        for _ in range(4):
            px, py = x + rng.randint(-7, 7), y + rng.randint(-7, 7)
            pygame.draw.rect(image, rng.choice([(166, 140, 96), (208, 184, 134), (146, 130, 100)]), (px, py, 2, 1))
    for col, row, kind in cells:
        x, y = col * size, row * size
        if kind == tilemap.BRIDGE:
            for i in range(0, size, 4):
                pygame.draw.rect(image, (166, 122, 80) if i % 8 else (146, 104, 68), (x + i, y, 4, size))
            pygame.draw.line(image, (96, 62, 44), (x, y), (x + size - 1, y))
            pygame.draw.line(image, (96, 62, 44), (x, y + size - 1), (x + size - 1, y + size - 1))

    def open_ground(x, y):
        col, row = tilemap.cell_at(x, y)
        return tiles.terrain(col, row) == tilemap.PLAIN and all(
            math.dist((col, row), cell) > 5 for cell in tilemap.CITY_CELLS)

    for _ in range(420):                                     # 바위와 덤불
        x, y = spot(8)
        if not open_ground(x, y):
            continue
        if rng.random() < (0.6 if theme in ("steppe", "mountain") else 0.25):
            w = rng.randint(5, 10)
            pygame.draw.ellipse(image, (70, 62, 60), (x - 1, y - 1, w + 2, w * 2 // 3 + 2))
            pygame.draw.ellipse(image, (150, 142, 134), (x, y, w, w * 2 // 3))
            pygame.draw.line(image, (196, 190, 180), (x + 2, y + 1), (x + w // 2, y + 1))
        else:
            leaf = (176, 112, 52) if theme == "autumn" else (78, 122, 58)
            pygame.draw.ellipse(image, shade(leaf, 0.5), (x - 1, y + 2, 14, 6))
            for dx, dy in ((0, 1), (4, -2), (8, 1)):
                pygame.draw.circle(image, shade(leaf, 1.0 + dy * 0.06), (x + dx + 2, y + dy + 2), 3)
    for x, y in water:                                       # 물가의 갈대
        if rng.random() < 0.3:
            col, row = x // size, y // size
            if any(tiles.map_dry(col + dx, row + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                for i in range(4):
                    px = x + 2 + i * 3 + rng.randint(-1, 1)
                    pygame.draw.line(image, (150, 160, 80), (px, y + 12), (px + rng.randint(-1, 2), y + 3))
                    image.set_at((px, y + 3), (120, 84, 52))
    for col, row, kind in cells:                             # 나무·산·집은 위에서 아래 순서로
        x, y = col * size, row * size
        if kind == tilemap.FOREST:
            for dx, dy in ((-2, -10), (6, -4)):
                tree = art.autumn_tree(rng.randrange(6)) if theme == "autumn" else art.tree(rng.randrange(6))
                image.blit(tree, (x + dx + rng.randint(-2, 2), y + dy + rng.randint(-2, 2)))
        elif kind == tilemap.MOUNTAIN:
            image.blit(art.mountain(rng.randrange(3)), (x - 10 + rng.randint(-3, 3), y - 14 + rng.randint(-3, 3)))
        elif kind == tilemap.VILLAGE:
            if (col + row * 2) % 3 == 0:
                art.house(image, x + 8, y + 14, rng.choice((14, 18)),
                          rng.choice([(150, 86, 62), (108, 100, 112), (178, 146, 80)]))
            elif rng.random() < 0.25:
                pygame.draw.ellipse(image, (120, 92, 60), (x + 3, y + 6, 10, 7))
                pygame.draw.ellipse(image, (214, 180, 96), (x + 4, y + 3, 8, 8))
        elif kind == tilemap.PLAIN and rng.random() < 0.012:
            tree = art.autumn_tree(rng.randrange(6)) if theme == "autumn" else art.tree(rng.randrange(6))
            image.blit(tree, (x, y - 6))
    return image, water


class Renderer:
    def __init__(self, war_id):
        self.war_id = war_id
        self.ground, self.water = paint_map(war_id)
        self.cam = [0.0, float(CAM_Y[1])]
        self.mini = pygame.transform.smoothscale(self.ground, (MINI_W, MINI_H))
        self.mini_rect = pygame.Rect(6, H - MINI_H - 6, MINI_W, MINI_H)
        self.roster = []                 # (Rect, 부대 id)
        self.buttons = {}
        self.blocks = []
        self.army_marks = []             # (Rect, 부대)
        self.city_marks = []             # (Rect, 성 id)

    # ---------------------------------------------------------------- 카메라
    def pan(self, dx, dy):
        self.cam[0] = max(CAM_X[0], min(CAM_X[1], self.cam[0] + dx))
        self.cam[1] = max(CAM_Y[0], min(CAM_Y[1], self.cam[1] + dy))

    def look_at(self, x, y):
        self.cam = [x - (W - ROSTER_W) / 2, y - H / 2]
        self.pan(0, 0)

    def screen_of(self, x, y):
        return int(round(x - int(self.cam[0]))), int(round(y - int(self.cam[1])))

    def map_of(self, pos):
        return pos[0] + int(self.cam[0]), pos[1] + int(self.cam[1])

    # ---------------------------------------------------------------- 그리기
    def draw(self, surface, view, ui, tutorial=None):
        state = view.state
        me = state["me"]
        selected = ui.get("selected")
        clock = view.clock
        duel = state.get("duel")
        if duel and duel["state"] == "on":                    # 일대일 승부: 화면이 바뀌고 둘만 싸운다
            last = duel["last"]
            if last and last["n"] != getattr(self, "_duel_n", None):
                self._duel_n, self._duel_t0 = last["n"], clock
            elif not last:
                self._duel_n, self._duel_t0 = None, clock
            self.blocks, self.buttons = [], {}
            self.buttons = duel_scene.draw(surface, duel, state["war"], me, clock, clock - self._duel_t0, me == C.WEI,
                                           ui.get("mouse", (-1, -1)))
            return
        self._duel_n = None
        cx, cy = int(self.cam[0]), int(self.cam[1])
        surface.fill(INK)
        surface.blit(self.ground, (-cx, -cy))
        for x, y in self.water:                               # 물결
            sx, sy = x - cx, y - cy
            if -16 < sx < W and -16 < sy < H and (x // 16 * 7 + y // 16 * 3) % 3 == 0:
                shift = int(clock * 6 + x // 16) % 12
                pygame.draw.line(surface, (150, 196, 214), (sx + shift, sy + 7), (sx + shift + 3, sy + 7))

        for city in state["c"]:                               # 성 둘레의 땅
            if city["owner"] in (state["me"], state["foe"]):
                self._territory(surface, city, clock)
        self._paths(surface, view, state, selected)
        self._zones(surface, view)

        things = [(c["y"] + (30 if c["hq"] else 20), 0, c) for c in state["c"]]
        things += [(view.pos[a["id"]][1], 1, a) for a in state["a"]]
        self.army_marks, self.city_marks = [], []
        for _, kind, thing in sorted(things, key=lambda item: (item[0], item[1])):
            if kind == 0:
                self._city(surface, thing, clock)
            else:
                self._army(surface, view, thing, selected, me, clock)
        self._combat(surface, view, state)
        for city in state["c"]:
            self._city_label(surface, city, tutorial, clock)
        placed = []
        for a in sorted(state["a"], key=lambda a: -view.pos[a["id"]][1]):
            self._army_label(surface, view, a, selected, placed)
        self._deaths(surface, view)

        self.blocks, self.buttons = [], {}
        self._top_bar(surface, state, me, ui)
        self._status(surface, state)
        self._roster(surface, state, me, selected)
        self._selected_panel(surface, state, me, selected, ui)
        self._minimap(surface, view, state, me, tutorial)
        self._log(surface, view, ui.get("chat"))
        if tutorial and tutorial.active and state["winner"] is None:
            self._tutorial(surface, view, tutorial, me)
        elif ui.get("help"):
            self._help(surface)
        self._spectate(surface, state, ui)
        self._duel(surface, state, me, ui)
        self._banners(surface, view, state, me)
        self._cinematic(surface, view)

    def _territory(self, surface, city, clock):
        sx, sy = self.screen_of(city["x"], city["y"])
        rx, ry = (96, 70) if city["hq"] else (64, 46)
        if not (-rx < sx < W + rx and -ry < sy < H + ry):
            return
        color = shade(C.FACTION_COLORS[city["owner"]], 1.35)
        count = 72 if city["hq"] else 48
        for i in range(count):
            a = i * math.tau / count + clock * 0.05
            pygame.draw.rect(surface, color, (sx + math.cos(a) * rx, sy + math.sin(a) * ry, 3, 2))

    def _paths(self, surface, view, state, selected):
        for a in state["a"]:
            if not a["path"]:
                continue
            chosen = a["id"] == selected
            points = [view.pos[a["id"]][:2], *a["path"]]
            carry = (view.clock * 18) % 9
            for (ax, ay), (bx, by) in zip(points, points[1:]):
                length = math.hypot(bx - ax, by - ay)
                if length < 1:
                    continue
                d = carry
                while d < length:
                    x, y = self.screen_of(ax + (bx - ax) * d / length, ay + (by - ay) * d / length)
                    pygame.draw.rect(surface, INK, (x - 1, y - 1, 4, 4) if chosen else (x, y, 3, 3))
                    pygame.draw.rect(surface, GOLD if chosen else CREAM, (x, y, 2, 2))
                    d += 9
                carry = d - length
            ex, ey = self.screen_of(*a["path"][-1])
            pygame.draw.ellipse(surface, GOLD if chosen else CREAM, (ex - 7, ey - 4, 14, 8), 1)

    def _city(self, surface, city, clock):
        sx, sy = self.screen_of(city["x"], city["y"])
        image = art.city(city["owner"], city["hq"])
        rect = image.get_rect(center=(sx, sy - 8))
        if not rect.colliderect(surface.get_rect()):
            return
        surface.blit(image, rect)
        self.city_marks.append((rect, city["id"]))
        flag = art.flag(city["owner"], int(clock * 3) % 2, 24)
        for x in (rect.x - 6, rect.right - 10):
            surface.blit(flag, (x, rect.bottom - 30))

    def _city_label(self, surface, city, tutorial, clock):
        sx, sy = self.screen_of(city["x"], city["y"])
        top = sy - (70 if city["hq"] else 50)
        wanted = tutorial and tutorial.active and tutorial.step[0] in ("attack", "capture") and city["id"] == TARGET
        if not (-60 < sx < W + 60 and -20 < top < H):
            if wanted:
                self._edge_arrow(surface, sx, sy, clock)
            return
        owner = city["owner"]
        label = f"{C.FACTION_HANJA[owner]} {city['name']}".strip()
        box = pygame.Rect(0, 0, width(label) + 12, 17)
        box.midtop = (sx, top)
        pygame.draw.rect(surface, INK, box.inflate(2, 2))
        pygame.draw.rect(surface, shade(C.FACTION_COLORS[owner], 0.62), box)
        pygame.draw.rect(surface, GOLD if city["hq"] else MUTED, box, 1)
        text(surface, label, (box.centerx, box.centery), CREAM, anchor="center")
        bar(surface, (sx - 24, box.bottom + 2, 48, 3), city["g"] / city["max"], (230, 196, 110))
        if city["alarm"] and int(clock * 4) % 2:
            text(surface, "공격받는 중!", (sx, top - 8), (255, 140, 110), anchor="center")
        if wanted:
            lift = int(math.sin(clock * 6) * 4)
            pts = [(sx - 8, top - 22 + lift), (sx + 8, top - 22 + lift), (sx, top - 10 + lift)]
            pygame.draw.polygon(surface, GOLD, pts)
            pygame.draw.polygon(surface, INK, pts, 1)

    def _edge_arrow(self, surface, sx, sy, clock):
        angle = math.atan2(sy - H / 2, sx - W / 2)
        cx, cy = W / 2 + math.cos(angle) * (150 + math.sin(clock * 6) * 5), H / 2 + math.sin(angle) * 110
        pts = [(cx + math.cos(angle + turn) * r, cy + math.sin(angle + turn) * r)
               for turn, r in ((0, 17), (2.4, 13), (math.pi, 5), (-2.4, 13))]
        pygame.draw.polygon(surface, GOLD, pts)
        pygame.draw.polygon(surface, INK, pts, 1)

    def _army(self, surface, view, a, selected, me, clock):
        art.set_era(C.WARS[view.state["war"]]["year"])
        x, y = view.pos[a["id"]][:2]
        sx, sy = self.screen_of(x, y)
        if not (-50 < sx < W + 50 and -30 < sy < H + 50):
            return
        face = a["face"]
        moving = a["move"] or a["fight"]
        frame = int(clock * 6 + a["id"]) % 2 if moving else 0
        color = shade(C.FACTION_COLORS[a["f"]], 1.4)
        if a["id"] == selected:
            pygame.draw.ellipse(surface, GOLD, (sx - 22, sy - 8, 44, 18), 2)
        else:
            pygame.draw.ellipse(surface, color if a["tm"] == me else shade(color, 0.8), (sx - 17, sy - 6, 34, 13), 1)
        count = max(2, min(8, int(a["t"] // 620) + 1))
        lunge = int(max(0.0, math.sin(clock * 9 + a["id"])) * 3) * face if a["fight"] else 0
        slots = [(-19, -4), (-19, 8), (-31, 2), (-31, 14), (-8, 13), (-43, -4), (-43, 9), (4, 16)][:count]
        for i, (dx, dy) in sorted(enumerate(slots), key=lambda s: s[1][1]):
            if dy > 3:
                continue
            self._soldier(surface, a, sx + dx * face + lunge, sy + dy, (frame + i) % 2, face)
        rider = art.rider(a["n"], a["f"], frame, face)
        surface.blit(rider, (sx - rider.get_width() // 2 + lunge, sy - rider.get_height() + 6 - frame))
        for i, (dx, dy) in sorted(enumerate(slots), key=lambda s: s[1][1]):
            if dy > 3:
                self._soldier(surface, a, sx + dx * face + lunge, sy + dy, (frame + i) % 2, face)
        self.army_marks.append((pygame.Rect(sx - 16, sy - 30, 32, 38), a))

    def _soldier(self, surface, a, x, y, frame, face):
        image = art.soldier(a["f"], a["k"], frame, face)
        surface.blit(image, (x - image.get_width() // 2, y - image.get_height() + 3))

    def _army_label(self, surface, view, a, selected, placed):
        sx, sy = self.screen_of(*view.pos[a["id"]][:2])
        if not (-40 < sx < W + 40 and 0 < sy < H + 40):
            return
        color = shade(C.FACTION_COLORS[a["f"]], 1.35)
        box = pygame.Rect(0, 0, max(32, width(a["n"]) + 4), 18)
        box.midtop = (sx, sy - 56)
        for _ in range(4):
            if box.collidelist(placed) < 0:
                break
            box.y -= 17
        placed.append(box)
        top = box.y + 6
        text(surface, a["n"], (sx, top), GOLD if a["id"] == selected else CREAM, anchor="center",
             outline=shade(C.FACTION_COLORS[a["f"]], 0.3))
        bar(surface, (sx - 15, top + 8, 30, 3), a["t"] / a["max"], color)
        for i, word in enumerate(a.get("st", ())[:3]):
            hue = {"화염": (255, 150, 60), "둔화": (140, 190, 255), "기절": (255, 230, 110), "약화": (190, 190, 200),
                   "분노": (255, 100, 90), "방어": (120, 210, 250)}[word]
            text(surface, word, (sx, top + 14 + i * 11), hue, anchor="center", outline=INK)

    def _zones(self, surface, view):
        """도술·계략의 효과: 불길, 물, 안개, 호통, 치유."""
        palette = {"fire": (255, 110, 30), "flood": (70, 140, 220), "fog": (196, 200, 214), "roar": (255, 226, 120),
                   "stun": (255, 226, 120), "heal": (120, 230, 130), "rage": (236, 70, 60), "guard": (110, 200, 240)}
        clock = view.clock
        for life, total, kind, x, y, r, _ in view.zones:
            sx, sy = self.screen_of(x, y)
            if not (-r < sx < W + r and -r < sy < H + r):
                continue
            color = palette.get(kind, GOLD)
            fade = max(0.0, min(1.0, life / 1.0, (total - life) / 0.4 + 0.25))
            w, h = int(r * 2), int(r * 1.3)
            layer = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.ellipse(layer, (*color, int(60 * fade)), (0, 0, w, h))
            pygame.draw.ellipse(layer, (*color, int(150 * fade)), (0, 0, w, h), 2)
            for i in range(26 if r > 60 else 8):
                ang = i * 2.399 + (clock * 0.4 if kind == "fog" else 0)
                rad = (0.15 + (i * 0.37) % 0.8) * r
                px, py = w / 2 + math.cos(ang) * rad, h / 2 + math.sin(ang) * rad * 0.65
                beat = (clock * 1.7 + i * 0.31) % 1.0
                if kind in ("fire", "rage"):
                    top = py - 4 - beat * 14
                    pygame.draw.line(layer, (255, 220 - int(beat * 120), 60, int(230 * fade)), (px, py), (px, top), 2)
                elif kind in ("flood",):
                    pygame.draw.line(layer, (200, 230, 255, int(200 * fade)), (px - 5, py), (px + 5, py))
                elif kind == "fog":
                    pygame.draw.ellipse(layer, (236, 238, 246, int(90 * fade)), (px - 9, py - 4, 18, 8))
                elif kind == "heal":
                    pygame.draw.line(layer, (200, 255, 200, int(220 * fade)), (px, py - beat * 12), (px, py - beat * 12 - 4))
                else:
                    ring = beat * r * 0.9
                    pygame.draw.ellipse(layer, (*color, int(120 * fade * (1 - beat))),
                                        (w / 2 - ring, h / 2 - ring * 0.65, ring * 2, ring * 1.3), 1)
            surface.blit(layer, (sx - w // 2, sy - h // 2))

    def _cinematic(self, surface, view):
        """계략·필살기 장면: 화면이 흐려지고, 그림 네 컷이 영상처럼 이어진 뒤, 효과가 펼쳐지고 전장으로 돌아간다."""
        c = view.cine
        if not c:
            return
        t = c["t"]
        end = C.CINE_IN + C.CINE_PANELS * C.CINE_PANEL
        blur = min(1.0, t / C.CINE_IN) if t < end else max(0.0, 1 - (t - end) / C.CINE_OUT)
        if blur > 0:
            small = pygame.transform.smoothscale(surface, (W // 7, H // 7))
            soft = pygame.transform.smoothscale(small, (W, H))
            soft.set_alpha(int(255 * blur))
            surface.blit(soft, (0, 0))
        cinema.draw(surface, c, t)

    def _combat(self, surface, view, state):
        for a in state["a"]:
            if not a["fight"]:
                continue
            x0, y0 = self.screen_of(*view.pos[a["id"]][:2])
            x1, y1 = self.screen_of(*a["fight"])
            if not (-60 < x0 < W + 60 and -60 < y0 < H + 60):
                continue
            beat = (view.clock * 2.6 + a["id"] * 0.37) % 1.0
            if a["k"] == "bow":
                for i in range(3):
                    t = (beat + i * 0.31) % 1.0

                    def at(k, spread=(i - 1) * 6):
                        return (x0 + (x1 - x0) * k + spread, y0 - 10 + (y1 - y0) * k - math.sin(k * math.pi) * 24)

                    pygame.draw.line(surface, (250, 240, 200), at(max(0, t - 0.08)), at(t))
            else:
                mx, my = x0 + (x1 - x0) * 0.5, y0 - 8 + (y1 - y0) * 0.5
                if beat < 0.55:
                    for i in range(6):
                        ang = i * math.tau / 6 + a["id"]
                        r = 3 + beat * 18
                        px, py = mx + math.cos(ang) * r, my + math.sin(ang) * r * 0.6
                        pygame.draw.rect(surface, (255, 236, 140) if i % 2 else (255, 140, 60), (px, py, 2, 2))
                    if beat < 0.2:
                        pygame.draw.line(surface, (255, 255, 230), (mx - 4, my - 4), (mx + 4, my + 4), 2)
                        pygame.draw.line(surface, (255, 255, 230), (mx + 4, my - 4), (mx - 4, my + 4), 2)
            if "분노" in a["st"]:                                  # 필살기가 켜진 장수는 칠 때마다 큰 효과가 터진다
                self._rage_hit(surface, a, (x0, y0), (x1, y1 - 8), beat, int(view.clock * 2.6 + a["id"] * 0.37))

    def _rage_hit(self, surface, a, src, dst, beat, n):
        """분노(필살기) 중인 장수가 칠 때마다: 베는 초승달 궤적, 퍼지는 충격 고리, 번쩍이는 불꽃."""
        u = min(1.0, beat / 0.5)
        if u >= 1.0:
            return
        x, y = dst
        color = shade(C.FACTION_COLORS[a["f"]], 1.9)
        fade = 1 - u
        if a["k"] == "bow":                                         # 활: 굵은 화살이 꿰뚫는다
            sx, sy = src[0], src[1] - 10
            k = min(1.0, u * 2.2)
            hx, hy = sx + (x - sx) * k, sy + (y - sy) * k
            pygame.draw.line(surface, color, (sx + (hx - sx) * 0.4, sy + (hy - sy) * 0.4), (hx, hy), 3)
            pygame.draw.line(surface, (255, 255, 235), (sx + (hx - sx) * 0.6, sy + (hy - sy) * 0.6), (hx, hy), 1)
        else:                                                       # 칼·창: 번뜩이는 초승달 궤적
            sweep = 0.3 + u * 1.2
            side = 1 if n % 2 else -1
            r = 22 + u * 10
            pts = []
            for i in range(9):
                ang = side * (-1.1 + sweep * i / 8)
                pts.append((x + math.cos(ang) * r * side * -1, y + math.sin(ang) * r))
            if len(pts) > 1:
                pygame.draw.lines(surface, (255, 255, 240), False, pts, max(1, int(4 * fade) + 1))
                pygame.draw.lines(surface, color, False, [(px, py + 2) for px, py in pts], max(1, int(3 * fade)))
        pygame.draw.circle(surface, (255, 226, 150), (int(x), int(y)), int(4 + u * 26), 2)         # 충격 고리
        for i in range(8):
            ang = i * math.tau / 8 + n
            r1 = 8 + u * 22
            pygame.draw.rect(surface, (255, 120, 70) if i % 2 else (255, 240, 170),
                             (x + math.cos(ang) * r1, y + math.sin(ang) * r1 * 0.7, 3, 3))
        if u < 0.25:
            pygame.draw.circle(surface, (255, 255, 235), (int(x), int(y)), int(10 * (1 - u / 0.25)) + 2)

    def _deaths(self, surface, view):
        for left, x, y, faction, name in view.fx:
            sx, sy = self.screen_of(x, y)
            rise = int((2.4 - left) * 9)
            text(surface, f"{name} 전사", (sx, sy - 30 - rise), shade(C.FACTION_COLORS[faction], 1.7), anchor="center")

    # ---------------------------------------------------------------- 화면 판
    def _top_bar(self, surface, state, me, ui):
        box = pygame.Rect(0, 0, W, TOP)
        pygame.draw.rect(surface, (44, 28, 30), box)
        pygame.draw.line(surface, (196, 150, 80), (0, TOP - 1), (W, TOP - 1))
        self.blocks.append(box)
        war = C.WARS[state["war"]]
        text(surface, f"{C.FACTION_HANJA[me]} {C.LORD_NAMES[me]}", (8, 9), GOLD, anchor="midleft")
        text(surface, war["name"], (86, 9), CREAM, anchor="midleft")
        held = sum(c["owner"] == me for c in state["c"])
        text(surface, f"성 {held}/{len(state['c'])}", (230, 9), CREAM, anchor="midleft")
        foe = state["foe"]
        alive = sum(a["tm"] == foe for a in state["a"])
        text(surface, f"적 {C.FACTION_NAMES[foe]} · 장수 {alive}", (310, 9), shade(C.FACTION_COLORS[foe], 1.7),
             anchor="midleft")
        if state.get("solo"):                                  # 혼자 하는 싸움: 빨리 감기 (멈춤은 Space)
            rect = pygame.Rect(W - 62, 1, 58, TOP - 2)
            on = state["fast"] > 1
            button(surface, rect, "보통 F" if on else "빨리 F", rect.collidepoint(ui.get("mouse", (-1, -1))),
                   "green" if on else "red")
            self.buttons["fast"] = rect
        if state.get("pause"):
            self._pause_menu(surface, ui)

    def _pause_menu(self, surface, ui):
        """일시 정지: 재개, 중단, 항복."""
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((8, 6, 14, 150))
        surface.blit(veil, (0, 0))
        box = pygame.Rect(W // 2 - 90, H // 2 - 84, 180, 168)
        panel(surface, box)
        text(surface, "일시 정지", (box.centerx, box.y + 22), GOLD, 2, anchor="center")
        mouse = ui.get("mouse", (-1, -1))
        for i, (key, label, style) in enumerate((("resume", "재개 (Space)", "green"), ("quit", "중단", "wood"),
                                                  ("surrender", "항복", "red"))):
            rect = pygame.Rect(box.x + 20, box.y + 46 + i * 38, box.w - 40, 30)
            button(surface, rect, label, rect.collidepoint(mouse), style)
            self.buttons[key] = rect
        self.blocks.append(pygame.Rect(0, 0, W, H))

    def _status(self, surface, state):
        """남은 시간과 군량은 화면 아래에 적는다."""
        left = state["left"]
        box = pygame.Rect(W - 176, H - 22, 172, 18)
        panel(surface, box)
        self.blocks.append(box)
        text(surface, f"남은 시간 {left // 60}:{left % 60:02d}", (box.x + 8, box.centery), CREAM, anchor="midleft")
        text(surface, f"군량 {state['food']:,}", (box.right - 8, box.centery), CREAM, anchor="midright")

    def _state_word(self, a, state):
        if a["fight"]:
            return "교전", (255, 140, 100)
        if a["order"] and a["order"][0] == "city" and a["move"]:
            city = next(c for c in state["c"] if c["id"] == a["order"][1])
            return ("귀환" if city["owner"] == a["f"] else "공략"), GOLD
        if a["order"] and a["order"][0] == "help":
            return "지원", GREEN
        if a["move"]:
            return "진군", GOLD
        if a["home"]:
            return ("보충" if a["t"] < a["max"] else "대기"), GREEN
        return "야영", MUTED

    def _roster(self, surface, state, me, selected):
        by_name = {a["n"]: a for a in state["a"] if a["f"] == me}
        self.roster = []
        for i, name in enumerate(state["roster"]):
            row = pygame.Rect(W - ROSTER_W - 2, TOP + 3 + i * 33, ROSTER_W, 31)
            a = by_name.get(name)
            chosen = a is not None and a["id"] == selected
            panel(surface, row, "green" if chosen else "wood")
            self.blocks.append(row)
            surface.blit(art.portrait(name, me), (row.x + 3, row.y + 3))
            x = row.x + 33
            text(surface, f"{i + 1} {name}", (x, row.y + 4), CREAM if a else MUTED)
            if a:
                self.roster.append((row, a["id"]))
                word, color = self._state_word(a, state)
                text(surface, word, (row.right - 4, row.y + 4), color, anchor="topright")
                bar(surface, (x + 1, row.y + 21, 64, 4), a["t"] / a["max"],
                    (116, 204, 92) if a["t"] > a["max"] * C.RETREAT_AT else RED)
            else:
                pygame.draw.line(surface, RED, (row.x + 4, row.y + 4), (row.x + 26, row.y + 26), 2)
                text(surface, "전사", (x, row.y + 18), RED)

    def _selected_panel(self, surface, state, me, selected, ui):
        a = next((a for a in state["a"] if a["id"] == selected and a["f"] == me), None)
        if not a:
            return
        box = pygame.Rect(W // 2 - 140, H - 44, 290, 40)
        panel(surface, box)
        self.blocks.append(box)
        surface.blit(art.portrait(a["n"], me), (box.x + 6, box.y + 7))
        text(surface, f"{a['n']}  {C.KIND_NAMES[a['k']]}", (box.x + 38, box.y + 6), GOLD)
        text(surface, f"병력 {a['t']:,}  무{a['pow']}", (box.x + 38, box.y + 22), CREAM)
        mouse = ui.get("mouse", (-1, -1))
        for i, (key, label) in enumerate((("recall", "귀환 R"), ("stop", "정지 X"))):
            rect = pygame.Rect(box.right - 104 + i * 50, box.y + 9, 46, 22)
            button(surface, rect, label, rect.collidepoint(mouse))
            self.buttons[key] = rect

    def _minimap(self, surface, view, state, me, tutorial):
        rect = self.mini_rect
        panel(surface, rect.inflate(8, 8))
        self.blocks.append(rect.inflate(8, 8))
        surface.blit(self.mini, rect)
        kx, ky = MINI_W / C.MAP_W, MINI_H / C.MAP_H

        def at(x, y):
            return int(rect.x + x * kx), int(rect.y + y * ky)

        for city in state["c"]:
            px, py = at(city["x"], city["y"])
            size = 7 if city["hq"] else 5
            square = pygame.Rect(px - size // 2, py - size // 2, size, size)
            pygame.draw.rect(surface, INK, square.inflate(2, 2))
            pygame.draw.rect(surface, shade(C.FACTION_COLORS[city["owner"]], 1.25), square)
        for a in state["a"]:
            px, py = at(*view.pos[a["id"]][:2])
            pygame.draw.rect(surface, INK, (px - 2, py - 2, 4, 4))
            pygame.draw.rect(surface, shade(C.FACTION_COLORS[a["f"]], 1.8 if a["tm"] == me else 1.2), (px - 1, py - 1, 2, 2))
        surface.set_clip(rect)
        pygame.draw.rect(surface, CREAM, (*at(int(self.cam[0]), int(self.cam[1])), int(W * kx), int(H * ky)), 1)
        surface.set_clip(None)
        if tutorial and tutorial.active and tutorial.step[0] in ("attack", "capture"):
            city = next(c for c in state["c"] if c["id"] == TARGET)
            pygame.draw.circle(surface, GOLD, at(city["x"], city["y"]), 5 + int(view.clock * 4) % 3, 1)

    def _log(self, surface, view, chat):
        y = self.mini_rect.top - 20
        if chat is not None:
            panel(surface, (4, y - 4, 200, 20), "paper")
            tail = chat
            while width(tail) > 165:
                tail = tail[1:]
            text(surface, f"말: {tail}_", (10, y), INK, outline=None)
            y -= 22
        for value, color, _ in reversed(view.log):
            for line in reversed(wrap(value, 230)):
                text(surface, line, (6, y), color)
                y -= 14

    def _tutorial(self, surface, view, tutorial, me):
        area = pygame.Rect(6, TOP + 6, 270, 82)
        panel(surface, area)
        self.blocks.append(area)
        text(surface, "책사의 가르침", (area.x + 10, area.y + 6), GOLD)
        pygame.draw.line(surface, (196, 150, 80), (area.x + 8, area.y + 19), (area.right - 8, area.y + 19))
        advisor = C.FACTION_ADVISORS[me]
        surface.blit(art.portrait(advisor, me), (area.x + 8, area.y + 24))
        text(surface, advisor, (area.x + 21, area.y + 60), GOLD, anchor="center")
        x = area.x + 42
        praising = tutorial.praise > 0
        message = "훌륭하십니다!" if praising else tutorial.message
        for i, line in enumerate(wrap(message, area.w - 50)[:2]):
            text(surface, line, (x, area.y + 22 + i * 14), CREAM)
        chip = pygame.Rect(x, area.y + 54, area.w - 50, 20)
        panel(surface, chip, "green" if praising else "red")
        text(surface, "성공!" if praising else tutorial.hint, chip.center, CREAM, anchor="center")
        text(surface, f"{tutorial.index + 1}/{len(STEPS)}  T 건너뛰기", (area.right, area.bottom + 2), CREAM,
             anchor="topright")
        if tutorial.step[0] == "select" and int(view.clock * 3) % 2:
            pygame.draw.rect(surface, GOLD, (W - ROSTER_W - 4, TOP + 1, ROSTER_W + 4, 33 * len(view.state["roster"]) + 2), 2)

    def _help(self, surface):
        lines = ["장수 선택 : 클릭 / 1~8", "진군 : 빈 땅 클릭", "공격 : 적 부대·성 클릭", "지원 : 동맹군 부대 클릭", "R 귀환   X 정지   F 빠르게",
                 "Space : 일시 정지   C : 선택한 장수 보기", "WASD·방향키·우클릭 끌기 : 화면", "창병 > 기병 > 궁병 > 창병",
                 "Enter 채팅   F12 화면 저장", "F1 가르침   H 닫기", "Esc 두 번 : 퇴각"]
        box = pygame.Rect(6, TOP + 6, 196, 30 + len(lines) * 15)
        panel(surface, box)
        self.blocks.append(box)
        text(surface, "조작법", (box.centerx, box.y + 12), GOLD, anchor="center")
        for i, line in enumerate(lines):
            text(surface, line, (box.x + 10, box.y + 24 + i * 15), CREAM)

    def _duel(self, surface, state, me, ui):
        """적 총대장의 일대일 승부 신청 창, 승부 중에는 알림을 띄운다."""
        d = state.get("duel")
        if not d:
            self._duel_seen = False
            return
        mine = sorted((a for a in state["a"] if a["f"] == me), key=lambda a: -a["pow"])[:8]
        rows = (len(mine) + 1) // 2
        box = pygame.Rect(W // 2 - 190, 56, 380, 78 + rows * 28 + 36)
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((8, 6, 14, 150))
        surface.blit(veil, (0, 0))
        panel(surface, box)
        self.blocks.append(box)
        text(surface, f"적장 {d['name']}이(가) 일대일 승부를 청해 왔습니다!", (box.centerx, box.y + 12), GOLD, anchor="center")
        text(surface, "나설 장수를 고르십시오. 공격은 무력, 방어는 통솔에 따릅니다.", (box.centerx, box.y + 30), CREAM, anchor="center")
        text(surface, "진 쪽의 장수만 쓰러지고, 싸움은 이어집니다.", (box.centerx, box.y + 42), CREAM, anchor="center")
        mouse = ui.get("mouse", (-1, -1))
        for i, a in enumerate(mine):
            rect = pygame.Rect(box.x + 10 + (i % 2) * 182, box.y + 60 + (i // 2) * 28, 178, 24)
            button(surface, rect, f"{a['n']} 공{a['pow']} 방{a['lead']} 병{a['t']:,}", rect.collidepoint(mouse), "wood")
            self.buttons[f"duel_{a['id']}"] = rect
        refuse = pygame.Rect(box.centerx - 50, box.bottom - 32, 100, 24)
        button(surface, refuse, "거절한다", refuse.collidepoint(mouse), "red")
        self.buttons["duel_0"] = refuse

    def _spectate(self, surface, state, ui):
        """군주의 장수가 모두 쓰러졌지만 동맹군이 남았을 때: 그냥 지켜보거나 빠르게 돌려 결과를 본다."""
        if not state.get("spec"):
            return
        box = pygame.Rect(W // 2 - 150, H - 62, 300, 52)
        panel(surface, box)
        self.blocks.append(box)
        text(surface, "장수가 모두 쓰러졌습니다. 동맹군의 싸움을 지켜봅니다.", (box.centerx, box.y + 10), CREAM, anchor="center")
        rect = pygame.Rect(box.centerx - 60, box.y + 22, 120, 24)
        word = "보통 속도 F" if state["fast"] > 1 else "빠르게 보기 F"
        button(surface, rect, word, rect.collidepoint(ui.get("mouse", (-1, -1))))
        self.buttons["fast"] = rect

    def _banners(self, surface, view, state, me):
        winner = state["winner"]
        if winner is not None:
            panel(surface, (W // 2 - 130, H // 2 - 36, 260, 72))
            text(surface, "승리!" if winner == me else "패배…", (W // 2, H // 2 - 4),
                 GOLD if winner == me else (196, 196, 214), 3, anchor="center")
        elif view.banner:
            text(surface, view.banner[0], (W // 2, 46), view.banner[1], 2, anchor="center")

    # ---------------------------------------------------------------- 클릭
    def pick(self, pos):
        """화면의 점이 무엇인지: (종류, 값)."""
        for name, rect in self.buttons.items():
            if rect.collidepoint(pos):
                return "button", name
        for rect, uid in self.roster:
            if rect.collidepoint(pos):
                return "roster", uid
        if self.mini_rect.collidepoint(pos):
            return "minimap", ((pos[0] - self.mini_rect.x) * C.MAP_W / MINI_W,
                               (pos[1] - self.mini_rect.y) * C.MAP_H / MINI_H)
        if any(rect.collidepoint(pos) for rect in self.blocks):
            return "panel", None
        near = [(math.dist(pos, rect.center), a) for rect, a in self.army_marks if rect.collidepoint(pos)]
        if near:
            return "army", min(near, key=lambda n: n[0])[1]
        for rect, ident in reversed(self.city_marks):
            if rect.collidepoint(pos):
                return "city", ident
        return "ground", self.map_of(pos)
