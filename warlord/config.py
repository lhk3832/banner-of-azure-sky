"""게임 규칙 수치. 서버와 클라이언트가 함께 쓴다. (docs/게임설정.md 와 함께 고친다)"""

import math

PORT = 5577
TICK_RATE = 10
MAX_LINE = 8192

# ---------------------------------------------------------------- 나라
SHU, WEI, WU, NEUTRAL = 0, 1, 2, 3
FACTIONS = (SHU, WEI, WU)
FACTION_NAMES = ["촉", "위", "오", "황건적"]
FACTION_HANJA = ["蜀", "魏", "吳", "黃"]
FACTION_COLORS = [(64, 168, 92), (70, 116, 208), (206, 68, 54), (208, 164, 48)]
FACTION_LORDS = ["한중왕 유비", "승상 조조", "토로장군 손권", ""]
FACTION_MOTTOS = ["한 황실을 다시 일으키자", "난세를 힘으로 평정하라", "강동의 기상을 떨치자", ""]
FACTION_ADVISORS = ["제갈량", "곽가", "노숙"]
LORD_NAMES = ["유비", "조조", "손권"]

# ---------------------------------------------------------------- 장수: 이름, 무력, 통솔, 병종
GENERALS = [
    [("관우", 97, 95, "spear"), ("장비", 98, 85, "spear"), ("조운", 96, 91, "cav"),
     ("마초", 97, 88, "cav"), ("황충", 93, 86, "bow")],
    [("하후돈", 94, 91, "cav"), ("장료", 95, 95, "cav"), ("허저", 98, 78, "spear"),
     ("서황", 93, 90, "spear"), ("하후연", 94, 86, "bow")],
    [("주유", 90, 97, "bow"), ("감녕", 97, 88, "spear"), ("태사자", 96, 87, "cav"),
     ("여몽", 94, 93, "cav"), ("황개", 92, 87, "spear")],
]
KIND_NAMES = {"spear": "창병", "bow": "궁병", "cav": "기병"}
KINDS = ("spear", "bow", "cav")
COUNTER = {"spear": "cav", "cav": "bow", "bow": "spear"}     # 왼쪽이 오른쪽에 강하다
COUNTER_BONUS = 1.3
SPEED = {"spear": 52.0, "bow": 52.0, "cav": 74.0}

# ---------------------------------------------------------------- 전투
TROOPS_BASE = 3000          # 최대 병력 = TROOPS_BASE + 통솔 x TROOPS_PER_LEAD
TROOPS_PER_LEAD = 20
ATTACK_BASE = 60.0          # 초당 피해 = (ATTACK_BASE + 병력 x ATTACK_PER_TROOP) x 무력 보정
ATTACK_PER_TROOP = 0.022
ENGAGE_RANGE = 120.0
CITY_RANGE = 170.0
# 적장(사람이 맡지 않은 나라의 장수)은 훨씬 강하다
ENEMY_ATK = 1.4
ENEMY_DEF = 0.72            # 받는 피해 배율

# ---------------------------------------------------------------- 성
HQ_GARRISON = 18000
TOWN_GARRISON = 2600
CAPTURED_GARRISON = 1200
GARRISON_REGEN = 12.0       # 초당
HQ_FIRE = 170.0             # 성이 공격자에게 주는 초당 피해
TOWN_FIRE = 70.0
WALL_DEF = 0.65             # 성 안의 부대가 받는 피해 배율

# ---------------------------------------------------------------- 군량과 징병
START_FOOD = 8000
HQ_INCOME = 30.0
TOWN_INCOME = 18.0
REFILL_RATE = 260.0         # 아군 성에서 초당 채우는 병력 (병력 1 = 군량 1)

HQ_OPEN_SECONDS = 240       # AI 는 이 시간 전에는 본거지를 치지 않는다
MATCH_SECONDS = 1800
RESET_SECONDS = 20

# ---------------------------------------------------------------- 지도 (육각 칸)
HEX = 60.0
COLS, ROWS = 28, 28
HEX_W = math.sqrt(3) * HEX
MAP_W = HEX_W * (COLS + 0.5)
MAP_H = HEX * (1.5 * ROWS + 0.5)
TERRITORY = 3               # 성에서 이 칸 수까지가 그 나라 땅

# 지도는 세 나라가 똑같은 조건이 되도록 가운데를 중심으로 120도씩 돌려 놓은 모양이다
CENTER = (MAP_W / 2, MAP_H / 2)
SECTOR_ANGLES = (150, -90, 30)          # 촉(남서), 위(북), 오(남동)


def around(radius, angle):
    """가운데에서 angle 방향으로 radius 떨어진 점."""
    return (CENTER[0] + radius * math.cos(math.radians(angle)),
            CENTER[1] + radius * math.sin(math.radians(angle)))


def _cell(point):
    x, y = point
    row = max(0, min(ROWS - 1, round((y / HEX - 1) / 1.5)))
    col = max(0, min(COLS - 1, round((x - HEX_W / 2) / HEX_W - 0.5 * (row & 1))))
    return col, row


def _city(ident, name, radius, angle, owner=NEUTRAL, hq=False):
    return (ident, name, *_cell(around(radius, angle)), owner, hq)


# id, 이름, 열, 행, 첫 주인, 본거지 여부
CITIES = [
    _city("chengdu", "성도", 1080, 150, SHU, True),
    _city("xuchang", "허창", 1080, -90, WEI, True),
    _city("jianye", "건업", 1080, 30, WU, True),
    _city("hanzhong", "한중", 920, 195),
    _city("changsha", "장사", 920, 105),
    _city("changan", "장안", 920, -135),
    _city("shouchun", "수춘", 920, -45),
    _city("hefei", "합비", 920, -15),
    _city("jingzhou", "형주", 920, 75),
    _city("luoyang", "낙양", 0, 0),
]
# 본거지와 낙양 사이의 강. 한가운데에 다리가 있고, 양 끝으로 돌아갈 수도 있다
RIVERS = [("가릉강", 150), ("황하", -90), ("장강", 30)]
RIVER_RADIUS = 560
RIVER_HALF_LEN = 380
BRIDGE_HALF = 85
