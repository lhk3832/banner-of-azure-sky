"""책사가 곁에서 알려 주는 튜토리얼. 실제로 해 보면 다음 단계로 넘어간다.

화면이나 네트워크를 모르는 순수 로직이라 테스트하기 쉽다.
"""

# (단계 id, 책사의 말, 조작 안내)
STEPS = [
    ("select", "주공, 먼저 장수 한 사람을 부르십시오.", "오른쪽 장수 목록 클릭 (1~8)"),
    ("move", "좋습니다. 빈 땅을 눌러 진군시키십시오.", "지도의 빈 땅 클릭"),
    ("camera", "전장을 두루 살피셔야 합니다.", "WASD · 방향키 · 우클릭 끌기"),
    ("attack", "성을 차지하면 병력을 채울 곳이 늡니다. {target}을 치십시오.", "장수 선택 후 {target} 클릭"),
    ("capture", "내구가 다하면 우리 성입니다. 함께 치면 빠릅니다.", "{target} 차지하기"),
    ("recall", "병력이 줄면 성으로 불러 채우십시오.", "R 키 또는 귀환 단추"),
    ("finish", "적의 본진을 차지하면 이깁니다. 적장은 강하니 뭉치십시오.", "무운을 빕니다"),
]
PRAISE_SECONDS = 1.2
FINISH_SECONDS = 10.0
TARGET = "fa"               # 아군 본진에서 가까운 성


class Tutorial:
    def __init__(self, faction, target_name, on_done=None):
        self.faction = faction
        self.target_name = target_name
        self.on_done = on_done
        self.index = 0
        self.active = True
        self.praise = 0.0
        self.pressed = set()
        self.age = 0.0

    @property
    def step(self):
        return STEPS[self.index]

    @property
    def message(self):
        return self.step[1].format(target=self.target_name)

    @property
    def hint(self):
        return self.step[2].format(target=self.target_name)

    def note(self, action):
        """플레이어가 한 동작: select, move, camera, attack, recall"""
        if self.active and self.praise <= 0:
            self.pressed.add(action)

    def skip(self):
        self._finish()

    def _finish(self):
        self.active = False
        if self.on_done:
            self.on_done()

    def _passed(self, state):
        key = self.step[0]
        if key == "capture":
            return next(c["owner"] for c in state["c"] if c["id"] == TARGET) == self.faction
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
