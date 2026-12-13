"""코드로 만드는 3D 모델: 병사, 장수, 말, 성, 집, 나무, 산.

모델 좌표: +X 가 앞, +Z 가 위. 인물의 키는 약 100.
모든 모델은 꼭짓점 배열(위치, 법선, 색)이라서 합치고 옮기기가 싸다.
"""

import functools
import math
import random

import numpy as np
from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat, GeomVertexData,
                          GeomVertexFormat, InternalName, NodePath)

from . import config as C

_array = GeomVertexArrayFormat()
_array.addColumn(InternalName.getVertex(), 3, Geom.NT_float32, Geom.C_point)
_array.addColumn(InternalName.getNormal(), 3, Geom.NT_float32, Geom.C_normal)
_array.addColumn(InternalName.getColor(), 4, Geom.NT_float32, Geom.C_color)
FORMAT = GeomVertexFormat.registerFormat(GeomVertexFormat(_array))


def rgb(c, k=1.0, a=1.0):
    return (min(1.0, c[0] * k / 255), min(1.0, c[1] * k / 255), min(1.0, c[2] * k / 255), a)


class Mesh:
    def __init__(self):
        self.parts = []

    def _push(self, points, normals, color):
        data = np.empty((len(points), 10), np.float32)
        data[:, 0:3] = points
        data[:, 3:6] = normals
        data[:, 6:10] = rgb(color) if len(color) == 3 else color
        self.parts.append(data)

    def tri(self, a, b, c, color, double=False):
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx    # np.cross 보다 훨씬 빠르다
        size = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        n = (nx / size, ny / size, nz / size)
        self._push((a, b, c), (n, n, n), color)
        if double:
            back = (-n[0], -n[1], -n[2])
            self._push((a, c, b), (back, back, back), color)

    def quad(self, a, b, c, d, color, double=False):
        self.tri(a, b, c, color, double)
        self.tri(a, c, d, color, double)

    def box(self, center, size, color):
        x, y, z = center
        a, b, c = size[0] / 2, size[1] / 2, size[2] / 2
        p = [(x + i * a, y + j * b, z + k * c) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        for f in ((4, 6, 7, 5), (0, 1, 3, 2), (2, 3, 7, 6), (0, 4, 5, 1), (1, 5, 7, 3), (0, 2, 6, 4)):
            self.quad(p[f[0]], p[f[1]], p[f[2]], p[f[3]], color)

    def tube(self, p0, p1, r0, r1, color, n=6, caps=True, squash=1.0):
        """p0 에서 p1 로 가는 (원뿔대) 기둥. squash 는 옆(Y) 대비 앞뒤(X) 두께."""
        p0, p1 = np.array(p0, float), np.array(p1, float)
        axis = p1 - p0
        axis /= np.linalg.norm(axis) or 1
        side = np.cross(axis, (1, 0, 0) if abs(axis[0]) < 0.9 else (0, 1, 0))
        side /= np.linalg.norm(side) or 1
        other = np.cross(axis, side)
        ring = []
        for i in range(n):
            a = i * math.tau / n
            d = side * math.cos(a) + other * math.sin(a)
            d = d * np.array((squash, 1, 1))
            ring.append(d)
        for i in range(n):
            d0, d1 = ring[i], ring[(i + 1) % n]
            a, b = p0 + d0 * r0, p0 + d1 * r0
            c, d = p1 + d1 * r1, p1 + d0 * r1
            n0, n1 = d0 / (np.linalg.norm(d0) or 1), d1 / (np.linalg.norm(d1) or 1)
            self._push((a, b, c, a, c, d), (n0, n1, n1, n0, n1, n0), color)
            if caps:
                if r1 > 0.01:
                    self._push((p1, d, c), (axis,) * 3, color)
                if r0 > 0.01:
                    self._push((p0, b, a), (-axis,) * 3, color)

    def ball(self, center, radii, color, n=8, k=6, top=False):
        """타원체. top 이면 위쪽 반구만(투구)."""
        c = np.array(center, float)
        r = np.array(radii, float)
        low = 0.0 if top else -math.pi / 2

        def at(i, j):
            lat = low + (math.pi / 2 - low) * j / k
            lon = i * math.tau / n
            u = np.array((math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)))
            normal = u / r
            return c + u * r, normal / (np.linalg.norm(normal) or 1)

        for j in range(k):
            for i in range(n):
                q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                idx = (0, 1, 2, 0, 2, 3)
                self._push([q[t][0] for t in idx], [q[t][1] for t in idx], color)

    def flat(self, points, color):
        """땅에 눕힌 삼각형 여러 개를 한 번에. points 는 꼭짓점 (x, y, z) 의 목록(3개씩)."""
        if points:
            self._push(points, (0, 0, 1), color)

    def add(self, other, pos=(0, 0, 0), heading=0.0, scale=1.0, tint=1.0):
        """다른 모델을 옮겨 합친다. heading 은 라디안(반시계)."""
        data = other.array().copy()
        cos, sin = math.cos(heading), math.sin(heading)
        rot = np.array(((cos, -sin, 0), (sin, cos, 0), (0, 0, 1)), np.float32)
        data[:, 0:3] = data[:, 0:3] @ rot.T * scale + np.array(pos, np.float32)
        data[:, 3:6] = data[:, 3:6] @ rot.T
        if tint != 1.0:
            data[:, 6:9] *= tint
        self.parts.append(data)

    def array(self):
        if len(self.parts) != 1:
            self.parts = [np.concatenate(self.parts) if self.parts else np.empty((0, 10), np.float32)]
        return self.parts[0]

    def node(self, name="mesh"):
        data = self.array()
        node = GeomNode(name)
        if len(data):
            vdata = GeomVertexData(name, FORMAT, Geom.UH_static)
            vdata.uncleanSetNumRows(len(data))
            memoryview(vdata.modifyArray(0)).cast("B")[:] = data.tobytes()
            tris = GeomTriangles(Geom.UH_static)
            tris.addConsecutiveVertices(0, len(data))
            tris.closePrimitive()
            geom = Geom(vdata)
            geom.addPrimitive(tris)
            node.addGeom(geom)
        return NodePath(node)


