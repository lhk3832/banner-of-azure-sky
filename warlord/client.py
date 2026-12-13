"""pygame 클라이언트: 군주 고르기, 마우스로 지휘하기, 서버 통신."""

import json
import os
import queue
import socket
import threading
import time

import pygame

from . import config as C
from . import render
from . import scene3d
from .render import CREAM, GOLD, H, W, GameView, Renderer
from .toon import INK, panel, shade, text
from .tutorial import Tutorial


class Connection:
    def __init__(self, host, port, faction):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.inbox = queue.Queue()
        self.closed = False
        self.send({"t": "join", "faction": faction})
        self.file = self.sock.makefile("rb")
        hello = json.loads(self.file.readline() or b'{"t":"error","text":"server closed"}')
        if hello["t"] != "welcome":
            self.close()
            raise ConnectionError(hello.get("text", "접속이 거절되었습니다."))
        self.sock.settimeout(None)
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        try:
            for line in self.file:
                self.inbox.put(json.loads(line))
        except (OSError, ValueError):
            pass
        self.closed = True

    def send(self, msg):
        try:
            self.sock.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
        except OSError:
            self.closed = True

    def close(self):
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


# 한글 입력 상태에서도 조작되도록 글자가 아닌 물리 키 위치(스캔코드)를 쓴다.
PAN_KEYS = {pygame.KSCAN_W: (0, -1), pygame.KSCAN_UP: (0, -1), pygame.KSCAN_S: (0, 1),
            pygame.KSCAN_DOWN: (0, 1), pygame.KSCAN_A: (-1, 0), pygame.KSCAN_LEFT: (-1, 0),
            pygame.KSCAN_D: (1, 0), pygame.KSCAN_RIGHT: (1, 0)}
NUMBER_KEYS = {pygame.KSCAN_1: 0, pygame.KSCAN_2: 1, pygame.KSCAN_3: 2, pygame.KSCAN_4: 3, pygame.KSCAN_5: 4}
ENTER = (pygame.K_RETURN, pygame.K_KP_ENTER)
PAN_SPEED = 900.0


