"""도트 그림: 장수, 병사, 말, 얼굴, 성, 나무, 산. 모두 코드로 직접 찍는다."""

import math
import random

import pygame

from . import config as C
from .pixel import INK, outlined, scaled, shade, sprite

SKIN = (232, 180, 136)
STEEL = (206, 214, 226)
IRON = (104, 106, 120)
GOLD = (236, 188, 76)
LEATHER = (112, 70, 44)
WOOD = (130, 90, 54)
BOOT = (52, 36, 36)
HAIR = (40, 28, 30)


def look(beard=None, beard_c=HAIR, helm="general", weapon="spear", horse=(116, 70, 42), skin=SKIN,
         robe=None, armor=(128, 104, 82), patch=False, wide=False, cape=True):
    return dict(beard=beard, beard_c=beard_c, helm=helm, weapon=weapon, horse=horse, skin=skin, robe=robe,
                armor=armor, patch=patch, wide=wide, cape=cape)


LOOKS = {
    "유비": look(helm="crown", weapon="sword", horse=(232, 224, 210), armor=(186, 158, 100)),
    "조조": look("short", helm="crown", weapon="sword", horse=(62, 46, 44), armor=(98, 92, 124)),
    "손권": look("short", beard_c=(120, 46, 72), helm="crown", weapon="sword", horse=(156, 98, 56),
               armor=(182, 138, 70)),
    "제갈량": look("short", helm="scholar", weapon="fan", robe=(232, 234, 228), armor=(176, 190, 182), cape=False),
    "곽가": look(helm="scholar", weapon="fan", robe=(80, 108, 166), armor=(140, 148, 170), cape=False),
    "노숙": look("long", helm="scholar", weapon="fan", robe=(158, 66, 52), armor=(176, 130, 96), cape=False),
    "관우": look("long", helm="scarf", weapon="guandao", horse=(170, 52, 32), skin=(198, 98, 72), wide=True),
    "장비": look("bushy", helm="band", weapon="serpent", horse=(50, 40, 44), skin=(186, 128, 96), wide=True),
    "조운": look(helm="silver", horse=(236, 232, 224), armor=STEEL, robe=(226, 230, 238)),
    "마초": look(helm="lion", horse=(224, 210, 180), armor=(206, 198, 184)),
    "황충": look("long", beard_c=(226, 224, 218), weapon="guandao", horse=(166, 114, 68), robe=(168, 124, 52)),
    "하후돈": look("short", weapon="guandao", horse=(66, 48, 46), patch=True, armor=IRON),
    "장료": look("short", helm="crest", weapon="halberd", horse=(104, 62, 44), armor=(108, 112, 128)),
    "허저": look("bushy", helm="band", weapon="mace", horse=(58, 46, 40), skin=(204, 142, 104), wide=True,
               cape=False),
    "서황": look("short", helm="silver", weapon="axe", horse=(134, 92, 58), armor=IRON, wide=True),
    "하후연": look("short", helm="crest", weapon="bow", horse=(182, 140, 86)),
    "주유": look(helm="crown", weapon="sword", horse=(240, 232, 216), robe=(208, 68, 54), armor=(166, 82, 58)),
    "감녕": look("short", helm="feather", weapon="mace", horse=(88, 52, 36), skin=(204, 146, 106), wide=True,
               cape=False),
    "태사자": look("short", weapon="halberd", horse=(146, 94, 54)),
    "여몽": look(helm="silver", weapon="sword", horse=(106, 72, 52), armor=(142, 118, 96)),
    "황개": look("long", beard_c=(196, 192, 186), helm="band", weapon="mace", horse=(78, 58, 46), wide=True),
    "장각": look("long", beard_c=(214, 208, 190), helm="turban", weapon="staff", horse=(150, 126, 92),
               robe=(222, 176, 52), armor=(184, 140, 60)),
    "장보": look("short", helm="turban", weapon="sword", horse=(120, 88, 56), robe=(204, 156, 46)),
    "장량": look("bushy", helm="turban", weapon="mace", horse=(90, 66, 48), robe=(204, 156, 46)),
    "위연": look("short", helm="crest", weapon="guandao", horse=(92, 58, 44), skin=(188, 118, 90), wide=True),
    "관평": look(helm="silver", weapon="sword", horse=(150, 96, 60)),
    "주창": look("bushy", helm="band", weapon="bow", horse=(60, 48, 44), skin=(178, 122, 92), wide=True),
    "조인": look("short", helm="silver", weapon="spear", horse=(98, 70, 52), armor=IRON, wide=True),
    "악진": look("short", helm="crest", weapon="mace", horse=(160, 112, 70)),
    "우금": look("long", helm="general", weapon="bow", horse=(82, 60, 48), armor=(116, 112, 120)),
    "정보": look("long", beard_c=(172, 166, 160), helm="silver", weapon="serpent", horse=(128, 86, 54)),
    "한당": look("short", helm="band", weapon="bow", horse=(170, 126, 82)),
    "능통": look(helm="feather", weapon="halberd", horse=(188, 150, 104)),
    "관해": look("bushy", helm="turban", weapon="axe", horse=(84, 62, 46), wide=True),
    "파재": look("short", helm="turban", weapon="spear", horse=(122, 94, 62)),
    "장만성": look(helm="turban", weapon="bow", horse=(140, 108, 70)),
    "원상": look(helm="crown", weapon="bow", horse=(226, 214, 196), armor=(170, 140, 180)),
    "원담": look("short", helm="crest", weapon="halberd", horse=(120, 84, 60)),
    "고간": look("short", helm="silver", weapon="spear", horse=(96, 66, 50)),
    "심배": look("long", helm="scholar", weapon="bow", horse=(150, 120, 90)),
    "순우경": look("bushy", weapon="spear", horse=(78, 56, 44), wide=True),
    "원희": look("short", weapon="sword", horse=(146, 104, 70)),
    "답돈": look("bushy", helm="lion", weapon="axe", horse=(70, 52, 42), skin=(186, 130, 96), wide=True),
    "누반": look("short", helm="feather", weapon="mace", horse=(176, 132, 86), skin=(190, 136, 100)),
    "소복연": look(helm="band", weapon="bow", horse=(134, 96, 64), skin=(188, 134, 100)),
    "난루": look("short", helm="lion", weapon="spear", horse=(104, 76, 54), skin=(184, 128, 94)),
    "팽호": look("bushy", helm="band", weapon="spear", horse=(92, 66, 48), skin=(178, 120, 88), cape=False),
    "비잔": look("short", helm="feather", weapon="bow", horse=(110, 78, 54), skin=(182, 124, 90), cape=False),
    "조랑": look(helm="band", weapon="axe", horse=(134, 90, 58), skin=(184, 126, 92), cape=False),
    "엄백호": look("long", helm="lion", weapon="mace", horse=(214, 204, 188), skin=(186, 130, 96), wide=True),
    "마둔": look("short", helm="band", weapon="mace", horse=(68, 50, 42), skin=(176, 118, 86), cape=False),
    "보둔": look(helm="band", weapon="bow", horse=(152, 110, 74), skin=(180, 122, 90), cape=False),
    "황조": look("long", beard_c=(150, 140, 136), helm="general", weapon="bow", horse=(94, 68, 52)),
    "진취": look("short", helm="crest", weapon="guandao", horse=(166, 116, 72)),
    "장석": look(helm="silver", weapon="axe", horse=(120, 86, 60)),
    "등룡": look("bushy", helm="feather", weapon="halberd", horse=(76, 56, 46)),
    "소비": look("short", weapon="sword", horse=(184, 146, 104)),

    # ---- 책사
    "가후": look("short", helm="scholar", weapon="fan", robe=(88, 96, 150), armor=(130, 140, 170), cape=False),
    "방통": look("bushy", helm="scholar", weapon="fan", robe=(96, 130, 100), armor=(150, 170, 150), cape=False),
    "법정": look("short", helm="scholar", weapon="fan", robe=(108, 150, 112), armor=(150, 172, 150), cape=False),
    "손건": look("short", helm="scholar", weapon="fan", robe=(110, 150, 120), armor=(150, 170, 150), cape=False),
    "순욱": look("short", helm="scholar", weapon="fan", robe=(70, 100, 170), armor=(140, 150, 180), cape=False),
    "장소": look("long", beard_c=(206, 200, 188), helm="scholar", weapon="fan", robe=(176, 72, 58), armor=(180, 130, 100), cape=False),
    # ---- 한 관군
    "황보숭": look("long", beard_c=(214, 208, 196), helm="general", weapon="sword", horse=(150, 112, 76), armor=(154, 66, 56)),
    "주준": look("short", beard_c=(110, 96, 88), helm="general", weapon="spear", horse=(112, 80, 56), armor=(142, 72, 58)),
    "노식": look("long", beard_c=(214, 208, 196), helm="scholar", weapon="sword", horse=(176, 150, 112), robe=(120, 96, 78), cape=False),
    # ---- 촉
    "유봉": look(helm="silver", weapon="spear", horse=(150, 100, 64)),
    "요화": look("short", helm="band", weapon="spear", horse=(88, 64, 50), wide=True),
    "미방": look("short", helm="general", weapon="sword", horse=(176, 136, 90)),
    "부사인": look(helm="general", weapon="spear", horse=(130, 96, 66)),
    "황권": look("short", helm="scholar", weapon="bow", horse=(160, 128, 96), robe=(96, 112, 138), cape=False),
    "풍습": look("short", helm="crest", weapon="spear", horse=(110, 78, 54)),
    "장남": look(helm="band", weapon="spear", horse=(98, 70, 52)),
    "오반": look("short", helm="silver", weapon="bow", horse=(144, 104, 68)),
    "관흥": look(helm="scarf", weapon="guandao", horse=(180, 66, 44), skin=(206, 118, 90)),
    "장포": look("bushy", helm="band", weapon="serpent", horse=(64, 50, 46), skin=(194, 136, 100), wide=True),
    "부동": look("short", helm="general", weapon="spear", horse=(120, 86, 60)),
    "마대": look("short", helm="lion", weapon="sword", horse=(204, 184, 148), armor=(196, 188, 170)),
    "엄안": look("long", beard_c=(214, 208, 196), helm="general", weapon="bow", horse=(126, 100, 76), armor=(112, 104, 96)),
    # ---- 위
    "장합": look("short", helm="crest", weapon="spear", horse=(120, 84, 62), armor=(112, 118, 142)),
    "이전": look(helm="scholar", weapon="spear", horse=(150, 118, 86), armor=(120, 128, 140)),
    "조홍": look("short", helm="silver", weapon="sword", horse=(110, 76, 54), armor=IRON),
    "조진": look(helm="general", weapon="bow", horse=(168, 130, 90), armor=(98, 104, 132)),
    "조휴": look(helm="silver", weapon="sword", horse=(214, 202, 184), armor=(104, 112, 138)),
    "문빙": look("short", helm="general", weapon="halberd", horse=(92, 66, 50)),
    "방덕": look("short", helm="lion", weapon="guandao", horse=(46, 38, 40), skin=(196, 140, 104), armor=(88, 88, 100), wide=True),
    "전위": look("bushy", helm="band", weapon="axe", horse=(54, 44, 40), skin=(202, 140, 104), wide=True, armor=IRON),
    # ---- 오
    "손견": look("short", beard_c=(60, 40, 36), helm="band", weapon="sword", horse=(150, 98, 60), wide=True, armor=(176, 72, 58)),
    "손책": look(helm="crest", weapon="halberd", horse=(190, 142, 90), armor=(204, 96, 66)),
    "주태": look("bushy", helm="band", weapon="sword", horse=(96, 70, 54), wide=True, skin=(200, 136, 100)),
    "장흠": look("short", helm="general", weapon="bow", horse=(130, 96, 66), armor=(160, 84, 62)),
    "반장": look("short", helm="silver", weapon="guandao", horse=(104, 74, 56), armor=(170, 80, 60)),
    "육손": look(helm="scholar", weapon="sword", horse=(216, 206, 188), robe=(196, 92, 70), cape=False),
    "서성": look("short", helm="general", weapon="bow", horse=(138, 106, 72), armor=(150, 84, 64)),
    "정봉": look(helm="feather", weapon="spear", horse=(112, 80, 58)),
    "손환": look(helm="silver", weapon="sword", horse=(176, 134, 90)),
    "주환": look("short", helm="crest", weapon="sword", horse=(150, 112, 76)),
    "동습": look("bushy", helm="band", weapon="spear", horse=(80, 60, 48), wide=True),
    "주연": look("short", helm="general", weapon="spear", horse=(124, 92, 64)),
    # ---- 동탁군, 여포군
    "동탁": look("bushy", beard_c=(60, 44, 40), helm="lion", weapon="halberd", horse=(60, 48, 46), wide=True, armor=(70, 54, 62), robe=(110, 56, 78)),
    "여포": look(helm="feather", weapon="halberd", horse=(176, 40, 30), armor=(176, 120, 60), robe=(226, 112, 44)),
    "화웅": look("bushy", helm="crest", weapon="guandao", horse=(66, 52, 48), wide=True, armor=(84, 60, 70)),
    "이각": look("short", helm="general", weapon="spear", horse=(100, 74, 56), armor=(88, 64, 72)),
    "곽사": look("short", helm="general", weapon="sword", horse=(120, 90, 66), armor=(88, 64, 72)),
    "장제": look(helm="crest", weapon="spear", horse=(96, 70, 54), armor=(88, 64, 72)),
    "번조": look("short", helm="band", weapon="mace", horse=(90, 66, 50), armor=(88, 64, 72)),
    "서영": look("short", helm="crest", weapon="spear", horse=(78, 58, 48), armor=(90, 66, 74), wide=True),
    "호진": look(helm="general", weapon="spear", horse=(110, 80, 58), armor=(90, 66, 74)),
    "고순": look("short", helm="silver", weapon="spear", horse=(150, 118, 86), armor=(184, 108, 56)),
    "성렴": look(helm="general", weapon="spear", horse=(130, 98, 70), armor=(184, 108, 56)),
    "위속": look("short", helm="scholar", weapon="bow", horse=(150, 120, 90), armor=(184, 108, 56)),
    "후성": look(helm="band", weapon="spear", horse=(104, 76, 56), armor=(184, 108, 56)),
    "송헌": look("short", helm="crest", weapon="sword", horse=(86, 64, 50), armor=(184, 108, 56)),
    "장패": look("short", helm="band", weapon="spear", horse=(116, 84, 60), armor=(180, 120, 68), wide=True),
    # ---- 원소군, 원술군
    "원소": look("short", helm="crown", weapon="sword", horse=(228, 218, 200), armor=(160, 120, 180), robe=(142, 90, 176)),
    "안량": look("bushy", helm="lion", weapon="guandao", horse=(60, 48, 44), wide=True, armor=(120, 90, 140)),
    "문추": look("short", helm="crest", weapon="spear", horse=(88, 66, 52), wide=True, armor=(120, 90, 140)),
    "고람": look("short", helm="silver", weapon="spear", horse=(130, 98, 70), armor=(120, 90, 140)),
    "국의": look("long", helm="general", weapon="bow", horse=(116, 86, 62), armor=(120, 90, 140)),
    "여광": look(helm="general", weapon="spear", horse=(100, 72, 54), armor=(120, 90, 140)),
    "여상": look("short", helm="band", weapon="sword", horse=(110, 82, 60), armor=(120, 90, 140)),
    "마연": look(helm="band", weapon="bow", horse=(134, 100, 70), armor=(120, 90, 140)),
    "장의": look("short", helm="general", weapon="spear", horse=(90, 68, 52), armor=(120, 90, 140)),
    "원술": look("short", helm="crown", weapon="sword", horse=(190, 150, 100), armor=(210, 140, 80), robe=(208, 130, 70)),
    "기령": look("bushy", helm="lion", weapon="halberd", horse=(84, 62, 48), wide=True, armor=(190, 120, 70)),
    "뇌박": look("short", helm="band", weapon="spear", horse=(112, 82, 60), armor=(190, 120, 70)),
    "진란": look(helm="general", weapon="spear", horse=(130, 96, 68), armor=(190, 120, 70)),
    "교유": look("short", helm="general", weapon="mace", horse=(100, 74, 56), armor=(190, 120, 70)),
    "양홍": look("long", helm="scholar", weapon="bow", horse=(160, 128, 96), armor=(190, 120, 70), cape=False),
    # ---- 유표군, 유장군
    "유표": look("long", beard_c=(190, 184, 172), helm="scholar", weapon="sword", horse=(176, 148, 112), robe=(52, 150, 150), cape=False),
    "채모": look("short", helm="scholar", weapon="bow", horse=(150, 120, 90), armor=(70, 132, 132)),
    "장윤": look("short", helm="general", weapon="spear", horse=(110, 80, 58), armor=(70, 132, 132)),
    "유장": look(helm="scholar", weapon="sword", horse=(190, 168, 130), robe=(162, 176, 64), cape=False),
    "장임": look("short", helm="crest", weapon="bow", horse=(100, 76, 58), armor=(116, 128, 60)),
    "냉포": look("bushy", helm="band", weapon="spear", horse=(88, 66, 52), wide=True, armor=(116, 128, 60)),
    "등현": look("short", helm="general", weapon="spear", horse=(118, 88, 64), armor=(116, 128, 60)),
    "오의": look(helm="silver", weapon="sword", horse=(140, 108, 76), armor=(116, 128, 60)),
    "오란": look("short", helm="band", weapon="spear", horse=(96, 70, 54), armor=(116, 128, 60)),
    "뇌동": look("short", helm="general", weapon="halberd", horse=(106, 78, 58), armor=(116, 128, 60)),
    # ---- 서량군, 공손찬군, 장로군
    "마등": look("short", beard_c=(110, 100, 92), helm="lion", weapon="halberd", horse=(194, 170, 130), skin=(196, 140, 104), armor=(176, 134, 92), wide=True),
    "한수": look("long", beard_c=(150, 140, 130), helm="lion", weapon="spear", horse=(150, 118, 84), skin=(194, 138, 102), armor=(176, 134, 92)),
    "성의": look("short", helm="band", weapon="bow", horse=(130, 100, 72), skin=(192, 136, 100), armor=(176, 134, 92)),
    "양추": look("bushy", helm="lion", weapon="spear", horse=(86, 64, 50), skin=(194, 136, 100), armor=(176, 134, 92), wide=True),
    "마완": look(helm="band", weapon="sword", horse=(120, 92, 66), skin=(192, 136, 100), armor=(176, 134, 92)),
    "공손찬": look("short", helm="silver", weapon="spear", horse=(240, 238, 232), armor=(214, 214, 224), robe=(226, 228, 238)),
    "엄강": look("bushy", helm="band", weapon="spear", horse=(226, 222, 214), armor=(200, 200, 212), wide=True),
    "전해": look("short", helm="general", weapon="bow", horse=(232, 228, 220), armor=(200, 200, 212)),
    "장로": look("long", beard_c=(60, 44, 40), helm="scholar", weapon="staff", horse=(170, 140, 106), robe=(178, 84, 148), cape=False),
    "양임": look("bushy", helm="crest", weapon="spear", horse=(78, 60, 48), wide=True, armor=(150, 86, 130)),
    "양앙": look("short", helm="band", weapon="spear", horse=(110, 84, 62), armor=(150, 86, 130)),
    "팽탈": look("short", helm="turban", weapon="spear", horse=(116, 90, 62), robe=(204, 156, 46)),
    "부장 병": look("short", weapon="bow"),
    "부장 정": look(weapon="spear"),
    "부장 무": look("bushy", weapon="mace"),
    "부장 갑": look("short"),
    "부장 을": look(helm="silver", weapon="sword"),
}
_cache = {}
ERA = None                  # 지금 그리는 때(서기). 장수의 나이가 얼굴에 나타난다
ERA_HOOKS = []              # 때가 바뀌면 비워야 하는 다른 그림 저장소들
BORN = {                    # 태어난 해 (대략)
    "유비": 161, "관우": 160, "장비": 165, "조운": 168, "마초": 176, "황충": 148, "위연": 175, "관평": 178,
    "주창": 165, "유봉": 190, "미방": 165, "황권": 170, "엄안": 150, "요화": 170, "마대": 180, "관흥": 205,
    "장포": 205, "풍습": 180, "손건": 150, "제갈량": 181,
    "조조": 155, "하후돈": 158, "하후연": 160, "조인": 168, "장료": 169, "허저": 170, "서황": 170, "악진": 165,
    "우금": 160, "장합": 167, "이전": 175, "조홍": 155, "전위": 160, "방덕": 170, "문빙": 170, "조진": 185,
    "조휴": 180, "곽가": 170, "순욱": 163,
    "손견": 155, "손책": 175, "손권": 182, "주유": 175, "감녕": 170, "태사자": 166, "여몽": 178, "황개": 145,
    "정보": 145, "한당": 150, "능통": 180, "주태": 170, "육손": 183, "반장": 180, "서성": 170, "장흠": 170,
    "노숙": 172, "장소": 156,
    "동탁": 139, "여포": 161, "화웅": 150, "원소": 154, "원술": 155, "안량": 160, "문추": 160, "원담": 175,
    "원상": 178, "유표": 142, "유장": 162, "마등": 156, "한수": 150, "공손찬": 155, "황보숭": 110, "주준": 115,
    "노식": 130, "장각": 140, "장로": 160, "답돈": 160, "장임": 165,
}
WHITE = (214, 208, 196)


