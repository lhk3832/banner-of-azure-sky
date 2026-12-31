"""일대일 승부 장면: 화면이 바뀌고 두 장수만 겨루며, 나머지 병사들은 양쪽에서 응원한다.

전장의 모양은 전쟁마다 다르다 (적벽은 사슬로 묶은 배와 육지를 잇는 잔교 위). 그림만 그린다.
"""

import math
import random

import pygame

from . import art
from . import cinema
from . import config as C
from .pixel import CREAM, GOLD, H, INK, MUTED, W, button, gradient, panel, shade, text

GY = 282                                          # 두 장수가 선 발밑 높이
LEFT_X, RIGHT_X = 215, 425
SCALE = 5

SKIES = {"day": ((30, 74, 156), (214, 232, 244), 1.0), "dusk": ((64, 36, 96), (250, 170, 96), 0.82),
         "night": ((8, 12, 36), (70, 56, 84), 0.42)}
TIMES = {"yellow": "dusk", "xuzhou": "dusk", "guandu": "dusk", "changban": "dusk", "chibi": "night",
         "bowang": "night", "xinye": "night", "wancheng": "night", "yiling": "dusk"}
LANDS = {"plain": ((84, 124, 78), (96, 128, 176), 60), "mountain": ((104, 112, 88), (126, 132, 150), 110),
         "river": ((84, 124, 78), (104, 132, 176), 56), "lake": ((84, 124, 78), (104, 136, 180), 50),
         "autumn": ((154, 126, 74), (160, 124, 112), 64), "forest": ((62, 104, 66), (82, 114, 124), 76),
         "steppe": ((158, 144, 92), (166, 152, 150), 40)}
GATES = {"sishui", "hulao", "chengdu", "hefei", "yecheng", "xiapi", "yangping", "hanzhong", "dingjun", "wancheng",
         "fancheng", "jingzhou", "nanjun", "yeoyang"}
FIRE_FIELDS = {"bowang", "xinye", "wancheng"}

SHOUT = ("와아아!", "힘내라!", "이겨라!", "장군님!", "지지 마라!", "우와아!")
HIT_WORD = {"spear": "찌르기", "cav": "돌격 베기", "bow": "속사"}

_stages, _sprites = {}, {}


# ------------------------------------------------------------------ 그림 재료
def _ellipse(surface, color, rect):
    pygame.draw.ellipse(surface, color, rect)


