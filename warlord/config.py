"""게임 규칙 수치. 서버와 클라이언트가 함께 쓴다. (docs/게임설정.md 와 함께 고친다)"""

PORT = 5577
TICK_RATE = 10
MAX_LINE = 8192

# ---------------------------------------------------------------- 세력
(SHU, WEI, WU, YELLOW, YUAN, YUANSHU, DONG, LVBU, LIUBIAO, LIUZHANG, XILIANG, GONGSUN, ZHANGLU, WUHUAN,
 SHANYUE, HAN, FREE) = range(17)                # FREE 는 주인 없는 성
FACTIONS = (SHU, WEI, WU)                       # 플레이어가 고를 수 있는 나라
FACTION_NAMES = ["촉", "위", "오", "황건적", "원소군", "원술군", "동탁군", "여포군", "유표군", "유장군", "서량군",
                 "공손찬군", "장로군", "오환", "산월", "한 관군", "빈 성"]
FACTION_HANJA = ["蜀", "魏", "吳", "黃", "袁", "術", "董", "呂", "荊", "益", "涼", "公", "道", "烏", "越", "漢", ""]
FACTION_COLORS = [(62, 160, 90), (66, 110, 200), (200, 66, 52), (214, 166, 46), (142, 90, 176), (208, 130, 70),
                  (110, 56, 78), (226, 112, 44), (52, 150, 150), (162, 176, 64), (176, 134, 92), (206, 206, 218),
                  (178, 84, 148), (156, 116, 80), (60, 130, 110), (170, 182, 206), (132, 130, 124)]
FACTION_LORDS = ["한중왕 유비", "승상 조조", "토로장군 손권", "천공장군 장각", "기주목 원소", "후장군 원술", "상국 동탁",
                 "온후 여포", "형주목 유표", "익주목 유장", "서량태수 마등", "백마장군 공손찬", "사군 장로", "선우 답돈",
                 "산월왕 팽호", "한 조정", ""]
FACTION_MOTTOS = ["한 황실을 다시 일으키자", "난세를 힘으로 평정하라", "강동의 기상을 떨치자"]
FACTION_ADVISORS = ["제갈량", "곽가", "노숙"]
LORD_NAMES = ["유비", "조조", "손권"]

# ---------------------------------------------------------------- 장수: 이름 -> (무력, 통솔, 병종)
STATS = {
    # 촉
    "유비": (80, 92, "cav"), "관우": (97, 95, "spear"), "장비": (98, 85, "spear"), "조운": (96, 91, "cav"),
    "마초": (97, 88, "cav"), "황충": (93, 86, "bow"), "위연": (93, 86, "spear"), "관평": (87, 84, "cav"),
    "주창": (88, 80, "spear"), "유봉": (80, 78, "spear"), "요화": (84, 80, "spear"), "미방": (78, 76, "cav"),
    "부사인": (76, 74, "spear"), "황권": (84, 84, "bow"), "풍습": (82, 80, "spear"), "장남": (80, 76, "spear"),
    "오반": (81, 78, "bow"), "관흥": (86, 80, "cav"), "장포": (85, 80, "spear"), "부동": (82, 76, "spear"),
    "마대": (82, 78, "cav"), "엄안": (85, 84, "bow"),
    # 위
    "조조": (80, 96, "cav"), "하후돈": (94, 91, "cav"), "장료": (95, 95, "cav"), "허저": (98, 78, "spear"),
    "서황": (93, 90, "spear"), "하후연": (94, 86, "bow"), "조인": (90, 93, "spear"), "악진": (89, 85, "cav"),
    "우금": (87, 90, "bow"), "장합": (92, 93, "cav"), "이전": (82, 86, "spear"), "조홍": (86, 84, "cav"),
    "조진": (82, 84, "bow"), "조휴": (83, 86, "cav"), "문빙": (86, 88, "cav"), "방덕": (94, 85, "cav"),
    "전위": (98, 78, "spear"),
    # 오
    "손권": (75, 92, "bow"), "손견": (95, 92, "spear"), "손책": (97, 90, "cav"), "주유": (90, 97, "bow"),
    "감녕": (97, 88, "spear"), "태사자": (96, 87, "cav"), "여몽": (94, 93, "cav"), "황개": (92, 87, "spear"),
    "정보": (88, 90, "spear"), "한당": (89, 84, "bow"), "능통": (91, 83, "cav"), "주태": (93, 82, "spear"),
    "장흠": (86, 82, "bow"), "반장": (88, 82, "cav"), "육손": (76, 98, "bow"), "서성": (86, 85, "bow"),
    "정봉": (85, 82, "spear"), "손환": (82, 80, "cav"), "주환": (84, 85, "cav"), "동습": (85, 80, "spear"),
    "주연": (84, 84, "spear"),
    # 동탁군, 여포군
    "동탁": (84, 88, "cav"), "여포": (100, 92, "cav"), "화웅": (92, 85, "spear"), "이각": (80, 78, "cav"),
    "곽사": (79, 77, "spear"), "장제": (80, 78, "cav"), "번조": (78, 76, "spear"), "서영": (86, 82, "spear"),
    "호진": (80, 78, "spear"), "고순": (88, 90, "spear"), "성렴": (82, 78, "spear"), "위속": (80, 76, "bow"),
    "후성": (82, 78, "cav"), "송헌": (83, 77, "spear"), "장패": (86, 82, "cav"),
    # 원소군, 원술군
    "원소": (78, 94, "cav"), "안량": (93, 88, "spear"), "문추": (92, 87, "cav"), "고람": (87, 86, "spear"),
    "순우경": (82, 78, "spear"), "심배": (74, 88, "bow"), "국의": (86, 84, "bow"), "원담": (82, 80, "cav"),
    "원상": (83, 80, "bow"), "고간": (84, 81, "spear"), "여광": (80, 77, "spear"), "여상": (80, 77, "cav"),
    "마연": (80, 76, "bow"), "장의": (80, 76, "spear"), "원희": (78, 76, "spear"), "원술": (76, 86, "cav"),
    "기령": (90, 80, "spear"), "뇌박": (82, 78, "spear"), "진란": (82, 78, "cav"), "교유": (82, 76, "spear"),
    "양홍": (76, 70, "bow"),
    # 유표군, 유장군, 서량군, 공손찬군, 장로군
    "유표": (72, 88, "bow"), "황조": (83, 86, "bow"), "채모": (78, 88, "bow"), "장윤": (80, 80, "spear"),
    "진취": (86, 78, "cav"), "소비": (81, 82, "spear"), "등룡": (85, 75, "cav"), "유장": (70, 80, "bow"),
    "장임": (88, 86, "bow"), "냉포": (82, 78, "spear"), "등현": (80, 78, "spear"), "오의": (80, 80, "cav"),
    "오란": (80, 77, "spear"), "뇌동": (80, 78, "cav"), "마등": (88, 88, "cav"), "한수": (82, 85, "spear"),
    "성의": (82, 78, "bow"), "양추": (80, 76, "spear"), "마완": (78, 75, "cav"), "공손찬": (84, 90, "cav"),
    "엄강": (82, 80, "spear"), "전해": (80, 78, "bow"), "장로": (70, 88, "bow"), "양임": (86, 80, "spear"),
    "양앙": (82, 78, "spear"),
    # 한 관군, 황건적, 오환, 산월
    "황보숭": (84, 94, "bow"), "주준": (85, 92, "spear"), "노식": (80, 92, "spear"),
    "장각": (90, 96, "bow"), "장보": (88, 82, "spear"), "장량": (89, 80, "cav"), "관해": (88, 76, "cav"),
    "파재": (84, 80, "spear"), "장만성": (85, 82, "bow"), "팽탈": (82, 78, "spear"),
    "답돈": (92, 86, "cav"), "누반": (84, 80, "cav"), "소복연": (82, 78, "bow"), "난루": (83, 76, "spear"),
    "팽호": (85, 80, "spear"), "비잔": (83, 78, "bow"), "조랑": (87, 80, "cav"), "엄백호": (82, 78, "spear"),
    "마둔": (84, 76, "spear"), "보둔": (82, 77, "bow"),
}


