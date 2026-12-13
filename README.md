# 창천의 깃발

삼국 시대의 **군주**(유비·조조·손권)가 되어 장수들을 지휘하고 적의 본거지를 차지하는 3D 실시간 전략 게임입니다.
파이썬 + Panda3D + pygame-ce + Skia.

![공성 장면](screenshots/05_battle.png)

## 실행

```powershell
pip install -r requirements.txt
```

```powershell
python main.py
```

Windows에서 Skia를 불러오지 못하면 Microsoft Visual C++ 재배포 패키지(x64)를 설치하세요.
`게임시작.bat`을 더블클릭해도 실행됩니다. 처음 하면 책사가 조작법을 차근차근 알려 줍니다.

| 방식 | 명령 |
|---|---|
| 혼자 하기 (다른 두 나라는 AI) | `python main.py` |
| 서버를 열고 친구 받기 | `python main.py --host-lan` |
| 친구 서버에 접속 | `python main.py --connect 192.168.0.5` |
| 화면 없는 전용 서버 | `python main.py --server` |

한 나라에 군주는 한 명입니다(최대 3명). 같은 공유기 안에서 쓰는 것을 전제로 합니다.
로그인(비밀번호)과 암호화가 없으므로 인터넷에 직접 공개하지 마세요.

## 목표

- 적 두 나라의 **본거지**를 모두 차지하면 승리합니다.
- 장수는 한 번 쓰러지면 **다시 살아나지 않습니다**. 적장은 아군 장수보다 훨씬 강합니다.

## 조작

| 하는 일 | 조작 |
|---|---|
| 장수 선택 | 부대나 오른쪽 목록 클릭, `1`~`5` |
| 진군 / 공격 / 점령 | 빈 땅, 적 부대, 성 클릭 |
| 귀환 / 정지 | `R` / `X` |
| 화면 이동 | `WASD`·방향키, 우클릭 끌기, 작은 지도 클릭 |
| 확대·축소 | 마우스 휠 |
| 선택 해제 | 우클릭 |
| 그 밖 | `Space` 선택한 장수 보기 · `Enter` 채팅 · `H` 도움말 · `F1`/`T` 가르침 보기/건너뛰기 · `F12` 화면 저장 · `Esc` 두 번 나가기 |

## 문서

- [배경](docs/배경.md) · [게임 설정](docs/게임설정.md) · [아트 가이드](docs/아트가이드.md)
- [개발 현황판](docs/ROADMAP.md) · [변경 기록](CHANGELOG.md)

## 글꼴 라이선스

`assets/fonts/`의 Jua와 Black Han Sans는 SIL Open Font License를 따릅니다 (같은 폴더의 `*-OFL.txt`).
