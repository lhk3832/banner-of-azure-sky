"""서버가 보낸 상태를 만화풍 화면으로 그린다."""

import math

import pygame

from . import art
from . import config as C
from . import iso
from . import toon
from .toon import INK, panel, shade, text

W, H = 1280, 720
GOLD = (255, 214, 92)
CREAM = (255, 248, 230)
BROWN = (244, 226, 192)      # 어두운 판 위의 본문 글자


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
        self.swings = {}         # 휘두르기 시작한 시각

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
        self.ground = art.build_ground()
        self.left, self.top = art.iso_bounds()[:2]
        # 화면에서 빨리 골라 그리도록 지물을 투영해 칸에 담아 둔다
        self.cells = {}
        for x, y, image, (ax, ay) in art.build_props():
            sx, sy = iso.project(x, y)
            self.cells.setdefault((int(sx // 256), int(sy // 256)), []).append((sy, sx, image, ax, ay))
        gw, gh = self.ground.get_size()
        self.mini_scale = 250 / gw
        self.mini = pygame.transform.smoothscale(self.ground, (250, int(gh * self.mini_scale)))
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        self.glow = pygame.Surface((W, H))                # 더하기로 겹치는 빛
        self.grade = self._make_grade()
        self.camx = self.camy = 0
        self.mine_at = None
        mh = self.mini.get_height()
        self.highlights = {
            "skills": pygame.Rect(786, H - 92, 182, 80),
            "army": pygame.Rect(326, H - 90, 262, 78),
            "orders": pygame.Rect(592, H - 88, 188, 76),
            "score": pygame.Rect(W / 2 - 340, 4, 680, 84),
            "minimap": pygame.Rect(W - 272, H - mh - 22, 266, mh + 18),
        }

    @staticmethod
    def _make_grade():
        """노을빛 색감과 가장자리 어둠."""
        small = pygame.Surface((64, 36), pygame.SRCALPHA)
        for x in range(64):
            for y in range(36):
                d = math.hypot((x - 31.5) / 32, (y - 17.5) / 18)
                edge = max(0.0, min(1.0, (d - 0.62) / 0.75))
                if edge > 0:
                    small.set_at((x, y), (18, 6, 24, int(170 * edge)))
                else:
                    small.set_at((x, y), (255, 150, 80, int(30 * max(0.0, 1 - (y / 36) * 2.2))))
        return pygame.transform.smoothscale(small, (W, H))

    def to_screen(self, x, y):
        sx, sy = iso.project(x, y)
        return sx - self.camx, sy - self.camy

    # ------------------------------------------------------------- 전장
    def draw(self, view, chat_line=None, show_help=False, tutorial=None):
        screen = self.screen
        state = view.state
        me = state.get("me")
        focus = view.pos.get(me["id"]) if me else None
        fx, fy = (focus[0], focus[1]) if focus else C.CENTER
        px, py = iso.project(fx, fy)
        gw, gh = self.ground.get_size()
        self.camx = int(max(self.left, min(self.left + gw - W, px - W / 2)))
        self.camy = int(max(self.top, min(self.top + gh - H, py - H / 2 - 30)))
        self.mine_at = (px, py) if focus else None
        screen.blit(self.ground, (0, 0), (self.camx - self.left, self.camy - self.top, W, H))

        self.overlay.fill((0, 0, 0, 0))
        for p, spec in zip(state["p"], C.POINTS):
            self._point_ground(p, spec)
        screen.blit(self.overlay, (0, 0))

        self._scene(view, state, me)
        self.overlay.fill((0, 0, 0, 0))
        self.glow.fill((0, 0, 0))
        self._effects(view)
        screen.blit(self.overlay, (0, 0))
        screen.blit(self.glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(self.grade, (0, 0))
        for p, spec in zip(state["p"], C.POINTS):
            self._point_label(view, p, spec)
        self._effect_labels(view)

        if tutorial and tutorial.active and me:
            self._guide_arrow(view, tutorial, fx, fy)
        self._hud(view, state, me)
        self._log(view, chat_line)
        self._minimap(state, me, tutorial, view.clock)
        if tutorial and tutorial.active and me and state["winner"] is None:
            self._tutorial(view, tutorial, faction_of(me, state))
        elif show_help:
            self._help()
        self._banners(view, state, me)

    def _ellipse(self, x, y, radius):
        """월드의 원은 화면에서 납작한 타원이 된다."""
        sx, sy = self.to_screen(x, y)
        rx, ry = radius * iso.SCALE, radius * iso.SCALE * iso.TILT
        return pygame.Rect(sx - rx, sy - ry, rx * 2, ry * 2)

    def _point_ground(self, p, spec):
        _, _, x, y, r, _, _ = spec
        rect = self._ellipse(x, y, r)
        if not rect.colliderect(self.screen.get_rect()):
            return
        col = C.FACTION_COLORS[p["owner"]]
        pygame.draw.ellipse(self.overlay, (*col, 60), rect, 16)
        pygame.draw.ellipse(self.overlay, (*shade(col, 1.3), 190), rect.inflate(-8, -6), 3)
        if p["cap"] is not None:
            c2 = shade(C.FACTION_COLORS[p["cap"]], 1.5)
            end, start = math.pi / 2, math.pi / 2 - math.tau * p["prog"]
            pygame.draw.arc(self.overlay, (*c2, 250), rect.inflate(-24, -16), start, end, 9)

    def _point_label(self, view, p, spec):
        _, name, x, y, r, _, castle = spec
        sx, sy = self.to_screen(x, y)
        if not (-140 < sx < W + 140 and 40 < sy < H + 200):
            return
        screen = self.screen
        col = C.FACTION_COLORS[p["owner"]]
        pygame.draw.line(screen, INK, (sx, sy), (sx, sy - 118), 6)
        pygame.draw.line(screen, (150, 108, 70), (sx, sy), (sx, sy - 118), 2)
        wave = [math.sin(view.clock * 4 + i) * 5 for i in range(3)]
        pts = [(sx + 2, sy - 116), (sx + 30, sy - 110 + wave[0]), (sx + 60, sy - 110 + wave[1]),
               (sx + 54, sy - 76 + wave[2]), (sx + 30, sy - 74 + wave[0]), (sx + 2, sy - 76)]
        pygame.draw.polygon(screen, shade(col, 0.85), pts)
        pygame.draw.lines(screen, GOLD, True, pts, 2)
        text(screen, C.FACTION_HANJA[p["owner"]], (sx + 29, sy - 94), 25, CREAM, anchor="center")
        pygame.draw.circle(screen, GOLD, (sx, sy - 120), 5)
        label = name
        if p["cap"] is not None:
            label += f"  점령 {int(p['prog'] * 100)}%"
        elif castle and not any(o for f, o in enumerate(p["open"]) if f != p["owner"]):
            label += "  (성문 굳게 닫힘)"
        text(screen, label, (sx, sy + 8), 19, CREAM, anchor="midtop")

    def _scene(self, view, state, me):
        """지물과 인물을 뒤에서 앞 순서로 함께 그린다."""
        screen = self.screen
        camx, camy = self.camx, self.camy
        items = []
        for cx in range(int((camx - 300) // 256), int((camx + W + 300) // 256) + 1):
            for cy in range(int((camy - 100) // 256), int((camy + H + 360) // 256) + 1):
                for sy, sx, image, ax, ay in self.cells.get((cx, cy), ()):
                    items.append((sy, 0, sx, image, ax, ay, None))
        my_faction = faction_of(me, state) if me else None
        units = [(u[0], C.KINDS[u[1]], u[2], u[5], u[6], u[7], None) for u in state["u"]]
        units += [(g["id"], "general", g["f"], g["hp"], g["face"], g["sw"], g) for g in state["g"] if g["alive"]]
        for uid, kind, faction, hp, heading, swinging, g in units:
            p = view.pos[uid]
            sx, sy = iso.project(p[0], p[1])
            if not (-120 < sx - camx < W + 120 and -60 < sy - camy < H + 180):
                continue
            side, back = iso.facing(heading)
            if swinging:
                since = view.clock - view.swings.setdefault(uid, view.clock)
                frame = 4 if since < 0.09 else 5
            else:
                view.swings.pop(uid, None)
                walking = view.moving.get(uid, 0) > view.clock
                frame = int(view.clock * 9 + uid) % 4 if walking else 1
            image, (ax, ay) = art.sprite(kind, faction, side, back, frame, g["n"] if g else None)
            items.append((sy, uid, sx, image, ax, ay, (kind, faction, hp, g)))
        items.sort(key=lambda it: (it[0], it[1]))

        labels = []
        for sy, uid, sx, image, ax, ay, info in items:
            x, y = int(sx - camx), int(sy - camy)
            if info is None:
                # 성벽이나 나무가 내 장군을 가리면 비쳐 보이게 한다
                if (self.mine_at and sy > self.mine_at[1]
                        and abs(sx - self.mine_at[0]) < image.get_width() * 0.4
                        and sy - self.mine_at[1] < ay):
                    image = image.copy()
                    image.set_alpha(120)
                screen.blit(image, (x - ax, y - ay))
                continue
            kind, faction, hp, g = info
            if g:
                mine = me and uid == me["id"]
                ring = pygame.Rect(x - 40, y - 17, 80, 34)
                pygame.draw.ellipse(screen, GOLD if mine else shade(C.FACTION_COLORS[faction], 1.3), ring,
                                    4 if mine else 2)
                if g["buff"]:
                    pygame.draw.ellipse(screen, (255, 140, 50), ring.inflate(18, 8), 3)
                labels.append((x, y, g, mine))
            screen.blit(image, (x - ax, y - ay))
            if not g and hp < 100:
                bar(screen, pygame.Rect(x - 14, y - (112 if kind == "cav" else 90), 28, 4), hp / 100,
                    (118, 210, 90) if faction == my_faction else (230, 82, 60))
        for x, y, g, mine in labels:
            col = GOLD if mine else shade(C.FACTION_COLORS[g["f"]], 1.8)
            text(screen, f"{g['n']}  Lv.{g['lv']}", (x, y - 136), 17, col, anchor="midbottom")
            bar(screen, pygame.Rect(x - 36, y - 136, 72, 7), g["hp"] / 100,
                (118, 210, 90) if mine else (230, 82, 60))

    def _spark(self, x, y, angle, length, col, width=2):
        end = (x + math.cos(angle) * length, y + math.sin(angle) * length * 0.7)
        pygame.draw.line(self.glow, col, (x, y), end, width)

    def _effects(self, view):
        o, glow = self.overlay, self.glow

        def lit(r, g, b, k):
            return int(r * k), int(g * k), int(b * k)

        for f in view.fx:
            kind, life, total = f[0], f[1], f[2]
            t = 1 - life / total
            fade = max(0.0, 1 - t)
            if kind == "arrow":
                x1, y1 = self.to_screen(f[3], f[4])
                x2, y2 = self.to_screen(f[5], f[6])

                def at(k):
                    return (x1 + (x2 - x1) * k, y1 - 46 + (y2 - y1) * k - math.sin(k * math.pi) * 40)

                head = at(t)
                pygame.draw.line(o, (40, 24, 14, 255), at(max(0.0, t - 0.24)), head, 3)
                pygame.draw.line(glow, (90, 70, 40), at(max(0.0, t - 0.5)), head, 2)
            elif kind == "slash":
                sx, sy = self.to_screen(f[3], f[4])
                hx, hy = iso.project(math.cos(f[5] * math.pi / 4), math.sin(f[5] * math.pi / 4))
                base = math.atan2(hy / iso.TILT, hx)
                sweep = [base - 1.5 + i * 0.2 * (0.6 + t * 0.6) for i in range(15)]

                def arc(a, r):
                    return (sx + math.cos(a) * r, sy - 40 + math.sin(a) * r * 0.62)

                outer = [arc(a, 104) for a in sweep]
                inner = [arc(a, 104 - 40 * math.sin(i / 14 * math.pi)) for i, a in enumerate(sweep)]
                pygame.draw.polygon(glow, lit(150, 92, 24, fade), outer + inner[::-1])
                pygame.draw.lines(glow, lit(255, 224, 140, fade), False, outer, 4)
                for a in sweep[2::2]:
                    px, py = arc(a, 100)
                    self._spark(px, py, a, 26 * fade + 4, lit(255, 190, 70, fade))
            elif kind == "die":
                x, y = self.to_screen(f[3], f[4])
                for i in range(6):                             # 흙먼지
                    a = i * math.tau / 6 + f[3]
                    pos = (x + math.cos(a) * 30 * t, y - 14 + math.sin(a) * 14 * t - 10 * t)
                    pygame.draw.circle(o, (176, 150, 116, int(130 * fade)), pos, 6 + 9 * t)
            elif kind == "skill":
                name = f[3]
                sx, sy = self.to_screen(f[4], f[5])
                if name == "q":
                    r = 60 + 130 * t
                    ring = pygame.Rect(sx - r, sy - 34 - r * 0.56, r * 2, r * 1.12)
                    pygame.draw.ellipse(glow, lit(220, 150, 50, fade), ring, 14)
                    pygame.draw.ellipse(glow, lit(255, 240, 190, fade), ring.inflate(-22, -14), 4)
                    for i in range(34):
                        a = i * math.tau / 34 + i * i * 0.7
                        self._spark(sx + math.cos(a) * r * 0.7, sy - 34 + math.sin(a) * r * 0.4, a,
                                    60 * fade + 8, lit(255, 196, 80, fade), 3)
                elif name == "e":
                    for k in (1.0, 0.72, 0.44):
                        pygame.draw.ellipse(glow, lit(200, 100, 30, fade * k),
                                            self._ellipse(f[4], f[5], 300 * t * k + 20), 9)
                    for i in range(14):                        # 솟는 기세
                        a = i * math.tau / 14
                        x, y = sx + math.cos(a) * 60, sy + math.sin(a) * 34
                        pygame.draw.line(glow, lit(190, 120, 40, fade), (x, y - 100 * t), (x, y - 100 * t - 44), 4)
                else:
                    for i in range(9):
                        y = sy - 80 + (i % 4) * 22
                        pygame.draw.line(glow, lit(110, 150, 200, fade), (sx - 70 + i * 9, y), (sx - 20 + i * 9, y), 3)
            elif kind == "num" and t < 0.3:                    # 타격 불꽃
                x, y = self.to_screen(f[3], f[4])
                power = 1 - t / 0.3
                pygame.draw.circle(glow, lit(150, 110, 50, power), (x, y - 48), 8 + 16 * t)
                for i in range(9):
                    a = i * math.tau / 9 + f[3] * 0.13
                    self._spark(x, y - 48, a, 14 + 110 * t, lit(255, 206, 110, power))

    def _effect_labels(self, view):
        for f in view.fx:
            kind, life, total = f[0], f[1], f[2]
            t = 1 - life / total
            if kind == "num":
                x, y = self.to_screen(f[3], f[4])
                text(self.screen, str(f[5]), (x, y - 96 - 34 * t), 32 if t < 0.15 else 24, (255, 224, 110),
                     title=True, anchor="center")
            elif kind == "shout":
                x, y = self.to_screen(f[3], f[4])
                text(self.screen, f[5], (x, y - 180 - 14 * t), 24, (255, 232, 160), title=True,
                     anchor="center")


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
            face, (ax, ay) = art.sprite(kind, faction, 1, False, 1)
            crop = face.subsurface(pygame.Rect(ax - 38, ay - (112 if kind == "cav" else 92), 84, 100))
            screen.blit(pygame.transform.smoothscale(crop, (48, 57)), (x, H - 92))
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
        text(screen, f"가르침 {tutorial.index + 1} / 9", (x, area.y + 14), 15, (232, 178, 96), outline=None)
        message = "훌륭하십니다!" if praising else tutorial.message
        for i, line in enumerate(toon.wrap(message, 19, area.width - 156)):
            text(screen, line, (x, area.y + 38 + i * 25), 19, BROWN, outline=None)
        chip = pygame.Rect(x, area.bottom - 64, area.width - 150, 34)
        panel(screen, chip.inflate(4, 8), "gold" if praising else "red")
        size = 17 if toon.text_width(hint, 17) < chip.width - 16 else 14
        text(screen, "성공!" if praising else hint, chip.center, size, anchor="center", weight=3)
        text(screen, "T : 튜토리얼 건너뛰기", (area.right - 16, area.bottom - 22), 13, (196, 164, 124),
             anchor="midright", outline=None)

    def _guide_arrow(self, view, tutorial, fx, fy):
        if tutorial.step[0] not in ("march", "capture") or not tutorial.target:
            return
        tx, ty = tutorial.target[2], tutorial.target[3]
        if math.hypot(tx - fx, ty - fy) < 200:
            return
        x0, y0 = self.to_screen(fx, fy)
        x1, y1 = self.to_screen(tx, ty)
        a = math.atan2(y1 - y0, x1 - x0)
        reach = 150 + math.sin(view.clock * 7) * 9
        cx, cy = x0 + math.cos(a) * reach, y0 - 40 + math.sin(a) * reach * 0.8
        pts = [(cx + math.cos(a + turn) * r, cy + math.sin(a + turn) * r)
               for turn, r in ((0, 36), (2.3, 28), (2.75, 14), (math.pi, 34), (-2.75, 14), (-2.3, 28))]
        pygame.draw.polygon(self.screen, (255, 206, 70), pts)
        pygame.draw.polygon(self.screen, INK, pts, 3)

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

    def _minimap(self, state, me, tutorial, clock):
        screen = self.screen
        k = self.mini_scale
        mw, mh = self.mini.get_size()
        x0, y0 = W - mw - 14, H - mh - 13
        panel(screen, (x0 - 10, y0 - 10, mw + 20, mh + 22), "wood")
        screen.blit(self.mini, (x0, y0))

        def at(x, y):
            sx, sy = iso.project(x, y)
            return x0 + (sx - self.left) * k, y0 + (sy - self.top) * k

        for u in state["u"]:
            screen.fill(shade(C.FACTION_COLORS[u[2]], 1.4), (*at(u[3], u[4]), 3, 3))
        for p, spec in zip(state["p"], C.POINTS):
            pos = at(spec[2], spec[3])
            pygame.draw.circle(screen, INK, pos, 8)
            pygame.draw.circle(screen, C.FACTION_COLORS[p["owner"]], pos, 6)
        for g in state["g"]:
            if g["alive"]:
                mine = me and g["id"] == me["id"]
                pos = at(g["x"], g["y"])
                pygame.draw.circle(screen, INK, pos, 6 if mine else 5)
                pygame.draw.circle(screen, GOLD if mine else shade(C.FACTION_COLORS[g["f"]], 1.6), pos,
                                   5 if mine else 3)
        if tutorial and tutorial.active and tutorial.target and tutorial.step[0] in ("march", "capture"):
            pygame.draw.circle(screen, (255, 222, 90), at(tutorial.target[2], tutorial.target[3]),
                               12 + math.sin(clock * 7) * 3, 3)
        pygame.draw.rect(screen, CREAM, (x0 + (self.camx - self.left) * k, y0 + (self.camy - self.top) * k,
                                         W * k, H * k), 2)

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
