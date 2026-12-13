"""Panda3D 로 화면 밖에서 3D 장면을 그려 pygame 화면에 넘긴다.

창·입력·글자는 pygame 이 맡고, 여기서는 전장과 인물만 그린다.
게임 좌표(x 오른쪽, y 아래)는 Panda 좌표 (x, -y, 높이) 가 된다.
"""

import math
import random

import pygame
import skia
from panda3d.core import (AmbientLight, AntialiasAttrib, DirectionalLight, Fog, FrameBufferProperties,
                          GraphicsOutput, GraphicsPipe, NodePath, PerspectiveLens, Point2, Point3,
                          SamplerState, Texture, TransparencyAttrib, WindowProperties, loadPrcFileData)

from . import config as C
from . import hexmap
from . import models3d as M
from . import toon

W, H = 1280, 720
YAW, PITCH = 26.0, 50.0             # 카메라 방향: 옆으로 돌린 각, 내려다보는 각
ZOOM_MIN, ZOOM_MAX, ZOOM_START = 900.0, 2600.0, 1500.0
FOV = 34.0
SKY = (0.62, 0.62, 0.6, 1.0)

loadPrcFileData("", "window-type offscreen\n"
                    f"win-size {W} {H}\n"
                    "audio-library-name null\n"
                    "notify-level error\n"
                    "default-directnotify-level error\n"
                    "textures-power-2 none\n"
                    "sync-video false\n")

_engine = None


class _Engine:
    """ShowBase 는 한 번만 만들 수 있어 여럿이 나눠 쓴다."""

    def __init__(self):
        from direct.showbase.ShowBase import ShowBase
        self.base = ShowBase(windowType="offscreen")
        self.base.disableMouse()
        self.base.cam.node().setActive(False)          # 창의 기본 카메라는 쓰지 않는다
        self.battle = None                             # 지금의 전장 뿌리 (다른 장면을 찍을 때 숨긴다)
        self.buffer, self.cam, self.tex = self._make_buffer()
        render = self.base.render
        ambient = AmbientLight("ambient")
        ambient.setColor((0.46, 0.47, 0.55, 1))
        render.setLight(render.attachNewNode(ambient))
        sun = DirectionalLight("sun")
        sun.setColor((1.02, 0.91, 0.74, 1))
        self.sun = render.attachNewNode(sun)
        render.setLight(self.sun)
        fill = DirectionalLight("fill")
        fill.setColor((0.2, 0.22, 0.3, 1))
        fill_node = render.attachNewNode(fill)
        fill_node.setHpr(-150, -20, 0)
        render.setLight(fill_node)
        render.setShaderAuto()

    def _make_buffer(self):
        """계단 현상을 줄인 버퍼를 먼저 시도하고, 안 되면 보통 버퍼를 쓴다."""
        base = self.base
        for samples in (4, 0):
            fbp = FrameBufferProperties()
            fbp.setRgbColor(True)
            fbp.setRgbaBits(8, 8, 8, 8)
            fbp.setDepthBits(24)
            if samples:
                fbp.setMultisamples(samples)
            buffer = base.graphicsEngine.makeOutput(base.pipe, f"scene{samples}", -10, fbp,
                                                    WindowProperties.size(W, H), GraphicsPipe.BFRefuseWindow,
                                                    base.win.getGsg(), base.win)
            if buffer:
                break
        tex = Texture()
        buffer.addRenderTexture(tex, GraphicsOutput.RTMCopyRam, GraphicsOutput.RTPColor)
        buffer.setClearColor(SKY)
        lens = PerspectiveLens()
        lens.setFov(FOV, math.degrees(2 * math.atan(math.tan(math.radians(FOV / 2)) * H / W)))
        lens.setNearFar(20, 9000)
        cam = base.makeCamera(buffer, lens=lens)
        cam.reparentTo(base.render)
        return buffer, cam, tex

    def shoot(self):
        """한 장을 그려 pygame 표면으로 돌려준다."""
        self.base.graphicsEngine.renderFrame()
        data = bytes(self.tex.getRamImageAs("BGRA"))
        image = pygame.image.frombuffer(data, (W, H), "BGRA")
        return pygame.transform.flip(image, False, True)

    def sunlight(self, toward):
        """해의 방향 (장면에서 해 쪽을 가리키는 벡터)."""
        self.sun.setPos(*toward)
        self.sun.lookAt(0, 0, 0)


