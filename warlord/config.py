"""게임 규칙 수치. 서버와 클라이언트가 함께 쓴다. (docs/게임설정.md 와 함께 고친다)"""

PORT = 5577
TICK_RATE = 10
MAX_LINE = 8192

# ---------------------------------------------------------------- 나라
SHU, WEI, WU, YELLOW, YUAN, WUHUAN, SHANYUE, HUANGZU, FREE = range(9)    # FREE 는 주인 없는 성
FACTIONS = (SHU, WEI, WU)                       # 플레이어가 고를 수 있는 나라
FACTION_NAMES = ["촉", "위", "오", "황건적", "원씨", "오환", "산월", "황조군", "빈 성"]
FACTION_HANJA = ["蜀", "魏", "吳", "黃", "袁", "烏", "越", "祖", ""]
FACTION_COLORS = [(62, 160, 90), (66, 110, 200), (200, 66, 52), (214, 166, 46), (142, 90, 176), (156, 116, 80),
                  (52, 150, 150), (206, 110, 60), (132, 130, 124)]
FACTION_LORDS = ["한중왕 유비", "승상 조조", "토로장군 손권", "천공장군 장각", "원상", "선우 답돈", "팽호", "강하태수 황조", ""]
FACTION_MOTTOS = ["한 황실을 다시 일으키자", "난세를 힘으로 평정하라", "강동의 기상을 떨치자"]
FACTION_ADVISORS = ["제갈량", "곽가", "노숙"]
LORD_NAMES = ["유비", "조조", "손권"]

# ---------------------------------------------------------------- 장수: 이름, 무력, 통솔, 병종
GENERALS = [
    [("관우", 97, 95, "spear"), ("장비", 98, 85, "spear"), ("조운", 96, 91, "cav"), ("마초", 97, 88, "cav"),
     ("황충", 93, 86, "bow"), ("위연", 93, 86, "spear"), ("관평", 87, 84, "cav"), ("주창", 88, 80, "bow")],
    [("하후돈", 94, 91, "cav"), ("장료", 95, 95, "cav"), ("허저", 98, 78, "spear"), ("서황", 93, 90, "spear"),
     ("하후연", 94, 86, "bow"), ("조인", 90, 93, "spear"), ("악진", 89, 85, "cav"), ("우금", 87, 90, "bow")],
    [("주유", 90, 97, "bow"), ("감녕", 97, 88, "spear"), ("태사자", 96, 87, "cav"), ("여몽", 94, 93, "cav"),
     ("황개", 92, 87, "spear"), ("정보", 88, 90, "spear"), ("한당", 89, 84, "bow"), ("능통", 91, 83, "cav")],
    [("장각", 90, 96, "bow"), ("장보", 88, 82, "spear"), ("장량", 89, 80, "cav"), ("관해", 88, 76, "cav"),
     ("파재", 84, 80, "spear"), ("장만성", 85, 82, "bow")],
    [("원상", 83, 80, "bow"), ("원담", 82, 80, "cav"), ("고간", 84, 81, "spear"), ("심배", 74, 88, "bow"),
     ("순우경", 82, 78, "spear"), ("원희", 78, 76, "cav")],
    [("답돈", 92, 86, "cav"), ("누반", 84, 80, "cav"), ("소복연", 82, 78, "bow"), ("난루", 83, 76, "spear"),
     ("원희", 78, 76, "spear"), ("원상", 83, 80, "bow")],
    [("팽호", 85, 80, "spear"), ("비잔", 83, 78, "bow"), ("조랑", 87, 80, "cav"), ("엄백호", 82, 78, "spear"),
     ("마둔", 84, 76, "spear"), ("보둔", 82, 77, "bow")],
    [("황조", 83, 86, "bow"), ("진취", 86, 78, "cav"), ("장석", 84, 77, "spear"), ("등룡", 85, 75, "cav"),
     ("소비", 81, 82, "spear")],
    [],
]
# 이름난 적장이 모자란 나라를 대신 지키는 이름 없는 장수
DEPUTIES = [("부장 갑", 82, 72, "spear"), ("부장 을", 82, 72, "cav"), ("부장 병", 80, 70, "bow"),
            ("부장 정", 80, 70, "spear"), ("부장 무", 80, 70, "cav")]
