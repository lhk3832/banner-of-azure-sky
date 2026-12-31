"""서버가 판정하는 전쟁 한 판. 네트워크와 그래픽을 전혀 모른다."""

import math
import random

from . import config as C
from . import tilemap


def dist(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)


def josa(word, with_final, without_final):
    """받침에 맞는 조사를 붙인다. 예: josa("낙양", "을", "를")"""
    code = ord(word[-1]) - 0xAC00
    return word + (with_final if 0 <= code < 11172 and code % 28 else without_final)


class City:
    def __init__(self, ident, name, cell, owner, hq):
        self.id, self.name, self.cell, self.owner, self.hq = ident, name, cell, owner, hq
        self.x, self.y = tilemap.center(*cell)
        self.max_garrison = C.HQ_GARRISON if hq else C.FORT_GARRISON
        self.garrison = float(self.max_garrison)
        self.alarm = 0.0


class Army:
    """장수 한 명이 거느리는 부대. 병력이 다하면 장수는 이 싸움에 돌아오지 않는다."""

    def __init__(self, uid, spec, faction, x, y, team=None):
        self.id = uid
        self.name, self.power, self.lead, self.kind = spec
        self.faction = faction                # 어느 나라 장수인가
        self.team = faction if team is None else team      # 어느 군주의 편에서 싸우는가
        self.x, self.y = x, y
        self.max_troops = C.TROOPS_BASE + self.lead * C.TROOPS_PER_LEAD
        self.troops = float(self.max_troops)
        self.alive = True
        self.path = []               # 남은 경로의 (x, y)
        self.order = None            # None, ("move", 칸), ("city", id), ("army", id)
        self.fighting = None         # 지금 싸우는 상대의 (x, y)
        self.face = 1                # 1 오른쪽, -1 왼쪽
        self.st = {}                 # 상태 이름 -> (끝나는 시각, 값): burn slow stun weak rage guard
        self.cd = 15.0               # 필살기를 처음 쓸 수 있는 시각
        self.used = False            # 필살기는 싸움마다 한 번뿐
        self.help = None             # 돕고 있는 같은 편 장수의 id (눈앞의 적을 물리친 뒤에도 곁으로 돌아간다)
        self.auto = False            # 명령 없이 스스로 적에게 달려드는 중
        self.repath = 0.0
        self.chief = False           # 그 편의 총대장 (적의 마지막 장수가 되면 일대일 승부를 청할 수 있다)

    @property
    def cell(self):
        return tilemap.cell_at(self.x, self.y)


def foe_roster(names, gone):
    """적으로 나올 장수들. 이미 쓰러진 적장은 빠지고, 너무 적으면 부장이 메운다."""
    specs = [C.spec(n) for n in names if n not in gone]
    return specs + list(C.DEPUTIES[:max(0, C.MIN_DEFENDERS - len(specs))])


