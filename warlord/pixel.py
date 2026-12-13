"""픽셀 화면의 기본 도구: 글꼴, 판, 단추, 도트 그림.

모든 화면은 640x360 에 그리고 창에서 정수배로 키운다.
"""

import os

import pygame

W, H = 640, 360

INK = (30, 20, 26)
CREAM = (244, 232, 204)
GOLD = (250, 208, 88)
MUTED = (176, 152, 128)
RED = (206, 66, 52)
GREEN = (112, 194, 92)
WOOD = (92, 58, 42)
WOOD_DARK = (58, 36, 32)
WOOD_LIGHT = (136, 92, 58)
PAPER = (226, 204, 160)

FALLBACK_FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts",
                             "Jua-Regular.ttf")
_font = None
_cache = {}


def font():
    """12px 비트맵 한글. 윈도우의 굴림에는 도트 글꼴이 들어 있다."""
    global _font
    if _font is None:
        pygame.font.init()
        path = pygame.font.match_font("gulim")
        _font = pygame.font.Font(path or FALLBACK_FONT, 12)
    return _font


def shade(color, k):
    return tuple(max(0, min(255, int(c * k))) for c in color[:3])


def _render(value, color, scale, outline):
    key = (value, color, scale, outline)
    image = _cache.get(key)
    if image is None:
        base = font().render(value, False, color)
        if outline:
            dark = font().render(value, False, outline)
            image = pygame.Surface((base.get_width() + 2, base.get_height() + 2), pygame.SRCALPHA)
            for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2), (2, 2)):
                image.blit(dark, (dx, dy))
            image.blit(base, (1, 1))
        else:
            image = base.convert_alpha() if pygame.display.get_surface() else base
        if scale > 1:
            image = pygame.transform.scale(image, (image.get_width() * scale, image.get_height() * scale))
        if len(_cache) > 1500:
            _cache.clear()
        _cache[key] = image
    return image


def text(surface, value, pos, color=CREAM, scale=1, anchor="topleft", outline=INK):
    image = _render(str(value), color, scale, outline)
    rect = image.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    surface.blit(image, rect)
    return rect


def width(value, scale=1):
    return font().size(str(value))[0] * scale


def wrap(value, limit, scale=1):
    lines, line = [], ""
    for word in str(value).split(" "):
        trial = f"{line} {word}".strip()
        if width(trial, scale) <= limit or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line]


def panel(surface, rect, style="wood"):
    """모서리를 한 칸 깎은 테두리 판."""
    r = pygame.Rect(rect)
    fill, edge, light = {
        "wood": (WOOD_DARK, (196, 150, 80), (86, 56, 44)),
        "paper": (PAPER, (110, 74, 48), (244, 228, 188)),
        "red": ((150, 48, 40), (240, 196, 100), (188, 72, 56)),
        "green": ((52, 112, 70), (222, 214, 130), (76, 144, 92)),
        "dim": ((56, 48, 52), (120, 108, 104), (74, 64, 68)),
    }[style]
    pygame.draw.rect(surface, INK, (r.x + 1, r.y, r.w - 2, r.h))
    pygame.draw.rect(surface, INK, (r.x, r.y + 1, r.w, r.h - 2))
    pygame.draw.rect(surface, edge, r.inflate(-2, -2))
    pygame.draw.rect(surface, fill, r.inflate(-4, -4))
    pygame.draw.line(surface, light, (r.x + 3, r.y + 3), (r.right - 4, r.y + 3))


def button(surface, rect, label, hover=False, style="red", scale=1, enabled=True):
    r = pygame.Rect(rect)
    if hover and enabled:
        r.y -= 1
    panel(surface, r, style if enabled else "dim")
    if hover and enabled:
        pygame.draw.rect(surface, (255, 240, 170), r, 1)
    text(surface, label, (r.centerx, r.centery + 1), CREAM if enabled else MUTED, scale, anchor="center")


def bar(surface, rect, ratio, color):
    r = pygame.Rect(rect)
    pygame.draw.rect(surface, INK, r.inflate(2, 2))
    pygame.draw.rect(surface, (78, 62, 60), r)
    w = int(r.w * max(0.0, min(1.0, ratio)))
    if w:
        pygame.draw.rect(surface, color, (r.x, r.y, w, r.h))
        pygame.draw.line(surface, shade(color, 1.35), (r.x, r.y), (r.x + w - 1, r.y))


def sprite(rows, palette):
    """글자 그림을 표면으로. '.' 은 투명."""
    image = pygame.Surface((len(rows[0]), len(rows)), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, key in enumerate(row):
            if key != "." and key in palette:
                image.set_at((x, y), palette[key])
    return image


def outlined(image, color=INK):
    """둘레에 1px 어두운 테두리를 두른 그림."""
    mask = pygame.mask.from_surface(image)
    out = pygame.Surface((image.get_width() + 2, image.get_height() + 2), pygame.SRCALPHA)
    dark = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2)):
        out.blit(dark, (dx, dy))
    out.blit(image, (1, 1))
    return out


def scaled(image, k):
    return pygame.transform.scale(image, (image.get_width() * k, image.get_height() * k))


def gradient(surface, rect, stops, band=4):
    """층이 보이는(디더링한) 세로 그라데이션. stops: [(위치 0~1, 색)]."""
    r = pygame.Rect(rect)
    for y in range(0, r.h, band):
        t = y / max(1, r.h - band)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                k = (t - a) / max(1e-6, b - a)
                color = tuple(int(ca[i] + (cb[i] - ca[i]) * k) for i in range(3))
                break
        else:
            color = stops[-1][1]
        pygame.draw.rect(surface, color, (r.x, r.y + y, r.w, band))
        if y:                                   # 경계를 점점이 섞는다
            for x in range(r.x + (y // band) % 2, r.right, 2):
                surface.set_at((x, r.y + y - 1), color)