def set_era(year):
    """그림의 때를 바꾼다. 바뀌면 이미 만든 그림을 버리고 다시 그린다."""
    global ERA
    if year != ERA:
        ERA = year
        _cache.clear()
        for hook in ERA_HOOKS:
            hook()


def aged(name, lk):
    """ERA 때의 나이에 맞게 수염과 머리색을 바꾼 모습."""
    born = BORN.get(name)
    if ERA is None or born is None:
        return lk
    age = ERA - born
    lk = dict(lk)
    if age >= 60:
        lk["beard_c"] = WHITE
        lk["beard"] = lk["beard"] or "short"
    elif age >= 50:
        lk["beard_c"] = tuple((a + b) // 2 for a, b in zip(lk["beard_c"], WHITE))
        lk["beard"] = lk["beard"] or ("short" if age >= 55 else None)
    elif age < 20 and name not in ("관우", "장비"):
        lk["beard"] = None
    lk["old"] = age
    return lk


def cached(fn):
    def wrapper(*args):
        key = (fn.__name__, args)
        if key not in _cache:
            _cache[key] = fn(*args)
        return _cache[key]

    return wrapper


# ------------------------------------------------------------------ 사람
# C 옷 c 옷 그늘 A 갑옷 a 갑옷 그늘 H 갑옷 빛 G 금 L 가죽 S 살 s 살 그늘 B 신 K 머리카락 E 눈 W 흰자
BODY = [
    "......KKKK......",
    ".....KKKKKK.....",
    "....KKKKKKKK....",
    "....KSSSSSSK....",
    "....KSWESWESK...",
    "....KSSSSSSK....",
    ".....SSssSS.....",
    "......SSSS......",
    "...CCCWSSWCCC...",
    "..AAAACWWCAAAA..",
    ".AHHAAAAAAAAHHA.",
    ".AaaAHHHHHHAaaA.",
    ".CC.AAAAAAAA.CC.",
    ".CC.AaAAAAaA.CC.",
    ".LL.GGGGGGGG.LL.",
    ".SS.AHAccAHA.SS.",
    "....AaAccAaA....",
    "...CAAACCAAAC...",
    "...CCCCccCCCC...",
    "...CCcCccCcCC...",
    ".....cc..cc.....",
]
LEGS = [
    ["....ccc..ccc....", "....BB....BB....", "....BB....BB....", "...BBB....BBB..."],
    ["...ccc....cc....", "...BB.....BB....", "..BB......BB....", "..BBB.....BBB..."],
    [".....cc..ccc....", ".....BB....BB...", ".....BB.....BB..", "....BBB.....BBB."],
]
HEADS = {       # 머리에 덧그리는 것. (시작 줄, 그림). 줄 0 이 머리 꼭대기
    "crown": (-3, ["......G..G......", "......GGGG......", "......GRRG......", ".....GGGGGG....."]),
    "scholar": (-3, ["......MMMM......", ".....MMMMMM.....", ".....MMmmMM.....", "....MMMMMMMM...."]),
    "general": (-3, [".......PP.......", "......PPPP......", "......MMMM.P....", ".....MMMMMMP....",
                     "....MGGGGGGM....", "....M......M....", "....m......m...."]),
    "silver": (-3, [".......PP.......", "......PPPP......", "......MMMM......", ".....MMMMMM.....",
                    "....MGGGGGGM....", "....M......M....", "....m......m...."]),
    "crest": (-3, ["......PPPP......", "......PPPP......", "......MMMM......", ".....MMMMMM.....",
                   "....MGGGGGGM....", "....M......M....", "....m......m...."]),
    "lion": (-2, [".....OOOOOO.....", "...OOOMMMMOOO...", "...OOMMMMMMOO...", "...OMGGGGGGMO...",
                  "...OO......OO...", "...O........O..."]),
    "soldier": (-2, [".......PP.......", "......MMMM......", ".....MMMMMM.....", "....MmmmmmmM....",
                     "....M......M...."]),
    "scarf": (-4, ["......MMMM......", ".....MMMMMM.....", ".....MMMMMM.....", ".....mmmmmm.....",
                   "....MMMMGMMMM...", "....MMMMMMMM....", "..MM........MM..", "..M..........M..",
                   "..M..........M.."]),
    "band": (-2, ["......KKK.......", "......KKKK......", "................", "................",
                  "....PPPPPPPP...."]),
    "feather": (-5, ["..WW........PP..", "..WWW......PPP..", "...WW......PP...", "....WW....PP....",
                     "................", "................", "......KKKK......", "....PPPPPPPP...."]),
    "turban": (-2, [".....MMMMM......", "....MMMmMMMM....", "....MMMMMMMM.MM.", "....MmMMMMmM..M."]),
}
BEARDS = {
    "short": (6, ["....K.KKKK.K....", ".....KKKKKK.....", "......KKKK......", ".......KK......."]),
    "long": (6, ["....KK.KK.KK....", ".....KKKKKK.....", ".....KKKKKK.....", ".....KKKKKK.....",
                 "......KKKK......", "......KKKK......", "......KKK.......", ".......KK.......",
                 ".......K........"]),
    "bushy": (5, ["...K........K...", "...KK.KKKK.KK...", "..KKKKKKKKKKKK..", "...KKKKKKKKKK...",
                  "..K.KKKKKKKK.K..", ".....K.KK.K....."]),
}
CANVAS_W, CANVAS_H, OX, OY = 32, 34, 8, 8


def _weapon(image, kind, frame):
    """오른손(화면 왼쪽)에 든 무기."""
    hx, hy = OX + 1, OY + 15
    line = pygame.draw.line
    put = image.set_at
    if kind == "bow":
        pygame.draw.lines(image, WOOD, False, [(hx + 1, hy - 10), (hx - 3, hy - 6), (hx - 4, hy),
                                               (hx - 3, hy + 6), (hx + 1, hy + 10)], 2)
        line(image, (232, 228, 214), (hx + 1, hy - 10), (hx + 1, hy + 10))
        return
    if kind == "fan":
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (-2, -1), (-1, -1), (0, -1), (1, -1), (2, -1), (-3, -2), (-2, -2),
                       (-1, -2), (0, -2), (1, -2), (2, -2), (-2, -3), (-1, -3), (0, -3), (1, -3), (-1, -4), (0, -4)):
            put((hx + dx, hy + dy), (244, 244, 236) if (dx + dy) % 2 else (214, 218, 214))
        line(image, WOOD, (hx, hy + 1), (hx, hy + 3))
        return
    if kind == "sword":
        line(image, STEEL, (hx, hy - 3), (hx - 3, hy - 13), 2)
        put((hx - 4, hy - 14), STEEL)
        line(image, GOLD, (hx - 2, hy - 2), (hx + 2, hy - 3))
        line(image, LEATHER, (hx, hy - 1), (hx + 1, hy + 2))
        return
    top = OY - 6 if kind not in ("mace", "axe") else OY + 1
    line(image, WOOD, (hx, top + 5), (hx, OY + 26), 1)
    if kind == "spear":
        pygame.draw.polygon(image, STEEL, [(hx, top - 1), (hx - 2, top + 3), (hx, top + 5), (hx + 2, top + 3)])
        line(image, (210, 46, 40), (hx - 1, top + 6), (hx + 1, top + 6))
        line(image, (170, 36, 32), (hx - 2, top + 8), (hx - 1, top + 7))
    elif kind == "guandao":
        pygame.draw.polygon(image, STEEL, [(hx, top - 1), (hx - 5, top + 3), (hx - 5, top + 7), (hx - 2, top + 9),
                                           (hx, top + 8), (hx + 2, top + 4), (hx, top + 4)])
        line(image, GOLD, (hx - 1, top + 9), (hx + 1, top + 9))
        line(image, (210, 46, 40), (hx + 1, top + 10), (hx + 3, top + 13))
    elif kind == "serpent":
        pts = [(hx, top + 9), (hx - 2, top + 7), (hx + 2, top + 4), (hx - 2, top + 1), (hx, top - 2)]
        pygame.draw.lines(image, STEEL, False, pts, 2)
        line(image, (210, 46, 40), (hx - 1, top + 10), (hx + 1, top + 10))
    elif kind == "halberd":
        line(image, STEEL, (hx, top - 1), (hx, top + 6), 2)
        pygame.draw.polygon(image, STEEL, [(hx - 2, top + 3), (hx - 6, top + 1), (hx - 6, top + 9), (hx - 2, top + 6)])
        line(image, STEEL, (hx + 1, top + 5), (hx + 4, top + 5))
    elif kind == "mace":
        pygame.draw.circle(image, IRON, (hx, top + 4), 3)
        for dx, dy in ((0, -4), (4, 0), (-4, 0), (3, -3), (-3, -3), (3, 3), (-3, 3)):
            put((hx + dx, top + 4 + dy), STEEL)
        put((hx - 1, top + 3), STEEL)
    elif kind == "axe":
        pygame.draw.polygon(image, STEEL, [(hx, top + 1), (hx - 6, top - 2), (hx - 7, top + 4), (hx - 4, top + 8),
                                           (hx, top + 6)])
        line(image, IRON, (hx + 1, top + 3), (hx + 3, top + 3))
    elif kind == "staff":
        pygame.draw.circle(image, GOLD, (hx, top + 3), 3, 1)
        put((hx, top + 3), (150, 240, 220))
    line(image, SKIN, (hx - 1, hy), (hx + 1, hy))
    del frame


