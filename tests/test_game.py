import json
import math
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
from warlord import scenes, tilemap  # noqa: E402
from warlord.campaign import Campaign  # noqa: E402
from warlord.client import App, Battle, Connection, open_window  # noqa: E402
from warlord.server import start_in_thread  # noqa: E402
from warlord.tutorial import PRAISE_SECONDS, STEPS, Tutorial  # noqa: E402
from warlord.world import World  # noqa: E402


BEFORE_HANZHONG = C.wars_for(C.SHU)[:C.wars_for(C.SHU).index("hanzhong")]


def quiet_world(war="hanzhong", faction=C.SHU):
    """AI 군주가 끼어들지 않는 세계."""
    world = World(war, faction, seed=1)
    world.humans.update(world.sides)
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
    def test_every_war_map_connects_every_city(self):
        for war_id in C.WARS:
            tiles = tilemap.load(war_id)
            for start in tilemap.CITY_CELLS:
                for goal in tilemap.CITY_CELLS:
                    self.assertIsNotNone(tiles.find_path(start, goal), (war_id, start, goal))

    def test_map_looks_same_from_both_sides(self):
        tiles = tilemap.load("chibi")
        for row in range(C.ROWS):
            for col in range(C.COLS):
                self.assertEqual(tiles.terrain(col, row) == tilemap.WATER,
                                 tiles.terrain(C.COLS - 1 - col, C.ROWS - 1 - row) == tilemap.WATER)

    def test_path_never_crosses_water_or_mountain(self):
        for war_id in ("chibi", "hanzhong"):
            tiles = tilemap.load(war_id)
            route = tiles.find_path(C.HQ_CELLS[0], C.HQ_CELLS[1])
            self.assertTrue(route)
            self.assertTrue(all(tiles.passable(*cell) for cell in route))


