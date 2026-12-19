"""계략·필살기 장면: 도트 그림 네 컷(등장 - 외침 - 발동 - 적중)을 영상처럼 잇는다.

화면에는 그림만 그린다. 어떤 효과인지(kind)와 누가 썼는지만 받아서 그린다.
"""

import math
import random

import pygame

from . import art
from . import config as C
from .pixel import CREAM, GOLD, H, MUTED, W, panel, shade, text, width, wrap

IN, PANEL, OUT = C.CINE_IN, C.CINE_PANEL, C.CINE_OUT
PIC = pygame.Rect(96, 30, 448, 212)
GROUND = 168                                    # 그림 안에서 땅의 높이

STYLE = {"fire": "fire", "supply": "fire", "flood": "flood", "roar": "shock", "stun": "shock", "fog": "mist",
         "weaken": "mist", "slow": "mist", "rage": "buff", "inspire": "buff", "guard": "buff", "heal": "heal"}
SKY = {"fire": ((22, 14, 40), (168, 70, 44)), "flood": ((24, 34, 66), (96, 128, 150)),
       "shock": ((34, 22, 58), (150, 96, 120)), "mist": ((40, 44, 54), (130, 140, 132)),
       "buff": ((50, 24, 36), (214, 130, 64)), "heal": ((30, 48, 60), (156, 200, 170))}
LAUNCH = {"fire": "불화살이 하늘을 가르며 날아간다.", "flood": "둑이 터지고 물이 쏟아진다.",
          "shock": "천지를 뒤흔드는 소리가 퍼져 나간다.", "mist": "짙은 기운이 적진으로 번져 간다.",
          "buff": "온몸에서 기운이 솟구친다.", "heal": "부드러운 빛이 아군에게 퍼진다."}
LABEL = ("등장", "외침", "발동", "적중")

_back, _scaled = {}, {}


def ease(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def style_of(kind):
    return STYLE.get(kind, "fire")


SHOUTS = {
    "장비": "이야아아앗!!", "관우": "으라아앗!!", "조운": "나는 상산 조자룡!", "마초": "마맹기가 간다!", "여포": "내가 여포다!",
    "허저": "으오오오!!", "황충": "활을 받아라!", "주유": "불화살을 쏴라!", "육손": "불을 놓아라!", "감녕": "백기 야습이다!",
    "장료": "장문원이 간다!", "손책": "나를 따르라!", "손견": "돌격하라!", "방덕": "이 일격에 건다!", "장로": "귀졸들아, 나오너라!",
    "화웅": "누가 나를 막겠느냐!", "안량": "조조의 목을 내놔라!", "문추": "형의 원수다!", "장각": "푸른 하늘은 죽었다!",
    "장보": "화염부여, 타올라라!", "장량": "일어나라, 황건이여!", "관해": "태평천국이여!!", "장만성": "두려워 마라!!",
    "파재": "안개여, 일어나라!", "제갈량": "바람이여, 불어라!", "조조": "때가 왔다!", "방통": "배를 묶으시오!",
    "황개": "항복하겠소이다!", "가후": "저들을 갈라놓으시오!", "법정": "북을 울려라!", "장임": "쏴라!",
}
AURA = {"fire": (255, 140, 60), "shock": (255, 210, 110), "mist": (190, 200, 190), "flood": (110, 170, 230),
        "buff": (255, 90, 60), "heal": (140, 255, 170)}
SHOUT_BY_STYLE = {"fire": "쏴라!!", "flood": "둑을 터라!", "shock": "이야아앗!!", "mist": "흐아아아…", "buff": "돌격하라!!",
                  "heal": "일어나라!"}


def shout_of(c):
    return SHOUTS.get(c["who"]) or SHOUT_BY_STYLE[style_of(c["kind"])]


def captions(c):
    story = list(c["story"] or [c.get("text", "")])
    while len(story) < 3:
        story.append(story[-1])
    return [story[0], story[1], LAUNCH[style_of(c["kind"])], story[2]]


def big(image, k, flip=False):
    key = (id(image), k, flip)
    if key not in _scaled:
        out = pygame.transform.scale(image, (image.get_width() * k, image.get_height() * k))
        _scaled[key] = (pygame.transform.flip(out, True, False) if flip else out, image)   # image 를 붙들어 id 가 재사용되지 않게
    return _scaled[key][0]


def hero_image(c, step=0):
    return art.figure(c["who"] or None, c["faction"], step)


def background(style, faction):
    key = (style, faction)
    if key not in _back:
        top, bottom = SKY[style]
        img = pygame.Surface(PIC.size)
        for y in range(GROUND):
            t = y / GROUND
            pygame.draw.line(img, tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)), (0, y), (PIC.w, y))
        rnd = random.Random(7)
        far = shade(bottom, 0.55)
        for i in range(7):                                         # 먼 산
            x, h = i * 80 - 20 + rnd.randint(-10, 10), rnd.randint(30, 66)
            pygame.draw.polygon(img, far, [(x, GROUND), (x + 50, GROUND - h), (x + 110, GROUND)])
        pygame.draw.rect(img, shade(far, 0.8), (0, GROUND - 6, PIC.w, 8))
        grass = (74, 112, 66) if style != "fire" else (58, 70, 52)
        pygame.draw.rect(img, grass, (0, GROUND, PIC.w, PIC.h - GROUND))
        for _ in range(160):
            x, y = rnd.randrange(PIC.w), rnd.randrange(GROUND + 2, PIC.h)
            img.set_at((x, y), shade(grass, rnd.choice((0.8, 1.2))))
        pygame.draw.line(img, shade(grass, 0.7), (0, GROUND), (PIC.w, GROUND))
        _back[key] = img
    return _back[key].copy()


