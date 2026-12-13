"""이미지 파일 없이 코드로 그리는 병사, 지형, 성채."""

import math
import os
import random

import pygame

from . import config as C

_fonts = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        name = "malgunbd.ttf" if bold else "malgun.ttf"
        path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.exists(path):
            _fonts[key] = pygame.font.Font(path, size)
        else:
            _fonts[key] = pygame.font.SysFont(
                "malgungothic,applegothic,nanumgothic,notosanscjkkr", size, bold=bold)
    return _fonts[key]


def text(surface, value, pos, size=16, color=(240, 232, 210), bold=False,
         anchor="topleft", outline=(20, 14, 10)):
    f = font(size, bold)
    img = f.render(value, True, color)
    rect = img.get_rect(**{anchor: pos})
    if outline:
        edge = f.render(value, True, outline)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 2)):
            surface.blit(edge, rect.move(dx, dy))
    surface.blit(img, rect)
    return rect


def shade(color, k):
    return tuple(max(0, min(255, int(c * k))) for c in color[:3])


# -------------------------------------------------------------------- 병사
_sprites = {}
S = 3                      # 크게 그린 뒤 줄여서 외곽선을 부드럽게 한다
SPRITE_W, SPRITE_H = 76, 76
FOOT = (38, 62)            # 스프라이트 안에서 발이 놓이는 위치


def sprite(kind, faction, face, frame, attacking):
    key = (kind, faction, face, frame, attacking)
    if key not in _sprites:
        big = pygame.Surface((SPRITE_W * S, SPRITE_H * S), pygame.SRCALPHA)
        _draw_unit(big, kind, faction, frame, attacking)
        img = pygame.transform.smoothscale(big, (SPRITE_W, SPRITE_H))
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _sprites[key] = img
    return _sprites[key]