class WarTest(unittest.TestCase):
    def test_every_lord_has_wars_to_choose(self):
        for faction in C.FACTIONS:
            self.assertGreaterEqual(len(C.wars_for(faction)), 8)
        for war_id, war in C.WARS.items():
            self.assertEqual(len(war["forts"]), len(C.FORT_CELLS))
            for faction in war["play"]:
                world = World(war_id, faction, seed=1)
                mine, theirs = C.cast(war_id, faction)
                self.assertEqual(len(world.cities), 9)
                self.assertEqual(world.foe, next(iter(theirs)))
                own = min(8, len(mine[faction]))
                allies = sum(len(v) for f, v in mine.items() if f != faction)
                self.assertGreaterEqual(len(world.alive_armies(faction)), own + allies)
                self.assertGreaterEqual(len([a for a in world.armies.values() if a.faction == faction]), own)
                self.assertLessEqual(len(world.snapshot(faction, [])["roster"]), 8)
                self.assertGreaterEqual(len(world.alive_armies(world.foe)), C.MIN_DEFENDERS)
                for unit in world.armies.values():
                    self.assertTrue(world.map.passable(*unit.cell), (war_id, unit.name))
            teams = war["teams"] if "teams" in war else (*war["mine"].values(), war["against"])
            for team in teams:
                for names in team.values():
                    self.assertTrue(set(names) <= set(C.STATS), war_id)

    def test_fallen_enemy_generals_stay_dead(self):
        world = World("hanzhong", C.SHU, gone={"조진", "조휴"})
        names = [a.name for a in world.alive_armies(C.WEI)]
        self.assertEqual(sorted(names), ["서황", "장합", "하후돈", "허저"])
        everyone = set(C.cast("hanzhong", C.SHU)[1][C.WEI])
        world = World("hanzhong", C.SHU, gone=everyone)
        self.assertEqual([a.name for a in world.alive_armies(C.WEI)], [d[0] for d in C.DEPUTIES[:C.MIN_DEFENDERS]])

    def test_enemy_and_friendly_generals_are_equally_strong(self):
        world = World("hanzhong", C.SHU, seed=1)
        mine, theirs = army(world, "황충"), army(world, "하후돈")
        theirs.power, theirs.troops = mine.power, mine.troops
        self.assertAlmostEqual(world._attack_power(theirs), world._attack_power(mine))
        for unit in (mine, theirs):
            place(unit, 200, 200)
        before = mine.troops, theirs.troops
        world._hurt(mine, 100)
        world._hurt(theirs, 100)
        self.assertAlmostEqual(before[0] - mine.troops, before[1] - theirs.troops)

    def test_stronger_generals_hit_much_harder(self):
        world = World("hanzhong", C.SHU, seed=1)
        a, b = army(world, "황충"), army(world, "하후돈")
        b.troops = a.troops
        a.power, b.power = 100, 70
        ratio = world._attack_power(a) / world._attack_power(b)
        self.assertGreater(ratio, 1.8)

    def test_ai_hunts_enemy_generals_before_cities(self):
        world = World("hanzhong", C.SHU, seed=1)
        world.clock = 400
        side = world.foe
        for a in world.alive_armies(side):
            a.order, a.path = None, []
        for a in world.alive_armies(world.rival(side)):
            a.x, a.y = tilemap.center(*world.map.nearest_passable(*tilemap.cell_at(500, 500)))   # 성벽 밖에 나와 있는 적장
        world._ai(side)
        hunting = [a for a in world.alive_armies(side) if a.order and a.order[0] == "army"]
        self.assertTrue(hunting)

    def test_dead_general_never_returns(self):
        world = quiet_world()
        guan = army(world, "황충")
        place(guan, 500, 500)
        world._hurt(guan, 10 ** 9)
        run(world, 30)
        self.assertFalse(guan.alive)
        self.assertIn("황충", world.snapshot(C.SHU, [])["dead"])
        self.assertIn("황충", world.snapshot(C.WEI, [])["slain"])
        self.assertFalse(world.order_move(C.SHU, guan.id, 300, 300))

    def test_orders_only_for_own_living_armies(self):
        world = quiet_world()
        guan = army(world, "황충")
        self.assertFalse(world.order_move(C.WEI, guan.id, 100, 100))
        self.assertFalse(world.order_move(C.SHU, 9999, 100, 100))
        self.assertFalse(world.order_move(C.SHU, guan.id, math.nan, 100))
        self.assertFalse(world.order_city(C.SHU, guan.id, "없는 성"))
        self.assertFalse(world.order_army(C.SHU, guan.id, army(world, "장비").id))

    def test_march_reaches_destination(self):
        world = quiet_world()
        zhao = army(world, "조운")
        goal = tilemap.center(*world.map.nearest_passable(*tilemap.cell_at(zhao.x + 160, zhao.y - 64)))
        self.assertTrue(world.order_move(C.SHU, zhao.id, *goal))
        run(world, 60)
        self.assertLess(math.hypot(zhao.x - goal[0], zhao.y - goal[1]), 20)
        self.assertIsNone(zhao.order)

    def test_siege_captures_fort_and_headquarters_wins(self):
        world = quiet_world()
        for unit in world.alive_armies(C.WEI):
            unit.alive = False
        for unit in world.alive_armies(C.SHU):
            self.assertTrue(world.order_city(C.SHU, unit.id, "fa"))
        run(world, 200)
        self.assertEqual(world.cities["fa"].owner, C.SHU)
        self.assertIsNone(world.winner)
        for unit in world.alive_armies(C.SHU):
            world.order_city(C.SHU, unit.id, "hq1")
        run(world, 600)
        self.assertEqual(world.winner, C.SHU)
        clock = world.clock
        run(world, 5)
        self.assertEqual(world.clock, clock)

    def test_losing_every_general_is_defeat(self):
        world = quiet_world()
        for unit in world.alive_armies(C.SHU):
            unit.alive = False
        world.step()
        self.assertEqual(world.winner, C.WEI)

    def test_allies_keep_fighting_after_own_generals_fall(self):
        world = World("yellow", C.SHU, seed=1)
        world.humans.add(C.SHU)
        for unit in world.armies.values():
            if unit.faction == C.SHU:
                unit.alive = False
        world.step()
        self.assertIsNone(world.winner)
        self.assertTrue(world.snapshot(C.SHU, [])["spec"])
        world.set_fast(C.SHU, True)
        self.assertEqual(world.fast, 4)
        for unit in world.armies.values():
            unit.alive = False
        world.step()
        self.assertEqual(world.winner, world.foe)
        self.assertEqual(world.fast, 1)

    def test_help_an_ally_then_fight_its_foe(self):
        world = World("yellow", C.SHU, seed=1)
        world.humans.add(C.SHU)
        guan = army(world, "관우")
        ally = army(world, "황보숭")
        self.assertFalse(world.order_help(C.SHU, guan.id, army(world, "장비").id + 999))
        self.assertTrue(world.order_help(C.SHU, guan.id, ally.id))
        self.assertEqual(guan.order, ("help", ally.id))
        run(world, 15)
        self.assertLess(math.hypot(guan.x - ally.x, guan.y - ally.y), 160)
        self.assertTrue(guan.help == ally.id)
        world.order_move(C.SHU, guan.id, 300, 400)
        self.assertIsNone(guan.help)

    def test_yellow_turbans_call_reinforcements(self):
        world = World("yellow", C.SHU, seed=1)
        world.humans.add(C.SHU)
        before = len(world.alive_armies(world.foe))
        while world.clock < 112:
            world.step()
        self.assertEqual(len(world.alive_armies(world.foe)), before + 2)
        self.assertTrue(any(e[0] == "fx" for e in [e for e in world.pop_events()] + [["fx"]]))

    def test_zhuge_fire_plot_burns_the_enemy_cluster(self):
        world = World("bowang", C.SHU, seed=1)
        world.humans.update(world.sides)
        world.clock = 74.5
        run(world, 3)
        burning = [a for a in world.alive_armies(C.WEI) if world._on(a, "burn")]
        self.assertTrue(burning)
        self.assertGreater(world.hold, 2)             # 이야기 장면이 나오는 동안 싸움이 멈춘다
        clock = world.clock
        run(world, 1)
        self.assertEqual(world.clock, clock)
        run(world, 3)
        out = burning[0]
        place(out, 900, 900)                       # 성 밖에서는 병력을 채우지 못해 그대로 타들어 간다
        out.troops = 4000
        run(world, 3)
        self.assertLess(out.troops, 4000)
        self.assertTrue(any(a["st"] for a in world.snapshot(C.SHU, [])["a"]))

    def test_plot_hits_the_player_when_the_enemy_casts_it(self):
        world = World("bowang", C.WEI, seed=1)         # 제갈량의 화계는 촉이 쓴다. 조조가 하면 맞는 쪽
        world.humans.update(world.sides)
        world.clock = 74.5
        run(world, 3)
        event = next(e for e in world.pop_events() if e[0] == "fx")
        self.assertEqual((event[8], event[10]), ("제갈량", True))
        self.assertTrue(any(world._on(a, "burn") for a in world.alive_armies(C.WEI)))
        self.assertFalse(any(world._on(a, "burn") for a in world.alive_armies(C.SHU)))

    def test_zhang_jue_fog_and_zhang_fei_roar(self):
        world = World("yellow", C.SHU, seed=1)
        world.humans.update(world.sides)
        jue = army(world, "장각")
        enemies = [a for a in world.armies.values() if a.team == C.SHU][:3]
        for a in enemies:
            place(a, jue.x + 40, jue.y)
        jue.cd = 0
        run(world, 2)
        self.assertTrue(all(world._on(a, "slow") and world._on(a, "weak") for a in enemies))
        world.hold = 0                                   # 앞 장면이 끝난 뒤
        fei = army(world, "장비")
        fei.cd = 0
        foes = [a for a in world.armies.values() if a.team == world.foe][:3]
        for a in foes:
            place(a, fei.x + 30, fei.y)
        run(world, 6)
        self.assertTrue(all(world._on(a, "stun") for a in foes))
        x = foes[0].x
        foes[0].path = [(x + 200, foes[0].y)]
        run(world, 1)
        self.assertEqual(foes[0].x, x)

    def test_time_limit_judges_by_forts(self):
        world = quiet_world()
        world.cities["fm"].owner = C.SHU
        world.cities["fa"].owner = C.SHU
        world.cities["fc"].owner = C.SHU
        world.clock = C.MATCH_SECONDS
        world.step()
        self.assertEqual(world.winner, C.SHU)

    def test_refill_in_own_city_costs_food(self):
        world = quiet_world()
        guan = army(world, "황충")
        home = world.capital(C.SHU)
        place(guan, home.x, home.y)
        guan.troops = 1000
        food = world.food[C.SHU]
        run(world, 3)
        self.assertGreater(guan.troops, 1500)
        self.assertLess(world.food[C.SHU], food)

    def test_ai_war_finishes(self):
        world = World("yellow", C.WU, seed=5)
        while world.winner is None:
            world.step()
            world.pop_events()
        self.assertIn(world.winner, world.sides)

    def test_snapshot_hides_enemy_orders(self):
        world = World("hanzhong", C.SHU, seed=1)
        run(world, 5)
        state = json.loads(json.dumps(world.snapshot(C.SHU, world.pop_events())))
        self.assertTrue(all(a["order"] is None and a["path"] == [] for a in state["a"] if a["f"] != C.SHU))


