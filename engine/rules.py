"""合法手の判定と着手（配置先: engine/rules.py）

各マスから26方向に伸びる直線を一度だけ計算して使い回す。
"""
from functools import lru_cache

from .board import EMPTY, DIRECTIONS


@lru_cache(maxsize=None)
def _ray_table(size, layers):
    """{座標: 直線の組}。直線は近い順の座標列で、挟めない長さ1以下は除く"""
    table = {}
    for z in range(layers):
        for r in range(size):
            for c in range(size):
                rays = []
                for dz, dr, dc in DIRECTIONS:
                    ray = []
                    k, i, j = z + dz, r + dr, c + dc
                    while 0 <= k < layers and 0 <= i < size and 0 <= j < size:
                        ray.append((k, i, j))
                        k, i, j = k + dz, i + dr, j + dc
                    if len(ray) >= 2:
                        rays.append(tuple(ray))
                table[(z, r, c)] = tuple(rays)
    return table


def flips(board, turn, pos):
    """指定色がposに置いたときに反転する座標を返す。"""
    rays = _ray_table(board.size, board.layers).get(pos)
    if rays is None:                      # 盤の外
        return []
    cells = board.cells
    z, r, c = pos
    if cells[z][r][c] != EMPTY:
        return []
    opponent = -turn
    result = []
    for ray in rays:
        k, i, j = ray[0]
        if cells[k][i][j] != opponent:    # 隣が相手の石でなければ終了
            continue
        for n in range(1, len(ray)):
            k, i, j = ray[n]
            value = cells[k][i][j]
            if value == opponent:
                continue
            if value == turn:
                result.extend(ray[:n])
            break
    return result


def _can_capture(cells, rays, turn):
    """1方向でも挟めれば True（反転座標の一覧は作らない）"""
    opponent = -turn
    for ray in rays:
        k, i, j = ray[0]
        if cells[k][i][j] != opponent:
            continue
        for k, i, j in ray:
            value = cells[k][i][j]
            if value != opponent:
                if value == turn:
                    return True
                break
    return False


def valid_moves(board, turn):
    cells = board.cells
    moves = []
    for pos, rays in _ray_table(board.size, board.layers).items():
        z, r, c = pos
        if cells[z][r][c] == EMPTY and _can_capture(cells, rays, turn):
            moves.append(pos)
    return moves


def apply_move(board, turn, pos):
    """合法なら盤面に着手して反転座標を返す。不合法ならNone。"""
    changed = flips(board, turn, pos)
    if not changed:
        return None
    for target in changed + [pos]:
        board.set_at(target, turn)
    return changed