class Client:
    def __init__(self, screen, host, port, save_path=os.path.join("saves", "tutorial.json")):
        self.screen = screen
        self.host, self.port = host, port
        self.faction = C.SHU
        self.tutorial_path = save_path
        self.want_tutorial = not Tutorial.is_done(save_path)
        self.tutorial = None
        self.error = ""
        self.conn = None
        self.renderer = None
        self.pictures = {}
        self.scene = "title"
        self.running = True
        self.quit_armed = 0.0
        self.buttons = {f: pygame.Rect(150 + f * 232, 590, 216, 96) for f in C.FACTIONS}
        self.buttons["start"] = pygame.Rect(882, 582, 248, 72)
        self.buttons["tutorial"] = pygame.Rect(896, 664, 230, 34)

    # ------------------------------------------------------------- 시작 화면
    def draw_title(self):
        screen = self.screen
        if self.faction not in self.pictures:
            self.pictures[self.faction] = scene3d.title_picture(self.faction)
        screen.blit(self.pictures[self.faction], (0, 0))
        veil = pygame.Surface((W, 180), pygame.SRCALPHA)
        for y in range(180):
            pygame.draw.line(veil, (14, 8, 8, min(215, y * 2)), (0, y), (W, y))
        screen.blit(veil, (0, H - 180))
        text(screen, "창천의 깃발", (30, 48), 54, (255, 226, 140), title=True, anchor="midleft", weight=12,
             gradient_to=(228, 130, 52))
        text(screen, "삼국지 · 군주가 되어 적의 본거지를 차지하라", (34, 92), 18, anchor="midleft")
        for x, name in zip((W * 0.22, W * 0.79), scene3d.CAST[self.faction][1:]):
            box = pygame.Rect(x - 40, 498, 80, 32)
            pygame.draw.rect(screen, (24, 16, 14), box, border_radius=8)
            text(screen, name, box.center, 20, CREAM, anchor="center", weight=3)
        text(screen, C.FACTION_MOTTOS[self.faction], (W / 2, 560), 24, anchor="center")
        for faction in C.FACTIONS:
            r = self.buttons[faction]
            chosen = self.faction == faction
            panel(screen, r, "wood")
            pygame.draw.rect(screen, shade(C.FACTION_COLORS[faction], 1.0 if chosen else 0.55), r.inflate(-16, -16),
                             border_radius=10)
            if chosen:
                pygame.draw.rect(screen, GOLD, r.inflate(4, 4), 4, border_radius=18)
            text(screen, C.LORD_NAMES[faction], (r.centerx, r.y + 35), 34, title=True, anchor="center")
            text(screen, f"{C.FACTION_HANJA[faction]} {C.FACTION_NAMES[faction]}", (r.centerx, r.y + 67), 16,
                 anchor="center", weight=3)
        r = self.buttons["start"]
        panel(screen, r, "red")
        text(screen, "출 진  !", r.center, 36, title=True, anchor="center")
        r = self.buttons["tutorial"]
        check = pygame.Rect(r.x + 14, r.y + 6, 22, 22)
        pygame.draw.rect(screen, (255, 252, 240), check, border_radius=5)
        pygame.draw.rect(screen, INK, check, 3, border_radius=5)
        if self.want_tutorial:
            pygame.draw.lines(screen, (226, 76, 52), False,
                              [(check.x + 4, check.y + 10), (check.x + 10, check.y + 17),
                               (check.x + 22, check.y + 1)], 5)
        text(screen, "책사의 가르침 (F1)", (check.right + 10, r.centery), 17, anchor="midleft", weight=3)
        if self.error:
            text(screen, self.error, (W / 2, 528), 20, (255, 214, 190), anchor="center")

    def title_event(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in ENTER:
                self.start()
            elif e.key in (pygame.K_TAB, pygame.K_RIGHT):
                self.faction = (self.faction + 1) % len(C.FACTIONS)
            elif e.key == pygame.K_LEFT:
                self.faction = (self.faction - 1) % len(C.FACTIONS)
            elif e.key == pygame.K_F1:
                self.want_tutorial = not self.want_tutorial
            elif e.key == pygame.K_ESCAPE:
                self.running = False
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for faction in C.FACTIONS:
                if self.buttons[faction].collidepoint(e.pos):
                    self.faction = faction
            if self.buttons["tutorial"].collidepoint(e.pos):
                self.want_tutorial = not self.want_tutorial
            elif self.buttons["start"].collidepoint(e.pos):
                self.start()

    def start(self):
        self.draw_title()
        text(self.screen, "전장 지도를 펼치는 중…", (W / 2, 528), 24, anchor="center")
        pygame.display.flip()
        try:
            if self.renderer is None:
                self.renderer = Renderer(self.screen)
            self.conn = Connection(self.host, self.port, self.faction)
        except (OSError, ValueError) as exc:
            self.error = f"접속하지 못했습니다: {exc}"
            return
        self.error = ""
        self.scene = "game"
        self.view = GameView()
        self.held = set()
        self.chat = None
        self.chat_composing = ""
        self.show_help = False
        self.selected = None
        self.drag = None             # 우클릭 끌기: [시작점, 직전 점, 끌었는지]
        self.framed = False
        self.tutorial = Tutorial(self.faction, self.tutorial_path) if self.want_tutorial else None

    # ------------------------------------------------------------- 게임
    def leave(self, message=""):
        if self.conn:
            self.conn.close()
            self.conn = None
        self.scene = "title"
        if self.tutorial and not self.tutorial.active:
            self.want_tutorial = False
        self.error = message
        pygame.key.stop_text_input()

    def end_chat(self, send):
        value = ((self.chat or "") + self.chat_composing).strip()
        if send and value:
            self.conn.send({"t": "chat", "text": value[:60]})
        self.chat, self.chat_composing = None, ""
        pygame.key.stop_text_input()

    def note(self, action):
        if self.tutorial:
            self.tutorial.note(action)

    def army(self, uid):
        state = self.view.state
        return next((a for a in state["a"] if a["id"] == uid), None) if state else None

    def select(self, uid, look=False):
        a = self.army(uid)
        if not a or a["f"] != self.faction:
            return
        self.selected = uid
        self.note("select")
        if look:
            self.renderer.scene.look_at(a["x"], a["y"])

    def command(self, kind, **extra):
        a = self.army(self.selected)
        if not a:
            self.view.say("먼저 장수를 고르십시오.", GOLD, 3.0)
            return False
        self.conn.send({"t": kind, "a": self.selected, **extra})
        return True

    def click(self, pos):
        if not self.view.state:
            return
        kind, value = self.renderer.pick(pos)
        if kind == "roster":
            self.select(value, look=value == self.selected)
        elif kind == "button":
            self.act(value)
        elif kind == "minimap":
            self.renderer.scene.look_at(*value)
            self.note("camera")
        elif kind == "army":
            if value["f"] == self.faction:
                self.select(value["id"])
            elif self.command("army", v=value["id"]):
                self.note("attack")
        elif kind == "city":
            city = next(c for c in self.view.state["c"] if c["id"] == value)
            if self.command("city", v=value) and city["owner"] != self.faction:
                self.note("attack")
        elif kind == "ground" and self.selected:
            if self.command("move", x=value[0], y=value[1]):
                self.note("move")

    def act(self, name):
        if name == "recall":
            if self.command("recall"):
                self.note("recall")
        elif name == "stop":
            self.command("stop")

    def game_event(self, e):
        if e.type == pygame.WINDOWFOCUSLOST:
            self.held.clear()
            self.drag = None
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                self.click(e.pos)
            elif e.button in (2, 3):
                self.drag = [e.pos, e.pos, False]
        elif e.type == pygame.MOUSEMOTION and self.drag:
            start, last, moved = self.drag
            moved = moved or abs(e.pos[0] - start[0]) + abs(e.pos[1] - start[1]) > 6
            if moved:
                self.renderer.scene.pan(last[0] - e.pos[0], last[1] - e.pos[1])
                self.note("camera")
            self.drag = [start, e.pos, moved]
        elif e.type == pygame.MOUSEBUTTONUP and e.button in (2, 3):
            if self.drag and not self.drag[2]:
                self.selected = None                    # 우클릭: 선택 해제
            self.drag = None
        elif e.type == pygame.MOUSEWHEEL:
            self.renderer.scene.zoom(e.y)
            self.note("camera")
        elif self.chat is not None:
            if e.type == pygame.TEXTINPUT:
                self.chat = (self.chat + e.text)[:60]
                self.chat_composing = ""
            elif e.type == pygame.TEXTEDITING:
                self.chat_composing = e.text
            elif e.type == pygame.KEYDOWN:
                if e.key in ENTER:
                    self.end_chat(True)
                elif e.key == pygame.K_ESCAPE:
                    self.end_chat(False)
                elif e.key == pygame.K_BACKSPACE and not self.chat_composing:
                    self.chat = self.chat[:-1]
        elif e.type == pygame.KEYUP:
            self.held.discard(e.scancode)
        elif e.type == pygame.KEYDOWN:
            self.key(e)

    def key(self, e):
        code = e.scancode
        self.held.add(code)
        if e.key in ENTER:
            self.chat = ""
            self.held.clear()
            pygame.key.start_text_input()
        elif e.key == pygame.K_ESCAPE:
            if self.selected:
                self.selected = None
            elif time.time() < self.quit_armed:
                self.leave()
            else:
                self.quit_armed = time.time() + 2.0
                self.view.say("Esc를 한 번 더 누르면 전장을 떠납니다.", GOLD, 2.0)
        elif e.key == pygame.K_F12:
            self.save_screenshot()
        elif e.key == pygame.K_F1:
            self.tutorial = Tutorial(self.faction, self.tutorial_path)
        elif code == pygame.KSCAN_H:
            self.show_help = not self.show_help
        elif code == pygame.KSCAN_T:
            if self.tutorial and self.tutorial.active:
                self.tutorial.skip()
        elif code in NUMBER_KEYS and self.view.state:
            name = C.GENERALS[self.faction][NUMBER_KEYS[code]][0]
            a = next((a for a in self.view.state["a"] if a["n"] == name and a["f"] == self.faction), None)
            if a:
                self.select(a["id"], look=True)
        elif code == pygame.KSCAN_SPACE:
            a = self.army(self.selected)
            if a:
                self.renderer.scene.look_at(a["x"], a["y"])
        elif code == pygame.KSCAN_R:
            self.act("recall")
        elif code == pygame.KSCAN_X:
            self.act("stop")

    def save_screenshot(self):
        os.makedirs("screenshots", exist_ok=True)
        path = os.path.join("screenshots", time.strftime("shot_%Y%m%d_%H%M%S.png"))
        pygame.image.save(self.screen, path)
        self.view.say(f"화면을 저장했습니다: {path}", GOLD, 4.0)

    def game_frame(self, dt):
        while not self.conn.inbox.empty():
            msg = self.conn.inbox.get()
            if msg.get("t") == "state":
                self.view.apply(msg)
        if self.conn.closed:
            self.leave("서버와의 연결이 끊어졌습니다.")
            return
        self.view.update(dt)
        state = self.view.state
        if not state:
            return
        scene = self.renderer.scene
        if not self.framed:
            home = next(c for c in C.CITIES if c[5] and c[4] == self.faction)
            from .hexmap import center
            x, y = center(home[2], home[3])
            scene.distance = scene3d.ZOOM_START + 250
            scene.look_at(x + (C.CENTER[0] - x) * 0.08, y + 150)          # 성문 앞의 장수들까지
            self.framed = True
        if self.chat is None:
            moves = [PAN_KEYS[k] for k in self.held if k in PAN_KEYS]
            if moves:
                sx, sy = sum(m[0] for m in moves), sum(m[1] for m in moves)
                scene.pan(sx * PAN_SPEED * dt, sy * PAN_SPEED * dt)
                self.note("camera")
        if self.selected and not self.army(self.selected):
            self.selected = None
        if self.tutorial and state["winner"] is None:
            self.tutorial.update(state, dt)
        ui = {"selected": self.selected, "help": self.show_help,
              "chat": None if self.chat is None else self.chat + self.chat_composing}
        self.renderer.draw(self.view, ui, self.tutorial)

    def run(self):
        clock = pygame.time.Clock()
        pygame.key.stop_text_input()
        while self.running:
            dt = min(0.1, clock.tick(60) / 1000)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif self.scene == "title":
                    self.title_event(e)
                else:
                    self.game_event(e)
            if self.scene == "game":
                self.game_frame(dt)
            else:
                self.draw_title()
            pygame.display.flip()
        if self.conn:
            self.conn.close()


def run_client(host, port):
    os.environ.setdefault("SDL_IME_SHOW_UI", "1")
    pygame.init()
    pygame.display.set_caption("창천의 깃발")
    screen = pygame.display.set_mode((render.W, render.H), pygame.SCALED | pygame.RESIZABLE)
    try:
        Client(screen, host, port).run()
    finally:
        pygame.quit()
