"""서버가 보낸 상태를 화면에 그린다."""

import math

import pygame

from . import art
from . import config as C
from .art import shade, text

W, H = 1280, 720
GOLD = (236, 196, 96)
PANEL = (30, 22, 18, 215)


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
            self._event(e, state)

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
        del self.log[:-7]

    def _event(self, e, state):
        kind = e[0]
        if kind == "msg":
            color = shade(C.FACTION_COLORS[e[2]], 1.7) if e[2] is not None else GOLD
            self.say(e[1], color)
        elif kind == "chat":
            self.say(f"[{e[1]}] {e[3]}", shade(C.FACTION_COLORS[e[2]], 1.9), 14.0)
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
            self.add("die", 3.0, e[1], e[2], e[3])
        elif kind == "capture":
            me = state.get("me")
            names = {p[0]: p[1] for p in C.POINTS}
            point = next((names[p["id"]] for p, spec in zip(state["p"], C.POINTS)
                          if (spec[2], spec[3]) == (e[1], e[2])), "거점")
            if me:
                self.banner = [f"{C.FACTION_NAMES[e[3]]}, {point} 점령!",
                               shade(C.FACTION_COLORS[e[3]], 1.7), 3.0]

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


def panel(surface, rect, color=PANEL, border=(150, 116, 64)):
    box = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(box, color, box.get_rect(), border_radius=8)
    pygame.draw.rect(box, border, box.get_rect(), 2, border_radius=8)
    surface.blit(box, rect.topleft)


