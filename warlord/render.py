"""3D 전장 위에 pygame 으로 이름표, 화면 판, 작은 지도를 그린다."""

import math

import pygame

from . import config as C
from . import hexmap
from . import scene3d
from . import toon
from .toon import INK, panel, shade, text
from .tutorial import STEPS

W, H = scene3d.W, scene3d.H
GOLD = (255, 214, 92)
CREAM = (246, 232, 204)
MUTED = (188, 160, 122)
TERRAIN_COLORS = [(122, 132, 74), (70, 104, 54), (130, 116, 94), (56, 110, 134), (176, 128, 80)]


def bar(surface, rect, ratio, color):
    pygame.draw.rect(surface, INK, rect.inflate(4, 4), border_radius=rect.height // 2 + 2)
    pygame.draw.rect(surface, (70, 52, 46), rect, border_radius=rect.height // 2)
    inner = rect.copy()
    inner.width = int(rect.width * max(0.0, min(1.0, ratio)))
    if inner.width > 2:
        pygame.draw.rect(surface, color, inner, border_radius=rect.height // 2)


class GameView:
    """서버 상태를 받아 부드럽게 움직이도록 보간하고 알림을 관리한다."""

    def __init__(self):
        self.state = None
        self.pos = {}            # 부대 id -> [x, y, 목표 x, 목표 y]
        self.fx = []             # [종류, 남은시간, 전체시간, *인자]
        self.log = []            # [문장, 색, 남은시간]
        self.banner = None       # [문장, 색, 남은시간]
        self.clock = 0.0

    def apply(self, state):
        if self.state and self.state["round"] != state["round"]:
            self.pos.clear()
        self.state = state
        seen = set()
        for a in state["a"]:
            seen.add(a["id"])
            p = self.pos.get(a["id"])
            if p is None or math.hypot(a["x"] - p[2], a["y"] - p[3]) > 250:
                self.pos[a["id"]] = [a["x"], a["y"], a["x"], a["y"]]
            else:
                p[2], p[3] = a["x"], a["y"]
        for key in [k for k in self.pos if k not in seen]:
            del self.pos[key]
        for e in state["ev"]:
            self._event(e)

    def _stations(self):
        """성에서 쉬는 부대는 집에 가려지지 않게 성문 앞에 늘어세워 보여 준다."""
        spots, count = {}, {}
        for a in self.state["a"] if self.state else []:
            if not a["home"] or a["move"] or a["fight"]:
                continue
            spec = min(C.CITIES, key=lambda s: math.dist((a["x"], a["y"]), hexmap.center(s[2], s[3])))
            x, y = hexmap.center(spec[2], spec[3])
            i = count[spec[0]] = count.get(spec[0], -1) + 1
            row, col = divmod(i, 3)
            spots[a["id"]] = (x + (col - 1) * 135 + row * 67, y + (122 if spec[5] else 82) + 85 + row * 100)
        return spots

    def say(self, value, color, life=10.0):
        self.log.append([value, color, life])
        del self.log[:-5]

    def _event(self, e):
        kind = e[0]
        if kind == "msg":
            self.say(e[1], shade(C.FACTION_COLORS[e[2]], 1.7) if e[2] is not None else GOLD)
        elif kind == "chat":
            self.say(f"[{e[1]}] {e[3]}", shade(C.FACTION_COLORS[e[2]], 1.8), 14.0)
        elif kind == "die":
            self.fx.append(["die", 2.2, 2.2, e[1], e[2], e[3]])
        elif kind == "capture":
            self.banner = [f"{C.FACTION_NAMES[e[3]]}, {e[4]} 점령!", shade(C.FACTION_COLORS[e[3]], 1.6), 3.0]

    def update(self, dt):
        self.clock += dt
        k = 1 - math.exp(-dt * 9)
        stations = self._stations()
        for uid, p in self.pos.items():
            tx, ty = stations.get(uid, (p[2], p[3]))
            p[0] += (tx - p[0]) * k
            p[1] += (ty - p[1]) * k
        for f in self.fx:
            f[1] -= dt
        self.fx = [f for f in self.fx if f[1] > 0]
        for line in self.log:
            line[2] -= dt
        self.log = [line for line in self.log if line[2] > 0]
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.scene = scene3d.BattleScene()
        self.glow = pygame.Surface((W, H))
        self.portraits = {}
        self.icons = {}
        self.mini_scale = 214 / C.MAP_W
        self.mini_base = self._mini_terrain()
        self.mini_rect = pygame.Rect(14, H - self.mini_base.get_height() - 14, *self.mini_base.get_size())
        self.roster = []                 # (Rect, 부대 id)
        self.buttons = {}                # 이름 -> Rect
        self.blocks = []                 # 지도 클릭을 막는 화면 판
        self.army_marks = []             # (화면 x, y, 부대)
        self.city_marks = []

    def _mini_terrain(self):
        k = self.mini_scale
        surface = pygame.Surface((int(C.MAP_W * k), int(C.MAP_H * k)))
        surface.fill((44, 36, 34))
        for row in range(C.ROWS):
            for col in range(C.COLS):
                x, y = hexmap.center(col, row)
                pts = [((x + math.cos(math.radians(60 * i + 30)) * C.HEX) * k,
                        (y + math.sin(math.radians(60 * i + 30)) * C.HEX) * k) for i in range(6)]
                pygame.draw.polygon(surface, TERRAIN_COLORS[hexmap.terrain(col, row)], pts)
        return surface

    def portrait(self, faction, name, size):
        key = (faction, name, size)
        if key not in self.portraits:
            self.portraits[key] = scene3d.portrait(faction, name, size)
        return self.portraits[key]

    # ---------------------------------------------------------------- 그리기
    def draw(self, view, ui, tutorial=None):
        screen = self.screen
        state = view.state
        me = state["me"]
        selected = ui.get("selected")
        owners = {c["id"]: c["owner"] for c in state["c"]}
        scene = self.scene
        scene.set_cities(owners)
        armies, routes = [], []
        for a in state["a"]:
            x, y = view.pos[a["id"]][:2]
            armies.append((a["id"], a["f"], a["k"], a["t"], a["n"], x, y, a["h"], a["move"], a["fight"]))
            if a["path"]:
                routes.append(([(x, y), *a["path"]], a["id"] == selected))
        scene.set_armies(armies, view.clock, selected, me)
        scene.set_paths(routes, view.clock)
        screen.blit(scene.render(), (0, 0))

        self.glow.fill((0, 0, 0))
        self._combat(view, state)
        screen.blit(self.glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        self._city_labels(view, state, tutorial)
        self._army_labels(view, state, selected)
        self._deaths(view)

        self.blocks = []
        self.buttons = {}
        self._top_bar(state, me)
        self._roster(state, me, selected)
        self._selected_panel(state, me, selected)
        self._minimap(view, state, me, tutorial)
        self._log(view, ui.get("chat"))
        if tutorial and tutorial.active and state["winner"] is None:
            self._tutorial(view, tutorial, me)
        elif ui.get("help"):
            self._help()
        self._banners(view, state, me)

    def _combat(self, view, state):
        glow = self.glow
        for a in state["a"]:
            if not a["fight"]:
                continue
            x, y = view.pos[a["id"]][:2]
            tx, ty = a["fight"]
            x0, y0 = self.scene.project(x, y, 22)
            x1, y1 = self.scene.project(tx, ty, 22)
            if not (-100 < x0 < W + 100 and -100 < y0 < H + 100):
                continue
            beat = (view.clock * 2.4 + a["id"] * 0.37) % 1.0
            if a["k"] == "bow":
                for i in range(4):
                    t = (beat + i * 0.23) % 1.0

                    def at(k, spread=(i - 1.5) * 9):
                        return (x0 + (x1 - x0) * k + spread, y0 + (y1 - y0) * k - math.sin(k * math.pi) * 46)

                    pygame.draw.line(glow, (200, 170, 110), at(max(0, t - 0.1)), at(t), 2)
            else:
                cx, cy = x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5
                power = 1 - beat
                pygame.draw.circle(glow, (int(150 * power), int(96 * power), int(30 * power)), (cx, cy), 6 + 14 * beat)
                for i in range(7):
                    ang = i * math.tau / 7 + a["id"]
                    r0, r1 = 8 + 26 * beat, 14 + 44 * beat
                    pygame.draw.line(glow, (int(255 * power), int(200 * power), int(90 * power)),
                                     (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * 0.6),
                                     (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1 * 0.6), 2)

    def _city_labels(self, view, state, tutorial):
        screen = self.screen
        self.city_marks = []
        wanted = tutorial.target[0] if tutorial and tutorial.active and tutorial.step[0] in ("attack", "capture") else None
        for info, spec in zip(state["c"], C.CITIES):
            x, y = hexmap.center(spec[2], spec[3])
            sx, sy = self.scene.project(x, y, 20)
            if not (-80 < sx < W + 80 and -60 < sy < H + 100):
                if info["id"] == wanted:
                    self._edge_arrow(view, sx, sy)
                continue
            self.city_marks.append((sx, sy, info["id"], spec))
            lx, ly = self.scene.project(x, y, 130 if spec[5] else 100)
            owner = info["owner"]
            color = C.FACTION_COLORS[owner]
            name = f"{C.FACTION_HANJA[owner]} {spec[1]}" + (" · 본거지" if spec[5] else "")
            width = int(toon.text_width(name, 18)) + 30
            box = pygame.Rect(lx - width / 2, ly - 24, width, 28)
            pygame.draw.rect(screen, (28, 18, 16), box.inflate(4, 4), border_radius=8)
            pygame.draw.rect(screen, shade(color, 0.72), box, border_radius=6)
            pygame.draw.rect(screen, GOLD if spec[5] else MUTED, box, 2, border_radius=6)
            text(screen, name, box.center, 18, CREAM, anchor="center", weight=3)
            bar(screen, pygame.Rect(lx - 44, ly + 8, 88, 6), info["g"] / info["max"], (222, 190, 110))
            if info["alarm"] and int(view.clock * 4) % 2:
                text(screen, "공격받는 중!", (lx, ly - 38), 17, (255, 130, 100), anchor="center")
            if info["id"] == wanted:
                lift = math.sin(view.clock * 6) * 8
                pts = [(lx - 16, ly - 70 + lift), (lx + 16, ly - 70 + lift), (lx, ly - 46 + lift)]
                pygame.draw.polygon(screen, GOLD, pts)
                pygame.draw.polygon(screen, INK, pts, 3)

    def _edge_arrow(self, view, sx, sy):
        angle = math.atan2(sy - H / 2, sx - W / 2)
        cx, cy = W / 2 + math.cos(angle) * (300 + math.sin(view.clock * 6) * 10), H / 2 + math.sin(angle) * 240
        pts = [(cx + math.cos(angle + turn) * r, cy + math.sin(angle + turn) * r)
               for turn, r in ((0, 34), (2.4, 26), (math.pi, 10), (-2.4, 26))]
        pygame.draw.polygon(self.screen, GOLD, pts)
        pygame.draw.polygon(self.screen, INK, pts, 3)

    def _army_labels(self, view, state, selected):
        screen = self.screen
        self.army_marks = []
        for a in sorted(state["a"], key=lambda a: view.pos[a["id"]][1]):
            x, y = view.pos[a["id"]][:2]
            sx, sy = self.scene.project(x, y, 14)
            if not (-60 < sx < W + 60 and -40 < sy < H + 80):
                continue
            self.army_marks.append((sx, sy, a))
            lx, ly = self.scene.project(x, y, 66)
            color = C.FACTION_COLORS[a["f"]]
            box = pygame.Rect(lx - 48, ly - 36, 96, 38)
            pygame.draw.rect(screen, (24, 16, 14), box.inflate(4, 4), border_radius=7)
            pygame.draw.rect(screen, shade(color, 0.6), box, border_radius=5)
            if a["id"] == selected:
                pygame.draw.rect(screen, GOLD, box.inflate(6, 6), 3, border_radius=9)
            text(screen, a["n"], (box.x + 6, box.y + 3), 15, CREAM, weight=3)
            text(screen, f"{a['t']}", (box.right - 5, box.y + 5), 13, (255, 236, 170), anchor="topright", weight=3)
            bar(screen, pygame.Rect(box.x + 7, box.y + 28, 82, 5), a["t"] / a["max"], shade(color, 1.35))

    def _deaths(self, view):
        for f in view.fx:
            t = 1 - f[1] / f[2]
            sx, sy = self.scene.project(f[3], f[4], 60)
            text(self.screen, "장수 전사", (sx, sy - 40 * t), 26, shade(C.FACTION_COLORS[f[5]], 1.8), title=True,
                 anchor="center")

    def _top_bar(self, state, me):
        screen = self.screen
        box = pygame.Rect(8, 6, W - 16, 44)
        panel(screen, box, "wood")
        self.blocks.append(box)
        text(screen, f"{C.FACTION_HANJA[me]} {C.LORD_NAMES[me]}", (26, 28), 24, GOLD, title=True, anchor="midleft")
        held = sum(c["owner"] == me for c in state["c"])
        income = sum(C.HQ_INCOME if spec[5] else C.TOWN_INCOME
                     for c, spec in zip(state["c"], C.CITIES) if c["owner"] == me)
        text(screen, f"군량 {state['food'][me]:,}  (+{int(income)}/초)", (158, 28), 19, anchor="midleft")
        text(screen, f"성 {held}/{len(C.CITIES)}", (418, 28), 19, anchor="midleft")
        x = 516
        for f in C.FACTIONS:
            if f == me:
                continue
            color = shade(C.FACTION_COLORS[f], 1.8)
            if f in state["fallen"]:
                label = f"{C.LORD_NAMES[f]} 멸망"
            else:
                alive = sum(a["f"] == f for a in state["a"])
                label = f"{C.LORD_NAMES[f]}  성 {sum(c['owner'] == f for c in state['c'])} · 장수 {alive}"
            text(screen, label, (x, 28), 18, color, anchor="midleft")
            x += 196
        left = state["left"]
        text(screen, f"남은 시간 {left // 60}:{left % 60:02d}", (W - 26, 28), 19, anchor="midright")

    def _state_word(self, a, cities):
        if a["fight"]:
            return "교전 중", (255, 140, 100)
        if a["order"] and a["order"][0] == "city":
            name = next(c[1] for c in C.CITIES if c[0] == a["order"][1])
            own = cities[a["order"][1]] == a["f"]
            if a["move"]:
                return f"{name}{'로 귀환' if own else ' 공략'}", GOLD
        if a["move"]:
            return "진군 중", GOLD
        if a["home"]:
            return ("병력 보충" if a["t"] < a["max"] else "성내 대기"), (150, 220, 140)
        return "야영", MUTED

    def _roster(self, state, me, selected):
        screen = self.screen
        cities = {c["id"]: c["owner"] for c in state["c"]}
        by_name = {a["n"]: a for a in state["a"] if a["f"] == me}
        self.roster = []
        box = pygame.Rect(W - 232, 58, 224, 24 + 72 * len(C.GENERALS[me]))
        panel(screen, box, "wood")
        self.blocks.append(box)
        text(screen, "장수", (box.centerx, box.y + 14), 17, GOLD, anchor="center")
        for i, spec in enumerate(C.GENERALS[me]):
            name, kind = spec[0], spec[3]
            row = pygame.Rect(box.x + 8, box.y + 27 + i * 72, box.width - 16, 68)
            a = by_name.get(name)
            chosen = a is not None and a["id"] == selected
            pygame.draw.rect(screen, (86, 58, 40) if chosen else (44, 30, 28), row, border_radius=8)
            pygame.draw.rect(screen, GOLD if chosen else (104, 80, 52), row, 2, border_radius=8)
            face = self.portrait(me, name, 58)
            screen.blit(face, (row.x + 5, row.y + 5))
            x = row.x + 70
            text(screen, f"{i + 1} {name}", (x, row.y + 4), 18, CREAM if a else (130, 112, 100), weight=3)
            text(screen, C.KIND_NAMES[kind], (row.right - 8, row.y + 6), 13, MUTED, anchor="topright", weight=3)
            if a:
                self.roster.append((row, a["id"]))
                bar(screen, pygame.Rect(x + 2, row.y + 33, 124, 7), a["t"] / a["max"],
                    (110, 200, 90) if a["t"] > a["max"] * 0.4 else (226, 90, 66))
                word, color = self._state_word(a, cities)
                text(screen, word, (x, row.y + 44), 13, color, weight=3)
                text(screen, str(a["t"]), (row.right - 8, row.y + 44), 13, anchor="topright", weight=3)
            else:
                shade_box = pygame.Surface(face.get_size(), pygame.SRCALPHA)
                pygame.draw.circle(shade_box, (20, 10, 10, 190), (29, 29), 28)
                screen.blit(shade_box, (row.x + 5, row.y + 5))
                text(screen, "전사", (x, row.y + 34), 18, (210, 90, 76), title=True)

    def _selected_panel(self, state, me, selected):
        a = next((a for a in state["a"] if a["id"] == selected and a["f"] == me), None)
        if not a:
            return
        screen = self.screen
        box = pygame.Rect(W / 2 - 250, H - 120, 500, 112)
        panel(screen, box, "wood")
        self.blocks.append(box)
        screen.blit(self.portrait(me, a["n"], 84), (box.x + 10, box.y + 8))
        x = box.x + 104
        text(screen, a["n"], (x, box.y + 8), 25, GOLD, title=True)
        text(screen, f"무력 {a['pow']}  통솔 {a['lead']}  {C.KIND_NAMES[a['k']]}", (x + 84, box.y + 16), 15, weight=3)
        bar(screen, pygame.Rect(x + 2, box.y + 44, 200, 10), a["t"] / a["max"], (110, 200, 90))
        text(screen, f"병력 {a['t']:,} / {a['max']:,}", (x, box.y + 60), 15, weight=3)
        strong = C.KIND_NAMES[C.COUNTER[a["k"]]]
        text(screen, f"{strong}에 강하다", (x, box.y + 78), 13, MUTED, weight=3)
        for i, (name, label) in enumerate((("recall", "귀환 R"), ("stop", "정지 X"))):
            button = pygame.Rect(box.right - 164 + i * 80, box.y + 40, 72, 44)
            panel(screen, button, "red")
            text(screen, label, button.center, 16, anchor="center", weight=3)
            self.buttons[name] = button

    def _minimap(self, view, state, me, tutorial):
        screen = self.screen
        rect, k = self.mini_rect, self.mini_scale
        panel(screen, rect.inflate(14, 14), "wood")
        self.blocks.append(rect.inflate(14, 14))
        screen.blit(self.mini_base, rect)

        def at(x, y):
            return rect.x + x * k, rect.y + y * k

        for info, spec in zip(state["c"], C.CITIES):
            pos = at(*hexmap.center(spec[2], spec[3]))
            size = 11 if spec[5] else 8
            square = pygame.Rect(pos[0] - size / 2, pos[1] - size / 2, size, size)
            pygame.draw.rect(screen, INK, square.inflate(4, 4))
            pygame.draw.rect(screen, shade(C.FACTION_COLORS[info["owner"]], 1.2), square)
        for a in state["a"]:
            pos = at(*view.pos[a["id"]][:2])
            pygame.draw.circle(screen, INK, pos, 4)
            pygame.draw.circle(screen, shade(C.FACTION_COLORS[a["f"]], 1.7 if a["f"] == me else 1.2), pos, 3)
        corners = [self.scene.pick_ground(sx, sy) for sx, sy in ((0, 0), (W, 0), (W, H), (0, H))]
        if all(corners):
            screen.set_clip(rect)
            pygame.draw.lines(screen, CREAM, True, [at(*p) for p in corners], 1)
            screen.set_clip(None)
        if tutorial and tutorial.active and tutorial.step[0] in ("attack", "capture"):
            spec = tutorial.target
            pygame.draw.circle(screen, GOLD, at(*hexmap.center(spec[2], spec[3])), 10 + math.sin(view.clock * 7) * 3, 2)

    def _log(self, view, chat):
        screen = self.screen
        y = self.mini_rect.top - 34
        if chat is not None:
            panel(screen, (8, y - 6, 320, 36))
            tail = chat
            while toon.text_width(tail, 16) > 260:
                tail = tail[1:]
            text(screen, f"말: {tail}_", (20, y), 16, CREAM, outline=None)
            y -= 40
        for value, color, _ in reversed(view.log):
            for line in reversed(toon.wrap(value, 16, 330)):
                text(screen, line, (14, y), 16, color, weight=3)
                y -= 21

    def _tutorial(self, view, tutorial, me):
        screen = self.screen
        _, _, _, highlight = tutorial.step
        targets = {"roster": pygame.Rect(W - 232, 58, 224, 24 + 72 * len(C.GENERALS[me])),
                   "minimap": self.mini_rect.inflate(14, 14), "buttons": pygame.Rect(W / 2 + 80, H - 84, 168, 52)}
        if highlight:
            grow = int(5 + math.sin(view.clock * 6) * 4)
            pygame.draw.rect(screen, INK, targets[highlight].inflate(grow * 2 + 4, grow * 2 + 4), 8, border_radius=16)
            pygame.draw.rect(screen, (255, 222, 80), targets[highlight].inflate(grow * 2, grow * 2), 4, border_radius=14)
        area = pygame.Rect(10, 58, 452, 180)
        praising = tutorial.praise > 0
        panel(screen, area)
        self.blocks.append(area)
        screen.blit(self.portrait(me, C.FACTION_ADVISORS[me], 104), (area.x + 12, area.y + 18))
        text(screen, C.FACTION_ADVISORS[me], (area.x + 64, area.y + 142), 18, anchor="center")
        x = area.x + 128
        text(screen, f"가르침 {tutorial.index + 1} / {len(STEPS)}", (x, area.y + 12), 14, (232, 178, 96), outline=None)
        message = "훌륭하십니다!" if praising else tutorial.message
        for i, line in enumerate(toon.wrap(message, 18, area.width - 146)):
            text(screen, line, (x, area.y + 34 + i * 24), 18, CREAM, outline=None)
        chip = pygame.Rect(x, area.bottom - 66, area.width - 142, 32)
        panel(screen, chip.inflate(4, 6), "gold" if praising else "red")
        hint = "성공!" if praising else tutorial.hint
        size = 16 if toon.text_width(hint, 16) < chip.width - 14 else 13
        text(screen, hint, chip.center, size, anchor="center", weight=3)
        text(screen, "T : 건너뛰기", (area.right - 14, area.bottom - 14), 12, MUTED, anchor="midright", outline=None)

    def _help(self):
        screen = self.screen
        lines = ["장수 선택 : 클릭 / 1~5", "진군 : 빈 땅 클릭", "공격 : 적 부대·성 클릭",
                 "R 귀환   X 정지", "Space : 선택한 장수 보기", "WASD·방향키·우클릭 끌기 : 화면",
                 "휠 : 확대·축소   작은 지도 : 이동", "창병 > 기병 > 궁병 > 창병", "Enter : 채팅  F12 : 화면 저장",
                 "F1 : 가르침 다시  H : 닫기", "Esc 두 번 : 나가기", "", "적의 본거지를 모두 차지하면 승리"]
        box = pygame.Rect(10, 58, 318, 60 + len(lines) * 22)
        panel(screen, box)
        self.blocks.append(box)
        text(screen, "조작법", (box.centerx, box.y + 12), 23, GOLD, title=True, anchor="midtop")
        for i, line in enumerate(lines):
            text(screen, line, (box.x + 18, box.y + 48 + i * 22), 16, CREAM, outline=None)

    def _banners(self, view, state, me):
        screen = self.screen
        winner = state["winner"]
        if winner is not None:
            veil = pygame.Surface((W, H), pygame.SRCALPHA)
            veil.fill((20, 10, 8, 150))
            screen.blit(veil, (0, 0))
            won = me == winner
            panel(screen, (W / 2 - 320, 190, 640, 270))
            text(screen, "천하통일" if won else "패  배", (W / 2, 268), 90,
                 (255, 224, 80) if won else (190, 190, 204), title=True, anchor="center", weight=16,
                 gradient_to=(236, 104, 40) if won else (120, 120, 140))
            text(screen, f"{C.FACTION_LORDS[winner]}, 천하를 손에 넣다", (W / 2, 360), 26, CREAM, anchor="center")
            text(screen, f"{state['reset']:.0f}초 뒤 새 판이 열립니다", (W / 2, 414), 20, MUTED, anchor="center")
            return
        if me in state["fallen"]:
            text(screen, "본거지가 함락되었습니다", (W / 2, H / 2), 46, (255, 130, 110), title=True, anchor="center")
        elif view.banner:
            text(screen, view.banner[0], (W / 2, 120), 40, view.banner[1], title=True, anchor="center")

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
            return "minimap", ((pos[0] - self.mini_rect.x) / self.mini_scale, (pos[1] - self.mini_rect.y) / self.mini_scale)
        if any(rect.collidepoint(pos) for rect in self.blocks):
            return "panel", None
        near = [(math.hypot(pos[0] - sx, pos[1] - sy), a) for sx, sy, a in self.army_marks]
        near = [n for n in near if n[0] < 38]
        if near:
            return "army", min(near, key=lambda n: n[0])[1]
        ground = self.scene.pick_ground(*pos)
        if ground:
            for spec in C.CITIES:
                x, y = hexmap.center(spec[2], spec[3])
                half = 128 if spec[5] else 90
                if abs(ground[0] - x) < half and abs(ground[1] - y) < half:
                    return "city", spec[0]
            return "ground", ground
        return "panel", None