# ------------------------------------------------------------------ 인물
SKIN = (224, 170, 130)
STEEL = (196, 204, 216)
IRON = (92, 94, 102)
GOLD = (222, 172, 70)
LEATHER = (102, 64, 40)
WOOD = (118, 80, 46)
DARK = (36, 26, 24)
CLOTH = [(48, 128, 80), (52, 86, 158), (168, 46, 40), (214, 162, 40)]     # 촉 위 오 황건


def look(beard=None, beard_c=(30, 22, 22), helm="general", weapon="spear", horse=(104, 62, 40), skin=SKIN,
         robe=None, armor=(112, 92, 72), patch=False, bulk=1.0, cape=True):
    return dict(beard=beard, beard_c=beard_c, helm=helm, weapon=weapon, horse=horse, skin=skin, robe=robe,
                armor=armor, patch=patch, bulk=bulk, cape=cape)


LOOKS = {
    "제갈량": look("short", helm="scarf", cape=False, robe=(232, 232, 224), armor=(170, 180, 168)),
    "곽가": look(helm="crown", cape=False, robe=(70, 96, 150)),
    "노숙": look("long", helm="crown", cape=False, robe=(150, 60, 48)),
    "유비": look(helm="crown", weapon="sword", horse=(226, 218, 204), armor=(170, 146, 96)),
    "조조": look("short", helm="crown", weapon="sword", horse=(56, 42, 40), armor=(84, 80, 108)),
    "손권": look("short", beard_c=(104, 40, 62), helm="crown", weapon="sword", horse=(142, 90, 52),
               armor=(166, 122, 64)),
    "관우": look("long", helm="scarf", weapon="guandao", horse=(154, 44, 28), skin=(188, 96, 70), bulk=1.12),
    "장비": look("bushy", helm="band", weapon="serpent", horse=(42, 34, 38), skin=(178, 122, 92), bulk=1.24),
    "조운": look(helm="silver", horse=(230, 226, 218), armor=STEEL, robe=(224, 228, 236)),
    "마초": look(helm="lion", horse=(216, 202, 174), armor=(200, 192, 178)),
    "황충": look("long", beard_c=(218, 216, 208), weapon="guandao", horse=(152, 104, 62), robe=(156, 114, 46)),
    "하후돈": look("short", weapon="guandao", horse=(58, 42, 40), patch=True, armor=IRON, bulk=1.1),
    "장료": look("short", helm="crest", weapon="halberd", horse=(94, 56, 40), armor=(96, 100, 112)),
    "허저": look("bushy", helm="band", weapon="mace", horse=(50, 40, 36), skin=(196, 134, 98), bulk=1.34,
               cape=False),
    "서황": look("short", helm="silver", weapon="axe", horse=(122, 84, 52), armor=IRON, bulk=1.1),
    "하후연": look("short", helm="crest", weapon="bow", horse=(168, 128, 80)),
    "주유": look(helm="crown", weapon="sword", horse=(234, 226, 210), robe=(196, 62, 52), armor=(150, 70, 50)),
    "감녕": look("short", helm="feather", weapon="mace", horse=(80, 46, 32), skin=(196, 138, 100), bulk=1.18,
               cape=False),
    "태사자": look("short", weapon="halberd", horse=(134, 86, 50)),
    "여몽": look(helm="silver", weapon="sword", horse=(96, 66, 48), armor=(128, 108, 88)),
    "황개": look("long", beard_c=(188, 184, 178), helm="band", weapon="mace", horse=(70, 52, 42), bulk=1.1),
}


