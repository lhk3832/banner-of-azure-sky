"""이미지 파일 없이 코드로 그리는 만화풍 장수·병사·지도. (배경: 후한 말 삼국 시대)"""

import math
import random

import pygame
import skia

from . import config as C
from . import toon
from .toon import INK, box, circle, fill, gradient, limb, oval, path, poly, shade, stroke

# -------------------------------------------------------------------- 인물
SPRITE_W = SPRITE_H = 112
FOOT = (52, 98)                     # 스프라이트 안에서 발이 놓이는 위치

SKIN = (255, 214, 172)
STEEL = (214, 222, 232)
WOOD = (150, 98, 52)
GOLD = (255, 200, 66)


def _look(skin=SKIN, beard=None, beard_c=(40, 28, 26), hat="plume", weapon="guandao",
          horse=(150, 92, 52), robe=None, patch=False):
    return dict(skin=skin, beard=beard, beard_c=beard_c, hat=hat, weapon=weapon,
                horse=horse, robe=robe, patch=patch)


# 이름난 장수는 알아볼 수 있는 모습을 갖는다
LOOKS = {
    "관우": _look(skin=(224, 112, 82), beard="long", hat="scarf", horse=(196, 62, 44), robe=(46, 140, 74)),
    "장비": _look(skin=(206, 150, 112), beard="bushy", hat="band", weapon="serpent", horse=(66, 54, 58)),
    "조운": _look(hat="silver", weapon="spear", horse=(246, 244, 236), robe=(226, 232, 242)),
    "마초": _look(hat="lion", weapon="spear", horse=(232, 222, 196)),
    "황충": _look(beard="long", beard_c=(236, 234, 226), hat="plume", horse=(190, 140, 80)),
    "하후돈": _look(beard="short", hat="plume", patch=True, horse=(84, 62, 58)),
    "장료": _look(beard="short", hat="crest", weapon="halberd", horse=(120, 74, 50)),
    "허저": _look(skin=(236, 178, 134), beard="bushy", hat="band", weapon="mace", horse=(78, 60, 52)),
    "서황": _look(beard="short", hat="silver", weapon="axe", horse=(160, 110, 70)),
    "하후연": _look(beard="short", hat="crest", weapon="spear", horse=(202, 160, 104)),
    "주유": _look(hat="crown", weapon="sword", horse=(244, 236, 220), robe=(232, 90, 70)),
    "감녕": _look(skin=(230, 172, 126), beard="short", hat="feather", weapon="mace", horse=(110, 66, 46)),
    "태사자": _look(beard="short", hat="plume", weapon="halberd", horse=(176, 116, 66)),
    "여몽": _look(hat="silver", weapon="sword", horse=(130, 90, 66)),
    "황개": _look(beard="long", beard_c=(200, 196, 190), hat="band", weapon="mace", horse=(96, 72, 60)),
}
HERO = _look(hat="plume", weapon="guandao", horse=(250, 236, 200))   # 플레이어 장군

_sprites = {}


def sprite(kind, faction, face, frame, attacking, name=None):
    look = name if name in LOOKS else None
    key = (kind, faction, face, frame, attacking, look)
    if key not in _sprites:
        img = toon.render(SPRITE_W, SPRITE_H,
                          lambda c: _draw_unit(c, kind, faction, frame, attacking,
                                               LOOKS.get(look, HERO)))
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _sprites[key] = img
    return _sprites[key]