class CampaignTest(unittest.TestCase):
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "c.json")
            campaign = Campaign(path)
            self.assertIsNone(campaign.faction)
            campaign.faction = C.SHU
            campaign.finish("hanzhong", False, ["조진", "진무"])
            self.assertEqual(campaign.record, {"cleared": [], "slain": ["조진"]})
            for war_id in C.wars_for(C.SHU):
                campaign.finish(war_id, True, [])
            again = Campaign(path)
            self.assertEqual(again.faction, C.SHU)
            self.assertTrue(again.unified())
            self.assertEqual(again.record["slain"], ["조진"])
            with open(path, "w", encoding="utf-8") as f:
                f.write("{broken")
            self.assertIsNone(Campaign(path).faction)


class UnlockTest(unittest.TestCase):
    def test_wars_open_in_story_order(self):
        campaign = Campaign()
        for faction in C.FACTIONS:
            campaign.faction = faction
            wars = C.wars_for(faction)
            main = [w for w in wars if not C.WARS[w].get("extra")]
            side = [w for w in wars if C.WARS[w].get("extra")]
            self.assertEqual(main[0], "yellow")
            for group in (main[1:], side):
                years = [C.WARS[w]["year"] for w in group]
                self.assertEqual(years, sorted(years))
            for count, war_id in enumerate(wars, 1):
                self.assertEqual(campaign.unlocked(), wars[:count])
                campaign.finish(war_id, False, [])
                self.assertEqual(campaign.next_war(), war_id)
                campaign.finish(war_id, True, [])
            self.assertIsNone(campaign.next_war())
            self.assertEqual(campaign.unlocked(), wars)

    def test_story_ends_at_chibi_then_side_stories_open(self):
        campaign = Campaign()
        for faction in C.FACTIONS:
            campaign.faction = faction
            main = [w for w in C.wars_for(faction) if not C.WARS[w].get("extra")]
            self.assertEqual((main[0], main[-1]), ("yellow", C.FINAL_WAR))
            self.assertEqual(C.wars_for(faction)[:len(main)], main)
            for war_id in main:
                self.assertFalse(campaign.story_done())
                campaign.finish(war_id, True, [])
            self.assertTrue(campaign.story_done())
            self.assertFalse(campaign.unified())
        self.assertEqual(C.wars_for(C.SHU)[:2], ["yellow", "sishui"])        # 앞선 싸움이 먼저 열린다

    def test_already_cleared_wars_stay_open(self):
        campaign = Campaign()
        campaign.faction = C.SHU
        campaign.record["cleared"] = ["hanzhong"]
        self.assertEqual(campaign.unlocked(), ["yellow", "hanzhong"])


