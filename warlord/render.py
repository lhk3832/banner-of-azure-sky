"""서버가 보낸 상태를 만화풍 화면으로 그린다."""

import math

import pygame

from . import art
from . import config as C
from . import toon
from .toon import INK, panel, shade, text

W, H = 1280, 720
GOLD = (255, 214, 92)
CREAM = (255, 248, 230)
BROWN = (96, 52, 30)


class GameView:
    """서버 상태를 받아 부드럽게 움직이도록 보간하고 효과를 관리한다."""

    def __init__(self):
        self.state = None
        self.pos = {}
        self.fx = []             # [종류, 남은시간, 전체시간, *인자]
        self.log = []            # [문장, 색, 남은시간]
        self.banner = None       # [문장, 색, 남은시간]
        self.clock = 0.0
        self.moving = {}

    def apply(self, state):
        self.state = state
        seen = set()
        for u in state["u"]:
            self._target(u[0], u[3], u[4])
            seen.add(u[0])
        for g in state["g"]:
            self._target(g["id"], g["x"], g["y"])
            seen.add(g["id"])
        for key in [k for k in self.pos if k not in seen]:
            del self.pos[key]
            self.moving.pop(key, None)
        for e in state["ev"]:
            self._event(e)

    def _target(self, uid, x, y):
        p = self.pos.get(uid)
        if p is None or math.hypot(x - p[0], y - p[1]) > 250:
            self.pos[uid] = [float(x), float(y), x, y]
        else:
            if (x, y) != (p[2], p[3]):
                self.moving[uid] = self.clock + 0.15
            p[2], p[3] = x, y

    def add(self, kind, life, *args):
        self.fx.append([kind, life, life, *args])

    def say(self, value, color, life=9.0):
        self.log.append([value, color, life])
        del self.log[:-6]

    def _event(self, e):
        kind = e[0]
        if kind == "msg":
            color = shade(C.FACTION_COLORS[e[2]], 1.6) if e[2] is not None else GOLD
            self.say(e[1], color)
        elif kind == "chat":
            self.say(f"[{e[1]}] {e[3]}", shade(C.FACTION_COLORS[e[2]], 1.8), 14.0)
        elif kind == "hit":
            self.add("num", 0.8, e[1], e[2], e[3], e[4])
        elif kind == "arrow":
            self.add("arrow", 0.22, *e[1:5])
        elif kind == "slash":
            self.add("slash", 0.18, e[1], e[2], e[3])
        elif kind == "skill":
            self.add("skill", 0.6, e[1], e[2], e[3])
        elif kind == "shout":
            self.add("shout", 1.4, e[1], e[2], e[3])
        elif kind == "die":
            self.add("die", 0.7, e[1], e[2], e[3])
        elif kind == "capture":
            self.banner = [f"{C.FACTION_NAMES[e[3]]}, {e[4]} 점령!",
                           shade(C.FACTION_COLORS[e[3]], 1.5), 3.0]

    def update(self, dt):
        self.clock += dt
        k = 1 - math.exp(-dt * 16)
        for p in self.pos.values():
            p[0] += (p[2] - p[0]) * k
            p[1] += (p[3] - p[1]) * k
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


