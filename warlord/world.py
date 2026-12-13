"""서버가 소유하는 전장 시뮬레이션. 네트워크와 그래픽을 전혀 모른다."""

import math
import random

from . import config as C
from .iso import octant

CELL = 160


def dist(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)


def in_water(x, y):
    for river in C.RIVERS:
        dx, dy = x - river["mid"][0], y - river["mid"][1]
        along = dx * river["t"][0] + dy * river["t"][1]
        across = dx * river["n"][0] + dy * river["n"][1]
        if abs(across) < C.RIVER_HALF_W and C.BRIDGE_HALF_W < abs(along) <= C.RIVER_HALF_LEN:
            return True
    return False


def josa(word, with_final, without_final):
    """받침에 맞는 조사를 붙인다. 예: josa("낙양", "을", "를")"""
    code = ord(word[-1]) - 0xAC00
    return word + (with_final if 0 <= code < 11172 and code % 28 else without_final)


def segments_cross(p, q, a, b):
    """선분 pq 와 ab 가 서로 가로지르는지."""
    def turn(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return turn(a, b, p) * turn(a, b, q) < 0 and turn(p, q, a) * turn(p, q, b) < 0


class Unit:
    def __init__(self, uid, kind, faction, x, y, owner=None):
        stats = C.UNITS[kind]
        self.id = uid
        self.kind = kind
        self.faction = faction
        self.x, self.y = x, y
        self.owner = owner          # 소속 무장의 id (수비대는 None)
        self.max_hp = self.hp = stats["hp"]
        self.cool = random.random()
        self.target = None
        self.think = random.random() * 0.3
        self.face = octant(C.CENTER[0] - x, C.CENTER[1] - y)   # 바라보는 방위(0~7)
        self.swing = 0.0            # 공격 동작 표시 시간
        self.home = (x, y)
        self.alive = True


class General(Unit):
    def __init__(self, uid, name, faction, x, y, bot=False):
        super().__init__(uid, "general", faction, x, y)
        self.name = name
        self.bot = bot
        self.elite = bot          # AI 장수(맹장)의 능력치를 받는가
        self.level = 1
        self.xp = 0
        self.gold = 120
        self.kills = 0
        self.order = "follow"
        self.formation = "square"
        self.anchor = (x, y)        # '사수' 명령의 기준점
        self.heading = (math.cos(self.face * math.pi / 4), math.sin(self.face * math.pi / 4))
        self.move = (0.0, 0.0)
        self.attacking = False
        self.skill_cd = {k: 0.0 for k in C.SKILLS}
        self.buff = 0.0
        self.dash = 0.0
        self.dead_for = 0.0
        self.army = []
        self.brain = 0.0
        self.goal = None
        self.lane = random.choice(C.MIDDLE_IDS)

    @property
    def cap(self):
        return min(C.MAX_ARMY_CAP, C.BASE_ARMY_CAP + C.ARMY_CAP_PER_LEVEL * (self.level - 1))

    @property
    def next_xp(self):
        return 120 * self.level

    @property
    def attack_power(self):
        base = C.UNITS["general"]["atk"] + 4 * (self.level - 1)
        return base * C.AI_GENERAL_ATK if self.elite else base

    def apply_level(self):
        base = C.UNITS["general"]["hp"] + 60 * (self.level - 1)
        self.max_hp = base * C.AI_GENERAL_HP if self.elite else base


class Point:
    def __init__(self, spec):
        self.id, self.name, self.x, self.y, self.radius, self.owner, self.castle = spec
        self.home_of = self.owner if self.castle else None
        self.progress = 0.0
        self.capturer = None
        self.tower_cool = 0.0
        self.spawn_cool = 0.0


class World:
    def __init__(self, seed=None, bots=True):
        if seed is not None:
            random.seed(seed)
        self.bots_enabled = bots
        self.next_id = 1
        self.generals = {}
        self.units = {}
        self.events = []
        self.time = 0.0
        self.round = 0
        self.grid = {}
        self.new_round()

    # ---------------------------------------------------------------- 생성
    def _new_id(self):
        self.next_id += 1
        return self.next_id

    def new_round(self):
        self.round += 1
        self.winner = None
        self.reset_timer = 0.0
        self.clock = 0.0
        self.score = [0.0] * len(C.FACTIONS)
        self.points = [Point(p) for p in C.POINTS]
        self.units = {}
        for p in self.points:
            count = 10 if p.castle else (16 if p.id == "luoyang" else 11)
            for i in range(count):
                self._spawn_guard(p, ["spear", "spear", "bow"][i % 3])
        for g in list(self.generals.values()):
            if g.bot:
                del self.generals[g.id]
            else:
                self._respawn(g, fresh=True)
        self.balance_bots()

    def _spawn_guard(self, point, kind):
        ang = random.random() * math.tau
        r = random.uniform(point.radius * (0.55 if point.castle else 0.2), point.radius * (0.8 if point.castle else 0.6))
        u = Unit(self._new_id(), kind, point.owner,
                 point.x + math.cos(ang) * r, point.y + math.sin(ang) * r)
        u.post = point.id
        self.units[u.id] = u

    def capital(self, faction):
        return next(p for p in self.points if p.home_of == faction)

    def _spawn_point(self, faction, bot=True):
        """사람은 성 앞(중앙 쪽)에, AI 장수는 양옆에 서서 서로 겹치지 않게 한다."""
        castle = self.capital(faction)
        dx, dy = C.CENTER[0] - castle.x, C.CENTER[1] - castle.y
        d = math.hypot(dx, dy)
        dx, dy = dx / d, dy / d
        if bot:
            side = random.choice((-1, 1)) * random.uniform(170, 230)
            return castle.x - dy * side, castle.y + dx * side
        return castle.x + dx * 210 + random.uniform(-30, 30), castle.y + dy * 210 + random.uniform(-30, 30)

    def add_general(self, name, faction, bot=False, profile=None):
        x, y = self._spawn_point(faction, bot)
        g = General(self._new_id(), name, faction, x, y, bot)
        if profile:
            g.level = max(1, int(profile.get("level", 1)))
            g.xp = max(0, int(profile.get("xp", 0)))
            g.apply_level()
        self.generals[g.id] = g
        self._respawn(g, fresh=True)
        if not bot:
            self.balance_bots()
            self.announce(f"{name} 장군이 {C.FACTION_NAMES[faction]}의 깃발 아래 합류했다!", faction)
        return g

    def remove_general(self, gid):
        g = self.generals.pop(gid, None)
        if g:
            self._disband(g)
            self.balance_bots()

    def balance_bots(self):
        if not self.bots_enabled:
            return
        for faction in C.FACTIONS:
            mine = [g for g in self.generals.values() if g.faction == faction]
            bots = [g for g in mine if g.bot]
            while len(mine) > C.GENERALS_PER_SIDE and bots:
                g = bots.pop()
                mine.remove(g)
                del self.generals[g.id]
                self._disband(g)
            while len(mine) < C.GENERALS_PER_SIDE:
                used = {g.name for g in mine}
                name = next((n for n in C.BOT_NAMES[faction] if n not in used), "무명")
                mine.append(self.add_general(name, faction, bot=True))

    def _disband(self, g):
        for uid in g.army:
            self.units.pop(uid, None)
        g.army = []

    def _add_soldier(self, g, kind):
        u = Unit(self._new_id(), kind, g.faction,
                 g.x + random.uniform(-60, 60), g.y + random.uniform(-60, 60), owner=g.id)
        self.units[u.id] = u
        g.army.append(u.id)

    def _respawn(self, g, fresh=False):
        self._disband(g)
        g.x, g.y = self._spawn_point(g.faction, g.bot)
        g.apply_level()
        g.hp = g.max_hp
        g.alive = True
        g.dead_for = 0.0
        g.order = "follow"
        g.move = (0.0, 0.0)
        g.attacking = False
        if fresh:
            g.gold = max(g.gold, 120)
        starting = ["spear"] * 8 + ["bow"] * 4 + ["cav"] * 2
        if not fresh:
            starting = ["spear"] * 6 + ["bow"] * 2
        for kind in starting:
            self._add_soldier(g, kind)

    def announce(self, text, faction=None):
        self.events.append(["msg", text, faction])

    # ------------------------------------------------------------ 플레이어 명령
    def set_input(self, gid, dx, dy, attacking):
        g = self.generals.get(gid)
        if not g:
            return
        length = math.hypot(dx, dy)
        if length > 1:
            dx, dy = dx / length, dy / length
        g.move = (dx, dy)
        g.attacking = bool(attacking)

    def set_order(self, gid, order, shout=True):
        g = self.generals.get(gid)
        if g and g.alive and order in C.ORDERS:
            g.order = order
            g.anchor = (g.x, g.y)
            for uid in g.army:
                if uid in self.units:
                    self.units[uid].target = None
            if shout:
                self.events.append(["shout", g.x, g.y, C.ORDERS[order] + "!"])

    def set_formation(self, gid, formation):
        g = self.generals.get(gid)
        if g and formation in C.FORMATIONS:
            g.formation = formation

    def recruit(self, gid, kind):
        """아군 거점 안에서 병사를 모집한다. 모집한 수를 돌려준다."""
        g = self.generals.get(gid)
        if not g or not g.alive or kind not in ("spear", "bow", "cav"):
            return 0
        if not any(p.owner == g.faction and dist(g.x, g.y, p.x, p.y) < C.RECRUIT_RADIUS
                   for p in self.points):
            return 0
        cost = C.UNITS[kind]["cost"]
        count = min(C.RECRUIT_BATCH, g.cap - len(g.army), int(g.gold // cost))
        for _ in range(max(0, count)):
            g.gold -= cost
            self._add_soldier(g, kind)
        if count > 0:
            self.events.append(["shout", g.x, g.y, f"{C.UNITS[kind]['name']} +{count}"])
        return max(0, count)

    def use_skill(self, gid, key):
        g = self.generals.get(gid)
        if not g or not g.alive or key not in C.SKILLS or g.skill_cd[key] > 0:
            return False
        g.skill_cd[key] = C.SKILLS[key]["cd"]
        if key == "q":
            g.swing = 0.35
            for u in self.near(g.x, g.y, 140):
                if u.faction != g.faction and u.alive:
                    self.damage(u, g.attack_power * 2.2, g)
        elif key == "e":
            g.buff = 8.0
            for u in self.near(g.x, g.y, 300):
                if u.faction == g.faction:
                    u.hp = min(u.max_hp, u.hp + u.max_hp * 0.3)
        else:
            g.dash = 2.5
        self.events.append(["skill", key, g.x, g.y])
        return True

    # ---------------------------------------------------------------- 공간 검색
    def _rebuild_grid(self):
        self.grid = {}
        for u in self.all_units():
            if u.alive:
                self.grid.setdefault((int(u.x // CELL), int(u.y // CELL)), []).append(u)

    def all_units(self):
        yield from self.units.values()
        yield from self.generals.values()

    def near(self, x, y, radius):
        out = []
        for cx in range(int((x - radius) // CELL), int((x + radius) // CELL) + 1):
            for cy in range(int((y - radius) // CELL), int((y + radius) // CELL) + 1):
                for u in self.grid.get((cx, cy), ()):
                    if u.alive and (u.x - x) ** 2 + (u.y - y) ** 2 <= radius * radius:
                        out.append(u)
        return out

    def nearest_enemy(self, x, y, faction, radius):
        best, best_d = None, radius * radius
        for u in self.near(x, y, radius):
            if u.faction != faction:
                d = (u.x - x) ** 2 + (u.y - y) ** 2
                if d < best_d:
                    best, best_d = u, d
        return best

    def lookup(self, uid):
        u = self.units.get(uid) or self.generals.get(uid)
        return u if u and u.alive else None

    # ---------------------------------------------------------------- 전투
    def damage(self, victim, amount, attacker):
        if not victim.alive:
            return
        leader = self.generals.get(victim.owner) if victim.owner else (
            victim if victim.kind == "general" else None)
        if leader:
            amount *= C.FORMATIONS[leader.formation]["def"]
        amount *= random.uniform(0.85, 1.15)
        if victim.kind == "general" and victim.elite and (attacker is None or attacker.kind != "general"):
            amount *= C.AI_GENERAL_ARMOR       # 맹장은 졸병의 칼에 잘 쓰러지지 않는다
        victim.hp -= amount
        big = victim.kind == "general" or (attacker is not None and attacker.kind == "general")
        if big:
            self.events.append(["hit", victim.x, victim.y, int(amount), victim.faction])
        if victim.hp <= 0:
            self._kill(victim, attacker)

    def _reward(self, g, xp, gold):
        g.xp += xp
        g.gold += gold
        while g.xp >= g.next_xp:
            g.xp -= g.next_xp
            g.level += 1
            g.apply_level()
            g.hp = g.max_hp
            self.events.append(["shout", g.x, g.y, f"레벨 {g.level}!"])

    def _kill(self, victim, attacker):
        victim.alive = False
        victim.hp = 0
        self.events.append(["die", victim.x, victim.y, victim.faction])
        killer = None
        if attacker is not None:
            killer = attacker if attacker.kind == "general" else self.generals.get(attacker.owner)
        if victim.kind == "general":
            victim.dead_for = C.RESPAWN_SECONDS
            self._disband(victim)
            if killer:
                killer.kills += 1
                self._reward(killer, *((200, 160) if victim.elite else (90, 80)))
                self.announce(f"{josa(killer.name, '이', '가')} 적장 {josa(victim.name, '을', '를')} 베었다!", killer.faction)
            else:
                self.announce(f"{victim.name} 장군이 쓰러졌다!", victim.faction)
        else:
            if killer:
                self._reward(killer, 6, 5)
            owner = self.generals.get(victim.owner)
            if owner and victim.id in owner.army:
                owner.army.remove(victim.id)
            self.units.pop(victim.id, None)

    def _strike(self, u, target):
        stats = C.UNITS[u.kind]
        leader = self.generals.get(u.owner) if u.owner else None
        atk = stats["atk"] * stats["bonus"].get(target.kind, 1.0)
        if leader:
            atk *= C.FORMATIONS[leader.formation]["atk"] * (1 + 0.03 * (leader.level - 1))
            if leader.buff > 0:
                atk *= 1.4
        u.cool = stats["cd"] * random.uniform(0.9, 1.1)
        u.swing = 0.25
        u.face = octant(target.x - u.x, target.y - u.y)
        if u.kind == "bow":
            self.events.append(["arrow", u.x, u.y, target.x, target.y])
        self.damage(target, atk, u)

    def _move_toward(self, u, tx, ty, speed, dt, stop=4.0):
        dx, dy = tx - u.x, ty - u.y
        d = math.hypot(dx, dy)
        if d <= stop:
            return
        if in_water(u.x, u.y):
            speed *= C.RIVER_SLOW
        step = min(speed * dt, d - stop)
        u.x += dx / d * step
        u.y += dy / d * step
        if d > 8:
            u.face = octant(dx, dy)

    def _formation_slot(self, g, index, total, kind):
        hx, hy = g.heading
        if g.formation == "square":
            cols = max(4, int(math.ceil(math.sqrt(total))))
            row, col = divmod(index, cols)
            fwd = 70 - row * 40
            side = (col - (cols - 1) / 2) * 40
        elif g.formation == "line":
            half = max(1, (total + 1) // 2)
            row, col = divmod(index, half)
            side = (col - (half - 1) / 2) * 42
            fwd = 55 - row * 46 + abs(side) * 0.35
        else:  # wedge
            row = int((math.sqrt(8 * index + 1) - 1) / 2)
            col = index - row * (row + 1) // 2
            fwd = 100 - row * 38
            side = (col - row / 2) * 42
        return g.x + hx * fwd - hy * side, g.y + hy * fwd + hx * side

    def _update_soldier(self, u, dt, slot):
        stats = C.UNITS[u.kind]
        leader = self.generals.get(u.owner) if u.owner else None
        reach = stats["range"]
        speed = stats["speed"]
        if leader:
            form = C.FORMATIONS[leader.formation]
            speed *= form["speed"]
            if u.kind == "bow" and leader.formation == "line":
                reach *= 1.15
        u.think -= dt
        target = self.lookup(u.target) if u.target else None
        if u.think <= 0 or (u.target and not target):
            u.think = random.uniform(0.2, 0.4)
            if leader is None:
                sight = max(250, reach)
            elif leader.order == "charge":
                sight = 520
            elif leader.order == "hold":
                sight = reach + 60
            else:
                sight = max(150, reach)
            target = self.nearest_enemy(u.x, u.y, u.faction, sight)
            u.target = target.id if target else None

        # 따라가야 할 자리에서 너무 멀어지면 싸움을 끊고 복귀한다
        if leader and slot:
            anchor = leader.anchor if leader.order == "hold" else (leader.x, leader.y)
            leash = {"follow": 260, "hold": 220, "charge": 750}[leader.order]
            if dist(u.x, u.y, *anchor) > leash:
                target = None
        elif leader is None and dist(u.x, u.y, *u.home) > 330:
            target = None

        if target:
            d = dist(u.x, u.y, target.x, target.y)
            if d <= reach:
                if u.cool <= 0:
                    self._strike(u, target)
            else:
                self._move_toward(u, target.x, target.y, speed, dt, reach - 4)
        elif leader and slot:
            if leader.order == "hold":
                sx = slot[0] - leader.x + leader.anchor[0]
                sy = slot[1] - leader.y + leader.anchor[1]
            else:
                sx, sy = slot
            far = dist(u.x, u.y, sx, sy) > 90
            self._move_toward(u, sx, sy, speed * (1.45 if far else 1.1), dt)
        else:
            self._move_toward(u, u.home[0], u.home[1], speed * 0.6, dt)

    def _separate(self):
        for u in list(self.units.values()):
            for o in self.near(u.x, u.y, 28):
                if o is u:
                    continue
                dx, dy = u.x - o.x, u.y - o.y
                d = math.hypot(dx, dy) or 0.1
                push = (28 - d) * 0.25
                if push > 0:
                    u.x += dx / d * push
                    u.y += dy / d * push

    def _update_general(self, g, dt):
        if not g.alive:
            g.dead_for -= dt
            if g.dead_for <= 0:
                self._respawn(g)
            return
        for k in g.skill_cd:
            g.skill_cd[k] = max(0.0, g.skill_cd[k] - dt)
        g.buff = max(0.0, g.buff - dt)
        g.dash = max(0.0, g.dash - dt)
        if g.bot:
            self._bot(g, dt)
        dx, dy = g.move
        if dx or dy:
            speed = C.UNITS["general"]["speed"] * (1.7 if g.dash > 0 else 1.0)
            if in_water(g.x, g.y):
                speed *= C.RIVER_SLOW
            g.x += dx * speed * dt
            g.y += dy * speed * dt
            length = math.hypot(dx, dy)
            hx = g.heading[0] * 0.8 + dx / length * 0.2
            hy = g.heading[1] * 0.8 + dy / length * 0.2
            n = math.hypot(hx, hy)
            g.heading = (hx / n, hy / n) if n > 0.05 else (dx / length, dy / length)
            g.face = octant(dx, dy)
        if g.attacking and g.cool <= 0:
            g.cool = C.UNITS["general"]["cd"]
            g.swing = 0.25
            victims = [u for u in self.near(g.x, g.y, C.UNITS["general"]["range"])
                       if u.faction != g.faction]
            if victims:
                victims.sort(key=lambda u: (u.kind != "general", dist(g.x, g.y, u.x, u.y)))   # 적장을 먼저 벤다
                g.face = octant(victims[0].x - g.x, victims[0].y - g.y)
                for u in victims[:3]:
                    self.damage(u, g.attack_power * (1.4 if g.buff > 0 else 1.0), g)
            self.events.append(["slash", g.x, g.y, g.face])
        # 전투에서 벗어나 있으면 서서히 회복
        if not self.nearest_enemy(g.x, g.y, g.faction, 200):
            g.hp = min(g.max_hp, g.hp + g.max_hp * 0.025 * dt)

    # ---------------------------------------------------------------- AI 무장
    def can_capture(self, faction, point):
        if not point.castle:
            return True
        if point.owner == faction:
            return True
        if self.clock < C.CASTLE_OPEN_SECONDS:
            return False
        return sum(1 for p in self.points if not p.castle and p.owner == faction) >= 2

    def _bot_goal(self, g):
        home = self.capital(g.faction)
        if g.hp < g.max_hp * 0.3:
            return home
        owned = [p for p in self.points if p.owner == g.faction]
        if len(g.army) < 8:
            if g.gold >= C.UNITS["spear"]["cost"] * C.RECRUIT_BATCH and owned:
                return min(owned, key=lambda p: dist(g.x, g.y, p.x, p.y))
            if len(g.army) < 3:
                return home
        threatened = [p for p in owned if p.capturer is not None and p.capturer != g.faction]
        if threatened:
            return min(threatened, key=lambda p: (not p.castle, dist(g.x, g.y, p.x, p.y)))
        targets = [p for p in self.points
                   if p.owner != g.faction and self.can_capture(g.faction, p)]
        if not targets:
            return home
        castles = [p for p in targets if p.castle]
        if castles:                 # 삼국이 견제하듯 가장 앞선 나라의 도성을 노린다
            return max(castles, key=lambda p: (self.score[p.home_of], -dist(g.x, g.y, p.x, p.y)))
        return next((p for p in targets if p.id == g.lane),
                    min(targets, key=lambda p: dist(g.x, g.y, p.x, p.y)))

    def _bot(self, g, dt):
        g.brain -= dt
        if g.brain > 0:
            return
        g.brain = random.uniform(0.25, 0.45)
        if g.goal is None or random.random() < 0.15:
            g.goal = self._bot_goal(g)
        if random.random() < 0.004:
            g.lane = random.choice(C.MIDDLE_IDS)
        goal = g.goal
        foe = self.nearest_enemy(g.x, g.y, g.faction, 380)
        g.attacking = False
        if len(g.army) < g.cap - 3 and g.gold >= 100:
            self.recruit(g.id, random.choice(["spear", "spear", "bow", "cav"]))

        if foe and g.hp > g.max_hp * 0.3:
            if g.order != "charge":
                self.set_order(g.id, "charge", shout=False)
            g.formation = "wedge" if len(g.army) >= 15 else "square"
            d = dist(g.x, g.y, foe.x, foe.y)
            if d < 65:
                g.move = (0.0, 0.0)
                g.attacking = True
            elif d > 110 and len(g.army) > 4:
                g.move = ((foe.x - g.x) / d * 0.6, (foe.y - g.y) / d * 0.6)
            else:
                g.move = ((foe.x - g.x) / d, (foe.y - g.y) / d)
                g.attacking = d < 90
            close = [u for u in self.near(g.x, g.y, 140) if u.faction != g.faction]
            crowd = len(close)
            rival = any(u.kind == "general" for u in close)
            if rival or crowd >= 4:
                self.use_skill(g.id, "q")
            if d > 180 and foe.kind == "general":
                self.use_skill(g.id, "r")          # 적장을 보면 말을 달려 덤빈다
            if crowd >= 2 and len(g.army) >= 8:
                self.use_skill(g.id, "e")
            return

        if g.order != "follow":
            g.order = "follow"
        g.formation = "square"
        if dist(g.x, g.y, goal.x, goal.y) <= 70:
            g.move = (0.0, 0.0)
            g.goal = None
            return
        tx, ty = goal.x, goal.y
        # 목적지로 가는 길을 강이 막으면 다리를 경유한다
        for river in C.RIVERS:
            if segments_cross((g.x, g.y), (goal.x, goal.y), river["a"], river["b"]):
                (mx, my), (nx, ny), (ax, ay) = river["mid"], river["n"], river["t"]
                side = 1 if (g.x - mx) * nx + (g.y - my) * ny > 0 else -1
                lined_up = abs((g.x - mx) * ax + (g.y - my) * ay) < C.BRIDGE_HALF_W * 0.6
                step = -side * 110 if lined_up else side * 90
                tx, ty = mx + nx * step, my + ny * step
                break
        d = dist(g.x, g.y, tx, ty) or 1.0
        g.move = ((tx - g.x) / d * 0.62, (ty - g.y) / d * 0.62)

    # ---------------------------------------------------------------- 거점
    def _update_points(self, dt):
        for p in self.points:
            weight = {}
            for u in self.near(p.x, p.y, p.radius):
                weight[u.faction] = weight.get(u.faction, 0) + (5 if u.kind == "general" else 1)
            defenders = weight.get(p.owner, 0)
            attackers = [(w, f) for f, w in weight.items()
                         if f != p.owner and f != C.YELLOW and self.can_capture(f, p)]
            attackers.sort(reverse=True)
            best = attackers[0] if attackers else None
            rival = attackers[1][0] if len(attackers) > 1 else 0
            if best and best[0] > max(defenders, rival):
                w, faction = best
                if p.capturer != faction:
                    if p.capturer is None or p.progress <= 0:
                        p.capturer, p.progress = faction, 0.0
                        if p.owner != C.YELLOW:
                            self.announce(f"{josa(p.name, '이', '가')} 공격받고 있다!", p.owner)
                rate = min(12, w - max(defenders, rival)) * 0.011 * (0.3 if p.castle else 1.0)
                if p.capturer == faction:
                    p.progress += rate * dt
                else:
                    p.progress -= rate * dt
                if p.progress >= 1.0:
                    self._capture(p, faction)
            elif p.capturer is not None and not (best and best[0] > 0):
                p.progress -= 0.08 * dt
                if p.progress <= 0:
                    p.capturer, p.progress = None, 0.0

            # 본성의 망루는 침입자를 쏜다
            if p.castle:
                p.tower_cool -= dt
                if p.tower_cool <= 0:
                    foe = self.nearest_enemy(p.x, p.y, p.owner, p.radius + 90)
                    if foe:
                        p.tower_cool = 0.6
                        self.events.append(["arrow", p.x, p.y - 90, foe.x, foe.y])
                        self.damage(foe, 20, None)
            # 점령한 거점은 수비병이 다시 모인다
            if p.owner != C.YELLOW and p.capturer is None:
                p.spawn_cool -= dt
                if p.spawn_cool <= 0:
                    p.spawn_cool = 7.0
                    guards = sum(1 for u in self.units.values()
                                 if u.owner is None and getattr(u, "post", None) == p.id)
                    if guards < (12 if p.castle else 6):
                        self._spawn_guard(p, random.choice(["spear", "bow"]))

    def _capture(self, p, faction):
        p.owner = faction
        p.capturer, p.progress = None, 0.0
        for u in list(self.units.values()):
            if u.owner is None and getattr(u, "post", None) == p.id:
                u.post = None
        for g in self.generals.values():
            g.goal = None
            if g.alive and g.faction == faction and dist(g.x, g.y, p.x, p.y) < p.radius + 150:
                self._reward(g, 80, 100)
        self.announce(f"{josa(C.FACTION_NAMES[faction], '이', '가')} {josa(p.name, '을', '를')} 점령했다!", faction)
        self.events.append(["capture", p.x, p.y, faction, p.name])
        if p.castle:
            self._win(faction, "적의 본성 함락")

    def _win(self, faction, reason):
        if self.winner is not None:
            return
        self.winner = faction
        self.reset_timer = C.RESET_SECONDS
        self.events.append(["victory", faction, reason])
        self.announce(f"{C.FACTION_NAMES[faction]} 대승! ({reason})", faction)

    # ---------------------------------------------------------------- 진행
    def step(self, dt=1.0 / C.TICK_RATE):
        self.time += dt
        if self.winner is not None:
            self.reset_timer -= dt
            if self.reset_timer <= 0:
                self.new_round()
                self.announce(f"제{self.round}차 전투가 시작된다!")
            return

        self.clock += dt
        self._rebuild_grid()
        for u in list(self.all_units()):
            u.cool -= dt
            u.swing = max(0.0, u.swing - dt)
        for g in random.sample(list(self.generals.values()), len(self.generals)):
            self._update_general(g, dt)

        slots = {}
        for g in self.generals.values():
            # 창병이 앞, 기병이 가운데, 궁병이 뒤에 선다
            rank = {"spear": 0, "cav": 1, "bow": 2}
            army = sorted((self.units[i] for i in g.army if i in self.units),
                          key=lambda u: (rank[u.kind], u.id))
            for i, u in enumerate(army):
                slots[u.id] = self._formation_slot(g, i, len(army), u.kind)
        for u in random.sample(list(self.units.values()), len(self.units)):   # 선공이 한쪽에 몰리지 않게 섞는다
            if u.alive:
                self._update_soldier(u, dt, slots.get(u.id))
        self._separate()

        for u in self.all_units():
            u.x = min(C.MAP_W - 20, max(20, u.x))
            u.y = min(C.MAP_H - 20, max(20, u.y))

        self._update_points(dt)
        for faction in C.FACTIONS:
            held = sum(1 for p in self.points if not p.castle and p.owner == faction)
            self.score[faction] += held * dt
            for g in self.generals.values():
                if g.faction == faction:
                    g.gold += (2.0 + held * 1.5) * dt
        top = max(self.score)
        leaders = [f for f in C.FACTIONS if self.score[f] == top]
        if top >= C.WAR_SCORE_TO_WIN:
            self._win(leaders[0], "천하의 대세 장악")
        elif self.clock >= C.MATCH_SECONDS and len(leaders) == 1:
            self._win(leaders[0], "해가 저물어 점수로 판정")     # 동점이면 승부가 날 때까지
    # ---------------------------------------------------------------- 스냅샷
    def pop_events(self):
        events, self.events = self.events, []
        return events

    def snapshot(self, viewer_id, events):
        """viewer_id 무장의 시야에 맞춘 상태를 JSON 직렬화 가능한 dict로 만든다."""
        me = self.generals.get(viewer_id)
        cx, cy = (me.x, me.y) if me else (C.MAP_W / 2, C.MAP_H / 2)
        r = C.VIEW_RADIUS

        def visible(x, y):
            return abs(x - cx) < r and abs(y - cy) < r

        units = [[u.id, C.KINDS.index(u.kind), u.faction, round(u.x), round(u.y),
                  max(0, int(100 * u.hp / u.max_hp)), u.face, int(u.swing > 0)]
                 for u in self.units.values() if u.alive and visible(u.x, u.y)]
        generals = [{"id": g.id, "n": g.name, "f": g.faction, "x": round(g.x), "y": round(g.y),
                     "hp": max(0, int(100 * g.hp / g.max_hp)), "lv": g.level, "face": g.face,
                     "sw": int(g.swing > 0), "alive": g.alive, "buff": int(g.buff > 0),
                     "k": g.kills, "bot": g.bot, "army": len(g.army)}
                    for g in self.generals.values()]
        local = []
        for e in events:
            kind = e[0]
            if kind in ("msg", "victory", "chat", "capture"):
                local.append(e)
            elif kind == "skill":
                if visible(e[2], e[3]):
                    local.append(e)
            elif visible(e[1], e[2]):
                local.append(e)

        state = {
            "t": "state", "time": round(self.time, 2), "round": self.round,
            "u": units, "g": generals, "ev": local,
            "p": [{"id": p.id, "owner": p.owner, "cap": p.capturer,
                   "prog": round(p.progress, 3), "open": [self.can_capture(f, p) for f in C.FACTIONS]}
                  for p in self.points],
            "score": [int(s) for s in self.score],
            "left": int(max(0, C.MATCH_SECONDS - self.clock)),
            "winner": self.winner, "reset": round(max(0.0, self.reset_timer), 1),
        }
        if me:
            army = {"spear": 0, "bow": 0, "cav": 0}
            for uid in me.army:
                if uid in self.units:
                    army[self.units[uid].kind] += 1
            state["me"] = {
                "id": me.id, "hp": int(max(0, me.hp)), "max_hp": int(me.max_hp),
                "lv": me.level, "xp": me.xp, "next": me.next_xp, "gold": int(me.gold),
                "army": army, "cap": me.cap, "order": me.order, "form": me.formation,
                "cd": {k: round(v, 1) for k, v in me.skill_cd.items()},
                "dead": round(max(0.0, me.dead_for), 1), "kills": me.kills,
            }
        return state
