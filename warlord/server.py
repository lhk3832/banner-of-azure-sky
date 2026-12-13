"""asyncio 게임 서버. 줄 단위 JSON으로 통신하며 모든 판정은 서버가 한다."""

import asyncio
import json
import math
import os
import threading
import time

from . import config as C
from .world import World

MAX_LINE = 4096
MAX_BACKLOG = 512 * 1024


class Profiles:
    """장수 이름별 성장 기록(레벨/경험치)을 파일에 저장한다."""

    def __init__(self, path):
        self.path = path
        self.data = {}
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    self.data = json.load(f)
            except (OSError, ValueError):
                print(f"[서버] 저장 파일을 읽지 못해 보관해 둡니다: {path}.bak")
                os.replace(path, path + ".bak")

    def store(self, general):
        self.data[general.name] = {"level": general.level, "xp": general.xp}

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


def clean_text(value, limit):
    return "".join(ch for ch in str(value) if ch.isprintable()).strip()[:limit]


def encode(msg):
    return (json.dumps(msg, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


class GameServer:
    def __init__(self, host="127.0.0.1", port=C.PORT, save_path="saves/profiles.json"):
        self.host, self.port = host, port
        self.world = World()
        self.profiles = Profiles(save_path)
        self.clients = {}           # 무장 id -> StreamWriter
        self.stopping = False

    async def handle(self, reader, writer):
        gid = None
        try:
            hello = json.loads(await asyncio.wait_for(reader.readline(), 10))
            if hello.get("t") != "join":
                return
            name = clean_text(hello.get("name", ""), 10) or "무명장수"
            faction = hello.get("faction") if hello.get("faction") in C.FACTIONS else C.SHU
            if len(self.clients) >= C.MAX_PLAYERS:
                writer.write(encode({"t": "error", "text": "서버가 가득 찼습니다."}))
                return
            if any(g.name == name for g in self.world.generals.values()):
                writer.write(encode({"t": "error", "text": "이미 전장에 있는 이름입니다."}))
                return
            general = self.world.add_general(name, faction, profile=self.profiles.data.get(name))
            gid = general.id
            writer.write(encode({"t": "welcome", "id": gid, "faction": faction}))
            self.clients[gid] = writer
            print(f"[서버] {name} 접속 ({C.FACTION_NAMES[faction]})")
            while True:
                line = await reader.readline()
                if not line:
                    break
                self.on_message(gid, json.loads(line))
        except (ConnectionError, ValueError, AttributeError, TypeError, OverflowError,
                RecursionError, asyncio.TimeoutError):
            pass                    # 끊기거나 잘못된 데이터를 보낸 접속은 닫는다
        finally:
            if gid is not None:
                self.clients.pop(gid, None)
                general = self.world.generals.get(gid)
                if general:
                    self.profiles.store(general)
                    self.profiles.save()
                    self.world.announce(f"{general.name} 장군이 전장을 떠났다.", general.faction)
                    self.world.remove_general(gid)
            writer.close()

    def on_message(self, gid, msg):
        kind = msg.get("t")
        w = self.world
        if w.winner is not None and kind != "chat":
            return
        if kind == "input":
            dx, dy = float(msg.get("dx", 0)), float(msg.get("dy", 0))
            if math.isfinite(dx) and math.isfinite(dy):
                w.set_input(gid, dx, dy, msg.get("atk"))
        elif kind == "order":
            w.set_order(gid, str(msg.get("v")))
        elif kind == "formation":
            w.set_formation(gid, str(msg.get("v")))
        elif kind == "recruit":
            w.recruit(gid, str(msg.get("v")))
        elif kind == "skill":
            w.use_skill(gid, str(msg.get("v")))
        elif kind == "chat":
            text = clean_text(msg.get("text", ""), 60)
            g = w.generals.get(gid)
            if text and g:
                w.events.append(["chat", g.name, g.faction, text])

    async def tick_loop(self):
        step = 1.0 / C.TICK_RATE
        next_time = time.monotonic()
        last_save = next_time
        while not self.stopping:
            self.world.step(step)
            events = self.world.pop_events()
            for gid, writer in list(self.clients.items()):
                if writer.is_closing() or writer.transport.get_write_buffer_size() > MAX_BACKLOG:
                    continue
                writer.write(encode(self.world.snapshot(gid, events)))
            now = time.monotonic()
            if now - last_save > 30:
                for g in self.world.generals.values():
                    if not g.bot:
                        self.profiles.store(g)
                self.profiles.save()
                last_save = now
            next_time += step
            if next_time < now - 0.5:     # 컴퓨터가 잠깐 멈췄다면 따라잡지 않는다
                next_time = now
            await asyncio.sleep(max(0.0, next_time - now))

    async def run(self, ready=None):
        server = await asyncio.start_server(self.handle, self.host, self.port, limit=MAX_LINE)
        self.port = server.sockets[0].getsockname()[1]
        print(f"[서버] {self.host}:{self.port} 에서 전장을 열었습니다.")
        if ready:
            ready.set()
        try:
            await self.tick_loop()
        finally:
            for g in self.world.generals.values():
                if not g.bot:
                    self.profiles.store(g)
            self.profiles.save()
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
