"""창을 띄우지 않고 실제 게임 장면을 screenshots/ 에 저장한다.

플레이어 장군을 AI에게 맡겨 전투를 진행시키고, 게임과 같은 코드로 화면을 그린다.
"""

import json
import os
import sys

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


title = Client(screen, "127.0.0.1", C.PORT, "이순풍", os.path.join("saves", "capture_tutorial.json"))
title.draw_title()
save("01_title")
renderer = Renderer(screen)

def play(seed, shots):
    """shots: (파일 이름, 조건(world, me, t), 도움말 표시) 목록. 조건이 처음 참일 때 저장."""
    world = World(seed=seed)
    me = world.add_general("이순풍", C.SHU)
    me.bot = True
    view = GameView()
    pending = list(shots)
    t = 0.0
    while pending and t < 1500:
        world.step()
        t += 1 / C.TICK_RATE
        state = json.loads(json.dumps(world.snapshot(me.id, world.pop_events())))
        view.apply(state)
        view.update(1 / C.TICK_RATE)
        for shot in list(pending):
            name, ready, show_help = shot
            if ready(world, me, t, state):
                renderer.draw(view, None, show_help)
                save(name)
                pending.remove(shot)
    for shot in pending:
        print("조건에 닿지 못한 장면:", shot[0])


def enemies_near(world, me, radius):
    return sum(1 for u in world.near(me.x, me.y, radius) if u.faction != me.faction)


def tutorial_shot(name, index, seconds):
    """튜토리얼의 index 번째 단계 화면."""
    world = World(seed=3)
    me = world.add_general("이순풍", C.SHU)
    view = GameView()
    tutorial = Tutorial(C.SHU)
    tutorial.index = index
    for _ in range(int(seconds * C.TICK_RATE)):
        world.step()
        state = json.loads(json.dumps(world.snapshot(me.id, world.pop_events())))
        view.apply(state)
        view.update(1 / C.TICK_RATE)
    tutorial.update(state, (me.x, me.y), False, 0.05)
    renderer.draw(view, None, False, tutorial)
    save(name)


tutorial_shot("02_tutorial_start", 0, 1.0)
tutorial_shot("03_tutorial_march", 6, 2.0)

play(3, [
    ("04_battle", lambda w, m, t, s: m.alive and enemies_near(w, m, 330) >= 9
                                     and sum(e[0] in ("arrow", "die") for e in s["ev"]) >= 3, False),
    ("05_capture", lambda w, m, t, s: any(e[0] == "capture" and e[3] == m.faction for e in s["ev"]), False),
    ("06_skill", lambda w, m, t, s: m.alive and m.skill_cd["q"] > C.SKILLS["q"]["cd"] - 0.2 and t > 30, False),
    ("07_march", lambda w, m, t, s: t > 8, True),
])

# 촉이 이기는 전투를 찾아 승리 장면을 남긴다
for seed in range(40):
    probe = World(seed=seed)
    hero = probe.add_general("이순풍", C.SHU)
    hero.bot = True
    while probe.winner is None and probe.clock < C.MATCH_SECONDS:
        probe.step()
        probe.snapshot(hero.id, probe.pop_events())
    if probe.winner == C.SHU:
        play(seed, [("08_victory", lambda w, m, t, s: w.winner == C.SHU, False)])
        break