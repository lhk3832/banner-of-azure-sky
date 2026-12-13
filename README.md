# 창천의 깃발

삼국 시대의 무장이 되어 군대를 승리로 이끄는 만화풍 온라인 전쟁 게임입니다. 파이썬 + pygame-ce + Skia.

![전투 장면](screenshots/04_battle.png)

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
| 혼자 하기 (나머지 장수는 AI) | `python main.py` |
| 서버를 열고 친구 받기 | `python main.py --host-lan` |
| 친구 서버에 접속 | `python main.py --connect 192.168.0.5` |
| 화면 없는 전용 서버 | `python main.py --server` |

같은 공유기 안에서 쓰는 것을 전제로 합니다. 로그인(비밀번호)과 암호화가 없으므로 인터넷에 직접 공개하지 마세요.

## 조작

WASD 이동 · 스페이스 공격 · Q/E/R 무장 기술 · 1/2/3 군령 · F 진형 · Z/X/C 모병 · Enter 채팅 ·
H 도움말 · F1 튜토리얼 · T 튜토리얼 건너뛰기 · F12 화면 저장 · Esc 두 번 나가기

## 문서

- [배경](docs/배경.md) · [게임 설정](docs/게임설정.md) · [아트 가이드](docs/아트가이드.md)
- [개발 현황판](docs/ROADMAP.md) · [변경 기록](CHANGELOG.md)

## 글꼴 라이선스

`assets/fonts/`의 Jua와 Black Han Sans는 SIL Open Font License를 따릅니다 (같은 폴더의 `*-OFL.txt`).
