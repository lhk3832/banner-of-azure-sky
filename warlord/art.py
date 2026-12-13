"""이미지 파일 없이 코드로 그리는 장수·병사·성·지형. (배경: 후한 말 삼국 시대)

화풍은 늘씬한 비율, 갑옷의 명암, 노을빛. 시점은 iso.py 의 비스듬한 내려보기.
인물은 발밑이 원점이고 오른쪽을 보게 그린 뒤, 왼쪽은 뒤집어 쓴다.
"""

import math
import random

import pygame
import skia

from . import config as C
from . import iso
from . import toon
from .toon import color, fill, gradient, path, shade, stroke

LINE = (30, 18, 14)
SKIN = (222, 170, 132)
STEEL = (188, 196, 208)
IRON = (96, 96, 104)
GOLD = (214, 166, 72)
LEATHER = (104, 66, 42)
WOOD = (122, 82, 48)
CLOTH = [(52, 122, 80), (54, 86, 150), (160, 46, 40), (206, 156, 44)]   # 촉 위 오 황건


# ---------------------------------------------------------------- 기본 붓
def part(c, pts, base, line=1.1, k=(1.28, 0.62)):
    """왼쪽 위에서 빛을 받는 면 하나."""
    p = path(pts)
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    c.drawPath(p, gradient((min(xs), min(ys)), (max(xs), max(ys)), [shade(base, k[0]), shade(base, k[1])]))
    if line:
        c.drawPath(p, stroke(LINE, line, 220))


def ball(c, x, y, rx, ry, base, line=1.1):
    rect = skia.Rect.MakeXYWH(x - rx, y - ry, rx * 2, ry * 2)
    c.drawOval(rect, gradient((x - rx, y - ry), (x + rx, y + ry), [shade(base, 1.32), shade(base, 0.6)]))
    if line:
        c.drawOval(rect, stroke(LINE, line, 220))


