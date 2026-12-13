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
from .iso import to_world_dir
from .render import BROWN, GOLD, H, W, GameView, Renderer

NAME_INK = (86, 46, 28)         # 흰 입력칸 위의 글씨
from .toon import INK, panel, text
from .tutorial import Tutorial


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
    def __init__(self, screen, host, port, name="", save_path=os.path.join("saves", "tutorial.json")):
        self.screen = screen
        self.host, self.port = host, port
        self.name = name
        self.faction = C.SHU
        self.tutorial_path = save_path
        self.want_tutorial = not Tutorial.is_done(save_path)
        self.tutorial = None
        self.composing = ""
        self.error = ""
        self.conn = None
        self.renderer = None
        self.backdrop = art.title_backdrop(W, H)
        self.scene = "title"
        self.running = True
        self.quit_armed = 0.0
        self.buttons = {f: pygame.Rect(W / 2 - 248 + f * 170, 366, 156, 92) for f in C.FACTIONS}
        self.buttons["tutorial"] = pygame.Rect(W / 2 - 150, 470, 300, 34)
        self.buttons["start"] = pygame.Rect(W / 2 - 140, 514, 280, 68)

    # ------------------------------------------------------------- 시작 화면
    def draw_title(self):
        screen = self.screen
        screen.blit(self.backdrop, (0, 0))
        text(screen, "창천의 깃발", (W / 2, 104), 108, (255, 236, 120), title=True, anchor="center",
             weight=20, gradient_to=(240, 108, 40))
        text(screen, "삼국지 · 무장이 되어 군대를 승리로 이끌어라", (W / 2, 192), 27, anchor="center")
        panel(screen, (W / 2 - 276, 226, 552, 372))
        text(screen, "장수의 이름", (W / 2, 252), 21, BROWN, anchor="center", outline=None)
        box = pygame.Rect(W / 2 - 176, 272, 352, 50)
        pygame.draw.rect(screen, (255, 252, 240), box, border_radius=14)
        pygame.draw.rect(screen, INK, box, 3, border_radius=14)
        shown = (self.name + self.composing)[:10]
        rect = text(screen, shown or "이름을 입력하세요", box.center, 27 if shown else 22,
                    NAME_INK if shown else (158, 132, 104), anchor="center", outline=None)
        if shown and int(time.time() * 2) % 2:
            pygame.draw.line(screen, NAME_INK, (rect.right, box.y + 12), (rect.right, box.bottom - 12), 3)
        text(screen, "섬길 나라", (W / 2, 344), 21, BROWN, anchor="center", outline=None)
        for faction in C.FACTIONS:
            r = self.buttons[faction]
            chosen = self.faction == faction
            color = C.FACTION_COLORS[faction] if chosen else art.shade(C.FACTION_COLORS[faction], 0.55)
            pygame.draw.rect(screen, color, r, border_radius=16)
            pygame.draw.rect(screen, INK, r, 4, border_radius=16)
            if chosen:
                pygame.draw.rect(screen, GOLD, r.inflate(8, 8), 5, border_radius=20)
            text(screen, f"{C.FACTION_HANJA[faction]} {C.FACTION_NAMES[faction]}", (r.centerx, r.y + 29), 31,
                 anchor="center")
            text(screen, C.FACTION_LORDS[faction], (r.centerx, r.y + 58), 15, anchor="center", weight=3)
            text(screen, C.FACTION_MOTTOS[faction], (r.centerx, r.y + 77), 12, anchor="center", weight=3)
        r = self.buttons["tutorial"]
        check = pygame.Rect(r.x + 36, r.y + 7, 22, 22)
        pygame.draw.rect(screen, (255, 252, 240), check, border_radius=5)
        pygame.draw.rect(screen, INK, check, 3, border_radius=5)
        if self.want_tutorial:
            pygame.draw.lines(screen, (226, 76, 52), False,
                              [(check.x + 4, check.y + 10), (check.x + 10, check.y + 17),
                               (check.x + 22, check.y + 1)], 5)
        text(screen, "책사의 가르침 받기 (F1)", (check.right + 12, r.centery), 19, BROWN, anchor="midleft",
             outline=None)
        r = self.buttons["start"]
        panel(screen, r.inflate(8, 10), "red")
        text(screen, "출 진  !", r.center, 36, title=True, anchor="center")
        if self.error:
            text(screen, self.error, (W / 2, 630), 20, (255, 214, 190), anchor="center")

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
                self.faction = (self.faction + 1) % len(C.FACTIONS)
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
        name = (self.name + self.composing).strip()[:10]
        if not name:
            self.error = "장수의 이름을 입력해 주세요."
            return
        self.name, self.composing = name, ""
        self.draw_title()
        text(self.screen, "전장 지도를 펼치는 중…", (W / 2, 640), 24, anchor="center")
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
        self.show_help = False
        self.form = "square"
        self.last_input = (None, 0.0)
        self.tutorial = Tutorial(self.faction, self.tutorial_path) if self.want_tutorial else None
        pygame.key.stop_text_input()

    # ------------------------------------------------------------- 게임
    def leave(self, message=""):
        if self.conn:
            self.conn.close()
            self.conn = None
        self.scene = "title"
        if self.tutorial and not self.tutorial.active:
            self.want_tutorial = False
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
            elif e.key == pygame.K_F1:
                self.tutorial = Tutorial(self.faction, self.tutorial_path)
            elif code == pygame.KSCAN_T:
                if self.tutorial and self.tutorial.active:
                    self.tutorial.skip()
            elif code in ORDER_KEYS:
                self.conn.send({"t": "order", "v": ORDER_KEYS[code]})
                self.note(f"order_{ORDER_KEYS[code]}")
            elif code in SKILL_KEYS:
                self.conn.send({"t": "skill", "v": SKILL_KEYS[code]})
                self.note(f"skill_{SKILL_KEYS[code]}")
            elif code in RECRUIT_KEYS:
                self.conn.send({"t": "recruit", "v": RECRUIT_KEYS[code]})
                self.note("recruit")
            elif code == pygame.KSCAN_F:
                names = list(C.FORMATIONS)
                self.form = names[(names.index(self.form) + 1) % len(names)]
                self.conn.send({"t": "formation", "v": self.form})
                self.note("formation")

    def note(self, action):
        if self.tutorial:
            self.tutorial.note(action)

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
            # 방향키는 화면 기준이고, 서버에는 월드 방향으로 보낸다
            dx, dy = to_world_dir(sum(m[0] for m in moves), sum(m[1] for m in moves))
        attack = self.chat is None and pygame.KSCAN_SPACE in self.held
        current = (dx, dy, attack)
        now = time.time()
        if current != self.last_input[0] or now - self.last_input[1] > 0.2:
            self.conn.send({"t": "input", "dx": dx, "dy": dy, "atk": attack})
            self.last_input = (current, now)
        self.view.update(dt)
        if self.view.state:
            chat = None if self.chat is None else self.chat + self.chat_composing
            me = self.view.state.get("me")
            if self.tutorial and me and self.view.state["winner"] is None:
                x, y = self.view.pos[me["id"]][:2]
                self.tutorial.update(self.view.state, (x, y), attack, dt)
            self.renderer.draw(self.view, chat, self.show_help, self.tutorial)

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
