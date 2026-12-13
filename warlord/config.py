"""게임 전체에서 공유하는 수치. 밸런스를 바꾸려면 이 파일만 고치면 된다."""

PORT = 5577
TICK_RATE = 20
MAP_W, MAP_H = 4000, 2600

BLUE, RED, BANDIT = 0, 1, 2
FACTION_NAMES = ["청룡군", "적호군", "산적"]
FACTION_COLORS = [(52, 108, 196), (190, 56, 48), (120, 104, 72)]

# 병종 상성: 창병 > 기병 > 궁병 > 창병
UNITS = {
    "spear": {"name": "창병", "hp": 95, "atk": 10, "range": 34, "speed": 112, "cd": 1.0,
              "cost": 20, "bonus": {"cav": 1.8}},
    "bow": {"name": "궁병", "hp": 58, "atk": 8, "range": 230, "speed": 108, "cd": 1.6,
            "cost": 30, "bonus": {"spear": 1.5}},
    "cav": {"name": "기병", "hp": 120, "atk": 13, "range": 36, "speed": 185, "cd": 1.1,
            "cost": 45, "bonus": {"bow": 1.8}},
    "general": {"name": "무장", "hp": 650, "atk": 34, "range": 70, "speed": 190, "cd": 0.55,
                "cost": 0, "bonus": {}},
}
KINDS = ["spear", "bow", "cav", "general"]

ORDERS = {"follow": "따르라", "charge": "돌격", "hold": "사수"}
FORMATIONS = {
    "square": {"name": "방진", "desc": "방어 +25%, 이동 -10%", "atk": 1.0, "def": 0.75, "speed": 0.9},
    "line": {"name": "학익진", "desc": "넓게 포위, 궁병 사거리 +15%", "atk": 1.0, "def": 1.0, "speed": 1.0},
    "wedge": {"name": "추행진", "desc": "공격 +20%, 방어 -10%", "atk": 1.2, "def": 1.1, "speed": 1.08},
}

SKILLS = {
    "q": {"name": "회전참", "cd": 7.0},
    "e": {"name": "함성", "cd": 20.0},
    "r": {"name": "질풍", "cd": 12.0},
}

BASE_ARMY_CAP = 20
ARMY_CAP_PER_LEVEL = 3
MAX_ARMY_CAP = 40
RECRUIT_BATCH = 5
RECRUIT_RADIUS = 280

# (아이디, 이름, x, y, 반경, 처음 주인, 본성 여부)
POINTS = [
    ("blue_castle", "청룡 본성", 380, 1300, 230, BLUE, True),
    ("north", "북문관", 2000, 520, 190, BANDIT, False),
    ("center", "중원성", 2000, 1300, 210, BANDIT, False),
    ("south", "남강진", 2000, 2080, 190, BANDIT, False),
    ("red_castle", "적호 본성", 3620, 1300, 230, RED, True),
]

RIVERS_X = [1330, 2670]
RIVER_HALF_W = 55
BRIDGES_Y = [520, 1300, 2080]
BRIDGE_HALF_H = 80
RIVER_SLOW = 0.55

GENERALS_PER_SIDE = 4      # 사람이 모자라면 AI 무장이 채운다
MAX_PLAYERS = 40
WAR_SCORE_TO_WIN = 1200   # 중간 거점 하나당 초당 1점
MATCH_SECONDS = 20 * 60    # 제한 시간이 지나면 점수가 높은 쪽 승리
CASTLE_OPEN_SECONDS = 180  # 개전 직후의 본성 기습을 막는 시간
RESPAWN_SECONDS = 8
RESET_SECONDS = 15
VIEW_RADIUS = 1100         # 서버가 병사 정보를 보내 주는 범위

BOT_NAMES = [["한무결", "서청람", "윤가온", "백도현", "차은설"],
             ["마철산", "흑운비", "곽염", "독고진", "염화련"]]
