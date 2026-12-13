"""창을 띄우지 않고 실제 게임 장면을 screenshots/ 에 저장한다.

촉 군주까지 AI에게 맡겨 전쟁을 진행시키고, 게임과 같은 코드로 화면을 그린다.
"""

import json
import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame  # noqa: E402

from warlord import config as C  # noqa: E402
from warlord.client import Client  # noqa: E402
from warlord.render import H, W, GameView, Renderer  # noqa: E402
from warlord.tutorial import Tutorial  # noqa: E402
from warlord.world import World  # noqa: E402

pygame.init()
screen = pygame.display.set_mode((W, H))
os.makedirs("screenshots", exist_ok=True)


def save(name):
    pygame.image.save(screen, os.path.join("screenshots", name + ".png"))
    print("저장:", name)


title = Client(screen, "127.0.0.1", C.PORT, os.path.join("saves", "capture_tutorial.json"))
title.draw_title()
save("01_title")
renderer = Renderer(screen)


def state_of(world, view):
    state = json.loads(json.dumps(world.snapshot(C.SHU, world.pop_events())))
    view.apply(state)
    view.update(1 / C.TICK_RATE)
    return state


def shot(name, world, view, focus, selected=None, tutorial=None, distance=None):
    renderer.scene.distance = distance or 1500
    renderer.scene.look_at(*focus)
    renderer.draw(view, {"selected": selected}, tutorial)
    save(name)


def general(world, name):
    return next(a for a in world.armies.values() if a.name == name)


def home_view(world):
    home = world.capital(C.SHU)
    return home.x + (C.CENTER[0] - home.x) * 0.08, home.y + 150


# 튜토리얼 첫 화면
world, view = World(seed=3), GameView()
world.humans.add(C.SHU)
for _ in range(20):
    world.step()
    state = state_of(world, view)
shot("02_tutorial", world, view, home_view(world), tutorial=Tutorial(C.SHU), distance=1750)

# 장수들을 내보내는 화면
target = world.cities["hanzhong"]
for name in ("관우", "장비", "조운"):
    world.order_city(C.SHU, general(world, name).id, target.id)
world.order_city(C.SHU, general(world, "마초").id, "changsha")
for _ in range(10 * C.TICK_RATE):
    world.step()
    state = state_of(world, view)
mid = general(world, "관우")
shot("03_march", world, view, (mid.x + 120, mid.y), selected=mid.id)

# 이후는 AI 끼리의 전쟁에서 장면을 고른다
world, view = World(seed=3), GameView()
wanted = {"04_siege", "05_battle", "06_capital"}
while wanted and world.winner is None:
    world.step()
    state = state_of(world, view)
    fighting = [a for a in world.alive_armies() if a.fighting]
    if "04_siege" in wanted:
        for city in world.cities.values():
            group = [a for a in fighting if a.fighting == (city.x, city.y)]
            if len(group) >= 2 and city.garrison < city.max_garrison * 0.6:
                mine = next((a.id for a in group if a.faction == C.SHU), None)
                shot("04_siege", world, view, (city.x, city.y), selected=mine, distance=1150)
                wanted.remove("04_siege")
                break
    if "05_battle" in wanted:
        for unit in fighting:
            near = [a for a in fighting if (a.x - unit.x) ** 2 + (a.y - unit.y) ** 2 < 220 ** 2]
            if len(near) >= 4 and len({a.faction for a in near}) >= 2 and not world.home_city(unit):
                shot("05_battle", world, view, (unit.x, unit.y), distance=950)
                wanted.remove("05_battle")
                break
    if "06_capital" in wanted:
        for faction in C.FACTIONS:
            city = world.capital(faction)
            group = [a for a in fighting if a.fighting == (city.x, city.y)]
            if len(group) >= 2 and city.owner == faction and city.garrison < city.max_garrison * 0.7:
                shot("06_capital", world, view, (city.x, city.y), distance=1300)
                wanted.remove("06_capital")
                break
for name in sorted(wanted):
    print("조건에 닿지 못한 장면:", name)

while world.winner is None:
    world.step()
    state = state_of(world, view)
shot("07_victory", world, view, (world.capital(world.winner).x, world.capital(world.winner).y))
