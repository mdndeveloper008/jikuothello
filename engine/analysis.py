"""位置の分類と反転の統計（実験で共通利用）"""
from .board import BLACK, WHITE, EMPTY

CATEGORIES = ("内部", "面", "辺", "角")


def classify_position(board, pos):
    z, r, c = pos
    count = ((z in (0, board.layers - 1)) + (r in (0, board.size - 1))
             + (c in (0, board.size - 1)))
    return CATEGORIES[count]


def position_statistics(state, statistics=None):
    """真の記録から、置いた色と位置ごとの反転を集計する"""
    if statistics is None:
        statistics = {color: {name: {"placed": 0, "flipped_stones": 0, "flip_events": 0}
                              for name in CATEGORIES} for color in (BLACK, WHITE)}
    stones = {}      # 座標 -> [置いた色, 反転済みか]
    history = state.history.true
    for previous, current in zip(history, history[1:]):
        for z, layer in enumerate(current):
            for r, row in enumerate(layer):
                for c, after in enumerate(row):
                    before, pos = previous[z][r][c], (z, r, c)
                    if before == after:
                        continue
                    name = classify_position(state.board, pos)
                    if before == EMPTY:
                        statistics[after][name]["placed"] += 1
                        stones[pos] = [after, False]
                    elif pos in stones:
                        owner, flipped = stones[pos]
                        statistics[owner][name]["flip_events"] += 1
                        statistics[owner][name]["flipped_stones"] += not flipped
                        stones[pos][1] = True
    return statistics


def print_statistics(statistics):
    for color, label in ((BLACK, "黒"), (WHITE, "白")):
        print(f"\n【{label}】")
        for name, data in statistics[color].items():
            placed = data["placed"] or 1
            print(f"{name}: 配置={data['placed']}, "
                  f"反転率={data['flipped_stones'] / placed * 100:.1f}%, "
                  f"平均反転回数={data['flip_events'] / placed:.3f}")