def _weapon(m, kind, hand, direction, n=5):
    """손에 쥔 무기. direction 은 날 쪽."""
    h = np.array(hand, float)
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    up = np.cross(np.cross(d, (0, 0, 1)), d)
    up /= np.linalg.norm(up) or 1

    def at(along, lift=0.0):
        return h + d * along + up * lift

    if kind == "bow":
        pts = [(h[0] - 5, h[1], h[2] - 24), (h[0] + 6, h[1], h[2] - 12), (h[0] + 9, h[1], h[2]),
               (h[0] + 6, h[1], h[2] + 12), (h[0] - 5, h[1], h[2] + 24)]
        for a, b in zip(pts, pts[1:]):
            m.tube(a, b, 1.3, 1.3, (150, 96, 50), 4, False)
        m.tube(pts[0], pts[-1], 0.3, 0.3, (236, 230, 214), 3, False)
        return
    if kind == "sword":
        m.tube(at(-6), at(3), 1.4, 1.4, LEATHER, n)
        m.box(tuple(at(4)), (2, 8, 2.4), GOLD)
        for side in (1, -1):
            m.tri(at(5, 2.4 * side), at(30, 1.6 * side), at(38, 0), STEEL, True)
            m.tri(at(5, 2.4 * side), at(38, 0), at(5, 0), STEEL, True)
        return
    length = 30 if kind in ("mace", "axe") else 42
    m.tube(at(-26), at(length), 1.3, 1.3, WOOD, 4)
    m.tube(at(length - 7), at(length - 1), 2.8, 0.6, (176, 36, 30), 6, False)          # 붉은 술
    if kind == "spear":
        m.tube(at(length), at(length + 6), 1.4, 3.0, STEEL, 4, False)
        m.tube(at(length + 6), at(length + 17), 3.0, 0.0, STEEL, 4, False)
    elif kind == "guandao":
        outline = [(0, 2), (7, 9), (22, 11), (32, 6), (20, 3), (23, -2), (8, -5), (0, -2)]
        pts = [at(length + a, b) for a, b in outline]
        for i in range(1, len(pts) - 1):
            m.tri(pts[0], pts[i], pts[i + 1], STEEL, True)
        m.ball(tuple(at(length)), (3, 3, 3), GOLD, 6, 4)
    elif kind == "serpent":
        zig = [(0, 0), (6, 4), (12, -4), (18, 4), (26, 0)]
        for (a, b), (c, e) in zip(zig, zig[1:]):
            m.tube(at(length + a, b), at(length + c, e), 1.9, 1.6, STEEL, 4)
    elif kind == "halberd":
        m.tri(at(length, -2.5), at(length + 18, 0), at(length, 2.5), STEEL, True)
        m.tri(at(length, 2), at(length + 7, 14), at(length - 9, 13), STEEL, True)
        m.tri(at(length, 2), at(length - 9, 13), at(length - 6, 3), STEEL, True)
    elif kind == "mace":
        m.ball(tuple(at(length + 4)), (7, 7, 7), IRON, 8, 6)
        for i in range(8):
            a = i * math.tau / 8
            m.ball(tuple(at(length + 4 + 7 * math.cos(a), 7 * math.sin(a))), (1.7, 1.7, 1.7), STEEL, 4, 3)
    elif kind == "axe":
        pts = [at(length - 8, 1), at(length - 3, 14), at(length + 9, 12), at(length + 6, 1), at(length + 9, -5),
               at(length - 4, -4)]
        for i in range(1, len(pts) - 1):
            m.tri(pts[0], pts[i], pts[i + 1], STEEL, True)