@cached
def figure(name, faction, legs=0, armed=True):
    """서 있는 사람 (32x34 + 테두리). name 이 None 이면 병사."""
    if name is None:
        lk = look(helm="soldier" if faction != C.YELLOW else "turban", cape=False,
                  armor=(130, 112, 96) if faction != C.YELLOW else (146, 112, 68),
                  weapon="spear")
    else:
        lk = aged(name, LOOKS.get(name) or look(helm="turban" if faction == C.YELLOW else "general"))
    cloth = lk["robe"] or C.FACTION_COLORS[faction]
    metal = {"silver": STEEL, "lion": GOLD, "crest": IRON, "general": (168, 130, 80), "soldier": (132, 134, 148),
             "scholar": (44, 40, 52), "scarf": (52, 134, 80), "turban": (232, 188, 52), "crown": GOLD}.get(lk["helm"],
                                                                                                        GOLD)
    plume = {"general": (214, 50, 42), "silver": (244, 244, 250), "crest": cloth, "soldier": cloth,
             "feather": (214, 50, 42), "band": cloth}.get(lk["helm"], cloth)
    hair = lk["beard_c"] if lk["beard"] else HAIR
    armor = lk["armor"]
    palette = {"C": cloth, "c": shade(cloth, 0.68), "A": armor, "a": shade(armor, 0.7), "H": shade(armor, 1.3),
               "G": GOLD, "L": LEATHER, "S": lk["skin"], "s": shade(lk["skin"], 0.82), "B": BOOT,
               "K": (150, 146, 142) if lk.get("old", 0) >= 55 else HAIR,
               "E": INK, "W": (248, 240, 228), "M": metal, "m": shade(metal, 0.7), "P": plume, "R": (206, 50, 44),
               "O": (188, 112, 44)}
    image = pygame.Surface((CANVAS_W, CANVAS_H), pygame.SRCALPHA)
    if lk["cape"]:
        cape = shade(C.FACTION_COLORS[faction], 0.58)
        pygame.draw.polygon(image, cape, [(OX + 3, OY + 9), (OX + 12, OY + 9), (OX + 17 + legs, OY + 22),
                                          (OX + 15, OY + 23), (OX - 1, OY + 23), (OX - 2 - legs, OY + 22)])
    body = BODY + LEGS[legs]
    image.blit(sprite(body, palette), (OX, OY))
    if lk["wide"]:                                  # 덩치 큰 장수는 몸을 넓힌다
        for x, sx in ((OX, OX + 1), (OX + 15, OX + 14)):
            image.blit(image.subsurface((sx, OY + 9, 1, 10)).copy(), (x, OY + 9))
    if lk["helm"] in HEADS:
        start, rows = HEADS[lk["helm"]]
        image.blit(sprite(rows, palette), (OX, OY + start))
    if lk["beard"]:
        start, rows = BEARDS[lk["beard"]]
        image.blit(sprite(rows, {"K": hair}), (OX, OY + start))
    if lk["patch"]:
        for x, y in ((9, 4), (10, 4), (9, 3), (10, 5), (11, 2), (8, 3), (7, 2), (12, 1)):
            image.set_at((OX + x, OY + y), INK)
    if armed:
        _weapon(image, lk["weapon"], legs)
    return outlined(image)


