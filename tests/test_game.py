import json
import os
import random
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
from warlord.tutorial import STEPS, Tutorial  # noqa: E402
from warlord.world import World, in_water  # noqa: E402


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.world = World(seed=1, bots=False)
        self.me = self.world.add_general("시험", C.SHU)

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
        self.me.x, self.me.y = C.CENTER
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
        enemy = self.world.capital(C.WEI)
        self.assertFalse(self.world.can_capture(C.SHU, enemy))
        self.world.points[3].owner = self.world.points[4].owner = C.SHU
        self.assertFalse(self.world.can_capture(C.SHU, enemy))     # 개전 직후에는 잠겨 있다
        self.world.clock = C.CASTLE_OPEN_SECONDS
        self.assertTrue(self.world.can_capture(C.SHU, enemy))
        self.world._capture(enemy, C.SHU)
        self.assertEqual(self.world.winner, C.SHU)
        for _ in range((C.RESET_SECONDS + 1) * C.TICK_RATE):
            self.world.step()
        self.assertIsNone(self.world.winner)
        self.assertEqual(self.world.round, 2)


class EnemyGeneralTest(unittest.TestCase):
    def test_ai_general_beats_a_lone_player_in_a_duel(self):
        for seed in range(5):
            world = World(seed=seed, bots=False)
            me = world.add_general("도전자", C.SHU)
            foe = world.add_general("맹장", C.WEI, bot=True)
            self.assertGreater(foe.max_hp, me.max_hp * 2)
            world.units.clear()
            me.army, foe.army = [], []
            me.x, me.y, foe.x, foe.y = 2100, 2300, 2150, 2300
            for _ in range(C.TICK_RATE * 30):
                world._rebuild_grid()
                me.cool -= 0.05
                foe.cool -= 0.05
                world.set_input(me.id, 0, 0, True)
                world._update_general(me, 0.05)
                world._update_general(foe, 0.05)
                if not (me.alive and foe.alive):
                    break
            self.assertFalse(me.alive)
            self.assertGreater(foe.hp, foe.max_hp * 0.3)


class MapTest(unittest.TestCase):
    def test_rivers_slow_but_bridges_do_not(self):
        for river in C.RIVERS:
            mx, my = river["mid"]
            tx, ty = river["t"]
            self.assertFalse(in_water(mx, my))
            self.assertTrue(in_water(mx + tx * 200, my + ty * 200))

    def test_every_general_can_reach_the_far_capital(self):
        for start, goal in ((C.SHU, C.WEI), (C.WEI, C.WU), (C.WU, C.SHU)):
            world = World(seed=2, bots=False)
            g = world.add_general("척후", start, bot=True)
            target = world.capital(goal)
            g.goal = target
            for _ in range(C.TICK_RATE * 60):
                g.brain, g.goal = 0.0, target
                dx, dy = target.x - g.x, target.y - g.y
                if dx * dx + dy * dy < 200 ** 2:
                    break
                g.hp = g.max_hp
                g.gold = 0
                world.units.clear()
                g.army = []
                world._rebuild_grid()
                random.seed(5)
                world._bot(g, 0.05)
                g.x += g.move[0] * 190 / C.TICK_RATE
                g.y += g.move[1] * 190 / C.TICK_RATE
            self.assertLess((target.x - g.x) ** 2 + (target.y - g.y) ** 2, 200 ** 2)


class TutorialTest(unittest.TestCase):
    def test_steps_advance_only_when_the_player_does_them(self):
        world = World(seed=1, bots=False)
        me = world.add_general("새내기", C.SHU)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.json")
            tutorial = Tutorial(C.SHU, path)
            state = world.snapshot(me.id, [])
            pos = [me.x, me.y]

            def run(seconds, attacking=False, step=(0, 0)):
                for _ in range(int(seconds * 20)):
                    pos[0] += step[0]
                    pos[1] += step[1]
                    tutorial.update(state, tuple(pos), attacking, 0.05)

            run(3)
            self.assertEqual(tutorial.index, 0)
            run(3, step=(10, 0))
            self.assertEqual(tutorial.step[0], "attack")
            run(3, attacking=True)
            for action, expected in (("skill_q", "recruit"), ("recruit", "formation"), ("formation", "order")):
                tutorial.note(action)
                run(2)
                self.assertEqual(tutorial.step[0], expected)
            tutorial.note("order_follow")
            tutorial.note("order_charge")
            run(1)
            self.assertEqual(tutorial.step[0], "order")
            tutorial.note("order_follow")
            run(2)
            self.assertEqual(tutorial.step[0], "march")
            run(1)
            pos[:] = tutorial.target[2], tutorial.target[3]
            run(2)
            self.assertEqual(tutorial.step[0], "capture")
            next(p for spec, p in zip(C.POINTS, state["p"]) if spec[0] == tutorial.target[0])["owner"] = C.SHU
            run(2)
            self.assertEqual(tutorial.index, len(STEPS) - 1)
            run(10)
            self.assertFalse(tutorial.active)
            self.assertTrue(Tutorial.is_done(path))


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
        a = Connection("127.0.0.1", self.server.port, "갑", C.SHU)
        b = Connection("127.0.0.1", self.server.port, "을", C.WU)
        first = self.wait_state(a, lambda s: True)
        self.assertEqual(sum(g["f"] == C.SHU for g in first["g"]), C.GENERALS_PER_SIDE)
        start_x = next(g["x"] for g in first["g"] if g["n"] == "갑")
        a.send({"t": "input", "dx": 1, "dy": 0})
        self.wait_state(a, lambda s: next(g["x"] for g in s["g"] if g["n"] == "갑") > start_x + 80)
        a.send({"t": "chat", "text": "출진!"})
        self.wait_state(b, lambda s: any(e[0] == "chat" and e[3] == "출진!" for e in s["ev"]))
        with self.assertRaises(ConnectionError):
            Connection("127.0.0.1", self.server.port, "갑", C.WU)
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
        ok = Connection("127.0.0.1", self.server.port, "정상", C.WEI)
        self.wait_state(ok, lambda s: s["time"] > 0)
        ok.close()

    def test_client_screen_flow_with_real_keys(self):
        pygame.init()
        screen = pygame.display.set_mode((W, H))
        client = Client(screen, "127.0.0.1", self.server.port, "병", os.path.join(self.dir.name, "t.json"))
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