def _head(m, faction, lk, z, hi):
    n, k = (16, 12) if hi else (8, 6)
    skin, helm, bc = lk["skin"], lk["helm"], lk["beard_c"]
    cloth = lk["robe"] or CLOTH[faction]
    m.tube((0, 0, z - 9), (0, 0, z - 3), 3.2, 3.0, rgb(skin, 0.85), n, False)
    m.ball((0, 0, z), (6.6, 6.2, 8.0), skin, n, k)
    # 얼굴
    for s in (-1, 1):
        if lk["patch"] and s == 1:
            m.box((6.4, 2.5 * s, z + 0.7), (0.8, 3.4, 3.0), DARK)
            m.tube((6.3, -5.5, z + 4.4), (5.6, 5.8, z - 1.6), 0.45, 0.45, DARK, 3, False)
            continue
        if hi:
            m.ball((5.9, 2.5 * s, z + 0.8), (0.9, 1.5, 0.8), (232, 224, 214), 8, 6)
            m.ball((6.65, 2.4 * s, z + 0.75), (0.45, 0.62, 0.62), (48, 30, 22), 8, 6)
            m.tube((6.6, 1.0 * s, z + 2.3), (6.0, 4.6 * s, z + 3.1), 0.55, 0.35, bc, 5)
            m.ball((0, 6.2 * s, z - 0.2), (1.4, 0.9, 2.1), rgb(skin, 0.95), 8, 6)
        else:
            m.box((6.2, 2.4 * s, z + 0.7), (0.8, 1.5, 1.3), DARK)
            m.box((6.2, 2.6 * s, z + 2.6), (0.8, 2.8, 0.7), bc)
    m.tube((6.3, 0, z + 1.0), (7.9, 0, z - 1.8), 0.6, 1.1, rgb(skin, 0.95), 5 if hi else 3)
    m.box((6.1, 0, z - 3.7), (0.7, 2.8, 0.8), (150, 76, 66))
    if lk["beard"] == "long":
        m.tube((5.4, 0, z - 4.5), (7.6, 0, z - 25), 4.2, 0.4, bc, n, True, 0.55)
        for s in (-1, 1):
            m.tube((6.6, 1.2 * s, z - 2.8), (6.2, 4.4 * s, z - 11), 1.0, 0.3, bc, 5)
    elif lk["beard"] == "bushy":
        m.ball((3.4, 0, z - 5.6), (4.8, 6.8, 4.6), bc, n, k)
        for s in (-1, 0, 1):
            m.tube((4.6, 3.4 * s, z - 7), (6.0, 5.0 * s, z - 13.5), 2.2, 0.0, bc, 5, False)
    elif lk["beard"] == "short":
        m.tube((5.8, 0, z - 5), (6.8, 0, z - 11), 2.3, 0.2, bc, n)
        for s in (-1, 1):
            m.tube((6.6, 0.5 * s, z - 2.8), (6.0, 3.6 * s, z - 5.4), 0.7, 0.3, bc, 5)

    metal = {"silver": STEEL, "lion": GOLD, "crest": IRON, "general": (150, 114, 70),
             "soldier": (104, 104, 110)}.get(helm)
    if metal:
        m.ball((-0.4, 0, z + 2.6), (7.6, 7.3, 8.2), metal, n, k, top=True)
        m.tube((-0.4, 0, z + 2.0), (-0.4, 0, z + 3.6), 8.3, 8.0, GOLD if helm != "soldier" else rgb(metal, 0.6), n, False)
        for s in (-1, 1):                                        # 볼가리개
            m.box((0.6, 6.7 * s, z - 2.0), (4.6, 1.4, 8), rgb(metal, 0.82))
        m.box((-6.4, 0, z - 2.6), (2.0, 11.5, 9), rgb(metal, 0.75))
        m.tube((-0.4, 0, z + 10.4), (-0.4, 0, z + 13.5), 0.9, 0.9, GOLD, 5)
        m.ball((-0.4, 0, z + 14.5), (2.0, 2.0, 2.0), (178, 38, 32) if helm != "soldier" else cloth, 6, 4)
        if helm in ("general", "silver"):
            plume = (188, 40, 32) if helm == "general" else (236, 236, 242)
            for s in (-2.4, 0, 2.4):
                m.tube((-1, s * 0.3, z + 13), (-13, s * 1.6, z + 6), 1.6, 0.0, plume, 5, False)
        if helm == "crest":
            m.box((-1, 0, z + 14), (7, 1.8, 7), cloth)
        if helm == "lion":
            for i in range(10):
                a = i * math.tau / 10
                m.ball((7.2 * math.cos(a) - 0.4, 7.0 * math.sin(a), z + 2.6), (2.0, 2.0, 2.4), (172, 100, 40), 5, 4)
    elif helm in ("scarf", "yellow"):
        col = (46, 118, 74) if helm == "scarf" else (218, 172, 46)
        m.ball((-0.8, 0, z + 2.4), (7.4, 7.2, 7.8), col, n, k, top=True)
        if helm == "scarf":
            m.tube((-1.6, 0, z + 8), (-3.4, 0, z + 14), 4.6, 4.0, rgb(col, 0.85), n)
            m.ball((6.8, 0, z + 5), (0.9, 1.4, 1.4), (90, 176, 150), 8, 6)
            for s in (-1, 1):
                m.tube((-3, 6.4 * s, z + 3), (-6, 9 * s, z - 12), 2.2, 1.2, rgb(col, 0.75), 5)
        else:
            m.tube((-6, 0, z + 2), (-12, 0, z - 6), 2.4, 0.4, rgb(col, 0.8), 5)
    else:
        hair = bc if helm == "band" else (38, 26, 24)
        m.ball((-1.2, 0, z + 1.6), (7.2, 7.1, 8.2), hair, n, k, top=True)
        m.ball((-3.6, 0, z - 1.0), (4.6, 6.6, 7.6), hair, n, k)
        m.ball((-1.6, 0, z + 11), (3.0, 3.2, 3.2), hair, 8, 6)
        if helm == "crown":
            m.tube((-1.6, 0, z + 9), (-1.6, 0, z + 14), 3.6, 4.4, GOLD, 8, False)
            for i in range(5):
                a = i * math.tau / 5
                m.tube((-1.6 + 4 * math.cos(a), 4 * math.sin(a), z + 13.5),
                       (-1.6 + 4.8 * math.cos(a), 4.8 * math.sin(a), z + 18), 1.2, 0.0, GOLD, 4, False)
            m.ball((2.8, 0, z + 11.5), (1.0, 1.0, 1.0), (176, 40, 40), 6, 4)
        else:
            m.tube((-0.4, 0, z + 3.6), (-0.4, 0, z + 5.6), 7.4, 7.0, cloth, n, False)
        if helm == "feather":
            for s, col in ((-1, (232, 228, 218)), (1, (178, 40, 32))):
                m.tube((-2, 2 * s, z + 8), (-9, 7 * s, z + 26), 2.6, 0.0, col, 6, False)


def _lamellar(m, z0, z1, r0, r1, color, rows, around):
    """작은 쇳조각을 촘촘히 두른 찰갑 (큰 그림용)."""
    for i in range(rows):
        t = (i + 0.5) / rows
        z, r = z0 + (z1 - z0) * t, r0 + (r1 - r0) * t
        for j in range(around):
            a = (j + (i % 2) * 0.5) * math.tau / around
            x, y = math.cos(a) * r * 0.68, math.sin(a) * r
            m.ball((x, y, z), (1.25, math.pi * r / around * 0.9, (z1 - z0) / rows * 0.62),
                   rgb(color, 1.12 if (i + j) % 2 else 0.9), 5, 4)


