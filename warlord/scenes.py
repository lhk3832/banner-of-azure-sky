"""전투 밖의 화면: 이야기, 군주 고르기, 기지, 전쟁 선택, 출진, 결과."""

import math
import os
import random

import pygame

from . import art
from . import config as C
from .pixel import (CREAM, GOLD, H, INK, MUTED, RED, W, button, font, gradient, panel, scaled, shade, text, width, wrap)
from .campaign import Campaign
from .world import josa

ENTER = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
_cache = {}


art.ERA_HOOKS.append(_cache.clear)


def once(key, make):
    if key not in _cache:
        _cache[key] = make()
    return _cache[key]


def big(name, faction, k=2, legs=0, flip=False):
    image = once(("big", name, faction, k, legs), lambda: scaled(art.figure(name, faction, legs), k))
    return pygame.transform.flip(image, True, False) if flip else image


def stand(surface, image, x, ground):
    """(x, ground) 에 발을 딛고 서게 그린다."""
    surface.blit(image, (x - image.get_width() // 2, ground - image.get_height() + 3))


def shadow(surface, x, y, rx):
    image = once(("shadow", rx), lambda: _ellipse(rx * 2, max(3, rx // 2), (20, 14, 20, 90)))
    surface.blit(image, (x - rx, y - image.get_height() // 2))


def _ellipse(w, h, color):
    image = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(image, color, (0, 0, w, h))
    return image


def mountains(surface, base, color, seed, height, step=60):
    rng = random.Random(seed)
    pts = [(0, base)]
    x = -20
    while x < W + step:
        pts += [(x, base - rng.randint(height // 3, height)), (x + step // 2, base - rng.randint(4, height // 3))]
        x += step
    pts.append((W, base))
    pygame.draw.polygon(surface, color, pts)


def flame(surface, x, y, t, size=1.0):
    for i in range(9):
        phase = (t * 2.2 + i * 0.37) % 1.0
        px = x + math.sin(i * 2.4 + t * 5) * (7 - 5 * phase) * size
        py = y - phase * 18 * size
        side = max(1, int((1 - phase) * 4 * size))
        color = (255, 232, 130) if phase < 0.3 else (244, 140, 50) if phase < 0.65 else (172, 56, 40)
        pygame.draw.rect(surface, color, (int(px) - side // 2, int(py), side, side + 1))


def tent(surface, x, y, w, color):
    pts = [(x, y - w * 0.66), (x + w / 2, y), (x - w / 2, y)]
    pygame.draw.polygon(surface, (222, 206, 172), pts)
    pygame.draw.polygon(surface, color, [(x, y - w * 0.66), (x + w * 0.16, y), (x - w * 0.16, y)])
    pygame.draw.polygon(surface, (70, 44, 34), [(x, y - w * 0.36), (x + w * 0.08, y), (x - w * 0.08, y)])
    pygame.draw.polygon(surface, INK, pts, 1)
    pygame.draw.line(surface, INK, (x, y - w * 0.66), (x, y - w * 0.66 - 7))
    pygame.draw.rect(surface, color, (x + 1, y - w * 0.66 - 7, 7, 4))


class Scene:
    YES = pygame.Rect(W // 2 - 86, 200, 78, 28)
    NO = pygame.Rect(W // 2 + 8, 200, 78, 28)

    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.dialog = None                  # (물음, 예를 눌렀을 때 할 일)

    def ask(self, message, yes):
        self.dialog = (message, yes)

    def dialog_event(self, e):
        """예·아니오 창이 떠 있으면 모든 입력을 여기서 받는다. 받았으면 True."""
        if not self.dialog:
            return False
        if self.clicked(e, self.YES) or self.key(e, pygame.K_y):
            yes, self.dialog = self.dialog[1], None
            yes()
        elif self.clicked(e, self.NO) or self.key(e, pygame.K_n, pygame.K_ESCAPE):
            self.dialog = None
        return True

    def dialog_draw(self, surface):
        if not self.dialog:
            return
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((8, 6, 14, 170))
        surface.blit(veil, (0, 0))
        box = pygame.Rect(W // 2 - 170, 118, 340, 124)
        panel(surface, box)
        lines = [part for chunk in self.dialog[0].split("\n") for part in wrap(chunk, box.w - 30)]
        for i, line in enumerate(lines[:4]):
            text(surface, line, (box.centerx, box.y + 16 + i * 18), GOLD if i == 0 else CREAM, anchor="center")
        button(surface, self.YES, "예", self.hover(self.YES), "red")
        button(surface, self.NO, "아니오", self.hover(self.NO), "wood")

    def update(self, dt):
        self.t += dt

    def event(self, e):
        pass

    def draw(self, surface):
        pass

    def leave(self):
        pass

    def clicked(self, e, rect):
        return e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and pygame.Rect(rect).collidepoint(e.pos)

    def key(self, e, *keys):
        return e.type == pygame.KEYDOWN and e.key in keys

    def hover(self, rect):
        return pygame.Rect(rect).collidepoint(self.app.mouse)


# ------------------------------------------------------------------ 이야기
STORY = [
    ("후한 말", "황실은 힘을 잃고, 간신이 조정을 어지럽혔습니다. 백성의 울음이 들판을 덮었습니다."),
    ("황건의 난", "누런 두건의 무리가 일어나 온 천하에 불길이 번졌습니다. 고을마다 연기가 솟았습니다."),
    ("세 개의 깃발", "난세는 영웅을 부릅니다. 세 사람이 저마다의 뜻을 품고 군사를 일으켰습니다."),
]


class Story(Scene):
    SKIP = (W - 92, 10, 82, 20)

    def __init__(self, app):
        super().__init__(app)
        self.page = 0

    def advance(self):
        if self.t * 26 < len(STORY[self.page][1]):
            self.t = 99.0                       # 글을 한 번에 보여 준다
        elif self.page < len(STORY) - 1:
            self.page, self.t = self.page + 1, 0.0
        else:
            self.app.go("lord")

    def event(self, e):
        if self.clicked(e, self.SKIP) or self.key(e, pygame.K_ESCAPE):
            self.app.go("lord")
        elif self.key(e, *ENTER) or (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1):
            self.advance()

    def draw(self, surface):
        (self._court, self._rebels, self._heroes)[self.page](surface)
        box = pygame.Rect(40, H - 92, W - 80, 80)
        panel(surface, box)
        title, body = STORY[self.page]
        panel(surface, (box.x + 12, box.y - 12, width(title) + 24, 22), "red")
        text(surface, title, (box.x + 24, box.y - 7), GOLD)
        shown = body[:int(self.t * 26)]
        for i, line in enumerate(wrap(shown, box.w - 40)):
            text(surface, line, (box.x + 20, box.y + 20 + i * 18), CREAM)
        if len(shown) == len(body) and int(self.app.clock * 2) % 2:
            text(surface, "▼ 클릭", (box.right - 14, box.bottom - 8), GOLD, anchor="bottomright")
        button(surface, self.SKIP, "건너뛰기", self.hover(self.SKIP), "dim" if not self.hover(self.SKIP) else "wood")

    def _court(self, surface):
        gradient(surface, (0, 0, W, H), [(0, (52, 26, 58)), (0.45, (190, 78, 62)), (0.7, (246, 164, 84))])
        pygame.draw.circle(surface, (255, 220, 140), (470, 150 + min(40, self.t * 3)), 36)
        mountains(surface, 250, (94, 50, 72), 3, 90, 90)
        dark = (42, 24, 40)
        pygame.draw.rect(surface, dark, (0, 232, W, H))
        for x, y, half in ((320, 92, 130), (320, 132, 170), (100, 160, 70), (540, 160, 70)):
            art.roof(surface, x, y, half, 30 if half > 100 else 22, (58, 34, 52))
            pygame.draw.rect(surface, dark, (x - half + 26, y + 28 if half > 100 else y + 20, (half - 26) * 2, 110))
        for x in range(206, 440, 28):
            pygame.draw.rect(surface, (238, 170, 80), (x, 180, 8, 22))
        for i in range(12):
            x = (i * 57 + self.t * 9) % (W + 30) - 15
            pygame.draw.line(surface, dark, (x, 60 + i % 4 * 13), (x + 4, 58 + i % 4 * 13))
            pygame.draw.line(surface, dark, (x + 4, 58 + i % 4 * 13), (x + 8, 60 + i % 4 * 13))

    def _rebels(self, surface):
        gradient(surface, (0, 0, W, H), [(0, (18, 16, 36)), (0.6, (96, 40, 46)), (0.8, (150, 70, 40))])
        for i in range(40):
            surface.set_at(((i * 97) % W, (i * 53) % 110), (210, 210, 230))
        mountains(surface, 218, (44, 28, 44), 9, 70, 70)
        for i, (x, y) in enumerate(((80, 200), (170, 214), (500, 204), (574, 222))):
            pygame.draw.rect(surface, (34, 22, 32), (x - 24, y - 20, 48, 30))
            art.roof(surface, x, y - 34, 32, 14, (48, 30, 40))
            flame(surface, x - 6, y - 26, self.app.clock + i, 1.8)
            flame(surface, x + 12, y - 16, self.app.clock * 1.2 + i, 1.2)
        pygame.draw.rect(surface, (50, 34, 36), (0, 228, W, H))
        step = int(self.app.clock * 5) % 2
        for row, (ground, k, count) in enumerate(((236, 1, 16), (262, 2, 9))):
            for i in range(count):
                x = (i * (W + 80) / count + self.t * (14 + row * 10) + row * 30) % (W + 80) - 40
                stand(surface, big(None, C.YELLOW, k, 1 + (step + i) % 2), int(x), ground + (i % 3) * 3)
                if i % 3 == 0:
                    flame(surface, int(x) - 9 * k, ground - 27 * k, self.app.clock + i, 0.6 * k)

    def _heroes(self, surface):
        gradient(surface, (0, 0, W, H), [(0, (78, 112, 172)), (0.55, (246, 196, 132)), (0.75, (255, 232, 170))])
        pygame.draw.circle(surface, (255, 246, 206), (320, 190), 58)
        mountains(surface, 224, (128, 112, 140), 5, 100, 80)
        mountains(surface, 248, (86, 108, 92), 8, 56, 50)
        pygame.draw.rect(surface, (116, 138, 82), (0, 244, W, H))
        for faction, x in zip(C.FACTIONS, (150, 320, 490)):
            flag = once(("flag3", faction, int(self.app.clock * 4) % 2),
                        lambda: scaled(art.flag(faction, int(self.app.clock * 4) % 2, 40), 3))
            surface.blit(flag, (x + 14, 134))
            shadow(surface, x, 254, 30)
            stand(surface, big(C.LORD_NAMES[faction], faction, 3), x, 256)


# ------------------------------------------------------------------ 군주 고르기
class LordSelect(Scene):
    CARDS = [pygame.Rect(48 + i * 188, 64, 168, 252) for i in range(3)]

    def __init__(self, app):
        super().__init__(app)
        self.pick = app.campaign.faction or C.SHU

    def choose(self, faction):
        self.app.campaign.faction = faction
        self.app.campaign.save()
        self.app.go("base")

    def event(self, e):
        for faction, card in enumerate(self.CARDS):
            if self.clicked(e, card):
                self.choose(faction)
        if e.type == pygame.MOUSEMOTION:
            self.pick = next((f for f, card in enumerate(self.CARDS) if card.collidepoint(e.pos)), self.pick)
        if self.key(e, pygame.K_LEFT):
            self.pick = (self.pick - 1) % 3
        elif self.key(e, pygame.K_RIGHT):
            self.pick = (self.pick + 1) % 3
        elif self.key(e, *ENTER):
            self.choose(self.pick)

    def draw(self, surface):
        gradient(surface, (0, 0, W, H), [(0, (36, 24, 40)), (1, (92, 52, 46))])
        text(surface, "당신은 어느 깃발 아래 서겠습니까?", (W // 2, 30), GOLD, 2, anchor="center")
        for faction, card in enumerate(self.CARDS):
            chosen = faction == self.pick
            r = card.move(0, -4 if chosen else 0)
            panel(surface, r, "wood")
            pygame.draw.rect(surface, shade(C.FACTION_COLORS[faction], 0.75 if chosen else 0.42), r.inflate(-12, -12))
            if chosen:
                pygame.draw.rect(surface, GOLD, r.inflate(2, 2), 2)
            flag = scaled(art.flag(faction, int(self.app.clock * 4) % 2 if chosen else 0, 40), 2)
            surface.blit(flag, (r.right - 52, r.y + 20))
            shadow(surface, r.centerx - 6, r.y + 150, 34)
            legs = 0
            stand(surface, big(C.LORD_NAMES[faction], faction, 4, legs), r.centerx - 8, r.y + 152)
            text(surface, C.LORD_NAMES[faction], (r.centerx, r.y + 174), CREAM, 2, anchor="center")
            text(surface, f"{C.FACTION_HANJA[faction]}  {C.FACTION_NAMES[faction]}", (r.centerx, r.y + 198), GOLD,
                 anchor="center")
            for i, line in enumerate(wrap(C.FACTION_MOTTOS[faction], r.w - 24)):
                text(surface, line, (r.centerx, r.y + 220 + i * 14), CREAM, anchor="center")
        text(surface, "깃발을 클릭하십시오  (← → 와 Enter)", (W // 2, H - 18), MUTED, anchor="center")


# ------------------------------------------------------------------ 기지
GENERAL_LINES = {
    "관우": "형님, 명만 내리십시오.", "장비": "싸움이오? 내가 먼저 가겠소!", "조운": "이 한 몸, 주공의 창이 되겠습니다.",
    "마초": "서량의 기병은 준비되었습니다.", "황충": "늙었다 마시오. 활은 아직 팽팽하오.",
    "하후돈": "선봉은 내게 맡기시오.", "장료": "적이 많을수록 공이 크지요.", "허저": "주공 곁은 내가 지키오.",
    "서황": "진을 단단히 갖추었습니다.", "하후연": "빠르게 치고 빠지겠습니다.", "주유": "바람의 때를 읽어야 합니다.",
    "감녕": "방울 소리가 들리면 내가 온 것이오!", "태사자": "약속은 반드시 지킵니다.",
    "여몽": "괄목상대하게 해 드리지요.", "황개": "이 몸을 던져서라도 이기겠소.",
    "위연": "샛길로 치면 단숨입니다.", "관평": "아버님 곁에서 배우겠습니다.", "주창": "장군의 청룡도는 제가 듭니다.",
    "조인": "성을 지키는 일이라면 맡기시오.", "악진": "몸은 작아도 선봉은 내 차지요.", "우금": "군령은 엄해야 합니다.",
    "정보": "삼대를 모신 늙은 창이 여기 있소.", "한당": "활과 배라면 자신 있소.", "능통": "이번엔 지지 않겠습니다.",
    "이전": "붓을 든 손이지만 칼도 쓸 줄 압니다.", "전위": "내 쌍극이 주공을 지킬 것이오.", "미방": "군량과 수레는 제가 맡겠습니다.",
    "진무": "말석이나마 주공을 모시게 되어 영광입니다.",
}


COURTESY = {"유비": "현덕", "조조": "맹덕", "손권": "중모"}
ALLY_LINES = {
    "공손찬": "{자}, 우리 기병이 든든히 받쳐 주겠소. 함께 칩시다.", "황보숭": "{자}의 의병이 큰 힘이 되겠소. 호흡을 맞춥시다.",
    "주준": "{자}, 서로 등을 맡기고 싸웁시다.", "노식": "{자}, 이번 싸움에서 공을 세워 보게.",
    "동탁": "{자}, 같은 편이니 나를 믿으시오.", "여포": "{자}, 앞은 내가 맡겠소.",
    "하후돈": "{자}, 선봉은 이 하후돈에게 맡기시오.", "하후연": "{자}, 내 말이 가장 빠르니 먼저 달려가겠소.",
    "허저": "{자}, 등 뒤는 이 허저가 지키겠소.", "조인": "{자}, 성을 막는 일이라면 믿고 맡기시오.",
    "악진": "{자}, 선봉에 서겠소. 몸은 작아도 칼은 무겁소.", "우금": "{자}, 군령대로 움직이면 이길 것이오.",
    "이전": "{자}, 글로 배운 병법을 이번엔 칼로 보이겠소.", "전위": "{자}, 이 쌍극을 보면 적이 먼저 물러설 것이오.",
    "장료": "{자}, 적이 많을수록 공이 큰 법이오.", "서황": "{자}, 진을 단단히 짰으니 걱정 마시오.",
    "조조": "{자}, 이 맹덕이 힘을 보태겠소.", "유비": "{자}, 이 현덕이 함께하겠소.",
}


def ally_line(name, mine):
    """다른 나라 동맹군 장수의 말. 장수마다 다르게 한다."""
    if name in ALLY_LINES:
        return ALLY_LINES[name].format(자=mine)
    if name in GENERAL_LINES:
        return f"{mine}, {GENERAL_LINES[name]}"
    return f"{mine}, 함께 싸웁시다. 서로 등을 맡깁시다."


class Base(Scene):
    GO = pygame.Rect(236, H - 38, 168, 30)
    STORY = pygame.Rect(8, H - 34, 96, 24)
    SLOTS = pygame.Rect(W - 104, H - 34, 96, 24)
    MEMORY = pygame.Rect(W - 210, H - 34, 96, 24)
    SPOTS = [(40, 262), (108, 262), (176, 262), (464, 262), (532, 262), (600, 262), (74, 310), (566, 310)]
    THRONE = (320, 191)                     # 군주가 앉는 성문 앞
    DEPUTY_SPOT = (338, 296)

    def __init__(self, app):
        super().__init__(app)
        self.faction = app.campaign.faction
        self.speech = None                  # (말한 사람, 말, x, y, 남은 시간)
        upcoming = app.campaign.next_war()
        self.year = C.base_year(self.faction, upcoming)
        art.set_era(self.year)
        # 다음 전쟁에서 같이 싸울 동맹군(예: 황건적 토벌의 황보숭)도 함께 서 있다
        mine = C.cast(upcoming, self.faction)[0] if upcoming else {}
        friends = [(n, f) for f, names in mine.items() if f != self.faction for n in names][:4]
        staff = C.staff_at(self.faction, self.year)[:8 - len(friends)]
        self.staff = staff + [n for n, _ in friends]
        self.owner = {n: self.faction for n in staff} | dict(friends)
        self.advisor = C.advisor_at(self.faction, self.year)
        if upcoming is None:
            greeting = "천하가 모두 주공의 것입니다! 지난 싸움은 회상에서 다시 할 수 있습니다."
        elif not app.campaign.record["cleared"]:
            greeting = "주공, 황건의 난이 번지고 있습니다. 작전 회의를 열어 첫 싸움에 나서십시오."
        else:
            war = C.WARS[upcoming]
            greeting = f"때는 {war['year']}년, {war['name']}의 막이 올랐습니다."
        self.greeting = greeting

    def people(self):
        """(이름, 발 x, 발 y). 클릭해서 말을 걸 수 있는 사람들."""
        return [(name, *spot) for name, spot in zip(self.staff, self.SPOTS)] + [
            (self.advisor, 372, 262), (C.DEPUTIES[0][0], *self.DEPUTY_SPOT), (C.LORD_NAMES[self.faction], *self.THRONE)]

    def restart_story(self):
        self.app.campaign.restart()
        self.app.go("story")

    def event(self, e):
        if self.dialog_event(e):
            return
        if self.clicked(e, self.GO) or self.key(e, *ENTER):
            self.app.go("wars")
        elif self.clicked(e, self.MEMORY):
            self.app.go("memory")
        elif self.clicked(e, self.STORY):
            self.ask("이야기를 다시 시작할까요?\n이 저장칸의 진행이 모두 처음으로 돌아가고\n책사의 가르침도 다시 시작됩니다.",
                     self.restart_story)
        elif self.clicked(e, self.SLOTS):
            self.app.go("slots")
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for name, x, y in self.people():
                if pygame.Rect(x - 20, y - 66, 40, 70).collidepoint(e.pos):
                    line = GENERAL_LINES.get(name) or "주공의 명을 기다리고 있습니다."
                    if self.owner.get(name, self.faction) != self.faction:        # 다른 나라의 동맹군 장수는 신하가 아니다
                        mine = COURTESY.get(C.LORD_NAMES[self.faction], C.LORD_NAMES[self.faction])
                        line = ally_line(name, mine)
                    if name == self.advisor:
                        line = self.greeting
                    elif name == C.LORD_NAMES[self.faction]:
                        line = C.FACTION_MOTTOS[self.faction] + "."
                    self.speech = (name, line, x, y - 70, 3.5)

    def update(self, dt):
        super().update(dt)
        if self.speech:
            name, line, x, y, left = self.speech
            self.speech = (name, line, x, y, left - dt) if left > dt else None

    def _backdrop(self):
        image = pygame.Surface((W, H))
        gradient(image, (0, 0, W, H), [(0, (104, 156, 214)), (0.45, (206, 222, 228))])
        for x, y in ((90, 34), (300, 56), (520, 28)):
            for dx, dy, r in ((0, 0, 12), (14, -5, 15), (30, 0, 11)):
                pygame.draw.circle(image, (242, 244, 240), (x + dx, y + dy), r)
        mountains(image, 150, (130, 148, 176), 11, 90, 90)
        mountains(image, 166, (102, 136, 118), 12, 52, 56)
        pygame.draw.rect(image, (176, 146, 104), (0, 164, W, H - 164))
        rng = random.Random(4)
        for _ in range(900):
            x, y = rng.randrange(W), rng.randrange(196, H)
            pygame.draw.line(image, rng.choice([(158, 128, 90), (190, 162, 118), (128, 140, 76)]), (x, y), (x + 2, y))
        art.wall(image, (0, 140, W, 52))
        tile = shade(C.FACTION_COLORS[self.faction], 0.74)
        pygame.draw.rect(image, INK, (268, 118, 104, 74))
        pygame.draw.rect(image, (178, 62, 46), (270, 120, 100, 34))
        for x in range(280, 362, 18):
            pygame.draw.rect(image, (74, 34, 30), (x, 130, 9, 20))
        art.roof(image, 320, 96, 74, 28, tile)
        art.roof(image, 320, 76, 44, 18, tile)
        pygame.draw.rect(image, (178, 62, 46), (298, 90, 44, 8))
        pygame.draw.rect(image, (52, 30, 28), (298, 160, 44, 32))
        pygame.draw.ellipse(image, (52, 30, 28), (298, 148, 44, 24))
        for x in (30, 610):
            pygame.draw.rect(image, (178, 62, 46), (x - 24, 96, 48, 46))
            art.roof(image, x, 72, 36, 24, tile)
        for x, w in ((58, 76), (582, 76), (140, 52), (500, 52)):
            tent(image, x, 222, w, C.FACTION_COLORS[self.faction])
        return image

    def draw(self, surface):
        faction, clock = self.faction, self.app.clock
        surface.blit(once(("base", faction), self._backdrop), (0, 0))
        step = int(clock * 4) % 2
        for x in (232, 408, 200, 440):
            surface.blit(once(("flag2", faction, step), lambda: scaled(art.flag(faction, step, 34), 2)),
                         (x - 8, 138 if x in (232, 408) else 152))
        drill = int(clock * 1.6) % 2                                  # 훈련하는 병사
        for row in range(2):
            for i in range(5):
                for x0 in (196, 372):
                    kind = "spear" if x0 < 300 else "bow"
                    image = art.soldier(faction, kind, (drill + row) % 2, 1 if x0 < 300 else -1)
                    surface.blit(image, (x0 + i * 15 + row * 6, 196 + row * 17 - (drill if i % 2 else 0)))
        record = self.app.campaign.records[faction]
        for name, x, y in sorted(self.people(), key=lambda p: p[2]):
            if name == C.LORD_NAMES[faction]:                         # 군주는 성문 앞 의자에 앉아 있다
                pygame.draw.rect(surface, (96, 40, 34), (x - 17, y - 36, 34, 40))              # 의자 등받이
                pygame.draw.rect(surface, GOLD, (x - 17, y - 36, 34, 3))
                stand(surface, big(name, faction, 2, 0, False), x, y - 6)
                pygame.draw.rect(surface, (120, 52, 40), (x - 19, y - 8, 38, 12))              # 앉은 자리 (다리를 가린다)
                pygame.draw.rect(surface, GOLD, (x - 19, y - 8, 38, 2))
                text(surface, name, (x, y + 9), GOLD, anchor="center")
                continue
            shadow(surface, x, y, 17)
            bob = int((clock * 1.5 + x * 0.07) % 2)
            stand(surface, big(name, self.owner.get(name, faction), 2, 0, x > 340), x, y - bob)
            text(surface, name, (x, y + 9), CREAM, anchor="center")
        pygame.draw.ellipse(surface, (96, 74, 56), (246, 300, 44, 12))
        flame(surface, 268, 304, clock, 1.3)

        panel(surface, (8, 8, 236, 42))
        surface.blit(art.portrait(C.LORD_NAMES[faction], faction), (16, 16))
        text(surface, f"{C.LORD_NAMES[faction]}의 진영", (50, 14), GOLD)
        text(surface, f"평정한 전장 {len(record['cleared'])}/{len(C.wars_for(faction))} · 벤 적장 {len(record['slain'])}",
             (50, 30), CREAM)
        if self.app.message:
            text(surface, self.app.message, (W // 2, 62), (255, 196, 170), anchor="center")
        if self.speech:
            name, line, x, y, _ = self.speech
        else:
            name, line, x, y = self.advisor, self.greeting, 372, 192
        self._bubble(surface, name, line, x, y, side=name == self.advisor)
        button(surface, self.GO, "작전 회의 (출전)", self.hover(self.GO))
        button(surface, self.STORY, "이야기 다시", self.hover(self.STORY), "wood")
        button(surface, self.MEMORY, "회 상", self.hover(self.MEMORY), "wood")
        button(surface, self.SLOTS, "저장칸", self.hover(self.SLOTS), "wood")
        self.dialog_draw(surface)

    def _bubble(self, surface, name, line, x, y, side=False):
        lines = wrap(f"{name}: {line}", 190)
        w = max(width(part) for part in lines) + 16
        box = pygame.Rect(0, 0, w, 14 * len(lines) + 12)
        box.midbottom = (max(w // 2 + 4, min(W - w // 2 - 4, x)), y)
        if side:                                   # 책사의 말풍선은 오른쪽으로 비켜 앉은 군주를 가리지 않는다
            box.left = x - 14
        panel(surface, box, "paper")
        pygame.draw.polygon(surface, (226, 204, 160), [(x - 4, box.bottom - 2), (x + 4, box.bottom - 2), (x, box.bottom + 5)])
        for i, part in enumerate(lines):
            text(surface, part, (box.x + 8, box.y + 7 + i * 14), INK, outline=None)


# ------------------------------------------------------------------ 전쟁 선택
class WarSelect(Scene):
    PANEL = pygame.Rect(430, 8, 202, 344)
    GO = pygame.Rect(442, 312, 112, 30)
    BACK = pygame.Rect(560, 312, 62, 30)

    TITLE, ACTION, REPLAY = "나갈 전쟁을 고르십시오", "출 진 !", False

    def __init__(self, app):
        super().__init__(app)
        self.faction = app.campaign.faction
        self._choose(app.campaign)

    def _choose(self, campaign):
        upcoming = campaign.next_war()
        self.wars = [upcoming] if upcoming else []              # 지금 나갈 전쟁 (지난 전쟁은 회상에서)
        self.done = campaign.cleared_wars()
        self.locked = [w for w in C.wars_for(self.faction)
                       if w not in self.wars and w not in self.done
                       and (campaign.story_done() or not C.WARS[w].get("extra"))]
        self.pick = upcoming

    def marker(self, war_id):
        x, y = C.WARS[war_id]["spot"]
        return pygame.Rect(x - 16, y - 18, 32, 36)

    def event(self, e):
        for war_id in self.wars:
            if self.clicked(e, self.marker(war_id)):
                self.pick = war_id
        index = self.wars.index(self.pick) if self.wars else 0
        if self.wars and (self.clicked(e, self.GO) or self.key(e, *ENTER)):
            self.app.go("depart", (self.pick, self.REPLAY))
        elif self.clicked(e, self.BACK) or self.key(e, pygame.K_ESCAPE):
            self.app.go("base")
        elif self.wars and self.key(e, pygame.K_RIGHT, pygame.K_DOWN):
            self.pick = self.wars[(index + 1) % len(self.wars)]
        elif self.wars and self.key(e, pygame.K_LEFT, pygame.K_UP):
            self.pick = self.wars[(index - 1) % len(self.wars)]

    def _map(self):
        image = pygame.Surface((W, H))
        image.fill((198, 176, 128))
        rng = random.Random(21)
        for _ in range(2600):
            x, y = rng.randrange(W), rng.randrange(H)
            pygame.draw.rect(image, rng.choice([(188, 166, 118), (208, 188, 140), (168, 164, 100)]), (x, y, 3, 2))
        coast = [(384, 0), (404, 40), (388, 84), (420, 130), (402, 176), (430, 226), (402, 290), (370, 360), (W, 360),
                 (W, 0)]
        pygame.draw.polygon(image, (92, 140, 152), coast)
        pygame.draw.lines(image, (60, 96, 112), False, coast[:-2], 3)
        for _ in range(160):
            x, y = rng.randrange(430, W), rng.randrange(H)
            pygame.draw.line(image, (132, 176, 184), (x, y), (x + 5, y))
        for river, name, at in (([(8, 92), (70, 106), (132, 78), (170, 120), (240, 112), (300, 122), (392, 74)], "황하", (96, 80)),
                                ([(30, 262), (108, 236), (176, 250), (226, 236), (300, 244), (352, 212), (424, 224)], "장강", (96, 252))):
            pygame.draw.lines(image, (70, 110, 130), False, river, 7)
            pygame.draw.lines(image, (108, 160, 176), False, river, 3)
        for cx, cy, n in ((60, 170, 22), (148, 172, 12), (40, 40, 10), (120, 320, 9), (300, 310, 7), (336, 40, 5)):
            for i in range(n):
                image.blit(art.mountain(i % 3), (cx + rng.randint(-40, 30), cy + rng.randint(-26, 20)))
        for _ in range(90):
            x, y = rng.randrange(10, 370), rng.randrange(20, 340)
            if all(math.dist((x, y), C.WARS[w]["spot"]) > 34 for w in C.WARS):
                image.blit(art.tree(rng.randrange(6)), (x, y))
        for faction, pos in ((C.WEI, (98, 66)), (C.SHU, (34, 188)), (C.WU, (232, 322))):
            seal = pygame.Rect(0, 0, 34, 34)
            seal.center = pos
            panel(image, seal, "paper")
            pygame.draw.rect(image, C.FACTION_COLORS[faction], seal.inflate(-6, -6))
            text(image, C.FACTION_HANJA[faction], seal.center, CREAM, 2, anchor="center")
        for name, at in (("황하", (96, 80)), ("장강", (96, 252))):
            text(image, name, at, CREAM, outline=(52, 80, 100))
        pygame.draw.rect(image, (110, 74, 48), image.get_rect(), 4)
        return image

    def draw(self, surface):
        surface.blit(once("warmap", self._map), (0, 0))
        record = self.app.campaign.record
        if not self.REPLAY:                                          # 지나온 전쟁은 표시만
            for war_id in self.done:
                x, y = C.WARS[war_id]["spot"]
                surface.blit(art.flag(self.faction, 0, 24), (x - 4, y - 18))
                panel(surface, (x - 16, y - 6, 18, 18), "red")
                text(surface, "승", (x - 7, y + 3), GOLD, anchor="center")
        for war_id in self.locked:                                   # 아직 오지 않은 시대
            x, y = C.WARS[war_id]["spot"]
            label = f"{C.WARS[war_id]['year']}년 ?"
            box = pygame.Rect(0, 0, width(label) + 10, 17)
            box.midtop = (x, y + 11)
            panel(surface, box, "dim")
            text(surface, label, box.center, MUTED, anchor="center", outline=None)
            pygame.draw.rect(surface, INK, (x - 6, y - 8, 12, 14), 2)          # 자물쇠
            pygame.draw.rect(surface, INK, (x - 8, y - 1, 16, 12))
            pygame.draw.rect(surface, (150, 138, 120), (x - 6, y + 1, 12, 8))
            pygame.draw.rect(surface, INK, (x - 1, y + 3, 2, 4))
        for war_id in self.wars:
            war = C.WARS[war_id]
            x, y = war["spot"]
            chosen = war_id == self.pick
            lift = int(abs(math.sin(self.app.clock * 4)) * 4) if chosen else 0
            shadow(surface, x, y + 8, 11)
            surface.blit(art.flag(C.foe_of(war_id, self.faction), int(self.app.clock * 4) % 2 if chosen else 0, 24),
                         (x - 4, y - 18 - lift))
            if war_id in record["cleared"] and not self.REPLAY:
                panel(surface, (x - 16, y - 6, 18, 18), "red")
                text(surface, "승", (x - 7, y + 3), GOLD, anchor="center")
            label = pygame.Rect(0, 0, width(war["name"]) + 10, 17)
            label.midtop = (x, y + 11)
            panel(surface, label, "red" if chosen else "wood")
            text(surface, war["name"], label.center, GOLD if chosen else CREAM, anchor="center", outline=None)
        title = self.TITLE
        panel(surface, (8, 8, width(title) + 20, 24))
        text(surface, title, (18, 14), CREAM)
        if self.pick:
            self._info(surface, record)
        else:
            panel(surface, self.PANEL)
            message = ("아직 이긴 전쟁이 없습니다. 첫 싸움을 마치면 여기에서 다시 싸울 수 있습니다." if self.REPLAY else
                       "모든 전장을 평정했습니다. 지난 싸움은 회상에서 다시 할 수 있습니다.")
            for i, line in enumerate(wrap(message, self.PANEL.w - 24)):
                text(surface, line, (self.PANEL.x + 12, self.PANEL.y + 40 + i * 16), CREAM)
            button(surface, self.BACK, "기지로", self.hover(self.BACK), "wood")

    def _info(self, surface, record):
        war = C.WARS[self.pick]
        art.set_era(war["year"])
        foe = C.foe_of(self.pick, self.faction)
        box = self.PANEL
        panel(surface, box)
        x = box.x + 12
        text(surface, war["name"], (box.centerx, box.y + 18), GOLD, 2, anchor="center")
        kind = "외전 · " if war.get("extra") else ""
        text(surface, f"{kind}서기 {war['year']}년 · 상대 {C.FACTION_NAMES[foe]}", (box.centerx, box.y + 40), CREAM,
             anchor="center")
        stars = max(1, C.level_of(self.pick, self.faction))
        text(surface, "난이도 " + "★" * stars + "☆" * (3 - stars), (box.centerx, box.y + 56),
             (255, 180, 90), anchor="center")
        for i, line in enumerate(wrap(war["story"], box.w - 24)[:4]):
            text(surface, line, (x, box.y + 70 + i * 13), CREAM)
        text(surface, "적장", (x, box.y + 121), MUTED)
        slain = [] if self.REPLAY else record["slain"]
        mine, theirs = C.cast(self.pick, self.faction)
        for i, name in enumerate([n for n in theirs[foe] if n not in slain][:8]):      # 이미 벤 적장은 나오지 않는다
            col, row = i % 4, i // 4
            px, py = x + col * 46, box.y + 138 + row * 38
            surface.blit(art.portrait(name, foe), (px + 6, py))
            text(surface, name, (px + 19, py + 31), CREAM, anchor="center")
        text(surface, "아군 · 같이 싸우는 군" if len(mine) > 1 else "아군", (x, box.y + 217), MUTED)
        friends = [(n, self.faction) for n in C.lord_names(self.pick, self.faction)]
        friends += [(n, f) for f, names in mine.items() if f != self.faction for n in names]
        for i, (name, owner) in enumerate(friends[:12]):
            surface.blit(art.portrait(name, owner), (x + (i % 6) * 29, box.y + 231 + i // 6 * 28))
        text(surface, f"본진 {josa(war['hq'][foe], '을', '를')} 차지하면 승리", (box.centerx, box.y + 295), GOLD, anchor="center")
        button(surface, self.GO, self.ACTION, self.hover(self.GO))
        button(surface, self.BACK, "기지로", self.hover(self.BACK), "wood")


class Memory(WarSelect):
    """회상: 이겨 본 전쟁을 그때 그대로 다시 싸운다. 원정 기록은 바뀌지 않는다."""

    TITLE, ACTION, REPLAY = "회상 — 다시 싸울 전장", "회상하기", True

    def _choose(self, campaign):
        self.wars = campaign.cleared_wars()
        self.done, self.locked = [], []
        self.pick = self.wars[-1] if self.wars else None


# ------------------------------------------------------------------ 출진
class Depart(Scene):
    SECONDS = 6.0

    def __init__(self, app, war_id, replay=False):
        super().__init__(app)
        self.war_id, self.replay = war_id, replay
        self.faction = app.campaign.faction
        self.done = False

    def event(self, e):
        if self.key(e, *ENTER, pygame.K_ESCAPE) or (e.type == pygame.MOUSEBUTTONDOWN and self.t > 0.3):
            self.t = max(self.t, self.SECONDS)

    def update(self, dt):
        super().update(dt)
        if self.t >= self.SECONDS and not self.done:
            self.done = True
            self.app.start_battle(self.war_id, self.replay)

    def draw(self, surface):
        faction, t = self.faction, min(self.t, self.SECONDS)
        war = C.WARS[self.war_id]
        art.set_era(war["year"])
        gradient(surface, (0, 0, W, H), [(0, (84, 118, 176)), (0.5, (250, 190, 128)), (0.7, (255, 226, 160))])
        mountains_at = int(t * 8)
        far = once("far", lambda: self._hills((132, 118, 148), 5, 110))
        near = once("near", lambda: self._hills((92, 112, 96), 8, 60))
        for image, speed, y in ((far, 1, 96), (near, 3, 160)):
            offset = -(mountains_at * speed) % W
            surface.blit(image, (offset - W, y))
            surface.blit(image, (offset, y))
        pygame.draw.rect(surface, (122, 140, 82), (0, 232, W, H - 232))
        pygame.draw.rect(surface, (186, 154, 108), (0, 250, W, 44))
        for i in range(40):
            x = (i * 53 - int(t * 60)) % W
            pygame.draw.line(surface, (162, 130, 92), (x, 254 + (i * 7) % 36), (x + 6, 254 + (i * 7) % 36))
        self._gate(surface, 40 - int(max(0, t - 1.2) * 46))
        march = max(0.0, t - 0.5) * 104
        frame = int(self.app.clock * 6) % 2
        column = [C.LORD_NAMES[faction]] + C.lord_names(self.war_id, faction)
        for i, name in enumerate(column):
            x = 40 + march - i * 62
            if x > 36 and x < W + 60:
                image = once(("march", name, faction, frame), lambda: scaled(art.rider(name, faction, frame), 2))
                shadow(surface, int(x), 284, 30)
                stand(surface, image, int(x), 286 - frame)
                text(surface, name, (x, 205), CREAM, anchor="center")
            for k in range(2):                                       # 뒤따르는 병사
                sx = x - 30 - k * 18
                if 40 < sx < W + 20:
                    foot = once(("foot", faction, (frame + k) % 2),
                                lambda: scaled(art.soldier(faction, "spear", (frame + k) % 2), 2))
                    stand(surface, foot, int(sx), 308 - k * 3)
            if i % 2 == 0 and 40 < x - 42 < W:
                surface.blit(once(("flag2", faction, frame), lambda: scaled(art.flag(faction, frame, 34), 2)),
                             (int(x) - 56, 226))
        for i in range(24):                                          # 흙먼지
            x = (march - 20 - i * 17) % (W + 40)
            if x < march and t > 0.8:
                pygame.draw.circle(surface, (208, 184, 140), (int(x), 290 + (i * 11) % 14), 1 + i % 3)
        panel(surface, (W // 2 - 130, 16, 260, 30))
        text(surface, f"{war['name']}  ·  {war['hq'][faction]}에서", (W // 2, 31), GOLD, anchor="center")
        if t > 1.0:
            shake = (random.randint(-2, 2), random.randint(-2, 2)) if 1.0 < t < 1.6 else (0, 0)
            text(surface, "출 진 !", (W // 2 + shake[0], 90 + shake[1]), (255, 214, 90), 5, anchor="center")
        text(surface, "클릭하면 바로 전장으로", (W - 10, H - 14), CREAM, anchor="bottomright")

    def _hills(self, color, seed, height):
        image = pygame.Surface((W, height + 20), pygame.SRCALPHA)
        rng = random.Random(seed)
        pts = [(0, height + 20), (0, height // 2)]
        for x in range(40, W, 40):
            pts.append((x, rng.randint(4, height - 10)))
        pts += [(W, height // 2), (W, height + 20)]
        pygame.draw.polygon(image, color, pts)
        return image

    def _gate(self, surface, x):
        tile = shade(C.FACTION_COLORS[self.faction], 0.74)
        art.wall(surface, (x - 80, 176, 84, 76))
        pygame.draw.rect(surface, INK, (x - 6, 180, 52, 72))
        pygame.draw.rect(surface, (58, 34, 30), (x - 4, 204, 48, 48))
        pygame.draw.ellipse(surface, (58, 34, 30), (x - 4, 190, 48, 30))
        pygame.draw.rect(surface, (178, 62, 46), (x - 40, 140, 84, 38))
        for wx in range(x - 32, x + 34, 16):
            pygame.draw.rect(surface, (74, 34, 30), (wx, 150, 8, 22))
        art.roof(surface, x + 2, 116, 66, 26, tile)


# ------------------------------------------------------------------ 결과
class Result(Scene):
    BACK = pygame.Rect(232, H - 40, 176, 30)

    def __init__(self, app, result):
        super().__init__(app)
        self.result = result            # war, won, slain(벤 적장), fallen(쓰러진 아군), reason, replay
        self.faction = app.campaign.faction

    def event(self, e):
        if self.clicked(e, self.BACK) or (self.t > 0.8 and self.key(e, *ENTER)):
            self.app.go("memory" if self.result.get("replay") else "base")

    def draw(self, surface):
        r, faction, clock = self.result, self.faction, self.app.clock
        war = C.WARS[r["war"]]
        art.set_era(war["year"])
        won = r["won"]
        if won:
            gradient(surface, (0, 0, W, H), [(0, (116, 62, 70)), (0.5, (246, 160, 84)), (0.8, (255, 224, 140))])
            for i in range(70):
                x = (i * 83 + math.sin(clock + i) * 12) % W
                y = (i * 47 + clock * (26 + i % 20)) % H
                pygame.draw.rect(surface, [(255, 224, 90), (240, 96, 72), (250, 246, 220)][i % 3], (x, y, 2, 3))
        else:
            gradient(surface, (0, 0, W, H), [(0, (34, 36, 52)), (1, (92, 92, 104))])
            for i in range(110):
                x = (i * 71 - clock * 60) % W
                y = (i * 41 + clock * 220) % H
                pygame.draw.line(surface, (140, 156, 186), (x, y), (x - 2, y + 6))
        pygame.draw.rect(surface, (116, 100, 74) if won else (72, 68, 66), (0, 288, W, H - 288))
        replay = r.get("replay")
        title = "패  배"
        if won:
            title = "승  리"
            if not replay and self.app.campaign.unified():
                title = "천하통일"
            elif not replay and r["war"] == C.FINAL_WAR:
                title = "대  승"
        text(surface, title, (W // 2, 36), (255, 228, 100) if won else (196, 200, 216), 4, anchor="center")
        head = f"회상 · {war['name']}" if replay else war["name"]
        text(surface, f"{head} — {r['reason']}", (W // 2, 66), CREAM, anchor="center")
        if won and not replay and r["war"] == C.FINAL_WAR and not self.app.campaign.unified():
            text(surface, "본편을 마쳤습니다. 외전이 지도에 나타납니다!", (W // 2, 80), GOLD, anchor="center")
        names = [C.LORD_NAMES[faction]] + [n for n in C.lord_names(r["war"], faction) if n not in r["fallen"]]
        for i, name in enumerate(names):
            x = W // 2 + int((i - (len(names) - 1) / 2) * 62)
            jump = int(abs(math.sin(clock * 5 + i)) * 7) if won else 0
            shadow(surface, x, 290, 18)
            stand(surface, big(name, faction, 2), x, 290 - jump)
        foe = C.foe_of(r["war"], faction)
        for row, (label, people, owner, cross) in enumerate((("벤 적장", r["slain"], foe, True),
                                                             ("다친 아군 (곧 복귀)", r["fallen"], faction, False))):
            x = 90 + row * 290
            panel(surface, (x - 10, 90, 180, 116))
            text(surface, label, (x + 80, 102), GOLD, anchor="center")
            if not people:
                text(surface, "없음", (x + 80, 132), MUTED, anchor="center")
            for i, name in enumerate(people[:8]):
                px, py = x + 2 + (i % 4) * 41, 114 + (i // 4) * 44
                surface.blit(art.portrait(name, owner), (px, py))
                if cross:
                    pygame.draw.line(surface, RED, (px + 1, py + 1), (px + 24, py + 24), 2)
                text(surface, name[:3], (px + 13, py + 34), CREAM, anchor="center")
        button(surface, self.BACK, "기지로 돌아가기", self.hover(self.BACK))


# ------------------------------------------------------------------ 처음 화면
class Title(Scene):
    WHITE = 0.9                                   # 흰 화면이 머무는 시간
    START = pygame.Rect(W // 2 - 74, 252, 148, 36)

    def __init__(self, app, quick=False):
        super().__init__(app)
        if quick:
            self.t = self.WHITE + 1.0             # 돌아왔을 때는 흰 화면을 건너뛴다

    def go(self):
        if self.t > self.WHITE + 0.6:
            self.app.go("slots")

    def event(self, e):
        if self.clicked(e, self.START) or self.key(e, *ENTER):
            self.go()

    # (하늘 위, 하늘 아래, 어둡기). 싸움이 벌어지는 때와 날씨
    SKIES = {"day": ((30, 74, 156), (214, 232, 244), 1.0), "dusk": ((64, 36, 96), (250, 170, 96), 0.82),
             "night": ((8, 12, 36), (70, 56, 84), 0.42)}
    TIMES = {"yellow": "dusk", "xuzhou": "dusk", "guandu": "dusk", "changban": "dusk", "chibi": "night",
             "bowang": "night", "xinye": "night", "wancheng": "night", "yiling": "dusk"}
    # theme -> (땅, 먼 산, 가까운 산, 산 높이)
    LANDS = {"plain": ((78, 120, 78), (96, 128, 176), (64, 104, 110), 80),
             "mountain": ((96, 110, 84), (126, 132, 150), (88, 96, 104), 130),
             "river": ((82, 124, 80), (104, 132, 176), (66, 106, 108), 70),
             "lake": ((82, 124, 80), (104, 136, 180), (66, 108, 112), 60),
             "autumn": ((150, 124, 72), (160, 124, 112), (134, 98, 70), 80),
             "forest": ((60, 102, 66), (82, 114, 124), (44, 86, 72), 90),
             "steppe": ((156, 142, 90), (166, 152, 150), (142, 122, 92), 50)}

    @staticmethod
    def _logo():
        """제목 글씨: 큰 글자를 또렷하게 그리고, 위는 밝고 아래는 짙은 금빛, 짙은 윤곽과 그림자를 둔다."""
        words, scale, gap = "창천의 깃발", 6, 8
        def glyph(ch):
            raw = font().render(ch, False, (255, 255, 255))
            mask = pygame.mask.from_surface(raw)                                    # 바탕은 투명, 글자 점만
            flat = mask.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
            return pygame.transform.scale(flat, (flat.get_width() * scale, flat.get_height() * scale))

        glyphs = [glyph(ch) for ch in words if ch != " "]
        height = glyphs[0].get_height()
        total = sum(g.get_width() for g in glyphs) + gap * (len(glyphs) - 1) + 22
        pad, space = 8, 26
        image = pygame.Surface((total + pad * 2, height + pad * 2), pygame.SRCALPHA)
        x = pad
        masks = []
        for ch in words:
            if ch == " ":
                x += space
                continue
            g = glyphs.pop(0)
            masks.append((g, x))
            x += g.get_width() + gap
        for g, gx in masks:                                          # 그림자와 윤곽
            dark = g.copy()
            dark.fill((40, 20, 18, 255), special_flags=pygame.BLEND_RGBA_MULT)
            shadow = g.copy()
            shadow.fill((0, 0, 0, 120), special_flags=pygame.BLEND_RGBA_MULT)
            image.blit(shadow, (gx + 4, pad + 6))
            for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-3, -3), (3, -3), (-3, 3), (3, 3)):
                image.blit(dark, (gx + dx, pad + dy))
        for g, gx in masks:                                          # 위에서 아래로 금빛이 짙어진다
            fill = pygame.Surface(g.get_size(), pygame.SRCALPHA)
            for row in range(g.get_height()):
                k = row / max(1, g.get_height() - 1)
                color = (int(255 - 25 * k), int(240 - 62 * k), int(176 - 96 * k), 255)
                pygame.draw.line(fill, color, (0, row), (g.get_width(), row))
            fill.blit(g, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            image.blit(fill, (gx, pad))
        return image

    def _war(self):
        """지금 할 전쟁: 가장 최근에 한 저장칸의 다음 전쟁. 처음이면 첫 전쟁."""
        paths = [self.app.slot_path(i) for i in (1, 2, 3)]
        paths = [p for p in paths if os.path.exists(p)]
        for path in sorted(paths, key=os.path.getmtime, reverse=True):
            save = Campaign.peek(path)
            if save:
                return save.next_war() or C.FINAL_WAR
        return C.wars_for(C.SHU)[0]

    def _art(self, war_id):
        war = C.WARS[war_id]
        top, bottom, dim = self.SKIES[self.TIMES.get(war_id, "day")]
        ground, far, near, height = self.LANDS[war["theme"]]
        ground, far, near = shade(ground, dim), shade(far, dim), shade(near, dim)
        image = pygame.Surface((W, H))
        gradient(image, (0, 0, W, H), [(0, top), (0.55, shade(bottom, 0.85)), (0.8, bottom)])
        rng = random.Random(21)
        if dim < 0.5:                                                  # 밤: 별과 달
            for _ in range(70):
                image.set_at((rng.randrange(W), rng.randrange(0, 150)), (230, 230, 250))
            pygame.draw.circle(image, (236, 236, 214), (520, 60), 18)
            pygame.draw.circle(image, top, (528, 56), 16)
        else:
            for _ in range(7):
                x, y = rng.randrange(W), rng.randrange(20, 150)
                cloud = (236, 244, 250) if dim >= 1 else shade((250, 200, 170), 1.0)
                for dx, dy, r in ((0, 0, 12), (16, -6, 16), (34, 0, 12)):
                    pygame.draw.circle(image, cloud, (x + dx, y + dy), r)
        if war_id == "yellow":                                         # 황건의 난: 연기 피어오르는 노을
            for x in (90, 250, 430, 560):
                for k in range(6):
                    pygame.draw.circle(image, (80, 52, 60), (x + k * 3, 250 - k * 24), 10 + k * 2)
        if war_id == "chibi":                                          # 적벽: 강 위의 붉은 불빛
            pygame.draw.ellipse(image, (150, 60, 44), (150, 238, 340, 40))
        mountains(image, 250, far, 4, height + 20, 90)
        mountains(image, 276, near, 7, max(40, height - 30), 60)
        pygame.draw.rect(image, ground, (0, 276, W, H))
        for _ in range(260):
            x, y = rng.randrange(W), rng.randrange(278, H)
            pygame.draw.line(image, shade(ground, rng.choice((0.8, 1.15))), (x, y), (x + 2, y))
        theme = war["theme"]
        if theme in ("river", "lake"):                                 # 강과 호수
            water = shade((70, 130, 196), dim)
            if theme == "river":
                pts = [(0, 300), (160, 292), (320, 306), (480, 294), (W, 302), (W, 326), (480, 320), (320, 330), (160, 316), (0, 324)]
            else:
                pts = [(40, 296), (200, 290), (460, 290), (600, 298), (620, 340), (20, 344)]
            pygame.draw.polygon(image, water, pts)
            for i in range(14):
                x = (i * 47) % (W - 60) + 20
                pygame.draw.line(image, shade(water, 1.35), (x, 300 + i % 4 * 8), (x + 14, 300 + i % 4 * 8))
        elif theme in ("forest", "autumn", "plain", "mountain"):
            count = {"forest": 26, "autumn": 16, "plain": 7, "mountain": 5}[theme]
            for i in range(count):
                x = rng.randrange(-10, W + 10)
                y = rng.randrange(284, H - 4)
                if 220 < x < 420:                                  # 단추 자리는 비워 둔다
                    continue
                tree = art.autumn_tree(rng.randrange(6)) if theme == "autumn" else art.tree(rng.randrange(6))
                tree = scaled(tree, 3)
                if dim < 1:
                    tree = tree.copy()
                    tree.fill(tuple(int(255 * dim) for _ in range(3)) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
                image.blit(tree, (x - tree.get_width() // 2, y - tree.get_height()))
        return image

    def draw(self, surface):
        if self.t < self.WHITE:
            surface.fill((255, 255, 255))
            return
        self.war = getattr(self, "war", None) or self._war()
        surface.blit(once(("title_art", self.war), lambda: self._art(self.war)), (0, 0))
        logo = once("title_logo", Title._logo)
        surface.blit(logo, logo.get_rect(center=(W // 2, 104)))
        war = C.WARS[self.war]
        text(surface, f"서기 {war['year']}년  {war['name']}", (W // 2, H - 17), (196, 210, 226), 2, anchor="center",
             outline=None)
        fade = (self.t - self.WHITE) / 0.7
        if fade < 1:                                         # 흰 화면에서 서서히 나타난다
            veil = pygame.Surface((W, H))
            veil.fill((255, 255, 255))
            veil.set_alpha(int(255 * (1 - max(0.0, fade))))
            surface.blit(veil, (0, 0))
        elif self.t > self.WHITE + 0.6:
            button(surface, self.START, "시작하기", self.hover(self.START), scale=2)


# ------------------------------------------------------------------ 저장칸
class Slots(Scene):
    CARDS = [pygame.Rect(34 + i * 192, 62, 180, 232) for i in range(3)]
    DELETES = [pygame.Rect(c.x + 10, c.bottom - 34, 70, 24) for c in CARDS]
    BACK = pygame.Rect(W // 2 - 50, H - 40, 100, 28)

    def __init__(self, app):
        super().__init__(app)
        self.refresh()

    def refresh(self):
        self.saves = [Campaign.peek(self.app.slot_path(i + 1)) for i in range(3)]

    def open(self, index):
        self.app.open_slot(index + 1)
        self.app.go("base" if self.saves[index] else "story")

    def wipe(self, index):
        self.saves[index].delete()
        self.refresh()

    def event(self, e):
        if self.dialog_event(e):
            return
        if self.clicked(e, self.BACK) or self.key(e, pygame.K_ESCAPE):
            self.app.go("title", "back")
            return
        for i, card in enumerate(self.CARDS):
            if self.saves[i] and self.clicked(e, self.DELETES[i]):
                self.ask(f"저장칸 {i + 1}의 기록을 지울까요?\n지운 기록은 되돌릴 수 없습니다.", lambda i=i: self.wipe(i))
                return
            if self.clicked(e, card):
                self.open(i)
                return

    def draw(self, surface):
        gradient(surface, (0, 0, W, H), [(0, (36, 24, 40)), (1, (92, 52, 46))])
        text(surface, "저장칸을 고르십시오", (W // 2, 30), GOLD, 2, anchor="center")
        for i, card in enumerate(self.CARDS):
            save = self.saves[i]
            lit = self.hover(card) and not self.dialog
            r = card.move(0, -4 if lit else 0)
            panel(surface, r, "wood")
            color = C.FACTION_COLORS[save.faction] if save else (70, 56, 52)
            pygame.draw.rect(surface, shade(color, 0.7 if lit else 0.45), r.inflate(-12, -12))
            if lit:
                pygame.draw.rect(surface, GOLD, r.inflate(2, 2), 2)
            text(surface, f"저장칸 {i + 1}", (r.centerx, r.y + 18), GOLD, anchor="center")
            if not save:
                text(surface, "빈 칸", (r.centerx, r.y + 96), CREAM, 2, anchor="center")
                text(surface, "눌러서 새로 시작", (r.centerx, r.y + 128), MUTED, anchor="center")
                continue
            faction, record = save.faction, save.record
            lord = C.LORD_NAMES[faction]
            surface.blit(scaled(art.portrait(lord, faction), 3), (r.centerx - 39, r.y + 34))
            text(surface, lord, (r.centerx, r.y + 124), CREAM, 2, anchor="center")
            text(surface, f"{C.FACTION_HANJA[faction]}  {C.FACTION_NAMES[faction]}", (r.centerx, r.y + 146), GOLD,
                 anchor="center")
            text(surface, f"평정한 전장 {len(record['cleared'])}/{len(C.wars_for(faction))}", (r.centerx, r.y + 168),
                 CREAM, anchor="center")
            text(surface, f"벤 적장 {len(record['slain'])}", (r.centerx, r.y + 184), CREAM, anchor="center")
            rect = self.DELETES[i].move(0, -4 if lit else 0)
            button(surface, rect, "삭제", self.hover(rect) and not self.dialog, "dim")
            text(surface, "이어하기", (r.right - 14, rect.centery), GOLD, anchor="midright")
        button(surface, self.BACK, "처음 화면", self.hover(self.BACK), "wood")
        self.dialog_draw(surface)