@cached
def portrait(name, faction):
    """얼굴 그림 (26x26)."""
    face = pygame.Surface((24, 24))
    face.fill(shade(C.FACTION_COLORS[faction], 0.45))
    pygame.draw.circle(face, shade(C.FACTION_COLORS[faction], 0.62), (12, 11), 11)
    full = figure(name, faction, 0, False)      # 얼굴을 가리지 않게 무기는 뺀다
    face.blit(full, (0, 0), pygame.Rect(OX + 1 - 3, OY + 1 - 5, 24, 24))
    out = pygame.Surface((26, 26))
    out.fill((214, 170, 84))
    out.blit(face, (1, 1))
    return out


# ------------------------------------------------------------------ 말과 부대
HORSE = [
    "..................mm....",
    "................mmHHH...",
    "...............mmHHHHH..",
    "..............mmHHHEHHH.",
    "..............mHHHHHHHHH",
    ".............mHHHH...HHh",
    "..tt.........HHHH.......",
    ".ttHHHHHHHHHHHHHH.......",
    "ttHHHHBBBBBBHHHHH.......",
    "tt.HHHGBBBBGHHHHH.......",
    "t..HHHHBBBBHHHHHh.......",
    "t..hHHHHHHHHHHHh........",
]
HOOVES = [
    ["...hh.h.....h.hh........", "...h...h....h...h.......", "..h....h...h....h.......", "..kk...kk..kk...kk......"],
    ["....hhh......hhh........", "....h.h......h.h........", "...h...h....h..h........", "...kk..kk...kk.kk......."],
]