def human(faction, lk, frame=1, mounted=False, hi=False, bow=False):
    """서 있는(또는 말에 탄) 사람. frame 0~3 걷기, 4 치켜들기, 5 내려치기."""
    m = Mesh()
    n = 14 if hi else 6
    cloth = lk["robe"] or CLOTH[faction]
    armor, b, skin = lk["armor"], lk["bulk"], lk["skin"]
    dz = 8 if mounted else 0
    if mounted:
        for s in (-1, 1):
            m.tube((0, 6 * s, 54), (10, 16 * s, 42), 5.0, 4.0, rgb(cloth, 0.6), n)
            m.tube((10, 16 * s, 42), (7, 17 * s, 24), 4.0, 3.0, (70, 52, 44), n)
            m.box((10, 17 * s, 22), (10, 5, 5), DARK)
    else:
        stride = [(9, -9), (3, -3), (-9, 9), (-3, 3), (8, -10), (12, -8)][frame]
        for s, x in zip((-1, 1), stride):
            knee = (x * 0.55 + 1.5, 5.4 * s, 26)
            foot = (x, 6 * s, 5)
            m.tube((0, 4.8 * s * b, 47), knee, 5.0 * b, 3.8, rgb(cloth, 0.55), n)
            m.tube(knee, foot, 3.9, 2.9, (64, 48, 42), n)
            m.box((foot[0] + 2, foot[1], 2.6), (10, 5.4, 5.2), DARK)

    top = 76 + dz
    # 치마 갑옷과 전포 자락
    if not mounted:
        m.tube((0, 0, 30), (0, 0, 50), 13.5 * b, 9 * b, cloth, max(n, 8), False, 0.7)
    m.tube((0, 0, 37 + dz), (0, 0, 51 + dz), 13.2 * b, 10 * b, armor, max(n, 8), False, 0.72)
    m.tube((0, 0, 37 + dz), (0, 0, 39.2 + dz), 13.5 * b, 13.2 * b, GOLD, max(n, 8), False, 0.72)
    # 몸통
    m.tube((0, 0, 49 + dz), (0, 0, top), 9 * b, 12 * b, cloth, max(n, 8), True, 0.66)
    m.tube((0, 0, 52 + dz), (0, 0, 71 + dz), 9.9 * b, 12.3 * b, armor, max(n, 8), False, 0.68)
    if hi:
        _lamellar(m, 53 + dz, 71 + dz, 10.2 * b, 12.6 * b, armor, 6, 22)
        _lamellar(m, 38 + dz, 49 + dz, 13.4 * b, 10.8 * b, armor, 4, 26)
        for s in (-1, 1):                                       # 교차 옷깃
            m.tube((7.4 * b, -5 * s, 66 + dz), (6.4 * b, 6 * s, 76 + dz), 1.4, 1.4, (226, 214, 190), 6)
    else:
        for z in (57, 63):
            m.tube((0, 0, z + dz), (0, 0, z + 1.2 + dz), 11.4 * b, 11.6 * b, rgb(armor, 0.55), 8, False, 0.69)
    m.tube((0, 0, 48 + dz), (0, 0, 53 + dz), 10.4 * b, 10.6 * b, (150, 40, 36) if hi else LEATHER, max(n, 8), False, 0.72)
    m.ball((7.6 * b, 0, 50.5 + dz), (1.4, 2.6, 2.6), GOLD, 8, 6)
    if hi:
        for s in (-1, 1):
            m.tube((8.6 * b, 1.4 * s, 49 + dz), (10 * b, 3.2 * s, 30 + dz), 1.8, 1.4, (158, 40, 36), 6)

    _head(m, faction, lk, top + 9.5, hi)

    # 팔
    weapon = "bow" if bow else lk["weapon"]
    poses = {4: ((-5, -17, 80), (-0.75, -0.1, 0.65)), 5: ((17, -10, 58), (1.0, 0.25, -0.12))}
    hand, aim = poses.get(frame, ((9, -17 * b, 52), (0.22, -0.04, 1.0)))
    if weapon == "bow":
        hand, aim = (16, -6, 66), (1, 0, 0)
    hand = (hand[0], hand[1], hand[2] + dz)
    other = (13, 5, 58 + dz) if weapon == "bow" else (3, 16 * b, 47 + dz)
    for s, grip in ((-1, hand), (1, other)):
        shoulder = (0, 12.4 * s * b, top - 3)
        elbow = ((grip[0] + shoulder[0]) / 2 - 3, (grip[1] + shoulder[1]) / 2 + 3.4 * s,
                 (grip[2] + shoulder[2]) / 2 - 3)
        m.tube(shoulder, elbow, 4.6 * b, 3.8 * b, skin if not lk["cape"] and hi else cloth, n)
        m.tube(elbow, grip, 3.8 * b, 2.6, LEATHER, n)
        m.ball(grip, (2.8, 2.8, 2.8), skin, n, 5)
        for t in (0.35, 0.7):
            p = tuple(elbow[i] + (grip[i] - elbow[i]) * t for i in range(3))
            q = tuple(elbow[i] + (grip[i] - elbow[i]) * (t + 0.07) for i in range(3))
            m.tube(p, q, 3.8 * b, 3.6 * b, GOLD, n, False)
        # 어깨 갑옷
        m.ball((0, 13.2 * s * b, top - 1.5), (7.4 * b, 6.2 * b, 5.0), armor, n, 6)
        m.ball((0, 14.6 * s * b, top - 6), (6.6 * b, 5.2 * b, 3.4), rgb(armor, 0.85), n, 5)
        m.ball((0, 13.2 * s * b, top + 1.6), (3.0, 2.6, 1.6), GOLD if lk["helm"] != "soldier" else rgb(armor, 0.6), 6, 4)
    _weapon(m, weapon, hand, aim, n)
    if weapon == "bow":                                         # 화살통
        m.tube((-9, 6, 52 + dz), (-10, -5, 76 + dz), 3.6, 3.6, LEATHER, 6)
        for s in (-1.5, 0, 1.5):
            m.tube((-10, -5 + s, 76 + dz), (-10.4, -8 + s, 84 + dz), 0.5, 0.5, (232, 228, 212), 3, False)

    if lk["cape"] and lk["helm"] not in ("soldier", "yellow"):
        sway = [0, 4, 1, 5, 7, -3][frame]
        rows = [(top - 2, -7.0 * b, 11 * b), (58 + dz, -11 * b, 13 * b), (40 + dz, -15 - sway, 16 * b),
                (20 + dz, -19 - sway * 1.6, 18 * b)]
        cols = 6
        for (z0, x0, w0), (z1, x1, w1) in zip(rows, rows[1:]):
            for i in range(cols):
                def at(x, z, w, j):
                    u = j / cols * 2 - 1
                    return (x - (1 - u * u) * 2.6 + math.sin(j * 2.2) * 1.2, u * w, z)

                m.quad(at(x0, z0, w0, i), at(x0, z0, w0, i + 1), at(x1, z1, w1, i + 1), at(x1, z1, w1, i),
                       rgb(cloth, 0.72 if i % 2 else 0.6), True)
    return m


