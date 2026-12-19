"""창을 띄우지 않고 실제 게임 장면을 screenshots/ 에 저장한다 (2배 크기).

화면 흐름은 게임의 App 을 그대로 쓰고, 전투는 AI 끼리 진행시켜 그린다.
"""

import json
import os
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame  # noqa: E402

from warlord import config as C  # noqa: E402
from warlord.client import App, open_window  # noqa: E402
from warlord.pixel import scaled  # noqa: E402
from warlord.render import GameView, Renderer  # noqa: E402
from warlord.tutorial import Tutorial  # noqa: E402
from warlord.world import World  # noqa: E402

pygame.init()
screen = open_window()
os.makedirs("screenshots", exist_ok=True)


def save(name):
    pygame.image.save(scaled(screen, 2), os.path.join("screenshots", name + ".png"))
    print("저장:", name)


folder = tempfile.TemporaryDirectory()
app = App(screen, "127.0.0.1", C.PORT, os.path.join(folder.name, "campaign.json"))


def scene(name, arg=None, seconds=1.0, shot=None):
    app.switch(name, arg)
    for _ in range(int(seconds * 20)):
        app.update(0.05)
    app.fade = 0
    app.draw()
    if shot:
        save(shot)


app.save_dir = os.path.join(folder.name, "slots")
os.makedirs(app.save_dir)
from warlord.campaign import Campaign  # noqa: E402
for number, faction, cleared, slain in ((1, C.SHU, ["yellow", "sishui"], ["장각", "화웅"]), (3, C.WEI, [], [])):
    saved = Campaign(app.slot_path(number))
    saved.faction, saved.record["cleared"], saved.record["slain"] = faction, cleared, slain
    saved.save()
scene("title", seconds=3, shot="18_title")
scene("slots", shot="19_slots")
app.scene.ask("저장칸 1의 기록을 지울까요?\n지운 기록은 되돌릴 수 없습니다.", lambda: None)
app.draw()
save("20_slot_delete")
scene("story", seconds=4, shot="01_story")
app.scene.page, app.scene.t = 1, 4.0
app.draw()
save("02_story_rebels")
app.scene.page, app.scene.t = 2, 4.0
app.draw()
save("03_story_heroes")
app.campaign.faction = C.SHU
scene("lord", shot="04_lord")
scene("base", shot="05_base")
scene("wars", shot="06_wars")
app.campaign.record["cleared"] = ["yellow", "bowang", "xinye", "changban", "chibi"]
scene("memory", shot="14_memory")
scene("wars", shot="15_side_story")
app.campaign.record["cleared"] = []
app.switch("depart", "hanzhong")
app.scene.done = True                     # 서버에 붙지 않고 행군 장면만 그린다
for _ in range(70):
    app.update(0.05)
app.fade = 0
app.draw()
save("07_depart")


def battle(war_id, wanted, seed=3, tutorial=None, idle=False):
    """AI 끼리 싸우게 하고 조건이 맞는 순간들을 저장한다."""
    world, view, renderer = World(war_id, C.SHU, seed=seed), GameView(), Renderer(war_id)
    if idle:
        world.humans.add(C.SHU)           # 명령을 기다리는 모습
    home = world.capital(C.SHU)
    renderer.look_at(home.x + 120, home.y - 20)
    pending = dict(wanted)
    while pending and world.winner is None:
        world.step()
        state = json.loads(json.dumps(world.snapshot(C.SHU, world.pop_events())))
        view.apply(state)
        view.update(1 / C.TICK_RATE)
        for name, ready in list(pending.items()):
            found = ready(world)
            if found:
                spot, selected = found
                if spot:
                    renderer.look_at(*spot)
                guide = None
                if tutorial is not None:
                    guide = Tutorial(C.SHU, C.WARS[war_id]["forts"][0])
                    guide.index = tutorial
                renderer.draw(screen, view, {"selected": selected}, guide)
                save(name)
                del pending[name]
    for name in pending:
        print("조건에 닿지 못한 장면:", name)


battle("hanzhong", {"08_battle_start": lambda w: w.clock > 1.0 and (None, None)}, tutorial=0, idle=True)


def marching(w):
    army = next((a for a in w.alive_armies(w.faction) if a.path), None)
    return w.clock > 9 and army and ((army.x + 60, army.y - 40), army.id)


def clash(w):
    for a in w.alive_armies():
        near = [b for b in w.alive_armies() if abs(a.x - b.x) < 90 and abs(a.y - b.y) < 70]
        if a.fighting and len({b.faction for b in near}) == 2 and len(near) >= 4:
            return (a.x, a.y), None


def siege(w):
    for city in w.cities.values():
        group = [a for a in w.alive_armies() if a.fighting == (city.x, city.y)]
        if city.hq and group and city.garrison < city.max_garrison * 0.9:
            return (city.x, city.y), None


def burning(w):
    unit = next((a for a in w.alive_armies() if w._on(a, "burn")), None)
    return unit and w.clock > 105 and ((unit.x, unit.y), None)


def cutscene(w):
    return w.hold > 0 and w.hold < 3.4 and ((w.capital(w.faction).x, w.capital(w.faction).y), None)


battle("chibi", {"09_march": marching, "10_clash": clash, "11_siege": siege, "16_stratagem": burning,
                 "17_cutscene": cutscene})
scene("result", {"war": "hanzhong", "won": True, "slain": ["하후연", "장료"], "fallen": ["황충"],
                 "reason": "적의 본진을 차지"}, shot="12_victory")
scene("result", {"war": "hanzhong", "won": False, "slain": ["서황"],
                 "fallen": ["황충", "마초"], "reason": "아군의 장수가 모두 쓰러짐"}, shot="13_defeat")
folder.cleanup()



