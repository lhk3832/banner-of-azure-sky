"""AI 군주끼리 싸움을 붙여 세 나라의 균형을 확인한다."""

from warlord import config as C
from warlord.world import World

wins = {f: 0 for f in C.FACTIONS}
falls = 0
for seed in range(24):
    world = World(seed=seed)
    while world.winner is None:
        world.step()
        world.pop_events()
    wins[world.winner] += 1
    falls += len(world.fallen)
    dead = sum(not a.alive for a in world.armies.values())
    print(f"seed={seed} winner={C.FACTION_NAMES[world.winner]} sec={world.clock:.0f} "
          f"fallen={len(world.fallen)} dead_generals={dead}")
print({C.FACTION_NAMES[f]: n for f, n in wins.items()}, "본거지 함락:", falls)
