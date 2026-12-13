import json
import math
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
from warlord import hexmap  # noqa: E402
from warlord.client import Client, Connection  # noqa: E402
from warlord.render import H, W  # noqa: E402
from warlord.server import start_in_thread  # noqa: E402
from warlord.tutorial import PRAISE_SECONDS, STEPS, Tutorial  # noqa: E402
from warlord.world import World  # noqa: E402


def quiet_world(*humans):
    """AI 군주가 끼어들지 않는 세계."""
    world = World(seed=1)
    world.humans.update(humans or C.FACTIONS)
    return world


def army(world, name):
    return next(a for a in world.armies.values() if a.name == name)


def run(world, seconds):
    for _ in range(int(seconds * C.TICK_RATE)):
        world.step()


def place(unit, x, y):
    unit.x, unit.y = x, y
    unit.path, unit.order = [], None


class MapTest(unittest.TestCase):
    def test_every_city_reaches_every_city(self):
        cells = [(c[2], c[3]) for c in C.CITIES]
        for start in cells:
            for goal in cells:
                self.assertIsNotNone(hexmap.find_path(start, goal), (start, goal))

    def test_cell_center_roundtrip(self):
        for col in range(C.COLS):
            for row in range(C.ROWS):
                self.assertEqual(hexmap.cell_at(*hexmap.center(col, row)), (col, row))

    def test_path_never_crosses_water_or_mountain(self):
        route = hexmap.find_path((5, 20), (14, 2))
        self.assertTrue(route)
        self.assertTrue(all(hexmap.passable(*cell) for cell in route))


class RuleTest(unittest.TestCase):
    def test_setup(self):
        world = World(seed=1)
        self.assertEqual(len(world.cities), len(C.CITIES))
        for faction in C.FACTIONS:
            self.assertEqual(len(world.alive_armies(faction)), 5)
            self.assertTrue(world.capital(faction).hq)

    def test_enemy_generals_are_stronger_than_players(self):
        world = quiet_world(C.SHU)
        mine, theirs = army(world, "장료"), army(world, "서황")
        theirs.faction, mine.faction = C.WEI, C.SHU
        theirs.power, theirs.troops = mine.power, mine.troops
        self.assertGreater(world._attack_power(theirs), world._attack_power(mine) * 1.3)
        for unit in (mine, theirs):
            place(unit, 200, 200)
        before = mine.troops, theirs.troops
        world._hurt(mine, 100)
        world._hurt(theirs, 100)
        self.assertGreater(before[0] - mine.troops, before[1] - theirs.troops)

    def test_dead_general_never_returns(self):
        world = quiet_world()
        guan = army(world, "관우")
        place(guan, 1200, 1200)
        world._hurt(guan, 10 ** 9)
        self.assertFalse(guan.alive)
        run(world, 30)
        self.assertFalse(guan.alive)
        self.assertNotIn("관우", [a.name for a in world.alive_armies()])
        self.assertIn("관우", world.snapshot(C.SHU, [])["dead"])
        self.assertFalse(world.order_move(C.SHU, guan.id, 800, 800))

    def test_orders_only_for_own_living_armies(self):
        world = quiet_world()
        guan = army(world, "관우")
        x, y = world.capital(C.WEI).x, world.capital(C.WEI).y
        self.assertFalse(world.order_move(C.WEI, guan.id, x, y))
        self.assertFalse(world.order_move(C.SHU, 9999, x, y))
        self.assertFalse(world.order_move(C.SHU, guan.id, math.nan, y))
        self.assertFalse(world.order_city(C.SHU, guan.id, "없는 성"))
        self.assertFalse(world.order_army(C.SHU, guan.id, army(world, "장비").id))

    def test_march_reaches_destination(self):
        world = quiet_world()
        zhao = army(world, "조운")
        goal = hexmap.center(*hexmap.cell_at(world.capital(C.SHU).x + 350, world.capital(C.SHU).y - 200))
        self.assertTrue(world.order_move(C.SHU, zhao.id, *goal))
        run(world, 60)
        self.assertLess(math.hypot(zhao.x - goal[0], zhao.y - goal[1]), 5)
        self.assertIsNone(zhao.order)

    def test_siege_captures_town(self):
        world = quiet_world()
        town = world.cities["hanzhong"]
        for unit in world.alive_armies(C.SHU):
            self.assertTrue(world.order_city(C.SHU, unit.id, town.id))
        run(world, 180)
        self.assertEqual(town.owner, C.SHU)

    def test_taking_headquarters_eliminates_nation(self):
        world = quiet_world()
        world._capture(world.capital(C.WEI), C.SHU)
        self.assertIn(C.WEI, world.fallen)
        self.assertEqual(world.alive_armies(C.WEI), [])
        self.assertIsNone(world.winner)
        world._capture(world.capital(C.WU), C.SHU)
        self.assertEqual(world.winner, C.SHU)
        run(world, C.RESET_SECONDS + 1)
        self.assertEqual(world.round, 2)
        self.assertEqual(len(world.alive_armies(C.WEI)), 5)

    def test_time_limit_judges_by_cities(self):
        world = quiet_world()
        world.cities["luoyang"].owner = C.WU
        world.clock = C.MATCH_SECONDS
        world.step()
        self.assertEqual(world.winner, C.WU)

    def test_refill_in_own_city_costs_food(self):
        world = quiet_world()
        guan = army(world, "관우")
        guan.troops = 1000
        food = world.food[C.SHU]
        run(world, 3)
        self.assertGreater(guan.troops, 1500)
        self.assertLess(world.food[C.SHU], food)

    def test_ai_match_finishes(self):
        world = World(seed=5)
        while world.winner is None:
            world.step()
            world.pop_events()
        self.assertIn(world.winner, C.FACTIONS)

    def test_snapshot_hides_enemy_orders(self):
        world = World(seed=1)
        run(world, 5)
        state = json.loads(json.dumps(world.snapshot(C.SHU, world.pop_events())))
        self.assertTrue(all(a["order"] is None and a["path"] == [] for a in state["a"] if a["f"] != C.SHU))