def draw_weapon(c, name, hand, attacking):
    hx, hy = hand
    tip = (hx + 30, hy - 4) if attacking else (hx + 9, hy - 42)
    butt = (hx - 16, hy + 3) if attacking else (hx - 5, hy + 16)
    dx, dy = tip[0] - hx, tip[1] - hy
    length = math.hypot(dx, dy) or 1
    ux, uy = dx / length, dy / length

    def at(along, side):
        return (tip[0] + ux * along - uy * side, tip[1] + uy * along + ux * side)

    if name == "sword":
        limb(c, butt, (hx, hy), (120, 60, 40), 4)
        poly(c, [(hx - uy * 4, hy + ux * 4), at(-12, 4), at(-2, 0), at(-12, -4),
                 (hx + uy * 4, hy - ux * 4)], STEEL, 2)
        limb(c, (hx - uy * 7, hy + ux * 7), (hx + uy * 7, hy - ux * 7), GOLD, 3)
        return
    limb(c, butt, tip, WOOD, 3.4)
    if name == "guandao":
        poly(c, [at(-4, -2), at(16, -8), at(13, 4), at(2, 9), at(-6, 4)], STEEL, 2.4)
        circle(c, *at(-6, 0), 3.6, (232, 56, 46), 1.8)
    elif name == "serpent":
        limb(c, tip, at(6, 4), STEEL, 4)
        limb(c, at(6, 4), at(11, -4), STEEL, 4)
        limb(c, at(11, -4), at(18, 0), STEEL, 3)
    elif name == "halberd":
        poly(c, [at(0, -3), at(16, 0), at(0, 3)], STEEL, 2.2)
        poly(c, [at(-2, 3), at(6, 14), at(-8, 14), at(-4, 4)], STEEL, 2.2)
    elif name == "mace":
        circle(c, tip[0], tip[1], 8, (120, 126, 140), 2.6)
        for a in range(6):
            p = (tip[0] + math.cos(a * 1.05) * 10, tip[1] + math.sin(a * 1.05) * 10)
            circle(c, p[0], p[1], 2, STEEL, 1.4)
    elif name == "axe":
        poly(c, [at(-6, 0), at(2, 14), at(10, 9), at(6, 0)], STEEL, 2.4)
    else:
        circle(c, *at(-3, 0), 4, (232, 56, 46), 1.8)
        poly(c, [at(-1, -4), at(14, 0), at(-1, 4)], STEEL, 2.2)


def draw_head(c, cx, cy, r, look, faction):
    """큼직한 머리에 또렷한 눈. 모자와 수염으로 사람을 구별한다."""
    cloth = C.FACTION_COLORS[faction]
    skin = look["skin"]
    k = r / 13.0

    def P(x, y):
        return (cx + x * k, cy + y * k)

    circle(c, cx, cy, r, skin, 2.6)
    oval(c, *P(1, 2), 5 * k, 3.4 * k, (240, 120, 100), 0, 110)          # 볼
    if look["patch"]:
        limb(c, P(-12, -5), P(11, 1), INK, 1.4, 0)
        circle(c, *P(7, -0.5), 3.6 * k, INK, 0)
        eyes = [0]
    else:
        eyes = [0, 7.5]
    for ex in eyes:
        oval(c, *P(ex - 1.6, -3.6), 5 * k, 6.6 * k, (255, 255, 255), 1.2)
        circle(c, *P(ex + 1.4, -0.2), 2.0 * k, INK, 0)
        circle(c, *P(ex + 2.0, -1.0), 0.7 * k, (255, 255, 255), 0)
        limb(c, P(ex - 2, -6.2), P(ex + 3.6, -5), look["beard_c"], 2 * k, 0)   # 눈썹
    beard = look["beard"]
    bc = look["beard_c"]
    if beard == "long":
        poly(c, [P(-3, 6), P(10, 6), P(9, 14), P(5, 26), P(1, 17), P(-2, 13)], bc, 1.8)
    elif beard == "bushy":
        for x, y, rr in ((-6, 6, 4), (-1, 9, 5), (5, 9, 5), (10, 5, 4)):
            circle(c, *P(x, y), rr * k, bc, 1.2)
    elif beard == "short":
        poly(c, [P(0, 7), P(9, 7), P(5, 14)], bc, 1.6)
    else:
        c.drawLine(*P(3, 7.5), *P(8, 7), stroke(INK, 1.6))

    hat = look["hat"]
    helm = {"silver": STEEL, "lion": GOLD, "crest": (120, 128, 150)}.get(hat, shade(cloth, 0.92))
    if hat in ("plume", "silver", "lion", "crest", "soldier"):
        if hat in ("plume", "silver"):
            poly(c, [P(-2, -15), P(-12, -27), P(-22, -24), P(-14, -20), P(-17, -12), P(-6, -13)],
                 (232, 56, 46), 2)
        if hat == "crest":
            poly(c, [P(-9, -12), P(-4, -25), P(8, -24), P(11, -12)], cloth, 2.2)
        if hat == "lion":
            for a in range(7):
                ang = math.pi + a * math.pi / 6
                circle(c, cx + math.cos(ang) * r, cy - 2 * k + math.sin(ang) * r, 4 * k, (214, 128, 44), 1.6)
        poly(c, [P(-14, -3), P(-12, -11), P(-5, -16), P(5, -16), P(12, -11), P(14, -5),
                 P(3, -8), P(-8, -5), P(-10, 4), P(-14, 3)], helm, 2.4)
        limb(c, P(-11, -10), P(11, -10), GOLD, 2.4 * k, 1.2)
        circle(c, *P(1, -17), 2.8 * k, GOLD, 1.6)
    elif hat == "scarf":                                   # 녹색 두건
        poly(c, [P(-14, -2), P(-11, -13), P(-2, -19), P(9, -15), P(13, -6), P(-6, -7), P(-13, 7),
                 P(-20, 10)], (46, 140, 74), 2.4)
        circle(c, *P(2, -11), 2.4 * k, GOLD, 1.4)
    elif hat == "band":
        circle(c, *P(-4, -14), 6 * k, look["beard_c"], 1.8)
        poly(c, [P(-13, -5), P(-9, -13), P(2, -15), P(11, -10), P(13, -5), P(0, -8)], look["beard_c"], 1.8)
        limb(c, P(-13, -7), P(13, -7), cloth, 3.6 * k, 1.2)
        poly(c, [P(-13, -8), P(-22, -4), P(-20, 1), P(-12, -5)], cloth, 1.8)
    elif hat == "crown":
        poly(c, [P(-13, -3), P(-10, -13), P(2, -16), P(12, -9), P(12, -5), P(-5, -7), P(-11, 6)],
             (50, 36, 32), 2)
        poly(c, [P(-6, -14), P(-4, -22), P(1, -17), P(4, -23), P(7, -14)], GOLD, 1.8)
    elif hat == "feather":
        poly(c, [P(-13, -3), P(-10, -13), P(2, -16), P(12, -9), P(12, -5), P(-5, -7)], (50, 36, 32), 2)
        for dx, col in ((-6, (240, 240, 235)), (1, (232, 56, 46))):
            poly(c, [P(dx, -13), P(dx - 7, -28), P(dx + 2, -25), P(dx + 5, -14)], col, 1.8)
    elif hat == "yellow":                                  # 황건
        poly(c, [P(-14, -3), P(-11, -13), P(0, -18), P(11, -13), P(14, -5), P(-13, -5)], (244, 196, 46), 2.4)
        circle(c, *P(-14, -8), 4 * k, (244, 196, 46), 1.8)
        poly(c, [P(-14, -6), P(-22, 3), P(-17, 6), P(-11, -4)], (222, 170, 36), 1.8)
    elif hat == "scholar":                                 # 윤건
        poly(c, [P(-13, -6), P(-10, -20), P(4, -22), P(12, -8), P(0, -10)], (236, 238, 232), 2.4)
        limb(c, P(-12, -8), P(12, -8), (70, 90, 110), 3 * k, 1.2)