@cached
def horse(color, faction, step=0):
    palette = {"H": color, "h": shade(color, 0.68), "m": shade(color, 0.42), "t": shade(color, 0.42),
               "B": C.FACTION_COLORS[faction], "G": GOLD, "E": INK, "k": (44, 32, 32)}
    return sprite(HORSE + HOOVES[step], palette)


@cached
def rider(name, faction, step=0, face=1):
    """말 탄 장수 (전장·행군용)."""
    lk = LOOKS.get(name) or look()
    image = pygame.Surface((36, 38), pygame.SRCALPHA)
    mount = outlined(horse(lk["horse"], faction, step))
    man = figure(name, faction, 0)
    image.blit(mount, (6, 19))
    image.blit(man, (0, 0), pygame.Rect(0, 0, man.get_width(), OY + 18))
    image.blit(mount, (6 + 13, 19 + 6), pygame.Rect(13, 6, 13, 12))      # 말 머리와 목은 사람 앞에
    return pygame.transform.flip(image, True, False) if face < 0 else image


SOLDIER = [
    "....PP....",
    "...MMMM...",
    "..MMMMMM..",
    "..MSSSSM..",
    "..MSESEM..",
    "...SSSS...",
    "..CAAAAC..",
    ".CCAHHACC.",
    ".S.GGGG.S.",
    "...CCCC...",
]
SOLDIER_LEGS = [["...c..c...", "...B..B..."], ["..c....c..", "..B....B.."]]