def _draw_unit(s, kind, faction, frame, attacking):
    cloth = C.FACTION_COLORS[faction]
    dark = shade(cloth, 0.6)
    light = shade(cloth, 1.35)
    skin, steel, wood = (232, 190, 150), (196, 200, 208), (122, 84, 48)
    ink = (28, 20, 16)

    def P(x, y):
        return (int(x * S), int(y * S))

    def line(color, a, b, w):
        pygame.draw.line(s, color, P(*a), P(*b), int(w * S))

    def poly(color, pts, w=0):
        pygame.draw.polygon(s, color, [P(*p) for p in pts], int(w * S))

    def circle(color, c, r, w=0):
        pygame.draw.circle(s, color, P(*c), int(r * S), int(w * S))

    def ellipse(color, x, y, w, h):
        pygame.draw.ellipse(s, color, (x * S, y * S, w * S, h * S))

    fx, fy = FOOT
    mounted = kind in ("cav", "general")
    lunge = 4 if attacking else 0
    bob = 1 if frame else 0

    if mounted:
        ellipse((0, 0, 0, 70), fx - 20, fy - 5, 40, 11)
        horse = (92, 56, 34) if kind == "cav" else (222, 214, 196) if faction == C.BLUE else (132, 40, 26)
        mane = shade(horse, 0.5)
        swing = 4 if frame else -2
        for hx, sgn in ((fx - 12, 1), (fx - 7, -1), (fx + 8, 1), (fx + 13, -1)):
            line(shade(horse, 0.7), (hx, fy - 13), (hx + swing * sgn * 0.7, fy - 1), 3.2)
            line(ink, (hx + swing * sgn * 0.7, fy - 2), (hx + swing * sgn * 0.7, fy), 3.6)
        ellipse(ink, fx - 17, fy - 26, 33, 18)
        ellipse(horse, fx - 16, fy - 25, 31, 16)
        poly(horse, [(fx + 7, fy - 21), (fx + 16, fy - 37), (fx + 24, fy - 33), (fx + 16, fy - 14)])
        poly(horse, [(fx + 16, fy - 38), (fx + 29, fy - 30), (fx + 26, fy - 26), (fx + 15, fy - 30)])
        poly(mane, [(fx + 17, fy - 39), (fx + 19, fy - 45), (fx + 22, fy - 37)])
        line(mane, (fx + 15, fy - 36), (fx + 8, fy - 22), 3.5)
        line(mane, (fx - 15, fy - 20), (fx - 24, fy - 9 - bob), 4)
        circle(ink, (fx + 21, fy - 34), 1.3)
        # 안장깔개
        poly(dark, [(fx - 9, fy - 24), (fx + 7, fy - 24), (fx + 6, fy - 12), (fx - 10, fy - 12)])
        line((224, 182, 72), (fx - 9, fy - 13), (fx + 6, fy - 13), 1.5)
        base = fy - 22 - bob
    else:
        ellipse((0, 0, 0, 70), fx - 11, fy - 4, 22, 8)
        step = 4 if frame else -1
        line(ink, (fx - 3, fy - 12), (fx - 3 - step, fy - 1), 4)
        line(ink, (fx + 3, fy - 12), (fx + 3 + step, fy - 1), 4)
        base = fy - 9 - bob

    if kind == "general":
        sway = 3 if frame else 0
        poly(shade(cloth, 0.85), [(fx - 3, base - 20), (fx - 22 - sway, base - 5),
                                  (fx - 17, base + 2), (fx + 1, base - 3)])

    # 몸통과 갑옷
    bx = fx - 1 + (lunge * 0.5)
    poly(ink, [(bx - 8, base), (bx - 7, base - 17), (bx + 7, base - 17), (bx + 8, base)])
    poly(cloth, [(bx - 7, base - 1), (bx - 6, base - 16), (bx + 6, base - 16), (bx + 7, base - 1)])
    armor = (206, 164, 66) if kind == "general" else (110, 106, 104)
    poly(armor, [(bx - 5, base - 15), (bx + 5, base - 15), (bx + 4, base - 6), (bx - 4, base - 6)])
    for dy in (12, 9):
        line(shade(armor, 0.65), (bx - 5, base - dy), (bx + 5, base - dy), 0.8)
    line(dark, (bx - 7, base - 5), (bx + 7, base - 5), 2)

    # 머리와 투구
    head = (bx + 1, base - 22)
    circle(ink, head, 6.6)
    circle(skin, head, 5.6)
    circle(ink, (head[0] + 3, head[1]), 0.9)
    helm = armor if kind == "general" else shade(cloth, 0.8)
    poly(helm, [(head[0] - 7, head[1] - 1), (head[0] - 4, head[1] - 8), (head[0] + 1, head[1] - 10),
                (head[0] + 6, head[1] - 6), (head[0] + 7, head[1] - 2)])
    if kind == "general":
        line((230, 60, 40), (head[0], head[1] - 10), (head[0] - 9, head[1] - 17 + bob), 3)
        line((250, 200, 80), (head[0], head[1] - 9), (head[0] + 1, head[1] - 15), 1.6)
        line(ink, (head[0] + 1, head[1] + 4), (head[0] + 3, head[1] + 9), 2)
    else:
        circle(light, (head[0], head[1] - 10), 1.8)

    hand = (bx + 6 + lunge, base - 10)
    if kind == "spear":
        if attacking:
            line(wood, (hand[0] - 14, hand[1]), (hand[0] + 17, hand[1]), 2.2)
            poly(steel, [(hand[0] + 16, hand[1] - 3), (hand[0] + 25, hand[1]), (hand[0] + 16, hand[1] + 3)])
        else:
            line(wood, (hand[0] - 2, hand[1] + 9), (hand[0] + 4, hand[1] - 27), 2.2)
            poly(steel, [(hand[0] + 1.5, hand[1] - 26), (hand[0] + 5, hand[1] - 36),
                         (hand[0] + 7, hand[1] - 25)])
            circle((220, 50, 40), (hand[0] + 3.5, hand[1] - 24), 2.2)
        circle(ink, (bx + 5, base - 8), 7)          # 방패
        circle(dark, (bx + 5, base - 8), 6)
        circle((224, 182, 72), (bx + 5, base - 8), 2)
    elif kind == "bow":
        rect = pygame.Rect((hand[0] - 7) * S, (hand[1] - 15) * S, 14 * S, 26 * S)
        pygame.draw.arc(s, wood, rect, -math.pi / 2, math.pi / 2, int(2.4 * S))
        pull = -5 if attacking else 0
        line((230, 225, 210), (hand[0], hand[1] - 15), (hand[0] + pull, hand[1] - 2), 0.8)
        line((230, 225, 210), (hand[0] + pull, hand[1] - 2), (hand[0], hand[1] + 11), 0.8)
        line(wood, (bx - 7, base - 8), (bx - 11, base - 22), 4)     # 화살통
        line((230, 225, 210), (bx - 11, base - 22), (bx - 13, base - 27), 2)
    else:
        long = kind == "general"
        tip = (hand[0] + (26 if long else 20), hand[1] - (2 if attacking else (24 if long else 20)))
        line(wood, (hand[0] - 9, hand[1] + (1 if attacking else 9)), tip, 2.6 if long else 2.2)
        if long:                                     # 월도
            poly(ink, [(tip[0] - 4, tip[1] - 1), (tip[0] + 11, tip[1] - 13), (tip[0] + 9, tip[1] - 1),
                       (tip[0] + 2, tip[1] + 6)])
            poly(steel, [(tip[0] - 2, tip[1] - 1), (tip[0] + 9, tip[1] - 11), (tip[0] + 7, tip[1] - 1),
                         (tip[0] + 2, tip[1] + 4)])
            circle((220, 50, 40), tip, 2.6)
        else:
            poly(steel, [(tip[0] - 2, tip[1] - 3), (tip[0] + 6, tip[1] - 6), (tip[0] + 2, tip[1] + 2)])
    circle(skin, hand, 2.2)


