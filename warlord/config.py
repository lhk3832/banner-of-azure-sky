"""게임 전체에서 공유하는 수치. 밸런스를 바꾸려면 이 파일만 고치면 된다.

설정의 배경 설명은 docs/ 폴더의 문서를 본다. 수치를 바꾸면 docs/게임설정.md 도 함께 고친다.
"""

import math

PORT = 5577
TICK_RATE = 20
MAP_W, MAP_H = 4200, 3300
CENTER = (2100, 1900)

SHU, WEI, WU, YELLOW = 0, 1, 2, 3
FACTIONS = (SHU, WEI, WU)
FACTION_NAMES = ["촉", "위", "오", "황건적"]
FACTION_HANJA = ["蜀", "魏", "吳", "黃"]
FACTION_COLORS = [(64, 164, 92), (66, 112, 210), (214, 68, 58), (232, 186, 48)]
FACTION_LORDS = ["한중왕 유비", "승상 조조", "토로장군 손권", ""]
FACTION_ADVISORS = ["제갈량", "곽가", "노숙"]
FACTION_MOTTOS = ["한 황실을 다시 일으키자", "난세를 힘으로 평정하라", "강동의 기상을 떨치자"]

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
    "square": {"name": "방원진", "desc": "방어 +25%, 이동 -10%", "atk": 1.0, "def": 0.75, "speed": 0.9},
    "line": {"name": "학익진", "desc": "넓게 포위, 궁병 사거리 +15%", "atk": 1.0, "def": 1.0, "speed": 1.0},
    "wedge": {"name": "추행진", "desc": "공격 +20%, 방어 -10%", "atk": 1.2, "def": 1.1, "speed": 1.08},
}

SKILLS = {
    "q": {"name": "선풍참", "cd": 7.0},
    "e": {"name": "고무", "cd": 20.0},
    "r": {"name": "질주", "cd": 12.0},
}

BASE_ARMY_CAP = 20
ARMY_CAP_PER_LEVEL = 3
MAX_ARMY_CAP = 40
RECRUIT_BATCH = 5
RECRUIT_RADIUS = 280

# (아이디, 이름, x, y, 반경, 처음 주인, 본성 여부)
POINTS = [
    ("shu_capital", "성도", 758, 2675, 230, SHU, True),
    ("wei_capital", "허창", 2100, 350, 230, WEI, True),
    ("wu_capital", "건업", 3442, 2675, 230, WU, True),
    ("hanzhong", "한중", 1321, 1450, 190, YELLOW, False),
    ("hefei", "합비", 2879, 1450, 190, YELLOW, False),
    ("jingzhou", "형주", 2100, 2800, 190, YELLOW, False),
    ("luoyang", "낙양", 2100, 1900, 220, YELLOW, False),
]
MIDDLE_IDS = [p[0] for p in POINTS if not p[6]]

RIVER_HALF_W = 55
BRIDGE_HALF_W = 80
RIVER_SLOW = 0.55
RIVER_HALF_LEN = 440
RIVER_RADIUS = 800


def _river(name, angle):
    """중앙에서 angle 방향(본성 쪽)으로 RIVER_RADIUS 떨어진 곳에 가로놓인 강."""
    nx, ny = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    mx, my = CENTER[0] + nx * RIVER_RADIUS, CENTER[1] + ny * RIVER_RADIUS
    tx, ty = -ny, nx
    return {"name": name, "mid": (mx, my), "n": (nx, ny), "t": (tx, ty),
            "a": (mx - tx * RIVER_HALF_LEN, my - ty * RIVER_HALF_LEN),
            "b": (mx + tx * RIVER_HALF_LEN, my + ty * RIVER_HALF_LEN)}


# 각 강의 한가운데에 다리가 하나 있다. 강의 양 끝으로 돌아갈 수도 있다.
RIVERS = [_river("가릉강", 150), _river("황하", -90), _river("장강", 30)]

# AI 장수(적장)는 맹장이다: 체력·공격 배율, 병사에게 받는 피해 배율
AI_GENERAL_HP = 2.6
AI_GENERAL_ATK = 1.7
AI_GENERAL_ARMOR = 0.6

GENERALS_PER_SIDE = 3      # 사람이 모자라면 AI 무장이 채운다
MAX_PLAYERS = 40
WAR_SCORE_TO_WIN = 1200    # 중간 거점 하나당 초당 1점
MATCH_SECONDS = 20 * 60    # 제한 시간이 지나면 점수가 가장 높은 쪽 승리
CASTLE_OPEN_SECONDS = 180  # 개전 직후의 본성 기습을 막는 시간
RESPAWN_SECONDS = 8
RESET_SECONDS = 15
VIEW_RADIUS = 1100         # 서버가 병사 정보를 보내 주는 범위

BOT_NAMES = [["관우", "장비", "조운", "마초", "황충"],
             ["하후돈", "장료", "허저", "서황", "하후연"],
             ["주유", "감녕", "태사자", "여몽", "황개"]]
