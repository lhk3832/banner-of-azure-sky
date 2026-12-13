"""게임 규칙 수치. 서버와 클라이언트가 함께 쓴다. (docs/게임설정.md 와 함께 고친다)"""

PORT = 5577
TICK_RATE = 10
MAX_LINE = 8192

# ---------------------------------------------------------------- 나라
SHU, WEI, WU, NEUTRAL = 0, 1, 2, 3
FACTIONS = (SHU, WEI, WU)                       # 플레이어가 고를 수 있는 나라
FACTION_NAMES = ["촉", "위", "오", "황건적"]
FACTION_HANJA = ["蜀", "魏", "吳", "黃"]
FACTION_COLORS = [(62, 160, 90), (66, 110, 200), (200, 66, 52), (214, 166, 46)]
FACTION_LORDS = ["한중왕 유비", "승상 조조", "토로장군 손권", "천공장군 장각"]
FACTION_MOTTOS = ["한 황실을 다시 일으키자", "난세를 힘으로 평정하라", "강동의 기상을 떨치자"]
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
    [("장각", 90, 96, "bow"), ("장보", 88, 82, "spear"), ("장량", 89, 80, "cav")],
]
# 이름난 적장이 모두 쓰러진 나라를 대신 지키는 이름 없는 장수
DEPUTIES = [("부장 갑", 80, 70, "spear"), ("부장 을", 80, 70, "cav")]
MIN_DEFENDERS = 2
KIND_NAMES = {"spear": "창병", "bow": "궁병", "cav": "기병"}
KINDS = ("spear", "bow", "cav")
COUNTER = {"spear": "cav", "cav": "bow", "bow": "spear"}     # 왼쪽이 오른쪽에 강하다
COUNTER_BONUS = 1.3

# ---------------------------------------------------------------- 전쟁
# hq: 나라별 본진 이름, forts: (아군 쪽 성, 가운데 성, 적 쪽 성), foes: 적으로 나올 때의 장수
# spot: 전쟁 지도(640x360)의 자리
WARS = {
    "yellow": dict(
        name="황건적 토벌", year=184, sides=(SHU, WEI, WU), foe=NEUTRAL, theme="plain", level=1,
        spot=(292, 92),
        story="누런 두건의 무리가 고을을 불태우고 있습니다. 첫 공을 세울 때입니다.",
        hq={NEUTRAL: "광종", SHU: "탁현", WEI: "영천", WU: "하비"}, forts=("거록", "곡양", "업성"),
        foes={NEUTRAL: ("장각", "장보", "장량")}),
    "bowang": dict(
        name="박망파 전투", year=202, sides=(SHU, WEI), theme="forest", level=2, spot=(262, 160),
        story="신야의 북쪽, 우거진 비탈. 북방의 대군이 남쪽을 엿보고 있습니다.",
        hq={SHU: "신야", WEI: "완성"}, forts=("박망", "섭현", "엽성"),
        foes={SHU: ("관우", "장비", "조운", "황충"), WEI: ("하후돈", "서황", "하후연", "장료")}),
    "chibi": dict(
        name="적벽 대전", year=208, sides=(WU, WEI), theme="river", level=3, spot=(330, 224),
        story="장강을 뒤덮은 북방의 함대. 강동의 운명이 이 한 싸움에 달렸습니다.",
        hq={WU: "적벽", WEI: "오림"}, forts=("하구", "화용", "강릉"),
        foes={WU: ("주유", "감녕", "태사자", "황개", "여몽"), WEI: ("하후돈", "장료", "허저", "서황", "하후연")}),
    "hefei": dict(
        name="합비 공방전", year=215, sides=(WU, WEI), theme="river", level=3, spot=(388, 178),
        story="합비의 성문 앞. 한 번 넘으면 회남이 열리지만, 지키는 장수가 사납습니다.",
        hq={WU: "유수", WEI: "합비"}, forts=("환성", "소요진", "수춘"),
        foes={WU: ("주유", "감녕", "태사자", "여몽", "황개"), WEI: ("장료", "하후돈", "허저", "서황", "하후연")}),
    "hanzhong": dict(
        name="한중 공방전", year=219, sides=(SHU, WEI), theme="mountain", level=3, spot=(176, 140),
        story="험한 산줄기가 가로막은 한중 땅. 정군산을 차지하는 쪽이 이깁니다.",
        hq={SHU: "양평관", WEI: "남정"}, forts=("정군산", "미창산", "양평"),
        foes={SHU: ("관우", "황충", "마초", "장비", "조운"), WEI: ("하후연", "서황", "하후돈", "장료", "허저")}),
    "jingzhou": dict(
        name="형주 쟁탈전", year=219, sides=(SHU, WU), theme="river", level=2, spot=(246, 222),
        story="천하의 허리 형주. 동맹의 약속은 이미 강물에 흘러갔습니다.",
        hq={SHU: "강릉", WU: "육구"}, forts=("공안", "맥성", "장사"),
        foes={SHU: ("관우", "장비", "마초", "조운"), WU: ("여몽", "감녕", "주유", "태사자")}),
    "yiling": dict(
        name="이릉 대전", year=222, sides=(SHU, WU), theme="forest", level=3, spot=(206, 206),
        story="장강 기슭 칠백 리에 진영이 늘어섰습니다. 숲 속의 불길을 조심하십시오.",
        hq={SHU: "백제성", WU: "이도"}, forts=("무협", "효정", "이릉"),
        foes={SHU: ("장비", "조운", "황충", "마초", "관우"), WU: ("여몽", "주유", "태사자", "황개", "감녕")}),
}
# 적장 보정: 난이도 -> (공격 배율, 받는 피해 배율, 적이 본진을 치러 나서는 시각(초))
LEVELS = {1: (1.0, 1.0, 300), 2: (1.15, 0.85, 200), 3: (1.3, 0.78, 150)}