def horse(color, faction, frame=1):
    m = Mesh()
    mane = rgb(color, 0.45)
    m.ball((0, 0, 42), (27, 12, 14.5), color, 12, 8)
    m.ball((18, 0, 44), (13, 11.5, 14), color, 10, 7)
    m.ball((-18, 0, 43), (14, 12, 14.5), color, 10, 7)
    m.tube((20, 0, 48), (36, 0, 70), 9, 5.5, color, 8, False)
    m.ball((37, 0, 71), (7.5, 6, 6.5), color, 8, 6)
    m.tube((37, 0, 71), (52, 0, 60), 6, 3.4, color, 8)
    for s in (-1, 1):
        m.tube((34, 3.4 * s, 75), (33, 4.4 * s, 85), 2.2, 0.0, color, 5, False)
        m.ball((41, 5.4 * s, 71), (1.3, 0.9, 1.3), (16, 10, 8), 6, 4)
        m.tube((48, 3.4 * s, 62), (24, 7 * s, 60), 0.6, 0.6, LEATHER, 3, False)
    for i in range(7):
        x, z = 36 - i * 3.3, 76 - i * 3.8
        m.tube((x, 0, z), (x - 9, 0, z - 4), 2.8, 0.0, mane, 5, False)
    wave = (0, 4, 1, 5)[frame % 4]
    m.tube((-29, 0, 48), (-43, 0, 34 + wave), 4.5, 5.5, mane, 6)
    m.tube((-43, 0, 34 + wave), (-48, 0, 12 + wave), 5.5, 0.0, mane, 6, False)
    for x, s, phase in ((17, -1, 1), (17, 1, 3), (-18, -1, 2), (-18, 1, 0)):
        dx, lift = [(9, 0), (2, 6), (-8, 2), (-2, 0)][(frame + phase) % 4]
        knee = (x + dx * 0.5 + (3 if x < 0 else -1), 7 * s, 22 + lift * 0.5)
        hoof = (x + dx, 7 * s, 3 + lift)
        m.tube((x, 6.5 * s, 38), knee, 5.4, 2.8, color, 6, False)
        m.tube(knee, hoof, 2.8, 2.1, color, 6, False)
        m.tube((hoof[0], hoof[1], hoof[2] - 3), (hoof[0] + 1, hoof[1], hoof[2] + 2), 3.4, 2.4, DARK, 6)
    cloth = CLOTH[faction]
    m.tube((-12, 0, 55), (11, 0, 55), 9.5, 9.5, cloth, 10, True, 1.0)
    for s in (-1, 1):
        m.box((-1, 12.6 * s, 40), (25, 1.4, 22), cloth)
        m.box((-1, 13.4 * s, 29.5), (25, 1.0, 2.2), GOLD)
    m.box((-1, 0, 56.5), (15, 12, 4), LEATHER)
    m.tube((25, 0, 46), (27, 0, 40), 11, 10.5, GOLD, 10, False)
    return m


def rider(faction, name, frame=1, hi=False):
    """말에 탄 장수."""
    lk = LOOKS.get(name) or look()
    m = Mesh()
    m.add(horse(lk["horse"], faction, frame))
    m.add(human(faction, lk, frame, mounted=True, hi=hi), pos=(-2, 0, 0))
    return m


def soldier(faction, kind, frame=1):
    helm = "yellow" if faction == C.NEUTRAL else "soldier"
    lk = look(helm=helm, armor=(122, 106, 92) if faction != C.NEUTRAL else (130, 100, 62),
              weapon="bow" if kind == "bow" else "spear", horse=(112, 74, 48), cape=True)
    m = Mesh()
    if kind == "cav":
        m.add(horse(lk["horse"], faction, frame))
        m.add(human(faction, lk, frame, mounted=True), pos=(-2, 0, 0))
    else:
        m.add(human(faction, lk, frame, bow=kind == "bow"))
        if kind == "spear":                                     # 방패
            m.tube((8, 15, 46), (11, 16, 46), 11, 11, CLOTH[faction], 10)
            m.ball((12, 16, 46), (2, 3.4, 3.4), GOLD, 8, 6)
    return m


