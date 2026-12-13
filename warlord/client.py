"""pygame 클라이언트: 시작 화면, 입력 처리, 서버 통신."""

import json
import os
import queue
import socket
import threading
import time

import pygame

from . import art
from . import config as C
from . import render
from .art import text
from .render import GOLD, H, W, GameView, Renderer, panel


class Connection:
    def __init__(self, host, port, name, faction):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.inbox = queue.Queue()
        self.closed = False
        self.send({"t": "join", "name": name, "faction": faction})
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
MOVE_KEYS = {pygame.KSCAN_W: (0, -1), pygame.KSCAN_UP: (0, -1), pygame.KSCAN_S: (0, 1),
             pygame.KSCAN_DOWN: (0, 1), pygame.KSCAN_A: (-1, 0), pygame.KSCAN_LEFT: (-1, 0),
             pygame.KSCAN_D: (1, 0), pygame.KSCAN_RIGHT: (1, 0)}
ORDER_KEYS = {pygame.KSCAN_1: "follow", pygame.KSCAN_2: "charge", pygame.KSCAN_3: "hold"}
SKILL_KEYS = {pygame.KSCAN_Q: "q", pygame.KSCAN_E: "e", pygame.KSCAN_R: "r"}
RECRUIT_KEYS = {pygame.KSCAN_Z: "spear", pygame.KSCAN_X: "bow", pygame.KSCAN_C: "cav"}
ENTER = (pygame.K_RETURN, pygame.K_KP_ENTER)