def _draw_unit(c, kind, faction, frame, attacking, general):
    cloth = C.FACTION_COLORS[faction]
    fx, fy = FOOT
    mounted = kind in ("cav", "general")
    bob = 2 if frame else 0
    lunge = 6 if attacking else 0

    if kind == "general":
        look = general
    elif faction == C.YELLOW:
        look = _look(hat="yellow", beard="short" if kind == "cav" else None)
    else:
        look = _look(hat="soldier")

    if mounted:
        horse = look["horse"] if kind == "general" else (158, 100, 58)
        mane = shade(horse, 0.55)
        oval(c, fx - 26, fy - 7, 54, 14, (0, 0, 0), 0, 70)
        swing = 6 if frame else -3
        for hx, sgn in ((fx - 14, 1), (fx - 6, -1), (fx + 9, 1), (fx + 16, -1)):
            foot = (hx + swing * sgn * 0.7, fy - 3)
            limb(c, (hx, fy - 16), foot, shade(horse, 0.8), 6)
            oval(c, foot[0] - 4, foot[1] - 2, 9, 6, (70, 50, 44), 1.8)
        # 꼬리, 몸통, 목, 머리
        poly(c, [(fx - 18, fy - 28), (fx - 34, fy - 24 - bob), (fx - 32, fy - 8 - bob),
                 (fx - 26, fy - 18), (fx - 18, fy - 18)], mane)
        oval(c, fx - 23, fy - 34 - bob, 44, 26, horse, 2.8)
        oval(c, fx - 16, fy - 31 - bob, 22, 10, shade(horse, 1.18), 0, 150)
        poly(c, [(fx + 8, fy - 28 - bob), (fx + 17, fy - 48 - bob), (fx + 31, fy - 44 - bob),
                 (fx + 20, fy - 19 - bob)], horse)
        poly(c, [(fx + 18, fy - 51 - bob), (fx + 33, fy - 46 - bob), (fx + 41, fy - 35 - bob),
                 (fx + 33, fy - 31 - bob), (fx + 19, fy - 40 - bob)], horse)
        poly(c, [(fx + 19, fy - 50 - bob), (fx + 21, fy - 60 - bob), (fx + 27, fy - 49 - bob)], horse, 2)
        poly(c, [(fx + 19, fy - 52 - bob), (fx + 9, fy - 44 - bob), (fx + 15, fy - 40 - bob),
                 (fx + 6, fy - 32 - bob), (fx + 15, fy - 34 - bob), (fx + 22, fy - 47 - bob)], mane, 2)
        circle(c, fx + 27, fy - 43 - bob, 2.6, INK, 0)
        circle(c, fx + 28, fy - 44 - bob, 0.9, (255, 255, 255), 0)
        circle(c, fx + 37, fy - 36 - bob, 1.3, INK, 0)
        # 안장
        saddle = GOLD if kind == "general" else shade(cloth, 0.7)
        box(c, fx - 14, fy - 34 - bob, 23, 18, saddle, 6, 2.2)
        box(c, fx - 11, fy - 31 - bob, 17, 12, shade(cloth, 0.8), 4, 0)
        base = fy - 30 - bob
    else:
        oval(c, fx - 16, fy - 6, 32, 11, (0, 0, 0), 0, 70)
        step = 5 if frame else 0
        for sx, d in ((fx - 6, -step), (fx + 6, step)):
            limb(c, (sx, fy - 13), (sx + d, fy - 4), (90, 66, 56), 6)
            oval(c, sx + d - 4, fy - 6, 11, 7, (64, 44, 38), 1.8)
        base = fy - 10 - bob

    bx = fx - 2 + lunge * 0.6
    robe = look["robe"] if kind == "general" and look["robe"] else cloth
    if kind == "general":                                    # 망토
        sway = 4 if frame else 0
        poly(c, [(bx - 4, base - 24), (bx - 28 - sway, base - 10), (bx - 26 - sway, base + 4),
                 (bx - 14, base - 2), (bx - 2, base - 6)], shade(cloth, 0.86))
    # 몸통: 전포 + 갑옷 + 허리띠
    poly(c, [(bx - 12, base), (bx - 9, base - 22), (bx + 9, base - 22), (bx + 12, base)], robe)
    armor = GOLD if kind == "general" else (168, 150, 128)
    box(c, bx - 7.5, base - 20, 15, 13, armor, 4, 2)
    for dy in (16, 12):
        c.drawLine(bx - 6, base - dy, bx + 6, base - dy, stroke(shade(armor, 0.62), 1.4))
    box(c, bx - 11, base - 8, 22, 5, (112, 60, 38), 2, 1.6)
    circle(c, bx + 2, base - 5.5, 2.4, GOLD, 1.2)

    head_r = 15 if kind == "general" else 13
    draw_head(c, bx + 1, base - 22 - head_r + 2, head_r, look, faction)

    hand = (bx + 12 + lunge, base - 12)
    if kind == "spear":
        draw_weapon(c, "spear", hand, attacking)
        circle(c, bx + 6, base - 8, 10.5, shade(cloth, 0.82), 2.4)         # 방패
        circle(c, bx + 6, base - 8, 6, shade(cloth, 1.25), 1.4)
        circle(c, bx + 6, base - 8, 2.8, GOLD, 1.2)
    elif kind == "bow":
        limb(c, (bx - 10, base - 10), (bx - 18, base - 28), (112, 60, 38), 7)     # 화살통
        for i in (-3, 2):
            limb(c, (bx - 18 + i, base - 28), (bx - 21 + i, base - 36), (245, 240, 225), 1.6, 1)
        bow = skia.Path()
        bow.moveTo(hand[0] - 2, hand[1] - 20)
        bow.quadTo(hand[0] + 18, hand[1] - 2, hand[0] - 2, hand[1] + 14)
        c.drawPath(bow, stroke(INK, 6.4))
        c.drawPath(bow, stroke((182, 114, 56), 3.2))
        pull = -9 if attacking else 0
        c.drawPath(path([(hand[0] - 2, hand[1] - 20), (hand[0] - 2 + pull, hand[1] - 3),
                         (hand[0] - 2, hand[1] + 14)], False), stroke((250, 246, 230), 1.3))
        if attacking:
            limb(c, (hand[0] - 11, hand[1] - 3), (hand[0] + 16, hand[1] - 3), WOOD, 2)
    elif kind == "cav":
        draw_weapon(c, "spear", hand, attacking)
    else:
        draw_weapon(c, look["weapon"], hand, attacking)
    circle(c, hand[0], hand[1], 4.2, look["skin"], 1.8)


