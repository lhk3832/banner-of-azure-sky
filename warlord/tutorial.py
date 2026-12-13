"""책사가 곁에서 알려 주는 튜토리얼. 실제로 해 보면 다음 단계로 넘어간다.

화면이나 네트워크를 모르는 순수 로직이라 테스트하기 쉽다.
"""

import json
import math
import os

from . import config as C

# (단계 id, 책사의 말, 조작 안내, 강조할 화면 영역)
STEPS = [
    ("move", "장군, 처음 뵙겠습니다. 먼저 말을 몰아 몸을 풀어 보시지요.", "W A S D 또는 방향키로 이동", None),
    ("attack", "좋은 기마술입니다! 이제 무기를 휘둘러 기세를 보여 주십시오.", "스페이스 키를 누른 채 있기", None),
    ("skill", "적에게 둘러싸였을 때는 선풍참이 제일입니다.", "Q 키로 선풍참", "skills"),
    ("recruit", "병사는 많을수록 좋지요. 아군 성 안에서는 모병할 수 있습니다.", "Z 창병 · X 궁병 · C 기병 모병", "army"),
    ("formation", "진형은 싸움의 절반입니다. 진형을 바꿔 보십시오.", "F 키로 진형 바꾸기", "orders"),
    ("order", "이제 군령입니다. 돌격을 명했다가 다시 불러들여 보십시오.", "2 돌격 → 1 따르라", "orders"),
    ("march", "출진합시다! 화살표를 따라 {target} 쪽으로 가시지요.", "거점의 원 안까지 이동", "minimap"),
    ("capture", "{target} 거점을 빼앗읍시다. 돌격을 명하고 원 안에 머무르십시오.", "원 안에 적보다 많은 병력 유지", "score"),
    ("finish", "훌륭합니다! 거점을 모아 천하 점수를 쌓거나 적의 도성을 함락하면 승리입니다.",
     "E 고무(회복·강화) · R 질주도 잊지 마십시오", None),
]
MOVE_GOAL = 220
ATTACK_GOAL = 0.4
PRAISE_SECONDS = 1.2
FINISH_SECONDS = 9.0


class Tutorial:
    def __init__(self, faction, save_path=None):
        self.faction = faction
        self.save_path = save_path
        self.index = 0
        self.active = True
        self.praise = 0.0
        self.target = None          # 진군 목표 (POINTS 의 한 항목)
        self._reset_progress()

    def _reset_progress(self):
        self.moved = 0.0
        self.held_attack = 0.0
        self.pressed = []
        self.last_pos = None
        self.age = 0.0

    @property
    def step(self):
        return STEPS[self.index]

    @property
    def message(self):
        name = self.target[1] if self.target else "거점"
        return self.step[1].format(target=name)

    def note(self, action):
        """플레이어가 누른 동작: skill_q, recruit, formation, order_charge, order_follow"""
        if self.active and self.praise <= 0:
            self.pressed.append(action)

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

    def _pick_target(self, pos, points):
        """아직 우리 것이 아닌 가장 가까운 중간 거점."""
        options = [spec for spec, state in zip(C.POINTS, points)
                   if not spec[6] and state["owner"] != self.faction]
        if not options:
            options = [spec for spec in C.POINTS if not spec[6]]
        return min(options, key=lambda s: math.hypot(s[2] - pos[0], s[3] - pos[1]))

    def _passed(self, state, pos, attacking, dt):
        key = self.step[0]
        if key == "move":
            if self.last_pos:
                self.moved += math.dist(self.last_pos, pos)
            self.last_pos = pos
            return self.moved >= MOVE_GOAL
        if key == "attack":
            self.held_attack += dt if attacking else 0.0
            return self.held_attack >= ATTACK_GOAL
        if key == "skill":
            return "skill_q" in self.pressed
        if key == "recruit":
            return "recruit" in self.pressed
        if key == "formation":
            return "formation" in self.pressed
        if key == "order":
            return ("order_charge" in self.pressed
                    and "order_follow" in self.pressed[self.pressed.index("order_charge"):])
        if key == "march":
            return math.hypot(pos[0] - self.target[2], pos[1] - self.target[3]) < self.target[4]
        if key == "capture":
            owner = next(p["owner"] for spec, p in zip(C.POINTS, state["p"]) if spec[0] == self.target[0])
            return owner == self.faction
        return self.age >= FINISH_SECONDS

    def update(self, state, pos, attacking, dt):
        if not self.active or "me" not in state:
            return
        if self.praise > 0:
            self.praise -= dt
            if self.praise <= 0:
                self.index += 1
                self._reset_progress()
            return
        if state["me"]["dead"] > 0:
            self.last_pos = None
            return
        self.age += dt
        if self.step[0] in ("march", "capture") and self.target is None:
            self.target = self._pick_target(pos, state["p"])
        if self._passed(state, pos, attacking, dt):
            if self.index == len(STEPS) - 1:
                self._finish()
            else:
                self.praise = PRAISE_SECONDS
