"""비스듬히 내려다보는 시점(등각 투영). 월드 좌표와 화면 좌표를 오간다.

월드는 위에서 본 평면 그대로이고, 화면에서는 45도 돌린 뒤 세로로 눌러 보여 준다.
"""

import math

SCALE = 1.3            # 월드 1 이 화면에서 차지하는 크기
TILT = 0.56            # 세로 눌림 (작을수록 카메라가 낮다)
_A = math.cos(math.pi / 4) * SCALE


def project(x, y):
    return (x - y) * _A, (x + y) * _A * TILT


def to_world_dir(sx, sy):
    """화면에서의 방향(방향키)을 월드의 단위 방향으로 바꾼다."""
    if not sx and not sy:
        return 0.0, 0.0
    x, y = sx + sy / TILT, sy / TILT - sx
    d = math.hypot(x, y)
    return x / d, y / d


def octant(dx, dy):
    """월드 방향을 0~7 의 여덟 방위로 줄인다."""
    return round(math.atan2(dy, dx) / (math.pi / 4)) % 8


def facing(heading):
    """방위(0~7)를 화면에서 보이는 모습 (좌우 1/-1, 뒷모습 여부)으로 바꾼다."""
    sx, sy = project(math.cos(heading * math.pi / 4), math.sin(heading * math.pi / 4))
    side = 1 if sx >= -1e-6 else -1
    return side, sy < -0.3
