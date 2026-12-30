from functools import lru_cache

from engine.board import BLACK, WHITE, DIRECTIONS
from engine.rules import valid_moves

# ---------- パラメータ ----------
# 対戦で調整する係数。benchmark.py の --a / --b で上書きできる
DEFAULT_WEIGHTS = {
    "disk": 0.025,     # 石差 × 残り空きマス数
    "mobility": 1.5,   # 合法手の数の差
    "corner": 8,       # 位置の重み（盤の端に接する面の数が 3 / 2 / 1 / 0）
    "edge": 2,
    "face": 1,
    "inner": 0,
    "stable": 0.8,     # 確定石の差 × 残り空きマス数
    "retro": 120,      # 遡及の一石を温存していることへの加点
}
WIN = 1_000_000        # 終局の勝敗ボーナス
AXES = [d for d in DIRECTIONS if d > (0, 0, 0)]   # 13本の直線


def positional_score(board, color, weights=DEFAULT_WEIGHTS):
    """盤面上の位置による評価値を計算する。"""
    table = [weights[k] for k in ("inner", "face", "edge", "corner")]
    score = 0
    for z, layer in enumerate(board.cells):
        for r, row in enumerate(layer):
            for c, value in enumerate(row):
                if value == color:
                    score += table[(z in (0, board.layers - 1))
                                   + (r in (0, board.size - 1))
                                   + (c in (0, board.size - 1))]
    return score


@lru_cache(maxsize=None)
def _line_table(size, layers):
    """(座標一覧, 直線一覧, 各マスの軸ごとの (直線番号, 前の隣, 後の隣)) を作る。-1 は盤外"""
    cells = [(z, r, c) for z in range(layers) for r in range(size) for c in range(size)]
    index = {pos: i for i, pos in enumerate(cells)}
    lines, numbers = [], {}
    links = [[] for _ in cells]
    for dz, dr, dc in AXES:
        for i, (z, r, c) in enumerate(cells):
            plus = index.get((z + dz, r + dr, c + dc), -1)
            minus = index.get((z - dz, r - dr, c - dc), -1)
            if (i, dz, dr, dc) not in numbers:          # 新しい直線
                k = (z, r, c)
                while (k[0] - dz, k[1] - dr, k[2] - dc) in index:
                    k = (k[0] - dz, k[1] - dr, k[2] - dc)
                line = []
                while k in index:
                    line.append(index[k])
                    numbers[(index[k], dz, dr, dc)] = len(lines)
                    k = (k[0] + dz, k[1] + dr, k[2] + dc)
                lines.append(tuple(line))
            links[i].append((numbers[(i, dz, dr, dc)], plus, minus))
    return cells, lines, links


def stable_stones(board):
    """以後絶対に返らないと言える石（保守的な判定なので漏れはある）"""
    cells, lines, links = _line_table(board.size, board.layers)
    values = [v for layer in board.cells for row in layer for v in row]
    full = [all(values[i] for i in line) for line in lines]
    stable = [False] * len(values)
    pending = [i for i, v in enumerate(values) if v]
    changed = True
    while changed:
        changed, rest = False, []
        for i in pending:
            color = values[i]
            for line, plus, minus in links[i]:
                # どちらかの隣が盤外か同色の確定石、または直線が埋まっていれば安全
                if not (full[line]
                        or plus < 0 or (stable[plus] and values[plus] == color)
                        or minus < 0 or (stable[minus] and values[minus] == color)):
                    rest.append(i)
                    break
            else:
                stable[i] = changed = True
        pending = rest
    return {cells[i] for i, flag in enumerate(stable) if flag}


def boundary_direction_score(board, color):
    """
    各石について、26方向のうち何方向が盤面外になるかを計算する。
    """
    score = 0
    for z in range(board.layers):
        for r in range(board.size):
            for c in range(board.size):
                if board.at((z, r, c)) != color:
                    continue
                outside_count = 0
                for dz, dr, dc in DIRECTIONS:
                    nz = z + dz
                    nr = r + dr
                    nc = c + dc
                    if not board.inside(nz, nr, nc):
                        outside_count += 1
                score += outside_count
    return score

def terminal_value(state, perspective):
    """終局の値。勝敗を途中局面の評価より必ず優先する"""
    black, white = state.history.final_score()
    diff = black - white if perspective == BLACK else white - black
    return diff + WIN * ((diff > 0) - (diff < 0))


def evaluate(state, perspective, weights=DEFAULT_WEIGHTS):
    """非終局局面の評価値。累積得点差 + 各特徴 × 係数。"""
    black, white = state.history.final_score()
    board = state.board
    empty = board.count(0)
    value = black - white
    value += weights["disk"] * empty * (board.count(BLACK) - board.count(WHITE))
    value += (positional_score(board, BLACK, weights)
              - positional_score(board, WHITE, weights))
    if weights["mobility"]:
        value += weights["mobility"] * (
            len(valid_moves(board, BLACK)) - len(valid_moves(board, WHITE)))
    if weights["stable"]:
        owners = [board.at(p) for p in stable_stones(board)]
        value += weights["stable"] * empty * (owners.count(BLACK) - owners.count(WHITE))
    if weights["retro"]:
        used = state.history.used
        value += weights["retro"] * ((BLACK not in used) - (WHITE not in used))
    return value if perspective == BLACK else -value