def spec(name):
    """(이름, 무력, 통솔, 병종)"""
    return (name, *STATS[name])


# 이름 없는 부장: 편성이 모자랄 때 메운다
DEPUTIES = [("부장 갑", 82, 72, "spear"), ("부장 을", 82, 72, "cav"), ("부장 병", 80, 70, "bow"),
            ("부장 정", 80, 70, "spear"), ("부장 무", 80, 70, "cav")]
MIN_DEFENDERS = 3           # 적 편성이 이보다 적으면 부장이 메운다
MIN_OWN = 3                 # 아군도 마찬가지
# 기지에 서 있는 군주별 대표 장수 (전투 편성과는 별개)
CAMP = (("관우", "장비", "조운", "마초", "황충", "위연", "관평", "주창"),
        ("하후돈", "장료", "허저", "서황", "하후연", "조인", "악진", "우금"),
        ("주유", "감녕", "태사자", "여몽", "황개", "정보", "한당", "능통"))
GENERALS = [[spec(n) for n in names] for names in CAMP]
KIND_NAMES = {"spear": "창병", "bow": "궁병", "cav": "기병"}
KINDS = ("spear", "bow", "cav")
COUNTER = {"spear": "cav", "cav": "bow", "bow": "spear"}     # 왼쪽이 오른쪽에 강하다
COUNTER_BONUS = 1.3