def wars_for(faction):
    return [key for key, war in WARS.items() if faction in war["sides"]]


def foe_of(war_id, faction):
    """이 전쟁에서 faction 의 상대 나라."""
    war = WARS[war_id]
    if "foe" in war:
        return war["foe"]
    return next(f for f in war["sides"] if f != faction)


# ---------------------------------------------------------------- 전장 (칸 16px)
TILE = 16
COLS, ROWS = 80, 48
MAP_W, MAP_H = COLS * TILE, ROWS * TILE
# 본진과 성의 칸: 지도 가운데를 중심으로 서로 마주 본다
HQ_CELLS = ((10, 39), (69, 8))                  # 아군(왼쪽 아래), 적(오른쪽 위)
FORT_CELLS = ((19, 17), (40, 24), (60, 30))     # 아군 쪽, 가운데, 적 쪽

SPEED = {"spear": 30.0, "bow": 30.0, "cav": 44.0}
FOREST_SLOW = 0.6
ENGAGE_RANGE = 40.0
CITY_RANGE = 66.0
HOME_RANGE = 56.0           # 아군 성 안으로 보는 거리

TROOPS_BASE = 3000          # 최대 병력 = TROOPS_BASE + 통솔 x TROOPS_PER_LEAD
TROOPS_PER_LEAD = 20
ATTACK_BASE = 60.0          # 초당 피해 = (ATTACK_BASE + 병력 x ATTACK_PER_TROOP) x 무력 보정
ATTACK_PER_TROOP = 0.022

HQ_GARRISON = 18000
FORT_GARRISON = 2600
CAPTURED_GARRISON = 1200
GARRISON_REGEN = 12.0       # 초당
HQ_FIRE = 220.0             # 성이 공격자에게 주는 초당 피해
FORT_FIRE = 70.0
WALL_DEF = 0.65             # 성 안의 부대가 받는 피해 배율

START_FOOD = 6000
HQ_INCOME = 30.0
FORT_INCOME = 18.0
REFILL_RATE = 260.0         # 아군 성에서 초당 채우는 병력 (병력 1 = 군량 1)
RETREAT_AT = 0.4            # AI 는 병력이 이 비율 아래면 물러난다

MATCH_SECONDS = 900