# ---------------------------------------------------------------- 건물과 자연
def roof(m, cx, cy, z, w, d, height, color, lift=2.4):
    """처마가 들린 우진각 기와지붕."""
    hw, hd = w / 2, d / 2
    ridge = max(0.0, hw - hd * 0.8)
    r0, r1 = (cx - ridge, cy, z + height), (cx + ridge, cy, z + height)
    sw, se = (cx - hw, cy - hd, z + lift), (cx + hw, cy - hd, z + lift)
    nw, ne = (cx - hw, cy + hd, z + lift), (cx + hw, cy + hd, z + lift)
    ms, mn = (cx, cy - hd * 0.96, z), (cx, cy + hd * 0.96, z)
    me, mw = (cx + hw * 0.96, cy, z), (cx - hw * 0.96, cy, z)
    for a, mid, b, top0, top1, k in ((sw, ms, se, r0, r1, 1.12), (ne, mn, nw, r1, r0, 0.8),
                                     (se, me, ne, r1, r1, 0.92), (nw, mw, sw, r0, r0, 0.72)):
        m.tri(a, mid, top0, rgb(color, k), True)
        m.tri(mid, top1, top0, rgb(color, k * 0.94), True)
        m.tri(mid, b, top1, rgb(color, k * 1.06), True)
        for t in (0.2, 0.4, 0.6, 0.8):                          # 기왓골
            low = tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
            high = tuple(top0[i] + (top1[i] - top0[i]) * t for i in range(3))
            m.tube((low[0], low[1], low[2] + 0.6), (high[0], high[1], high[2] + 0.6), 0.9, 0.9, rgb(color, k * 0.62), 3, False)
    m.tube(r0, r1, 2.2, 2.2, rgb(color, 0.5), 5)
    for p in (r0, r1):
        m.ball((p[0], p[1], p[2] + 2), (2.4, 2.4, 3.4), GOLD, 6, 4)


@functools.lru_cache(maxsize=None)
def house_variant(index):
    """미리 만들어 두고 옮겨 쓰는 집 (성을 빨리 짓기 위해)."""
    return house(random.Random(900 + index))


def house(rng, tile=None):
    m = Mesh()
    w, d = rng.uniform(30, 46), rng.uniform(20, 28)
    wall = rng.choice([(196, 170, 134), (178, 150, 122), (206, 184, 150)])
    m.box((0, 0, 2), (w + 3, d + 3, 4), (128, 118, 108))
    m.box((0, 0, 12), (w, d, 17), wall)
    m.box((rng.uniform(-6, 6), -d / 2 - 0.4, 10), (8, 1, 13), (80, 52, 34))
    for x in (-w * 0.3, w * 0.3):
        m.box((x, -d / 2 - 0.4, 14), (7, 1, 6), (92, 64, 42))
    for x in (-w / 2, w / 2):
        for y in (-d / 2, d / 2):
            m.box((x, y, 12), (2.4, 2.4, 17), (110, 66, 40))
    roof(m, 0, 0, 20, w + 12, d + 12, 13, tile or rng.choice([(96, 92, 100), (112, 96, 84), (84, 88, 96)]))
    return m