# ---------------------------------------------------------------- 전쟁 (적힌 순서가 이야기의 순서)
# 본편은 황건적 토벌로 시작해 적벽 대전으로 끝나고, 그 뒤에 외전(extra)이 연도 순으로 이어진다.
# teams: 서로 맞선 두 편. 편마다 {세력: 출전 장수}. 첫 세력이 그 편의 맏이(적이면 상대 군주)이고
#        같은 편의 다른 세력은 같이 싸우는 동맹군(AI)이다. 군주 본인(유비·조조·손권)은 전장에 나서지 않는다.
# mine/against: 군주마다 편성이 다른 전쟁. mine[군주] = 아군 편, against = 적 편
# hq: 군주가 될 수 있는 세력(과 상대 군주)의 본진 이름, forts: FORT_IDS 순서의 성 이름
# spot: 전쟁 지도(640x360)의 대략적인 자리 (겹치면 화면에서 알아서 비킨다)
_ALL = (SHU, WEI, WU)
_WARS = {
    "yellow": dict(
        name="황건적 토벌", year=184, theme="plain", by={SHU: 0, WEI: 0, WU: 0}, level=1, spot=(262, 84),
        mine={SHU: {SHU: ("관우", "장비"), HAN: ("황보숭", "주준", "노식")},
              WEI: {WEI: ("하후돈", "조인", "조홍"), HAN: ("황보숭", "주준", "노식")},
              WU: {WU: ("정보", "황개", "한당"), HAN: ("황보숭", "주준", "노식")}},
        against={YELLOW: ("장각", "장보", "장량", "관해", "파재", "장만성", "팽탈")},
        story="누런 두건의 무리가 고을을 불태우고 있습니다. 조정의 관군과 힘을 합쳐 첫 공을 세울 때입니다.",
        hq={SHU: "탁현", WEI: "영천", WU: "장사", YELLOW: "광종"},
        forts=("거록", "곡양", "업성", "광평", "청하", "한단", "영도")),
    "sishui": dict(
        name="사수관 전투", year=190, theme="mountain", by={SHU: 1, WU: 1}, level=2, spot=(208, 138),
        mine={SHU: {SHU: ("관우", "장비"), GONGSUN: ("공손찬", "엄강"), YUAN: ("안량", "문추")},
              WEI: {WEI: ("하후돈", "하후연", "조인", "악진"), YUAN: ("안량", "문추", "고람")},
              WU: {WU: ("정보", "황개", "한당"), YUANSHU: ("기령", "뇌박")}},
        against={DONG: ("화웅", "호진", "서영", "이각", "곽사")},
        story="동탁을 치려는 제후들이 낙양 동쪽 관문 앞에 모였습니다. 먼저 화웅의 목을 얻어야 합니다.",
        hq={SHU: "평원", WEI: "형양", WU: "양인", DONG: "사수관"},
        forts=("산조", "하내", "견성", "수무", "맹진", "중모", "양무")),
    "hulao": dict(
        name="호로관 전투", year=190, theme="mountain", level=2, spot=(224, 152),
        mine={SHU: {SHU: ("관우", "장비"), GONGSUN: ("공손찬", "엄강")},
              WEI: {WEI: ("하후돈", "조인", "하후연"), YUAN: ("안량", "문추")},
              WU: {WU: ("정보", "황개", "한당"), YUANSHU: ("기령", "뇌박", "진란")}},
        against={DONG: ("여포", "이각", "곽사", "장제", "번조")},
        story="천하무쌍 여포가 관문 앞에 말을 세웠습니다. 제후들이 힘을 합쳐 맞섭니다.",
        hq={SHU: "평원", WEI: "형양", WU: "양인", DONG: "호로관"},
        forts=("성고", "환원", "소평진", "낙양", "하남", "영천", "관동")),
    "xiangyang": dict(
        name="양양 전투", year=191, theme="river", level=2, spot=(250, 200),
        teams=({WU: ("정보", "황개", "한당")}, {LIUBIAO: ("황조", "채모", "장윤", "소비")}),
        story="강동의 호랑이 손견이 형주를 칩니다. 양양성 앞 한수에서 황조의 군사가 맞섭니다.",
        hq={WU: "장사", LIUBIAO: "양양"}, forts=("번성", "등성", "한수", "의성", "선성", "남장", "당양")),
    "jieqiao": dict(
        name="계교 전투", year=191, theme="plain", level=2, spot=(238, 50),
        mine={SHU: {SHU: ("관우", "장비", "조운"), GONGSUN: ("공손찬", "엄강", "전해")}},
        against={YUAN: ("국의", "안량", "문추")},
        story="공손찬이 계교에서 원소의 선등 궁병과 맞붙습니다. 조운이 처음 이름을 떨칩니다.",
        hq={SHU: "역경", YUAN: "기성"}, forts=("반하", "발해", "안평", "탁군", "상곡", "광양", "우북평")),
    "xuzhou": dict(
        name="서주 전투", year=194, theme="plain", level=2, spot=(332, 122),
        teams=({SHU: ("관우", "장비", "미방")}, {WEI: ("하후돈", "조인", "악진", "우금", "이전", "전위")}),
        story="도겸을 도우러 간 서주. 아버지의 원수를 갚으려는 조조의 군세가 사납습니다.",
        hq={SHU: "소패", WEI: "견성"}, forts=("팽성", "하비", "낭야", "동해", "거현", "부양", "영릉")),
    "jiangdong": dict(
        name="강동 평정", year=195, theme="lake", level=1, spot=(330, 290),
        teams=({WU: ("태사자", "주유", "정보", "황개", "한당")}, {SHANYUE: ("엄백호", "조랑", "팽호", "마둔")}),
        story="강동에 발판을 놓는 싸움입니다. 곳곳의 무리를 쳐서 오군의 기틀을 닦습니다.",
        hq={WU: "곡아", SHANYUE: "오군"}, forts=("무호", "단양", "고장", "오정", "여항", "회계", "산음")),
    "huainan": dict(
        name="회남 정벌", year=197, theme="plain", level=2, spot=(296, 172),
        mine={WEI: {WEI: ("하후돈", "허저", "조인", "악진", "우금", "이전", "조홍")}},
        against={YUANSHU: ("원술", "기령", "뇌박", "진란", "교유", "양홍")},
        story="황제를 칭한 원술을 치러 갑니다. 회남의 곡식 창고를 손에 넣는 쪽이 이깁니다.",
        hq={WEI: "허창", YUANSHU: "수춘"}, forts=("양하", "여남", "신채", "세양", "기양", "육안", "여강")),
    "xiapi": dict(
        name="하비 전투", year=198, theme="river", level=2, spot=(318, 150),
        teams=({WEI: ("하후돈", "하후연", "조인", "허저", "악진", "우금", "이전"), SHU: ("관우", "장비", "미방")},
               {LVBU: ("여포", "고순", "장료", "장패", "성렴", "후성", "송헌", "위속")}),
        story="여포가 하비성에 틀어박혔습니다. 물길을 끌어 성을 잠기게 하는 쪽이 이깁니다.",
        hq={WEI: "소패", SHU: "서주", LVBU: "하비"}, forts=("팽성", "광릉", "낭야", "동완", "성양", "치평", "개양")),
    "wancheng": dict(
        name="환성 전투", year=199, theme="plain", level=2, spot=(300, 240),
        teams=({WU: ("주유", "태사자", "황개", "정보", "한당")}, {YUANSHU: ("교유", "뇌박", "진란", "양홍")}),
        story="황제를 칭하다 무너진 원술의 잔당이 환성에 남았습니다. 회남의 곡식을 거두십시오.",
        hq={WU: "강도", YUANSHU: "환성"}, forts=("역양", "서현", "당도", "역수", "여강", "육안", "수춘")),
    "guandu": dict(
        name="관도 대전", year=200, theme="autumn", level=2, spot=(270, 120),
        teams=({WEI: ("하후돈", "하후연", "조인", "조홍", "허저", "서황", "장료", "우금")},
               {YUAN: ("안량", "문추", "장합", "고람", "순우경", "원담", "원상")}),
        story="하북의 대군이 황하를 넘어옵니다. 군량 창고 오소를 불태우는 쪽이 천하를 얻습니다.",
        hq={WEI: "관도", YUAN: "여양"}, forts=("백마", "연진", "오소", "원무", "양무", "관도채", "중모")),
    "bowang": dict(
        name="박망파 전투", year=202, theme="forest", by={WEI: 0}, level=1, spot=(214, 172),
        teams=({SHU: ("관우", "장비", "조운", "유봉")}, {WEI: ("하후돈", "우금", "이전")}),
        story="신야의 북쪽, 우거진 비탈. 북방의 선봉이 남쪽을 엿보고 있습니다.",
        hq={SHU: "신야", WEI: "허창"}, forts=("박망", "육양", "무음", "박망파", "섭현", "엽성", "노양")),
    "yeoyang": dict(
        name="여양 전투", year=203, theme="autumn", level=2, spot=(276, 70),
        teams=({WEI: ("허저", "서황", "악진", "이전", "우금", "조인")}, {YUAN: ("원담", "원상", "여광", "여상")}),
        story="관도에서 무너진 원씨가 하북에 버티고 있습니다. 여양을 넘어 끝을 내십시오.",
        hq={WEI: "백마", YUAN: "여양"}, forts=("연진", "오소", "양무", "내황", "번양", "탕음", "청하")),
    "shanyue": dict(
        name="산월 토벌", year=203, theme="forest", level=1, spot=(326, 300),
        teams=({WU: ("정보", "황개", "한당", "능통", "주태")}, {SHANYUE: ("조랑", "비잔", "팽호", "마둔")}),
        story="깊은 산의 산월이 고을을 습격합니다. 뒤를 다스려야 앞으로 나아갈 수 있습니다.",
        hq={WU: "오군", SHANYUE: "단양"}, forts=("무호", "춘곡", "석성", "경현", "능양", "이현", "흡현")),
    "yecheng": dict(
        name="업성 공방전", year=204, theme="autumn", level=2, spot=(246, 78),
        teams=({WEI: ("하후돈", "허저", "서황", "악진", "장합", "장료", "조인")},
               {YUAN: ("원상", "심배", "마연", "장의", "고간")}),
        story="원씨의 도읍 업성. 심배가 성문을 닫고 끝까지 버팁니다.",
        hq={WEI: "관도", YUAN: "업"}, forts=("평원", "발해", "안평", "무안", "한단", "위군", "거록")),
    "mabao": dict(
        name="파양 평정", year=206, theme="lake", level=1, spot=(300, 268),
        teams=({WU: ("여몽", "능통", "한당", "주태", "장흠")}, {SHANYUE: ("마둔", "보둔", "팽호", "비잔")}),
        story="파양의 물가에 도적의 성채가 늘어섰습니다. 물길을 끼고 돌아 들어가십시오.",
        hq={WU: "시상", SHANYUE: "파양"}, forts=("팽택", "역릉", "해혼", "마둔채", "보둔채", "여간", "낙평")),
    "xinye": dict(
        name="신야 전투", year=207, theme="plain", by={WEI: 0}, level=1, spot=(196, 188),
        teams=({SHU: ("관우", "장비", "조운", "유봉")}, {WEI: ("조인", "이전", "악진", "우금")}),
        story="조인의 대군이 신야로 밀려옵니다. 작은 성에서 큰 군대를 맞아야 합니다.",
        hq={SHU: "신야", WEI: "번성"}, forts=("호양", "조양", "등현", "백하", "육수", "산도", "양현")),
    "bailang": dict(
        name="백랑산 전투", year=207, theme="steppe", level=2, spot=(330, 36),
        teams=({WEI: ("장료", "서황", "장합", "우금", "악진", "조인")},
               {WUHUAN: ("답돈", "누반", "소복연", "난루", "원희", "원상")}),
        story="장성 너머의 메마른 벌판. 오환의 기병이 원씨의 남은 무리를 품었습니다.",
        hq={WEI: "무종", WUHUAN: "유성"}, forts=("서무", "노룡", "평강", "백랑산", "백단", "선비정", "창려")),
    "jiangxia": dict(
        name="강하 전투", year=208, theme="river", level=2, spot=(262, 214),
        teams=({WU: ("주유", "여몽", "능통", "한당", "정보", "동습", "감녕")},
               {LIUBIAO: ("황조", "진취", "소비", "등룡")}),
        story="선친의 원수 황조가 강하를 지키고 있습니다. 강을 거슬러 올라 결판을 내십시오.",
        hq={WU: "시상", LIUBIAO: "강하"}, forts=("심양", "기춘", "서릉", "면구", "하치", "안륙", "사선")),
    "changban": dict(
        name="장판파 전투", year=208, theme="autumn", by={WEI: 0}, level=2, spot=(206, 214),
        teams=({SHU: ("장비", "조운", "미방", "유봉")}, {WEI: ("조진", "조휴", "문빙", "허저", "조홍")}),
        story="백성을 거느린 피난길을 정예 기병이 덮쳤습니다. 다리와 언덕이 승부를 가릅니다.",
        hq={SHU: "강진", WEI: "양양"}, forts=("당양", "의성", "편현", "장판교", "임저", "중려", "남장")),
    "chibi": dict(
        name="적벽 대전", year=208, theme="river", by={WEI: 0}, level=3, spot=(276, 244),
        teams=({WU: ("주유", "황개", "감녕", "능통", "한당", "정보", "태사자"), SHU: ("관우", "장비", "조운")},
               {WEI: ("장료", "서황", "우금", "악진", "조홍", "허저", "문빙", "채모", "장윤")}),
        story="장강을 뒤덮은 함대. 오와 촉이 손을 잡고 천하를 가를 한 싸움에 나섭니다.",
        hq={WU: "적벽", SHU: "하구", WEI: "오림"}, forts=("번구", "포기", "주릉", "화용", "파구", "강릉", "한양")),
    # ------------------------------------------------------------ 외전 (적벽을 이기면 열린다)
    "nanjun": dict(
        name="남군 전투", year=209, theme="river", by={WEI: 0}, level=3, spot=(222, 228), extra=True,
        teams=({WU: ("주유", "감녕", "능통", "정보", "한당", "여몽")}, {WEI: ("조인", "조홍", "우금", "악진", "서황", "만총" if False else "장합")}),
        story="적벽의 승세를 몰아 장강 북쪽의 요충 남군을 칩니다. 조인이 성을 굳게 지킵니다.",
        hq={WU: "적벽", WEI: "남군"}, forts=("이릉", "의도", "화용", "강릉", "공안", "송자", "유양")),
    "weishui": dict(
        name="위수 전투", year=211, theme="plain", level=3, spot=(152, 124), extra=True,
        mine={WEI: {WEI: ("허저", "조인", "서황", "장합", "하후연", "악진", "우금", "이전")}},
        against={XILIANG: ("마초", "한수", "방덕", "마대", "성의", "양추", "마완")},
        story="서량의 맹장 마초가 동관으로 몰려옵니다. 위수를 건너 서량군을 흩어 놓아야 합니다.",
        hq={WEI: "동관", XILIANG: "위남"}, forts=("화음", "하규", "농서", "안정", "부풍", "장안", "빈양")),
    "jiameng": dict(
        name="낙성 전투", year=213, theme="mountain", level=1, spot=(92, 204), extra=True,
        mine={SHU: {SHU: ("황충", "위연", "조운", "장비", "유봉")}},
        against={LIUZHANG: ("냉포", "등현", "장임", "오란", "뇌동", "오의")},
        story="유장의 익주를 얻으러 촉으로 들어갑니다. 험한 길 끝의 낙성에서 장임이 기다립니다.",
        hq={SHU: "가맹관", LIUZHANG: "낙성"}, forts=("부성", "면죽", "검각", "자동", "덕양", "강주", "공의")),
    "chengdu": dict(
        name="성도 공방전", year=214, theme="plain", level=2, spot=(66, 230), extra=True,
        mine={SHU: {SHU: ("마초", "조운", "장비", "황충", "위연", "마대")}},
        against={LIUZHANG: ("엄안", "오의", "황권", "유장")},
        story="마지막 관문 성도. 마초의 기병이 성 앞에 나타나자 익주가 흔들립니다.",
        hq={SHU: "면죽", LIUZHANG: "성도"}, forts=("낙현", "비현", "자중", "한가", "서성", "건위", "강양")),
    "hefei": dict(
        name="합비 공방전", year=215, theme="lake", by={WEI: 2}, level=3, spot=(312, 198), extra=True,
        teams=({WU: ("감녕", "능통", "여몽", "장흠", "반장", "주태", "동습")}, {WEI: ("장료", "이전", "악진")}),
        story="합비의 성문 앞. 장료가 팔백 기병으로 소요진을 휩쓸었던 바로 그곳입니다.",
        hq={WU: "유수", WEI: "합비"}, forts=("환성", "거소", "동흥", "소요진", "성덕", "수춘", "육안")),
    "yangping": dict(
        name="양평관 전투", year=215, theme="mountain", level=2, spot=(120, 170), extra=True,
        mine={WEI: {WEI: ("하후연", "서황", "장합", "허저", "악진", "조인")}},
        against={ZHANGLU: ("양임", "양앙", "방덕", "장로")},
        story="한중의 오두미도 장로를 칩니다. 양평관의 험한 산세를 넘어야 합니다.",
        hq={WEI: "진창", ZHANGLU: "남정"}, forts=("무도", "음평", "서성", "상용", "안양", "면수", "포중")),
    "youxu": dict(
        name="유수구 전투", year=217, theme="lake", level=2, spot=(336, 228), extra=True,
        teams=({WU: ("여몽", "능통", "감녕", "주태", "장흠", "서성")},
               {WEI: ("조인", "서황", "장합", "하후돈", "조휴")}),
        story="강물이 불어난 유수구. 조조의 대군이 오의 수채를 노립니다.",
        hq={WU: "건업", WEI: "거소"}, forts=("유수오", "역양", "환성", "여강", "예장", "시상", "무호")),
    "dingjun": dict(
        name="정군산 전투", year=219, theme="mountain", level=2, spot=(118, 158), extra=True,
        teams=({SHU: ("황충", "위연", "조운", "유봉")}, {WEI: ("하후연", "장합", "서황", "조홍")}),
        story="산 위의 진영을 내려치는 노장 황충. 하후연의 본대를 꺾으면 한중이 열립니다.",
        hq={SHU: "양평관", WEI: "남정"}, forts=("정군산", "면양", "무도", "미창산", "천탕산", "양평", "포중")),
    "hanzhong": dict(
        name="한중 공방전", year=219, theme="mountain", by={WEI: 2}, level=3, spot=(140, 186), extra=True,
        teams=({SHU: ("조운", "황충", "위연", "장비", "마초", "관평")},
               {WEI: ("서황", "장합", "허저", "조진", "조휴", "하후돈")}),
        story="한수를 사이에 둔 마지막 승부. 조운의 빈 진영이 위군을 물리칩니다.",
        hq={SHU: "양평관", WEI: "남정"}, forts=("한수", "북산", "황금곡", "정군산", "천탕산", "미창산", "양평")),
    "fancheng": dict(
        name="번성 전투", year=219, theme="river", level=2, spot=(206, 190), extra=True,
        teams=({SHU: ("관우", "관평", "주창", "요화", "미방", "부사인")},
               {WEI: ("조인", "우금", "방덕", "서황")}),
        story="큰비로 한수가 넘칩니다. 관우의 수군이 칠군을 물에 잠기게 합니다.",
        hq={SHU: "양양", WEI: "번성"}, forts=("공안", "남군", "맥성", "당양", "영릉", "선성", "상용")),
    "jingzhou": dict(
        name="형주 쟁탈전", year=219, theme="river", by={SHU: 0}, level=3, spot=(178, 252), extra=True,
        teams=({SHU: ("관우", "관평", "주창", "요화", "미방", "부사인")},
               {WU: ("여몽", "육손", "주환", "반장", "한당", "장흠", "정봉")}),
        story="천하의 허리 형주. 동맹의 약속은 이미 강물에 흘러갔습니다.",
        hq={SHU: "강릉", WU: "육구"}, forts=("공안", "지강", "임저", "맥성", "익양", "장사", "파릉")),
    "yiling": dict(
        name="이릉 대전", year=222, theme="forest", by={SHU: 0, WU: 2}, level=3, spot=(140, 238), extra=True,
        teams=({SHU: ("황권", "풍습", "장남", "오반", "요화", "관흥", "장포", "부동")},
               {WU: ("육손", "주연", "반장", "서성", "주환", "정봉", "손환", "한당")}),
        story="장강 기슭 칠백 리에 진영이 늘어섰습니다. 숲 속의 불길을 조심하십시오.",
        hq={SHU: "백제성", WU: "이도"}, forts=("무협", "자귀", "건평", "효정", "한산", "이릉", "지강")),
}