class World:
    def __init__(self, war_id, faction, gone=(), seed=None):
        war = C.WARS[war_id]
        assert faction in war["play"]
        if seed is not None:
            random.seed(seed)
        self.war_id, self.war = war_id, war
        self.level = C.level_of(war_id, faction)
        self.faction = faction                      # 전쟁을 일으킨 쪽
        mine, theirs = C.cast(war_id, faction)
        self.foe = next(iter(theirs))
        self.sides = (faction, self.foe)            # 두 편의 군주. 같은 편 동맹군은 team 이 같다
        self.map = tilemap.load(war_id)
        self.humans = set()                         # 사람이 군주를 맡은 나라
        self.events = []
        self.clock = 0.0
        self.think = 0.0
        self.watch = 0.0
        self.winner = None
        self.members = {}                           # 편(군주) -> 그 편에서 싸우는 나라들
        self.plots_done = set()
        self.hold = 0.0                             # 계략 장면이 나오는 동안 싸움을 멈춘다 (초)
        self.cine_ok = 0.0                          # 이 시각 전에는 재주의 장면을 또 보이지 않는다
        self.skill_t = 0.0
        self.fast = 1                               # 배속 (혼자 하는 싸움이거나 지켜보는 동안)
        self.paused = False                         # 일시 정지 (혼자 하는 싸움에서만)
        self.auto_run = False                       # 한 틱 안에서는 AI 가 같은 편 동맹군도 부린다
        self.duel = None                            # 일대일 승부: {state: offer|on, foe, a(우리 장수), t}
        self.duel_next = C.DUEL_FIRST               # 이 시각이 지나야 적이 승부를 청할 수 있다

        specs = [("hq0", war["hq"][faction], C.HQ_CELLS[0], faction, True),
                 ("hq1", war["hq"][self.foe], C.HQ_CELLS[1], self.foe, True)]
        specs += [(ident, name, cell, self.foe if ident in C.FOE_FORTS else C.FREE, False)
                  for ident, name, cell in zip(C.FORT_IDS, war["forts"], C.FORT_CELLS)]
        self.cities = {s[0]: City(*s) for s in specs}
        self.food = [0.0] * len(C.FACTION_NAMES)
        self.armies = {}
        uid = 1
        lines = [(faction, faction, [C.spec(n) for n in C.lord_names(war_id, faction)])]
        lines += [(f, faction, [C.spec(n) for n in names]) for f, names in mine.items() if f != faction]
        for f, names in theirs.items():
            lines.append((f, self.foe, foe_roster(names, gone) if f == self.foe else [C.spec(n) for n in names]))
        # 이름이 전하지 않는 부장들이 군주 곁을 채워, 적보다 한 명은 많게 한다 (숫자 키 1~8 안에서)
        own = sum(len(g) for _, side_, g in lines if side_ == faction)
        crowd = sum(len(g) for _, side_, g in lines if side_ == self.foe)
        named = len(C.lord_names(war_id, faction))
        extra = min(len(C.DEPUTIES), 8 - named, max(0, crowd + 1 - own))
        if extra > 0:
            lines.insert(len([1 for _, side_, _g in lines if side_ == faction]), (faction, faction, list(C.DEPUTIES[:extra])))
        chiefs = set()
        for owner, side, generals in lines:
            self.members.setdefault(side, set()).add(owner)
            home = self.capital(side)
            for spec in generals:
                slot = sum(1 for a in self.armies.values() if a.team == side)
                x, y = tilemap.center(*self.camp(home, slot))
                self.armies[uid] = Army(uid, spec, owner, x, y, side)
                if owner == side and side not in chiefs:          # 군주의 첫 장수가 그 편의 총대장
                    self.armies[uid].chief = True
                    chiefs.add(side)
                uid += 1
        for side in self.sides:                     # 시작 군량은 그 편의 부대 수에 따라 다르다
            self.food[side] = float(C.FOOD_PER_ARMY * sum(1 for a in self.armies.values() if a.team == side))

    def camp(self, city, index):
        """성문 앞의 index 번째 자리. 성에 있는 부대도 가려지지 않고 그 자리에서 싸운다."""
        row, col = divmod(index, 4)
        below = 76 if city.hq else 60
        x = city.x + (col - 1.5) * 44 + row * 20
        y = city.y + below + row * 26
        return self.map.nearest_passable(*tilemap.cell_at(x, y))

    def capital(self, faction):
        return self.cities["hq0" if faction == self.faction else "hq1"]

    def rival(self, faction):
        return self.foe if faction == self.faction else self.faction

    def announce(self, text, faction=None):
        self.events.append(["msg", text, faction])

    def alive_armies(self, faction=None):
        """faction 은 군주(편)이다. 같은 편의 동맹군도 함께 센다."""
        return [a for a in self.armies.values() if a.alive and (faction is None or a.team == faction)]

    # ------------------------------------------------------------ 군주의 명령
    def _mine(self, faction, army_id):
        """faction 군주가 부릴 수 있는 부대. 사람은 자기 나라 장수만, AI 는 같은 편 모두."""
        army = self.armies.get(army_id)
        if not army or not army.alive or self.winner is not None:
            return None
        if army.faction == faction or (self.auto_run and army.team == faction):
            return army
        return None

    def _set_path(self, army, cell):
        route = self.map.find_path(army.cell, cell)
        if route is None:
            return False
        army.path = [tilemap.center(*c) for c in route] or [tilemap.center(*cell)]
        army.auto = False
        return True

    def _own_order(self, army):
        if not self.auto_run:                      # 군주가 직접 내린 명령은 '돕기'를 끝낸다
            army.help = None

    def order_help(self, faction, army_id, ally_id):
        """같은 편 장수 곁으로 가서 그를 위협하는 적을 물리친다."""
        army = self._mine(faction, army_id)
        ally = self.armies.get(ally_id)
        if not army or not ally or not ally.alive or ally.team != army.team or ally.id == army.id:
            return False
        if not self._set_path(army, ally.cell):
            return False
        army.order, army.help, army.repath = ("help", ally.id), ally.id, 1.0
        return True

    def order_move(self, faction, army_id, x, y):
        army = self._mine(faction, army_id)
        if army:
            self._own_order(army)
        if not army or not (math.isfinite(x) and math.isfinite(y)):
            return False
        cell = self.map.nearest_passable(*tilemap.cell_at(x, y))
        if not self._set_path(army, cell):
            return False
        army.order = ("move", cell)
        return True

    def order_city(self, faction, army_id, city_id):
        """아군 성이면 들어가고, 남의 성이면 공격한다."""
        army = self._mine(faction, army_id)
        city = self.cities.get(city_id)
        if not army or not city:
            return False
        self._own_order(army)
        cell = city.cell
        if city.owner == faction:                  # 아군 성이면 성문 앞 자기 자리로
            cell = self.camp(city, [a.id for a in self.armies.values() if a.team == faction].index(army.id))
        if not self._set_path(army, cell):
            return False
        army.order = ("city", city.id)
        return True

    def order_army(self, faction, army_id, target_id):
        army = self._mine(faction, army_id)
        target = self.armies.get(target_id)
        if not army or not target or not target.alive or target.team == faction:
            return False
        self._own_order(army)
        if not self._set_path(army, target.cell):
            return False
        army.order = ("army", target.id)
        army.repath = 1.0
        return True

    def recall(self, faction, army_id):
        army = self._mine(faction, army_id)
        if not army:
            return False
        city = self.nearest_city(army, faction)
        return bool(city) and self.order_city(faction, army_id, city.id)

    def stop(self, faction, army_id):
        army = self._mine(faction, army_id)
        if not army:
            return False
        army.path, army.order, army.auto, army.help = [], None, False, None
        return True

    def nearest_city(self, army, faction):
        owned = [c for c in self.cities.values() if c.owner == faction]
        return min(owned, key=lambda c: dist(army.x, army.y, c.x, c.y), default=None)

    def home_city(self, army):
        """부대가 들어가 있는 아군 성."""
        for city in self.cities.values():
            if city.owner == army.team and dist(army.x, army.y, city.x, city.y) < (C.HQ_HOME_RANGE if city.hq else C.HOME_RANGE):
                return city
        return None

    # ---------------------------------------------------------------- 도술과 계략
    def _on(self, army, name):
        entry = army.st.get(name)
        return bool(entry) and entry[0] > self.clock

    def _val(self, army, name, default=1.0):
        entry = army.st.get(name)
        return entry[1] if entry and entry[0] > self.clock else default

    def _status(self, army, name, secs, value=1.0):
        army.st[name] = (self.clock + secs, value)

    def _marks(self, army):
        """부대 머리 위에 띄울 상태 글자."""
        words = []
        for name, word, good in (("burn", "화염", False), ("slow", "둔화", False), ("stun", "기절", False),
                                 ("weak", "약화", False), ("rage", "분노", True), ("guard", "방어", True)):
            if self._on(army, name) and ((self._val(army, name) > 1) if name == "rage" else True) \
                    and (name != "weak" or self._val(army, name) < 1):
                words.append(word)
        return words

    def _team_of(self, faction):
        return next((side for side, members in self.members.items() if faction in members), None)

    def _foes(self, team):
        return [a for a in self.alive_armies() if a.team != team]

    def _cluster(self, team, radius, near=None):
        """적 편에서 가장 빽빽이 모인 곳 (x, y, 부대들). near=(x, y, 거리) 면 그 둘레의 적만 본다."""
        foes = self._foes(team)
        if near:
            foes = [a for a in foes if dist(a.x, a.y, near[0], near[1]) <= near[2]]
        best = None
        for a in foes:
            group = [b for b in foes if dist(a.x, a.y, b.x, b.y) <= radius]
            if best is None or len(group) > len(best[2]):
                best = (a.x, a.y, group)
        return best

    def _cast(self, kind, x, y, radius, secs, title, text, who, faction, force=False, quiet=False, story=None):
        """장면과 함께 알린다. 장면(화면이 흐려지고 컷인이 나오는 동안)에는 싸움이 멈춘다."""
        cine = not quiet and (force or self.clock >= self.cine_ok)
        story = list(story or [text])
        if cine:
            self.hold = max(self.hold, C.CINE_TOTAL)                     # 흐려짐 + 그림 네 컷 + 돌아옴
            self.cine_ok = self.clock + self.hold + 15.0
        self.events.append(["fx", kind, round(x), round(y), round(radius), secs, title, text, who or "", faction, cine,
                            story])
        said = f"{who}의 {title}" if who and who not in title else title
        self.announce(f"{said}! {text}", faction)

    def _burst(self, kind, team, x, y, radius, secs, power, title, text, faction, who=None, force=False, quiet=False,
               story=None):
        for a in self._foes(team):
            if dist(a.x, a.y, x, y) > radius:
                continue
            if kind == "fire":
                self._status(a, "burn", secs, power)
            elif kind == "flood":
                self._status(a, "burn", secs, power)
                self._status(a, "slow", secs + 4, 0.55)
            elif kind == "fog":
                self._status(a, "slow", secs, 0.5)
                self._status(a, "weak", secs, power)
            elif kind == "roar":
                self._status(a, "stun", secs)
        self._cast(kind, x, y, radius, secs, title, text, who, faction, force, quiet, story)

    @staticmethod
    def _ult(skill):
        """필살기는 한 번뿐이라 보통의 재주보다 훨씬 강하다."""
        s, b = dict(skill), C.ULT_BOOST
        s["secs"] = skill["secs"] * b
        s["radius"] = skill.get("radius", 0) * 1.25
        kind, p = skill["kind"], skill.get("power", 0)
        if kind == "rage":
            s["power"] = 1 + (p - 1) * b
        elif kind in ("guard", "fog"):
            s["power"] = max(0.15, 1 - (1 - p) * b)
        elif kind in ("fire", "heal"):
            s["power"] = p * b
        return s

    def _skills(self):
        """장수의 필살기. 싸움마다 한 번, 조건이 맞으면 저절로 펼쳐진다."""
        for army in self.alive_armies():
            skill = C.SKILLS.get(army.name)
            if not skill or army.used or army.cd > self.clock or self._on(army, "stun"):
                continue
            skill = self._ult(skill)
            kind, team = skill["kind"], army.team
            if kind in ("fog", "roar"):
                near = [a for a in self._foes(team) if dist(a.x, a.y, army.x, army.y) <= skill["radius"]]
                if len(near) < skill.get("min", 2):
                    continue
                self._burst(kind, team, army.x, army.y, skill["radius"], skill["secs"], skill.get("power", 0),
                            skill["title"], skill["text"], army.faction, army.name, True,
                            story=C.SKILL_STORIES.get(army.name))
            elif kind == "fire":
                hit = self._cluster(team, skill["radius"], near=(army.x, army.y, skill.get("reach", 240)))
                if not hit or len(hit[2]) < skill.get("min", 2):
                    continue
                self._burst(kind, team, hit[0], hit[1], skill["radius"], skill["secs"], skill.get("power", 0),
                            skill["title"], skill["text"], army.faction, army.name, True,
                            story=C.SKILL_STORIES.get(army.name))
            elif kind == "rage":
                if army.fighting is None:
                    continue
                self._status(army, "rage", skill["secs"], skill["power"])
                self._cast("rage", army.x, army.y, 46, skill["secs"], skill["title"], skill["text"], army.name, army.faction,
                           True, story=C.SKILL_STORIES.get(army.name))
            elif kind == "guard":
                if army.fighting is None or army.troops > army.max_troops * 0.6:
                    continue
                self._status(army, "guard", skill["secs"], skill["power"])
                self._cast("guard", army.x, army.y, 46, skill["secs"], skill["title"], skill["text"], army.name, army.faction,
                           True, story=C.SKILL_STORIES.get(army.name))
            elif kind == "heal":
                hurt = [a for a in self.alive_armies(team) if dist(a.x, a.y, army.x, army.y) <= skill["radius"]
                        and a.troops < a.max_troops * 0.75]
                if len(hurt) < skill.get("min", 2):
                    continue
                for a in hurt:
                    a.troops = min(a.max_troops, a.troops + skill["power"])
                self._cast("heal", army.x, army.y, skill["radius"], 3.0, skill["title"], skill["text"], army.name, army.faction,
                           True, story=C.SKILL_STORIES.get(army.name))
            army.used = True

    def _plots(self):
        """전쟁마다 정해진 계략 (삼국지의 그 장면)."""
        for index, plot in enumerate(self.war.get("plots", ())):
            if index in self.plots_done or self.clock < plot["at"]:
                continue
            self.plots_done.add(index)
            side = self._team_of(plot["by"])
            if side is not None:
                self._plot(plot, side)

    def _plot(self, plot, side):
        kind, color = plot["kind"], plot["by"]
        scale = 0.75 if side == self.foe and side not in self.humans else 1.0     # 적이 쓰는 계략은 조금 약하다
        if kind in ("fire", "flood", "stun"):
            hit = self._cluster(side, plot["radius"])
            if hit:
                self._burst("roar" if kind == "stun" else kind, side, hit[0], hit[1], plot["radius"],
                            plot["secs"], plot.get("power", 0) * scale, plot["title"], plot["text"], plot.get("face", color),
                            plot.get("who"), True, plot.get("quiet", False), plot.get("story"))
            return
        if kind == "inspire":
            for a in self.alive_armies(side):
                self._status(a, "rage", plot["secs"], plot["power"])
        elif kind in ("weaken", "slow"):
            value = 1 - (1 - plot["power"]) * scale
            for a in self._foes(side):
                self._status(a, "weak" if kind == "weaken" else "slow", plot["secs"], value)
        elif kind == "supply":
            rival = self.rival(side)
            self.food[rival] = max(0.0, self.food[rival] - plot["power"])
        elif kind == "reinforce":
            home = self.capital(side)
            for spec in plot["troops"]:
                slot = sum(1 for a in self.armies.values() if a.team == side)
                x, y = tilemap.center(*self.camp(home, slot))
                uid = max(self.armies) + 1
                self.armies[uid] = Army(uid, spec, color, x, y, side)
        self._cast(kind, 0, 0, 0, plot.get("secs", 3), plot["title"], plot["text"], plot.get("who"),
                   plot.get("face", color), True, kind == "reinforce" or plot.get("quiet", False), plot.get("story"))

    # ---------------------------------------------------------------- 전투
    @staticmethod
    def power_mult(army):
        """무력이 높을수록 훨씬 세게 친다. 적이든 아군이든 같은 식이다."""
        return (army.power / 90.0) ** C.POWER_CURVE

    def _attack_power(self, army):
        value = (C.ATTACK_BASE + army.troops * C.ATTACK_PER_TROOP) * self.power_mult(army)
        return value * self._val(army, "weak") * self._val(army, "rage")

    def _hurt(self, victim, amount, attacker=None):
        if not victim.alive:
            return
        amount *= self._val(victim, "guard")
        if self.home_city(victim):
            amount *= C.WALL_DEF
        victim.troops -= amount
        if victim.troops > 0:
            return
        victim.troops, victim.alive = 0.0, False
        victim.path, victim.order = [], None
        self.events.append(["die", round(victim.x), round(victim.y), victim.faction, victim.name])
        if attacker:
            self.announce(f"{josa(attacker.name, '이', '가')} 적장 {josa(victim.name, '을', '를')} 베었다!",
                          attacker.faction)
        else:
            self.announce(f"{C.FACTION_NAMES[victim.faction]}의 {josa(victim.name, '이', '가')} 전사했다!", victim.faction)

    def _fight(self, army, dt):
        """사거리 안의 적 부대, 없으면 성을 친다. 싸우고 있으면 True."""
        army.fighting = None
        if self._on(army, "stun"):
            return False
        foes = [a for a in self.alive_armies() if a.team != army.team
                and dist(army.x, army.y, a.x, a.y) <= C.ENGAGE_RANGE]
        if foes:
            wanted = army.order[1] if army.order and army.order[0] == "army" else None
            foe = next((a for a in foes if a.id == wanted), None) or min(
                foes, key=lambda a: dist(army.x, army.y, a.x, a.y))
            bonus = C.COUNTER_BONUS if C.COUNTER[army.kind] == foe.kind else 1.0
            army.fighting = (foe.x, foe.y)
            army.face = 1 if foe.x >= army.x else -1
            self._hurt(foe, self._attack_power(army) * bonus * dt, army)
            return True
        for city in self.cities.values():
            if city.owner == army.team or dist(army.x, army.y, city.x, city.y) > C.CITY_RANGE:
                continue
            if city.owner == C.FREE:               # 주인 없는 성은 먼저 닿은 쪽이 싸움 없이 차지한다
                self._capture(city, army.team)
                continue
            army.fighting = (city.x, city.y)
            army.face = 1 if city.x >= army.x else -1
            city.garrison -= self._attack_power(army) * 0.62 * dt
            if city.alarm <= 0 and city.owner in self.sides:
                self.announce(f"{josa(city.name, '이', '가')} 공격받고 있다!", city.owner)
            city.alarm = 12.0
            if city.garrison <= 0:
                self._capture(city, army.team)
            return True
        return False

    def _can_refill(self, team):
        """군량이 남아 있어야 성에서 병력을 채울 수 있다. 바닥나면 물러나 봐야 소용없으니 끝까지 싸운다."""
        return self.food[team] > 200

    def label(self, team):
        """동맹군이 함께 싸우는 편은 이름 대신 '아군'(상대편은 '적군')이라 부른다."""
        if len(self.members.get(team, ())) > 1:
            return "아군" if team == self.faction else "적군"
        return C.FACTION_NAMES[team]

    def _capture(self, city, faction):
        lost_hq = city.hq and city.owner != faction
        city.owner = faction
        city.garrison = float(C.CAPTURED_GARRISON)
        self.events.append(["capture", round(city.x), round(city.y), faction, city.name, self.label(faction)])
        self.announce(f"{josa(self.label(faction), '이', '가')} {josa(city.name, '을', '를')} 차지했다!", faction)
        for army in self.alive_armies(faction):
            if army.order == ("city", city.id):
                self.order_city(faction, army.id, city.id)        # 빼앗은 성의 문 앞으로
        if lost_hq:
            self._win(faction, "적의 본진을 차지")

    def _win(self, faction, reason):
        if self.winner is None:
            self.winner = faction
            self.fast = 1
            self.paused = False
            self.events.append(["victory", faction, reason])
            self.announce(f"{self.label(faction)}의 승리! ({reason})", faction)

    # ---------------------------------------------------------------- 이동
    def _march(self, army, dt):
        if self._on(army, "stun"):
            return
        if army.order and army.order[0] == "help":
            ally = self.armies.get(army.order[1])
            if not ally or not ally.alive:
                army.order, army.path, army.help = None, [], None
                return
            if dist(army.x, army.y, ally.x, ally.y) <= 48:
                army.path = []                     # 곁에 닿았다. 서서 지킨다
            else:
                army.repath -= dt
                if army.repath <= 0 or not army.path:
                    army.repath = 1.0
                    self._set_path(army, ally.cell)
        if army.order and army.order[0] == "army":
            target = self.armies.get(army.order[1])
            if not target or not target.alive:
                army.order, army.path = None, []
                return
            army.repath -= dt
            if army.repath <= 0:
                army.repath = 1.0
                self._set_path(army, target.cell)
        speed = C.SPEED[army.kind] * self._val(army, "slow")
        if self.map.terrain(*army.cell) == tilemap.FOREST:
            speed *= C.FOREST_SLOW
        step = speed * dt
        while army.path and step > 0:
            tx, ty = army.path[0]
            d = dist(army.x, army.y, tx, ty)
            if abs(tx - army.x) > 1:
                army.face = 1 if tx > army.x else -1
            if d <= step:
                army.x, army.y = tx, ty
                army.path.pop(0)
                step -= d
            else:
                army.x += (tx - army.x) / d * step
                army.y += (ty - army.y) / d * step
                step = 0
        if not army.path and army.order and (army.order[0] == "move" or (
                army.order[0] == "city" and self.cities[army.order[1]].owner == army.team)):
            army.order = None

    # ---------------------------------------------------------------- 요격
    def _watch(self, army):
        """눈앞의 적을 그냥 두지 않는다. AI 는 넓게, 사람의 부대는 명령이 없을 때 가까운 적만."""
        ai = army.faction not in self.humans
        if army.auto:
            target = self.armies.get(army.order[1]) if army.order and army.order[0] == "army" else None
            if not target or not target.alive or dist(army.x, army.y, target.x, target.y) > C.CHASE_LIMIT:
                army.path, army.order, army.auto = [], None, False
                ally = self.armies.get(army.help) if army.help else None
                if ally and ally.alive:                # 적을 물리쳤으니 다시 곁으로
                    self.order_help(army.team, army.id, ally.id)
            return
        if ai:
            if (army.troops < army.max_troops * C.RETREAT_AT and self._can_refill(army.team)) or (army.order and army.order[0] == "army"):
                return
            sight = C.SIGHT_AI
        elif army.order and army.order[0] == "help":
            sight = C.SIGHT_IDLE
        elif army.order is None and not army.path:
            sight = C.SIGHT_IDLE
        else:
            return
        near = [a for a in self.alive_armies() if a.team != army.team
                and dist(army.x, army.y, a.x, a.y) <= sight]
        if army.order and army.order[0] == "help":      # 돕는 동안은 동료를 위협하는 적도 본다
            buddy = self.armies.get(army.order[1])
            if buddy and buddy.alive:
                near += [a for a in self.alive_armies() if a.team != army.team and a not in near
                         and dist(buddy.x, buddy.y, a.x, a.y) <= sight]
        if not near:
            return
        target = min(near, key=lambda a: dist(army.x, army.y, a.x, a.y))
        route = self.map.find_path(army.cell, target.cell)
        if route is None or len(route) > 20:               # 강 건너 먼 길을 돌아야 하면 두고 본다
            return
        if self.order_army(army.team, army.id, target.id):
            army.auto = True

    # ---------------------------------------------------------------- AI 군주
    def _send(self, army, city):
        if army.order != ("city", city.id):
            self.order_city(army.team, army.id, city.id)

    def _hunt(self, free, faction):
        """성을 차지하기 전에 길이 닿는 적장부터 친다. 총대장이 비슷하게 가까우면 총대장을 먼저 노린다."""
        foes = [a for a in self.alive_armies(self.rival(faction)) if not self.home_city(a)]     # 성벽 안의 적장은 성을 쳐야 닿는다
        if not foes or not free:
            return False
        cx = sum(a.x for a in free) / len(free)
        cy = sum(a.y for a in free) / len(free)
        def reach(a):                                          # 가깝고, 상처 입었고, 총대장이면 먼저 노린다
            return dist(cx, cy, a.x, a.y) * (0.5 + a.troops / a.max_troops) * (0.75 if a.chief else 1.0)

        target = min(foes, key=reach)
        sent = False
        for army in free:
            if army.order == ("army", target.id) or self.order_army(army.team, army.id, target.id):
                sent = True
        return sent

    def _ai(self, faction):
        armies = [a for a in self.alive_armies(faction) if a.faction not in self.humans]
        free = []
        for army in armies:
            if army.troops < army.max_troops * C.RETREAT_AT and self._can_refill(faction):
                home = self.nearest_city(army, faction)
                if home:
                    self._send(army, home)
            elif army.auto:
                continue                                  # 눈앞의 적과 싸우는 중
            elif self.home_city(army) and army.troops < army.max_troops * 0.85 and self.food[faction] > 500:
                continue                                  # 병력을 채우는 중
            else:
                free.append(army)

        # 1. 위협받는 성을 지킨다 (본진이 먼저)
        for city in sorted((c for c in self.cities.values() if c.owner == faction), key=lambda c: not c.hq):
            foes = [a for a in self.alive_armies(self.rival(faction))
                    if dist(a.x, a.y, city.x, city.y) < (190 if city.hq else 110)]
            if not foes:
                continue
            free.sort(key=lambda a: dist(a.x, a.y, city.x, city.y))
            for army in free[:len(foes) + 1]:
                if city.hq or dist(army.x, army.y, city.x, city.y) < 640:
                    self._send(army, city)
                    free.remove(army)
        if not free:
            return

        forts = [c for c in self.cities.values() if not c.hq and c.owner != faction]
        attacking = faction == self.faction
        if attacking or self.clock >= C.LEVELS[self.level][2]:
            # 2. 뭉쳐서 친다: 가까운 성을 얻은 뒤 적의 본진
            if len(free) >= min(5, len(armies)):
                if self._hunt(free, faction):                     # 적장을 먼저 노린다
                    return
                held = sum(1 for c in self.cities.values() if not c.hq and c.owner == faction)
                home = self.capital(faction)
                if held < (2 if attacking else 1) and forts:
                    target = min(forts, key=lambda c: dist(c.x, c.y, home.x, home.y))
                else:
                    target = self.capital(self.rival(faction))
                for army in free:
                    self._send(army, target)
            return
        # 3. 때를 기다리는 동안 가까운 성을 넓힌다
        home = self.capital(faction)
        reachable = [c for c in forts if dist(c.x, c.y, home.x, home.y) < 1000]
        for index, army in enumerate(free):
            if reachable and index < 3:
                self._send(army, min(reachable, key=lambda c: dist(c.x, c.y, army.x, army.y)))
            elif not self.home_city(army) and not army.order:
                self.recall(faction, army.id)

    # ---------------------------------------------------------------- 진행
    def step(self, dt=1.0 / C.TICK_RATE):
        self.auto_run = True
        try:
            self._step(dt)
        finally:
            self.auto_run = False

    # ---------------------------------------------------------------- 일대일 승부
    def _strength(self, team):
        return sum(a.troops * self.power_mult(a) for a in self.alive_armies(team))

    def _chief(self, team):
        return next((a for a in self.alive_armies(team) if a.chief), None)

    def _duel_offer(self):
        """형세가 불리해지면 적 총대장이 언제든 일대일 승부를 청해 온다 (유리하면 청하지 않는다)."""
        if self.winner is not None or self.duel or self.clock < self.duel_next:
            return
        if self.foe in self.humans or self.faction not in self.humans:
            return
        chief = self._chief(self.foe)
        if not chief or not any(a.faction == self.faction for a in self.alive_armies(self.faction)):
            return
        if self._strength(self.foe) >= self._strength(self.faction) * C.DUEL_RATIO:
            return
        self.duel_next = self.clock + C.DUEL_GAP
        self.duel = {"state": "offer", "foe": chief.id, "a": None, "t": 0.0}
        self.events.append(["duel", "offer", chief.name])
        self.announce(f"{josa(chief.name, '이', '가')} 일대일 승부를 청해 왔다!", self.foe)

    def duel_answer(self, faction, army_id):
        """army_id 가 0 이면 거절, 아니면 그 장수가 나선다."""
        d = self.duel
        if not d or d["state"] != "offer" or faction != self.faction:
            return
        chief = self.armies.get(d["foe"])
        champ = self.armies.get(army_id)
        if army_id == 0 or not chief or not chief.alive:
            self.duel = None
            self.announce("일대일 승부를 거절했다.", self.faction)
            return
        if not champ or not champ.alive or champ.faction != faction:
            return
        for a in (champ, chief):
            a.path, a.order, a.help, a.auto, a.fighting = [], None, None, False, None
        hp = [self._duel_hp(champ), self._duel_hp(chief)]
        d.update(state="on", a=champ.id, t=0.0, hp=hp, max=list(hp), beat=0.0, turn=0, n=0, last=None,
                 guard=[False, False], fx=[self._fx(), self._fx()], used=[False, False],
                 sta=[C.DUEL_STA["max"]] * 2, think=0.0, manual=True)
        self.events.append(["duel", "start", chief.name, champ.name])
        self.announce(f"{josa(champ.name, '이', '가')} {josa(chief.name, '과', '와')} 일대일 승부에 나선다!", self.faction)

    @staticmethod
    def _duel_hp(a):
        """체력은 통솔(버티는 힘)과 남은 병력에서 나온다."""
        return 260.0 + a.lead * 2.2 + 40.0 * a.troops / a.max_troops

    @staticmethod
    def weapon_of(a):
        return C.WEAPON_OF.get(a.name) or C.DEFAULT_WEAPON[a.kind]

    @staticmethod
    def _fx():
        return {"rage": 0, "mult": 1.0, "skip": 0, "burn": 0, "burn_dmg": 0.0, "weak": 0, "weak_mult": 1.0, "slow": 0,
                "shield": 0, "shield_mult": 1.0}

    @staticmethod
    def _wfactor(a):
        """병기의 공격 수치에 따라 주고받는 피해가 함께 커지거나 줄어든다 (공격 + 방어 = 10)."""
        return 0.5 + C.DUEL_WEAPONS[World.weapon_of(a)]["atk"] / 10.0

    def _duel_skill(self, d, who, me, foe):
        """필살기: 싸움마다 한 번, 승부 중에도 장수마다 다른 재주가 나온다. 쓴 재주의 이름을 돌려준다."""
        skill = C.SKILLS.get(me.name)
        if not skill:
            return None
        kind, mine, theirs = skill["kind"], d["fx"][who], d["fx"][1 - who]
        power = skill.get("power", 1.3)
        top = d["max"][who]
        extra = C.DUEL_WEAPONS[self.weapon_of(me)]["skill_len"]
        if kind in ("rage", "inspire"):                              # 몇 번 동안 일격의 위력이 오른다
            mine["rage"], mine["mult"] = 5 + extra, max(1.2, power if power < 5 else 1.3)
        elif kind in ("roar", "stun"):                               # 기합에 적이 얼어붙어 두 번 움직이지 못한다
            theirs["skip"] = 2 + extra
        elif kind == "guard":                                        # 포위를 뚫는다: 받는 피해가 줄고 숨을 돌린다
            mine["shield"], mine["shield_mult"] = 5 + extra, max(0.3, 1.0 - power)
            d["hp"][who] = min(top, d["hp"][who] + top * 0.08)
        elif kind in ("fire", "flood"):                              # 불길이나 물살이 몇 번에 걸쳐 피해를 준다
            theirs["burn"], theirs["burn_dmg"] = 5 + extra, power * 0.1
        elif kind in ("fog", "weaken"):                              # 적의 공격이 약해진다
            theirs["weak"], theirs["weak_mult"] = 5 + extra, 1.0 - (1.0 - min(power, 1.0)) * 0.7
        elif kind == "slow":                                         # 적의 움직임이 둔해져 자주 빗나간다
            theirs["slow"] = 5 + extra
        elif kind in ("heal", "supply", "reinforce"):
            d["hp"][who] = min(top, d["hp"][who] + top * (0.25 if kind == "heal" else 0.15))
        else:
            mine["rage"], mine["mult"] = 4 + extra, 1.3
        d["used"][who] = True
        return skill["title"]

    def _duel_costs(self, d, who, me):
        """이번에 고를 수 있는 기술과 드는 기력."""
        wp = C.DUEL_WEAPONS[self.weapon_of(me)]
        sta = C.DUEL_STA
        costs = {"strike": sta["strike"], "heavy": max(8.0, sta["heavy"] - wp["heavy_cost"]), "guard": 0.0}
        if C.SKILLS.get(me.name) and not d["used"][who]:
            costs["skill"] = max(10.0, sta["skill"] - wp["skill_cost"])
        return {k: v for k, v in costs.items() if k == "guard" or d["sta"][who] >= v}

    def _duel_ai(self, d, who, me):
        """고르는 사람이 없을 때의 선택 (적 총대장과, 시간이 지난 아군)."""
        ok = self._duel_costs(d, who, me)
        weights = {"strike": 55, "heavy": 20, "guard": 25}
        if d["sta"][who] < 30:
            weights["guard"] = 70
        if "skill" in ok and d["n"] >= 2:
            weights["skill"] = 45
        if d["hp"][who] < d["max"][who] * 0.3:
            weights["guard"] += 15
        keys = [k for k in weights if k in ok]
        return random.choices(keys, [weights[k] for k in keys])[0]

    def _duel_act(self, d, champ, chief, choice=None):
        """한 번 겨룬다: 무력(공격)·통솔(방어)에 병기와 필살기, 고른 기술이 더해져 결과를 가른다."""
        who = d["turn"]
        d["turn"] = 1 - who
        d["think"] = 0.0
        me, foe = (champ, chief) if who == 0 else (chief, champ)
        mine, theirs = d["fx"][who], d["fx"][1 - who]
        d["n"] += 1
        last = {"n": d["n"], "who": who, "kind": "strike", "hit": False, "dmg": 0, "skill": None, "combo": False,
                "burn": 0, "heal": 0}
        d["last"] = last
        wp = C.DUEL_WEAPONS[self.weapon_of(me)]
        sta = C.DUEL_STA
        d["sta"][who] = min(sta["max"], d["sta"][who] + sta["regen"] + wp["regen"])
        if mine["burn"] > 0:                                         # 타오르는 불길과 물살
            mine["burn"] -= 1
            burn = mine["burn_dmg"]
            d["hp"][who] = max(0.0, d["hp"][who] - burn)
            last["burn"] = int(burn)
            if d["hp"][who] <= 0:
                last["kind"] = "burned"
                return
        if mine["skip"] > 0:                                         # 기합에 얼어붙었다
            mine["skip"] -= 1
            last["kind"] = "stunned"
            return
        costs = self._duel_costs(d, who, me)
        if choice not in costs:
            choice = self._duel_ai(d, who, me)
        if choice == "skill":
            d["sta"][who] -= costs["skill"]
            last["skill"] = self._duel_skill(d, who, me, foe)
            choice = "strike"                                        # 재주를 펼친 뒤 곧바로 공격한다
        else:
            d["sta"][who] -= costs.get(choice, 0.0)
        if choice == "guard":                                        # 방어 자세: 다음에 맞을 피해가 절반, 기력이 찬다
            d["guard"][who] = True
            d["hp"][who] = min(d["max"][who], d["hp"][who] + wp["guard_heal"])
            d["sta"][who] = min(sta["max"], d["sta"][who] + sta["guard"])
            last["kind"] = "guard"
            return
        heavy = choice == "heavy"
        hit_chance = (0.78 - max(0.0, foe.lead - 80) / 250 + (me.power - 90) / 300 + wp["hit"]
                      - (wp["pen"] if heavy else 0.0) - (0.2 if mine["slow"] > 0 else 0.0))
        if mine["slow"] > 0:
            mine["slow"] -= 1
        last["kind"] = "heavy" if heavy else "strike"
        if random.random() >= max(0.2, min(0.95, hit_chance)):
            if mine["rage"] > 0:
                mine["rage"] -= 1
            if mine["weak"] > 0:
                mine["weak"] -= 1
            return
        bonus = C.COUNTER_BONUS if C.COUNTER[me.kind] == foe.kind else 1.0
        base = me.power * 0.9 * random.uniform(0.85, 1.15) * bonus * (wp["mult"] if heavy else 1.0)
        base *= self._wfactor(me) * self._wfactor(foe)               # 병기의 공격·방어 (합이 같아 서로 상쇄된다)
        if mine["rage"] > 0:
            base *= mine["mult"]
            mine["rage"] -= 1
        if mine["weak"] > 0:
            base *= mine["weak_mult"]
            mine["weak"] -= 1
        if wp["combo"] and random.random() < wp["combo"]:            # 연타: 이어서 한 번 더
            base *= 1.6
            last["combo"] = True
        defense = foe.lead / (foe.lead + 170.0) * (1.0 - wp["pierce"])
        dmg = base * (1.0 - defense)
        if d["guard"][1 - who]:
            dmg *= 0.5
        if theirs["shield"] > 0:
            dmg *= theirs["shield_mult"]
            theirs["shield"] -= 1
        d["guard"][1 - who] = False
        d["hp"][1 - who] = max(0.0, d["hp"][1 - who] - dmg)
        last["hit"], last["dmg"] = True, int(dmg)
        if wp["drain"]:
            d["hp"][who] = min(d["max"][who], d["hp"][who] + wp["drain"])

    def duel_choose(self, faction, kind):
        """승부 중 아군 장수의 차례에 기술을 고른다: strike, heavy, guard, skill."""
        d = self.duel
        if not d or d["state"] != "on" or faction != self.faction or d["turn"] != 0 or not d["manual"] or d["beat"] > 0:
            return False
        champ, chief = self.armies[d["a"]], self.armies[d["foe"]]
        if kind not in self._duel_costs(d, 0, champ):
            return False
        self._duel_act(d, champ, chief, kind)
        d["beat"] = C.DUEL_BEAT
        self._duel_check()
        return True

    @staticmethod
    def _duel_marks(fx):
        words = []
        for key, word in (("rage", "분노"), ("shield", "방어"), ("burn", "화염"), ("skip", "기절"), ("weak", "약화"), ("slow", "둔화")):
            if fx[key] > 0:
                words.append(word)
        return words

    def _duel_waiting(self, d):
        """아군 장수가 기술을 고르기를 기다리는 중인가."""
        return d["manual"] and d["turn"] == 0 and d["beat"] <= 0 and min(d["hp"]) > 0

    def _duel_step(self, dt):
        """승부 중에는 두 사람만 겨루고 나머지는 멈춰서 지켜본다. 시간도 흐르지 않는다."""
        d = self.duel
        champ, chief = self.armies[d["a"]], self.armies[d["foe"]]
        d["t"] += dt
        if d["beat"] > 0:
            d["beat"] -= dt
        if d["beat"] <= 0 and min(d["hp"]) > 0:
            if self._duel_waiting(d):
                d["think"] += dt
                if d["think"] >= C.DUEL_THINK:                       # 오래 고르지 않으면 장수가 알아서 움직인다
                    self._duel_act(d, champ, chief)
                    d["beat"] = C.DUEL_BEAT
            else:
                self._duel_act(d, champ, chief)
                d["beat"] = C.DUEL_BEAT
        self._duel_check()

    def _duel_check(self):
        d = self.duel
        if not d or d["state"] != "on":
            return
        champ, chief = self.armies[d["a"]], self.armies[d["foe"]]
        if min(d["hp"]) > 0 and d["n"] < C.DUEL_ROUNDS:
            return
        if min(d["hp"]) <= 0:
            lost = 0 if d["hp"][0] <= 0 else 1
        else:
            lost = 0 if d["hp"][0] / d["max"][0] < d["hp"][1] / d["max"][1] else 1
        winner, loser = (chief, champ) if lost == 0 else (champ, chief)
        self.duel = None
        self._hurt(loser, 10 ** 9, winner)
        self.events.append(["duel", "end", winner.name, loser.name])
        self.announce(f"일대일 승부는 {josa(winner.name, '이', '가')} 이겼다!", winner.team)
        if loser is chief:
            self._win(self.faction, "일대일 승부에서 적 총대장을 쓰러뜨림")

    def _step(self, dt):
        if self.winner is not None:
            self.fast = 1
            return
        if self.duel:
            if self.duel["state"] == "offer":                  # 답을 기다리는 동안 시간이 흐르지 않는다
                return
            self._duel_step(dt)
            return
        if self.hold > 0:                          # 장면이 나오는 동안 시간이 흐르지 않는다
            self.hold -= dt
            return
        self.clock += dt
        self.think -= dt
        if self.think <= 0:
            self.think = 2.0
            for faction in random.sample(self.sides, 2):
                self._ai(faction)

        self.skill_t -= dt
        if self.skill_t <= 0:
            self.skill_t = 1.0
            self._plots()
            self._skills()

        for army in self.alive_armies():
            if self._on(army, "burn"):
                self._hurt(army, self._val(army, "burn", 0.0) * dt)

        self.watch -= dt
        if self.watch <= 0:
            self.watch = 0.5
            for army in self.alive_armies():
                self._watch(army)

        order = self.alive_armies()
        random.shuffle(order)                     # 선공이 한쪽에 몰리지 않게 섞는다
        for army in order:
            if not army.alive:
                continue
            busy = self._fight(army, dt)
            if not army.alive or self.winner is not None:
                continue
            # 이동하거나 아군 성으로 물러나는 중에는 싸우면서도 빠져나간다
            leaving = army.order and (army.order[0] == "move" or (
                army.order[0] == "city" and self.cities[army.order[1]].owner == army.team))
            if not busy or leaving:
                self._march(army, dt * (0.45 if busy else 1.0))

        for city in self.cities.values():
            city.alarm = max(0.0, city.alarm - dt)
            besiegers = [a for a in self.alive_armies() if a.team != city.owner
                         and a.fighting == (city.x, city.y)]
            if besiegers and city.hq:                         # 본진만 공격한다. 일반 성은 맞고만 있다
                fire = C.HQ_FIRE / len(besiegers)
                for army in besiegers:
                    self._hurt(army, fire * dt)
            elif not besiegers and city.alarm <= 0:
                city.garrison = min(city.max_garrison, city.garrison + C.GARRISON_REGEN * dt)

        for faction in self.sides:
            for army in self.alive_armies(faction):
                if army.fighting is None and army.troops < army.max_troops and self.home_city(army):
                    gain = min(C.REFILL_RATE * dt, army.max_troops - army.troops, self.food[faction] / C.REFILL_COST)
                    army.troops += gain
                    self.food[faction] -= gain * C.REFILL_COST

        self._duel_offer()
        if self.winner is None:
            if not self.alive_armies(self.faction):
                self._win(self.foe, "아군의 장수가 모두 쓰러짐")
            elif self.clock >= C.MATCH_SECONDS:
                def score(f):
                    hq = self.capital(f)
                    return (sum(c.owner == f for c in self.cities.values()), hq.garrison / hq.max_garrison,
                            sum(a.troops for a in self.alive_armies(f)))

                self._win(max(self.sides, key=score), "해가 저물어 판정")

    def _duel_view(self):
        d = self.duel
        if not d:
            return None
        view = {"state": d["state"], "foe": d["foe"], "name": self.armies[d["foe"]].name, "a": d["a"],
                "left": max(0, (C.DUEL_ROUNDS - d.get("n", 0)) // 2)}
        if d["state"] == "on":
            champ, chief = self.armies[d["a"]], self.armies[d["foe"]]
            view.update(hp=[int(h) for h in d["hp"]], max=[int(h) for h in d["max"]], last=d["last"],
                        nm=[champ.name, chief.name], pw=[champ.power, chief.power], df=[champ.lead, chief.lead],
                        kd=[champ.kind, chief.kind], fc=[champ.faction, chief.faction], guard=list(d["guard"]),
                        wp=[self.weapon_of(champ), self.weapon_of(chief)],
                        sk=[(C.SKILLS.get(a.name) or {}).get("title") for a in (champ, chief)],
                        sc=[(C.SKILLS.get(a.name) or {}).get("kind") for a in (champ, chief)], used=list(d["used"]),
                        st=[self._duel_marks(f) for f in d["fx"]], sta=[int(v) for v in d["sta"]],
                        wait=self._duel_waiting(d), think=int(max(0, C.DUEL_THINK - d["think"])),
                        opts={k: int(v) for k, v in self._duel_costs(d, 0, champ).items()},
                        have=bool(C.SKILLS.get(champ.name)) and not d["used"][0],
                        wa=[C.DUEL_WEAPONS[self.weapon_of(a)]["atk"] for a in (champ, chief)])
        return view

    def spectating(self, faction):
        """군주의 장수는 모두 쓰러졌지만 같은 편 동맹군이 아직 싸우는 중."""
        return (self.winner is None and not any(a.faction == faction for a in self.alive_armies(faction))
                and bool(self.alive_armies(faction)))

    def solo(self):
        """사람이 한 명뿐인 싸움에서만 멈추거나 빠르게 돌릴 수 있다."""
        return len(self.humans) <= 1

    def set_fast(self, faction, on):
        self.fast = 4 if on and (self.solo() or self.spectating(faction)) and self.winner is None else 1

    def set_pause(self, faction, on):
        self.paused = bool(on) and self.solo() and self.winner is None

    # ---------------------------------------------------------------- 스냅샷
    def pop_events(self):
        events, self.events = self.events, []
        return events

    def snapshot(self, faction, events):
        """faction 군주에게 보낼 상태 (JSON 직렬화 가능)."""
        armies = []
        for a in self.alive_armies():
            mine = a.faction == faction
            armies.append({
                "id": a.id, "n": a.name, "f": a.faction, "tm": a.team, "k": a.kind, "x": round(a.x, 1), "y": round(a.y, 1),
                "t": int(a.troops), "max": a.max_troops, "pow": a.power, "lead": a.lead, "face": a.face,
                "fight": [round(v) for v in a.fighting] if a.fighting else None,
                "st": self._marks(a),
                "move": bool(a.path), "home": bool(self.home_city(a)),
                "order": list(a.order) if mine and a.order else None,
                "path": [[round(x), round(y)] for x, y in a.path] if mine else [],
            })
        dead = {f: [a.name for a in self.armies.values() if not a.alive and a.faction == f and a.name in C.STATS]
                for f in self.sides}
        roster = [a.name for a in self.armies.values() if a.faction == faction][:8]
        rival = self.rival(faction)
        return {
            "t": "state", "war": self.war_id, "me": faction, "foe": rival, "a": armies, "roster": roster,
            "dead": dead[faction], "slain": dead[rival],
            "c": [{"id": c.id, "name": c.name, "x": c.x, "y": c.y, "hq": c.hq, "owner": c.owner,
                   "g": int(c.garrison), "max": c.max_garrison, "alarm": c.alarm > 0} for c in self.cities.values()],
            "hold": self.hold > 0, "spec": self.spectating(faction), "fast": self.fast, "pause": self.paused, "duel": self._duel_view(), "solo": self.solo(), "food": int(self.food[faction]), "ev": events,
            "left": int(max(0, C.MATCH_SECONDS - self.clock)), "winner": self.winner,
        }