MIN_DEFENDERS = 5
KIND_NAMES = {"spear": "창병", "bow": "궁병", "cav": "기병"}
KINDS = ("spear", "bow", "cav")
COUNTER = {"spear": "cav", "cav": "bow", "bow": "spear"}     # 왼쪽이 오른쪽에 강하다
COUNTER_BONUS = 1.3

# ---------------------------------------------------------------- 전쟁 (적힌 순서가 이야기의 순서)
# against: 나라별 상대, hq: 나라별 본진 이름, forts: FORT_IDS 순서의 성 이름, foes: 적으로 나올 때의 장수
# extra: 적벽 뒤에 열리는 외전, spot: 전쟁 지도(640x360)의 자리, stars: 보여 줄 난이도(없으면 level)
# weary: 적으로 나올 때 병력이 줄어드는 나라와 비율
_ALL = (SHU, WEI, WU)
WARS = {
    "yellow": dict(
        name="황건적 토벌", year=184, sides=_ALL, against={SHU: YELLOW, WEI: YELLOW, WU: YELLOW},
        theme="plain", level=1, spot=(250, 82),
        story="누런 두건의 무리가 고을을 불태우고 있습니다. 첫 공을 세울 때입니다.",
        hq={YELLOW: "광종", SHU: "탁현", WEI: "영천", WU: "하비"},
        forts=("거록", "곡양", "업성", "광평", "청하", "한단", "영도"),
        foes={YELLOW: ("장각", "장보", "장량", "관해", "파재", "장만성")}),
    "bowang": dict(
        name="박망파 전투", year=202, sides=(SHU, WEI), theme="forest", level=2, spot=(232, 138),
        story="신야의 북쪽, 우거진 비탈. 북방의 대군이 남쪽을 엿보고 있습니다.",
        hq={SHU: "신야", WEI: "완성"}, forts=("박망", "육양", "무음", "박망파", "섭현", "엽성", "노양"),
        foes={SHU: ("관우", "장비", "조운", "황충", "위연", "관평"),
              WEI: ("하후돈", "서황", "하후연", "장료", "우금", "악진")}),
    "yeoyang": dict(
        name="여양 전투", year=203, sides=(WEI,), against={WEI: YUAN}, theme="autumn", level=2, spot=(168, 56),
        story="관도에서 무너진 원씨가 아직 하북에 버티고 있습니다. 여양을 넘어 끝을 내십시오.",
        hq={WEI: "백마", YUAN: "업"}, forts=("연진", "오소", "양무", "여양", "내황", "번양", "탕음"),
        foes={YUAN: ("원상", "원담", "고간", "심배", "순우경", "원희")}),
    "shanyue": dict(
        name="산월 토벌", year=203, sides=(WU,), against={WU: SHANYUE}, theme="forest", level=1, spot=(338, 308),
        story="깊은 산의 산월이 고을을 습격합니다. 뒤를 다스려야 앞으로 나아갈 수 있습니다.",
        hq={WU: "오군", SHANYUE: "단양"}, forts=("무호", "춘곡", "석성", "경현", "능양", "이현", "흡현"),
        foes={SHANYUE: ("팽호", "비잔", "조랑", "엄백호", "마둔", "보둔")}),
    "mabao": dict(
        name="파양 평정", year=206, sides=(WU,), against={WU: SHANYUE}, theme="lake", level=2, spot=(346, 194),
        story="파양의 물가에 도적의 성채가 늘어섰습니다. 물길을 끼고 돌아 들어가십시오.",
        hq={WU: "시상", SHANYUE: "파양"}, forts=("팽택", "역릉", "해혼", "마둔채", "보둔채", "여간", "낙평"),
        foes={SHANYUE: ("마둔", "보둔", "팽호", "비잔", "조랑", "엄백호")}),
    "xinye": dict(
        name="신야 전투", year=207, sides=(SHU, WEI), theme="plain", level=2, spot=(132, 178),
        story="조인의 군세가 신야로 밀려옵니다. 작은 성에서 큰 군대를 맞아야 합니다.",
        hq={SHU: "신야", WEI: "번성"}, forts=("호양", "조양", "등현", "백하", "육수", "산도", "양현"),
        foes={SHU: ("관우", "장비", "조운", "위연", "관평", "주창"),
              WEI: ("조인", "악진", "우금", "하후돈", "허저", "서황")}),
    "bailang": dict(
        name="백랑산 전투", year=207, sides=(WEI,), against={WEI: WUHUAN}, theme="steppe", level=2, spot=(344, 52),
        story="장성 너머의 메마른 벌판. 오환의 기병이 원씨의 남은 무리를 품었습니다.",
        hq={WEI: "무종", WUHUAN: "유성"}, forts=("서무", "노룡", "평강", "백랑산", "백단", "선비정", "창려"),
        foes={WUHUAN: ("답돈", "누반", "소복연", "난루", "원희", "원상")}),
    "jiangxia": dict(
        name="강하 전투", year=208, sides=(WU,), against={WU: HUANGZU}, theme="river", level=2, spot=(250, 190),
        story="선친의 원수 황조가 강하를 지키고 있습니다. 강을 거슬러 올라 결판을 내십시오.",
        hq={WU: "시상", HUANGZU: "강하"}, forts=("심양", "기춘", "서릉", "면구", "하치", "안륙", "사선"),
        foes={HUANGZU: ("황조", "진취", "장석", "등룡", "소비")}),
    "changban": dict(
        name="장판파 전투", year=208, sides=(SHU, WEI), theme="autumn", level=3, spot=(196, 216),
        story="백성을 거느린 피난길을 정예 기병이 덮쳤습니다. 다리와 언덕이 승부를 가릅니다.",
        hq={SHU: "강진", WEI: "양양"}, forts=("당양", "의성", "편현", "장판교", "임저", "중려", "남장"),
        foes={SHU: ("장비", "조운", "관우", "위연", "주창", "관평"),
              WEI: ("조인", "허저", "장료", "서황", "하후돈", "하후연", "악진")}),
    "chibi": dict(
        name="적벽 대전", year=208, sides=_ALL, against={SHU: WEI, WEI: WU, WU: WEI}, theme="river", level=2, stars=3,
        spot=(284, 262), weary={WEI: 0.9, WU: 0.9},    # 본편의 마지막이 막히지 않게 적의 병력을 줄인다
        story="장강을 뒤덮은 함대. 북방 군사는 물에 낯설어 병이 돕니다. 천하의 형세가 이 싸움에 달렸습니다.",
        hq={SHU: "하구", WU: "적벽", WEI: "오림"}, forts=("번구", "포기", "주릉", "화용", "파구", "강릉", "한양"),
        foes={WU: ("주유", "감녕", "태사자", "황개", "여몽", "정보", "한당", "능통"),
              WEI: ("하후돈", "장료", "허저", "서황", "하후연", "조인", "악진", "우금")}),
    "hefei": dict(
        name="합비 공방전", year=215, sides=(WU, WEI), theme="lake", level=3, spot=(344, 140), extra=True,
        story="합비의 성문 앞. 한 번 넘으면 회남이 열리지만, 지키는 장수가 사납습니다.",
        hq={WU: "유수", WEI: "합비"}, forts=("환성", "거소", "동흥", "소요진", "성덕", "수춘", "육안"),
        foes={WU: ("주유", "감녕", "태사자", "여몽", "황개", "한당", "능통"),
              WEI: ("장료", "악진", "하후돈", "허저", "서황", "하후연", "조인")}),
    "hanzhong": dict(
        name="한중 공방전", year=219, sides=(SHU, WEI), theme="mountain", level=3, spot=(66, 130), extra=True,
        story="험한 산줄기가 가로막은 한중 땅. 정군산을 차지하는 쪽이 이깁니다.",
        hq={SHU: "양평관", WEI: "남정"}, forts=("정군산", "면양", "무도", "미창산", "천탕산", "양평", "포중"),
        foes={SHU: ("관우", "황충", "마초", "장비", "조운", "위연", "관평"),
              WEI: ("하후연", "서황", "하후돈", "장료", "허저", "조인", "우금")}),
    "jingzhou": dict(
        name="형주 쟁탈전", year=219, sides=(SHU, WU), theme="river", level=3, spot=(160, 272), extra=True,
        story="천하의 허리 형주. 동맹의 약속은 이미 강물에 흘러갔습니다.",
        hq={SHU: "강릉", WU: "육구"}, forts=("공안", "지강", "임저", "맥성", "익양", "장사", "파릉"),
        foes={SHU: ("관우", "장비", "마초", "조운", "관평", "주창"),
              WU: ("여몽", "감녕", "주유", "태사자", "정보", "한당", "능통")}),
    "yiling": dict(
        name="이릉 대전", year=222, sides=(SHU, WU), theme="forest", level=3, spot=(90, 226), extra=True,
        story="장강 기슭 칠백 리에 진영이 늘어섰습니다. 숲 속의 불길을 조심하십시오.",
        hq={SHU: "백제성", WU: "이도"}, forts=("무협", "자귀", "건평", "효정", "한산", "이릉", "지강"),
        foes={SHU: ("장비", "조운", "황충", "마초", "관우", "위연", "관평"),
              WU: ("여몽", "주유", "태사자", "황개", "감녕", "한당", "정보")}),
}
FINAL_WAR = "chibi"                             # 본편의 마지막 전쟁
# 적장 보정: 난이도 -> (공격 배율, 받는 피해 배율, 적이 본진을 치러 나서는 시각(초))
LEVELS = {1: (1.0, 1.0, 150), 2: (1.08, 0.92, 100), 3: (1.13, 0.89, 70)}