# ---------------------------------------------------------------- 도술과 계략 (삼국지의 이야기에서)
# 장수 개인의 재주: 싸우는 중에 조건이 맞으면 저절로 펼쳐지고, 다시 쓰기까지 cd 초가 걸린다.
# kind: fog 안개·폭풍(둔화+약화), fire 화계, roar 호통(기절), rage 분노(공격 상승),
#       guard 사수(받는 피해 감소), heal 치유.  radius 범위, secs 지속, power 세기
SKILLS = {
    "장각": dict(title="태평요술", kind="fog", cd=45, radius=230, secs=10, power=0.6, min=2,
                 text="폭풍우와 안개가 몰아쳐 적의 발이 묶이고 힘이 빠진다."),
    "장보": dict(title="지공장군의 화염부", kind="fire", cd=50, radius=170, secs=7, power=150, min=2, reach=260,
                 text="부적이 불꽃이 되어 적진에 쏟아진다."),
    "장량": dict(title="인공장군의 부수", kind="heal", cd=40, radius=210, secs=0, power=900, min=2,
                 text="부적 태운 물을 마신 황건군이 다시 일어선다."),
    "관해": dict(title="황건의 광신", kind="rage", cd=45, radius=0, secs=10, power=1.5, text="눈이 뒤집힌 채 돌진한다."),
    "장만성": dict(title="황건의 광신", kind="rage", cd=50, radius=0, secs=9, power=1.4, text="신도들이 죽음을 두려워하지 않는다."),
    "파재": dict(title="흑산의 주술", kind="fog", cd=55, radius=190, secs=8, power=0.7, min=2,
                 text="붉은 안개가 번져 군사들이 휘청인다."),
    "장비": dict(title="장판교의 호통", kind="roar", cd=70, radius=170, secs=5, min=2,
                 text="천지를 울리는 고함에 적병이 얼어붙는다."),
    "관우": dict(title="청룡언월도의 위엄", kind="rage", cd=55, radius=0, secs=9, power=1.35, text="청룡도가 번뜩이며 적을 휩쓴다."),
    "조운": dict(title="칠진칠출", kind="guard", cd=60, radius=0, secs=9, power=0.45, text="상산 조자룡이 포위를 뚫고 나아간다."),
    "마초": dict(title="서량 철기의 돌격", kind="rage", cd=55, radius=0, secs=8, power=1.4, text="비단 마초의 기병이 바람처럼 몰아친다."),
    "여포": dict(title="천하무쌍", kind="rage", cd=50, radius=0, secs=10, power=1.6, text="방천화극이 돌 때마다 적장이 쓰러진다."),
    "허저": dict(title="호치의 맹공", kind="rage", cd=60, radius=0, secs=9, power=1.4, text="웃통을 벗고 적진으로 뛰어든다."),
    "황충": dict(title="노익장", kind="rage", cd=60, radius=0, secs=9, power=1.35, text="백발의 노장이 활을 당겨 적장을 겨눈다."),
    "주유": dict(title="주유의 화계", kind="fire", cd=70, radius=180, secs=8, power=150, min=2, reach=260,
                 text="강바람을 타고 불화살이 날아간다."),
    "육손": dict(title="육손의 화공", kind="fire", cd=75, radius=190, secs=8, power=160, min=2, reach=260,
                 text="풀과 나무를 태우는 불길이 번진다."),
    "감녕": dict(title="백기 야습", kind="rage", cd=60, radius=0, secs=8, power=1.4, text="방울 소리와 함께 적진을 휘젓는다."),
    "장료": dict(title="팔백 돌격", kind="rage", cd=65, radius=0, secs=9, power=1.5, text="적진 한복판으로 말을 몰아 돌파한다."),
    "손책": dict(title="소패왕의 용맹", kind="rage", cd=55, radius=0, secs=9, power=1.4, text="강동의 소패왕이 선두에서 칼을 휘두른다."),
    "손견": dict(title="강동의 호랑이", kind="rage", cd=55, radius=0, secs=9, power=1.4, text="붉은 두건을 펄럭이며 돌진한다."),
    "방덕": dict(title="관을 지고 싸우다", kind="rage", cd=60, radius=0, secs=9, power=1.5, text="죽음을 각오한 일격이 날아든다."),
    "장로": dict(title="오두미도의 귀졸", kind="fog", cd=55, radius=200, secs=9, power=0.65, min=2,
                 text="귀졸이 외는 주문에 군사들이 겁을 먹는다."),
    "화웅": dict(title="관서의 용장", kind="rage", cd=60, radius=0, secs=9, power=1.35, text="동탁군 제일의 맹장이 칼을 휘두른다."),
    "안량": dict(title="하북의 상장", kind="rage", cd=60, radius=0, secs=9, power=1.35, text="원소군 제일의 용장이 앞장선다."),
    "문추": dict(title="하북의 상장", kind="rage", cd=60, radius=0, secs=9, power=1.35, text="원소군의 또 한 명의 용장이 달려든다."),
}