def bar(surface, rect, ratio, color, back=(40, 28, 24)):
    pygame.draw.rect(surface, back, rect)
    inner = rect.copy()
    inner.width = int(rect.width * max(0.0, min(1.0, ratio)))
    pygame.draw.rect(surface, color, inner)
    pygame.draw.rect(surface, (16, 10, 8), rect, 1)


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.map = art.build_map()
        scale = 240 / C.MAP_W
        self.mini_scale = scale
        self.mini = pygame.transform.smoothscale(self.map, (240, int(C.MAP_H * scale)))
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA)

    # ------------------------------------------------------------- 전장
    def draw(self, view, chat_line=None, show_help=False):
        screen = self.screen
        state = view.state
        me = state.get("me")
        focus = view.pos.get(me["id"]) if me else None
        fx, fy = (focus[0], focus[1]) if focus else (C.MAP_W / 2, C.MAP_H / 2)
        camx = int(max(0, min(C.MAP_W - W, fx - W / 2)))
        camy = int(max(0, min(C.MAP_H - H, fy - H / 2)))
        screen.blit(self.map, (0, 0), (camx, camy, W, H))
        self.overlay.fill((0, 0, 0, 0))

        for p, spec in zip(state["p"], C.POINTS):
            self._point_ground(p, spec, camx, camy)
        for f in view.fx:
            if f[0] == "die":
                _, life, total, x, y, faction = f
                col = shade(C.FACTION_COLORS[faction], 0.6)
                pygame.draw.ellipse(self.overlay, (*col, int(170 * life / total)),
                                    (x - camx - 13, y - camy - 6, 26, 12))
        screen.blit(self.overlay, (0, 0))
        self.overlay.fill((0, 0, 0, 0))

        self._units(view, state, me, camx, camy)
        for p, spec in zip(state["p"], C.POINTS):
            self._point_flag(view, p, spec, camx, camy)
        self._effects(view, camx, camy)
        screen.blit(self.overlay, (0, 0))

        self._hud(view, state, me, show_help)
        self._log(view, chat_line)
        self._minimap(state, me, camx, camy)
        self._banners(view, state, me)

    def _point_ground(self, p, spec, camx, camy):
        _, _, x, y, r, _, _ = spec
        sx, sy = x - camx, y - camy
        if not (-r - 50 < sx < W + r + 50 and -r - 50 < sy < H + r + 50):
            return
        col = C.FACTION_COLORS[p["owner"]]
        pygame.draw.circle(self.overlay, (*col, 150), (sx, sy), r, 4)
        if p["cap"] is not None:
            c2 = shade(C.FACTION_COLORS[p["cap"]], 1.4)
            rect = pygame.Rect(sx - r + 10, sy - r + 10, (r - 10) * 2, (r - 10) * 2)
            pygame.draw.arc(self.overlay, (*c2, 230), rect, math.pi / 2 - math.tau * p["prog"], math.pi / 2, 8)

    def _point_flag(self, view, p, spec, camx, camy):
        _, name, x, y, r, _, castle = spec
        sx, sy = x - camx, y - camy + 34
        if not (-120 < sx < W + 120 and -20 < sy < H + 160):
            return
        screen = self.screen
        col = C.FACTION_COLORS[p["owner"]]
        pygame.draw.line(screen, (60, 40, 24), (sx, sy), (sx, sy - 92), 5)
        wave = [math.sin(view.clock * 4 + i) * 4 for i in range(3)]
        pts = [(sx + 2, sy - 92), (sx + 28, sy - 88 + wave[0]), (sx + 54, sy - 84 + wave[1]),
               (sx + 52, sy - 58 + wave[2]), (sx + 28, sy - 56 + wave[0]), (sx + 2, sy - 58)]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, GOLD, pts, 2)
        mark = {C.BLUE: "청", C.RED: "적", C.BANDIT: "도"}[p["owner"]]
        text(screen, mark, (sx + 26, sy - 73), 19, (250, 240, 220), True, "center")
        pygame.draw.circle(screen, GOLD, (sx, sy - 94), 5)
        label = name
        if p["cap"] is not None:
            label += f"  점령 {int(p['prog'] * 100)}%"
        elif castle and not p["open"][1 - p["owner"]]:
            label += "  (관문 잠김)"
        text(screen, label, (sx, sy + 8), 16, (250, 236, 200), True, "midtop")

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
        labels = []
        for y, x, uid, kind, faction, hp, face, swinging, g in items:
            sx, sy = int(x - camx), int(y - camy)
            if not (-60 < sx < W + 60 and -40 < sy < H + 70):
                continue
            walking = view.moving.get(uid, 0) > view.clock
            frame = int(view.clock * 8 + uid) % 2 if walking else 0
            img = art.sprite(kind, faction, face, frame, bool(swinging))
            left = fw if face > 0 else art.SPRITE_W - fw
            if g:
                mine = me and uid == me["id"]
                if mine:
                    pygame.draw.ellipse(screen, GOLD, (sx - 26, sy - 9, 52, 20), 3)
                if g["buff"]:
                    pygame.draw.ellipse(screen, (255, 150, 60), (sx - 32, sy - 13, 64, 27), 2)
                img = pygame.transform.smoothscale_by(img, 1.18)
                screen.blit(img, (sx - left * 1.18, sy - fh * 1.18))
                labels.append((sx, sy, g, mine))
            else:
                screen.blit(img, (sx - left, sy - fh))
                if hp < 100:
                    bar(screen, pygame.Rect(sx - 11, sy - 44, 22, 4), hp / 100,
                        (96, 200, 90) if me and faction == C_faction(me, state) else (226, 80, 60))
        for sx, sy, g, mine in labels:
            col = GOLD if mine else shade(C.FACTION_COLORS[g["f"]], 1.8)
            text(screen, f"Lv.{g['lv']} {g['n']}", (sx, sy - 82), 14, col, True, "midbottom")
            bar(screen, pygame.Rect(sx - 28, sy - 82, 56, 6), g["hp"] / 100,
                (222, 66, 52) if not mine else (104, 206, 92))

    def _effects(self, view, camx, camy):
        o = self.overlay
        for f in view.fx:
            kind, life, total = f[0], f[1], f[2]
            t = 1 - life / total
            if kind == "arrow":
                x1, y1, x2, y2 = f[3:7]
                k = t
                arc = math.sin(k * math.pi) * 34
                ax, ay = x1 + (x2 - x1) * k - camx, y1 - 22 + (y2 - y1) * k - arc - camy
                k2 = max(0.0, k - 0.18)
                bx = x1 + (x2 - x1) * k2 - camx
                by = y1 - 22 + (y2 - y1) * k2 - math.sin(k2 * math.pi) * 34 - camy
                pygame.draw.line(o, (48, 30, 16, 255), (bx, by), (ax, ay), 3)
                pygame.draw.circle(o, (230, 232, 236, 255), (int(ax), int(ay)), 2)
            elif kind == "slash":
                x, y, face = f[3:6]
                sx, sy = x - camx, y - camy - 24
                base = 0 if face > 0 else math.pi
                pts = [(sx + math.cos(base - 1.2 + i * 0.24 * (0.4 + t)) * 62,
                        sy + math.sin(base - 1.2 + i * 0.24 * (0.4 + t)) * 44) for i in range(11)]
                pygame.draw.lines(o, (255, 244, 206, int(230 * (1 - t))), False, pts, 6)
            elif kind == "skill":
                name, x, y = f[3:6]
                sx, sy = int(x - camx), int(y - camy)
                alpha = int(235 * (1 - t))
                if name == "q":
                    r = int(40 + 110 * t)
                    pygame.draw.circle(o, (255, 236, 170, alpha), (sx, sy - 18), r, 10)
                    for i in range(8):
                        a = i * math.tau / 8 + t * 5
                        pygame.draw.line(o, (255, 255, 255, alpha),
                                         (sx + math.cos(a) * r * 0.5, sy - 18 + math.sin(a) * r * 0.5),
                                         (sx + math.cos(a + 0.5) * r, sy - 18 + math.sin(a + 0.5) * r), 4)
                elif name == "e":
                    for k in (1.0, 0.7, 0.4):
                        pygame.draw.circle(o, (255, 130, 50, int(alpha * k)), (sx, sy), int(300 * t * k) + 20, 6)
                else:
                    pygame.draw.circle(o, (150, 220, 255, alpha), (sx, sy), int(20 + 60 * t), 5)
            elif kind == "num":
                x, y, dmg, faction = f[3:7]
                text(self.screen, str(dmg), (x - camx, y - camy - 54 - 34 * t), 18,
                     (255, 210, 90) if faction != 0 else (255, 130, 110), True, "center")
            elif kind == "shout":
                x, y, value = f[3:6]
                text(self.screen, value, (x - camx, y - camy - 108 - 14 * t), 20,
                     (255, 232, 150), True, "center")

    # ------------------------------------------------------------- 화면 정보
    def _hud(self, view, state, me, show_help):
        screen = self.screen
        panel(screen, pygame.Rect(W / 2 - 330, 8, 660, 62))
        for side, x in ((C.BLUE, W / 2 - 316), (C.RED, W / 2 + 116)):
            col = shade(C.FACTION_COLORS[side], 1.7)
            text(screen, f"{C.FACTION_NAMES[side]}  {state['score'][side]}", (x, 14), 17, col, True)
            bar(screen, pygame.Rect(x, 46, 200, 10), state["score"][side] / C.WAR_SCORE_TO_WIN,
                C.FACTION_COLORS[side])
        for i, (p, spec) in enumerate(zip(state["p"], C.POINTS)):
            cx = W / 2 - 80 + i * 40
            size = 13 if spec[6] else 10
            pygame.draw.circle(screen, C.FACTION_COLORS[p["owner"]], (cx, 32), size)
            ring = C.FACTION_COLORS[p["cap"]] if p["cap"] is not None else (200, 170, 110)
            pygame.draw.circle(screen, shade(ring, 1.5), (cx, 32), size, 2)
            text(screen, spec[1][0], (cx, 56), 12, anchor="center")

        text(screen, f"남은 시간 {state['left'] // 60}:{state['left'] % 60:02d}", (W / 2, 84), 14, anchor="center")

        if me:
            panel(screen, pygame.Rect(318, H - 118, 644, 110))
            text(screen, f"Lv.{me['lv']}", (334, H - 110), 22, GOLD, True)
            bar(screen, pygame.Rect(400, H - 103, 250, 14), me["hp"] / me["max_hp"], (196, 54, 44))
            text(screen, f"{me['hp']} / {me['max_hp']}", (525, H - 96), 12, anchor="center")
            bar(screen, pygame.Rect(400, H - 85, 250, 6), me["xp"] / me["next"], (110, 160, 230))
            text(screen, f"군자금 {me['gold']}", (666, H - 108), 17, GOLD, True)
            total = sum(me["army"].values())
            text(screen, f"병력 {total} / {me['cap']}", (800, H - 108), 17, bold=True)
            text(screen, f"참수 {me['kills']}", (916, H - 106), 13)
            x = 334
            for key, kind in zip("ZXC", ("spear", "bow", "cav")):
                screen.blit(art.sprite(kind, self._side(state, me), 1, 0, False), (x - 18, H - 90))
                text(screen, f"{me['army'][kind]}", (x + 44, H - 66), 20, bold=True)
                text(screen, f"[{key}] {C.UNITS[kind]['cost']}금", (x + 4, H - 30), 12, (206, 190, 150))
                x += 86
            text(screen, f"명령: {C.ORDERS[me['order']]}  [1·2·3]", (600, H - 72), 15)
            form = C.FORMATIONS[me["form"]]
            text(screen, f"진형: {form['name']}  [F]", (600, H - 50), 15)
            text(screen, form["desc"], (600, H - 28), 11, (190, 176, 140))
            x = 790
            for key, skill in C.SKILLS.items():
                box = pygame.Rect(x, H - 76, 52, 52)
                cd = me["cd"][key]
                pygame.draw.rect(screen, (96, 46, 34) if cd <= 0 else (50, 40, 36), box, border_radius=8)
                if cd > 0:
                    fill = box.copy()
                    fill.height = int(52 * cd / skill["cd"])
                    pygame.draw.rect(screen, (30, 24, 22), fill, border_radius=8)
                pygame.draw.rect(screen, GOLD if cd <= 0 else (110, 92, 66), box, 2, border_radius=8)
                text(screen, key.upper(), (box.centerx, box.y + 17), 20, bold=True, anchor="center")
                label = skill["name"] if cd <= 0 else f"{cd:.0f}초"
                text(screen, label, (box.centerx, box.y + 39), 11, anchor="center")
                x += 58

        if show_help:
            lines = ["조작법", "WASD / 방향키 : 이동", "스페이스 : 월도 휘두르기", "Q 회전참   E 함성   R 질풍",
                     "1 따르라   2 돌격   3 사수", "F : 진형 바꾸기", "Z 창병  X 궁병  C 기병 모집",
                     "(아군 거점 안에서 5명씩)", "Enter : 채팅   F12 : 화면 저장", "H : 도움말 닫기   Esc : 나가기",
                     "", "승리 조건", "적 본성 함락 (3분 뒤, 거점 2곳 필요)", f"또는 천하 점수 {C.WAR_SCORE_TO_WIN} 선점",
                     f"{C.MATCH_SECONDS // 60}분이 지나면 점수가 높은 쪽"]
            panel(screen, pygame.Rect(10, 80, 280, 24 + len(lines) * 22))
            for i, line in enumerate(lines):
                head = line in ("조작법", "승리 조건")
                text(screen, line, (24, 90 + i * 22), 15 if head else 13, GOLD if head else (232, 224, 204), head)
        else:
            text(screen, "H : 도움말", (14, 12), 14)

    def _side(self, state, me):
        return C_faction(me, state)

    def _log(self, view, chat_line):
        y = H - 138
        if chat_line is not None:
            panel(self.screen, pygame.Rect(10, y - 6, 300, 30))
            tail = chat_line
            while art.font(14).size(tail)[0] > 260:
                tail = tail[1:]
            text(self.screen, f"말: {tail}_", (18, y - 2), 14)
            y -= 34
        for value, color, life in reversed(view.log):
            text(self.screen, value, (14, y), 14, color)
            y -= 21

    def _minimap(self, state, me, camx, camy):
        screen = self.screen
        k = self.mini_scale
        mh = self.mini.get_height()
        x0, y0 = W - 250, H - mh - 10
        panel(screen, pygame.Rect(x0 - 6, y0 - 6, 252, mh + 12))
        screen.blit(self.mini, (x0, y0))
        for u in state["u"]:
            screen.fill(shade(C.FACTION_COLORS[u[2]], 1.4), (x0 + u[3] * k - 1, y0 + u[4] * k - 1, 2, 2))
        for p, spec in zip(state["p"], C.POINTS):
            pos = (x0 + spec[2] * k, y0 + spec[3] * k)
            pygame.draw.rect(screen, C.FACTION_COLORS[p["owner"]], (pos[0] - 7, pos[1] - 7, 14, 14))
            pygame.draw.rect(screen, (250, 230, 180), (pos[0] - 7, pos[1] - 7, 14, 14), 1)
        for g in state["g"]:
            if g["alive"]:
                mine = me and g["id"] == me["id"]
                pos = (x0 + g["x"] * k, y0 + g["y"] * k)
                pygame.draw.circle(screen, GOLD if mine else shade(C.FACTION_COLORS[g["f"]], 1.6), pos,
                                   5 if mine else 4)
                pygame.draw.circle(screen, (20, 12, 8), pos, 5 if mine else 4, 1)
        pygame.draw.rect(screen, (255, 250, 230), (x0 + camx * k, y0 + camy * k, W * k, H * k), 1)

    def _banners(self, view, state, me):
        screen = self.screen
        if state["winner"] is not None:
            shadow = pygame.Surface((W, 200), pygame.SRCALPHA)
            shadow.fill((10, 6, 4, 190))
            screen.blit(shadow, (0, 220))
            won = me and C_faction(me, state) == state["winner"]
            text(screen, "대  승" if won else "패  배", (W / 2, 280), 76,
                 GOLD if won else (170, 170, 180), True, "center")
            text(screen, f"{C.FACTION_NAMES[state['winner']]}이 천하를 차지했습니다", (W / 2, 352), 24,
                 anchor="center")
            text(screen, f"{state['reset']:.0f}초 뒤 다음 전투", (W / 2, 390), 17, anchor="center")
        elif view.banner:
            text(screen, view.banner[0], (W / 2, 130), 36, view.banner[1], True, "center")
        if me and me["dead"] > 0:
            text(screen, "장군이 쓰러졌다", (W / 2, H / 2 - 30), 40, (240, 110, 90), True, "center")
            text(screen, f"{me['dead']:.0f}초 뒤 본성에서 다시 일어섭니다", (W / 2, H / 2 + 16), 20, anchor="center")


def C_faction(me, state):
    return next(g["f"] for g in state["g"] if g["id"] == me["id"])
