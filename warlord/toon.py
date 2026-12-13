"""Skia로 만화풍 그림과 글자를 그려 pygame 화면에 올리는 도구."""

import math
import os

import numpy as np
import pygame
import skia

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
INK = (44, 26, 24)


def color(c, alpha=255):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(alpha))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def fill(c, alpha=255):
    return skia.Paint(Color=color(c, alpha), AntiAlias=True)


def stroke(c, width, alpha=255):
    return skia.Paint(Color=color(c, alpha), AntiAlias=True, Style=skia.Paint.kStroke_Style,
                      StrokeWidth=width, StrokeJoin=skia.Paint.kRound_Join,
                      StrokeCap=skia.Paint.kRound_Cap)


def gradient(p0, p1, colors, alpha=255):
    paint = skia.Paint(AntiAlias=True)
    paint.setShader(skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)],
                                                   [color(c, alpha) for c in colors]))
    return paint


def to_pygame(surface):
    """Skia 표면을 투명도가 있는 pygame 표면으로 바꾼다."""
    array = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType,
                                                alphaType=skia.kUnpremul_AlphaType)
    height, width = array.shape[:2]
    return pygame.image.frombuffer(np.ascontiguousarray(array).tobytes(), (width, height), "RGBA").convert_alpha()


def render(width, height, draw):
    surface = skia.Surface(int(width), int(height))
    canvas = surface.getCanvas()
    canvas.clear(skia.Color(0, 0, 0, 0))
    draw(canvas)
    return to_pygame(surface)


# ---------------------------------------------------------------- 도형
def path(points, closed=True):
    p = skia.Path()
    p.moveTo(*points[0])
    for x, y in points[1:]:
        p.lineTo(x, y)
    if closed:
        p.close()
    return p


def shape(canvas, outline_path, c, line=2.4, paint=None):
    """만화의 기본: 색을 채우고 굵은 먹선을 두른다."""
    canvas.drawPath(outline_path, paint or fill(c))
    if line:
        canvas.drawPath(outline_path, stroke(INK, line))


def poly(canvas, points, c, line=2.4):
    shape(canvas, path(points), c, line)


def oval(canvas, x, y, w, h, c, line=2.4, alpha=255):
    rect = skia.Rect.MakeXYWH(x, y, w, h)
    canvas.drawOval(rect, fill(c, alpha))
    if line:
        canvas.drawOval(rect, stroke(INK, line, alpha))


def circle(canvas, x, y, r, c, line=2.4):
    oval(canvas, x - r, y - r, r * 2, r * 2, c, line)


def box(canvas, x, y, w, h, c, radius=6, line=2.4, paint=None):
    rect = skia.Rect.MakeXYWH(x, y, w, h)
    canvas.drawRoundRect(rect, radius, radius, paint or fill(c))
    if line:
        canvas.drawRoundRect(rect, radius, radius, stroke(INK, line))


def limb(canvas, a, b, c, width, line=2.2):
    canvas.drawLine(a[0], a[1], b[0], b[1], stroke(INK, width + line * 2))
    canvas.drawLine(a[0], a[1], b[0], b[1], stroke(c, width))


def star(cx, cy, outer, inner, points, turn=0.0):
    out = []
    for i in range(points * 2):
        r = outer if i % 2 == 0 else inner
        a = turn + i * math.pi / points
        out.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return path(out)


# ---------------------------------------------------------------- 글자
_faces = {}
_text_cache = {}


def _face(kind):
    if kind not in _faces:
        windows = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        choices = {
            "ui": os.path.join(FONT_DIR, "Jua-Regular.ttf"),
            "title": os.path.join(FONT_DIR, "BlackHanSans-Regular.ttf"),
            "fallback": os.path.join(windows, "malgunbd.ttf"),      # 한자처럼 없는 글자용
        }
        face = skia.Typeface.MakeFromFile(choices[kind]) if os.path.exists(choices[kind]) else None
        _faces[kind] = face or skia.Typeface("Malgun Gothic")
    return _faces[kind]


def _runs(value, size, title):
    """글꼴에 없는 글자는 대체 글꼴로 나눠 그린다."""
    main = skia.Font(_face("title" if title else "ui"), size)
    spare = skia.Font(_face("fallback"), size)
    runs = []
    for ch in value:
        font = main if ch == " " or main.getTypeface().unicharToGlyph(ord(ch)) else spare
        if runs and runs[-1][1] is font:
            runs[-1][0] += ch
        else:
            runs.append([ch, font])
    return runs


def text_width(value, size, title=False):
    return sum(font.measureText(part) for part, font in _runs(value, size, title))


def text_image(value, size, c=(255, 248, 230), title=False, outline=INK, weight=None, gradient_to=None):
    key = (value, size, c, title, outline, weight, gradient_to)
    if key not in _text_cache:
        if len(_text_cache) > 800:
            _text_cache.clear()
        runs = _runs(value, size, title)
        weight_px = weight if weight is not None else max(3.0, size * 0.2)
        pad = int(weight_px) + 4
        width = int(sum(f.measureText(p) for p, f in runs)) + pad * 2
        height = int(size * 1.34) + pad * 2
        baseline = pad + size * 1.02

        def draw(canvas):
            passes = []
            if outline:
                passes.append((stroke(outline, weight_px), size * 0.07))     # 그림자
                passes.append((stroke(outline, weight_px), 0))
            front = gradient((0, pad), (0, baseline), [c, gradient_to]) if gradient_to else fill(c)
            passes.append((front, 0))
            for paint, drop in passes:
                x = pad
                for part, font in runs:
                    canvas.drawString(part, x, baseline + drop, font, paint)
                    x += font.measureText(part)

        _text_cache[key] = render(width, height + int(size * 0.07), draw)
    return _text_cache[key]


def text(target, value, pos, size=16, c=(255, 248, 230), title=False, anchor="topleft",
         outline=INK, weight=None, gradient_to=None):
    image = text_image(value, size, c, title, outline, weight, gradient_to)
    rect = image.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    target.blit(image, rect)
    return rect


def wrap(value, size, width):
    lines, current = [], ""
    for word in value.split(" "):
        trial = f"{current} {word}".strip()
        if current and text_width(trial, size) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    return lines + [current]


# ---------------------------------------------------------------- 화면 부품
_panels = {}


def panel(target, rect, kind="paper"):
    """두루마리 종이(paper)나 옻칠한 나무(wood) 느낌의 판."""
    rect = pygame.Rect(rect)
    key = (rect.width, rect.height, kind)
    if key not in _panels:
        w, h = rect.size

        def draw(canvas):
            face = {"paper": [(255, 246, 216), (240, 218, 170)],
                    "wood": [(112, 62, 44), (70, 36, 30)],
                    "red": [(232, 92, 62), (170, 46, 38)],
                    "gold": [(255, 214, 92), (222, 150, 40)],
                    "dim": [(92, 82, 78), (62, 54, 52)]}[kind]
            box(canvas, 3, 6, w - 6, h - 8, (0, 0, 0), 14, 0, skia.Paint(Color=skia.Color(0, 0, 0, 70)))
            box(canvas, 3, 3, w - 6, h - 8, face[0], 14, 4, gradient((0, 0), (0, h), face))
            trim = {"paper": (172, 118, 62), "wood": (226, 176, 86)}.get(kind, (255, 236, 180))
            canvas.drawRoundRect(skia.Rect.MakeXYWH(9, 9, w - 18, h - 20), 9, 9, stroke(trim, 2, 200))

        _panels[key] = render(w, h, draw)
    target.blit(_panels[key], rect.topleft)