_portraits = {}


def portrait(faction, size=132):
    """책사의 얼굴. 촉-제갈량, 위-곽가, 오-노숙."""
    if (faction, size) not in _portraits:
        look = [_look(hat="scholar", beard="short"),
                _look(hat="crown", skin=(255, 222, 188)),
                _look(hat="scholar", beard="long", skin=(248, 204, 160))][faction]

        def draw(c):
            c.scale(size / 132, size / 132)
            cloth = C.FACTION_COLORS[faction]
            circle(c, 66, 66, 60, (255, 232, 178), 5)
            poly(c, [(26, 118), (42, 82), (66, 76), (92, 82), (108, 118), (66, 128)],
                 (232, 236, 228) if faction == C.SHU else shade(cloth, 1.15), 3)
            poly(c, [(52, 80), (66, 108), (82, 80)], shade(cloth, 0.7), 2.4)
            c.save()
            c.translate(62, 56)
            c.scale(2.0, 2.0)
            draw_head(c, 0, 0, 15, look, faction)
            c.restore()
            if faction == C.SHU:                             # 백우선
                for a in range(-3, 4):
                    ang = -math.pi / 2 + a * 0.24
                    tip = (100 + math.cos(ang) * 34, 112 + math.sin(ang) * 34)
                    limb(c, (100, 112), tip, (250, 250, 244), 8, 1.6)
                limb(c, (100, 112), (96, 126), WOOD, 5)

        _portraits[(faction, size)] = toon.render(size, size, draw)
    return _portraits[(faction, size)]