@cached
def soldier(faction, kind, step=0, face=1):
    cloth = C.FACTION_COLORS[faction]
    metal = (138, 140, 154) if faction != C.YELLOW else (232, 188, 52)
    palette = {"P": cloth, "M": metal, "S": SKIN, "E": INK, "C": cloth, "c": shade(cloth, 0.66), "A": (132, 108, 88),
               "H": (168, 140, 110), "G": GOLD, "B": BOOT}
    body = sprite(SOLDIER + SOLDIER_LEGS[step], palette)
    image = pygame.Surface((22, 20), pygame.SRCALPHA)
    if kind == "cav":
        image.blit(horse((124, 80, 48), faction, step), (-1, 4))
        image.blit(body, (6, 0), pygame.Rect(0, 0, 10, 10))
        pygame.draw.line(image, WOOD, (15, 0), (15, 11))
        image.set_at((15, 0), STEEL)
        out = outlined(image)
    else:
        image = pygame.Surface((14, 16), pygame.SRCALPHA)
        image.blit(body, (2, 3))
        if kind == "spear":
            pygame.draw.line(image, WOOD, (11, 2), (11, 14))
            pygame.draw.line(image, STEEL, (11, 0), (11, 2))
            pygame.draw.rect(image, shade(cloth, 0.8), (1, 8, 4, 5))
            image.set_at((2, 10), GOLD)
        else:
            pygame.draw.lines(image, WOOD, False, [(10, 4), (12, 6), (12, 10), (10, 12)])
            pygame.draw.line(image, (232, 228, 214), (10, 4), (10, 12))
        out = outlined(image)
    return pygame.transform.flip(out, True, False) if face < 0 else out


