"""책사가 곁에서 알려 주는 튜토리얼. 실제로 해 보면 다음 단계로 넘어간다.

화면이나 네트워크를 모르는 순수 로직이라 테스트하기 쉽다.
"""

import json
import math
import os

from . import config as C
from . import hexmap

# (단계 id, 책사의 말, 조작 안내, 강조할 화면 영역)
STEPS = [
    ("select", "주공, 장수들이 명을 기다립니다. 먼저 한 사람을 부르십시오.",
     "오른쪽 장수 목록을 클릭 (1~5 키)", "roster"),
    ("move", "좋습니다. 빈 땅을 눌러 진군시켜 보십시오.", "지도의 빈 땅을 클릭", None),
    ("camera", "전장을 두루 살피셔야 합니다.", "WASD·방향키 이동 · 휠 확대 · 우클릭 끌기", "minimap"),
    ("attack", "성이 있어야 군량이 늡니다. 장수를 골라 {target} 성을 치십시오.",
     "장수 선택 후 {target} 성 클릭", None),
    ("capture", "{target}의 내구가 0 이 되면 우리 땅입니다. 여럿이 함께 치면 빠릅니다.",
     "{target} 차지하기", None),
    ("recall", "병력이 줄면 아군 성으로 불러 채우십시오. 장수는 한 번 쓰러지면 돌아오지 못합니다.",
     "R 키 또는 귀환 버튼", "buttons"),
    ("finish", "적의 본거지를 모두 차지하면 천하는 주공의 것입니다. 적장은 매우 강하니 뭉쳐서 치십시오.",
     "무운을 빕니다", None),
]
PRAISE_SECONDS = 1.2
FINISH_SECONDS = 10.0


class Tutorial:
    def __init__(self, faction, save_path=None):
        self.faction = faction
        self.save_path = save_path
        self.index = 0
        self.active = True
        self.praise = 0.0
        self.pressed = set()
        self.age = 0.0
        self.target = self._pick_target()

    def _pick_target(self):
        """본거지에서 가장 가까운 중립 성."""
        home = next(c for c in C.CITIES if c[5] and c[4] == self.faction)
        hx, hy = hexmap.center(home[2], home[3])
        towns = [c for c in C.CITIES if not c[5]]
        return min(towns, key=lambda c: math.dist((hx, hy), hexmap.center(c[2], c[3])))

    @property
    def step(self):
        return STEPS[self.index]

    @property
    def message(self):
        return self.step[1].format(target=self.target[1])

    @property
    def hint(self):
        return self.step[2].format(target=self.target[1])

    def note(self, action):
        """플레이어가 한 동작: select, move, camera, attack, recall"""
        if self.active and self.praise <= 0:
            self.pressed.add(action)

    def skip(self):
        self._finish()

    def _finish(self):
        self.active = False
        if self.save_path:
            os.makedirs(os.path.dirname(self.save_path) or ".", exist_ok=True)
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump({"tutorial_done": True}, f)

    @staticmethod
    def is_done(save_path):
        return os.path.exists(save_path)

    def _passed(self, state):
        key = self.step[0]
        if key == "capture":
            owner = next(c["owner"] for c in state["c"] if c["id"] == self.target[0])
            return owner == self.faction
        if key == "finish":
            return self.age >= FINISH_SECONDS
        return key in self.pressed

    def update(self, state, dt):
        if not self.active:
            return
        if self.praise > 0:
            self.praise -= dt
            if self.praise <= 0:
                self.index += 1
                self.age = 0.0
                self.pressed = set()
            return
        self.age += dt
        if self._passed(state):
            if self.index == len(STEPS) - 1:
                self._finish()
            else:
                self.praise = PRAISE_SECONDS