def _mountains(img, base, color, seed, height, step=70):
    rng = random.Random(seed)
    pts = [(0, base)]
    x = -20
    while x < W + step:
        pts += [(x, base - rng.randint(height // 3, height)), (x + step // 2, base - rng.randint(4, height // 3))]
        x += step
    pts.append((W, base))
    pygame.draw.polygon(img, color, pts)


def _flame(img, x, y, size, seed=0):
    for k, color in ((1.0, (214, 52, 28)), (0.7, (255, 146, 40)), (0.4, (255, 226, 120))):
        s = size * k
        pygame.draw.polygon(img, color, [(x - s * 0.5, y), (x - s * 0.3, y - s * 0.7), (x + (seed % 3 - 1) * 2, y - s * 1.35),
                                         (x + s * 0.3, y - s * 0.7), (x + s * 0.5, y)])


def _ship(img, x, y, w, color=(104, 68, 44), sail=True):
    """사슬로 묶인 배 한 척. y 는 갑판의 높이."""
    hull = [(x, y), (x + w, y), (x + w - 14, y + 28), (x + 16, y + 28)]
    pygame.draw.polygon(img, color, hull)
    pygame.draw.polygon(img, shade(color, 0.7), hull, 2)
    for k in range(1, 4):
        pygame.draw.line(img, shade(color, 0.75), (x + 8 + k * 2, y + k * 7), (x + w - 8 - k * 2, y + k * 7))
    pygame.draw.rect(img, shade(color, 1.3), (x - 2, y - 4, w + 4, 6))
    pygame.draw.rect(img, shade(color, 0.6), (x + 10, y - 22, 4, 22))           # 난간 기둥
    pygame.draw.rect(img, shade(color, 0.6), (x + w - 14, y - 22, 4, 22))
    pygame.draw.line(img, shade(color, 0.9), (x + 12, y - 20), (x + w - 12, y - 20), 2)
    if sail:
        mast = x + w // 2
        pygame.draw.rect(img, (70, 46, 34), (mast - 3, y - 96, 6, 96))
        pygame.draw.polygon(img, (206, 196, 164), [(mast + 4, y - 92), (mast + 52, y - 80), (mast + 52, y - 34), (mast + 4, y - 30)])
        pygame.draw.polygon(img, (150, 140, 112), [(mast + 4, y - 92), (mast + 52, y - 80), (mast + 52, y - 34), (mast + 4, y - 30)], 2)
        pygame.draw.line(img, (150, 140, 112), (mast + 28, y - 86), (mast + 28, y - 32))
    for lx in (x + 6, x + w - 8):                                                  # 등불
        pygame.draw.circle(img, (255, 190, 90), (lx, y - 26), 4)


def _chain(img, a, b, sag=7):
    """두 점을 잇는 늘어진 사슬."""
    n = 14
    pts = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n + math.sin(math.pi * i / n) * sag) for i in range(n + 1)]
    for i, (px, py) in enumerate(pts):
        pygame.draw.circle(img, (40, 40, 48) if i % 2 else (150, 150, 160), (int(px), int(py)), 2)


def _wall(img, x, y, w, h, color=(150, 142, 128)):
    pygame.draw.rect(img, color, (x, y, w, h))
    for bx in range(x, x + w, 12):
        pygame.draw.rect(img, color, (bx, y - 7, 8, 8))
    for ry in range(y + 10, y + h, 12):
        for rx in range(x + (ry // 12 % 2) * 6, x + w, 12):
            pygame.draw.line(img, shade(color, 0.82), (rx, ry), (rx + 8, ry))
    pygame.draw.rect(img, shade(color, 0.7), (x, y, w, h), 2)


def _gate_tower(img, cx, base):
    _wall(img, cx - 90, base - 70, 180, 70)
    pygame.draw.rect(img, (56, 40, 34), (cx - 20, base - 44, 40, 44))
    pygame.draw.arc(img, (56, 40, 34), (cx - 20, base - 62, 40, 36), 0, math.pi, 20)
    pygame.draw.rect(img, (120, 84, 60), (cx - 34, base - 116, 68, 48))
    pygame.draw.polygon(img, (92, 52, 44), [(cx - 46, base - 112), (cx, base - 142), (cx + 46, base - 112)])
    pygame.draw.polygon(img, (126, 70, 56), [(cx - 46, base - 112), (cx, base - 142), (cx + 46, base - 112)], 2)
    pygame.draw.line(img, (230, 200, 90), (cx, base - 142), (cx, base - 164), 2)
    pygame.draw.polygon(img, (200, 40, 40), [(cx, base - 164), (cx + 18, base - 158), (cx, base - 152)])


def _hut(img, x, y, burn=False):
    pygame.draw.rect(img, (122, 90, 60), (x, y - 24, 40, 24))
    pygame.draw.polygon(img, (170, 130, 70), [(x - 6, y - 22), (x + 20, y - 44), (x + 46, y - 22)])
    pygame.draw.rect(img, (50, 34, 26), (x + 16, y - 14, 8, 14))
    if burn:
        for k in range(3):
            _flame(img, x + 6 + k * 14, y - 22 - k % 2 * 8, 22 - k * 3, k)


def _stake_camp(img, base, burn):
    """연영(이어진 목책 진영): 목책과 천막, 타오르는 불."""
    for x in range(0, W, 14):
        pygame.draw.rect(img, (96, 66, 44), (x, base - 34, 8, 34))
        pygame.draw.polygon(img, (96, 66, 44), [(x, base - 34), (x + 4, base - 44), (x + 8, base - 34)])
    for x in (60, 250, 470):
        pygame.draw.polygon(img, (206, 192, 150), [(x, base - 32), (x + 30, base - 74), (x + 60, base - 32)])
        pygame.draw.polygon(img, (150, 130, 96), [(x, base - 32), (x + 30, base - 74), (x + 60, base - 32)], 2)
        if burn:
            _flame(img, x + 30, base - 36, 28, x)


def _bridge(img, y):
    """장판교: 난간이 있는 나무다리."""
    pygame.draw.rect(img, (110, 78, 52), (130, y, 380, 14))
    for x in range(132, 510, 12):
        pygame.draw.line(img, (76, 52, 36), (x, y), (x, y + 13))
    for x in range(140, 510, 60):
        pygame.draw.rect(img, (82, 56, 38), (x, y - 20, 5, 22))
        pygame.draw.rect(img, (82, 56, 38), (x, y + 12, 7, 38))
    pygame.draw.line(img, (140, 100, 66), (140, y - 18), (510, y - 18), 3)
    pygame.draw.rect(img, (62, 42, 30), (130, y + 14, 380, 4))


def stage(war_id, mirror=False):
    """전쟁에 맞는 무대 그림. mirror 면 좌우를 뒤집는다 (배가 있는 쪽이 왼쪽에 오게)."""
    key = (war_id, mirror)
    if key in _stages:
        return _stages[key]
    war = C.WARS[war_id]
    theme = war["theme"]
    top, bottom, dim = SKIES[TIMES.get(war_id, "day")]
    ground, far, height = LANDS[theme]
    ground, far = shade(ground, dim), shade(far, dim)
    rng = random.Random(hash(war_id) & 0xffff)
    img = pygame.Surface((W, H))
    gradient(img, (0, 0, W, 240), [(0, top), (0.6, shade(bottom, 0.85)), (1.0, bottom)])
    if dim < 0.5:
        for _ in range(60):
            img.set_at((rng.randrange(W), rng.randrange(0, 130)), (230, 230, 250))
        pygame.draw.circle(img, (236, 236, 214), (540, 50), 16)
        pygame.draw.circle(img, top, (547, 46), 14)
    else:
        for _ in range(6):
            cx, cy = rng.randrange(W), rng.randrange(14, 120)
            cloud = (236, 244, 250) if dim >= 1 else (250, 206, 180)
            for dx, dy, r in ((0, 0, 11), (15, -5, 15), (32, 0, 11)):
                pygame.draw.circle(img, cloud, (cx + dx, cy + dy), r)
    _mountains(img, 208, far, 3, height + 20)
    _mountains(img, 226, shade(far, 0.8), 9, max(30, height - 20), 52)
    pygame.draw.rect(img, ground, (0, 226, W, H))
    for _ in range(300):
        x, y = rng.randrange(W), rng.randrange(228, H)
        pygame.draw.line(img, shade(ground, rng.choice((0.82, 1.15))), (x, y), (x + 2, y))

    if war_id == "chibi":
        _chibi(img, dim)
    elif war_id == "changban":
        water = shade((70, 130, 196), dim)
        pygame.draw.rect(img, water, (0, 232, W, 70))
        for i in range(18):
            x = (i * 41) % (W - 20)
            pygame.draw.line(img, shade(water, 1.3), (x, 240 + i % 5 * 11), (x + 14, 240 + i % 5 * 11))
        _bridge(img, 270)
    elif war_id in GATES:
        _gate_tower(img, 320, 236)
        for x in (28, 600):
            pygame.draw.rect(img, (70, 46, 34), (x, 150, 4, 86))
            pygame.draw.polygon(img, (190, 48, 40), [(x + 4, 152), (x + 30, 160), (x + 4, 172)])
    elif war_id == "yiling":
        _stake_camp(img, 240, True)
    elif war_id == "guandu":
        for x in (80, 250, 440):                                                   # 불타는 곡식 수레
            pygame.draw.rect(img, (110, 76, 50), (x, 214, 64, 18))
            pygame.draw.circle(img, (60, 50, 40), (x + 12, 234), 8)
            pygame.draw.circle(img, (60, 50, 40), (x + 52, 234), 8)
            for k in range(4):
                pygame.draw.ellipse(img, (206, 180, 110), (x + 4 + k * 15, 198, 18, 18))
            _flame(img, x + 32, 204, 30, x)
    elif war_id == "yellow":
        _hut(img, 70, 232, True)
        _hut(img, 500, 232, True)
        for x in (150, 440):
            pygame.draw.rect(img, (70, 46, 34), (x, 168, 3, 66))
            pygame.draw.polygon(img, (230, 198, 60), [(x + 3, 170), (x + 28, 176), (x + 3, 190)])
    elif war_id in FIRE_FIELDS:
        for x in range(10, W, 34):
            _flame(img, x + rng.randint(-6, 6), 236 + rng.randint(0, 8), rng.randint(16, 28), x)
    elif theme in ("river", "lake"):
        water = shade((70, 130, 196), dim)
        pygame.draw.polygon(img, water, [(0, 226), (W, 226), (W, 246), (0, 250)])
        for i in range(14):
            x = (i * 47) % (W - 30)
            pygame.draw.line(img, shade(water, 1.35), (x, 230 + i % 3 * 6), (x + 14, 230 + i % 3 * 6))
        for bx in (90, 520):
            pygame.draw.polygon(img, (110, 76, 52), [(bx, 232), (bx + 46, 232), (bx + 38, 244), (bx + 8, 244)])
            pygame.draw.rect(img, (70, 46, 34), (bx + 22, 206, 3, 26))
    elif theme in ("forest", "autumn", "plain", "steppe", "mountain"):
        count = {"forest": 14, "autumn": 9, "plain": 4, "steppe": 0, "mountain": 5}[theme]
        for _ in range(count):
            x, y = rng.randrange(0, W), rng.randrange(232, 250)
            tree = art.autumn_tree(rng.randrange(6)) if theme == "autumn" else art.tree(rng.randrange(6))
            tree = pygame.transform.scale(tree, (tree.get_width() * 3, tree.get_height() * 3))
            if dim < 1:
                tree.fill(tuple(int(255 * dim) for _ in range(3)) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            img.blit(tree, (x - tree.get_width() // 2, y - tree.get_height()))
    if war_id != "chibi" and war_id != "changban":
        ring = pygame.Surface((W, 90), pygame.SRCALPHA)                            # 겨루는 자리의 다져진 흙
        pygame.draw.ellipse(ring, (196, 166, 110, 150), (110, 20, 420, 64))
        pygame.draw.ellipse(ring, (150, 120, 80, 130), (110, 20, 420, 64), 3)
        img.blit(ring, (0, 250))
    if mirror:
        img = pygame.transform.flip(img, True, False)
    _stages[key] = img
    return img


def _chibi(img, dim):
    """적벽: 왼쪽은 강가의 땅, 오른쪽은 사슬로 묶은 배들. 둘 사이에 잔교가 놓여 있다."""
    water = shade((56, 100, 160), dim * 1.1)
    pygame.draw.rect(img, water, (150, 226, W - 150, H - 226))
    pygame.draw.polygon(img, shade((70, 112, 74), dim), [(0, 226), (160, 226), (140, 250), (120, H), (0, H)])
    for i in range(26):
        x = 160 + (i * 53) % (W - 170)
        y = 234 + (i * 29) % 110
        pygame.draw.line(img, shade(water, 1.5), (x, y), (x + 14, y))
    for i in range(10):                                                           # 불빛이 물에 비친다
        x = 470 + i * 15
        pygame.draw.line(img, (190, 96, 56), (x, 300 + i % 3 * 8), (x + 8, 300 + i % 3 * 8))
    far = shade((104, 68, 44), 0.6)
    _ship(img, 360, 232, 96, far, True)                                           # 먼 배들
    _ship(img, 520, 224, 90, far, True)
    _chain(img, (456, 244), (520, 240), 5)
    _ship(img, 478, 246, 168, (112, 74, 48), True)                                # 가까운 배
    _chain(img, (478, 262), (440, 258), 4)
    # 잔교(나무 부두): 육지에서 배 쪽으로
    pygame.draw.rect(img, (118, 84, 56), (130, 280, 360, 16))
    for x in range(132, 490, 12):
        pygame.draw.line(img, (82, 56, 38), (x, 280), (x, 295))
    for x in range(140, 490, 64):
        pygame.draw.rect(img, (74, 50, 34), (x, 296, 7, 46))
    pygame.draw.rect(img, (62, 42, 30), (130, 295, 360, 4))
    for x in (150, 460):
        pygame.draw.rect(img, (74, 50, 34), (x, 260, 4, 22))
        pygame.draw.circle(img, (255, 190, 90), (x + 2, 258), 5)


# ------------------------------------------------------------------ 그림 그리기
def sprite(name, faction, step, face):
    key = ("fig", name, faction, step, face)
    if key not in _sprites:
        base = art.figure(name, faction, step)
        img = pygame.transform.scale(base, (base.get_width() * SCALE, base.get_height() * SCALE))
        _sprites[key] = pygame.transform.flip(img, True, False) if face < 0 else img
    return _sprites[key]


def _small(faction, kind, step, face, k=3):
    key = ("sol", faction, kind, step, face, k)
    if key not in _sprites:
        base = art.soldier(faction, kind, step, face)
        _sprites[key] = pygame.transform.scale(base, (base.get_width() * k, base.get_height() * k))
    return _sprites[key]


def _crowd(surface, faction, side, t, rows, deck=None):
    """한쪽 편의 병사들이 무기를 들고 뛰며 응원한다. side: -1 왼쪽, 1 오른쪽."""
    kinds = ("spear", "bow", "cav", "spear")
    x_edge = 18 if side < 0 else W - 18
    for r in range(rows):
        count = 5 - r
        for i in range(count):
            x = x_edge - side * (i * 27 + (r % 2) * 13)
            y = (deck if deck else 324) - r * 15
            bob = abs(math.sin(t * 6 + i * 0.9 + r)) * 10
            kind = kinds[(i + r) % 4]
            img = _small(faction, kind, int(t * 5 + i + r) % 2, -side)
            surface.blit(img, (x - img.get_width() // 2, y - img.get_height() - bob))
    # 깃발
    px = 14 if side < 0 else W - 14
    top = (deck if deck else 324) - 130
    pygame.draw.rect(surface, (70, 46, 34), (px - 2, top, 4, 130))
    color = shade(C.FACTION_COLORS[faction], 1.2)
    pts = []
    for k in range(0, 41, 4):
        pts.append((px + side * k, top + 4 + math.sin(t * 5 + k * 0.2) * 3))
    pts2 = [(x, y + 26) for x, y in reversed(pts)]
    pygame.draw.polygon(surface, color, pts + pts2)
    pygame.draw.polygon(surface, shade(color, 0.6), pts + pts2, 1)


def _bar(surface, rect, ratio, color, back=(40, 24, 24)):
    pygame.draw.rect(surface, (230, 196, 120), rect.inflate(4, 4), 1)
    pygame.draw.rect(surface, back, rect)
    fill = pygame.Rect(rect.x, rect.y, int(rect.w * max(0.0, min(1.0, ratio))), rect.h)
    pygame.draw.rect(surface, color, fill)
    pygame.draw.rect(surface, shade(color, 1.4), (fill.x, fill.y, fill.w, 2))


ORDER = ("strike", "heavy", "guard", "skill")


def choices(d):
    """고를 수 있는 기술 단추의 이름·글자·설명. d: 서버가 보낸 승부 상태."""
    wp = C.DUEL_WEAPONS[d["wp"][0]]
    opts = d["opts"]
    skill = d["sk"][0]
    rows = [("strike", f"공격 {int(C.DUEL_STA['strike'])}", "공격: 기본 공격. 기력이 조금 든다."),
            ("heavy", f"일격 {opts.get('heavy', int(max(8, C.DUEL_STA['heavy'] - wp['heavy_cost'])))}",
             f"일격: 위력 ×{wp['mult']}, 대신 {int(wp['pen'] * 100)}%p 더 빗나간다. 기력이 많이 든다."),
            ("guard", f"방어 +{int(C.DUEL_STA['guard'])}", "방어: 다음에 맞는 피해가 절반. 체력과 기력이 찬다."),
            ("skill", f"필살기 {opts['skill']}" if "skill" in opts else "필살기",
             f"필살기 「{skill}」: 한 번만 쓴다. 기력이 든다." if d["have"] else "필살기: 없거나 이미 썼다.")]
    return rows


def draw(surface, d, war_id, me, t, since, mirror_ships, mouse=(-1, -1)):
    """d: 서버가 보낸 duel 상태, t: 흐른 시각, since: 마지막 동작 뒤로 흐른 시간. 기술 단추의 자리를 돌려준다."""
    surface.blit(stage(war_id, mirror_ships), (0, 0))
    last = d.get("last")
    names, faction = d["nm"], d["fc"]
    ships = war_id == "chibi"
    deck = 258 if ships else None
    # 응원: 배가 있는 쪽 병사는 갑판 위에서 뛴다
    ship_side = -1 if mirror_ships else 1
    for side in (-1, 1):
        _crowd(surface, faction[0] if side < 0 else faction[1], side, t, 4,
               deck=(250 if ships and side == ship_side else 324))
    if int(t * 2) % 3 == 0:                                                  # 가끔 함성
        side = -1 if int(t) % 2 else 1
        text(surface, SHOUT[int(t * 1.3) % len(SHOUT)], (70 if side < 0 else W - 70, 168), CREAM, 1, anchor="center")

    # 두 장수의 움직임
    offs = [0.0, 0.0]
    shake = [0.0, 0.0]
    lift = [0.0, 0.0]
    flash = [0.0, 0.0]
    popup = None
    p = min(1.0, since / 0.75)
    if last and since < 0.9:
        a, b = last["who"], 1 - last["who"]
        dirn = 1 if a == 0 else -1
        if last["kind"] != "guard":
            reach = 92 if last["kind"] == "heavy" else 70
            offs[a] = dirn * reach * math.sin(math.pi * min(1.0, p / 0.8)) ** 0.7
            if last["hit"]:
                if p > 0.35:
                    q = (p - 0.35) / 0.65
                    shake[b] = math.sin(q * 22) * 7 * (1 - q)
                    offs[b] = dirn * 16 * math.sin(math.pi * min(1.0, q * 1.2))
                    flash[b] = max(0.0, 1 - q * 2.2)
            elif p > 0.3:
                q = (p - 0.3) / 0.7
                lift[b] = math.sin(math.pi * min(1.0, q)) * 26
                offs[b] = -dirn * -22 * math.sin(math.pi * min(1.0, q))
        popup = (b, last, p)

    order = sorted((0, 1), key=lambda i: offs[i])
    for who in (0, 1):
        x = (LEFT_X if who == 0 else RIGHT_X) + offs[who] + shake[who]
        face = 1 if who == 0 else -1
        step = int(t * 6) % 2 if (last and since < 0.8) or True else 0
        img = sprite(names[who], faction[who], step, face)
        # 그림자
        sh = pygame.Surface((120, 18), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 90), (0, 0, 120, 18))
        surface.blit(sh, (x - 60, GY - 9))
        y = GY - img.get_height() + 22 - lift[who] - abs(math.sin(t * 3 + who)) * 3
        surface.blit(img, (x - img.get_width() // 2, y))
        if flash[who] > 0:
            mask = pygame.mask.from_surface(img).to_surface(setcolor=(255, 255, 255, int(120 * flash[who])),
                                                            unsetcolor=(0, 0, 0, 0))
            surface.blit(mask, (x - img.get_width() // 2, y))
        if last and last.get("skill") and last["who"] == who and since < 1.0:      # 필살기를 쓰는 장수를 감싸는 기운
            tone = cinema.AURA[cinema.style_of(d["sc"][who] or "rage")]
            pulse = abs(math.sin(since * 9))
            cinema.glow(surface, (int(x), int(y + img.get_height() // 2)), 96, tone, int(120 + 80 * pulse))
        if last and last["kind"] == "stunned" and last["who"] == who and since < 1.0:    # 얼어붙은 장수 머리 위의 별
            for k in range(3):
                ang = since * 8 + k * math.tau / 3
                pygame.draw.rect(surface, (255, 236, 120), (x + math.cos(ang) * 30, y + 10 + math.sin(ang) * 8, 5, 5))
        if d["guard"][who] or (last and last["kind"] == "guard" and last["who"] == who and since < 0.9):
            ring = pygame.Surface((150, 150), pygame.SRCALPHA)
            pygame.draw.circle(ring, (130, 200, 255, 90), (75, 75), 70)
            pygame.draw.circle(ring, (190, 230, 255, 200), (75, 75), 70, 3)
            surface.blit(ring, (x - 75, y + img.get_height() // 2 - 75))

    # 부딪치는 불꽃과 글자
    if last and since < 1.0 and last.get("burn"):
        bx = (LEFT_X if last["who"] == 0 else RIGHT_X)
        text(surface, f"화염 -{last['burn']}", (bx, GY - 150 - int(p * 14)), (255, 150, 70), 2, anchor="center")
    if last and since < 1.0 and last.get("skill"):
        tone = cinema.AURA[cinema.style_of(d["sc"][last["who"]] or "rage")]
        bar = pygame.Surface((W, 28), pygame.SRCALPHA)
        bar.fill((10, 8, 18, 170))
        surface.blit(bar, (0, 80))
        pygame.draw.line(surface, tone, (0, 80), (W, 80), 2)
        pygame.draw.line(surface, tone, (0, 107), (W, 107), 2)
        text(surface, f"필살기  {last['skill']}", (W // 2, 94), shade(tone, 1.25), 2, anchor="center")
    if last and since < 0.9 and last["kind"] in ("stunned", "burned"):
        x = (LEFT_X if last["who"] == 0 else RIGHT_X)
        text(surface, "기절!" if last["kind"] == "stunned" else "쓰러진다…", (x, GY - 140 - int(p * 16)), (255, 236, 120), 2, anchor="center")
    elif last and since < 0.9 and last["kind"] != "guard":
        a, b = last["who"], 1 - last["who"]
        bx = (LEFT_X if b == 0 else RIGHT_X) + offs[b]
        if last["hit"] and 0.3 < p < 0.8:
            cx, cy = bx + (-30 if a == 0 else 30) * -1, GY - 80
            r = (p - 0.3) * 90
            for i in range(10):
                ang = i * math.tau / 10 + last["n"]
                col = (255, 244, 170) if i % 2 else (255, 120, 60)
                pygame.draw.rect(surface, col, (cx + math.cos(ang) * r, cy + math.sin(ang) * r * 0.7, 4, 4))
            pygame.draw.circle(surface, (255, 255, 230), (int(cx), int(cy)), max(2, int(16 * (0.8 - p))), 2)
        rise = int(p * 28)
        if last["hit"]:
            word = f"-{last['dmg']}" + ("  일격!" if last["kind"] == "heavy" else "") + ("  연타!" if last.get("combo") else "")
            col = (255, 220, 90) if last["kind"] == "heavy" else (255, 110, 100)
            text(surface, word, (bx, GY - 140 - rise), col, 3 if last["kind"] == "heavy" else 2, anchor="center")
        elif p > 0.3:
            text(surface, "빗나갔다!", (bx, GY - 140 - rise), (200, 210, 220), 2, anchor="center")
    elif last and since < 0.9:
        x = (LEFT_X if last["who"] == 0 else RIGHT_X)
        text(surface, "방어!", (x, GY - 140 - int(p * 20)), (150, 210, 255), 2, anchor="center")

    # 위쪽: 이름, 능력, 체력
    for who in (0, 1):
        x0 = 14 if who == 0 else W - 14 - 262
        box = pygame.Rect(x0, 8, 262, 66)
        panel(surface, box)
        col = shade(C.FACTION_COLORS[faction[who]], 1.7)
        text(surface, names[who], (box.x + 8, box.y + 5), col, 2)
        text(surface, f"공격 {d['pw'][who]}  방어 {d['df'][who]}", (box.right - 8, box.y + 8), CREAM, anchor="topright")
        ratio = d["hp"][who] / max(1, d["max"][who])
        bar = pygame.Rect(box.x + 8, box.y + 28, box.w - 16, 10)
        _bar(surface, bar, ratio, (110, 200, 110) if ratio > 0.5 else (230, 190, 70) if ratio > 0.25 else (226, 80, 70))
        sta = pygame.Rect(box.x + 8, box.y + 41, box.w - 16, 5)                          # 기력
        pygame.draw.rect(surface, (22, 26, 44), sta)
        pygame.draw.rect(surface, (96, 160, 238), (sta.x, sta.y, int(sta.w * d["sta"][who] / C.DUEL_STA["max"]), sta.h))
        weapon = C.DUEL_WEAPONS[d["wp"][who]]
        atk = weapon["atk"]
        skill = d["sk"][who]
        info = f"{weapon['name']} 공{atk} 방{10 - atk}"
        if skill:
            done = d["used"][who]
            info += f" · {skill}" + (" (사용)" if done else "")
        text(surface, info, (box.x + 8, box.y + 50), MUTED if skill and d["used"][who] else GOLD if skill else CREAM,
             anchor="topleft")
        for k, word in enumerate(d["st"][who]):
            tone = (255, 110, 100) if word in ("화염", "기절", "약화", "둔화") else (130, 210, 255)
            text(surface, word, (box.right - 8 - k * 30, box.y + 50), tone, anchor="topright")
    middle = pygame.Rect(W // 2 - 44, 8, 88, 46)
    panel(surface, middle, "red")
    middle.h = 66
    panel(surface, middle, "red")
    text(surface, "일대일", (middle.centerx, middle.y + 12), CREAM, 1, anchor="center")
    text(surface, f"{d['left']}", (middle.centerx, middle.y + 36), GOLD, 2, anchor="center")
    text(surface, "합 남음", (middle.centerx, middle.y + 54), CREAM, 1, anchor="center")

    # 아래쪽: 지금 벌어진 일
    line = "두 장수가 서로를 노려본다."
    if last:
        who = last["who"]
        me_n, foe_n = names[who], names[1 - who]
        word = HIT_WORD.get(d["kd"][who], "일격")
        weapon = C.DUEL_WEAPONS[d["wp"][who]]["name"]
        if last["kind"] == "stunned":
            line = f"{me_n}은(는) 기합에 얼어붙어 움직이지 못한다!"
        elif last["kind"] == "burned":
            line = f"{me_n}이(가) 불길과 물살을 이기지 못하고 쓰러졌다."
        elif last.get("skill") and last["hit"]:
            line = f"필살기 「{last['skill']}」! {me_n}의 {weapon}이(가) {foe_n}에게 적중했다."
        elif last.get("skill"):
            line = f"필살기 「{last['skill']}」를 쓴 {me_n}! 그러나 일격은 빗나갔다."
        elif last["kind"] == "guard":
            line = f"{me_n}이(가) 자세를 굳혀 방어한다."
        elif not last["hit"]:
            line = f"{me_n}의 {word}를 {foe_n}이(가) 피했다!"
        elif last["kind"] == "heavy":
            line = f"{me_n}의 {weapon} 일격! {foe_n}에게 큰 타격을 주었다."
        elif last.get("combo"):
            line = f"{me_n}의 {weapon}이(가) 연이어 {foe_n}을(를) 몰아친다!"
        else:
            line = f"{me_n}의 {word}이(가) {foe_n}에게 적중했다."
    rects = {}
    if d.get("wait"):                                                        # 아군 차례: 기술을 고른다
        rows = choices(d)
        width = 98
        x0 = (W - (width * 4 + 6 * 3)) // 2
        for k, (key, label, hint) in enumerate(rows):
            rect = pygame.Rect(x0 + k * (width + 6), H - 74, width, 28)
            enabled = key in d["opts"]
            over = rect.collidepoint(mouse)
            style = {"strike": "wood", "heavy": "red", "guard": "green", "skill": "wood"}[key]
            button(surface, rect, f"{k + 1} {label}", over and enabled, style, enabled=enabled)
            if enabled:
                rects[f"dact_{key}"] = rect
            if over:
                line = hint if enabled else hint + " (기력 부족)"
        text(surface, f"고를 시간 {d['think']}초", (W // 2, H - 84), GOLD, 1, anchor="center")
    elif d["hp"][0] > 0 and d["hp"][1] > 0 and not last:
        line = "먼저 움직일 기술을 고르십시오."
    box = pygame.Rect(96, H - 36, W - 192, 26)
    panel(surface, box)
    text(surface, line, (box.centerx, box.centery), CREAM, 1, anchor="center")
    return rects
