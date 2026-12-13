"""asyncio 서버. 줄 단위 JSON 프로토콜. 한 나라에 군주(플레이어) 한 명."""

import asyncio
import json
import math
import threading
import time

from . import config as C
from .world import World

MAX_BACKLOG = 512 * 1024


def clean_text(value, limit):
    return "".join(c for c in str(value) if c.isprintable()).strip()[:limit]


def encode(msg):
    return (json.dumps(msg, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


class GameServer:
    def __init__(self, host="127.0.0.1", port=C.PORT):
        self.host, self.port = host, port
        self.world = World()
        self.clients = {}           # 나라 -> StreamWriter
        self.stopping = False

    async def handle(self, reader, writer):
        faction = None
        try:
            hello = json.loads(await asyncio.wait_for(reader.readline(), 10))
            wanted = hello.get("faction")
            if hello.get("t") != "join" or type(wanted) is not int or wanted not in C.FACTIONS:
                return
            if wanted in self.clients:
                writer.write(encode({"t": "error", "text": "그 나라에는 이미 군주가 있습니다."}))
                return
            if not self.clients:                    # 첫 군주가 들어오면 새 판을 연다
                self.world.new_round()
                self.world.pop_events()
            faction = wanted
            self.clients[faction] = writer
            self.world.humans.add(faction)
            writer.write(encode({"t": "welcome", "faction": faction}))
            self.world.announce(f"주공 {C.LORD_NAMES[faction]}께서 {C.FACTION_NAMES[faction]}의 깃발을 올렸다!", faction)
            print(f"[서버] {C.LORD_NAMES[faction]} 접속")
            while True:
                line = await reader.readline()
                if not line:
                    break
                self.on_message(faction, json.loads(line))
        except (ConnectionError, ValueError, AttributeError, TypeError, OverflowError,
                RecursionError, asyncio.TimeoutError):
            pass                    # 끊기거나 잘못된 데이터를 보낸 접속은 닫는다
        finally:
            if faction is not None and self.clients.get(faction) is writer:
                del self.clients[faction]
                self.world.humans.discard(faction)
            writer.close()

    def on_message(self, faction, msg):
        kind = msg.get("t")
        w = self.world
        if kind == "chat":
            text = clean_text(msg.get("text", ""), 60)
            if text:
                w.events.append(["chat", C.LORD_NAMES[faction], faction, text])
            return
        army = int(msg.get("a", 0))
        if kind == "move":
            x, y = float(msg.get("x", math.nan)), float(msg.get("y", math.nan))
            if math.isfinite(x) and math.isfinite(y):
                w.order_move(faction, army, x, y)
        elif kind == "city":
            w.order_city(faction, army, str(msg.get("v")))
        elif kind == "army":
            w.order_army(faction, army, int(msg.get("v", 0)))
        elif kind == "recall":
            w.recall(faction, army)
        elif kind == "stop":
            w.stop(faction, army)

    async def tick_loop(self):
        step = 1.0 / C.TICK_RATE
        next_time = time.monotonic()
        while not self.stopping:
            if self.clients:                        # 아무도 없으면 시간이 흐르지 않는다
                self.world.step(step)
                events = self.world.pop_events()
                for faction, writer in list(self.clients.items()):
                    if writer.is_closing() or writer.transport.get_write_buffer_size() > MAX_BACKLOG:
                        continue
                    writer.write(encode(self.world.snapshot(faction, events)))
            now = time.monotonic()
            next_time += step
            if next_time < now - 0.5:     # 컴퓨터가 잠깐 멈췄다면 따라잡지 않는다
                next_time = now
            await asyncio.sleep(max(0.0, next_time - now))

    async def run(self, ready=None):
        server = await asyncio.start_server(self.handle, self.host, self.port, limit=C.MAX_LINE)
        self.port = server.sockets[0].getsockname()[1]
        print(f"[서버] {self.host}:{self.port} 에서 전장을 열었습니다.")
        if ready:
            ready.set()
        try:
            await self.tick_loop()
        finally:
            server.close()
            for writer in list(self.clients.values()):
                writer.close()


def start_in_thread(**kwargs):
    """혼자 하기용: 서버를 배경 스레드에서 돌린다. (서버, 스레드)를 돌려준다."""
    server = GameServer(**kwargs)
    ready = threading.Event()
    errors = []

    def runner():
        try:
            asyncio.run(server.run(ready))
        except OSError as exc:
            errors.append(exc)
            ready.set()

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    ready.wait(5)
    if errors:
        raise errors[0]
    return server, thread