def bar(surface, rect, ratio, color):
    """통통한 만화풍 게이지."""
    radius = rect.height // 2
    pygame.draw.rect(surface, INK, rect.inflate(4, 4), border_radius=radius + 2)
    pygame.draw.rect(surface, (90, 62, 52), rect, border_radius=radius)
    inner = rect.copy()
    inner.width = int(rect.width * max(0.0, min(1.0, ratio)))
    if inner.width > 2:
        pygame.draw.rect(surface, color, inner, border_radius=radius)
        shine = pygame.Rect(inner.x + 2, inner.y + 1, max(0, inner.width - 4), max(1, inner.height // 3))
        pygame.draw.rect(surface, shade(color, 1.45), shine, border_radius=radius)


def faction_of(me, state):
    return next(g["f"] for g in state["g"] if g["id"] == me["id"])


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.map = art.build_map()
        self.mini_scale = 230 / C.MAP_W
        self.mini = pygame.transform.smoothscale(self.map, (230, int(C.MAP_H * self.mini_scale)))
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        self.highlights = {
            "skills": pygame.Rect(786, H - 92, 182, 80),
            "army": pygame.Rect(326, H - 90, 262, 78),
            "orders": pygame.Rect(592, H - 88, 188, 76),
            "score": pygame.Rect(W / 2 - 340, 4, 680, 84),
            "minimap": pygame.Rect(W - 250, H - int(C.MAP_H * self.mini_scale) - 20, 244,
                                   int(C.MAP_H * self.mini_scale) + 16),
        }

    # ------------------------------------------------------------- 전장
    def draw(self, view, chat_line=None, show_help=False, tutorial=None):
        screen = self.screen
        state = view.state
        me = state.get("me")
        focus = view.pos.get(me["id"]) if me else None
        fx, fy = (focus[0], focus[1]) if focus else C.CENTER
        camx = int(max(0, min(C.MAP_W - W, fx - W / 2)))
        camy = int(max(0, min(C.MAP_H - H, fy - H / 2)))
        screen.blit(self.map, (0, 0), (camx, camy, W, H))
        self.overlay.fill((0, 0, 0, 0))
        for p, spec in zip(state["p"], C.POINTS):
            self._point_ground(p, spec, camx, camy)
        screen.blit(self.overlay, (0, 0))
        self.overlay.fill((0, 0, 0, 0))

        self._units(view, state, me, camx, camy)
        for p, spec in zip(state["p"], C.POINTS):
            self._point_flag(view, p, spec, camx, camy)
        self._effects(view, camx, camy)
        screen.blit(self.overlay, (0, 0))
        self._effect_labels(view, camx, camy)

        if tutorial and tutorial.active and me:
            self._guide_arrow(view, tutorial, fx, fy, camx, camy)
        self._hud(view, state, me)
        self._log(view, chat_line)
        self._minimap(state, me, camx, camy, tutorial, view.clock)
        if tutorial and tutorial.active and me and state["winner"] is None:
            self._tutorial(view, tutorial, faction_of(me, state))
        elif show_help:
            self._help()
        self._banners(view, state, me)

    def _point_ground(self, p, spec, camx, camy):
        _, _, x, y, r, _, _ = spec
        sx, sy = x - camx, y - camy
        if not (-r - 50 < sx < W + r + 50 and -r - 50 < sy < H + r + 50):
            return
        col = C.FACTION_COLORS[p["owner"]]
        for i in range(36):                                     # 점선 원
            a = i * math.tau / 36
            pygame.draw.line(self.overlay, (*col, 210), (sx + math.cos(a) * r, sy + math.sin(a) * r),
                             (sx + math.cos(a + 0.09) * r, sy + math.sin(a + 0.09) * r), 7)
        if p["cap"] is not None:
            c2 = shade(C.FACTION_COLORS[p["cap"]], 1.3)
            rect = pygame.Rect(sx - r + 12, sy - r + 12, (r - 12) * 2, (r - 12) * 2)
            end, start = math.pi / 2, math.pi / 2 - math.tau * p["prog"]
            pygame.draw.arc(self.overlay, (*INK, 230), rect.inflate(4, 4), start, end, 15)
            pygame.draw.arc(self.overlay, (*c2, 250), rect, start, end, 11)

    def _point_flag(self, view, p, spec, camx, camy):
        _, name, x, y, r, _, castle = spec
        sx, sy = x - camx, y - camy + 36
        if not (-140 < sx < W + 140 and -20 < sy < H + 170):
            return
        screen = self.screen
        col = C.FACTION_COLORS[p["owner"]]
        pygame.draw.line(screen, INK, (sx, sy), (sx, sy - 104), 9)
        pygame.draw.line(screen, (162, 108, 62), (sx, sy), (sx, sy - 104), 4)
        wave = [math.sin(view.clock * 4 + i) * 5 for i in range(3)]
        pts = [(sx + 3, sy - 102), (sx + 34, sy - 96 + wave[0]), (sx + 66, sy - 94 + wave[1]),
               (sx + 62, sy - 58 + wave[2]), (sx + 34, sy - 58 + wave[0]), (sx + 3, sy - 62)]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, INK, pts, 3)
        text(screen, C.FACTION_HANJA[p["owner"]], (sx + 33, sy - 78), 25, CREAM, anchor="center")
        pygame.draw.circle(screen, INK, (sx, sy - 107), 8)
        pygame.draw.circle(screen, GOLD, (sx, sy - 107), 5)
        label = name
        if p["cap"] is not None:
            label += f"  점령 {int(p['prog'] * 100)}%"
        elif castle and not any(o for f, o in enumerate(p["open"]) if f != p["owner"]):
            label += "  (성문 굳게 닫힘)"
        text(screen, label, (sx, sy + 6), 19, CREAM, anchor="midtop")

    def _units(self, view, state, me, camx, camy):
        screen = self.screen
        items = []
        for u in state["u"]:
            p = view.pos[u[0]]
            items.append((p[1], p[0], u[0], C.KINDS[u[1]], u[2], u[5], u[6], u[7], None))
        for g in state["g"]:
            if g["alive"]:
                p = view.pos[g["id"]]
                items.append((p[1], p[0], g["id"], "general", g["f"], g["hp"], g["face"], g["sw"], g))
        items.sort(key=lambda it: (it[0], it[2]))
        fw, fh = art.FOOT
        my_faction = faction_of(me, state) if me else None
        labels = []
        for y, x, uid, kind, faction, hp, face, swinging, g in items:
            sx, sy = int(x - camx), int(y - camy)
            if not (-80 < sx < W + 80 and -40 < sy < H + 100):
                continue
            walking = view.moving.get(uid, 0) > view.clock
            frame = int(view.clock * 8 + uid) % 2 if walking else 0
            img = art.sprite(kind, faction, face, frame, bool(swinging), g["n"] if g else None)
            left = fw if face > 0 else art.SPRITE_W - fw
            if g:
                mine = me and uid == me["id"]
                if mine:
                    pygame.draw.ellipse(screen, INK, (sx - 34, sy - 12, 68, 26), 7)
                    pygame.draw.ellipse(screen, GOLD, (sx - 32, sy - 11, 64, 24), 4)
                if g["buff"]:
                    pygame.draw.ellipse(screen, (255, 140, 50), (sx - 42, sy - 17, 84, 36), 3)
                screen.blit(img, (sx - left, sy - fh))
                labels.append((sx, sy, g, mine))
            else:
                screen.blit(img, (sx - left, sy - fh))
                if hp < 100:
                    bar(screen, pygame.Rect(sx - 13, sy - 58, 26, 5), hp / 100,
                        (112, 214, 80) if faction == my_faction else (240, 86, 62))
        for sx, sy, g, mine in labels:
            col = GOLD if mine else shade(C.FACTION_COLORS[g["f"]], 1.8)
            text(screen, f"{g['n']}  Lv.{g['lv']}", (sx, sy - 106), 17, col, anchor="midbottom")
            bar(screen, pygame.Rect(sx - 32, sy - 106, 64, 7), g["hp"] / 100,
                (112, 214, 80) if mine else (240, 86, 62))

    def _effects(self, view, camx, camy):
        o = self.overlay
        for f in view.fx:
            kind, life, total = f[0], f[1], f[2]
            t = 1 - life / total
            if kind == "arrow":
                x1, y1, x2, y2 = f[3:7]

                def at(k):
                    return (x1 + (x2 - x1) * k - camx,
                            y1 - 28 + (y2 - y1) * k - math.sin(k * math.pi) * 36 - camy)

                head, tail = at(t), at(max(0.0, t - 0.2))
                pygame.draw.line(o, (*INK, 255), tail, head, 5)
                pygame.draw.line(o, (255, 236, 190, 255), tail, head, 2)
                pygame.draw.circle(o, (235, 240, 250, 255), head, 3)
            elif kind == "slash":
                x, y, face = f[3:6]
                sx, sy = x - camx, y - camy - 32
                base = 0 if face > 0 else math.pi
                outer = [(sx + math.cos(base - 1.3 + i * 0.26 * (0.4 + t)) * 78,
                          sy + math.sin(base - 1.3 + i * 0.26 * (0.4 + t)) * 56) for i in range(11)]
                inner = [(sx + (px - sx) * (1 - 0.3 * math.sin(i / 10 * math.pi)),
                          sy + (py - sy) * (1 - 0.3 * math.sin(i / 10 * math.pi)))
                         for i, (px, py) in enumerate(outer)]
                alpha = int(235 * (1 - t))
                pygame.draw.polygon(o, (255, 250, 214, alpha), outer + inner[::-1])
                pygame.draw.lines(o, (255, 190, 70, alpha), False, outer, 4)
            elif kind == "die":
                x, y, faction = f[3:6]
                sx, sy = x - camx, y - camy - 16
                alpha = int(230 * (1 - t))
                for i in range(5):                              # 연기 뭉게
                    a = i * math.tau / 5
                    pos = (sx + math.cos(a) * 22 * t, sy + math.sin(a) * 14 * t - 14 * t)
                    pygame.draw.circle(o, (250, 244, 226, alpha), pos, 11 * (1 - t * 0.4))
                    pygame.draw.circle(o, (*INK, alpha), pos, 11 * (1 - t * 0.4), 2)
            elif kind == "skill":
                name, x, y = f[3:6]
                sx, sy = int(x - camx), int(y - camy)
                alpha = int(240 * (1 - t))
                if name == "q":
                    r = 50 + 100 * t
                    burst = [(sx + math.cos(i * math.pi / 10 + t * 4) * (r if i % 2 == 0 else r * 0.68),
                              sy - 24 + math.sin(i * math.pi / 10 + t * 4) * (r if i % 2 == 0 else r * 0.68) * 0.75)
                             for i in range(20)]
                    pygame.draw.polygon(o, (255, 224, 96, alpha // 2), burst)
                    pygame.draw.polygon(o, (255, 250, 220, alpha), burst, 6)
                elif name == "e":
                    for k in (1.0, 0.7, 0.4):
                        pygame.draw.circle(o, (255, 140, 50, int(alpha * k)), (sx, sy), int(300 * t * k) + 24, 8)
                else:
                    for i in range(4):
                        pygame.draw.circle(o, (255, 255, 255, alpha), (sx - i * 18, sy - 10 + (i % 2) * 8),
                                           int(16 * (1 - t)) + 4, 3)

    def _effect_labels(self, view, camx, camy):
        for f in view.fx:
            kind, life, total = f[0], f[1], f[2]
            t = 1 - life / total
            if kind == "num":
                x, y, dmg, _ = f[3:7]
                pop = 30 if t < 0.15 else 23
                text(self.screen, str(dmg), (x - camx, y - camy - 70 - 34 * t), pop, (255, 232, 92),
                     title=True, anchor="center")
            elif kind == "shout":
                x, y, value = f[3:6]
                text(self.screen, value, (x - camx, y - camy - 138 - 14 * t), 24, (255, 240, 160),
                     title=True, anchor="center")

    # ------------------------------------------------------------- 화면 정보
    def _hud(self, view, state, me):
        screen = self.screen
        panel(screen, (W / 2 - 336, 4, 672, 84), "wood")
        for slot, faction in enumerate(C.FACTIONS):
            x = W / 2 - 316 + slot * 122
            score = state["score"][faction]
            text(screen, f"{C.FACTION_HANJA[faction]} {C.FACTION_NAMES[faction]}  {score}", (x, 16), 19,
                 shade(C.FACTION_COLORS[faction], 1.8))
            bar(screen, pygame.Rect(x + 2, 50, 104, 11), score / C.WAR_SCORE_TO_WIN, C.FACTION_COLORS[faction])
        for i, (p, spec) in enumerate(zip(state["p"], C.POINTS)):
            cx = W / 2 + 62 + i * 39
            size = 14 if spec[6] else 11
            pygame.draw.circle(screen, INK, (cx, 34), size + 4)
            ring = shade(C.FACTION_COLORS[p["cap"]], 1.4) if p["cap"] is not None else (238, 204, 140)
            pygame.draw.circle(screen, ring, (cx, 34), size + 1)
            pygame.draw.circle(screen, C.FACTION_COLORS[p["owner"]], (cx, 34), size - 3)
            text(screen, spec[1], (cx, 62), 13, anchor="center", weight=3)
        left = state["left"]
        text(screen, f"남은 시간 {left // 60}:{left % 60:02d}", (W / 2, 103), 18, anchor="center")

        if not me:
            return
        faction = faction_of(me, state)
        panel(screen, (318, H - 122, 660, 120), "wood")
        text(screen, f"Lv.{me['lv']}", (336, H - 115), 26, GOLD, title=True)
        bar(screen, pygame.Rect(404, H - 108, 244, 15), me["hp"] / me["max_hp"], (232, 72, 60))
        text(screen, f"{me['hp']} / {me['max_hp']}", (526, H - 101), 14, anchor="center", weight=3)
        bar(screen, pygame.Rect(404, H - 88, 244, 6), me["xp"] / me["next"], (96, 176, 250))
        total = sum(me["army"].values())
        text(screen, f"군자금 {me['gold']}", (664, H - 114), 20, GOLD)
        text(screen, f"병력 {total}/{me['cap']}", (792, H - 114), 20)
        text(screen, f"참수 {me['kills']}", (902, H - 112), 16)
        x = 334
        for key, kind in zip("ZXC", ("spear", "bow", "cav")):
            face = art.sprite(kind, faction, 1, 0, False)
            screen.blit(pygame.transform.smoothscale(face, (68, 68)), (x - 10, H - 92))
            text(screen, f"{me['army'][kind]}", (x + 52, H - 70), 24, title=True)
            text(screen, f"{key} · {C.UNITS[kind]['cost']}금", (x + 8, H - 36), 14, (255, 226, 170), weight=3)
            x += 86
        text(screen, f"군령  {C.ORDERS[me['order']]}  (1·2·3)", (598, H - 80), 17)
        form = C.FORMATIONS[me["form"]]
        text(screen, f"진형  {form['name']}  (F)", (598, H - 56), 17)
        text(screen, form["desc"], (598, H - 32), 12, (240, 214, 170), weight=3)
        x = 796
        for key, skill in C.SKILLS.items():
            box = pygame.Rect(x, H - 85, 52, 66)
            cd = me["cd"][key]
            panel(screen, box.inflate(6, 4), "red" if cd <= 0 else "dim")
            text(screen, key.upper(), (box.centerx, box.y + 24), 27, title=True, anchor="center")
            label = skill["name"] if cd <= 0 else f"{cd:.0f}초"
            text(screen, label, (box.centerx, box.y + 49), 13, anchor="center", weight=3)
            x += 58

    def _help(self):
        screen = self.screen
        lines = ["W A S D / 방향키 : 이동", "스페이스 : 무기 휘두르기", "Q 선풍참  E 고무  R 질주",
                 "1 따르라  2 돌격  3 사수", "F : 진형 바꾸기", "Z 창병  X 궁병  C 기병",
                 "Enter : 채팅  F12 : 화면 저장", "F1 : 튜토리얼 다시 보기", "H : 닫기   Esc 두 번 : 나가기",
                 "", f"적 도성 함락 또는 천하 점수 {C.WAR_SCORE_TO_WIN}"]
        panel(screen, (10, 118, 292, 66 + len(lines) * 23))
        text(screen, "조작법", (156, 134), 24, BROWN, title=True, anchor="midtop", outline=None)
        for i, line in enumerate(lines):
            text(screen, line, (28, 172 + i * 23), 17, BROWN, outline=None)

    def _tutorial(self, view, tutorial, faction):
        screen = self.screen
        step, _, hint, highlight = tutorial.step
        if highlight:
            rect = self.highlights[highlight]
            grow = int(5 + math.sin(view.clock * 6) * 4)
            pygame.draw.rect(screen, INK, rect.inflate(grow * 2 + 4, grow * 2 + 4), 9, border_radius=18)
            pygame.draw.rect(screen, (255, 232, 70), rect.inflate(grow * 2, grow * 2), 5, border_radius=16)
        area = pygame.Rect(10, 120, 440, 196)
        praising = tutorial.praise > 0
        panel(screen, area)
        bob = math.sin(view.clock * 3) * 2
        screen.blit(art.portrait(faction, 112), (area.x + 12, area.y + 26 + bob))
        text(screen, C.FACTION_ADVISORS[faction], (area.x + 68, area.y + 152), 19, anchor="center")
        x = area.x + 134
        text(screen, f"가르침 {tutorial.index + 1} / 9", (x, area.y + 14), 15, (170, 104, 54), outline=None)
        message = "훌륭하십니다!" if praising else tutorial.message
        for i, line in enumerate(toon.wrap(message, 19, area.width - 156)):
            text(screen, line, (x, area.y + 38 + i * 25), 19, BROWN, outline=None)
        chip = pygame.Rect(x, area.bottom - 64, area.width - 150, 34)
        panel(screen, chip.inflate(4, 8), "gold" if praising else "red")
        size = 17 if toon.text_width(hint, 17) < chip.width - 16 else 14
        text(screen, "성공!" if praising else hint, chip.center, size, anchor="center", weight=3)
        text(screen, "T : 튜토리얼 건너뛰기", (area.right - 16, area.bottom - 22), 13, (150, 100, 64),
             anchor="midright", outline=None)

    def _guide_arrow(self, view, tutorial, fx, fy, camx, camy):
        if tutorial.step[0] not in ("march", "capture") or not tutorial.target:
            return
        tx, ty = tutorial.target[2], tutorial.target[3]
        d = math.hypot(tx - fx, ty - fy)
        if d < 200:
            return
        a = math.atan2(ty - fy, tx - fx)
        reach = 130 + math.sin(view.clock * 7) * 9
        cx, cy = fx - camx + math.cos(a) * reach, fy - camy - 30 + math.sin(a) * reach
        pts = [(cx + math.cos(a + turn) * r, cy + math.sin(a + turn) * r)
               for turn, r in ((0, 36), (2.3, 28), (2.75, 14), (math.pi, 34), (-2.75, 14), (-2.3, 28))]
        pygame.draw.polygon(self.screen, (255, 226, 60), pts)
        pygame.draw.polygon(self.screen, INK, pts, 4)

    def _log(self, view, chat_line):
        y = H - 148
        if chat_line is not None:
            panel(self.screen, (8, y - 10, 304, 38))
            tail = chat_line
            while toon.text_width(tail, 17) > 240:
                tail = tail[1:]
            text(self.screen, f"말: {tail}_", (22, y - 3), 17, BROWN, outline=None)
            y -= 42
        for value, color, _ in reversed(view.log):
            for line in reversed(toon.wrap(value, 16, 296)):
                text(self.screen, line, (12, y), 16, color, weight=3)
                y -= 21

    def _minimap(self, state, me, camx, camy, tutorial, clock):
        screen = self.screen
        k = self.mini_scale
        mh = self.mini.get_height()
        x0, y0 = W - 243, H - mh - 13
        panel(screen, (x0 - 10, y0 - 10, 250, mh + 22), "wood")
        screen.blit(self.mini, (x0, y0))
        for u in state["u"]:
            screen.fill(shade(C.FACTION_COLORS[u[2]], 1.3), (x0 + u[3] * k - 1, y0 + u[4] * k - 1, 3, 3))
        for p, spec in zip(state["p"], C.POINTS):
            pos = (x0 + spec[2] * k, y0 + spec[3] * k)
            pygame.draw.circle(screen, INK, pos, 9)
            pygame.draw.circle(screen, C.FACTION_COLORS[p["owner"]], pos, 7)
        for g in state["g"]:
            if g["alive"]:
                mine = me and g["id"] == me["id"]
                pos = (x0 + g["x"] * k, y0 + g["y"] * k)
                pygame.draw.circle(screen, INK, pos, 7 if mine else 5)
                pygame.draw.circle(screen, GOLD if mine else shade(C.FACTION_COLORS[g["f"]], 1.6), pos,
                                   5 if mine else 3)
        if tutorial and tutorial.active and tutorial.target and tutorial.step[0] in ("march", "capture"):
            pos = (x0 + tutorial.target[2] * k, y0 + tutorial.target[3] * k)
            pygame.draw.circle(screen, (255, 232, 70), pos, 13 + math.sin(clock * 7) * 3, 3)
        pygame.draw.rect(screen, CREAM, (x0 + camx * k, y0 + camy * k, W * k, H * k), 2)

    def _banners(self, view, state, me):
        screen = self.screen
        if state["winner"] is not None:
            shadow = pygame.Surface((W, H), pygame.SRCALPHA)
            shadow.fill((20, 10, 8, 140))
            screen.blit(shadow, (0, 0))
            winner = state["winner"]
            won = me and faction_of(me, state) == winner
            panel(screen, (W / 2 - 320, 180, 640, 280))
            text(screen, "대 승 리" if won else "패  배", (W / 2, 262), 92,
                 (255, 224, 80) if won else (190, 190, 204), title=True, anchor="center",
                 weight=16, gradient_to=(236, 104, 40) if won else (120, 120, 140))
            text(screen, f"{C.FACTION_NAMES[winner]}나라의 {C.FACTION_LORDS[winner]}, 천하를 손에 넣다",
                 (W / 2, 356), 26, BROWN, anchor="center", outline=None)
            text(screen, f"{state['reset']:.0f}초 뒤 다음 전투", (W / 2, 412), 20, BROWN, anchor="center",
                 outline=None)
        elif view.banner:
            text(screen, view.banner[0], (W / 2, 150), 42, view.banner[1], title=True, anchor="center")
        if me and me["dead"] > 0:
            text(screen, "장군이 쓰러졌다!", (W / 2, H / 2 - 40), 52, (255, 120, 90), title=True,
                 anchor="center")
            text(screen, f"{me['dead']:.0f}초 뒤 도성에서 다시 일어섭니다", (W / 2, H / 2 + 16), 24,
                 anchor="center")