# 전쟁마다 정해진 계략 (by 의 편이 쓴다. 군주가 그 편이면 아군을 돕고, 아니면 적이 쓴다)
# kind: fire 화공, flood 수공, stun 기절, weaken 적 약화, slow 적 둔화, inspire 아군 고무,
#       supply 적 군량 불태움, reinforce 증원(troops)
PLOTS = {
    "yellow": [
        dict(by=YELLOW, at=110, kind="reinforce", title="황건의 봉기", text="각지의 신도들이 누런 두건을 두르고 몰려든다.",
             troops=[("황건 역사", 84, 74, "spear"), ("황건 신도", 80, 70, "bow")]),
        dict(by=YELLOW, at=230, kind="reinforce", title="황건의 봉기", text="청주와 서주의 황건 무리가 합류한다.",
             troops=[("황건 역사", 86, 76, "cav")]),
        dict(who="장각", face=YELLOW, by=YELLOW, at=360, kind="weaken", title="황천당립", text="하늘이 바뀌었다는 주문에 관군의 사기가 꺾인다.",
             power=0.8, secs=50),
    ],
    "bowang": [dict(who="제갈량", face=SHU, by=SHU, at=75, kind="fire", title="제갈량의 화계", radius=210, power=150, secs=9,
                    text="박망파 숲 속에 숨겨 둔 불씨가 터져 하후돈의 군사를 덮친다.")],
    "xinye": [dict(who="제갈량", face=SHU, by=SHU, at=95, kind="fire", title="제갈량의 신야 화공", radius=220, power=150, secs=9,
                   text="성 안에 유인된 조인의 군사 위로 불화살이 쏟아진다.")],
    "changban": [dict(who="장비", face=SHU, by=SHU, at=70, kind="stun", title="장판교의 사자후", radius=240, secs=6,
                      text="다리 위의 장비가 눈을 부릅뜨자 추격하던 기병이 멈춰 선다.")],
    "chibi": [
        dict(who="방통", face=SHU, by=WU, at=45, kind="slow", title="방통의 연환계", power=0.65, secs=150,
             text="전선을 쇠사슬로 묶은 조조의 함대가 느려지고 흔들린다."),
        dict(who="황개", face=WU, by=WU, at=100, kind="fire", title="황개의 화선과 동남풍", radius=300, power=230, secs=12,
             text="거짓 항복한 황개의 불배가 동남풍을 타고 조조의 함대를 삼킨다."),
        dict(who="주유", face=WU, by=WU, at=170, kind="fire", title="적벽의 불길", radius=260, power=200, secs=10,
             text="강 위의 불길이 육지의 진영까지 번진다."),
    ],
    "guandu": [dict(who="조조", face=WEI, by=WEI, at=130, kind="supply", title="오소 기습", power=4500,
                    text="조조가 직접 오소의 군량 창고를 불태워 원소군이 굶주린다."),
               dict(by=WEI, at=135, quiet=True, kind="fire", title="오소의 불길", radius=220, power=140, secs=9,
                    text="순우경이 지키던 군량 더미가 타오른다.")],
    "xiapi": [dict(who="조조", face=WEI, by=WEI, at=90, kind="flood", title="사수와 기수의 수공", radius=240, power=110, secs=10,
                   text="물길을 끌어 하비성 일대가 물바다가 된다.")],
    "fancheng": [dict(who="관우", face=SHU, by=SHU, at=95, kind="flood", title="관우의 칠군수몰", radius=280, power=140, secs=12,
                      text="큰비로 불어난 한수가 위의 칠군을 휩쓴다.")],
    "yiling": [dict(who="육손", face=WU, by=WU, at=170, kind="fire", title="육손의 연영 화공", radius=280, power=160, secs=12,
                    text="칠백 리 숲의 진영이 불길에 휩싸인다.")],
    "weishui": [dict(who="가후", face=WEI, by=WEI, at=90, kind="weaken", title="가후의 이간계", power=0.75, secs=70,
                     text="마초와 한수가 서로를 의심하며 서량군의 손발이 어긋난다.")],
    "hanzhong": [dict(who="조운", face=SHU, by=SHU, at=140, kind="stun", title="조운의 공성계", radius=280, secs=7,
                      text="빈 진영의 문을 활짝 열어 두자 위군이 복병을 의심해 멈춘다.")],
    "dingjun": [dict(who="법정", face=SHU, by=SHU, at=60, kind="inspire", title="법정의 지휘", power=1.3, secs=45,
                     text="높은 산 위에서 흔드는 깃발에 촉군의 사기가 하늘을 찌른다.")],
    "jiameng": [dict(who="장임", face=LIUZHANG, by=LIUZHANG, at=80, kind="weaken", title="낙봉파의 매복", power=0.85, secs=40,
                     text="좁은 길목에 숨어 있던 복병이 화살을 퍼붓는다.")],
    "xuzhou": [dict(who="조조", face=WEI, by=WEI, at=100, kind="inspire", title="복수의 군세", power=1.25, secs=40,
                    text="아버지의 원수를 갚으려는 조조군의 기세가 사납다.")],
    "yangping": [dict(who="장로", face=ZHANGLU, by=ZHANGLU, at=70, kind="weaken", title="오두미도의 주문", power=0.8, secs=45,
                      text="신도들이 외는 주문이 산골짜기에 울려 퍼진다.")],
}
for _key, _plots in PLOTS.items():
    _WARS[_key]["plots"] = _plots