def glow(pic, pos, radius, color, alpha):
    layer = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for r in range(radius, 0, -max(1, radius // 7)):
        pygame.draw.circle(layer, color + (int(alpha * (1 - r / radius) ** 1.4 + 6),), (radius, radius), r)
    pic.blit(layer, (pos[0] - radius, pos[1] - radius))


def flame(pic, x, y, size, t, seed=0):
    """흔들리는 불꽃 하나."""
    sway = math.sin(t * 14 + seed) * size * 0.18
    for scale, color in ((1.0, (214, 52, 28)), (0.72, (255, 146, 40)), (0.42, (255, 226, 120))):
        s = size * scale
        pygame.draw.polygon(pic, color, [(x - s * 0.5, y), (x - s * 0.3 + sway, y - s * 0.7), (x + sway * 1.4, y - s * 1.35),
                                         (x + s * 0.3 + sway, y - s * 0.7), (x + s * 0.5, y)])


MIX = ("spear", "cav", "bow")                                      # 창병·기병·궁병이 섞여 서 있다


def soldiers(pic, faction, kind, spots, face, t, tint=None, offset=0):
    """작은 병사 무리. spots: [(x, y, 기울기)]. kind 가 "mixed" 면 창병·기병·궁병을 섞는다."""
    for i, (x, y, tilt) in enumerate(spots):
        img = big(art.soldier(faction, MIX[(i + offset) % 3] if kind == "mixed" else kind, int(t * 6 + i) % 2, face), 4)
        if tilt:
            img = pygame.transform.rotate(img, tilt)
        pic.blit(img, (x - img.get_width() // 2, y - img.get_height()))
        if tint:
            layer = pygame.Surface(img.get_size(), pygame.SRCALPHA)
            layer.fill(tint)
            mask = pygame.mask.from_surface(img).to_surface(setcolor=tint, unsetcolor=(0, 0, 0, 0))
            pic.blit(mask, (x - img.get_width() // 2, y - img.get_height()))


def ranks(x0, face, count=6):
    """두 줄로 선 병사의 자리."""
    return [(x0 + (i % 3) * 44 * (-face) + (i // 3) * 22 * face, GROUND + 12 + (i // 3) * 20 - (i % 3) * 3) for i in range(count)]


# ---------------------------------------------------------------- 컷 1: 등장
def scene_appear(pic, c, p, t, style):
    x = -50 + 190 * ease(p / 0.7)
    flag = art.flag(c["faction"], int(t * 4) % 2, 26)
    pic.blit(big(flag, 4), (60, GROUND - 106))
    for i in range(5):                                             # 뒤따르는 병사
        sx = x - 54 - i * 26
        soldiers_x = [(sx, GROUND + 12 + (i % 2) * 8, 0)]
        soldiers(pic, c["faction"], "mixed", soldiers_x, 1, t + i * 0.3, offset=i)
    hero = big(hero_image(c, int(t * 5) % 2 if p < 0.7 else 0), 4)
    pic.blit(hero, (x - hero.get_width() // 2, GROUND + 14 - hero.get_height()))
    if p < 0.75:                                                   # 먼지
        for i in range(6):
            q = (t * 2 + i * 0.37) % 1
            pygame.draw.circle(pic, (190, 176, 140), (int(x - 40 - i * 10 - q * 20), int(GROUND + 10 - q * 12)), 2 + int(q * 4), 1)
    if p > 0.45 and c["who"]:
        a = ease((p - 0.45) / 0.3)
        text(pic, c["who"], (24, 16), tuple(int(v * a) for v in GOLD), 3)


# ---------------------------------------------------------------- 컷 2: 외침
def scene_shout(pic, c, p, t, style):
    cx, cy = 140, 108
    rnd = random.Random(int(t * 24))
    pulse = 1 + 0.04 * math.sin(t * 20)
    veil = pygame.Surface(PIC.size, pygame.SRCALPHA)                # 배경은 차분하게 어둡히고 장수 둘레에 불을 피운다
    veil.fill((10, 6, 16, 90))
    pic.blit(veil, (0, 0))
    aura = AURA[style]
    glow(pic, (cx, cy + 30), 120, aura, 120)
    for i in range(14):                                            # 불씨가 천천히 오른다
        q = (t * 0.5 + i * 0.071) % 1
        x = cx + math.sin(i * 2.7 + t) * 70
        pygame.draw.rect(pic, (255, 214, 120) if i % 2 else aura, (int(x), int(cy + 70 - q * 160), 2, 3))
    if style != "heal":
        for k, dx0 in enumerate((-64, -34, 34, 64)):
            flame(pic, cx + dx0, cy + 74 + (k % 2) * 4, 22 + 6 * math.sin(t * 8 + k), t, k)
    shake = 3 * min(1.0, p * 3)
    dx, dy = rnd.randint(-2, 2) * shake / 3, rnd.randint(-2, 2) * shake / 3
    if c["who"]:
        bust = art.figure(c["who"], c["faction"], 0, False)         # 테두리와 바탕 없이 얼굴과 어깨만
        bust = bust.subsurface(pygame.Rect(art.OX - 2, art.OY - 4, 24, 24)).copy()
        size = int(130 * pulse)
        face = pygame.transform.scale(bust, (size, size))
    else:
        face = big(art.flag(c["faction"], int(t * 4) % 2, 26), 5)
    pic.blit(face, (cx - face.get_width() // 2 + dx, cy - face.get_height() // 2 + dy))
    a = ease(p / 0.25)                                             # 말풍선
    bubble = pygame.Rect(236, 40, 196, 110)
    pygame.draw.polygon(pic, (250, 244, 228), [(236, 96), (214, 112), (240, 118)])
    pygame.draw.rect(pic, (250, 244, 228), bubble, border_radius=10)
    pygame.draw.rect(pic, (30, 20, 24), bubble, 3, border_radius=10)
    word = shout_of(c)
    scale = next((k for k in (3, 2) if len(wrap(word, 140, k)) <= (1 if k == 3 else 2)), 1)
    lines = wrap(word, 140, scale)[:3]
    for i, line in enumerate(lines):
        text(pic, line, (bubble.centerx, bubble.centery - (len(lines) - 1) * (6 * scale + 2) + i * (12 * scale + 4)), (150, 30, 26), scale,
             anchor="center")
    if a < 1:
        veil = pygame.Surface(PIC.size, pygame.SRCALPHA)
        veil.fill((0, 0, 0, int(120 * (1 - a))))
        pic.blit(veil, (0, 0))


# ---------------------------------------------------------------- 컷 3: 발동
def hero_side(pic, c, t, x=84, glow_on=None):
    hero = big(hero_image(c, 0), 4)
    if glow_on:
        glow(pic, (x, GROUND - 50), 80, glow_on, 160)
    pic.blit(hero, (x - hero.get_width() // 2, GROUND + 10 - hero.get_height()))


def scene_launch(pic, c, p, t, style):
    rnd = random.Random(11)
    if style == "fire":
        hero_side(pic, c, t)
        glow(pic, (160, 90), 50, (255, 150, 60), 90 * ease(p * 2))
        for i in range(16):
            q = max(0.0, min(1.0, (p - i * 0.035) / 0.55))
            if q <= 0:
                continue
            sx, sy = 130, 96
            ex, ey = 300 + rnd.randint(0, 120), GROUND - 10 + rnd.randint(-6, 14)
            x, y = sx + (ex - sx) * q, sy + (ey - sy) * q - math.sin(q * math.pi) * 90
            bx, by = sx + (ex - sx) * (q - 0.05), sy + (ey - sy) * (q - 0.05) - math.sin(max(0, q - 0.05) * math.pi) * 90
            pygame.draw.line(pic, (140, 100, 60), (bx, by), (x, y), 2)
            pygame.draw.circle(pic, (255, 220, 110), (int(x), int(y)), 3)
            for k in range(4):                                     # 불꽃 꼬리
                tq = max(0.0, q - 0.03 * k)
                tx, ty = sx + (ex - sx) * tq, sy + (ey - sy) * tq - math.sin(tq * math.pi) * 90
                pygame.draw.circle(pic, (255, 120 + k * 20, 40), (int(tx - k * 3), int(ty + k)), 3 - k // 2)
    elif style == "shock":
        hero_side(pic, c, t, 96)
        for k in range(4):
            q = (p * 1.4 - k * 0.18)
            if 0 < q < 1:
                r = int(q * 380)
                color = (255, 250, 220) if k % 2 == 0 else (255, 200, 90)
                pygame.draw.circle(pic, color, (110, 120), r, max(2, 8 - int(q * 7)))
        if p > 0.2:
            text(pic, "!!!", (110, 40), (255, 240, 180), 4, anchor="center")
    elif style == "mist":
        hero_side(pic, c, t, 70)
        for i in range(26):
            q = (p * 1.2 + i * 0.043) % 1.2
            x, y = 90 + q * 400, 60 + (i * 37) % 120 + math.sin(t * 2 + i) * 8
            layer = pygame.Surface((90, 40), pygame.SRCALPHA)
            tone = (200, 120, 120) if C.FACTION_COLORS[c["faction"]][0] > 150 else (170, 176, 190)
            pygame.draw.ellipse(layer, tone + (110,), (0, 0, 90, 40))
            pic.blit(layer, (x - 45, y - 20))
    elif style == "flood":
        hero_side(pic, c, t, 60)
        front = -40 + p * 560
        for layer_i in range(3):
            y0 = GROUND - 14 - layer_i * 12
            pts = [(0, PIC.h)] + [(x, y0 + math.sin(x * 0.05 + t * 6 + layer_i) * 5) for x in range(0, int(min(front, PIC.w)) + 1, 8)] + [(min(front, PIC.w), PIC.h)]
            if len(pts) > 2:
                pygame.draw.polygon(pic, [(60, 110, 170), (80, 140, 196), (130, 180, 220)][layer_i], pts)
        for i in range(14):
            fx = (front - i * 18) % max(1, PIC.w)
            pygame.draw.circle(pic, (230, 240, 250), (int(fx), int(GROUND - 22 + math.sin(t * 7 + i) * 4)), 2)
    elif style == "buff":
        aura = (255, 90, 60) if c["kind"] != "guard" else (110, 190, 255)
        hero_side(pic, c, t, 150, aura)
        for i in range(30):
            q = (t * 1.4 + i * 0.17) % 1
            x = 150 + math.sin(i * 2.3) * 40
            pygame.draw.line(pic, aura if i % 2 else (255, 230, 160), (x, GROUND - q * 150), (x, GROUND - q * 150 - 10), 2)
        r = int(20 + p * 70)
        pygame.draw.circle(pic, (255, 236, 190), (150, GROUND - 40), r, 3)
    else:                                                          # heal
        hero_side(pic, c, t, 70, (140, 255, 170))
        for i in range(34):
            q = (t * 0.9 + i * 0.113) % 1
            x, y = 100 + (i * 41) % 320, GROUND + 8 - q * 130
            pygame.draw.line(pic, (190, 255, 210), (x - 4, y), (x + 4, y), 2)
            pygame.draw.line(pic, (190, 255, 210), (x, y - 4), (x, y + 4), 2)
        pygame.draw.circle(pic, (210, 255, 226), (70, GROUND - 40), int(20 + p * 160), 2)


# ---------------------------------------------------------------- 컷 4: 적중
def cavalry(pic, faction, x, y, face, q, t, i):
    """말 탄 병사 한 명. q 가 0 이면 달려오고, 오르면 말이 솟구치고 기병이 내동댕이쳐진다."""
    if q <= 0:
        img = big(art.soldier(faction, "cav", int(t * 6 + i) % 2, face), 4)
        pic.blit(img, (x - img.get_width() // 2, y - img.get_height()))
        return
    away = -face                                                   # 맞은 쪽에서 멀어지는 방향
    rear = ease(min(1.0, q * 2.2))
    run = ease((q - 0.4) / 0.6) * 70
    horse = big(art.horse((124, 80, 48), faction, int(t * 8) % 2), 4, face < 0)
    horse = pygame.transform.rotate(horse, 38 * rear * (1 if face > 0 else -1))
    pic.blit(horse, (x + away * run - horse.get_width() // 2, y - horse.get_height() + 6 - 8 * rear))
    fall = max(0.0, min(1.0, (q - 0.05) / 0.7))                   # 기병은 포물선을 그리며 떨어진다
    rx = x + away * 56 * fall
    ry = y - 52 + 52 * fall - 4 * 60 * fall * (1 - fall)
    body = big(art.soldier(faction, "spear", 0, face), 4)
    angle = 0 if fall >= 1 else 640 * fall * away
    lying = pygame.transform.rotate(body, 90 * away) if fall >= 1 else pygame.transform.rotate(body, angle)
    pic.blit(lying, lying.get_rect(center=(int(rx), int(ry + (6 if fall >= 1 else 0)))))
    if fall >= 1:                                                 # 쓰러진 자리에 먼지
        for k in range(3):
            pygame.draw.circle(pic, (190, 176, 140), (int(rx - 10 + k * 10), int(ry + 14 - (t * 8 + k) % 6)), 3, 1)


def foot_troops(pic, target, p, t, x0=330):
    """기병 곁에 선 창병과 궁병. 충격이 닿으면 쓰러진다."""
    for i, kind in enumerate(("spear", "bow", "spear")):
        fall = max(0.0, min(1.0, (p - 0.3 - i * 0.08) / 0.4))
        x, y = x0 + i * 34 + fall * 26, GROUND + 8 + i * 10
        soldiers(pic, target, kind, [(x, y, min(85, fall * 90))], -1, t)


def cav_spots(x0=250, face=-1):
    return [(x0 + (i % 2) * 72 + (i // 2) * 36, GROUND + 18 + (i // 2) * 22) for i in range(4)]


def scene_hit(pic, c, p, t, style):
    target, own, kind = c["target"], c["faction"], c["kind"]
    foe_face = -1
    if style == "heal":
        spots = [(x, y + int(10 * (1 - ease(p / 0.6))), 0) for x, y in ranks(120, 1)]
        soldiers(pic, own, "mixed", spots, 1, t)
        glow(pic, (190, GROUND - 20), 140, (140, 255, 170), 90)
        for i in range(30):
            q = (t * 0.8 + i * 0.13) % 1
            text(pic, "+", (110 + (i * 53) % 250, GROUND - q * 120), (180, 255, 200), 2, anchor="center")
        return
    if style == "buff" and kind == "guard":                        # 포위를 뚫는다: 에워싼 적이 사방으로 밀려난다
        hero = big(hero_image(c, 0), 4)
        glow(pic, (224, GROUND - 40), 110, (110, 190, 255), 110)
        ring = [(110, 0), (150, 1), (320, 0), (360, 1), (190, 2), (290, 2)]
        for i, (x, row) in enumerate(ring):
            push = ease((p - 0.15 - i * 0.04) / 0.6)
            dx = (-1 if x < 224 else 1) * push * 70
            soldiers(pic, target, "mixed", [(x + dx, GROUND + 14 + row * 9 - int(push * 6), -85 * push * (1 if x < 224 else -1))],
                     1 if x < 224 else -1, t, offset=i)
        pic.blit(hero, (224 - hero.get_width() // 2, GROUND + 14 - hero.get_height()))
        for k in range(10):                                        # 휘둘러 갈라낸 창끝의 궤적
            ang = -2.6 + k * 0.5 + p * 1.5
            pygame.draw.line(pic, (230, 244, 255), (224 + math.cos(ang) * 40, GROUND - 40 + math.sin(ang) * 30),
                             (224 + math.cos(ang) * 92, GROUND - 40 + math.sin(ang) * 66), 2)
    elif style == "buff":                                          # 돌격: 아군이 몰아치자 적 기병이 말에서 떨어진다
        go = ease(p) * 130
        soldiers(pic, own, "mixed", [(x + go, y, 0) for x, y in ranks(30, 1)], 1, t * 1.4)
        glow(pic, (110 + go, GROUND - 20), 100, (255, 80, 50), 90)
        for i in range(8):
            y = 50 + i * 14
            pygame.draw.line(pic, (255, 220, 190), (10 + (t * 400 + i * 70) % 150, y), (50 + (t * 400 + i * 70) % 150, y), 2)
        foot_troops(pic, target, p - 0.1, t, 345)
        for i, (x, y) in sorted(enumerate(cav_spots(235)), key=lambda it: it[1][1]):
            cavalry(pic, target, x, y, foe_face, (p - 0.35 - i * 0.05) / 0.55, t, i)
    elif style == "fire":                                          # 불길에 놀란 말이 날뛰고 기병이 떨어진다
        spots = cav_spots(195)
        foot_troops(pic, target, p, t, 330)
        for i, (x, y) in sorted(enumerate(spots), key=lambda it: it[1][1]):
            cavalry(pic, target, x, y, foe_face, (p - 0.2 - i * 0.07) / 0.6, t, i)
        for i, (x, y) in enumerate(spots):
            flame(pic, x, y - 4, 24 + 8 * math.sin(t * 9 + i), t, i)
            flame(pic, x - 16, y + 4, 14, t, i + 3)
        for i in range(26):
            q = (t * 0.9 + i * 0.11) % 1
            pygame.draw.circle(pic, (255, 190, 80), (int(260 + (i * 29) % 190), int(GROUND - q * 150)), 2)
    elif style == "shock":                                         # 우레 같은 소리에 말이 솟구치고 기병이 나동그라진다
        if p < 0.4:
            pygame.draw.circle(pic, (255, 250, 220), (0, 120), int(p / 0.4 * 420), 6)
        foot_troops(pic, target, p, t, 330)
        for i, (x, y) in sorted(enumerate(cav_spots(215)), key=lambda it: it[1][1]):
            cavalry(pic, target, x, y, foe_face, (p - 0.12 - i * 0.06) / 0.6, t, i)
            if p > 0.3:
                for k in range(3):
                    ang = t * 6 + i + k * 2.09
                    pygame.draw.circle(pic, (255, 230, 90), (int(x + math.cos(ang) * 14), int(y - 70 + math.sin(ang) * 4)), 3)
    elif style == "mist":
        base = ranks(292, foe_face)
        soldiers(pic, target, "mixed", [(x + math.sin(t * 3 + i) * 6, y, 0) for i, (x, y) in enumerate(base)], foe_face, t * 0.5)
        veil = pygame.Surface(PIC.size, pygame.SRCALPHA)
        veil.fill((60, 70, 70, 100))
        pic.blit(veil, (0, 0))
        for i, (x, y) in enumerate(base):
            text(pic, "?", (x, y - 62 + math.sin(t * 3 + i) * 3), (240, 230, 200), 2, anchor="center")
    else:                                                          # flood: 물살에 휩쓸려 간다
        surge = ease(p / 0.6) * 46
        soldiers(pic, target, "mixed", [(x + surge * 1.5, y, 0) for x, y in ranks(292, foe_face)], foe_face, t)
        for layer_i in range(3):
            y0 = GROUND - 22 + layer_i * 8 - int(ease(p) * 10)
            pts = [(0, PIC.h)] + [(x, y0 + math.sin(x * 0.06 + t * 6 + layer_i) * 5) for x in range(0, PIC.w + 1, 8)] + [(PIC.w, PIC.h)]
            pygame.draw.polygon(pic, [(60, 110, 170), (80, 140, 196), (130, 180, 220)][layer_i], pts)
    if p < 0.18:                                                   # 맞는 순간 번쩍
        flash = pygame.Surface(PIC.size, pygame.SRCALPHA)
        flash.fill((255, 250, 230, int(220 * (1 - p / 0.18))))
        pic.blit(flash, (0, 0))


SCENES = (scene_appear, scene_shout, scene_launch, scene_hit)


def draw(surface, c, t):
    """장면 한 장을 그린다. 흐려진 전장 위에 영화 틀과 그림, 아래에 자막."""
    style = style_of(c["kind"])
    end = IN + C.CINE_PANELS * PANEL
    index = min(C.CINE_PANELS - 1, max(0, int((t - IN) / PANEL)))
    p = max(0.0, min(1.0, ((t - IN) - index * PANEL) / PANEL))
    local = (t - IN) - index * PANEL
    appear = ease((t - 0.1) / 0.35) if t < end else ease((end + OUT * 0.5 - t) / (OUT * 0.5))
    if appear <= 0:
        return
    pic = background(style, c["faction"])
    SCENES[index](pic, c, p, t, style)
    fade = 0.0                                                    # 컷이 바뀔 때 잠깐 어두워진다
    if local < 0.12:
        fade = 1 - local / 0.12
    elif local > PANEL - 0.12:
        fade = (local - (PANEL - 0.12)) / 0.12
    if index in (0, 3) and p < 0.1 and index == 0:
        fade = max(fade, 1 - p / 0.1)
    if fade > 0 and not (index == C.CINE_PANELS - 1 and local > PANEL - 0.12):
        veil = pygame.Surface(PIC.size)
        veil.set_alpha(int(255 * fade))
        pic.blit(veil, (0, 0))
    shake = (random.randint(-2, 2), random.randint(-2, 2)) if (index == 1 or (index == 3 and p < 0.25)) else (0, 0)
    frame = pygame.Rect(PIC.x - 6, PIC.y - 6, PIC.w + 12, PIC.h + 12)
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((6, 4, 12, int(190 * appear)))
    surface.blit(dim, (0, 0))
    pygame.draw.rect(surface, (14, 10, 18), frame)
    pic.set_alpha(int(255 * appear))
    surface.blit(pic, (PIC.x + shake[0], PIC.y + shake[1]), pygame.Rect(0, 0, PIC.w, PIC.h))
    pygame.draw.rect(surface, shade(C.FACTION_COLORS[c["faction"]], 1.5), frame, 3)
    for i in range(0, PIC.w, 16):                                 # 필름 구멍
        pygame.draw.rect(surface, (40, 34, 46), (PIC.x + i + 3, frame.top - 0, 6, 3))
        pygame.draw.rect(surface, (40, 34, 46), (PIC.x + i + 3, frame.bottom - 3, 6, 3))
    if appear < 1:
        return
    text(surface, c["title"], (W // 2, 14), (255, 226, 130), 2, anchor="center")
    cap = pygame.Rect(PIC.x - 6, frame.bottom + 6, PIC.w + 12, 52)
    panel(surface, cap)
    line = captions(c)[index]
    shown = line[:max(1, int(len(line) * min(1.0, local / (PANEL * 0.55))))]
    for i, part in enumerate(wrap(shown, cap.w - 90)[:2]):
        text(surface, part, (cap.x + 12, cap.y + 10 + i * 17), CREAM)
    text(surface, f"{LABEL[index]}", (cap.right - 12, cap.y + 8), GOLD, anchor="topright")
    for i in range(C.CINE_PANELS):
        pygame.draw.rect(surface, GOLD if i <= index else (80, 66, 60), (cap.right - 12 - (C.CINE_PANELS - i) * 12, cap.bottom - 14, 9, 5))