def limb(c, a, b, base, w0, w1):
    """굵기가 변하는 팔다리."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1
    nx, ny = -dy / d, dx / d
    part(c, [(a[0] + nx * w0 / 2, a[1] + ny * w0 / 2), (b[0] + nx * w1 / 2, b[1] + ny * w1 / 2),
             (b[0] - nx * w1 / 2, b[1] - ny * w1 / 2), (a[0] - nx * w0 / 2, a[1] - ny * w0 / 2)], base, 0.9)


def line(c, a, b, col, w, alpha=255):
    c.drawLine(a[0], a[1], b[0], b[1], stroke(col, w, alpha))


def shadow(c, x, y, rx, ry, alpha=105):
    """노을이라 그림자가 오른쪽 아래로 길게 눕는다."""
    for k, a in ((1.0, 0.55), (0.7, 0.45)):
        c.drawOval(skia.Rect.MakeXYWH(x - rx * k + rx * 0.3, y - ry * k + ry * 0.2, rx * 2 * k, ry * 2 * k),
                   fill((16, 8, 20), int(alpha * a)))


# -------------------------------------------------------------------- 인물
def _look(beard=None, beard_c=(34, 24, 22), helm="general", weapon="guandao", horse=(104, 62, 40),
          skin=SKIN, robe=None, armor=None, patch=False):
    return dict(beard=beard, beard_c=beard_c, helm=helm, weapon=weapon, horse=horse, skin=skin,
                robe=robe, armor=armor, patch=patch)


LOOKS = {
    "관우": _look("long", helm="scarf", horse=(150, 44, 30), skin=(182, 92, 66), robe=(38, 112, 66)),
    "장비": _look("bushy", helm="band", weapon="serpent", horse=(44, 36, 40), skin=(178, 122, 92)),
    "조운": _look(helm="silver", weapon="spear", horse=(226, 222, 214), robe=(214, 220, 232), armor=STEEL),
    "마초": _look(helm="lion", weapon="spear", horse=(214, 200, 172), armor=(196, 188, 176)),
    "황충": _look("long", beard_c=(214, 212, 204), horse=(150, 104, 62), robe=(150, 110, 44)),
    "하후돈": _look("short", horse=(58, 42, 40), patch=True, armor=IRON),
    "장료": _look("short", helm="crest", weapon="halberd", horse=(92, 56, 40)),
    "허저": _look("bushy", helm="band", weapon="mace", horse=(52, 40, 36), skin=(196, 134, 98)),
    "서황": _look("short", helm="silver", weapon="axe", horse=(122, 84, 52), armor=IRON),
    "하후연": _look("short", helm="crest", weapon="spear", horse=(166, 128, 80)),
    "주유": _look(helm="crown", weapon="sword", horse=(232, 224, 208), robe=(190, 60, 52)),
    "감녕": _look("short", helm="feather", weapon="mace", horse=(80, 46, 32), skin=(196, 138, 100)),
    "태사자": _look("short", weapon="halberd", horse=(132, 86, 50)),
    "여몽": _look(helm="silver", weapon="sword", horse=(96, 66, 48)),
    "황개": _look("long", beard_c=(186, 182, 176), helm="band", weapon="mace", horse=(70, 52, 42)),
}
HERO = _look(helm="hero", weapon="guandao", horse=(232, 224, 210), armor=GOLD)    # 플레이어 장군

FOOT_SIZE, FOOT_ANCHOR = (150, 140), (68, 118)
MOUNT_SIZE, MOUNT_ANCHOR = (230, 200), (108, 170)
MOUNT_SCALE = 1.08

_sprites = {}


def anchor(kind):
    return MOUNT_ANCHOR if kind in ("cav", "general") else FOOT_ANCHOR


def sprite(kind, faction, side, back, frame, name=None):
    """frame 0~3 걷기, 4 치켜들기, 5 내려치기. (그림, 발 위치)를 돌려준다."""
    look = name if name in LOOKS else None
    key = (kind, faction, side, back, frame, look)
    if key not in _sprites:
        size = MOUNT_SIZE if kind in ("cav", "general") else FOOT_SIZE
        ax, ay = anchor(kind)

        def draw(c):
            c.translate(ax, ay)
            draw_unit(c, kind, faction, back, frame, LOOKS.get(look, HERO))

        img = toon.render(*size, draw)
        if side < 0:
            img = pygame.transform.flip(img, True, False)
            ax = size[0] - ax
        _sprites[key] = (img, (ax, ay))
    return _sprites[key]


def draw_unit(c, kind, faction, back, frame, general):
    if kind == "general":
        look = general
    elif faction == C.YELLOW:
        look = _look("short" if kind == "cav" else None, helm="yellow")
    else:
        look = _look(helm="soldier", armor=(128, 112, 96))
    if kind in ("cav", "general"):
        _mounted(c, kind, faction, back, frame, look)
    else:
        shadow(c, 0, 0, 20, 8)
        step = [(9, -9), (3, -3), (-9, 9), (-3, 3), (8, -10), (13, -8)][frame]
        lift = 1.5 if frame in (1, 3) else 0
        _legs(c, step, lift)
        c.save()
        c.translate(5 if frame == 5 else 0, -lift)
        _upper(c, kind, faction, back, frame, look, hip=-32)
        c.restore()


def _legs(c, step, lift):
    for i, (dx, hip_x) in enumerate(((step[0], -3), (step[1], 4))):
        base = shade((72, 56, 50), 0.78 if i == 0 else 1.0)
        knee = (hip_x + dx * 0.55 + 2, -17 - lift)
        ankle = (hip_x + dx, -4 - (lift if dx < 0 else 0))
        limb(c, (hip_x, -32), knee, base, 8.5, 6.5)
        limb(c, knee, ankle, base, 6.5, 5)
        part(c, [(ankle[0] - 3.5, ankle[1] - 7), (ankle[0] + 3, ankle[1] - 7), (ankle[0] + 8, ankle[1] + 4),
                 (ankle[0] - 3.5, ankle[1] + 4)], (58, 40, 34))


def _cape(c, faction, frame, hip, back):
    sway = [0, 5, 2, 7, 10, -3][frame]
    top = hip - 28
    base = shade(CLOTH[faction], 0.82 if back else 0.6)
    pts = [(-9, top), (9, top), (10 if back else 2, top + 22), (6 - sway * 0.3, hip + 20),
           (-4 - sway * 0.6, hip + 14), (-13 - sway, hip + 22), (-18 - sway, hip + 10), (-12, top + 14)]
    part(c, pts, base, 1.2)
    line(c, (-6, top + 6), (-11 - sway * 0.7, hip + 14), shade(base, 0.55), 1.4)
    line(c, (2, top + 8), (-1 - sway * 0.4, hip + 12), shade(base, 1.35), 1.0, 160)


def _upper(c, kind, faction, back, frame, look, hip):
    """허리 위: 망토, 팔, 갑옷, 머리, 무기."""
    cloth = look["robe"] or CLOTH[faction]
    armor = look["armor"] or (124, 96, 66)
    if faction == C.YELLOW and kind != "general":
        armor = (116, 90, 58)
    general = kind == "general"
    top = hip - 27
    if general and not back:
        _cape(c, faction, frame, hip, False)
    windup, strike = frame == 4, frame == 5
    if kind == "bow":
        grip = (15, top + 13)
    elif windup:
        grip = (2, top - 2)
    elif strike:
        grip = (21, top + 12)
    else:
        grip = (13, top + 19)

    # 뒤쪽 팔
    limb(c, (-7, top + 4), (-11, top + 15), shade(cloth, 0.6), 7.5, 6)
    limb(c, (-11, top + 15), (-6 if not windup else -2, top + 24), shade(LEATHER, 0.8), 6, 4.6)
    if back:
        _weapon(c, kind, look, grip, frame)

    # 몸통
    part(c, [(-10.5, top), (10.5, top), (8, hip - 8), (7, hip), (-7, hip), (-8, hip - 8)], cloth)
    part(c, [(-9, top + 1), (9, top + 1), (7, hip - 6), (-7, hip - 6)], armor)
    for i in range(1, 5):                                   # 찰갑 비늘줄
        y = top + 1 + i * 4.2
        line(c, (-8 + i * 0.4, y), (8 - i * 0.4, y), shade(armor, 0.5), 0.9)
        line(c, (-8 + i * 0.4, y + 1), (8 - i * 0.4, y + 1), shade(armor, 1.5), 0.6, 150)
    if general and not back:                                # 호심경
        ball(c, 1, top + 8, 4.2, 4.2, GOLD)
    part(c, [(-8.5, hip - 6), (8.5, hip - 6), (8.5, hip - 1.5), (-8.5, hip - 1.5)], LEATHER)
    ball(c, 1.5, hip - 3.8, 2.4, 2.4, GOLD, 0.8)
    # 치마 갑옷
    swing = [2, 0, -2, 0, -3, 4][frame]
    for x0, x1, drop, k in ((-9.5, -3, 12, 0.78), (3, 9.5, 12, 0.92), (-4, 4, 15, 1.0)):
        part(c, [(x0, hip - 2), (x1, hip - 2), (x1 + 1 + swing * 0.5, hip + drop),
                 (x0 - 1 + swing * 0.5, hip + drop)], shade(cloth, k))
        line(c, (x0 - 0.5 + swing * 0.5, hip + drop - 2), (x1 + 0.8 + swing * 0.5, hip + drop - 2), GOLD, 1.3)

    _head(c, 1, top - 9, faction, back, look)
    if general and back:
        _cape(c, faction, frame, hip, True)

    # 어깨 갑옷
    for x, k in ((-9.5, 0.8), (9.5, 1.0)):
        part(c, [(x - 6, top + 1), (x - 1, top - 3), (x + 5, top), (x + 6, top + 8), (x - 5, top + 8)],
             shade(armor, k))
        line(c, (x - 5, top + 5), (x + 5, top + 5), GOLD if general else shade(armor, 0.55), 1.2)

    # 앞쪽 팔과 무기
    elbow = ((10 + grip[0]) / 2 + (1 if not windup else -3), (top + 5 + grip[1]) / 2 + 5)
    limb(c, (9, top + 5), elbow, cloth, 7.5, 6)
    limb(c, elbow, grip, LEATHER, 6.2, 4.8)
    if not back:
        _weapon(c, kind, look, grip, frame)
    ball(c, grip[0], grip[1], 3, 3, look["skin"], 0.8)


def _weapon(c, kind, look, grip, frame):
    gx, gy = grip
    if kind == "bow":
        bow = skia.Path()
        bow.moveTo(gx - 1, gy - 22)
        bow.quadTo(gx + 15, gy, gx - 1, gy + 22)
        c.drawPath(bow, stroke(LINE, 4.4))
        c.drawPath(bow, stroke((150, 96, 50), 2.4))
        pull = -13 if frame == 4 else 0
        c.drawPath(path([(gx - 1, gy - 22), (gx - 1 + pull, gy), (gx - 1, gy + 22)], False),
                   stroke((236, 230, 214), 0.9))
        if frame == 4:
            line(c, (gx - 14, gy), (gx + 14, gy), (196, 160, 110), 1.6)
        part(c, [(-13, gy - 8), (-7, gy - 10), (-2, gy + 10), (-8, gy + 12)], LEATHER)    # 화살통
        for i in (0, 3):
            line(c, (-11 + i, gy - 9), (-15 + i, gy - 19), (230, 226, 210), 1.4)
        return

    name = look["weapon"] if kind == "general" else "spear"
    angle = math.radians({4: -128, 5: 4}.get(frame, -68 + (4 if frame in (1, 3) else 0)))
    ux, uy = math.cos(angle), math.sin(angle)
    reach = {"sword": 34, "mace": 26, "axe": 30}.get(name, 46 if kind == "general" else 40)
    tip = (gx + ux * reach, gy + uy * reach)

    def at(along, side):
        return (tip[0] + ux * along - uy * side, tip[1] + uy * along + ux * side)

    if name == "sword":
        line(c, (gx - ux * 7, gy - uy * 7), (gx + ux * 4, gy + uy * 4), LEATHER, 3.6)
        part(c, [(gx + ux * 4 - uy * 3, gy + uy * 4 + ux * 3), at(-4, 3), at(8, 0), at(-4, -3),
                 (gx + ux * 4 + uy * 3, gy + uy * 4 - ux * 3)], STEEL, 0.9, (1.4, 0.7))
        line(c, (gx + ux * 4 - uy * 6, gy + uy * 4 + ux * 6), (gx + ux * 4 + uy * 6, gy + uy * 4 - ux * 6), GOLD, 2.4)
        return
    butt = (gx - ux * 22, gy - uy * 22)
    line(c, butt, tip, LINE, 4.4)
    line(c, butt, tip, WOOD, 2.4)
    for i in range(3):                                      # 붉은 술
        line(c, at(-4, 0), (tip[0] - ux * 6 - 5 + i * 4, tip[1] - uy * 6 + 9), (176, 36, 30), 1.6)
    if name == "guandao":
        part(c, [at(-5, -2), at(8, -8), at(24, -5), at(15, -1), at(17, 4), at(4, 8), at(-4, 4)], STEEL, 1,
             (1.45, 0.7))
        line(c, at(0, 1), at(17, -4), (245, 248, 255), 1.1, 200)
    elif name == "serpent":
        pts = [at(-2, 0), at(6, 4), at(11, -4), at(17, 3), at(24, 0)]
        c.drawPath(path(pts, False), stroke(LINE, 5))
        c.drawPath(path(pts, False), stroke(STEEL, 3))
    elif name == "halberd":
        part(c, [at(-2, -2.5), at(18, 0), at(-2, 2.5)], STEEL, 1, (1.45, 0.7))
        part(c, [at(-2, 3), at(7, 13), at(-9, 13), at(-5, 4)], STEEL, 1, (1.45, 0.7))
    elif name == "mace":
        ball(c, tip[0], tip[1], 7.5, 7.5, IRON)
        for i in range(6):
            a = i * math.tau / 6
            ball(c, tip[0] + math.cos(a) * 8, tip[1] + math.sin(a) * 8, 1.8, 1.8, STEEL, 0.6)
    elif name == "axe":
        part(c, [at(-7, 0), at(-2, 13), at(9, 11), at(6, 0), at(9, -5), at(-4, -4)], STEEL, 1, (1.45, 0.7))
    else:
        part(c, [at(-2, -3.6), at(13, 0), at(-2, 3.6)], STEEL, 0.9, (1.45, 0.7))


def _head(c, x, y, faction, back, look):
    cloth = CLOTH[faction]
    skin, helm = look["skin"], look["helm"]
    bc = look["beard_c"]
    part(c, [(x - 3, y + 4), (x + 3, y + 4), (x + 3.5, y + 10), (x - 3.5, y + 10)], shade(skin, 0.8), 0)
    if not back:
        ball(c, x, y, 6.4, 7.6, skin)
        if look["patch"]:
            line(c, (x - 6, y - 3), (x + 6, y + 1), LINE, 1.2)
            ball(c, x + 3.6, y - 0.4, 2.2, 2, (30, 24, 24), 0)
        else:
            ball(c, x + 3.6, y - 0.4, 1.0, 1.1, (26, 16, 14), 0)
        ball(c, x - 0.6, y - 0.4, 1.0, 1.1, (26, 16, 14), 0)
        line(c, (x - 2.6, y - 2.6), (x + 1, y - 2.0), bc, 1.3)
        line(c, (x + 2.4, y - 2.0), (x + 5.6, y - 2.8), bc, 1.3)
        line(c, (x + 2.4, y), (x + 3.4, y + 2.4), shade(skin, 0.66), 1.0)
        line(c, (x + 0.6, y + 4.4), (x + 4.4, y + 4.2), (110, 56, 46), 1.1)
        if look["beard"] == "long":
            part(c, [(x - 1, y + 4), (x + 6, y + 4), (x + 5, y + 13), (x + 3, y + 24), (x, y + 15),
                     (x - 2, y + 9)], bc, 0.8)
        elif look["beard"] == "bushy":
            part(c, [(x - 7, y), (x - 3, y + 5), (x + 2, y + 4), (x + 7, y + 2), (x + 8, y + 9),
                     (x + 4, y + 14), (x - 3, y + 13), (x - 8, y + 7)], bc, 0.8)
        elif look["beard"] == "short":
            part(c, [(x, y + 5), (x + 5, y + 5), (x + 3, y + 10)], bc, 0.8)
    else:
        ball(c, x, y, 6.4, 7.6, (32, 22, 20))

    metal = {"silver": STEEL, "lion": GOLD, "hero": GOLD, "crest": IRON, "general": (148, 112, 70),
             "soldier": (108, 104, 100)}.get(helm)
    if metal:
        if helm in ("general", "silver", "hero"):
            for i, (dx, dy) in enumerate(((-14, -10), (-17, -5), (-12, -13))):
                c.drawPath(path([(x, y - 11), (x - 7, y - 17 + i), (x + dx, y + dy)], False),
                           stroke((188, 40, 32) if helm != "silver" else (232, 232, 238), 3.2 - i * 0.6))
        if helm == "crest":
            part(c, [(x - 6, y - 8), (x - 3, y - 19), (x + 6, y - 17), (x + 6, y - 9)], cloth, 0.9)
        # 목가리개
        part(c, [(x - 7.6, y - 3), (x - 3, y - 2), (x - 4, y + 9), (x - 10, y + 7)], shade(metal, 0.78))
        if back:
            part(c, [(x - 8, y - 3), (x + 8, y - 3), (x + 9, y + 9), (x - 9, y + 9)], shade(metal, 0.8))
            line(c, (x - 8, y + 3), (x + 8, y + 3), shade(metal, 0.5), 1)
        brim = y - 3.6
        dome = [(x - 8, brim), (x - 7, y - 8.5), (x - 3, y - 11.5), (x + 3, y - 11.5), (x + 7, y - 8.5),
                (x + 8, brim)]
        part(c, dome, metal, 1.0, (1.45, 0.62))
        line(c, (x - 8, brim), (x + 8, brim), GOLD if helm != "soldier" else shade(metal, 0.5), 1.8)
        line(c, (x, y - 11.5), (x, y - 16), GOLD, 1.6)
        ball(c, x, y - 17, 2.0, 2.0, GOLD if helm != "soldier" else cloth, 0.8)
        if helm == "lion":
            for i in range(7):
                a = math.pi + i * math.pi / 6
                ball(c, x + math.cos(a) * 9, y - 3 + math.sin(a) * 9, 2.4, 2.4, (170, 100, 40), 0.7)
        if helm == "soldier":
            line(c, (x - 5, y - 7), (x + 5, y - 7), cloth, 2.4)
    elif helm in ("yellow", "scarf"):
        col = (214, 168, 46) if helm == "yellow" else (40, 108, 66)
        part(c, [(x - 7.6, y - 2), (x - 6.5, y - 9), (x - 1, y - 12.5), (x + 5, y - 10), (x + 7.6, y - 3.4),
                 (x - 1, y - 4.4), (x - 5, y + 1)], col)
        part(c, [(x - 6, y - 6), (x - 14, y + 2), (x - 11, y + 5), (x - 4, y - 2)], shade(col, 0.82))
    elif helm in ("band", "crown", "feather"):
        hair = bc if helm == "band" else (38, 26, 22)
        part(c, [(x - 7.4, y - 1), (x - 6, y - 8), (x, y - 10.5), (x + 6, y - 8), (x + 6.6, y - 4),
                 (x - 2, y - 5), (x - 5.5, y + 3)], hair)
        ball(c, x - 2, y - 11, 3.6, 3.6, hair)
        if helm == "crown":
            part(c, [(x - 5, y - 10), (x - 4, y - 17), (x - 1.5, y - 13), (x + 1, y - 18), (x + 3, y - 10)], GOLD)
        else:
            line(c, (x - 7, y - 5), (x + 7, y - 5.6), cloth, 2.8)
            line(c, (x - 7, y - 5), (x - 14, y - 1), cloth, 2.2)
        if helm == "feather":
            for dx, col in ((-9, (230, 228, 220)), (-3, (180, 40, 32))):
                part(c, [(x - 3, y - 11), (x + dx - 4, y - 26), (x + dx + 3, y - 22), (x + 1, y - 12)], col, 0.8)


# -------------------------------------------------------------------- 말
def _mounted(c, kind, faction, back, frame, look):
    horse = look["horse"] if kind == "general" else (108, 70, 46)
    if kind == "general":
        c.scale(MOUNT_SCALE, MOUNT_SCALE)
    shadow(c, 0, 0, 42, 15)
    gallop = [0, 1, 2, 3, 1, 3][frame]
    bob = (0, 2.5, 0, 2.5)[gallop]
    c.save()
    c.skew(0, -0.2 if back else 0.2)                     # 대각선으로 달리는 느낌
    mane = shade(horse, 0.45)

    def leg(hx, phase, near):
        a = (gallop + phase) % 4
        dx, lift = [(10, 0), (3, 7), (-9, 2), (-2, 0)][a]
        base = shade(horse, 1.0 if near else 0.66)
        knee = (hx + dx * 0.5 + (3 if hx < 0 else -1), -20 - lift * 0.6)
        hoof = (hx + dx, -3 - lift)
        limb(c, (hx, -36 - bob), knee, base, 10, 5.4)
        limb(c, knee, hoof, base, 5.4, 4)
        part(c, [(hoof[0] - 3, hoof[1] - 2), (hoof[0] + 3, hoof[1] - 2), (hoof[0] + 5, hoof[1] + 3),
                 (hoof[0] - 3.5, hoof[1] + 3)], (44, 32, 28), 0.8)

    leg(-17, 2, False)
    leg(17, 1, False)
    # 꼬리
    wave = (0, 4, 1, 5)[gallop]
    part(c, [(-25, -46 - bob), (-38, -42 - wave), (-46, -22 - wave), (-38, -26), (-36, -16 + wave), (-24, -34)],
         mane)
    # 몸통
    body = skia.Path()
    body.moveTo(-28, -42 - bob)
    body.cubicTo(-28, -56 - bob, -10, -53 - bob, 2, -50 - bob)
    body.cubicTo(12, -52 - bob, 28, -54 - bob, 29, -41 - bob)
    body.cubicTo(28, -28 - bob, 12, -27 - bob, 0, -29 - bob)
    body.cubicTo(-14, -26 - bob, -28, -29 - bob, -28, -42 - bob)
    body.close()
    c.drawPath(body, gradient((-20, -54), (14, -26), [shade(horse, 1.3), shade(horse, 0.56)]))
    c.drawPath(body, stroke(LINE, 1.2, 220))
    # 목과 머리
    part(c, [(12, -48 - bob), (27, -74 - bob), (36, -70 - bob), (29, -38 - bob)], horse)
    part(c, [(25, -76 - bob), (36, -76 - bob), (50, -61 - bob), (50, -55 - bob), (43, -54 - bob),
             (33, -62 - bob), (27, -66 - bob)], horse)
    for dx in (27, 32):
        part(c, [(dx, -75 - bob), (dx + 1, -85 - bob), (dx + 5, -75 - bob)], shade(horse, 0.9), 0.9)
    for i in range(6):
        x, y = 27 - i * 3.0, -76 - bob + i * 5.4
        part(c, [(x, y), (x - 10 - wave * 0.6, y + 2), (x - 4, y + 8)], mane, 0)
    ball(c, 36, -68 - bob, 1.7, 1.7, (14, 8, 8), 0)
    line(c, (33, -62 - bob), (46, -56 - bob), LEATHER, 1.6)
    line(c, (34, -63 - bob), (16, -52 - bob), LEATHER, 1.2)
    # 가슴걸이와 안장깔개
    trim = GOLD if kind == "general" else LEATHER
    line(c, (27, -48 - bob), (24, -32 - bob), trim, 2.6)
    cloth = CLOTH[faction]
    part(c, [(-17, -52 - bob), (10, -52 - bob), (13, -30 - bob), (-19, -30 - bob)], shade(cloth, 0.9))
    line(c, (-18.5, -33 - bob), (12.5, -33 - bob), trim, 2)
    for i in range(6):
        line(c, (-17 + i * 5.6, -30 - bob), (-17 + i * 5.6, -25 - bob), trim, 1.6)
    leg(-21, 0, True)
    leg(20, 3, True)
    c.restore()

    rider_y = -20 - bob
    c.save()
    c.translate(-2 + (5 if frame == 5 else 0), rider_y)
    _upper(c, kind, faction, back, frame, look, hip=-32)
    # 말 옆구리에 걸친 다리
    limb(c, (0, -31), (11, -18), (74, 58, 52), 9, 7)
    limb(c, (11, -18), (8, -2), (74, 58, 52), 7, 5)
    part(c, [(5, -8), (11, -8), (17, 2), (5, 2)], (50, 34, 28))
    c.restore()


_portraits = {}


def portrait(faction, size=132):
    """책사의 반신상. 촉-제갈량, 위-곽가, 오-노숙."""
    if (faction, size) not in _portraits:
        look = [_look("short", helm="scholar"), _look(helm="crown", skin=(232, 190, 160)),
                _look("long", helm="scholar", skin=(212, 160, 122))][faction]
        cloth = CLOTH[faction]

        def draw(c):
            c.scale(size / 132, size / 132)
            box = skia.Rect.MakeXYWH(4, 4, 124, 124)
            c.save()
            c.clipRRect(skia.RRect.MakeRectXY(box, 62, 62), True)
            c.drawRect(box, gradient((0, 0), (0, 132), [(64, 44, 52), (196, 120, 70)]))
            robe = (222, 226, 220) if faction == C.SHU else shade(cloth, 1.1)
            part(c, [(8, 132), (30, 94), (52, 84), (80, 84), (102, 94), (124, 132)], robe, 2)
            part(c, [(52, 84), (66, 112), (80, 84)], shade(cloth, 0.7), 1.6)
            c.save()
            c.translate(62, 60)
            c.scale(3.7, 3.7)
            _head(c, 0, 0, faction, False, look)
            if look["helm"] == "scholar":                  # 윤건
                part(c, [(-7.5, -4), (-6, -14), (3, -15), (7.6, -4.6), (0, -5.6)], (206, 212, 210), 0.6)
                line(c, (-7, -5.4), (7.4, -6), (48, 64, 84), 1.8)
            c.restore()
            if faction == C.SHU:                            # 백우선
                for i in range(-3, 4):
                    a = -math.pi / 2 + i * 0.22
                    line(c, (100, 120), (100 + math.cos(a) * 34, 120 + math.sin(a) * 34), LINE, 8)
                    line(c, (100, 120), (100 + math.cos(a) * 32, 120 + math.sin(a) * 32), (240, 240, 232), 5.6)
            c.restore()
            c.drawCircle(66, 66, 62, stroke(GOLD, 4))
            c.drawCircle(66, 66, 65, stroke(LINE, 2))

        _portraits[(faction, size)] = toon.render(size, size, draw)
    return _portraits[(faction, size)]


# ---------------------------------------------------------------- 서 있는 지물
def _prism(c, foot_w, foot_d, z0, z1, base, lines=0):
    """월드에서 foot_w x foot_d 인 직육면체. 원점이 바닥 중심. 보이는 두 옆면과 윗면을 그린다."""
    hw, hd = foot_w / 2, foot_d / 2

    def P(x, y, z):
        sx, sy = iso.project(x, y)
        return (sx, sy - z)

    left = [P(-hw, hd, z0), P(hw, hd, z0), P(hw, hd, z1), P(-hw, hd, z1)]
    right = [P(hw, hd, z0), P(hw, -hd, z0), P(hw, -hd, z1), P(hw, hd, z1)]
    top = [P(-hw, -hd, z1), P(hw, -hd, z1), P(hw, hd, z1), P(-hw, hd, z1)]
    part(c, left, base, 1.2, (1.12, 0.78))
    part(c, right, shade(base, 0.66), 1.2, (1.1, 0.75))
    part(c, top, shade(base, 1.22), 1.2, (1.1, 0.9))
    for i in range(1, lines + 1):                            # 벽돌 줄눈
        z = z0 + (z1 - z0) * i / (lines + 1)
        line(c, P(-hw, hd, z), P(hw, hd, z), shade(base, 0.55), 0.9, 170)
        line(c, P(hw, hd, z), P(hw, -hd, z), shade(base, 0.4), 0.9, 170)


def _hip_roof(c, w, d, z, height, base):
    """처마가 들린 우진각 기와지붕."""
    hw, hd = w / 2, d / 2

    def P(x, y, h):
        sx, sy = iso.project(x, y)
        return (sx, sy - h)

    nw, ne, se, sw = P(-hw, -hd, z + 7), P(hw, -hd, z + 7), P(hw, hd, z + 7), P(-hw, hd, z + 7)
    r0, r1 = P(-hw * 0.45, 0, z + height), P(hw * 0.45, 0, z + height)
    part(c, [nw, ne, r1, r0], shade(base, 0.8), 1.2)
    part(c, [nw, sw, r0], shade(base, 0.75), 1.2)
    for eave_a, eave_b, ridge_a, ridge_b, k in ((sw, se, r0, r1, 1.15), (se, ne, r1, r1, 0.72)):
        mid = ((eave_a[0] + eave_b[0]) / 2, (eave_a[1] + eave_b[1]) / 2 + 7)
        face = skia.Path()
        face.moveTo(*ridge_a)
        face.quadTo((ridge_a[0] + eave_a[0]) / 2, (ridge_a[1] + eave_a[1]) / 2 + 6, *eave_a)
        face.quadTo(*mid, *eave_b)
        face.quadTo((ridge_b[0] + eave_b[0]) / 2, (ridge_b[1] + eave_b[1]) / 2 + 6, *ridge_b)
        face.close()
        c.drawPath(face, gradient(ridge_a, eave_b, [shade(base, k * 1.2), shade(base, k * 0.66)]))
        for i in range(1, 12):
            t = i / 12
            top = (ridge_a[0] + (ridge_b[0] - ridge_a[0]) * t, ridge_a[1] + (ridge_b[1] - ridge_a[1]) * t)
            low = (eave_a[0] + (eave_b[0] - eave_a[0]) * t,
                   eave_a[1] + (eave_b[1] - eave_a[1]) * t + 14 * t * (1 - t))
            line(c, top, low, shade(base, k * 0.5), 1.3, 190)
        c.drawPath(face, stroke(LINE, 1.3, 220))
    line(c, r0, r1, LINE, 6)
    line(c, r0, r1, GOLD, 3.4)
    for p in (r0, r1):
        ball(c, p[0], p[1] - 3, 3.6, 5, GOLD)


def _wall(c, along_x):
    w, d = (52, 22) if along_x else (22, 52)
    stone = (146, 128, 108)
    _prism(c, w, d, 0, 30, stone, 2)
    for t in (-0.27, 0.27):                                  # 여장
        x, y = (w * t, 0) if along_x else (0, d * t)
        sx, sy = iso.project(x, y)
        c.save()
        c.translate(sx, sy)
        _prism(c, 17 if along_x else 20, 20 if along_x else 17, 30, 40, stone)
        c.restore()


def _tower(c, tile):
    _prism(c, 54, 54, 0, 54, (132, 116, 98), 4)
    _prism(c, 40, 40, 54, 78, (140, 46, 36))
    _hip_roof(c, 72, 72, 76, 38, tile)


def _keep(c, tile, levels):
    _prism(c, 168, 120, 0, 20, (150, 132, 112), 1)
    z = 20
    for i in range(levels):
        w, d = 132 - i * 30, 88 - i * 20
        _prism(c, w, d, z, z + 40, (146, 46, 36))
        for k in range(4):                                   # 창살
            x = -w / 2 + w * (k + 0.5) / 4
            sx, sy = iso.project(x, d / 2)
            line(c, (sx, sy - z - 6), (sx, sy - z - 32), (58, 22, 18), 7)
            line(c, (sx, sy - z - 8), (sx, sy - z - 30), (214, 164, 88), 1.4, 190)
        _hip_roof(c, w + 34, d + 34, z + 34, 34, tile)
        z += 58


def _tent(c, faction):
    shadow(c, 0, 0, 40, 18)
    cloth = (204, 188, 158)
    part(c, [(-34, 6), (-2, -44), (10, 18)], cloth)
    part(c, [(10, 18), (-2, -44), (38, 0)], shade(cloth, 0.7))
    part(c, [(-12, 12), (-2, -20), (4, 16)], (48, 32, 28))
    line(c, (-2, -44), (-2, -60), WOOD, 3)
    part(c, [(-2, -60), (16, -55), (-2, -49)], CLOTH[faction], 0.9)


def _banner(c, faction):
    shadow(c, 0, 0, 14, 6)
    line(c, (0, 0), (0, -92), LINE, 5)
    line(c, (0, 0), (0, -92), WOOD, 2.6)
    cloth = CLOTH[faction]
    part(c, [(1, -90), (24, -86), (22, -44), (27, -30), (1, -36)], cloth, 1.2)
    line(c, (4, -86), (4, -40), GOLD, 1.6)
    face = skia.Font(toon._face("fallback"), 19)
    label = C.FACTION_HANJA[faction]
    c.drawString(label, 13 - face.measureText(label) / 2, -57, face, fill((240, 224, 188)))
    ball(c, 0, -94, 3.4, 4.4, GOLD)


def _brazier(c):
    shadow(c, 0, 0, 15, 7)
    for dx in (-8, 8):
        line(c, (dx, 0), (dx * 0.4, -20), LINE, 4)
    ball(c, 0, -22, 11, 6, IRON)
    for h, w, col in ((30, 9, (224, 92, 24)), (22, 6, (250, 160, 36)), (13, 3.6, (255, 232, 150))):
        flame = skia.Path()
        flame.moveTo(-w, -24)
        flame.quadTo(-w * 0.8, -24 - h * 0.6, 1, -24 - h)
        flame.quadTo(w * 1.4, -24 - h * 0.4, w, -24)
        flame.close()
        c.drawPath(flame, fill(col))


def _tree(c, rng, pine):
    shadow(c, 8, 0, 36, 14, 95)
    line(c, (0, 0), (2, -30), LINE, 9)
    line(c, (0, 0), (2, -30), (94, 66, 46), 6)
    if pine:
        base = rng.choice([(44, 82, 56), (52, 92, 60), (40, 74, 60)])
        for i in range(5):
            w, y = 34 - i * 5.4, -20 - i * 15
            pts = [(-w, y)]
            pts += [(-w + k * w / 3, y + (6 if k % 2 else 0)) for k in range(1, 6)]
            pts += [(w, y), (1, y - 30)]
            part(c, pts, shade(base, 1 + i * 0.07), 0.9)
    else:
        base = rng.choice([(78, 112, 52), (98, 122, 54), (146, 106, 44), (168, 84, 48), (84, 106, 60)])
        if rng.random() < 0.08:
            base = (204, 126, 136)
        for _ in range(26):
            a, r = rng.random() * math.tau, rng.random()
            x, y = math.cos(a) * r * 30, -54 + math.sin(a) * r * 24
            ball(c, x, y, rng.uniform(9, 15), rng.uniform(8, 12), shade(base, 1.18 - (y + 54) / 90), 0)
        for _ in range(60):
            x, y = rng.uniform(-30, 26), rng.uniform(-76, -44)
            ball(c, x, y, 2.6, 1.8, shade(base, rng.uniform(1.15, 1.5)), 0)


def _rock(c, rng, big):
    s = rng.uniform(120, 180) if big else rng.uniform(16, 30)
    h = s * (rng.uniform(0.9, 1.3) if big else 0.8)
    shadow(c, s * 0.2, 0, s, s * 0.34, 90)
    stone = rng.choice([(118, 108, 106), (132, 116, 100), (102, 100, 108)])
    ridge = [(-s, 0)]
    for i in range(1, 6):
        x = -s + i * s / 3
        ridge.append((x + rng.uniform(-0.08, 0.08) * s,
                      -h * (1 - abs(x) / s * 0.8) * rng.uniform(0.72, 1.05)))
    ridge.append((s, 0))
    ridge.append((s * 0.4, s * 0.16))
    ridge.append((-s * 0.5, s * 0.14))
    part(c, ridge, stone, 1.4, (1.3, 0.55))
    for i in range(1, len(ridge) - 3):
        x, y = ridge[i]
        part(c, [(x, y), (x + s * 0.22, -h * 0.1), (x + s * 0.02, s * 0.05)], shade(stone, 0.7), 0)
        line(c, (x, y), (x - s * 0.1, y + h * 0.4), shade(stone, 1.35), 1.6, 150)
    if big:
        for _ in range(14):
            x = rng.uniform(-s * 0.8, s * 0.8)
            ball(c, x, rng.uniform(-h * 0.2, s * 0.08), rng.uniform(8, 16), rng.uniform(5, 9), (74, 94, 52), 0)


_prop_cache = {}


def _prop(key, size, origin, draw):
    if key not in _prop_cache:
        def paint(c):
            c.translate(*origin)
            draw(c)
        _prop_cache[key] = (toon.render(*size, paint), origin)
    return _prop_cache[key]


def links():
    out = [("luoyang", i) for i in ("hanzhong", "hefei", "jingzhou")]
    out += [("shu_capital", i) for i in ("luoyang", "hanzhong", "jingzhou")]
    out += [("wei_capital", i) for i in ("luoyang", "hanzhong", "hefei")]
    out += [("wu_capital", i) for i in ("luoyang", "hefei", "jingzhou")]
    pts = {p[0]: (p[2], p[3]) for p in C.POINTS}
    return [(pts[a], pts[b]) for a, b in out]


def _near(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - a[0] - dx * t, y - a[1] - dy * t)


def build_props():
    """서 있는 것들: (월드 x, 월드 y, 그림, 그림 속 발 위치). 인물과 함께 앞뒤 순서를 맞춰 그린다."""
    rng = random.Random(23)
    props = []

    def add(x, y, made):
        props.append((x, y, *made))

    walls = [_prop(("wall", a), (110, 110), (55, 76), lambda c, a=a: _wall(c, a)) for a in (True, False)]
    for spec in C.POINTS:
        _, _, x, y, r, owner, castle = spec
        hw, hh = r * 0.86, r * 0.86
        n = int((hw * 2) // 50)
        for i in range(n + 1):
            t = -hw + i * (hw * 2) / n
            if abs(t) > 70:                                   # 가운데는 성문
                add(x + t, y - hh, walls[0])
                add(x + t, y + hh, walls[0])
                add(x - hw, y + t, walls[1])
                add(x + hw, y + t, walls[1])
        tile = shade(CLOTH[owner], 0.72) if castle else (86, 76, 80)
        tower = _prop(("tower", tile), (170, 190), (85, 140), lambda c, t=tile: _tower(c, t))
        for cx in (x - hw, x + hw):
            for cy in (y - hh, y + hh):
                add(cx, cy, tower)
        levels = 3 if castle else 2
        keep = _prop(("keep", tile, levels), (360, 340), (180, 260), lambda c, t=tile, n=levels: _keep(c, t, n))
        add(x - r * 0.45, y - r * 0.45, keep)
        if castle:
            tent = _prop(("tent", owner), (100, 100), (48, 72), lambda c, f=owner: _tent(c, f))
            banner = _prop(("banner", owner), (60, 120), (14, 108), lambda c, f=owner: _banner(c, f))
            add(x + r * 0.5, y - r * 0.4, tent)
            add(x - r * 0.4, y + r * 0.5, tent)
            for t in (-95, 95):
                add(x + t, y + hh + 26, banner)
                add(x + hw + 26, y + t, banner)
        fire = _prop(("brazier",), (50, 70), (25, 62), _brazier)
        for t in (-55, 55):
            add(x + t, y + hh + 12, fire)
            add(x + hw + 12, y + t, fire)

    roads = links()

    def free(x, y, gap):
        return not (any(math.hypot(x - p[2], y - p[3]) < p[4] + gap for p in C.POINTS)
                    or any(_near(x, y, a, b) < 78 for a, b in roads)
                    or any(_near(x, y, r["a"], r["b"]) < C.RIVER_HALF_W + 46 for r in C.RIVERS))

    trees = [_prop(("tree", i), (130, 140), (58, 112), lambda c, i=i: _tree(c, random.Random(100 + i), i % 2 == 0))
             for i in range(10)]
    rocks = [_prop(("rock", i), (80, 70), (38, 48), lambda c, i=i: _rock(c, random.Random(200 + i), False))
             for i in range(4)]
    cliffs = [_prop(("cliff", i), (460, 340), (222, 270), lambda c, i=i: _rock(c, random.Random(300 + i), True))
              for i in range(5)]
    for _ in range(430):
        cx, cy = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
        for _ in range(rng.randint(2, 6)):
            x, y = cx + rng.randint(-100, 100), cy + rng.randint(-100, 100)
            if 0 < x < C.MAP_W and 0 < y < C.MAP_H and free(x, y, 130):
                add(x, y, rng.choice(trees))
    for _ in range(600):
        x, y = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
        if free(x, y, 90):
            add(x, y, rng.choice(rocks))
    for x in range(0, C.MAP_W + 1, 170):                     # 지도 가장자리의 산줄기
        for y in (rng.randint(-60, 10), C.MAP_H + rng.randint(-10, 60)):
            if free(x, y, 200):
                add(x, y, rng.choice(cliffs))
    for y in range(170, C.MAP_H, 170):
        for x in (rng.randint(-60, 10), C.MAP_W + rng.randint(-10, 60)):
            if free(x, y, 200):
                add(x, y, rng.choice(cliffs))
    return props


# ------------------------------------------------------------------ 땅
def iso_bounds():
    """투영한 지도 전체의 (왼쪽, 위, 너비, 높이)."""
    left = iso.project(0, C.MAP_H)[0]
    right = iso.project(C.MAP_W, 0)[0]
    bottom = iso.project(C.MAP_W, C.MAP_H)[1]
    return left, 0.0, int(right - left) + 1, int(bottom) + 1


def _draw_ground(c):
    """월드 좌표 그대로 그린다. 호출 쪽에서 등각 변환을 걸어 둔다."""
    rng = random.Random(7)
    c.drawRect(skia.Rect.MakeWH(C.MAP_W, C.MAP_H), fill((106, 108, 62)))

    def soft(x, y, r, col, alpha):
        paint = skia.Paint()                    # 흐림 필터는 큰 지도에서 너무 느려 원형 그라데이션을 쓴다
        paint.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r * 1.5,
                                                       [color(col, alpha), color(col, 0)]))
        c.drawCircle(x, y, r * 1.5, paint)

    for _ in range(900):
        soft(rng.randrange(C.MAP_W), rng.randrange(C.MAP_H), rng.randint(40, 150),
             rng.choice([(82, 92, 50), (128, 124, 70), (140, 116, 72), (92, 106, 58)]), 150)
    for _ in range(26000):
        x, y = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
        col = rng.choice([(70, 84, 40), (150, 146, 80), (92, 108, 50), (172, 158, 96)])
        c.drawLine(x, y, x - rng.randint(4, 9), y - rng.randint(4, 9), stroke(col, 1.6, 200))

    roads = links()
    for width, col, alpha in ((96, (110, 84, 56), 120), (74, (152, 122, 82), 255), (44, (170, 140, 98), 190)):
        for a, b in roads:
            c.drawLine(*a, *b, stroke(col, width, alpha))
    for _ in range(14000):
        a, b = rng.choice(roads)
        t = rng.random()
        x = a[0] + (b[0] - a[0]) * t + rng.uniform(-36, 36)
        y = a[1] + (b[1] - a[1]) * t + rng.uniform(-36, 36)
        c.drawCircle(x, y, rng.uniform(1, 3.6),
                     fill(rng.choice([(96, 74, 52), (194, 166, 122), (126, 100, 70)]), 190))

    for river in C.RIVERS:
        a, b = river["a"], river["b"]
        (nx, ny), (tx, ty) = river["n"], river["t"]
        for width, col in ((C.RIVER_HALF_W * 2 + 44, (108, 88, 62)), (C.RIVER_HALF_W * 2 + 20, (78, 66, 52)),
                           (C.RIVER_HALF_W * 2, (54, 104, 118)), (C.RIVER_HALF_W * 1.3, (40, 82, 108)),
                           (C.RIVER_HALF_W * 0.6, (30, 62, 96))):
            c.drawLine(*a, *b, stroke(col, width))
        for _ in range(240):
            along = rng.uniform(-C.RIVER_HALF_LEN, C.RIVER_HALF_LEN)
            across = rng.uniform(-46, 46)
            x = river["mid"][0] + tx * along + nx * across
            y = river["mid"][1] + ty * along + ny * across
            length = rng.uniform(6, 26)
            c.drawLine(x, y, x + tx * length, y + ty * length,
                       stroke(rng.choice([(196, 222, 220), (250, 196, 140), (120, 166, 180)]), 2.2, 160))
        c.save()
        c.translate(*river["mid"])
        c.rotate(math.degrees(math.atan2(ny, nx)))
        length = C.RIVER_HALF_W + 40
        half = C.BRIDGE_HALF_W
        c.drawRect(skia.Rect.MakeXYWH(-length + 8, -half + 16, length * 2, half * 2), fill((12, 10, 22), 110))
        x = -length
        while x < length - 2:
            plank = shade((128, 92, 62), rng.uniform(0.82, 1.14))
            c.drawRect(skia.Rect.MakeXYWH(x, -half, 14, half * 2), fill(plank))
            c.drawRect(skia.Rect.MakeXYWH(x, -half, 14, half * 2), stroke((52, 34, 24), 1.6))
            x += 14
        for side in (-half, half):
            c.drawLine(-length, side, length, side, stroke((56, 34, 24), 12))
            c.drawLine(-length, side - 2, length, side - 2, stroke((150, 62, 44), 5))
            for px in range(-int(length), int(length) + 1, 38):
                c.drawCircle(px, side, 9, fill((74, 42, 30)))
                c.drawCircle(px - 2, side - 2, 4.5, fill((214, 166, 92)))
        c.restore()

    for spec in C.POINTS:
        _, _, x, y, r, owner, castle = spec
        half = r * 0.86
        court = skia.Rect.MakeXYWH(x - half, y - half, half * 2, half * 2)
        soft(x, y, half * 1.3, (90, 72, 50), 170)
        c.drawRect(court, fill((150, 132, 108)))
        gy = y - half
        row = 0
        while gy < y + half - 4:
            gx = x - half - (row % 2) * 22
            while gx < x + half - 4:
                rect = skia.Rect.MakeLTRB(max(gx, x - half), gy, min(gx + 42, x + half), min(gy + 30, y + half))
                c.drawRect(rect, fill(shade((158, 140, 116), rng.uniform(0.86, 1.1))))
                c.drawRect(rect, stroke((98, 82, 66), 1.4))
                gx += 44
            gy += 32
            row += 1
        c.drawRect(court, stroke((74, 58, 46), 8))
        c.drawCircle(x, y, 46, stroke((176, 132, 78), 5, 170))
        c.drawCircle(x, y, 30, stroke((176, 132, 78), 2.5, 150))


def build_ground():
    left, top, width, height = iso_bounds()
    surface = skia.Surface(width, height)
    canvas = surface.getCanvas()
    canvas.clear(color((52, 40, 46)))
    a = iso.project(1, 0)
    b = iso.project(0, 1)
    canvas.concat(skia.Matrix.MakeAll(a[0], b[0], -left, a[1], b[1], -top, 0, 0, 1))
    _draw_ground(canvas)
    return toon.to_pygame(surface).convert()


# ------------------------------------------------------------------ 시작 화면
def title_backdrop(w, h):
    """노을 진 전장: 산, 적의 대군, 앞에 선 세 장수."""
    rng = random.Random(11)

    def draw(c):
        c.drawRect(skia.Rect.MakeWH(w, h),
                   gradient((0, 0), (0, h), [(38, 34, 68), (168, 72, 62), (246, 166, 84)]))
        glow = skia.Paint(AntiAlias=True)
        glow.setShader(skia.GradientShader.MakeRadial(skia.Point(w * 0.5, h * 0.6), 330,
                                                      [color((255, 232, 170)), color((255, 170, 90), 0)]))
        c.drawCircle(w * 0.5, h * 0.6, 330, glow)
        for base, size, col in ((0.66, 250, (112, 70, 92)), (0.72, 170, (76, 48, 68)), (0.78, 100, (50, 32, 46))):
            pts = [(-20, h)]
            x = -20
            while x < w + 90:
                pts.append((x, h * base - rng.random() * size))
                x += rng.randint(46, 96)
            part(c, pts + [(w + 20, h)], col, 0)
        part(c, [(0, h), (0, h * 0.78), (w * 0.4, h * 0.8), (w, h * 0.77), (w, h)], (64, 44, 38), 0)
        for row, scale in ((0, 0.55), (1, 0.72), (2, 0.92)):          # 뒤쪽 대군
            y = h * (0.8 + row * 0.05)
            x = rng.randint(0, 30)
            while x < w:
                c.save()
                c.translate(x, y + rng.randint(-8, 8))
                c.scale(scale if x < w / 2 else -scale, scale)
                faction = rng.choice([C.SHU, C.WEI, C.WU])
                draw_unit(c, "spear", faction, False, rng.randrange(4), HERO)
                c.restore()
                x += rng.randint(26, 54)
        c.drawRect(skia.Rect.MakeWH(w, h), gradient((0, h * 0.7), (0, h), [(40, 20, 30), (20, 10, 16)], 90))
        for faction, x, sgn, scale, name, frame in ((C.SHU, 150, 1, 2.3, "관우", 0),
                                                    (C.WEI, w - 250, -1, 1.9, "하후돈", 1),
                                                    (C.WU, w - 100, -1, 2.3, "주유", 0)):
            c.save()
            c.translate(x, h - 16)
            c.scale(scale * sgn, scale)
            draw_unit(c, "general", faction, False, frame, LOOKS[name])
            c.restore()
        for _ in range(260):                                           # 흩날리는 불씨
            x, y = rng.randrange(w), rng.randrange(int(h * 0.35), h)
            c.drawLine(x, y, x + rng.randint(2, 9), y - rng.randint(1, 6),
                       stroke((255, rng.randint(150, 220), 90), rng.uniform(1, 2.4), rng.randint(80, 220)))

    surface = skia.Surface(w, h)
    draw(surface.getCanvas())
    return toon.to_pygame(surface).convert()
