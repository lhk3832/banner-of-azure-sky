"""창천의 깃발 실행기.

    python main.py                       혼자 하기 (내 컴퓨터에 서버를 함께 연다)
    python main.py --host-lan            서버를 열고 같은 공유기의 친구를 받는다
    python main.py --connect 192.168.0.5 친구가 연 서버에 접속한다
    python main.py --server              화면 없이 서버만 실행한다
"""

import argparse
import asyncio
import os
import socket
import sys

from warlord import config as C


def main():
    ap = argparse.ArgumentParser(description="창천의 깃발")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--server", action="store_true", help="서버만 실행")
    mode.add_argument("--connect", metavar="주소", help="다른 서버에 접속")
    mode.add_argument("--host-lan", action="store_true", help="같은 네트워크에 서버 공개")
    ap.add_argument("--port", type=int, default=C.PORT)
    ap.add_argument("--name", default="", help="장수 이름")
    args = ap.parse_args()
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    from warlord.server import GameServer, start_in_thread

    if args.server:
        try:
            asyncio.run(GameServer("0.0.0.0", args.port).run())
        except KeyboardInterrupt:
            pass
        return

    from warlord.client import run_client

    server = thread = None
    if not args.connect:
        host = "0.0.0.0" if args.host_lan else "127.0.0.1"
        try:
            server, thread = start_in_thread(host=host, port=args.port)
        except OSError as exc:
            sys.exit(f"{args.port}번 포트를 열 수 없습니다 (게임이 이미 켜져 있나요?): {exc}")
        if args.host_lan:
            print(f"친구에게 알려 줄 주소 후보: {socket.gethostbyname(socket.gethostname())}")
    try:
        run_client(args.connect or "127.0.0.1", args.port, args.name)
    finally:
        if server:
            server.stopping = True
            thread.join(3)


if __name__ == "__main__":
    main()
