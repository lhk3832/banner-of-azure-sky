"""pygame 클라이언트: 화면 흐름, 마우스 지휘, 서버 통신.

이야기 → 군주 고르기 → 기지 → 전쟁 선택 → 출진 → 전투 → 결과 → 기지
"""

import json
import os
import queue
import socket
import threading
import time

import pygame

from . import config as C
from . import scenes
from .campaign import Campaign
from .pixel import GOLD, GREEN, H, W, scaled
from .render import GameView, Renderer
from .world import josa
from .tutorial import Tutorial

FADE = 0.3


class Connection:
    def __init__(self, host, port, faction, war, gone=()):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.inbox = queue.Queue()
        self.closed = False
        self.send({"t": "join", "faction": faction, "war": war, "gone": list(gone)})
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
NUMBER_KEYS = {getattr(pygame, f"KSCAN_{n}"): n - 1 for n in range(1, 9)}
ENTER = (pygame.K_RETURN, pygame.K_KP_ENTER)
PAN_SPEED = 420.0
END_PAUSE = 3.0


class Battle(scenes.Scene):
    """서버에 붙어 싸우는 화면."""

    def __init__(self, app, war_id, conn, replay=False):
        super().__init__(app)
        self.war_id, self.conn, self.replay = war_id, conn, replay
        self.faction = app.campaign.faction
        self.renderer = Renderer(war_id)
        self.view = GameView()
        self.held = set()
        self.chat = None
        self.chat_composing = ""
        self.show_help = False
        self.selected = None
        self.drag = None             # 우클릭 끌기: [시작점, 직전 점, 끌었는지]
        self.framed = False
        self.quit_armed = 0.0
        self.ended = 0.0
        self.reason = "승패 결정"
        self.dead, self.slain = [], []
        self.tutorial = None if app.campaign.tutorial_done else self._new_tutorial()

    def _new_tutorial(self):
        return Tutorial(self.faction, C.WARS[self.war_id]["forts"][0], self._tutorial_done)

    def _tutorial_done(self):
        self.app.campaign.tutorial_done = True
        self.app.campaign.save()

    def leave(self):
        self.conn.close()
        pygame.key.stop_text_input()

    # ------------------------------------------------------------ 조작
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
            self.renderer.look_at(*self.view.pos[uid][:2])

    def command(self, kind, **extra):
        if not self.army(self.selected):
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
            self.renderer.look_at(*value)
            self.note("camera")
        elif kind == "army":
            if value["f"] == self.faction:
                self.select(value["id"])
            elif value["tm"] == self.faction:                    # 같은 편 동맹군을 누르면 돕는다
                if not self.selected:
                    self.view.say("먼저 도울 우리 장수를 고르십시오.", GOLD, 2.0)
                elif self.command("help", v=value["id"]):
                    self.note("move")
                    self.view.say(f"{josa(value['n'], '을', '를')} 돕는다.", GREEN, 1.6)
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
        state = self.view.state
        if name.startswith("dact_"):
            if state and state.get("duel") and state["duel"]["state"] == "on":
                self.conn.send({"t": "duel_act", "k": name[5:]})
            return
        if name.startswith("duel_"):
            if state and state.get("duel") and state["duel"]["state"] == "offer":
                self.conn.send({"t": "duel", "a": int(name[5:])})
            return
        if name == "fast":
            if state and (state.get("spec") or state.get("solo")):
                self.conn.send({"t": "fast", "on": state["fast"] == 1})
            return
        if name == "pause":
            if state and state.get("solo"):
                self.conn.send({"t": "pause", "on": not state.get("pause")})
            return
        if name == "resume":
            if state and state.get("pause"):
                self.conn.send({"t": "pause", "on": False})
            return
        if name == "quit":
            self.ask("싸움을 중단하고 기지로 돌아갈까요?\n(이 싸움은 기록에 남지 않습니다.)", lambda: self.app.go("base"))
            return
        if name == "surrender":
            self.ask("항복할까요?\n이 전쟁은 패배로 기록됩니다.", lambda: self.finish(None, "항복"))
            return
        if name == "recall":
            if self.command("recall"):
                self.note("recall")
        elif name == "stop":
            self.command("stop")

    def end_chat(self, send):
        value = ((self.chat or "") + self.chat_composing).strip()
        if send and value:
            self.conn.send({"t": "chat", "text": value[:60]})
        self.chat, self.chat_composing = None, ""
        pygame.key.stop_text_input()

    def event(self, e):
        if self.dialog_event(e):
            return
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
            moved = moved or abs(e.pos[0] - start[0]) + abs(e.pos[1] - start[1]) > 4
            if moved:
                self.renderer.pan(last[0] - e.pos[0], last[1] - e.pos[1])
                self.note("camera")
            self.drag = [start, e.pos, moved]
        elif e.type == pygame.MOUSEBUTTONUP and e.button in (2, 3):
            if self.drag and not self.drag[2]:
                self.selected = None                    # 우클릭: 선택 해제
            self.drag = None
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
            self.press(e)

    def press(self, e):
        code = e.scancode
        self.held.add(code)
        state = self.view.state
        duel = state.get("duel") if state else None
        if duel and duel["state"] == "on":                       # 일대일 승부 중: 숫자 키로 기술을 고른다
            keys = {pygame.KSCAN_1: "strike", pygame.KSCAN_2: "heavy", pygame.KSCAN_3: "guard", pygame.KSCAN_4: "skill"}
            if code in keys and duel["wait"]:
                self.act("dact_" + keys[code])
            return
        if e.key in ENTER:
            self.chat = ""
            self.held.clear()
            pygame.key.start_text_input()
        elif e.key == pygame.K_ESCAPE:
            if self.selected:
                self.selected = None
            elif time.time() < self.quit_armed:
                self.finish(None, "퇴각")
            else:
                self.quit_armed = time.time() + 2.0
                self.view.say("Esc를 한 번 더 누르면 퇴각합니다.", GOLD, 2.0)
        elif e.key == pygame.K_F1:
            self.tutorial = self._new_tutorial()
        elif code == pygame.KSCAN_H:
            self.show_help = not self.show_help
        elif code == pygame.KSCAN_T:
            if self.tutorial and self.tutorial.active:
                self.tutorial.skip()
        elif code in NUMBER_KEYS and state:
            names = state["roster"]
            name = names[NUMBER_KEYS[code]] if NUMBER_KEYS[code] < len(names) else None
            a = next((a for a in state["a"] if a["n"] == name and a["f"] == self.faction), None)
            if a:
                self.select(a["id"], look=True)
        elif code == pygame.KSCAN_SPACE:
            self.act("pause")
        elif code == pygame.KSCAN_C:
            if self.army(self.selected):
                self.renderer.look_at(*self.view.pos[self.selected][:2])
        elif code == pygame.KSCAN_R:
            self.act("recall")
        elif code == pygame.KSCAN_X:
            self.act("stop")
        elif code == pygame.KSCAN_F:
            self.act("fast")

    # ------------------------------------------------------------ 진행
    def finish(self, winner, reason):
        """싸움을 끝내고 결과 화면으로. winner 가 None 이면 물러난 것."""
        if self.app.pending:
            return
        won = winner == self.faction
        if not self.replay:                     # 회상은 원정 기록을 바꾸지 않는다
            self.app.campaign.finish(self.war_id, won, self.slain)
        self.app.go("result", {"war": self.war_id, "won": won, "replay": self.replay, "slain": list(self.slain),
                               "fallen": list(self.dead), "reason": reason})

    def update(self, dt):
        super().update(dt)
        while not self.conn.inbox.empty():
            msg = self.conn.inbox.get()
            if msg.get("t") == "state":
                self.view.apply(msg)
                self.dead, self.slain = msg["dead"], msg["slain"]
                self.reason = next((e[2] for e in msg["ev"] if e[0] == "victory"), self.reason)
        state = self.view.state
        if self.conn.closed and not (state and state["winner"] is not None):
            if not self.app.pending:
                self.app.message = "서버와의 연결이 끊어졌습니다."
                self.app.go("base")
            return
        self.view.update(dt)
        if not state:
            return
        if not self.framed:
            home = next(c for c in state["c"] if c["hq"] and c["owner"] == self.faction)
            self.renderer.look_at(home["x"] + 120, home["y"] - 20)
            self.framed = True
        if self.chat is None:
            moves = [PAN_KEYS[k] for k in self.held if k in PAN_KEYS]
            if moves:
                sx, sy = sum(m[0] for m in moves), sum(m[1] for m in moves)
                self.renderer.pan(sx * PAN_SPEED * dt, sy * PAN_SPEED * dt)
                self.note("camera")
        if self.selected and not self.army(self.selected):
            self.selected = None
        if state["winner"] is not None:
            self.ended += dt
            if self.ended >= END_PAUSE:
                self.finish(state["winner"], self.reason)
        elif self.tutorial:
            self.tutorial.update(state, dt)

    def draw(self, surface):
        if not self.view.state:
            surface.fill((30, 20, 26))
            return
        ui = {"selected": self.selected, "help": self.show_help, "mouse": self.app.mouse,
              "chat": None if self.chat is None else self.chat + self.chat_composing}
        self.renderer.draw(surface, self.view, ui, self.tutorial)
        self.dialog_draw(surface)