def _wall_run(m, a, b, height, color):
    """a 에서 b 까지의 성벽과 여장."""
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / length, (by - ay) / length
    part = Mesh()
    part.box((length / 2, 0, height / 2), (length, 13, height), color)
    part.box((length / 2, 0, height + 1), (length, 15, 2.4), rgb(color, 1.14))
    for i in range(int(length // 16)):
        part.box((8 + i * 16, -6, height + 5), (8, 3, 7), rgb(color, 1.05))
        part.box((8 + i * 16, 6, height + 5), (8, 3, 7), rgb(color, 0.95))
    for z in (height * 0.35, height * 0.68):
        part.box((length / 2, -6.7, z), (length, 0.6, 1.0), rgb(color, 0.62))
    m.add(part, pos=(ax, ay, 0), heading=math.atan2(uy, ux))


def _tower(m, x, y, base_h, color, tile):
    m.box((x, y, base_h / 2 + 3), (26, 26, base_h + 6), rgb(color, 0.95))
    m.box((x, y, base_h + 14), (19, 19, 15), (158, 56, 40))
    roof(m, x, y, base_h + 21, 38, 38, 15, tile)


def city(faction, hq, seed):
    """성벽, 성문, 망루, 빽빽한 집과 가운데 누각."""
    rng = random.Random(seed)
    m = Mesh()
    half = 122 if hq else 82
    height = 26 if hq else 19
    stone = (176, 164, 146)
    tile = tuple(int(c * 0.72) for c in CLOTH[faction]) if faction != C.NEUTRAL else (132, 108, 66)
    corners = [(-half, -half), (half, -half), (half, half), (-half, half)]
    m.box((0, 0, 1), (half * 2 + 8, half * 2 + 8, 2), (188, 170, 138))
    gate = 24
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ux, uy = (b[0] - a[0]) / (half * 2), (b[1] - a[1]) / (half * 2)
        _wall_run(m, a, (mid[0] - ux * gate, mid[1] - uy * gate), height, stone)
        _wall_run(m, (mid[0] + ux * gate, mid[1] + uy * gate), b, height, stone)
        wide = gate * 2 + 8
        size = (wide, 20, 10) if abs(ux) > 0.5 else (20, wide, 10)
        m.box((mid[0], mid[1], height + 4), size, rgb(stone, 0.9))
        inner = (wide - 14, 16, 13) if abs(ux) > 0.5 else (16, wide - 14, 13)
        m.box((mid[0], mid[1], height + 15), inner, (158, 56, 40))
        roof(m, mid[0], mid[1], height + 21, inner[0] + 16, inner[1] + 16, 13, tile)
    for x, y in corners:
        _tower(m, x, y, height + 4, stone, tile)
    keep = 44 if hq else 30
    m.box((0, 0, 8), (keep * 2.3, keep * 1.9, 14), (170, 152, 128))
    z, w, d = 15.0, keep * 1.7, keep * 1.3
    for _ in range(3 if hq else 2):
        m.box((0, 0, z + 9), (w, d, 18), (166, 52, 40))
        for i in range(4):
            x = -w / 2 + w * (i + 0.5) / 4
            m.box((x, -d / 2 - 0.4, z + 8), (6, 1, 12), (70, 30, 24))
        roof(m, 0, 0, z + 16, w + 24, d + 24, 15, tile)
        z, w, d = z + 27, w * 0.72, d * 0.7
    cell = 40
    for gx in range(-int(half - 24), int(half - 18), cell):
        for gy in range(-int(half - 24), int(half - 18), cell):
            if abs(gx) < keep * 1.3 and abs(gy) < keep * 1.1:
                continue
            m.add(house_variant(rng.randrange(8)), pos=(gx + rng.uniform(-4, 4), gy + rng.uniform(-4, 4), 2),
                  heading=rng.choice((0.0, math.pi / 2)), scale=0.72)
    return m


def banner(faction):
    m = Mesh()
    m.tube((0, 0, 0), (0, 0, 88), 1.6, 1.3, WOOD, 5)
    m.ball((0, 0, 90), (3, 3, 4), GOLD, 6, 4)
    cloth = CLOTH[faction]
    m.quad((0.5, 0, 84), (30, 0, 81), (28, 0, 54), (0.5, 0, 56), cloth, True)
    m.tri((28, 0, 54), (36, 0, 44), (18, 0, 55), rgb(cloth, 0.8), True)
    for z0 in (81, 58):
        m.quad((2, -0.5, z0), (26, -0.5, z0 - 1.6), (26, -0.5, z0 - 3.6), (2, -0.5, z0 - 2), GOLD, True)
    return m


def tree(seed, pine):
    rng = random.Random(seed)
    m = Mesh()
    m.tube((0, 0, 0), (0, 0, 16), 3.4, 2.4, (100, 72, 48), 5, False)
    if pine:
        base = rng.choice([(52, 100, 62), (62, 110, 60), (44, 90, 66)])
        for i in range(4):
            m.tube((0, 0, 10 + i * 10), (0, 0, 28 + i * 10), 18 - i * 3.4, 0.0, rgb(base, 1 + i * 0.09), 7, True)
    else:
        base = rng.choice([(96, 136, 58), (118, 144, 62), (84, 124, 66), (140, 142, 58)])
        for i in range(5):
            m.ball((rng.uniform(-10, 10), rng.uniform(-10, 10), 24 + rng.uniform(-5, 14)),
                   (rng.uniform(9, 14),) * 2 + (rng.uniform(8, 12),), rgb(base, rng.uniform(0.85, 1.2)), 7, 5)
    return m


def mountain(seed, size=62.0):
    rng = random.Random(seed)
    m = Mesh()
    for _ in range(3):
        cx, cy = rng.uniform(-18, 18), rng.uniform(-18, 18)
        r, h = size * rng.uniform(0.55, 0.9), size * rng.uniform(0.8, 1.5)
        n = 9
        ring = [(cx + math.cos(i * math.tau / n) * r * rng.uniform(0.8, 1.15),
                 cy + math.sin(i * math.tau / n) * r * rng.uniform(0.8, 1.15), 0) for i in range(n)]
        mid = [((p[0] + cx) / 2 + rng.uniform(-6, 6), (p[1] + cy) / 2 + rng.uniform(-6, 6), h * rng.uniform(0.4, 0.62))
               for p in ring]
        peak = (cx + rng.uniform(-7, 7), cy + rng.uniform(-7, 7), h)
        stone = rng.choice([(132, 124, 112), (150, 134, 112), (118, 116, 118)])
        for i in range(n):
            j = (i + 1) % n
            m.quad(ring[i], ring[j], mid[j], mid[i], rgb(rng.choice([stone, (104, 126, 72)]), rng.uniform(0.85, 1.1)))
            m.tri(mid[i], mid[j], peak, rgb(stone, rng.uniform(0.95, 1.3)))
    return m


def bridge(length, width):
    m = Mesh()
    steps = int(length // 9)
    for i in range(steps):
        x = -length / 2 + (i + 0.5) * length / steps
        m.box((x, 0, 3.6), (length / steps - 1, width, 3), rgb((150, 110, 74), 0.9 + 0.2 * (i % 2)))
    for s in (-1, 1):
        m.box((0, s * width / 2, 12), (length, 2.4, 2.4), (150, 62, 44))
        for i in range(6):
            m.box((-length / 2 + i * length / 5, s * width / 2, 8), (3, 3, 13), (110, 46, 34))
    return m