# -------------------------------------------------------------------- 지도
def roof(c, cx, y, w, h, color):
    """처마 끝이 말려 올라간 한(漢)대풍 기와지붕."""
    p = skia.Path()
    p.moveTo(cx - w / 2 - 16, y - 12)
    p.quadTo(cx - w / 2, y + 2, cx - w / 2 + 16, y)
    p.lineTo(cx + w / 2 - 16, y)
    p.quadTo(cx + w / 2, y + 2, cx + w / 2 + 16, y - 12)
    p.quadTo(cx + w / 3, y - h * 0.45, cx + w / 4, y - h)
    p.lineTo(cx - w / 4, y - h)
    p.quadTo(cx - w / 3, y - h * 0.45, cx - w / 2 - 16, y - 12)
    p.close()
    c.drawPath(p, gradient((0, y - h), (0, y), [shade(color, 1.35), color]))
    c.drawPath(p, stroke(INK, 3.4))
    for i in range(-3, 4):
        c.drawLine(cx + i * w / 15, y - h + 5, cx + i * w / 8.4, y - 4, stroke(shade(color, 0.6), 2.2))
    box(c, cx - w / 4 - 6, y - h - 7, w / 2 + 12, 9, GOLD, 4, 2.4)


def _tree(c, rng, x, y, r, pine):
    oval(c, x - r, y - r * 0.3, r * 2.2, r * 0.7, (0, 0, 0), 0, 55)
    box(c, x - 4, y - r * 0.9, 9, r * 0.95, (148, 96, 56), 3, 2.4)
    if pine:
        for i in range(3):
            w, top = r * (1.15 - i * 0.24), y - r * 0.55 - i * r * 0.55
            poly(c, [(x - w, top), (x, top - r * 1.05), (x + w, top), (x, top - r * 0.18)],
                 shade((58, 146, 84), 1 + i * 0.13), 2.6)
    else:
        blossom = rng.random() < 0.14                        # 복숭아꽃
        base = (255, 162, 182) if blossom else (104, 180, 70)
        for dx, dy, rr in ((-0.6, -1.15, 0.72), (0.6, -1.2, 0.76), (0, -1.75, 0.9), (0, -1.1, 0.8)):
            circle(c, x + dx * r, y + dy * r, r * rr, base, 2.6)
        for dx, dy, rr in ((-0.6, -1.15, 0.72), (0.6, -1.2, 0.76), (0, -1.75, 0.9), (0, -1.1, 0.8)):
            circle(c, x + dx * r, y + dy * r, r * rr - 2, base, 0)
        circle(c, x - r * 0.25, y - r * 2.1, r * 0.28, shade(base, 1.2), 0)


