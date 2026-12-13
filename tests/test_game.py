import json
import os
import socket
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame  # noqa: E402

from warlord import config as C  # noqa: E402
from warlord.client import Client, Connection  # noqa: E402
from warlord.render import H, W  # noqa: E402
from warlord.server import start_in_thread  # noqa: E402
from warlord.world import World  # noqa: E402


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.world = World(seed=1, bots=False)
        self.me = self.world.add_general("시험", C.BLUE)

    def test_start_army_and_recruit_limits(self):
        self.assertEqual(len(self.me.army), 14)
        self.me.gold = 10000
        for _ in range(10):
            self.world.recruit(self.me.id, "spear")
        self.assertEqual(len(self.me.army), self.me.cap)

    def test_recruit_only_at_own_point_and_with_gold(self):
        self.me.gold = 0
        self.assertEqual(self.world.recruit(self.me.id, "cav"), 0)
        self.me.gold = 1000
        self.me.x, self.me.y = 2000, 1300
        self.assertEqual(self.world.recruit(self.me.id, "cav"), 0)

    def test_general_death_scatters_army_and_respawns(self):
        self.world.damage(self.me, 99999, None)
        self.assertFalse(self.me.alive)
        self.assertEqual(self.me.army, [])
        for _ in range((C.RESPAWN_SECONDS + 1) * C.TICK_RATE):
            self.world.step()
        self.assertTrue(self.me.alive)
        self.assertGreater(len(self.me.army), 0)

    def test_castle_needs_two_points_then_capture_wins(self):
        red_castle = self.world.points[-1]
        self.assertFalse(self.world.can_capture(C.BLUE, red_castle))
        self.world.points[1].owner = self.world.points[2].owner = C.BLUE
        self.assertFalse(self.world.can_capture(C.BLUE, red_castle))     # 개전 직후에는 잠겨 있다
        self.world.clock = C.CASTLE_OPEN_SECONDS
        self.assertTrue(self.world.can_capture(C.BLUE, red_castle))
        self.world._capture(red_castle, C.BLUE)
        self.assertEqual(self.world.winner, C.BLUE)
        for _ in range((C.RESET_SECONDS + 1) * C.TICK_RATE):
            self.world.step()
        self.assertIsNone(self.world.winner)
        self.assertEqual(self.world.round, 2)


class NetworkTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.save = os.path.join(self.dir.name, "p.json")
        self.server, self.thread = start_in_thread(port=0, save_path=self.save)

    def tearDown(self):
        self.server.stopping = True
        self.thread.join(5)
        self.dir.cleanup()

    def wait_state(self, conn, ready, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end:
            msg = conn.inbox.get(timeout=timeout)
            if msg["t"] == "state" and ready(msg):
                return msg
        self.fail("기대한 상태가 오지 않음")

    def test_two_players_move_chat_and_save(self):
        a = Connection("127.0.0.1", self.server.port, "갑", C.BLUE)
        b = Connection("127.0.0.1", self.server.port, "을", C.RED)
        first = self.wait_state(a, lambda s: True)
        self.assertEqual(sum(g["f"] == C.BLUE for g in first["g"]), C.GENERALS_PER_SIDE)
        start_x = next(g["x"] for g in first["g"] if g["n"] == "갑")
        a.send({"t": "input", "dx": 1, "dy": 0})
        self.wait_state(a, lambda s: next(g["x"] for g in s["g"] if g["n"] == "갑") > start_x + 80)
        a.send({"t": "chat", "text": "출진!"})
        self.wait_state(b, lambda s: any(e[0] == "chat" and e[3] == "출진!" for e in s["ev"]))
        with self.assertRaises(ConnectionError):
            Connection("127.0.0.1", self.server.port, "갑", C.RED)
        a.close()
        self.wait_state(b, lambda s: not any(g["n"] == "갑" for g in s["g"]))
        with open(self.save, encoding="utf-8") as f:
            self.assertIn("갑", json.load(f))
        b.close()

    def test_garbage_input_does_not_stop_server(self):
        for junk in (b"not json\n", b"[1,2]\n", b"x" * 20000 + b"\n", b"[" * 4000 + b"\n",
                     b'{"t":"join","name":"z"}\n{"t":"input","dx":"nan"}\nbroken\n'):
            with socket.create_connection(("127.0.0.1", self.server.port), timeout=3) as s:
                s.sendall(junk)
                time.sleep(0.2)
        ok = Connection("127.0.0.1", self.server.port, "정상", C.BLUE)
        self.wait_state(ok, lambda s: s["time"] > 0)
        ok.close()

    def test_client_screen_flow_with_real_keys(self):
        pygame.init()
        screen = pygame.display.set_mode((W, H))
        client = Client(screen, "127.0.0.1", self.server.port, "병")
        client.draw_title()
        client.start()
        self.assertEqual(client.scene, "game", client.error)

        def key(kind, scancode, code=0):
            client.game_event(pygame.event.Event(kind, scancode=scancode, key=code))

        def run(seconds):
            end = time.time() + seconds
            while time.time() < end:
                client.game_frame(1 / 60)
                time.sleep(1 / 60)

        def me():
            state = client.view.state
            return state["me"], next(g for g in state["g"] if g["id"] == state["me"]["id"])

        run(0.5)
        x = me()[1]["x"]
        key(pygame.KEYDOWN, pygame.KSCAN_D)
        run(0.8)
        key(pygame.KEYUP, pygame.KSCAN_D)
        self.assertGreater(me()[1]["x"], x + 60)
        key(pygame.KEYDOWN, pygame.KSCAN_2)
        key(pygame.KEYDOWN, pygame.KSCAN_F)
        key(pygame.KEYDOWN, pygame.KSCAN_E)
        run(0.4)
        mine = me()[0]
        self.assertEqual((mine["order"], mine["form"]), ("charge", "line"))
        self.assertGreater(mine["cd"]["e"], 0)
        key(pygame.KEYDOWN, pygame.KSCAN_RETURN, pygame.K_RETURN)
        client.game_event(pygame.event.Event(pygame.TEXTINPUT, text="안녕"))
        key(pygame.KEYDOWN, pygame.KSCAN_RETURN, pygame.K_RETURN)
        run(0.4)
        self.assertTrue(any("안녕" in line[0] for line in client.view.log))
        client.leave()
        self.assertEqual(client.scene, "title")
        pygame.quit()


if __name__ == "__main__":
    unittest.main()