FINAL_WAR = "chibi"                             # 본편의 마지막 전쟁


def _finish(wars):
    for war in wars.values():
        if "teams" in war:
            war["play"] = tuple(dict.fromkeys(f for team in war["teams"] for f in team if f in FACTIONS))
        else:
            war["play"] = tuple(war["mine"])
    return wars


def _spread(wars, gap=(62, 36), box=(34, 400, 44, 326)):
    """전쟁 지도의 표식이 서로 가리지 않도록 자리를 조금씩 밀어낸다 (정해진 순서대로라 늘 같은 결과)."""
    spots = {k: list(w["spot"]) for k, w in wars.items()}
    for _ in range(400):
        moved = False
        for a in spots:
            for b in spots:
                if a >= b:
                    continue
                dx, dy = spots[b][0] - spots[a][0], spots[b][1] - spots[a][1]
                if abs(dx) < gap[0] and abs(dy) < gap[1]:
                    moved = True
                    # 덜 겹치는 방향으로 민다
                    if (gap[0] - abs(dx)) / gap[0] < (gap[1] - abs(dy)) / gap[1]:
                        push = 1.5 * (1 if dx >= 0 else -1)
                        spots[a][0] -= push
                        spots[b][0] += push
                    else:
                        push = 1.5 * (1 if dy >= 0 else -1)
                        spots[a][1] -= push
                        spots[b][1] += push
        for p in spots.values():
            p[0] = min(max(p[0], box[0]), box[1])
            p[1] = min(max(p[1], box[2]), box[3])
        if not moved:
            break
    for k, war in wars.items():
        war["spot"] = (round(spots[k][0]), round(spots[k][1]))
    return wars


