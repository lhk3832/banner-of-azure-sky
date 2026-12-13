"""창 없이 AI 끼리 싸워 전쟁마다 공격하는 쪽의 승률을 잰다.

공격하는 쪽(플레이어 자리)은 보정이 없는 장수로, 상대는 난이도 보정을 받는다.
사람이 직접 지휘하면 이보다 잘 싸울 수 있다.
"""

import sys

from warlord import config as C
from warlord.world import World

GAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 10

for war_id, war in C.WARS.items():
    row = []
    for faction in war["sides"]:
        if faction == war.get("foe"):
            continue
        wins, seconds, fallen, slain = 0, 0.0, 0, 0
        for seed in range(GAMES):
            world = World(war_id, faction, seed=seed)
            while world.winner is None:
                world.step()
                world.pop_events()
            wins += world.winner == faction
            seconds += world.clock
            fallen += sum(not a.alive for a in world.armies.values() if a.faction == faction)
            slain += sum(not a.alive for a in world.armies.values() if a.faction != faction)
        row.append(f"{C.LORD_NAMES[faction]} {wins}/{GAMES} ({seconds / GAMES:.0f}초, "
                   f"아군 {fallen / GAMES:.1f} 적 {slain / GAMES:.1f} 전사)")
    print(f"{war['name']} {'★' * war['level']}: " + " · ".join(row))