def engine():
    global _engine
    if _engine is None:
        _engine = _Engine()
    return _engine


def _overlay(node):
    """빛을 받지 않는 반투명 표시 (영토, 고리, 경로)."""
    node.setLightOff(1)
    node.setShaderOff(1)
    node.setTransparency(TransparencyAttrib.MAlpha)
    node.setDepthWrite(False)
    return node


def ring(radius, width, color, parts=48, start=0.0, sweep=1.0):
    m = M.Mesh()
    steps = max(1, int(parts * sweep))
    for i in range(steps):
        a0 = start + sweep * math.tau * i / steps
        a1 = start + sweep * math.tau * (i + 1) / steps
        p = [(math.cos(a) * r, math.sin(a) * r, 0) for a, r in
             ((a0, radius), (a1, radius), (a1, radius - width), (a0, radius - width))]
        m.quad(p[3], p[2], p[1], p[0], color, True)
    return _overlay(m.node("ring"))


# ------------------------------------------------------------------ 땅
def paint_ground(shadows=(), scale=0.5):
    """위에서 본 지도를 Skia 로 칠한다. shadows: [(x, y, 가로, 세로, 진하기)]"""
    width, height = int(C.MAP_W * scale), int(C.MAP_H * scale)
    surface = skia.Surface(width, height)
    c = surface.getCanvas()
    c.scale(scale, scale)
    rng = random.Random(7)
    c.drawRect(skia.Rect.MakeWH(C.MAP_W, C.MAP_H), toon.fill((128, 138, 76)))

    def soft(x, y, r, col, alpha):
        paint = skia.Paint()
        paint.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r,
                                                       [toon.color(col, alpha), toon.color(col, 0)]))
        c.drawCircle(x, y, r, paint)

    for _ in range(700):
        soft(rng.uniform(0, C.MAP_W), rng.uniform(0, C.MAP_H), rng.uniform(60, 220),
             rng.choice([(96, 118, 58), (158, 150, 90), (172, 144, 92), (108, 132, 66)]), 170)
    for _ in range(22000):
        x, y = rng.uniform(0, C.MAP_W), rng.uniform(0, C.MAP_H)
        c.drawLine(x, y, x + rng.uniform(-3, 3), y - rng.uniform(4, 10),
                   toon.stroke(rng.choice([(90, 110, 48), (176, 170, 104), (110, 132, 60)]), 2.0, 190))

    cities = {spec[0]: hexmap.center(spec[2], spec[3]) for spec in C.CITIES}
    links = [("luoyang", other) for other in ("hanzhong", "changsha", "changan", "shouchun", "hefei", "jingzhou")]
    links += [("chengdu", "hanzhong"), ("chengdu", "changsha"), ("xuchang", "changan"), ("xuchang", "shouchun"),
              ("jianye", "hefei"), ("jianye", "jingzhou"), ("hanzhong", "changan"), ("shouchun", "hefei"),
              ("jingzhou", "changsha")]
    for width_, col, alpha in ((44, (138, 108, 70), 130), (28, (190, 160, 112), 235)):
        for a, b in links:
            road = skia.Path()
            (x0, y0), (x1, y1) = cities[a], cities[b]
            road.moveTo(x0, y0)
            road.quadTo((x0 + x1) / 2 + (y1 - y0) * 0.09, (y0 + y1) / 2 - (x1 - x0) * 0.09, x1, y1)
            c.drawPath(road, toon.stroke(col, width_, alpha))

    for row in range(C.ROWS):                                   # 숲 바닥과 산 밑
        for col in range(C.COLS):
            kind = hexmap.terrain(col, row)
            x, y = hexmap.center(col, row)
            if kind == hexmap.FOREST:
                soft(x, y, 92, (58, 88, 46), 190)
            elif kind == hexmap.MOUNTAIN:
                soft(x, y, 100, (132, 116, 90), 210)

    def shadow(x, y, rx, ry, alpha):
        for k, part in ((1.0, 0.5), (0.72, 0.5)):
            c.drawOval(skia.Rect.MakeXYWH(x - rx * k, y - ry * k, rx * 2 * k, ry * 2 * k),
                       toon.fill((24, 22, 30), int(alpha * part)))

    for x, y, rx, ry, alpha in shadows:
        shadow(x, y, rx, ry, alpha)
    for spec in C.CITIES:
        x, y = hexmap.center(spec[2], spec[3])
        half = 122 if spec[5] else 82
        c.drawRect(skia.Rect.MakeLTRB(x - half + 14, y - half + 14, x + half + 24, y + half + 24),
                   toon.fill((24, 22, 30), 90))

    for _, a, mid, b in hexmap.river_segments():
        course = skia.Path()
        course.moveTo(*a)
        tx, ty = (b[0] - a[0]) / (2 * C.RIVER_HALF_LEN), (b[1] - a[1]) / (2 * C.RIVER_HALF_LEN)
        steps = 10
        for i in range(1, steps + 1):
            t = i / steps
            bend = math.sin(t * math.pi * 3) * 16
            course.lineTo(a[0] + (b[0] - a[0]) * t - ty * bend, a[1] + (b[1] - a[1]) * t + tx * bend)
        for width_, col in ((136, (178, 160, 110)), (112, (132, 122, 86)), (94, (66, 126, 140)),
                            (64, (52, 108, 132)), (30, (44, 94, 124))):
            c.drawPath(course, toon.stroke(col, width_))
        for _ in range(110):
            t, across = rng.random(), rng.uniform(-36, 36)
            x = a[0] + (b[0] - a[0]) * t - ty * across
            y = a[1] + (b[1] - a[1]) * t + tx * across
            length = rng.uniform(8, 22)
            c.drawLine(x, y, x + tx * length, y + ty * length, toon.stroke((196, 224, 222), 2.6, 150))

    for spec in C.CITIES:                                       # 성 둘레의 밭
        x, y = hexmap.center(spec[2], spec[3])
        soft(x, y, 210, (178, 156, 108), 220)
        for _ in range(9):
            angle, far = rng.uniform(0, math.tau), rng.uniform(175, 290)
            fx, fy = x + math.cos(angle) * far, y + math.sin(angle) * far
            if not hexmap.passable(*hexmap.cell_at(fx, fy)):
                continue
            w, h = rng.uniform(56, 96), rng.uniform(40, 66)
            c.drawRect(skia.Rect.MakeXYWH(fx - w / 2, fy - h / 2, w, h),
                       toon.fill(rng.choice([(176, 160, 78), (140, 150, 66), (160, 128, 74)]), 215))
            for i in range(1, 7):
                px = fx - w / 2 + w * i / 7
                c.drawLine(px, fy - h / 2, px, fy + h / 2, toon.stroke((108, 100, 50), 2.6, 160))
    return surface


