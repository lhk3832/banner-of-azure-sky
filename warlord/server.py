"""asyncio 서버. 줄 단위 JSON 프로토콜.

전쟁마다 전장이 하나씩 열린다. 같은 전쟁의 맞은편 나라를 고른 사람은 적 군주가 된다.
"""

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


class Room:
    def __init__(self, world):
        self.world = world
        self.clients = {}           # 나라 -> StreamWriter


class GameServer:
    def __init__(self, host="127.0.0.1", port=C.PORT):
        self.host, self.port = host, port
        self.rooms = {}             # 전쟁 id -> Room
        self.writers = set()
        self.stopping = False

    def _enter(self, hello, writer):
        """join 요청을 검사해 (방, 나라) 를 돌려준다. 거절하면 이유를 보내고 None."""
        war_id, faction, gone = hello.get("war"), hello.get("faction"), hello.get("gone", [])
        if hello.get("t") != "join" or not isinstance(war_id, str) or war_id not in C.WARS:
            return None
        if type(faction) is not int or faction not in C.FACTIONS or faction not in C.WARS[war_id]["play"]:
            return None
        if not isinstance(gone, list) or len(gone) > 80 or not all(isinstance(n, str) for n in gone):
            return None
        room = self.rooms.get(war_id)
        if room and room.clients and room.world.winner is None:
            if faction not in room.world.sides or faction in room.clients:
                writer.write(encode({"t": "error", "text": "그 전장에는 이미 다른 군주가 있습니다."}))
                return None
        else:
            room = self.rooms[war_id] = Room(World(war_id, faction, set(gone)))
        room.clients[faction] = writer
        room.world.humans.add(faction)
        return room, faction

    async def handle(self, reader, writer):
        room = faction = None
        self.writers.add(writer)
        try:
            entered = self._enter(json.loads(await asyncio.wait_for(reader.readline(), 10)), writer)
            if not entered:
                return
            room, faction = entered
            writer.write(encode({"t": "welcome", "faction": faction, "war": room.world.war_id}))
            room.world.announce(f"{C.FACTION_LORDS[faction]}, {C.WARS[room.world.war_id]['name']}에 출진!", faction)
            print(f"[서버] {C.LORD_NAMES[faction]} -> {C.WARS[room.world.war_id]['name']}")
            while True:
                line = await reader.readline()
                if not line:
                    break
                self.on_message(room.world, faction, json.loads(line))
        except (ConnectionError, ValueError, AttributeError, TypeError, OverflowError,
                RecursionError, asyncio.TimeoutError):
            pass                    # 끊기거나 잘못된 데이터를 보낸 접속은 닫는다
        finally:
            if room is not None and room.clients.get(faction) is writer:
                del room.clients[faction]
                room.world.humans.discard(faction)
                if not room.clients and self.rooms.get(room.world.war_id) is room:
                    del self.rooms[room.world.war_id]
            self.writers.discard(writer)
            writer.close()

    def on_message(self, world, faction, msg):
        kind = msg.get("t")
        if kind == "chat":
            text = clean_text(msg.get("text", ""), 60)
            if text:
                world.events.append(["chat", C.LORD_NAMES[faction], faction, text])
            return
        if kind == "fast":
            world.set_fast(faction, bool(msg.get("on")))
            return
        if kind == "duel_act":
            world.duel_choose(faction, str(msg.get("k", "")))
            return
        if kind == "duel":
            world.duel_answer(faction, int(msg.get("a", 0)))
            return
        if kind == "pause":
            world.set_pause(faction, bool(msg.get("on")))
            return
        army = int(msg.get("a", 0))
        if kind == "move":
            x, y = float(msg.get("x", math.nan)), float(msg.get("y", math.nan))
            if math.isfinite(x) and math.isfinite(y):
                world.order_move(faction, army, x, y)
        elif kind == "city":
            world.order_city(faction, army, str(msg.get("v")))
        elif kind == "army":
            world.order_army(faction, army, int(msg.get("v", 0)))
        elif kind == "help":
            world.order_help(faction, army, int(msg.get("v", 0)))
        elif kind == "recall":
            world.recall(faction, army)
        elif kind == "stop":
            world.stop(faction, army)

    async def tick_loop(self):
        step = 1.0 / C.TICK_RATE
        next_time = time.monotonic()
        while not self.stopping:
            for room in list(self.rooms.values()):
                for _ in range(0 if room.world.paused else 1 if room.world.hold > 0 else room.world.fast):
                    room.world.step(step)
                events = room.world.pop_events()
                for faction, writer in list(room.clients.items()):
                    if writer.is_closing() or writer.transport.get_write_buffer_size() > MAX_BACKLOG:
                        continue
                    writer.write(encode(room.world.snapshot(faction, events)))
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
            for writer in list(self.writers):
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