def wars_for(faction):
    return [key for key, war in WARS.items() if faction in war["sides"]]


def foe_of(war_id, faction):
    """이 전쟁에서 faction 의 상대 나라."""
    war = WARS[war_id]
    if "against" in war:
        return war["against"][faction]
    return next(f for f in war["sides"] if f != faction)


# ---------------------------------------------------------------- 전장 (칸 16px)
TILE = 16
COLS, ROWS = 112, 68
MAP_W, MAP_H = COLS * TILE, ROWS * TILE
# 본진과 성의 칸: 지도 가운데를 중심으로 서로 마주 본다
HQ_CELLS = ((11, 56), (100, 11))                # 아군(왼쪽 아래), 적(오른쪽 위)
FORT_IDS = ("fa", "fc", "fd", "fm", "fe", "fb", "fg")
FORT_CELLS = ((26, 37), (40, 57), (14, 14), (56, 34), (97, 53), (85, 30), (71, 10))
FOE_FORTS = ("fb", "fg")                        # 처음부터 상대가 가진 성

SPEED = {"spear": 30.0, "bow": 30.0, "cav": 44.0}
FOREST_SLOW = 0.6
ENGAGE_RANGE = 56.0         # 이 안에 들어오면 싸운다
SIGHT_AI = 180.0            # AI 부대는 이 안의 적에게 달려든다
SIGHT_IDLE = 110.0          # 명령 없이 서 있는 부대(사람 쪽 포함)가 달려드는 거리
CHASE_LIMIT = 280.0         # 스스로 쫓던 적이 이보다 멀어지면 그만둔다
CITY_RANGE = 66.0
HOME_RANGE = 115.0          # 아군 성 안으로 보는 거리 (성문 앞 진영까지)
HQ_HOME_RANGE = 140.0

TROOPS_BASE = 3000          # 최대 병력 = TROOPS_BASE + 통솔 x TROOPS_PER_LEAD
TROOPS_PER_LEAD = 20
ATTACK_BASE = 60.0          # 초당 피해 = (ATTACK_BASE + 병력 x ATTACK_PER_TROOP) x 무력 보정
ATTACK_PER_TROOP = 0.022

HQ_GARRISON = 24000
FORT_GARRISON = 2600
CAPTURED_GARRISON = 1200
GARRISON_REGEN = 12.0       # 초당
HQ_FIRE = 300.0             # 성이 공격자에게 주는 초당 피해
FORT_FIRE = 70.0
WALL_DEF = 0.65             # 성 안의 부대가 받는 피해 배율

START_FOOD = 6000
HQ_INCOME = 30.0
FORT_INCOME = 18.0
REFILL_RATE = 260.0         # 아군 성에서 초당 채우는 병력 (병력 1 = 군량 1)
RETREAT_AT = 0.4            # AI 는 병력이 이 비율 아래면 물러난다

MATCH_SECONDS = 1200