@cached
def flag(faction, step=0, tall=26):
    image = pygame.Surface((18, tall), pygame.SRCALPHA)
    cloth = C.FACTION_COLORS[faction]
    pygame.draw.line(image, WOOD, (1, 1), (1, tall - 1), 2)
    image.set_at((1, 0), GOLD)
    wave = [0, 1, 1, 0] if step % 2 == 0 else [1, 1, 0, 0]
    for i, dy in enumerate(wave):
        pygame.draw.rect(image, cloth if i % 2 == 0 else shade(cloth, 0.82), (3 + i * 3, 2 + dy, 3, 11))
        pygame.draw.line(image, GOLD, (3 + i * 3, 2 + dy), (5 + i * 3, 2 + dy))
        pygame.draw.line(image, GOLD, (3 + i * 3, 12 + dy), (5 + i * 3, 12 + dy))
    return outlined(image)


# ------------------------------------------------------------------ 지형과 건물
@cached
def tree(variant):
    rng = random.Random(70 + variant)
    image = pygame.Surface((18, 22), pygame.SRCALPHA)
    pygame.draw.rect(image, (104, 70, 46), (8, 15, 3, 6))
    if variant % 2 == 0:                        # 소나무
        base = [(48, 104, 62), (58, 112, 58), (40, 92, 68)][variant % 3]
        for i, (top, half) in enumerate(((0, 4), (4, 6), (9, 8))):
            pygame.draw.polygon(image, shade(base, 1.0 + 0.06 * (2 - i)), [(9, top), (9 - half, top + 8), (9 + half, top + 8)])
            pygame.draw.line(image, shade(base, 0.72), (9 - half + 1, top + 8), (9 + half - 1, top + 8))
            pygame.draw.line(image, shade(base, 1.34), (8, top + 2), (9 - half + 2, top + 6))
    else:
        base = [(92, 142, 60), (130, 148, 56), (80, 128, 66)][variant % 3]
        for dx, dy, r in ((6, 11, 5), (12, 11, 5), (9, 7, 6)):
            pygame.draw.circle(image, base, (dx, dy), r)
        for _ in range(14):
            x, y = rng.randint(4, 12), rng.randint(3, 10)
            image.set_at((x, y), shade(base, 1.3))
        pygame.draw.line(image, shade(base, 0.7), (4, 15), (13, 15))
    return outlined(image, (34, 42, 34))


@cached
def autumn_tree(variant):
    """단풍 든 나무. 소나무는 그대로 푸르다."""
    if variant % 2 == 0:
        return tree(variant)
    image = tree(variant).copy()
    leaf = [(198, 116, 48), (214, 168, 56), (170, 78, 46)][variant % 3]
    for x in range(image.get_width()):
        for y in range(16):
            r, g, b, a = image.get_at((x, y))
            if a and g > r and g > b:
                image.set_at((x, y), (*shade(leaf, g / 130), a))
    return image


@cached
def mountain(variant):
    rng = random.Random(30 + variant)
    image = pygame.Surface((34, 30), pygame.SRCALPHA)
    peak = (16 + rng.randint(-4, 4), 1 + rng.randint(0, 3))
    left, right, base = (1, 28), (32, 28), (18, 28)
    stone = [(146, 132, 116), (132, 128, 128), (162, 138, 110)][variant % 3]
    pygame.draw.polygon(image, shade(stone, 1.12), [peak, left, base])
    pygame.draw.polygon(image, shade(stone, 0.72), [peak, base, right])
    for _ in range(26):
        x = rng.randint(5, 28)
        y = rng.randint(10, 26)
        if image.get_at((x, y))[3]:
            image.set_at((x, y), shade(image.get_at((x, y))[:3], rng.choice((0.8, 1.18))))
    for x in range(3, 31, 3):                       # 기슭의 풀
        pygame.draw.circle(image, (86, 122, 62), (x, 27 + rng.randint(-1, 1)), 2)
    pygame.draw.line(image, (228, 224, 212), peak, (peak[0] - 3, peak[1] + 5))
    pygame.draw.line(image, (228, 224, 212), peak, (peak[0] + 1, peak[1] + 3))
    return outlined(image, (48, 40, 42))