class TutorialTest(unittest.TestCase):
    def test_steps_advance_by_actions_and_save(self):
        world = quiet_world()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.json")
            tutorial = Tutorial(C.SHU, path)
            self.assertIn(tutorial.target[1], ("한중", "장사"))
            for key, *_ in STEPS:
                self.assertEqual(tutorial.step[0], key)
                if key == "capture":
                    world.cities[tutorial.target[0]].owner = C.SHU
                elif key != "finish":
                    tutorial.note(key)
                for _ in range(400):
                    tutorial.update(world.snapshot(C.SHU, []), 0.1)
                    if not tutorial.active or tutorial.step[0] != key:
                        break
                    if tutorial.praise > 0:
                        tutorial.update(world.snapshot(C.SHU, []), PRAISE_SECONDS)
                        break
            self.assertFalse(tutorial.active)
            self.assertTrue(Tutorial.is_done(path))

    def test_skip(self):
        tutorial = Tutorial(C.WU)
        tutorial.skip()
        self.assertFalse(tutorial.active)


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.server, self.thread = start_in_thread(port=0)
        self.conns = []

    def tearDown(self):
        for conn in self.conns:
            conn.close()
        self.server.stopping = True
        self.thread.join(3)

    def join(self, faction):
        conn = Connection("127.0.0.1", self.server.port, faction)
        self.conns.append(conn)
        return conn

    def wait(self, check, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if check():
                return True
            time.sleep(0.05)
        return False

    def test_one_lord_per_nation(self):
        self.join(C.SHU)
        self.assertEqual(self.join(C.WEI).closed, False)
        with self.assertRaises(ConnectionError):
            self.join(C.SHU)
        self.assertEqual(self.server.world.humans, {C.SHU, C.WEI})

    def test_orders_and_disconnect(self):
        conn = self.join(C.SHU)
        world = self.server.world
        guan = army(world, "관우")
        enemy = army(world, "장료")
        home = world.capital(C.SHU)
        conn.send({"t": "move", "a": enemy.id, "x": home.x, "y": home.y})
        conn.send({"t": "move", "a": guan.id, "x": home.x + 400, "y": home.y})
        self.assertTrue(self.wait(lambda: guan.order is not None))
        self.assertNotEqual(enemy.order and enemy.order[0], "move")
        conn.close()
        self.assertTrue(self.wait(lambda: not world.humans))

    def test_garbage_only_drops_that_connection(self):
        good = self.join(C.SHU)
        for line in (b"not json\n", b"[1,2]\n", b'{"t":"join","faction":"x"}\n', b"x" * 20000 + b"\n"):
            with socket.create_connection(("127.0.0.1", self.server.port), timeout=3) as sock:
                sock.sendall(line)
        bad = self.join(C.WU)
        bad.send({"t": "move", "a": "zz"})
        self.assertTrue(self.wait(lambda: C.WU not in self.server.world.humans))
        good.send({"t": "chat", "text": "들리는가"})
        self.assertTrue(self.wait(lambda: any(
            any(e[0] == "chat" for e in m["ev"]) for m in list(good.inbox.queue))))


class ClientTest(unittest.TestCase):
    """실제 서버와 화면(창 없이)으로 조작해 본다."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((W, H))
        cls.server, cls.thread = start_in_thread(port=0)
        cls.folder = tempfile.TemporaryDirectory()
        cls.client = Client(cls.screen, "127.0.0.1", cls.server.port,
                            os.path.join(cls.folder.name, "t.json"))
        cls.client.draw_title()
        cls.click(cls.client.title_event, cls.client.buttons[C.SHU].center)
        cls.click(cls.client.title_event, cls.client.buttons["start"].center)
        cls.frames(10)

    @classmethod
    def tearDownClass(cls):
        cls.client.leave()
        cls.server.stopping = True
        cls.thread.join(3)
        cls.folder.cleanup()

    @staticmethod
    def click(handler, pos, button=1):
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            handler(pygame.event.Event(kind, pos=(int(pos[0]), int(pos[1])), button=button))

    @classmethod
    def frames(cls, count):
        for _ in range(count):
            time.sleep(0.03)
            cls.client.game_frame(0.05)

    def test_entered_game(self):
        self.assertEqual(self.client.scene, "game")
        self.assertEqual(self.client.view.state["me"], C.SHU)
        self.assertIsNotNone(self.client.tutorial)

    def test_project_and_pick_agree(self):
        scene = self.client.renderer.scene
        for point in ((W / 2, H / 2), (400, 300), (900, 600)):
            ground = scene.pick_ground(*point)
            back = scene.project(*ground)
            self.assertLess(math.dist(back, point), 2)

    def test_select_and_order_by_mouse(self):
        client = self.client
        row, uid = client.renderer.roster[0]
        self.click(client.game_event, row.center)
        self.assertEqual(client.selected, uid)
        unit = self.server.world.armies[uid]
        spot = next((x, y) for x in range(480, 1000, 40) for y in range(260, 560, 40)
                    if client.renderer.pick((x, y))[0] == "ground")
        self.click(client.game_event, spot)
        self.frames(6)
        self.assertTrue(unit.order, "지도를 누르면 명령이 내려가야 한다")
        self.click(client.game_event, (640, 360), button=3)
        self.assertIsNone(client.selected)

    def test_camera_pans_and_zooms(self):
        scene = self.client.renderer.scene
        before = list(scene.focus), scene.distance
        self.client.game_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1, flipped=False))
        self.assertLess(scene.distance, before[1])
        scene.pan(200, 0)
        self.assertGreater(scene.focus[0], before[0][0])
        scene.pan(-200, 0)


if __name__ == "__main__":
    unittest.main()