class BattleScene:
    """전장 지도와 그 위의 성·부대."""

    def __init__(self):
        self.eng = engine()
        self.root = NodePath("battle")
        self.root.reparentTo(self.eng.base.render)
        if self.eng.battle:
            self.eng.battle.removeNode()
        self.eng.battle = self.root
        self.shadows = []
        self._build_nature()
        self.ground_surface = paint_ground(self.shadows)
        self._build_ground()
        self.city_nodes = {}
        self.city_owner = {}
        self.city_models = {}            # (주인, 본거지인가) -> 모델
        self.territory = None
        self.territory_key = None
        self.units = {}                  # 부대 id -> (노드, 키)
        self.squads = {}                 # 모델 캐시
        self.rings = {}
        self.paths = NodePath("paths")
        self.paths.reparentTo(self.root)
        self.focus = [C.CENTER[0], C.CENTER[1]]
        self.distance = ZOOM_START
        self._prebuild()
        for spec in C.CITIES:
            self._city_model(spec[4], spec[5])
        for faction in C.FACTIONS:
            if faction != C.NEUTRAL:
                self._city_model(faction, False)
        self.fog = Fog("haze")
        self.fog.setColor(SKY[0], SKY[1], SKY[2])
        self.aim()

    # ------------------------------------------------------------- 만들기
    def _build_ground(self):
        surface = self.ground_surface
        width, height = surface.width(), surface.height()
        arr = surface.makeImageSnapshot().toarray(colorType=skia.kBGRA_8888_ColorType)
        tex = Texture("ground")
        tex.setup2dTexture(width, height, Texture.T_unsigned_byte, Texture.F_rgb)
        tex.setRamImage(arr[::-1, :, :3].tobytes())
        tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        tex.setAnisotropicDegree(8)
        from panda3d.core import CardMaker
        card = CardMaker("ground")
        card.setFrame(0, C.MAP_W, 0, C.MAP_H)
        ground = self.root.attachNewNode(card.generate())
        ground.setP(-90)
        ground.setPos(0, -C.MAP_H, 0)
        ground.setTexture(tex)
        edge = M.Mesh()                                          # 지도 바깥
        big = 3000
        edge.quad((-big, -C.MAP_H - big, -1.5), (C.MAP_W + big, -C.MAP_H - big, -1.5),
                  (C.MAP_W + big, big, -1.5), (-big, big, -1.5), (96, 104, 66))
        edge.node("edge").reparentTo(self.root)

    def _build_nature(self):
        rng = random.Random(23)
        trees = [M.tree(100 + i, i % 2 == 0) for i in range(8)]
        peaks = [M.mountain(300 + i) for i in range(5)]
        small = M.Mesh()
        small.add(peaks[0], scale=0.35)
        deck = M.bridge(150, 62)
        chunks = {}

        def add(x, y, mesh, heading=None, scale=1.0, shade=0.0):
            if shade:
                size = shade * scale
                self.shadows.append((x + size * 0.45, y + size * 0.3, size, size * 0.75, 110))
            key = (int(x // 700), int(y // 700))
            chunk = chunks.setdefault(key, M.Mesh())
            chunk.add(mesh, pos=(x, -y, 0), heading=rng.uniform(0, math.tau) if heading is None else heading,
                      scale=scale)

        cities = [hexmap.center(c[2], c[3]) for c in C.CITIES]

        def open_spot(x, y, gap):
            return all(math.hypot(x - cx, y - cy) > gap for cx, cy in cities)

        for row in range(C.ROWS):
            for col in range(C.COLS):
                kind = hexmap.terrain(col, row)
                x, y = hexmap.center(col, row)
                if kind == hexmap.MOUNTAIN:
                    add(x, y, rng.choice(peaks), scale=rng.uniform(0.9, 1.15), shade=62)
                elif kind == hexmap.FOREST:
                    for _ in range(6):
                        add(x + rng.uniform(-44, 44), y + rng.uniform(-44, 44), rng.choice(trees),
                            scale=rng.uniform(0.8, 1.2), shade=17)
                elif kind == hexmap.PLAIN and open_spot(x, y, 260) and rng.random() < 0.07:
                    add(x + rng.uniform(-30, 30), y + rng.uniform(-30, 30), rng.choice(trees),
                        scale=rng.uniform(0.6, 0.9), shade=17)
        for _, a, mid, b in hexmap.river_segments():             # 다리
            across = math.atan2(-(b[1] - a[1]), b[0] - a[0]) + math.pi / 2
            add(mid[0], mid[1], deck, heading=across)
        for i in range(0, int(C.MAP_W), 150):                    # 지도 둘레의 산줄기
            for y in (rng.uniform(-120, -20), C.MAP_H + rng.uniform(20, 120)):
                add(i, y, rng.choice(peaks), scale=rng.uniform(1.4, 2.4))
        for j in range(0, int(C.MAP_H), 150):
            for x in (rng.uniform(-140, -30), C.MAP_W + rng.uniform(30, 140)):
                add(x, j, rng.choice(peaks), scale=rng.uniform(1.4, 2.4))
        houses = [M.house(random.Random(400 + i)) for i in range(6)]
        for cx, cy in cities:                                    # 성 밖 마을
            for _ in range(7):
                angle, far = rng.uniform(0, math.tau), rng.uniform(190, 280)
                x, y = cx + math.cos(angle) * far, cy + math.sin(angle) * far
                if hexmap.passable(*hexmap.cell_at(x, y)):
                    add(x, y, rng.choice(houses), heading=rng.choice((0.0, math.pi / 2)), scale=0.9, shade=24)
        for mesh in chunks.values():
            mesh.node("nature").reparentTo(self.root)

    def _prebuild(self):
        self.soldiers = {(f, k, frame): M.soldier(f, k, frame)
                         for f in C.FACTIONS for k in C.KINDS for frame in (0, 2)}
        self.riders = {(f, spec[0], frame): M.rider(f, spec[0], frame)
                       for f in C.FACTIONS for spec in C.GENERALS[f] for frame in (0, 2)}

    def _squad(self, faction, kind, count, frame, name):
        key = (faction, kind, count, frame, name)
        if key not in self.squads:
            mesh = M.Mesh()
            one = self.soldiers[(faction, kind, frame)]
            cols = 4 if count > 6 else 3
            gap = 30 if kind == "cav" else 22
            for i in range(count):
                row, col = divmod(i, cols)
                mesh.add(one, pos=(-row * gap * 1.15 - 4, (col - (cols - 1) / 2) * gap, 0), scale=0.4)
            mesh.add(self.riders[(faction, name, frame)], pos=(38, 0, 0), scale=0.62)
            flag = M.banner(faction)
            mesh.add(flag, pos=(14, cols * gap / 2 + 6, 0), scale=0.82)
            spots = [(row_col[0], row_col[1], 8) for row_col in
                     ((-(i // cols) * gap * 1.15 - 4, (i % cols - (cols - 1) / 2) * gap) for i in range(count))]
            spots.append((38, 0, 17))
            for x, y, r in spots:
                pts = [(x + math.cos(a * math.tau / 8) * r + 3, y + math.sin(a * math.tau / 8) * r - 3, 0.9)
                       for a in range(8)]
                for i in range(1, 7):
                    mesh.tri(pts[0], pts[i], pts[i + 1], (0.16, 0.17, 0.11, 1.0))
            self.squads[key] = mesh.node("squad")
        return self.squads[key]

    def _city_model(self, owner, hq):
        key = (owner, hq)
        if key not in self.city_models:
            mesh = M.city(owner, hq, 500 + owner * 2 + hq)
            flag = M.banner(owner)
            reach = 122 if hq else 82
            for sx in (-40, 40):
                mesh.add(flag, pos=(sx, -reach - 14, 0), scale=0.9)
            self.city_models[key] = mesh.node("city")
        return self.city_models[key]

    # ------------------------------------------------------------- 갱신
    def set_cities(self, owners):
        """owners: {도시 id: 주인}. 주인이 바뀐 성만 다시 짓는다."""
        changed = False
        for spec in C.CITIES:
            ident = spec[0]
            owner = owners[ident]
            if self.city_owner.get(ident) == owner:
                continue
            changed = True
            self.city_owner[ident] = owner
            if ident in self.city_nodes:
                self.city_nodes[ident].removeNode()
            x, y = hexmap.center(spec[2], spec[3])
            node = self.root.attachNewNode(ident)
            self._city_model(owner, spec[5]).instanceTo(node)
            node.setPos(x, -y, 0)
            self.city_nodes[ident] = node
        if changed:
            self._paint_territory(owners)

    def _paint_territory(self, owners):
        if self.territory:
            self.territory.removeNode()
        held = {}
        for spec in C.CITIES:
            owner = owners[spec[0]]
            if owner == C.NEUTRAL:
                continue
            for row in range(C.ROWS):
                for col in range(C.COLS):
                    d = hexmap.hex_distance((col, row), (spec[2], spec[3]))
                    if d <= C.TERRITORY and (d < held.get((col, row), (9, 0))[0]):
                        held[(col, row)] = (d, owner)
        mesh = M.Mesh()
        for (col, row), (_, owner) in held.items():
            x, y = hexmap.center(col, row)
            y = -y
            color = C.FACTION_COLORS[owner]
            pts = [(x + math.cos(math.radians(60 * i + 30)) * C.HEX * 0.96,
                    y + math.sin(math.radians(60 * i + 30)) * C.HEX * 0.96, 0.8) for i in range(6)]
            inner = [(x + (p[0] - x) * 0.9, y + (p[1] - y) * 0.9, 0.8) for p in pts]
            for i in range(6):
                j = (i + 1) % 6
                mesh.tri((x, y, 0.8), inner[i], inner[j], M.rgb(color, 1.15, 0.13))
                mesh.quad(inner[i], pts[i], pts[j], inner[j], M.rgb(color, 1.5, 0.5))
        self.territory = _overlay(mesh.node("territory"))
        self.territory.reparentTo(self.root)

    def set_armies(self, armies, clock, selected, mine):
        """armies: [(id, 진영, 병종, 병력, 이름, x, y, 방향, 움직임, 싸움)]"""
        seen = set()
        for uid, faction, kind, troops, name, x, y, heading, moving, fighting in armies:
            seen.add(uid)
            count = max(3, min(12, int(troops // 400) + 1))
            frame = 0 if not (moving or fighting) else (0 if int(clock * 4 + uid) % 2 else 2)
            key = (faction, kind, count, frame, name)
            holder = self.units.get(uid)
            if holder is None:
                node = self.root.attachNewNode(f"army{uid}")
                mark = ring(48, 6, M.rgb(C.FACTION_COLORS[faction], 1.3, 0.85))
                mark.reparentTo(node)
                mark.setZ(1.6)
                holder = self.units[uid] = [node, None, None, mark]
            node = holder[0]
            if holder[1] != key:
                if holder[2]:
                    holder[2].removeNode()
                holder[1] = key
                holder[2] = self._squad(*key).instanceUnderNode(node, "body")
            if fighting:
                heading = math.atan2(fighting[1] - y, fighting[0] - x)
                lunge = max(0.0, math.sin(clock * 9 + uid)) * 7
            else:
                lunge = 0.0
            node.setPos(x, -y, 0)
            holder[2].setH(-math.degrees(heading))
            holder[2].setPos(math.cos(heading) * lunge, -math.sin(heading) * lunge, 0)
            holder[3].setColorScale((2.2, 2.0, 0.6, 1) if uid == selected else (1, 1, 1, 1 if mine == faction else 0.7))
            holder[3].setScale(1.18 if uid == selected else 1.0)
        for uid in [u for u in self.units if u not in seen]:
            self.units.pop(uid)[0].removeNode()

    def set_paths(self, routes, clock):
        """routes: [(점 목록, 선택 여부)]. 진군로를 점선으로 그린다."""
        self.paths.removeNode()
        mesh = M.Mesh()
        for points, chosen in routes:
            color = (1.0, 0.86, 0.3, 0.9) if chosen else (1.0, 1.0, 1.0, 0.45)
            carry = (clock * 40) % 26
            dots = []
            for (ax, ay), (bx, by) in zip(points, points[1:]):
                length = math.hypot(bx - ax, by - ay)
                if length < 1:
                    continue
                ux, uy = (bx - ax) / length, (by - ay) / length
                d = carry
                while d < length:
                    tip = (ax + ux * (d + 12), -(ay + uy * (d + 12)), 2.4)
                    left = (ax + ux * d - uy * 7, -(ay + uy * d + ux * 7), 2.4)
                    right = (ax + ux * d + uy * 7, -(ay + uy * d - ux * 7), 2.4)
                    dots += (left, tip, right)          # 위에서 볼 때 반시계가 앞면
                    d += 26
                carry = d - length
            mesh.flat(dots, color)
        self.paths = _overlay(mesh.node("paths"))
        self.paths.reparentTo(self.root)

    # ------------------------------------------------------------- 카메라
    def aim(self):
        x, y = self.focus
        d = self.distance
        flat = d * math.cos(math.radians(PITCH))
        yaw = math.radians(YAW)
        cam = self.eng.cam
        cam.setPos(x + math.sin(yaw) * flat, -y - math.cos(yaw) * flat, d * math.sin(math.radians(PITCH)))
        cam.lookAt(x, -y, 0)

    def pan(self, sx, sy):
        """화면 기준 방향(오른쪽, 아래)으로 화면 픽셀만큼 옮긴다."""
        unit = self.distance * 2 * math.tan(math.radians(FOV / 2)) / W
        yaw = math.radians(YAW)
        right = (math.cos(yaw), -math.sin(yaw))                  # 게임 좌표
        down = (math.sin(yaw), math.cos(yaw))
        stretch = 1 / math.sin(math.radians(PITCH))
        self.focus[0] += (right[0] * sx + down[0] * sy * stretch) * unit
        self.focus[1] += (right[1] * sx + down[1] * sy * stretch) * unit
        self.focus[0] = max(200, min(C.MAP_W - 200, self.focus[0]))
        self.focus[1] = max(200, min(C.MAP_H - 200, self.focus[1]))

    def zoom(self, steps):
        self.distance = max(ZOOM_MIN, min(ZOOM_MAX, self.distance * (0.88 ** steps)))

    def look_at(self, x, y):
        self.focus = [x, y]
        self.pan(0, 0)

    def project(self, x, y, z=0.0):
        """게임 좌표의 점이 화면의 어디에 보이는지. 카메라 뒤면 화면 밖 좌표."""
        cam = self.eng.cam
        rel = cam.getRelativePoint(self.eng.base.render, Point3(x, -y, z))
        if rel.y <= 1:
            return -9999.0, -9999.0
        out = Point2()
        cam.node().getLens().project(rel, out)
        return (out.x + 1) * W / 2, (1 - out.y) * H / 2

    def pick_ground(self, sx, sy):
        """화면의 점 아래 땅의 게임 좌표. 하늘이면 None."""
        cam = self.eng.cam
        near, far = Point3(), Point3()
        cam.node().getLens().extrude(Point2(sx / W * 2 - 1, 1 - sy / H * 2), near, far)
        near = self.eng.base.render.getRelativePoint(cam, near)
        far = self.eng.base.render.getRelativePoint(cam, far)
        if abs(far.z - near.z) < 1e-6:
            return None
        t = near.z / (near.z - far.z)
        if t < 0:
            return None
        return near.x + (far.x - near.x) * t, -(near.y + (far.y - near.y) * t)

    def render(self):
        self.root.show()
        self.aim()
        self.eng.sunlight((-550, -450, 700))
        return self.eng.shoot()

    def hide(self):
        self.root.hide()


# ---------------------------------------------------------------- 시작 화면
CAST = [("유비", "관우", "장비"), ("조조", "하후돈", "허저"), ("손권", "주유", "감녕")]


def title_picture(faction):
    """군주를 가운데 세우고 두 장수와 병사들이 마을 앞에 선 장면."""
    eng = engine()
    if eng.battle:
        eng.battle.hide()
    root = NodePath("title")
    root.reparentTo(eng.base.render)
    rng = random.Random(31 + faction)
    stage = M.Mesh()
    stage.quad((-900, -500, 0), (900, -500, 0), (900, 1100, 0), (-900, 1100, 0), (168, 138, 106))
    for _ in range(260):
        stage.ball((rng.uniform(-420, 420), rng.uniform(-160, 500), 0), (rng.uniform(1, 5),) * 2 + (1.0,),
                   rng.choice([(140, 112, 86), (190, 162, 126), (122, 100, 76)]), 5, 3)
    for x, y, s in ((-430, 520, 6.4), (-190, 610, 5.2), (210, 640, 5.6), (450, 500, 6.8), (30, 800, 6.0),
                    (-620, 330, 6.0), (640, 300, 6.2)):
        stage.add(M.house(rng), pos=(x * 1.35, y * 1.45, 0), scale=s * 0.9)
    ranks = [M.soldier(faction, "spear", f) for f in (0, 2)]
    for row in range(4):
        y = 95 + row * 62
        x = -330 - row * 40 + rng.uniform(0, 24)
        while x < 330 + row * 40:
            stage.add(rng.choice(ranks), pos=(x, y + rng.uniform(-8, 8), 0), heading=-math.pi / 2,
                      tint=rng.uniform(0.88, 1.06))
            x += rng.uniform(40, 52)
    stage.node("stage").reparentTo(root)
    lord, left, right = CAST[faction]
    for name, x, y, scale in ((left, -74, 14, 1.12), (lord, 0, -16, 1.02), (right, 76, 12, 1.08)):
        mesh = M.Mesh()
        stance = M.human(faction, M.LOOKS[name], 1, hi=True)
        mesh.add(stance, pos=(x, y, 0), heading=-math.pi / 2 + (-x / 300), scale=scale)
        for r, k in ((24, 0.82), (16, 0.7)):
            pts = [(x + math.cos(a * math.tau / 14) * r + 6, y + math.sin(a * math.tau / 14) * r * 0.7 + 3,
                    0.3 + (24 - r) * 0.02) for a in range(14)]
            for i in range(1, 13):
                mesh.tri(pts[0], pts[i], pts[i + 1], (0.66 * k, 0.54 * k, 0.41 * k, 1.0))
        mesh.node(name).reparentTo(root)
    cam = eng.cam
    cam.setPos(0, -345, 100)
    cam.lookAt(0, 0, 62)
    eng.sunlight((-420, -640, 560))
    fog = Fog("dust")
    fog.setColor(SKY[0] * 1.06, SKY[1] * 0.98, SKY[2] * 0.9)
    fog.setExpDensity(0.0011)
    root.setFog(fog)
    image = eng.shoot()
    root.removeNode()
    return image


def title_name_positions():
    """시작 화면에서 두 장수의 이름표 자리."""
    return (W * 0.22, 500), (W * 0.79, 500)


def portrait(faction, name, size=112):
    """책사·장수의 얼굴 그림."""
    eng = engine()
    if eng.battle:
        eng.battle.hide()
    root = NodePath("portrait")
    root.reparentTo(eng.base.render)
    lk = M.LOOKS.get(name) or M.look("short" if faction == C.SHU else ("long" if faction == C.WU else None),
                                     helm="crown", cape=False)
    mesh = M.human(faction, lk, 1, hi=True)
    mesh.node("bust").reparentTo(root)
    root.setH(-90 + 16)
    cam = eng.cam
    cam.setPos(0, -92, 90)
    cam.lookAt(0, 0, 84)
    eng.sunlight((-160, -200, 140))
    image = eng.shoot()
    root.removeNode()
    crop = image.subsurface(pygame.Rect(W / 2 - 210, H / 2 - 210, 420, 420))
    out = pygame.Surface((size, size), pygame.SRCALPHA)
    out.blit(pygame.transform.smoothscale(crop, (size, size)), (0, 0))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (size // 2, size // 2), size // 2 - 2)
    out.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.circle(out, (214, 166, 72), (size // 2, size // 2), size // 2 - 2, 4)
    return out