def roof(surface, cx, y, half, height, color):
    """처마가 살짝 들린 기와지붕. y 는 용마루 높이."""
    ridge = max(1, half - height)
    pts = [(cx - ridge, y), (cx + ridge, y), (cx + half, y + height - 2), (cx + half + 2, y + height - 3),
           (cx + half, y + height), (cx - half, y + height), (cx - half - 2, y + height - 3), (cx - half, y + height - 2)]
    pygame.draw.polygon(surface, color, pts)
    for x in range(cx - half + 2, cx + half - 1, 3):
        top = y + 1
        if abs(x - cx) > ridge:
            top = y + int((abs(x - cx) - ridge) / max(1, half - ridge) * (height - 2)) + 1
        pygame.draw.line(surface, shade(color, 0.72), (x, top), (x, y + height - 2))
    pygame.draw.line(surface, shade(color, 1.45), (cx - ridge, y), (cx + ridge, y))
    pygame.draw.line(surface, shade(color, 0.5), (cx - half, y + height), (cx + half, y + height))
    for x in (cx - ridge, cx + ridge):
        pygame.draw.rect(surface, GOLD, (x - 1, y - 2, 2, 2))
    pygame.draw.lines(surface, INK, False, [pts[0], pts[1], pts[2], pts[3], pts[4], pts[5], pts[6], pts[7], pts[0]])


def house(surface, x, y, w, tile):
    """x, y 는 바닥 가운데."""
    pygame.draw.rect(surface, INK, (x - w // 2 - 1, y - 9, w + 2, 10))
    pygame.draw.rect(surface, (208, 186, 148), (x - w // 2, y - 8, w, 8))
    pygame.draw.rect(surface, (92, 58, 40), (x - 2, y - 6, 4, 6))
    for dx in (-w // 2 + 2, w // 2 - 5):
        pygame.draw.rect(surface, (104, 72, 48), (x + dx, y - 6, 3, 3))
    roof(surface, x, y - 17, w // 2 + 3, 9, tile)


def wall(surface, rect, color=(178, 166, 146)):
    r = pygame.Rect(rect)
    pygame.draw.rect(surface, INK, r.inflate(2, 2))
    pygame.draw.rect(surface, color, r)
    for row, y in enumerate(range(r.y + 4, r.bottom, 5)):
        pygame.draw.line(surface, shade(color, 0.72), (r.x, y), (r.right - 1, y))
        for x in range(r.x + (row % 2) * 4, r.right, 9):
            pygame.draw.line(surface, shade(color, 0.72), (x, y - 4), (x, y))
    for x in range(r.x, r.right - 2, 6):            # 여장
        pygame.draw.rect(surface, INK, (x - 1, r.y - 4, 5, 4))
        pygame.draw.rect(surface, shade(color, 1.12), (x, r.y - 3, 3, 3))


@cached
def city(faction, hq):
    """성 한 채. HQ 는 112x96, 일반 성은 72x62. 기준점은 가운데."""
    w, h = (112, 96) if hq else (72, 62)
    image = pygame.Surface((w, h), pygame.SRCALPHA)
    tile = shade(C.FACTION_COLORS[faction], 0.74)
    rng = random.Random(faction * 2 + hq)
    cx = w // 2
    pygame.draw.rect(image, (196, 174, 136), (6, 22, w - 12, h - 30))
    wall(image, (6, 22, w - 12, 8))                                   # 뒤 성벽
    for x in (6, w - 12):
        wall(image, (x, 24, 6, h - 36))                               # 옆 성벽
    if hq:
        for x, y in ((28, 46), (84, 46), (26, 68), (86, 68)):
            house(image, x, y, 18, rng.choice([(104, 98, 108), (122, 104, 90)]))
        pygame.draw.rect(image, INK, (cx - 21, 33, 42, 30))
        pygame.draw.rect(image, (178, 62, 46), (cx - 20, 34, 40, 28))
        for x in range(cx - 16, cx + 14, 9):
            pygame.draw.rect(image, (74, 34, 30), (x, 46, 5, 16))
        roof(image, cx, 30, 27, 13, tile)
        pygame.draw.rect(image, INK, (cx - 12, 17, 24, 14))
        pygame.draw.rect(image, (190, 70, 50), (cx - 11, 18, 22, 12))
        for x in range(cx - 8, cx + 6, 7):
            pygame.draw.rect(image, GOLD, (x, 21, 3, 5))
        roof(image, cx, 7, 18, 12, tile)
    else:
        house(image, 22, 40, 16, (110, 100, 100))
        house(image, w - 22, 40, 16, (122, 104, 90))
        pygame.draw.rect(image, INK, (cx - 11, 20, 22, 26))
        pygame.draw.rect(image, (182, 66, 48), (cx - 10, 21, 20, 24))
        pygame.draw.rect(image, (74, 34, 30), (cx - 3, 32, 6, 13))
        roof(image, cx, 11, 17, 12, tile)
    gy = h - 20
    wall(image, (6, gy, w - 12, 16))                                  # 앞 성벽
    gate = 20 if hq else 14
    pygame.draw.rect(image, INK, (cx - gate // 2 - 1, gy + 3, gate + 2, 13))
    pygame.draw.rect(image, (96, 58, 38), (cx - gate // 2, gy + 6, gate, 10))
    pygame.draw.ellipse(image, (96, 58, 38), (cx - gate // 2, gy + 3, gate, 8))
    pygame.draw.line(image, (60, 34, 26), (cx, gy + 4), (cx, gy + 15))
    for x in (cx - 3, cx + 2):
        image.set_at((x, gy + 10), GOLD)
    roof(image, cx, gy - 12, gate // 2 + 8, 10, tile)
    for x in (10, w - 11):                                            # 모서리 망루
        for base in (26, gy + 2):
            pygame.draw.rect(image, INK, (x - 7, base - 8, 14, 10))
            pygame.draw.rect(image, (178, 62, 46), (x - 6, base - 7, 12, 8))
            roof(image, x, base - 17, 8, 9, tile)
    return image