class App:
    """화면 흐름을 맡는다. 장면 사이는 어둡게 넘어간다."""

    def __init__(self, screen, host, port, save_path=None, save_dir="saves"):
        self.screen = screen
        self.host, self.port = host, port
        self.save_dir = save_dir
        self.slot = None
        self.clock = 0.0
        self.mouse = (-1, -1)
        self.message = ""
        self.running = True
        self.fade = FADE            # 남은 밝아지는 시간
        self.pending = None         # (장면 이름, 인자, 남은 어두워지는 시간)
        if save_path:               # 파일 하나를 바로 쓰는 방식 (시험·화면 저장용)
            self.campaign = Campaign(save_path)
            self.scene = self._make("story" if self.campaign.faction is None else "base", None)
        else:
            self.campaign = Campaign()
            self._migrate()
            self.fade = 0.0
            self.scene = self._make("title", None)

    def slot_path(self, number):
        return os.path.join(self.save_dir, f"slot{number}.json")

    def _migrate(self):
        """예전의 하나뿐이던 저장 파일은 저장칸 1로 옮긴다."""
        old = os.path.join(self.save_dir, "campaign.json")
        if os.path.exists(old) and not os.path.exists(self.slot_path(1)):
            os.replace(old, self.slot_path(1))

    def open_slot(self, number):
        self.slot = number
        self.campaign = Campaign(self.slot_path(number))

    def _make(self, name, arg):
        if name == "title":
            return scenes.Title(self, arg == "back")
        if name == "slots":
            return scenes.Slots(self)
        if name == "story":
            return scenes.Story(self)
        if name == "lord" or self.campaign.faction is None:
            return scenes.LordSelect(self)
        if name == "base":
            return scenes.Base(self)
        if name == "wars":
            return scenes.WarSelect(self)
        if name == "memory":
            return scenes.Memory(self)
        if name == "depart":
            return scenes.Depart(self, *(arg if isinstance(arg, tuple) else (arg,)))
        if name == "result":
            return scenes.Result(self, arg)
        if name == "battle":
            return Battle(self, *arg)
        raise ValueError(name)

    def go(self, name, arg=None):
        if not self.pending:
            self.pending = [name, arg, FADE]

    def switch(self, name, arg=None):
        """기다리지 않고 바로 장면을 바꾼다."""
        self.scene.leave()
        self.scene = self._make(name, arg)
        self.pending = None
        self.fade = FADE

    def start_battle(self, war_id, replay=False):
        gone = [] if replay else self.campaign.record["slain"]       # 회상에서는 그때 그대로
        try:
            conn = Connection(self.host, self.port, self.campaign.faction, war_id, gone)
        except (OSError, ValueError) as exc:
            self.message = f"출진하지 못했습니다: {exc}"
            self.go("base")
            return
        self.message = ""
        self.go("battle", (war_id, conn, replay))

    def handle(self, e):
        if e.type == pygame.QUIT:
            self.running = False
            return
        if e.type == pygame.MOUSEMOTION:
            self.mouse = e.pos
        if e.type == pygame.KEYDOWN and e.key == pygame.K_F12:
            self.save_screenshot()
        if not self.pending:
            self.scene.event(e)

    def update(self, dt):
        self.clock += dt
        self.fade = max(0.0, self.fade - dt)
        self.scene.update(dt)
        if self.pending:
            self.pending[2] -= dt
            if self.pending[2] <= 0:
                self.switch(self.pending[0], self.pending[1])

    def draw(self):
        self.scene.draw(self.screen)
        dark = 0.0
        if self.pending:
            dark = 1 - self.pending[2] / FADE
        elif self.fade > 0:
            dark = self.fade / FADE
        if dark > 0:
            veil = pygame.Surface((W, H))
            veil.fill((12, 8, 14))
            veil.set_alpha(int(255 * min(1.0, dark)))
            self.screen.blit(veil, (0, 0))

    def save_screenshot(self):
        os.makedirs("screenshots", exist_ok=True)
        path = os.path.join("screenshots", time.strftime("shot_%Y%m%d_%H%M%S.png"))
        pygame.image.save(scaled(self.screen, 2), path)

    def run(self):
        clock = pygame.time.Clock()
        pygame.key.stop_text_input()
        while self.running:
            dt = min(0.1, clock.tick(60) / 1000)
            for e in pygame.event.get():
                self.handle(e)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        self.scene.leave()


def open_window():
    """640x360 화면을 만들고 창에서는 정수배로 키워 보여 준다."""
    return pygame.display.set_mode((W, H), pygame.SCALED | pygame.RESIZABLE)


def run_client(host, port):
    os.environ.setdefault("SDL_IME_SHOW_UI", "1")
    pygame.init()
    pygame.display.set_caption("창천의 깃발")
    screen = open_window()
    try:
        App(screen, host, port).run()
    finally:
        pygame.quit()
