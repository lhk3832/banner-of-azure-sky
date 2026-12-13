# 창천의 깃발

삼국 시대 군주가 되는 3D 실시간 전략 게임. Python 3.13, Panda3D + pygame-ce + skia-python. 사용자와는 한국어로 대화한다.

## 먼저 읽을 것

- `docs/배경.md` 세계관 (시대에 맞지 않는 것은 넣지 않는다)
- `docs/게임설정.md` 규칙과 수치 (`warlord/config.py`와 함께 고친다)
- `docs/아트가이드.md` 그림 원칙
- `docs/ROADMAP.md` 할 일. 작업 전후에 갱신하고 `CHANGELOG.md`에 기록한다

## 명령

PowerShell에서 `python`이 잡히지 않으면 `$env:LOCALAPPDATA\Programs\Python\Python313\python.exe`를 쓴다.

- 실행: `python main.py`
- 테스트: `python -m unittest discover -s tests`
- AI 전투 균형 확인: `python balance_check.py`
- 화면 캡처(창 없이): `python capture.py`

## 구조

- `warlord/world.py` 서버가 판정하는 시뮬레이션. 그래픽·네트워크를 import하지 않는다
- `warlord/server.py`, `client.py` 통신. 클라이언트가 보낸 값은 서버에서 검증한다
- `warlord/models3d.py` 3D 모델, `scene3d.py` 3D 장면, `render.py` 화면 판, `toon.py` 글자·판 그리기
- `warlord/hexmap.py` 육각 지도와 길 찾기
- `warlord/tutorial.py` 튜토리얼 (화면과 무관한 로직)

## 규칙

- 소스는 GitHub `lhk3832/banner-of-azure-sky` (공개 저장소)에서 관리한다. 개인 정보와 `saves/`는 올리지 않는다
- 동작을 바꾸면 테스트를 함께 고치고, 화면을 바꾸면 `capture.py`로 확인한다