def _mountain(c, x, y, size):
    poly(c, [(x - size, y), (x - size * 0.3, y - size * 0.85), (x - size * 0.05, y - size * 0.65),
             (x + size * 0.22, y - size * 1.05), (x + size, y)], (140, 154, 132), 3.4)
    poly(c, [(x + size * 0.22, y - size * 1.05), (x + size, y), (x + size * 0.3, y)], (112, 126, 116), 0)
    poly(c, [(x + size * 0.22, y - size * 1.05), (x + size * 0.45, y - size * 0.74),
             (x + size * 0.3, y - size * 0.82), (x + size * 0.2, y - size * 0.7),
             (x + size * 0.06, y - size * 0.83)], (250, 250, 244), 2.4)


def _fort(c, rng, spec):
    _, _, x, y, r, owner, castle = spec
    hw, hh = r * 0.92, r * 0.72
    box(c, x - hw, y - hh, hw * 2, hh * 2, (232, 204, 148), 24, 3.4)
    for gy in range(int(y - hh) + 14, int(y + hh) - 30, 30):
        for gx in range(int(x - hw) + 14, int(x + hw) - 40, 40):
            box(c, gx + (gy % 60) // 3, gy, 34, 24, shade((226, 196, 142), rng.uniform(0.94, 1.07)), 7, 0)

    stone = (204, 176, 140)

    def wall(left, top, width, height):
        box(c, left + 6, top + 9, width, height, (120, 96, 70), 4, 0)
        box(c, left, top, width, height, stone, 4, 3)
        if width > height:
            for bx in range(int(left) + 4, int(left + width) - 16, 26):
                box(c, bx, top - 11, 17, 14, (230, 206, 168), 3, 2.4)
        else:
            for by in range(int(top) + 4, int(top + height) - 16, 26):
                box(c, left - 6, by, 14, 17, (230, 206, 168), 3, 2.4)

    gate = 90
    for top in (y - hh, y + hh - 28):
        wall(x - hw, top, hw - gate, 28)
        wall(x + gate, top, hw - gate, 28)
    for left in (x - hw, x + hw - 28):
        wall(left, y - hh, 28, hh - gate)
        wall(left, y + gate, 28, hh - gate)

    tile = shade(C.FACTION_COLORS[owner], 0.8) if castle else (118, 104, 110)
    for tx in (x - hw + 14, x + hw - 14):
        for ty in (y - hh + 14, y + hh - 14):
            box(c, tx - 28, ty - 26, 56, 52, stone, 5, 3)
            box(c, tx - 19, ty - 50, 38, 28, (206, 66, 46), 3, 2.6)
            box(c, tx - 7, ty - 44, 14, 16, (80, 34, 26), 6, 1.6)
            roof(c, tx, ty - 48, 62, 30, tile)

    top = y - hh + 68
    levels = 3 if castle else 2
    base_w = 168 if castle else 116
    box(c, x - base_w / 2 - 18, top + 6, base_w + 36, 30, stone, 5, 3)
    for i in range(levels):
        w = base_w - i * 34
        by = top - i * 52
        box(c, x - w / 2 + 8, by - 28, w - 16, 38, (214, 72, 50), 3, 2.8)
        for k in range(4):
            lx = x - w / 2 + 18 + k * (w - 46) / 3
            box(c, lx, by - 20, 10, 28, (104, 40, 30), 4, 1.6)
        roof(c, x, by - 26, w + 16, 34, tile)


def build_map():
    """전장 전체를 한 번만 그려 둔다."""
    rng = random.Random(7)

    def draw(c):
        c.drawRect(skia.Rect.MakeWH(C.MAP_W, C.MAP_H), fill((142, 200, 88)))
        for _ in range(2400):
            w, h = rng.randint(60, 220), rng.randint(30, 100)
            oval(c, rng.randint(-60, C.MAP_W), rng.randint(-40, C.MAP_H), w, h,
                 rng.choice([(130, 188, 78), (158, 212, 98), (168, 208, 96), (124, 182, 82)]), 0, 150)
        for _ in range(5200):
            x, y = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
            col = rng.choice([(86, 146, 56), (188, 228, 112), (100, 160, 62)])
            for dx in (-5, 0, 5):
                c.drawLine(x, y, x + dx, y - rng.randint(6, 10), stroke(col, 2.2))
        for _ in range(900):
            x, y = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
            petal = rng.choice([(255, 255, 246), (255, 214, 90), (255, 160, 190)])
            for a in range(5):
                circle(c, x + math.cos(a * 1.257) * 4, y + math.sin(a * 1.257) * 4, 3, petal, 0)
            circle(c, x, y, 2, (232, 140, 40), 0)

        pts = {p[0]: (p[2], p[3]) for p in C.POINTS}
        links = [("luoyang", i) for i in ("hanzhong", "hefei", "jingzhou")]
        links += [("shu_capital", i) for i in ("luoyang", "hanzhong", "jingzhou")]
        links += [("wei_capital", i) for i in ("luoyang", "hanzhong", "hefei")]
        links += [("wu_capital", i) for i in ("luoyang", "hefei", "jingzhou")]
        for width, col in ((74, (150, 112, 66)), (62, (232, 198, 132)), (30, (240, 212, 150))):
            for a, b in links:
                c.drawLine(*pts[a], *pts[b], stroke(col, width))
        for _ in range(9000):
            a, b = rng.choice(links)
            t = rng.random()
            x = pts[a][0] + (pts[b][0] - pts[a][0]) * t + rng.randint(-24, 24)
            y = pts[a][1] + (pts[b][1] - pts[a][1]) * t + rng.randint(-24, 24)
            oval(c, x, y, rng.randint(3, 8), rng.randint(3, 5), (196, 158, 100), 0, 170)

        for river in C.RIVERS:
            (ax, ay), (bx, by) = river["a"], river["b"]
            (nx, ny), (tx, ty) = river["n"], river["t"]
            curve = skia.Path()
            curve.moveTo(ax, ay)
            curve.lineTo(bx, by)
            c.drawPath(curve, stroke((92, 70, 42), C.RIVER_HALF_W * 2 + 30))
            c.drawPath(curve, stroke((236, 210, 150), C.RIVER_HALF_W * 2 + 22))
            c.drawPath(curve, stroke((74, 176, 224), C.RIVER_HALF_W * 2))
            c.drawPath(curve, stroke((54, 150, 210), C.RIVER_HALF_W))
            for _ in range(90):
                along = rng.uniform(-C.RIVER_HALF_LEN, C.RIVER_HALF_LEN)
                across = rng.uniform(-38, 38)
                x = river["mid"][0] + tx * along + nx * across
                y = river["mid"][1] + ty * along + ny * across
                wave = skia.Path()
                wave.moveTo(x - 12, y)
                wave.quadTo(x - 6, y - 7, x, y)
                wave.quadTo(x + 6, y + 7, x + 12, y)
                c.drawPath(wave, stroke((214, 244, 255), 2.4, 210))
            # 다리
            c.save()
            c.translate(*river["mid"])
            c.rotate(math.degrees(math.atan2(ny, nx)))
            length = C.RIVER_HALF_W + 34
            box(c, -length - 4, -C.BRIDGE_HALF_W - 4, length * 2 + 8, C.BRIDGE_HALF_W * 2 + 16,
                (96, 62, 38), 8, 0)
            x = -length
            while x < length - 4:
                box(c, x, -C.BRIDGE_HALF_W, 19, C.BRIDGE_HALF_W * 2,
                    rng.choice([(206, 148, 86), (190, 132, 76), (218, 162, 98)]), 4, 2.2)
                x += 19
            for side in (-C.BRIDGE_HALF_W, C.BRIDGE_HALF_W):
                limb(c, (-length, side), (length, side), (214, 82, 54), 8, 2.6)
                for px in range(-int(length), int(length) + 1, 36):
                    circle(c, px, side, 9, (226, 96, 62), 2.6)
                    circle(c, px, side - 2, 3.6, GOLD, 1.2)
            c.restore()

        for spec in C.POINTS:
            _fort(c, rng, spec)

        # 강 이름
        face = skia.Font(toon._face("ui"), 40)
        for river in C.RIVERS:
            x = river["mid"][0] + river["t"][0] * 250
            y = river["mid"][1] + river["t"][1] * 250
            w = face.measureText(river["name"])
            c.drawString(river["name"], x - w / 2, y + 14, face, stroke(INK, 7))
            c.drawString(river["name"], x - w / 2, y + 14, face, fill((236, 250, 255)))

        def free(x, y):
            def near_line(ax, ay, bx, by, gap):
                dx, dy = bx - ax, by - ay
                t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
                return math.hypot(x - ax - dx * t, y - ay - dy * t) < gap

            return not (any(math.hypot(x - p[2], y - p[3]) < p[4] + 100 for p in C.POINTS)
                        or any(near_line(*pts[a], *pts[b], 90) for a, b in links)
                        or any(near_line(*r["a"], *r["b"], C.RIVER_HALF_W + 60) for r in C.RIVERS))

        trees = []
        for _ in range(420):
            cx, cy = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
            for _ in range(rng.randint(2, 7)):
                x, y = cx + rng.randint(-90, 90), cy + rng.randint(-60, 60)
                if free(x, y):
                    trees.append((y, x, rng.randint(18, 30), rng.random() < 0.4))
        for x in range(0, C.MAP_W + 1, 130):
            for edge in (50, C.MAP_H + 30):
                px, py = x + rng.randint(-30, 30), edge + rng.randint(-20, 10)
                if all(math.hypot(px - p[2], py - p[3]) > p[4] + 170 for p in C.POINTS):
                    _mountain(c, px, py, rng.randint(80, 130))
        for y, x, r, pine in sorted(trees):
            _tree(c, rng, x, y, r, pine)

    surface = skia.Surface(C.MAP_W, C.MAP_H)
    draw(surface.getCanvas())
    return toon.to_pygame(surface).convert()


# ------------------------------------------------------------------ 시작 화면
def title_backdrop(w, h):
    rng = random.Random(11)

    def draw(c):
        sky = skia.Paint()
        sky.setShader(skia.GradientShader.MakeLinear(
            [skia.Point(0, 0), skia.Point(0, h)],
            [toon.color(x) for x in ((72, 92, 190), (250, 140, 110), (255, 214, 130))]))
        c.drawRect(skia.Rect.MakeWH(w, h), sky)
        circle(c, w * 0.5, h * 0.66, 150, (255, 236, 160), 0)
        for i in range(24):                                  # 햇살
            a = i * math.tau / 24
            poly(c, [(w / 2, h * 0.66), (w / 2 + math.cos(a) * 900, h * 0.66 + math.sin(a) * 900),
                     (w / 2 + math.cos(a + 0.1) * 900, h * 0.66 + math.sin(a + 0.1) * 900)],
                 (255, 244, 200), 0) if i % 2 == 0 else None
        c.drawRect(skia.Rect.MakeWH(w, h), gradient((0, h * 0.3), (0, h), [(255, 190, 130), (255, 214, 140)], 90))
        for x, y, s in ((140, 110, 1.0), (1080, 80, 1.3), (900, 230, 0.7), (330, 250, 0.6)):
            for dx, dy, r in ((-50, 8, 30), (-10, -6, 46), (38, 6, 34), (0, 14, 40)):
                circle(c, x + dx * s, y + dy * s, r * s, (255, 250, 244), 0)
        for base, size, col in ((0.74, 190, (172, 110, 150)), (0.82, 150, (128, 92, 136))):
            x = -40
            while x < w + 120:
                s = rng.randint(int(size * 0.6), size)
                poly(c, [(x - s, h * base + 60), (x, h * base + 60 - s), (x + s, h * base + 60)], col, 3)
                x += rng.randint(90, 170)
        oval(c, -200, h * 0.82, w * 0.85, 300, (92, 152, 76), 4)
        oval(c, w * 0.38, h * 0.84, w * 0.85, 300, (108, 170, 80), 4)
        # 세 나라의 깃발과 장수
        heroes = ((C.SHU, "관우", 92, 1), (C.WEI, "하후돈", w - 250, -1), (C.WU, "주유", w - 90, -1))
        for (faction, _, x, sgn), top in zip(heroes, (h * 0.40, h * 0.46, h * 0.38)):
            pole = x - sgn * 46
            limb(c, (pole, h), (pole, top), (130, 84, 48), 8, 3)
            flag = path([(pole, top), (pole + sgn * 104, top + 14), (pole + sgn * 82, top + 52),
                         (pole + sgn * 108, top + 96), (pole, top + 112)])
            c.drawPath(flag, gradient((pole, top), (pole, top + 112),
                                      [shade(C.FACTION_COLORS[faction], 1.3), C.FACTION_COLORS[faction]]))
            c.drawPath(flag, stroke(INK, 4))
            circle(c, pole, top - 6, 9, GOLD, 3)
            font = skia.Font(toon._face("fallback"), 52)
            label = C.FACTION_HANJA[faction]
            tx = pole + sgn * 48 - font.measureText(label) / 2
            c.drawString(label, tx, top + 74, font, stroke(INK, 8))
            c.drawString(label, tx, top + 74, font, fill((255, 244, 214)))
        for faction, name, x, sgn in heroes:
            c.save()
            c.translate(x + 20 * sgn, h - 14)
            c.scale(2.1 * sgn, 2.1)
            c.translate(-FOOT[0], -FOOT[1])
            _draw_unit(c, "general", faction, 0, False, LOOKS[name])
            c.restore()

    surface = skia.Surface(w, h)
    draw(surface.getCanvas())
    return toon.to_pygame(surface).convert()