class Client:
    def __init__(self, screen, host, port, name=""):
        self.screen = screen
        self.host, self.port = host, port
        self.name = name
        self.faction = C.BLUE
        self.composing = ""
        self.error = ""
        self.conn = None
        self.renderer = None
        self.backdrop = art.title_backdrop(W, H)
        self.scene = "title"
        self.running = True
        self.quit_armed = 0.0
        self.buttons = {
            "blue": pygame.Rect(W / 2 - 214, 372, 204, 74),
            "red": pygame.Rect(W / 2 + 10, 372, 204, 74),
            "start": pygame.Rect(W / 2 - 130, 470, 260, 58),
        }

    # ------------------------------------------------------------- 시작 화면
    def draw_title(self):
        screen = self.screen
        screen.blit(self.backdrop, (0, 0))
        text(screen, "창천의 깃발", (W / 2, 120), 92, (252, 226, 160), True, "center", (54, 18, 12))
        text(screen, "천 하 쟁 패  ·  무장이 되어 군대를 승리로 이끌어라", (W / 2, 196), 22,
             (250, 232, 200), anchor="center")
        panel(screen, pygame.Rect(W / 2 - 250, 240, 500, 310))
        text(screen, "장수의 이름", (W / 2, 264), 17, GOLD, True, "center")
        box = pygame.Rect(W / 2 - 170, 284, 340, 48)
        pygame.draw.rect(screen, (240, 228, 200), box, border_radius=6)
        shown = (self.name + self.composing)[:10]
        rect = text(screen, shown or "이름을 입력하세요", box.center, 24,
                    (40, 24, 16) if shown else (150, 130, 100), True, "center", None)
        if shown and int(time.time() * 2) % 2:
            pygame.draw.line(screen, (40, 24, 16), (rect.right + 3, box.y + 10), (rect.right + 3, box.bottom - 10), 2)
        text(screen, "진영", (W / 2, 352), 17, GOLD, True, "center")
        for key, side, motto in (("blue", C.BLUE, "푸른 용의 기치"), ("red", C.RED, "붉은 범의 기치")):
            r = self.buttons[key]
            chosen = self.faction == side
            color = C.FACTION_COLORS[side] if chosen else art.shade(C.FACTION_COLORS[side], 0.45)
            pygame.draw.rect(screen, color, r, border_radius=8)
            pygame.draw.rect(screen, GOLD if chosen else (90, 74, 54), r, 3 if chosen else 1, border_radius=8)
            text(screen, C.FACTION_NAMES[side], (r.centerx, r.y + 26), 24, bold=True, anchor="center")
            text(screen, motto, (r.centerx, r.y + 56), 13, anchor="center")
        r = self.buttons["start"]
        pygame.draw.rect(screen, (150, 98, 32), r, border_radius=8)
        pygame.draw.rect(screen, GOLD, r, 2, border_radius=8)
        text(screen, "출  진  (Enter)", r.center, 24, bold=True, anchor="center")
        if self.error:
            text(screen, self.error, (W / 2, 568), 17, (255, 150, 130), True, "center")

    def title_event(self, e):
        if e.type == pygame.TEXTINPUT:
            self.name = (self.name + e.text)[:10]
            self.composing = ""
        elif e.type == pygame.TEXTEDITING:
            self.composing = e.text
        elif e.type == pygame.KEYDOWN:
            if e.key in ENTER:
                self.start()
            elif e.key == pygame.K_BACKSPACE and not self.composing:
                self.name = self.name[:-1]
            elif e.key == pygame.K_TAB:
                self.faction = 1 - self.faction
            elif e.key == pygame.K_ESCAPE:
                self.running = False
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.buttons["blue"].collidepoint(e.pos):
                self.faction = C.BLUE
            elif self.buttons["red"].collidepoint(e.pos):
                self.faction = C.RED
            elif self.buttons["start"].collidepoint(e.pos):
                self.start()

    def start(self):
        name = (self.name + self.composing).strip()[:10]
        if not name:
            self.error = "장수의 이름을 입력해 주세요."
            return
        self.name, self.composing = name, ""
        self.draw_title()
        text(self.screen, "전장으로 달려가는 중…", (W / 2, 590), 20, anchor="center")
        pygame.display.flip()
        try:
            if self.renderer is None:
                self.renderer = Renderer(self.screen)
            self.conn = Connection(self.host, self.port, name, self.faction)
        except (OSError, ValueError) as exc:
            self.error = f"접속하지 못했습니다: {exc}"
            return
        self.error = ""
        self.scene = "game"
        self.view = GameView()
        self.held = set()
        self.chat = None
        self.chat_composing = ""
        self.show_help = True
        self.form = "square"
        self.last_input = (None, 0.0)
        pygame.key.stop_text_input()

    # ------------------------------------------------------------- 게임
    def leave(self, message=""):
        if self.conn:
            self.conn.close()
            self.conn = None
        self.scene = "title"
        self.error = message
        pygame.key.start_text_input()

    def end_chat(self, send):
        value = ((self.chat or "") + self.chat_composing).strip()
        if send and value:
            self.conn.send({"t": "chat", "text": value[:60]})
        self.chat, self.chat_composing = None, ""
        pygame.key.stop_text_input()

    def game_event(self, e):
        if e.type == pygame.WINDOWFOCUSLOST:
            self.held.clear()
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
        elif e.type == pygame.KEYUP:
            self.held.discard(e.scancode)
        elif e.type == pygame.KEYDOWN:
            code = e.scancode
            self.held.add(code)
            if e.key in ENTER:
                self.chat = ""
                self.held.clear()
                pygame.key.start_text_input()
            elif e.key == pygame.K_ESCAPE:
                if time.time() < self.quit_armed:
                    self.leave()
                else:
                    self.quit_armed = time.time() + 2.0
                    self.view.say("Esc를 한 번 더 누르면 전장을 떠납니다.", GOLD, 2.0)
            elif e.key == pygame.K_F12:
                self.save_screenshot()
            elif code == pygame.KSCAN_H:
                self.show_help = not self.show_help
            elif code in ORDER_KEYS:
                self.conn.send({"t": "order", "v": ORDER_KEYS[code]})
            elif code in SKILL_KEYS:
                self.conn.send({"t": "skill", "v": SKILL_KEYS[code]})
            elif code in RECRUIT_KEYS:
                self.conn.send({"t": "recruit", "v": RECRUIT_KEYS[code]})
            elif code == pygame.KSCAN_F:
                names = list(C.FORMATIONS)
                self.form = names[(names.index(self.form) + 1) % len(names)]
                self.conn.send({"t": "formation", "v": self.form})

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
        dx = dy = 0
        if self.chat is None:
            moves = {MOVE_KEYS[k] for k in self.held if k in MOVE_KEYS}
            dx = sum(m[0] for m in moves)
            dy = sum(m[1] for m in moves)
        attack = self.chat is None and pygame.KSCAN_SPACE in self.held
        current = (dx, dy, attack)
        now = time.time()
        if current != self.last_input[0] or now - self.last_input[1] > 0.2:
            self.conn.send({"t": "input", "dx": dx, "dy": dy, "atk": attack})
            self.last_input = (current, now)
        self.view.update(dt)
        if self.view.state:
            chat = None if self.chat is None else self.chat + self.chat_composing
            self.renderer.draw(self.view, chat, self.show_help)

    def run(self):
        clock = pygame.time.Clock()
        pygame.key.start_text_input()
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


def run_client(host, port, name=""):
    os.environ.setdefault("SDL_IME_SHOW_UI", "1")
    pygame.init()
    pygame.display.set_caption("창천의 깃발")
    screen = pygame.display.set_mode((render.W, render.H), pygame.SCALED | pygame.RESIZABLE)
    try:
        Client(screen, host, port, name).run()
    finally:
        pygame.quit()