WARS = _spread(_finish(_WARS))
# 적장 보정: 난이도 -> (공격 배율, 받는 피해 배율, 적이 본진을 치러 나서는 시각(초))
LEVELS = {0: (1.0, 1.0, 200), 1: (1.1, 0.9, 150), 2: (1.25, 0.8, 100), 3: (1.4, 0.72, 70)}


def wars_for(faction):
    return [key for key, war in WARS.items() if faction in war["play"]]


def cast(war_id, faction):
    """(아군 편, 적 편): 각각 {세력: 출전 장수 이름들}. 아군 편에서 faction 이 군주이다."""
    war = WARS[war_id]
    if "teams" in war:
        a, b = war["teams"]
        return (a, b) if faction in a else (b, a)
    return war["mine"][faction], war["against"]


def lord_names(war_id, faction):
    """군주 faction 본인이 이 전쟁에서 거느리는 장수 (최대 8명, 숫자 키 1~8)."""
    return list(cast(war_id, faction)[0][faction])[:8]


def level_of(war_id, faction):
    """이 전쟁에서 faction 군주가 맞을 난이도 (군주마다 다를 수 있다)."""
    war = WARS[war_id]
    return war.get("by", {}).get(faction, war["level"])


def base_year(faction, war_id):
    """기지의 때. 다음 전쟁의 해 (모두 마쳤으면 마지막 해)."""
    return WARS[war_id]["year"] if war_id else max(w["year"] for w in WARS.values())


