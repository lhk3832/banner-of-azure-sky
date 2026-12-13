"""AI 전투를 여러 번 (CPU 코어를 나눠) 돌려 승리 방식과 진영 균형을 본다."""

from concurrent.futures import ProcessPoolExecutor

from warlord import config as C
from warlord.world import World


def battle(seed):
    w = World(seed=seed)
    reason, ticks = None, 0
    while w.winner is None and ticks < C.TICK_RATE * 60 * 30:
        w.step()
        ticks += 1
        for e in w.pop_events():
            if e[0] == "victory":
                reason = e[2]
    return seed, w.winner, ticks // C.TICK_RATE, reason


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(battle, range(24)))
    for seed, winner, sec, reason in results:
        print(f"seed={seed} winner={winner} sec={sec} {reason}")
    print("청룡 승:", sum(r[1] == C.BLUE for r in results), "적호 승:", sum(r[1] == C.RED for r in results),
          "본성 함락:", sum(r[3] == "적의 본성 함락" for r in results))