class TutorialTest(unittest.TestCase):
    def test_steps_advance_by_actions(self):
        world = quiet_world()
        done = []
        tutorial = Tutorial(C.SHU, "정군산", lambda: done.append(True))
        for key, *_ in STEPS:
            self.assertEqual(tutorial.step[0], key)
            if key == "capture":
                world.cities["fa"].owner = C.SHU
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
        self.assertEqual(done, [True])


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.server, self.thread = start_in_thread(port=0)
        self.conns = []

    def tearDown(self):
        for conn in self.conns:
            conn.close()
        self.server.stopping = True
        self.thread.join(3)

    def join(self, faction, war="hanzhong", gone=()):
        conn = Connection("127.0.0.1", self.server.port, faction, war, gone)
        self.conns.append(conn)
        return conn

    def wait(self, check, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if check():
                return True
            time.sleep(0.05)
        return False

    def test_one_lord_per_side_and_room_per_war(self):
        self.join(C.SHU)
        self.join(C.WEI)
        self.join(C.WU, "chibi")
        with self.assertRaises(ConnectionError):
            self.join(C.SHU)
        self.assertEqual(self.server.rooms["hanzhong"].world.humans, {C.SHU, C.WEI})
        self.assertEqual(set(self.server.rooms), {"hanzhong", "chibi"})

    def test_rejects_wrong_side_and_bad_gone_list(self):
        for faction, war, gone in ((C.WU, "hanzhong", []), (C.SHU, "없는 전쟁", []), (C.SHU, "hanzhong", [1])):
            with self.assertRaises(ConnectionError):
                self.join(faction, war, gone)
        self.assertEqual(self.server.rooms, {})

    def test_gone_generals_are_left_out(self):
        self.join(C.SHU, gone=["조진"])
        self.assertNotIn("조진", [a.name for a in self.server.rooms["hanzhong"].world.alive_armies(C.WEI)])

    def test_orders_and_leaving_closes_the_room(self):
        conn = self.join(C.SHU)
        world = self.server.rooms["hanzhong"].world
        guan, enemy = army(world, "황충"), army(world, "조휴")
        conn.send({"t": "move", "a": enemy.id, "x": 100, "y": 100})
        conn.send({"t": "move", "a": guan.id, "x": guan.x + 200, "y": guan.y})
        self.assertTrue(self.wait(lambda: guan.order is not None))
        self.assertNotEqual(enemy.order, ("move", tilemap.cell_at(100, 100)))
        conn.close()
        self.assertTrue(self.wait(lambda: not self.server.rooms))

    def test_garbage_only_drops_that_connection(self):
        good = self.join(C.SHU)
        for line in (b"not json\n", b"[1,2]\n", b'{"t":"join","faction":"x"}\n', b'{"t":"join","war":[1]}\n',
                     b"x" * 20000 + b"\n"):
            with socket.create_connection(("127.0.0.1", self.server.port), timeout=3) as sock:
                sock.sendall(line)
        bad = self.join(C.WU, "chibi")
        bad.send({"t": "move", "a": "zz"})
        self.assertTrue(self.wait(lambda: "chibi" not in self.server.rooms))
        good.send({"t": "chat", "text": "들리는가"})
        self.assertTrue(self.wait(lambda: any(
            any(e[0] == "chat" for e in m["ev"]) for m in list(good.inbox.queue))))


def click(app, pos, button=1):
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        app.handle(pygame.event.Event(kind, pos=(int(pos[0]), int(pos[1])), button=button))


class FlowTest(unittest.TestCase):
    """이야기부터 전투와 결과까지 실제 서버와 화면(창 없이)으로 해 본다."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = open_window()
        cls.server, cls.thread = start_in_thread(port=0)

    @classmethod
    def tearDownClass(cls):
        cls.server.stopping = True
        cls.thread.join(3)

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.app = App(self.screen, "127.0.0.1", self.server.port, os.path.join(self.folder.name, "c.json"))

    def tearDown(self):
        self.app.scene.leave()
        self.folder.cleanup()
        self.wait_empty()

    def frames(self, seconds, step=0.05):
        for _ in range(int(seconds / step)):
            self.app.update(step)
            self.app.draw()

    def to_battle(self):
        app = self.app
        app.campaign.records[C.SHU]["cleared"] = list(BEFORE_HANZHONG)    # 한중을 열어 둔다
        click(app, (scenes.Story.SKIP[0] + 5, scenes.Story.SKIP[1] + 5))
        self.frames(0.6)
        click(app, scenes.LordSelect.CARDS[C.SHU].center)
        self.frames(0.6)
        self.assertIsInstance(app.scene, scenes.Base)
        click(app, scenes.Base.GO.center)
        self.frames(0.6)
        click(app, app.scene.marker("hanzhong").center)
        self.assertEqual(app.scene.pick, "hanzhong")
        click(app, scenes.WarSelect.GO.center)
        self.frames(0.6)
        self.assertIsInstance(app.scene, scenes.Depart)
        self.frames(0.4)
        click(app, (320, 180))
        self.frames(0.8)
        self.assertIsInstance(app.scene, Battle)
        end = time.time() + 5
        while not app.scene.view.state and time.time() < end:
            time.sleep(0.05)
            self.frames(0.05)
        self.frames(0.5)
        return app.scene

    def wait_empty(self):
        end = time.time() + 3
        while self.server.rooms and time.time() < end:
            time.sleep(0.05)
        return not self.server.rooms

    def test_clicking_an_ally_sends_help_order(self):
        battle = self.to_battle()
        (row, uid), (_, other) = battle.renderer.roster[0], battle.renderer.roster[1]
        world = self.server.rooms["hanzhong"].world
        click(self.app, row.center)
        ally = {"id": other, "n": world.armies[other].name, "f": C.HAN, "tm": C.SHU}
        battle.renderer.pick = lambda pos: ("army", ally)
        click(self.app, (320, 200))
        time.sleep(0.4)
        self.assertEqual(world.armies[uid].order, ("help", other))

    def test_story_to_battle_orders_and_retreat(self):
        self.assertIsInstance(self.app.scene, scenes.Story)
        battle = self.to_battle()
        self.assertEqual(list(self.server.rooms), ["hanzhong"])
        row, uid = battle.renderer.roster[0]
        click(self.app, row.center)
        self.assertEqual(battle.selected, uid)
        unit = self.server.rooms["hanzhong"].world.armies[uid]
        spot = next((x, y) for x in range(300, 500, 20) for y in range(100, 280, 20)
                    if battle.renderer.pick((x, y))[0] == "ground")
        click(self.app, spot)
        time.sleep(0.4)
        self.assertTrue(unit.order, "지도를 누르면 명령이 내려가야 한다")
        click(self.app, (320, 200), button=3)
        self.assertIsNone(battle.selected)
        before = list(battle.renderer.cam)
        battle.renderer.pan(60, -40)
        self.assertNotEqual(battle.renderer.cam, before)
        for _ in range(2):
            self.app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, scancode=pygame.KSCAN_ESCAPE,
                                               mod=0, unicode=""))
        self.frames(0.8)
        self.assertIsInstance(self.app.scene, scenes.Result)
        self.assertFalse(self.app.scene.result["won"])
        click(self.app, scenes.Result.BACK.center)
        self.frames(0.8)
        self.assertIsInstance(self.app.scene, scenes.Base)
        self.assertTrue(self.wait_empty())

    def test_only_the_current_era_can_be_chosen(self):
        self.app.campaign.faction = C.SHU
        self.app.switch("wars")
        scene = self.app.scene
        self.assertEqual((scene.wars, scene.pick), (["yellow"], "yellow"))
        self.assertEqual(scene.locked, [w for w in C.wars_for(C.SHU) if not C.WARS[w].get("extra")][1:])      # 외전은 감춰 둔다
        click(self.app, scene.marker("chibi").center)
        self.assertEqual(scene.pick, "yellow")

    def test_memory_replays_without_touching_the_record(self):
        campaign = self.app.campaign
        campaign.faction = C.SHU
        campaign.record["cleared"] = ["yellow"]
        campaign.record["slain"] = ["장각"]
        self.app.switch("base")
        click(self.app, scenes.Base.MEMORY.center)
        self.frames(0.8)
        scene = self.app.scene
        self.assertIsInstance(scene, scenes.Memory)
        self.assertEqual((scene.wars, scene.pick), (["yellow"], "yellow"))
        click(self.app, scenes.WarSelect.GO.center)
        self.frames(0.6)
        self.frames(0.4)
        click(self.app, (320, 180))
        self.frames(0.8)
        self.assertIsInstance(self.app.scene, Battle)
        world = self.server.rooms["yellow"].world
        self.assertIn("장각", [a.name for a in world.alive_armies(C.YELLOW)])        # 그때 그대로
        world._hurt(army(world, "장보"), 10 ** 9)
        world._capture(world.capital(C.YELLOW), C.SHU)
        end = time.time() + 8
        while not isinstance(self.app.scene, scenes.Result) and time.time() < end:
            time.sleep(0.02)
            self.frames(0.1, 0.1)
        self.assertTrue(self.app.scene.result["replay"])
        self.assertEqual(campaign.record, {"cleared": ["yellow"], "slain": ["장각"]})
        click(self.app, scenes.Result.BACK.center)
        self.frames(0.8)
        self.assertIsInstance(self.app.scene, scenes.Memory)

    def test_victory_is_recorded(self):
        self.to_battle()
        world = self.server.rooms["hanzhong"].world
        world._hurt(army(world, "조진"), 10 ** 9)
        world._capture(world.capital(C.WEI), C.SHU)
        end = time.time() + 8
        while not isinstance(self.app.scene, scenes.Result) and time.time() < end:
            time.sleep(0.02)
            self.frames(0.1, 0.1)
        self.assertIsInstance(self.app.scene, scenes.Result)
        self.assertTrue(self.app.scene.result["won"])
        record = Campaign(self.app.campaign.path).record
        self.assertEqual(record, {"cleared": BEFORE_HANZHONG + ["hanzhong"], "slain": ["조진"]})


    def test_no_retreat_when_food_runs_out(self):
        """군량이 바닥나면 성으로 물러나 봐야 채울 수 없으니 AI 부대가 끝까지 싸운다."""
        world = World("sishui", C.SHU, seed=1)
        world.food[C.SHU] = 0.0
        army = next(a for a in world.alive_armies(C.SHU))
        army.troops = army.max_troops * 0.2
        self.assertFalse(world._can_refill(C.SHU))
        world.food[C.SHU] = 5000.0
        self.assertTrue(world._can_refill(C.SHU))

    def test_capture_label_with_allies(self):
        world = World("yellow", C.SHU, seed=1)
        self.assertGreater(len(world.members[world.faction]), 1)
        self.assertEqual(world.label(world.faction), "아군")
        self.assertEqual(world.label(world.foe), "적군" if len(world.members[world.foe]) > 1 else C.FACTION_NAMES[world.foe])
        solo = World("changban", C.SHU, seed=1)
        self.assertEqual(solo.label(solo.faction), C.FACTION_NAMES[C.SHU])


    def test_pause_and_fast_when_solo(self):
        world = World("yellow", C.SHU, seed=1)
        world.humans.add(C.SHU)
        self.assertTrue(world.solo())
        world.set_fast(C.SHU, True)
        self.assertEqual(world.fast, 4)
        world.set_fast(C.SHU, False)
        world.set_pause(C.SHU, True)
        self.assertTrue(world.paused)
        self.assertTrue(world.snapshot(C.SHU, [])["pause"])
        world.humans.add(C.WEI)                        # 사람이 둘이면 멈추거나 빠르게 돌릴 수 없다
        world.set_pause(C.SHU, True)
        world.set_fast(C.SHU, True)
        self.assertFalse(world.paused)
        self.assertEqual(world.fast, 1)


    def test_ultimate_is_used_once_and_stronger(self):
        world = World("yellow", C.SHU, seed=1)
        world.humans.update(world.sides)
        guan = army(world, "관우")
        boosted = world._ult(C.SKILLS["관우"])
        self.assertGreater(boosted["power"], C.SKILLS["관우"]["power"])
        self.assertGreater(boosted["secs"], C.SKILLS["관우"]["secs"])
        foe = next(a for a in world.armies.values() if a.team == world.foe)
        place(foe, guan.x + 20, guan.y)
        guan.cd = 0
        run(world, 3)
        self.assertTrue(guan.used)
        self.assertTrue(world._on(guan, "rage"))
        world.statuses = getattr(world, "statuses", None)
        guan.st.clear()
        world.hold = 0
        guan.cd = 0
        run(world, 3)
        self.assertFalse(world._on(guan, "rage"))         # 두 번째는 없다


class SlotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        pygame.init()
        cls.screen = open_window()

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.app = App(self.screen, "127.0.0.1", C.PORT, save_dir=self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def frames(self, seconds, step=0.05):
        for _ in range(int(seconds / step)):
            self.app.update(step)
            self.app.draw()

    def test_title_then_slots_then_new_game(self):
        app = self.app
        self.assertIsInstance(app.scene, scenes.Title)
        self.frames(0.3)
        self.app.draw()
        self.assertEqual(tuple(self.screen.get_at((5, 5)))[:3], (255, 255, 255))     # 처음에는 흰 화면
        self.frames(2.0)
        click(app, scenes.Title.START.center)
        self.frames(0.6)
        self.assertIsInstance(app.scene, scenes.Slots)
        self.assertEqual(app.scene.saves, [None, None, None])
        click(app, scenes.Slots.CARDS[1].center)                     # 빈 칸을 누르면 새로 시작
        self.frames(0.6)
        self.assertIsInstance(app.scene, scenes.Story)
        self.assertEqual(app.slot, 2)
        app.campaign.faction = C.WEI
        app.campaign.save()
        self.assertTrue(os.path.exists(os.path.join(self.folder.name, "slot2.json")))

    def test_continue_and_delete_a_slot(self):
        path = os.path.join(self.folder.name, "slot3.json")
        saved = Campaign(path)
        saved.faction = C.WU
        saved.record["cleared"] = ["yellow"]
        saved.save()
        app = self.app
        app.switch("slots")
        self.assertIsNone(app.scene.saves[0])
        self.assertEqual(app.scene.saves[2].faction, C.WU)
        click(app, scenes.Slots.DELETES[2].center)                    # 삭제 → 물음 → 아니오
        self.assertIsNotNone(app.scene.dialog)
        click(app, scenes.Scene.NO.center)
        self.assertIsNone(app.scene.dialog)
        self.assertTrue(os.path.exists(path))
        click(app, scenes.Slots.DELETES[2].center)                    # 삭제 → 예
        click(app, scenes.Scene.YES.center)
        self.assertFalse(os.path.exists(path))
        self.assertEqual(app.scene.saves, [None, None, None])

    def test_open_saved_slot_goes_to_base_and_restart_asks_first(self):
        path = os.path.join(self.folder.name, "slot1.json")
        saved = Campaign(path)
        saved.faction = C.SHU
        saved.tutorial_done = True
        saved.record["cleared"] = ["yellow"]
        saved.save()
        app = self.app
        app.switch("slots")
        click(app, scenes.Slots.CARDS[0].center)
        self.frames(0.6)
        self.assertIsInstance(app.scene, scenes.Base)
        click(app, scenes.Base.STORY.center)                          # 이야기 다시 → 물음
        self.assertIn("다시 시작할까요", app.scene.dialog[0])
        click(app, scenes.Scene.NO.center)
        self.assertEqual(app.campaign.record["cleared"], ["yellow"])
        click(app, scenes.Base.STORY.center)
        click(app, scenes.Scene.YES.center)
        self.frames(0.6)
        self.assertIsInstance(app.scene, scenes.Story)
        self.assertIsNone(app.campaign.faction)
        self.assertFalse(app.campaign.tutorial_done)                  # 책사의 가르침이 다시 나온다
        self.assertEqual(app.campaign.records[C.SHU], {"cleared": [], "slain": []})

    def test_old_single_save_moves_to_slot_one(self):
        old = os.path.join(self.folder.name, "campaign.json")
        saved = Campaign(old)
        saved.faction = C.WEI
        saved.save()
        app = App(self.screen, "127.0.0.1", C.PORT, save_dir=self.folder.name)
        self.assertFalse(os.path.exists(old))
        self.assertEqual(Campaign.peek(app.slot_path(1)).faction, C.WEI)


    def test_rage_hit_effect_draws_for_every_kind(self):
        from warlord.render import Renderer
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pygame.init()
        surface = pygame.Surface((640, 360))
        renderer = Renderer("chibi")
        for kind in ("spear", "cav", "bow"):
            unit = {"f": C.SHU, "k": kind}
            for beat in (0.0, 0.2, 0.45, 0.8):
                renderer._rage_hit(surface, unit, (200, 200), (230, 200), beat, 3)



class DuelTest(unittest.TestCase):
    def make(self, weak=True):
        w = World("yellow", C.SHU, seed=1)
        w.humans.add(C.SHU)
        w.clock = C.DUEL_FIRST + 40
        chief = next(a for a in w.armies.values() if a.chief and a.team == w.foe)
        if weak:
            for a in w.alive_armies(w.foe):
                if a is not chief:
                    a.troops *= 0.15
            chief.troops *= 0.3
        return w, chief

    def test_offer_when_foe_is_at_a_disadvantage_even_with_generals_left(self):
        w, chief = self.make()
        self.assertGreater(len(w.alive_armies(w.foe)), 1)
        w.step()
        self.assertEqual(w.duel["state"], "offer")

    def test_no_offer_when_foe_is_not_at_a_disadvantage(self):
        w, chief = self.make(weak=False)
        w.step()
        self.assertIsNone(w.duel)

    def test_no_offer_in_the_opening_minute(self):
        w, chief = self.make()
        w.clock = 5
        w.step()
        self.assertIsNone(w.duel)

    def test_refuse_resumes_and_waits_before_asking_again(self):
        w, chief = self.make()
        w.step()
        w.duel_answer(C.SHU, 0)
        self.assertIsNone(w.duel)
        for _ in range(5):
            w.step()
        self.assertIsNone(w.duel)
        w.clock += C.DUEL_GAP + 1
        w.hold = 0
        w.step()
        w.hold = 0
        w.step()
        self.assertIsNotNone(w.duel)

    def test_foe_chief_who_loses_dies_alone_and_the_war_goes_on(self):
        w, chief = self.make()
        w.step()
        champ = next(a for a in w.alive_armies(C.SHU) if a.faction == C.SHU)
        champ.power, champ.lead = 400, 400
        others = [a for a in w.alive_armies(w.foe) if a is not chief]
        self.assertTrue(others)
        w.duel_answer(C.SHU, champ.id)
        w.duel["manual"] = False
        self.assertEqual(w.duel["state"], "on")
        for _ in range(int((C.DUEL_ROUNDS * C.DUEL_BEAT + 5) * C.TICK_RATE)):
            w.step()
            if w.duel is None:
                break
        self.assertFalse(chief.alive)
        self.assertTrue(champ.alive)
        self.assertIsNone(w.winner)                                   # 싸움은 이어진다
        self.assertTrue(all(a.alive for a in others))                 # 다른 적장은 그대로 산다

    def test_losing_champion_falls_and_the_war_goes_on(self):
        w, chief = self.make()
        w.step()
        champ = next(a for a in w.alive_armies(C.SHU) if a.faction == C.SHU)
        champ.power, champ.lead = 10, 1
        chief.power, chief.lead = 400, 400
        w.duel_answer(C.SHU, champ.id)
        w.duel["manual"] = False
        for _ in range(int((C.DUEL_ROUNDS * C.DUEL_BEAT + 5) * C.TICK_RATE)):
            w.step()
            if w.duel is None:
                break
        self.assertFalse(champ.alive)
        self.assertTrue(chief.alive)
        self.assertIsNone(w.winner)

    def test_abilities_decide_damage(self):
        w, chief = self.make()
        w.step()
        champ = next(a for a in w.alive_armies(C.SHU) if a.faction == C.SHU)
        w.duel_answer(C.SHU, champ.id)
        d = w.duel
        random.seed(5)
        champ.power, chief.lead = 150, 40
        weak_def = []
        for _ in range(60):
            d["hp"] = [9999.0, 9999.0]
            d["guard"] = [False, False]
            d["turn"] = 0
            d["sta"] = [100.0, 100.0]
            w._duel_act(d, champ, chief, "strike")
            weak_def.append(9999.0 - d["hp"][1])
        chief.lead = 400
        strong_def = []
        for _ in range(60):
            d["hp"] = [9999.0, 9999.0]
            d["guard"] = [False, False]
            d["turn"] = 0
            d["sta"] = [100.0, 100.0]
            w._duel_act(d, champ, chief, "strike")
            strong_def.append(9999.0 - d["hp"][1])
        self.assertGreater(sum(weak_def), sum(strong_def) * 1.5)

    def test_every_art_weapon_is_known_to_the_duel(self):
        from warlord import art
        for name, look in art.LOOKS.items():
            self.assertEqual(C.WEAPON_OF.get(name), look["weapon"], name)
            self.assertIn(look["weapon"], C.DUEL_WEAPONS)
        for kind in C.DEFAULT_WEAPON.values():
            self.assertIn(kind, C.DUEL_WEAPONS)

    def start_duel(self, champ_name="관우"):
        w, chief = self.make()
        w.step()
        champ = next(a for a in w.alive_armies(C.SHU) if a.name == champ_name)
        w.duel_answer(C.SHU, champ.id)
        return w, champ, chief

    def test_rage_skill_raises_damage(self):
        w, champ, chief = self.start_duel("관우")
        d = w.duel
        chief.lead = 50
        d["used"][0] = True
        d["fx"][0]["rage"], d["fx"][0]["mult"] = 0, 1.0
        random.seed(3)
        plain = []
        for _ in range(80):
            d["hp"], d["turn"], d["guard"] = [9999.0, 9999.0], 0, [False, False]
            d["sta"] = [100.0, 100.0]
            w._duel_act(d, champ, chief, "strike")
            plain.append(9999.0 - d["hp"][1])
        boosted = []
        for _ in range(80):
            d["hp"], d["turn"], d["guard"] = [9999.0, 9999.0], 0, [False, False]
            d["fx"][0]["rage"], d["fx"][0]["mult"] = 5, 1.6
            d["sta"] = [100.0, 100.0]
            w._duel_act(d, champ, chief, "strike")
            boosted.append(9999.0 - d["hp"][1])
        self.assertGreater(sum(boosted), sum(plain) * 1.3)

    def test_roar_makes_the_foe_lose_two_turns(self):
        w, champ, chief = self.start_duel("장비")
        d = w.duel
        self.assertEqual(w._duel_skill(d, 0, champ, chief), C.SKILLS["장비"]["title"])
        self.assertEqual(d["fx"][1]["skip"], 2)
        d["turn"] = 1
        before = d["hp"][0]
        d["sta"] = [100.0, 100.0]
        w._duel_act(d, champ, chief, "strike")
        self.assertEqual(d["last"]["kind"], "stunned")
        self.assertEqual(d["hp"][0], before)

    def test_fire_burns_over_several_turns_and_skill_is_used_once(self):
        w, champ, chief = self.start_duel("관우")
        d = w.duel
        champ.name = "주유"                                   # 화계를 쓰는 장수
        self.assertEqual(w._duel_skill(d, 0, champ, chief), C.SKILLS["주유"]["title"])
        self.assertGreater(d["fx"][1]["burn"], 0)
        d["turn"] = 1
        hp = d["hp"][1]
        d["sta"] = [100.0, 100.0]
        w._duel_act(d, champ, chief, "strike")
        self.assertGreater(d["last"]["burn"], 0)
        self.assertTrue(d["used"][0])

    def test_player_chooses_the_technique(self):
        w, champ, chief = self.start_duel("진무")
        d = w.duel
        self.assertTrue(w._duel_waiting(d))
        before = d["sta"][0]
        self.assertTrue(w.duel_choose(C.SHU, "heavy"))
        self.assertEqual(d["last"]["who"], 0)
        self.assertIn(d["last"]["kind"], ("heavy",))
        self.assertLess(d["sta"][0], before)
        self.assertEqual(d["turn"], 1)
        self.assertFalse(w.duel_choose(C.SHU, "strike"))          # 상대 차례에는 고를 수 없다
        self.assertFalse(w.duel_choose(C.WEI, "strike"))

    def test_not_enough_stamina_blocks_heavy_and_guard_refills(self):
        w, champ, chief = self.start_duel("진무")
        d = w.duel
        d["sta"][0] = 5.0
        self.assertNotIn("heavy", w._duel_costs(d, 0, champ))
        self.assertFalse(w.duel_choose(C.SHU, "heavy"))
        self.assertTrue(w.duel_choose(C.SHU, "guard"))
        self.assertGreater(d["sta"][0], 20)

    def test_skill_button_only_for_generals_with_a_skill_and_once(self):
        w, champ, chief = self.start_duel("진무")
        self.assertNotIn("skill", w._duel_costs(w.duel, 0, champ))
        w2, champ2, chief2 = self.start_duel("관우")
        self.assertIn("skill", w2._duel_costs(w2.duel, 0, champ2))
        self.assertTrue(w2.duel_choose(C.SHU, "skill"))
        self.assertTrue(w2.duel["used"][0])
        self.assertNotIn("skill", w2._duel_costs(w2.duel, 0, champ2))

    def test_idle_player_is_played_by_the_general_after_a_while(self):
        w, champ, chief = self.start_duel("관우")
        d = w.duel
        for _ in range(int((C.DUEL_THINK - 1) * C.TICK_RATE)):
            w.step()
        self.assertEqual(d["n"], 0)
        for _ in range(int(2 * C.TICK_RATE)):
            w.step()
        self.assertGreaterEqual(d["n"], 1)

    def test_weapons_trade_attack_for_defense_evenly_and_are_balanced(self):
        for key, wp in C.DUEL_WEAPONS.items():
            self.assertTrue(3 <= wp["atk"] <= 7, key)
        w = World("yellow", C.SHU, seed=1)
        w.humans.add(C.SHU)
        champ = next(a for a in w.alive_armies(C.SHU) if a.name == "진무")
        chief = next(a for a in w.alive_armies(w.foe) if a.chief)
        chief.name = "마륭"
        for a in (champ, chief):
            a.power, a.lead, a.kind = 90, 90, "spear"
            a.troops = a.max_troops
        saved = dict(C.WEAPON_OF)
        random.seed(11)
        try:
            for mine in C.DUEL_WEAPONS:
                wins = 0.0
                games = 0
                for other in C.DUEL_WEAPONS:
                    for k in range(40):
                        C.WEAPON_OF["진무"], C.WEAPON_OF["마륭"] = mine, other
                        d = dict(state="on", a=champ.id, foe=chief.id, t=0.0, hp=[w._duel_hp(champ), w._duel_hp(chief)], n=0,
                                 last=None, guard=[False, False], fx=[w._fx(), w._fx()], used=[False, False],
                                 sta=[100.0, 100.0], think=0.0, manual=False, beat=0, turn=k % 2)
                        d["max"] = list(d["hp"])
                        while min(d["hp"]) > 0 and d["n"] < C.DUEL_ROUNDS:
                            w._duel_act(d, champ, chief)
                        wins += d["hp"][0] / d["max"][0] > d["hp"][1] / d["max"][1]
                        games += 1
                self.assertTrue(0.36 < wins / games < 0.64, (mine, wins / games))
        finally:
            C.WEAPON_OF.clear()
            C.WEAPON_OF.update(saved)

    def test_waiting_for_answer_freezes_time(self):
        w, chief = self.make()
        w.step()
        t = w.clock
        for _ in range(10):
            w.step()
        self.assertEqual(w.clock, t)

    def test_duel_scene_draws_every_war(self):
        from warlord import duel
        pygame.init()
        surface = pygame.Surface((640, 360))
        for war_id in C.WARS:
            for mirror in (False, True):
                duel.stage(war_id, mirror)
        d = {"state": "on", "name": "장각", "a": 1, "foe": 2, "left": 40, "hp": [300, 200], "max": [400, 400],
             "last": {"n": 1, "who": 0, "kind": "heavy", "hit": True, "dmg": 60}, "nm": ["관우", "장각"],
             "pw": [97, 90], "df": [95, 96], "kd": ["spear", "spear"], "fc": [C.SHU, C.YELLOW], "guard": [False, True],
             "wp": ["guandao", "staff"], "sk": ["청룡언월도의 위엄", None], "sc": ["rage", None], "used": [True, False],
             "st": [["분노"], ["화염", "기절"]], "sta": [80, 30], "wait": True, "think": 9,
             "opts": {"strike": 6, "heavy": 24, "guard": 0}, "have": True, "wa": [6, 4], "sc": ["rage", None]}
        for kind, hit in (("heavy", True), ("strike", False), ("guard", False), ("stunned", False), ("burned", False)):
            d["last"].update(kind=kind, hit=hit, skill="청룡언월도의 위엄" if kind == "heavy" else None, burn=12, combo=kind == "strike")
            for since in (0.0, 0.3, 0.6, 1.2):
                duel.draw(surface, d, "chibi", C.SHU, 1.0, since, False)


class BaseScreenTest(unittest.TestCase):
    def test_allied_generals_each_speak_their_own_line(self):
        names = ["하후돈", "하후연", "허저", "조인", "악진", "우금", "이전", "전위", "장료", "서황"]
        lines = {scenes.ally_line(n, "현덕") for n in names}
        self.assertEqual(len(lines), len(names))

    def test_deputies_have_names_and_one_stands_in_base(self):
        self.assertTrue(all(not n.startswith("부장") for n in C.DEPUTY_NAMES))
        self.assertEqual(len(C.DEPUTY_NAMES), len(C.DEPUTIES))
        self.assertIn(C.DEPUTIES[0][0], scenes.GENERAL_LINES)

    def test_lord_sits_at_the_castle_gate(self):
        x, y = scenes.Base.THRONE
        self.assertLess(y, 200)
        self.assertEqual(x, 320)


class CityRuleTest(unittest.TestCase):
    def test_neutral_fort_goes_to_first_arrival(self):
        w = World("yellow", C.SHU, seed=1)
        fort = next(c for c in w.cities.values() if c.owner == C.FREE)
        army = next(a for a in w.alive_armies(C.SHU))
        army.x, army.y = fort.x, fort.y + 20
        army.order = None
        w.step()
        self.assertEqual(fort.owner, C.SHU)

    def test_headquarters_hurts_attackers(self):
        w = World("yellow", C.SHU, seed=1)
        hq = w.cities["hq1"]
        army = next(a for a in w.alive_armies(C.SHU))
        army.x, army.y = hq.x, hq.y + 40
        army.order = ("city", "hq1")
        before = army.troops
        for _ in range(int(C.TICK_RATE)):
            w.step()
        self.assertLess(army.troops, before - 100)


class PauseMenuTest(unittest.TestCase):
    def test_pause_shows_resume_quit_and_surrender(self):
        from warlord.render import GameView, Renderer
        screen = open_window()
        w = World("hanzhong", C.SHU, seed=1)
        w.humans.add(C.SHU)
        view, renderer = GameView(), Renderer("hanzhong")
        view.apply(json.loads(json.dumps(w.snapshot(C.SHU, w.pop_events()))))
        renderer.draw(screen, view, {"mouse": (0, 0)}, None)
        self.assertNotIn("resume", renderer.buttons)
        w.set_pause(C.SHU, True)
        view.apply(json.loads(json.dumps(w.snapshot(C.SHU, w.pop_events()))))
        renderer.draw(screen, view, {"mouse": (0, 0)}, None)
        for key in ("resume", "quit", "surrender"):
            self.assertIn(key, renderer.buttons)


if __name__ == "__main__":
    unittest.main()