def staff_at(faction, year):
    """그 해에 군주 곁에 있을 만한 장수들 (그 해까지의 전쟁에 군주 편으로 나선 순서, 최대 8명)."""
    seen = []
    for war_id in sorted(wars_for(faction), key=lambda w: WARS[w]["year"]):
        if WARS[war_id]["year"] > year:
            break
        for name in lord_names(war_id, faction):
            if name not in seen and name != LORD_NAMES[faction]:
                seen.append(name)
    return seen[:8] or list(CAMP[faction][:2])


# 군주 곁의 책사: (이 해부터, 이름)
ADVISOR_BY_YEAR = ([(0, "손건"), (207, "제갈량")], [(0, "순욱"), (196, "곽가")], [(0, "장소"), (200, "노숙")])


def advisor_at(faction, year):
    return [n for y, n in ADVISOR_BY_YEAR[faction] if y <= year][-1]


def foe_of(war_id, faction):
    """이 전쟁에서 faction 의 상대 군주(적 편의 맏이)."""
    return next(iter(cast(war_id, faction)[1]))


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

FOOD_PER_ARMY = 2500        # 시작 군량 = 편의 부대 수 x 이 값. 전쟁 중에는 늘지 않는다
REFILL_COST = 0.5           # 병력 1명을 채우는 데 드는 군량
REFILL_RATE = 260.0         # 아군 성에서 초당 채우는 병력
RETREAT_AT = 0.4            # AI 는 병력이 이 비율 아래면 물러난다

MATCH_SECONDS = 1200
