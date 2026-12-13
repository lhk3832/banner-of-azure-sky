"""서버가 판정하는 전략 전장. 네트워크와 그래픽을 전혀 모른다."""

import math
import random

from . import config as C
from . import hexmap


def dist(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)


def josa(word, with_final, without_final):
    """받침에 맞는 조사를 붙인다. 예: josa("낙양", "을", "를")"""
    code = ord(word[-1]) - 0xAC00
    return word + (with_final if 0 <= code < 11172 and code % 28 else without_final)


class City:
    def __init__(self, spec):
        self.id, self.name, col, row, self.owner, self.hq = spec
        self.cell = (col, row)
        self.x, self.y = hexmap.center(col, row)
        self.max_garrison = C.HQ_GARRISON if self.hq else C.TOWN_GARRISON
        self.garrison = float(self.max_garrison)
        self.home_of = self.owner if self.hq else None
        self.alarm = 0.0


class Army:
    """장수 한 명이 거느리는 부대. 병력이 다하면 장수는 죽고 돌아오지 않는다."""

    def __init__(self, uid, spec, faction, x, y):
        self.id = uid
        self.name, self.power, self.lead, self.kind = spec
        self.faction = faction
        self.x, self.y = x, y
        self.max_troops = C.TROOPS_BASE + self.lead * C.TROOPS_PER_LEAD
        self.troops = float(self.max_troops)
        self.alive = True
        self.path = []               # 남은 경로의 (x, y)
        self.order = None            # None, ("move", 칸), ("city", id), ("army", id)
        self.fighting = None         # 지금 싸우는 상대의 (x, y)
        self.heading = 0.0
        self.repath = 0.0

    @property
    def cell(self):
        return hexmap.cell_at(self.x, self.y)


