"""원정 기록: 고른 군주, 이긴 전쟁, 쓰러뜨린 적장. 화면을 모른다."""

import json
import os

from . import config as C


class Campaign:
    def __init__(self, path=None):
        self.path = path
        self.faction = None             # 고른 군주 (아직 없으면 None)
        self.tutorial_done = False
        self.records = {f: {"cleared": [], "slain": []} for f in C.FACTIONS}
        if path and os.path.exists(path):
            self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.faction = data["faction"] if data.get("faction") in C.FACTIONS else None
            self.tutorial_done = bool(data.get("tutorial_done"))
            for faction in C.FACTIONS:
                record = data.get("records", {}).get(str(faction), {})
                self.records[faction] = {
                    "cleared": [w for w in record.get("cleared", []) if w in C.WARS],
                    "slain": [str(n) for n in record.get("slain", [])][:80]}
        except (OSError, ValueError, AttributeError, TypeError, KeyError):
            pass                        # 기록이 깨졌으면 처음부터

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"faction": self.faction, "tutorial_done": self.tutorial_done,
                       "records": {str(k): v for k, v in self.records.items()}}, f, ensure_ascii=False)

    @property
    def record(self):
        return self.records[self.faction]

    def unlocked(self):
        """지금 나갈 수 있는 전쟁. 이야기의 시대 순서대로, 앞 전쟁을 이겨야 다음이 열린다."""
        cleared, opened, ready = self.record["cleared"], [], True
        for war_id in C.wars_for(self.faction):
            if ready or war_id in cleared:
                opened.append(war_id)
            ready = ready and war_id in cleared
        return opened

    def next_war(self):
        """아직 이기지 못한 가장 이른 전쟁. 모두 이겼으면 None."""
        return next((w for w in C.wars_for(self.faction) if w not in self.record["cleared"]), None)

    def cleared_wars(self):
        """이겨 본 전쟁. 회상에서 다시 싸울 수 있다."""
        return [w for w in C.wars_for(self.faction) if w in self.record["cleared"]]

    def story_done(self):
        """본편(적벽까지)을 마쳤는가. 마치면 외전이 지도에 나타난다."""
        return all(C.WARS[w].get("extra") or w in self.record["cleared"] for w in C.wars_for(self.faction))

    def finish(self, war_id, won, slain):
        """한 판의 결과를 남긴다. 쓰러진 적장은 져도 돌아오지 않는다."""
        record = self.record
        for name in slain:
            if name not in record["slain"] and name not in C.DEPUTY_NAMES:
                record["slain"].append(name)
        if won and war_id not in record["cleared"]:
            record["cleared"].append(war_id)
        self.save()

    @classmethod
    def peek(cls, path):
        """저장칸 하나를 읽어 본다. 진행이 있으면 Campaign, 비었으면 None."""
        if not path or not os.path.exists(path):
            return None
        found = cls(path)
        return found if found.faction is not None else None

    def delete(self):
        """저장 파일을 지우고 기억도 비운다."""
        if self.path and os.path.exists(self.path):
            os.remove(self.path)
        self.restart(save=False)

    def restart(self, save=True):
        """이 저장칸을 처음부터: 군주도, 모든 군주의 기록도, 튜토리얼도 처음으로."""
        self.faction = None
        self.tutorial_done = False
        self.records = {f: {"cleared": [], "slain": []} for f in C.FACTIONS}
        if save:
            self.save()

    def reset(self):
        """이 군주의 원정을 처음부터."""
        self.records[self.faction] = {"cleared": [], "slain": []}
        self.save()

    def unified(self):
        return set(C.wars_for(self.faction)) <= set(self.record["cleared"])