# -------------------------------------------------------------------- 지형
def build_map():
    """전장 전체를 한 번만 그려 둔다."""
    rng = random.Random(7)
    surf = pygame.Surface((C.MAP_W, C.MAP_H)).convert()
    surf.fill((108, 128, 70))
    patch = pygame.Surface((C.MAP_W, C.MAP_H), pygame.SRCALPHA)
    tones = [(92, 116, 60), (124, 142, 76), (138, 138, 82), (100, 122, 66)]
    for _ in range(2600):
        w, h = rng.randint(40, 190), rng.randint(24, 90)
        pygame.draw.ellipse(patch, (*rng.choice(tones), 70),
                            (rng.randint(-60, C.MAP_W), rng.randint(-40, C.MAP_H), w, h))
    surf.blit(patch, (0, 0))
    for _ in range(15000):
        x, y = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
        col = rng.choice([(76, 100, 48), (150, 164, 90), (88, 108, 56)])
        for dx in (-3, 0, 3):
            pygame.draw.line(surf, col, (x, y), (x + dx, y - rng.randint(3, 7)), 1)

    # 길
    pts = {p[0]: (p[2], p[3]) for p in C.POINTS}
    roads = []
    for home, b_near, b_far in (("blue_castle", 0, 1), ("red_castle", 1, 0)):
        for lane, by in zip(("north", "center", "south"), C.BRIDGES_Y):
            near, far = C.RIVERS_X[b_near], C.RIVERS_X[b_far]
            roads.append([pts[home], (near, by), pts[lane]])
    roads.append([pts["north"], pts["center"], pts["south"]])
    for width, color in ((62, (132, 114, 72)), (48, (164, 140, 92))):
        for road in roads:
            for (ax, ay), (bx, by) in zip(road, road[1:]):
                n = int(math.hypot(bx - ax, by - ay) / 14) + 1
                for i in range(n + 1):
                    t = i / n
                    wob = math.sin(t * math.pi * 3) * 16
                    pygame.draw.circle(surf, color, (int(ax + (bx - ax) * t),
                                                     int(ay + (by - ay) * t + wob * (bx != ax))),
                                       width // 2)
    for _ in range(9000):
        x, y = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
        r, g, b = surf.get_at((x, y))[:3]
        if r > 150 and g < 150:
            pygame.draw.circle(surf, shade((r, g, b), rng.choice([0.82, 1.14])), (x, y), rng.randint(1, 3))

    # 강과 다리
    for rx in C.RIVERS_X:
        for half, color in ((C.RIVER_HALF_W + 14, (150, 134, 94)), (C.RIVER_HALF_W, (64, 112, 140)),
                            (C.RIVER_HALF_W - 18, (52, 96, 130))):
            left, right = [], []
            for y in range(-20, C.MAP_H + 21, 20):
                wob = math.sin(y / 90 + rx) * 7
                left.append((rx - half + wob, y))
                right.append((rx + half + wob, y))
            pygame.draw.polygon(surf, color, left + right[::-1])
        for _ in range(420):
            x, y = rx + rng.randint(-40, 30), rng.randrange(C.MAP_H)
            pygame.draw.arc(surf, (134, 176, 190), (x, y, rng.randint(12, 26), 8), 0.3, 2.8, 1)
        for by in C.BRIDGES_Y:
            rect = pygame.Rect(rx - C.RIVER_HALF_W - 30, by - C.BRIDGE_HALF_H, (C.RIVER_HALF_W + 30) * 2,
                               C.BRIDGE_HALF_H * 2)
            pygame.draw.rect(surf, (74, 50, 32), rect.inflate(6, 10), border_radius=4)
            for x in range(rect.left, rect.right, 16):
                pygame.draw.rect(surf, rng.choice([(146, 108, 68), (132, 96, 60), (156, 118, 74)]),
                                 (x, rect.top, 14, rect.height))
            for y in (rect.top, rect.bottom):
                pygame.draw.line(surf, (60, 40, 26), (rect.left, y), (rect.right, y), 9)
                for x in range(rect.left, rect.right + 1, 34):
                    pygame.draw.circle(surf, (178, 138, 90), (x, y), 7)

    for spec in C.POINTS:
        _draw_fort(surf, rng, spec)

    # 숲과 산 (길, 강, 거점은 비워 둔다)
    def free(x, y):
        if any(abs(x - rx) < 110 for rx in C.RIVERS_X):
            return False
        if any(math.hypot(x - p[2], y - p[3]) < p[4] + 90 for p in C.POINTS):
            return False
        r, g, _ = surf.get_at((max(0, min(C.MAP_W - 1, x)), max(0, min(C.MAP_H - 1, y))))[:3]
        return g > r

    trees = []
    for _ in range(170):
        cx, cy = rng.randrange(C.MAP_W), rng.randrange(C.MAP_H)
        for _ in range(rng.randint(2, 8)):
            x, y = cx + rng.randint(-80, 80), cy + rng.randint(-55, 55)
            if free(x, y):
                trees.append((y, x, rng.randint(15, 27)))
    for x in range(0, C.MAP_W, 120):
        for edge in (30, C.MAP_H + 25):
            if all(abs(x - rx) > 180 for rx in C.RIVERS_X):
                _mountain(surf, x + rng.randint(-30, 30), edge + rng.randint(-20, 10),
                          rng.randint(80, 130), rng)
    for y, x, r in sorted(trees):
        pygame.draw.ellipse(surf, (70, 90, 46), (x - r, y - 6, r * 2.3, r))
        pygame.draw.rect(surf, (92, 62, 40), (x - 3, y - 14, 7, 16))
        pine = rng.random() < 0.45
        if pine:
            for i in range(3):
                w, top = r * (1.15 - i * 0.22), y - 16 - i * r * 0.55
                pygame.draw.polygon(surf, shade((44, 84, 52), 1 + i * 0.14),
                                    [(x - w, top), (x + w, top), (x, top - r * 1.1)])
        else:
            blossom = rng.random() < 0.08
            base = (196, 124, 130) if blossom else (58, 96, 46)
            for dx, dy, k in ((-0.5, -1.1, 0.85), (0.5, -1.2, 0.95), (0, -1.7, 1.12)):
                pygame.draw.circle(surf, shade(base, k), (int(x + dx * r), int(y + dy * r)), int(r * 0.8))
    return surf


def _mountain(surf, x, y, size, rng):
    pygame.draw.polygon(surf, (92, 96, 84), [(x - size, y), (x - size * 0.25, y - size * 0.8),
                                             (x, y - size * 0.62), (x + size * 0.2, y - size),
                                             (x + size, y)])
    pygame.draw.polygon(surf, (122, 124, 110), [(x + size * 0.2, y - size), (x + size, y),
                                                (x + size * 0.25, y)])
    pygame.draw.polygon(surf, (214, 214, 204), [(x + size * 0.2, y - size),
                                                (x + size * 0.38, y - size * 0.76),
                                                (x + size * 0.18, y - size * 0.82),
                                                (x + size * 0.06, y - size * 0.72)])


def roof(surf, cx, y, w, h, color):
    """처마 끝이 올라간 기와지붕."""
    pts = [(cx - w / 2 - 12, y - 6), (cx - w / 2 + 4, y), (cx + w / 2 - 4, y), (cx + w / 2 + 12, y - 6),
           (cx + w / 4, y - h), (cx - w / 4, y - h)]
    pygame.draw.polygon(surf, color, pts)
    pygame.draw.polygon(surf, shade(color, 0.55), pts, 2)
    for i in range(-3, 4):
        pygame.draw.line(surf, shade(color, 0.72), (cx + i * w / 14, y - h + 3), (cx + i * w / 8, y - 2), 2)
    pygame.draw.line(surf, (214, 176, 80), (cx - w / 4, y - h), (cx + w / 4, y - h), 4)


def _draw_fort(surf, rng, spec):
    _, _, x, y, r, owner, castle = spec
    half_w, half_h = int(r * 0.9), int(r * 0.72)
    court = pygame.Rect(x - half_w, y - half_h, half_w * 2, half_h * 2)
    pygame.draw.rect(surf, (160, 146, 112), court, border_radius=18)
    for gx in range(court.left + 8, court.right - 20, 34):
        for gy in range(court.top + 8, court.bottom - 16, 26):
            pygame.draw.rect(surf, shade((164, 150, 116), rng.uniform(0.9, 1.08)),
                             (gx + (gy % 52) // 3, gy, 30, 22), border_radius=4)

    stone = (138, 128, 112)

    def wall(ax, ay, bx, by):
        rect = pygame.Rect(min(ax, bx), min(ay, by), abs(bx - ax) or 26, abs(by - ay) or 26)
        pygame.draw.rect(surf, (70, 64, 54), rect.move(5, 9))
        pygame.draw.rect(surf, stone, rect)
        pygame.draw.rect(surf, (84, 76, 66), rect, 2)
        if rect.width > rect.height:
            for bxx in range(rect.left, rect.right - 10, 22):
                pygame.draw.rect(surf, (166, 156, 136), (bxx + 3, rect.top - 9, 13, 11))
        else:
            for byy in range(rect.top, rect.bottom - 10, 22):
                pygame.draw.rect(surf, (166, 156, 136), (rect.left - 4, byy + 3, 11, 13))

    gate = 85
    for yy in (court.top, court.bottom - 26):
        wall(court.left, yy, x - gate, yy)
        wall(x + gate, yy, court.right, yy)
    for xx in (court.left, court.right - 26):
        wall(xx, court.top, xx, y - gate)
        wall(xx, y + gate, xx, court.bottom)

    tile = (64, 76, 96) if castle else (92, 74, 62)
    for tx in (court.left + 13, court.right - 13):
        for ty in (court.top + 13, court.bottom - 13):
            pygame.draw.rect(surf, (118, 108, 94), (tx - 26, ty - 26, 52, 52))
            pygame.draw.rect(surf, (146, 46, 36), (tx - 18, ty - 46, 36, 24))
            roof(surf, tx, ty - 44, 56, 26, tile)

    # 누각
    top = y - half_h + 62
    levels = 3 if castle else 2
    base_w = 150 if castle else 104
    pygame.draw.rect(surf, (120, 112, 98), (x - base_w / 2 - 14, top + 8, base_w + 28, 26))
    for i in range(levels):
        w = base_w - i * 30
        by = top - i * 46
        pygame.draw.rect(surf, (150, 50, 38), (x - w / 2 + 8, by - 22, w - 16, 32))
        for k in range(4):
            pygame.draw.rect(surf, (58, 26, 20), (x - w / 2 + 16 + k * (w - 40) / 3, by - 16, 8, 24))
        roof(surf, x, by - 20, w + 12, 28, tile)


# ------------------------------------------------------------------ 시작 화면
def title_backdrop(w, h):
    rng = random.Random(11)
    s = pygame.Surface((w, h)).convert()
    stops = [(0.0, (24, 26, 58)), (0.45, (132, 62, 72)), (0.68, (232, 134, 72)), (1.0, (248, 190, 110))]
    for y in range(h):
        t = y / h
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                k = (t - a) / (b - a)
                pygame.draw.line(s, [ca[i] + (cb[i] - ca[i]) * k for i in range(3)], (0, y), (w, y))
    pygame.draw.circle(s, (255, 214, 140), (int(w * 0.72), int(h * 0.56)), 72)
    for base, amp, color in ((0.62, 110, (112, 66, 86)), (0.71, 90, (78, 46, 66)), (0.81, 60, (48, 30, 44))):
        pts = [(0, h)]
        x = 0
        while x <= w + 80:
            pts.append((x, h * base - rng.random() * amp))
            x += rng.randint(50, 100)
        pygame.draw.polygon(s, color, pts + [(w, h)])
    dark = (20, 12, 18)
    pygame.draw.polygon(s, dark, [(0, h), (0, h * 0.86), (w * 0.3, h * 0.9), (w * 0.62, h * 0.87),
                                  (w, h * 0.92), (w, h)])
    for _ in range(230):
        x, y = rng.randrange(w), int(h * 0.91 + rng.random() * h * 0.07)
        pygame.draw.circle(s, dark, (x, y - 24), 6)
        pygame.draw.rect(s, dark, (x - 7, y - 20, 14, 24))
        pygame.draw.line(s, dark, (x + 8, y), (x + 14, y - 62), 2)
    for i, x in enumerate((70, 190, 300, w - 300, w - 185, w - 75)):
        top = int(h * (0.6 + (i % 3) * 0.05))
        color = C.FACTION_COLORS[0 if x < w / 2 else 1]
        pygame.draw.line(s, dark, (x, h), (x, top), 6)
        sgn = 1 if x < w / 2 else -1
        pygame.draw.polygon(s, shade(color, 0.8), [(x, top), (x + sgn * 62, top + 14), (x + sgn * 48, top + 42),
                                                  (x + sgn * 66, top + 76), (x, top + 92)])
        pygame.draw.circle(s, (224, 182, 72), (x, top), 6)
    return s