class World:
    def __init__(self, seed=None):
        if seed is not None:
            random.seed(seed)
        self.round = 0
        self.humans = set()          # 사람이 군주를 맡은 나라
        self.events = []
        self.new_round()

    def new_round(self):
        self.round += 1
        self.clock = 0.0
        self.winner = None
        self.reset_timer = 0.0
        self.next_id = 1
        self.think = 0.0
        self.cities = {spec[0]: City(spec) for spec in C.CITIES}
        self.food = [float(C.START_FOOD)] * len(C.FACTIONS)
        self.fallen = set()          # 본거지를 잃은 나라
        self.armies = {}
        for faction in C.FACTIONS:
            home = self.capital(faction)
            for i, spec in enumerate(C.GENERALS[faction]):
                angle = math.radians(C.SECTOR_ANGLES[faction]) + i * math.tau / len(C.GENERALS[faction])
                army = Army(self.next_id, spec, faction, home.x + math.cos(angle) * 55, home.y + math.sin(angle) * 55)
                self.armies[army.id] = army
                self.next_id += 1

    def capital(self, faction):
        return next(c for c in self.cities.values() if c.home_of == faction)

    def announce(self, text, faction=None):
        self.events.append(["msg", text, faction])

    def alive_armies(self, faction=None):
        return [a for a in self.armies.values() if a.alive and (faction is None or a.faction == faction)]

    # ------------------------------------------------------------ 군주의 명령
    def _mine(self, faction, army_id):
        army = self.armies.get(army_id)
        return army if army and army.alive and army.faction == faction and self.winner is None else None

    def _set_path(self, army, cell):
        route = hexmap.find_path(army.cell, cell)
        if route is None:
            return False
        army.path = [hexmap.center(*c) for c in route] or [hexmap.center(*cell)]
        return True

    def order_move(self, faction, army_id, x, y):
        army = self._mine(faction, army_id)
        if not army or not (math.isfinite(x) and math.isfinite(y)):
            return False
        cell = hexmap.cell_at(x, y)
        if not self._set_path(army, cell):
            return False
        army.order = ("move", cell)
        return True

    def order_city(self, faction, army_id, city_id):
        """아군 성이면 들어가고, 남의 성이면 공격한다."""
        army = self._mine(faction, army_id)
        city = self.cities.get(city_id)
        if not army or not city or not self._set_path(army, city.cell):
            return False
        army.order = ("city", city.id)
        return True

    def order_army(self, faction, army_id, target_id):
        army = self._mine(faction, army_id)
        target = self.armies.get(target_id)
        if not army or not target or not target.alive or target.faction == faction:
            return False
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
        army.path, army.order = [], None
        return True

    def nearest_city(self, army, faction):
        owned = [c for c in self.cities.values() if c.owner == faction]
        return min(owned, key=lambda c: dist(army.x, army.y, c.x, c.y), default=None)

    def home_city(self, army):
        """부대가 들어가 있는 아군 성."""
        for city in self.cities.values():
            if city.owner == army.faction and dist(army.x, army.y, city.x, city.y) < 100:
                return city
        return None

    # ---------------------------------------------------------------- 전투
    def _attack_power(self, army):
        value = (C.ATTACK_BASE + army.troops * C.ATTACK_PER_TROOP) * (1 + (army.power - 90) / 120)
        return value if army.faction in self.humans else value * C.ENEMY_ATK

    def _hurt(self, victim, amount, attacker=None):
        if not victim.alive:
            return
        if victim.faction not in self.humans:
            amount *= C.ENEMY_DEF
        if self.home_city(victim):
            amount *= C.WALL_DEF
        victim.troops -= amount
        if victim.troops > 0:
            return
        victim.troops, victim.alive = 0.0, False
        victim.path, victim.order = [], None
        self.events.append(["die", round(victim.x), round(victim.y), victim.faction])
        if attacker:
            self.announce(f"{josa(attacker.name, '이', '가')} 적장 {josa(victim.name, '을', '를')} 베었다!",
                          attacker.faction)
        else:
            self.announce(f"{C.FACTION_NAMES[victim.faction]}의 {josa(victim.name, '이', '가')} 전사했다!", victim.faction)

    def _fight(self, army, dt):
        """사거리 안의 적 부대, 없으면 성을 친다. 싸우고 있으면 True."""
        army.fighting = None
        foes = [a for a in self.alive_armies() if a.faction != army.faction
                and dist(army.x, army.y, a.x, a.y) <= C.ENGAGE_RANGE]
        if foes:
            wanted = army.order[1] if army.order and army.order[0] == "army" else None
            foe = next((a for a in foes if a.id == wanted), None) or min(
                foes, key=lambda a: dist(army.x, army.y, a.x, a.y))
            bonus = C.COUNTER_BONUS if C.COUNTER[army.kind] == foe.kind else 1.0
            army.fighting = (foe.x, foe.y)
            self._hurt(foe, self._attack_power(army) * bonus * dt, army)
            return True
        for city in self.cities.values():
            if city.owner == army.faction:
                continue
            if dist(army.x, army.y, city.x, city.y) > C.CITY_RANGE:
                continue
            if city.owner == C.NEUTRAL and army.order != ("city", city.id):
                continue                       # 지나가는 길의 중립 성은 건드리지 않는다
            army.fighting = (city.x, city.y)
            city.garrison -= self._attack_power(army) * 0.62 * dt
            if city.alarm <= 0 and city.owner != C.NEUTRAL:
                self.announce(f"{josa(city.name, '이', '가')} 공격받고 있다!", city.owner)
            city.alarm = 12.0
            if city.garrison <= 0:
                self._capture(city, army.faction)
            return True
        return False

    def _capture(self, city, faction):
        loser = city.owner
        city.owner = faction
        city.garrison = float(C.CAPTURED_GARRISON)
        self.events.append(["capture", round(city.x), round(city.y), faction, city.name])
        self.announce(f"{josa(C.FACTION_NAMES[faction], '이', '가')} {josa(city.name, '을', '를')} 차지했다!", faction)
        for army in self.alive_armies(faction):
            if army.order == ("city", city.id):
                army.order = ("move", city.cell)
        if city.home_of is not None and loser == city.home_of and loser not in self.fallen:
            self.fallen.add(loser)
            for army in self.alive_armies(loser):
                army.alive, army.path, army.order = False, [], None
            for other in self.cities.values():
                if other.owner == loser:
                    other.owner = faction
            self.announce(f"{C.FACTION_NAMES[loser]}의 본거지가 함락되었다! 남은 장수들이 흩어진다.", faction)
            left = [f for f in C.FACTIONS if f not in self.fallen]
            if len(left) == 1:
                self._win(left[0], "적의 본거지를 모두 차지")

    def _win(self, faction, reason):
        if self.winner is None:
            self.winner = faction
            self.reset_timer = C.RESET_SECONDS
            self.events.append(["victory", faction, reason])
            self.announce(f"{C.FACTION_NAMES[faction]}의 천하! ({reason})", faction)

    # ---------------------------------------------------------------- 이동
    def _march(self, army, dt):
        if army.order and army.order[0] == "army":
            target = self.armies.get(army.order[1])
            if not target or not target.alive:
                army.order, army.path = None, []
                return
            army.repath -= dt
            if army.repath <= 0:
                army.repath = 1.0
                self._set_path(army, target.cell)
        speed = C.SPEED[army.kind]
        if hexmap.terrain(*army.cell) == hexmap.FOREST:
            speed *= 0.6
        step = speed * dt
        while army.path and step > 0:
            tx, ty = army.path[0]
            d = dist(army.x, army.y, tx, ty)
            if d > 0.01:
                army.heading = math.atan2(ty - army.y, tx - army.x)
            if d <= step:
                army.x, army.y = tx, ty
                army.path.pop(0)
                step -= d
            else:
                army.x += (tx - army.x) / d * step
                army.y += (ty - army.y) / d * step
                step = 0
        if not army.path and army.order and army.order[0] == "move":
            army.order = None

    # ---------------------------------------------------------------- AI 군주
    def _ai(self, faction):
        armies = self.alive_armies(faction)
        if not armies:
            return
        owned = [c for c in self.cities.values() if c.owner == faction]
        free = []
        for army in armies:
            if army.troops < army.max_troops * 0.5:
                home = self.nearest_city(army, faction)
                if home and army.order != ("city", home.id):
                    self.order_city(faction, army.id, home.id)
            elif self.home_city(army) and army.troops < army.max_troops * 0.85 and self.food[faction] > 500:
                continue                                  # 병력을 채우는 중
            else:
                free.append(army)

        # 1. 위협받는 성을 지킨다
        for city in sorted(owned, key=lambda c: not c.hq):
            foes = [a for a in self.alive_armies() if a.faction != faction
                    and dist(a.x, a.y, city.x, city.y) < (420 if city.hq else 260)]
            if not foes or not free:
                continue
            free.sort(key=lambda a: dist(a.x, a.y, city.x, city.y))
            need = len(foes) + (1 if city.hq else 0)
            for army in free[:need]:
                if city.hq or dist(army.x, army.y, city.x, city.y) < 1000:
                    self.order_city(faction, army.id, city.id)
                    free.remove(army)

        if not free:
            return
        towns = [c for c in self.cities.values() if not c.hq and c.owner != faction]
        rivals = [f for f in C.FACTIONS if f != faction and f not in self.fallen]
        held = sum(1 for c in owned if not c.hq)
        ready = (self.clock >= C.HQ_OPEN_SECONDS and len(free) >= min(3, len(armies))
                 and (held >= 2 or self.clock > C.HQ_OPEN_SECONDS * 2))
        if ready and rivals:
            # 2. 가장 앞선 나라의 본거지를 여럿이 함께 친다
            lead = max(rivals, key=lambda f: (sum(c.owner == f for c in self.cities.values())
                                              + len(self.alive_armies(f)) * 0.5, random.random()))
            marching = [a.order[1] for a in armies if a.order and a.order[0] == "city"
                        and self.cities[a.order[1]].hq and self.cities[a.order[1]].owner != faction]
            target = self.cities[marching[0]] if marching else self.capital(lead)
            for army in free:
                if army.order != ("city", target.id):
                    self.order_city(faction, army.id, target.id)
            return
        # 3. 가까운 중립 성부터 넓힌다 (두 부대씩)
        claimed = {}
        for army in armies:
            if army.order and army.order[0] == "city":
                claimed[army.order[1]] = claimed.get(army.order[1], 0) + 1
        for army in free:
            if army.order and army.order[0] == "city" and self.cities[army.order[1]].owner != faction:
                continue
            options = [c for c in towns if claimed.get(c.id, 0) < 2
                       and dist(army.x, army.y, c.x, c.y) < 1700]
            if options:
                target = min(options, key=lambda c: dist(army.x, army.y, c.x, c.y)
                             + (900 if c.owner != C.NEUTRAL else 0))
                if self.order_city(faction, army.id, target.id):
                    claimed[target.id] = claimed.get(target.id, 0) + 1
            elif not self.home_city(army) and not army.order:
                self.recall(faction, army.id)

    # ---------------------------------------------------------------- 진행
    def step(self, dt=1.0 / C.TICK_RATE):
        if self.winner is not None:
            self.reset_timer -= dt
            if self.reset_timer <= 0:
                self.new_round()
                self.announce(f"제{self.round}차 천하 쟁탈이 시작된다!")
            return
        if not self.alive_armies():
            self.clock = C.MATCH_SECONDS
        self.clock += dt
        self.think -= dt
        if self.think <= 0:
            self.think = 2.0
            for faction in random.sample(C.FACTIONS, len(C.FACTIONS)):
                if faction not in self.humans and faction not in self.fallen:
                    self._ai(faction)

        order = self.alive_armies()
        random.shuffle(order)                     # 선공이 한쪽에 몰리지 않게 섞는다
        for army in order:
            if not army.alive:
                continue
            busy = self._fight(army, dt)
            if not army.alive or self.winner is not None:
                continue
            # 이동하거나 아군 성으로 물러나는 중에는 싸우면서도 빠져나간다
            moving_away = army.order and (army.order[0] == "move" or (
                army.order[0] == "city" and self.cities[army.order[1]].owner == army.faction))
            if not busy or moving_away:
                self._march(army, dt * (0.45 if busy else 1.0))

        for city in self.cities.values():
            city.alarm = max(0.0, city.alarm - dt)
            besiegers = [a for a in self.alive_armies() if a.faction != city.owner
                         and a.fighting == (city.x, city.y)]
            if besiegers:
                fire = (C.HQ_FIRE if city.hq else C.TOWN_FIRE) / len(besiegers)
                for army in besiegers:
                    self._hurt(army, fire * dt)
            elif city.alarm <= 0:
                city.garrison = min(city.max_garrison, city.garrison + C.GARRISON_REGEN * dt)

        for faction in C.FACTIONS:
            if faction in self.fallen:
                continue
            self.food[faction] += dt * sum(C.HQ_INCOME if c.hq else C.TOWN_INCOME
                                           for c in self.cities.values() if c.owner == faction)
            for army in self.alive_armies(faction):
                if army.fighting is None and army.troops < army.max_troops and self.home_city(army):
                    gain = min(C.REFILL_RATE * dt, army.max_troops - army.troops, self.food[faction])
                    army.troops += gain
                    self.food[faction] -= gain

        if self.clock >= C.MATCH_SECONDS and self.winner is None:
            def score(f):
                return (sum(c.owner == f for c in self.cities.values()),
                        sum(a.troops for a in self.alive_armies(f)))

            self._win(max((f for f in C.FACTIONS if f not in self.fallen), key=score), "해가 저물어 판정")

    # ---------------------------------------------------------------- 스냅샷
    def pop_events(self):
        events, self.events = self.events, []
        return events

    def snapshot(self, faction, events):
        """faction 군주에게 보낼 상태 (JSON 직렬화 가능)."""
        armies = []
        for a in self.armies.values():
            if not a.alive:
                continue
            mine = a.faction == faction
            armies.append({
                "id": a.id, "n": a.name, "f": a.faction, "k": a.kind, "x": round(a.x, 1), "y": round(a.y, 1),
                "t": int(a.troops), "max": a.max_troops, "pow": a.power, "lead": a.lead,
                "h": round(a.heading, 2), "fight": [round(v) for v in a.fighting] if a.fighting else None,
                "move": bool(a.path), "home": bool(self.home_city(a)),
                "order": list(a.order) if mine and a.order else None,
                "path": [[round(x), round(y)] for x, y in a.path] if mine else [],
            })
        dead = [a.name for a in self.armies.values() if not a.alive and a.faction == faction]
        return {
            "t": "state", "round": self.round, "me": faction, "a": armies, "dead": dead,
            "c": [{"id": c.id, "owner": c.owner, "g": int(c.garrison), "max": c.max_garrison,
                   "alarm": c.alarm > 0} for c in self.cities.values()],
            "food": [int(f) for f in self.food], "fallen": sorted(self.fallen), "ev": events,
            "left": int(max(0, C.MATCH_SECONDS - self.clock)),
            "winner": self.winner, "reset": round(max(0.0, self.reset_timer), 1),
        }
