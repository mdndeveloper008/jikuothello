from dataclasses import dataclass
from .board import Board, BLACK, WHITE
from .rules import flips

@dataclass
class Snapshot:
    board: Board
    turn: int
    last_move: tuple | None
    passed: bool = False
    def copy(self):
        return Snapshot(
            board=self.board.copy(),
            turn=self.turn,
            last_move=self.last_move,
            passed=self.passed,
        )
    def count(self, color):
        return self.board.count(color)

class History:
    """
    true: 実際に起きた盤面の不変記録。
    retro: 「遡及の一石」によって過去を書き換えられる記録。
    """
    def __init__(self, game):
        self.true = []
        self.retro = []
        self.used = set()
        self.retro_total = {BLACK: 0, WHITE: 0}   # 遡及の記録の石数の累計
        self.add(game)
    def add(self, game):
        self.true.append(game.board.frozen())
        self.retro.append(
            Snapshot(
                board=game.board.copy(),
                turn=game.turn,
                last_move=game.last_move,
                passed=game.passed,
            )
        )
        for color in (BLACK, WHITE):
            self.retro_total[color] += self.retro[-1].count(color)

    def candidates(self, color, flipped_positions):
        if color in self.used:
            return []
        candidates = []
        for pos in flipped_positions:
            if any(
                snapshot.board.at(pos) == color
                for snapshot in self.retro[:-1]
            ):
                candidates.append(pos)
        return candidates
    def _rewrite(self, color, pos, stop):
        """pos が color だった直近の記録の次から、stop の手前までを書き換える"""
        z, r, c = pos
        previous = [i for i in range(stop) if self.retro[i].board.cells[z][r][c] == color]
        if not previous:
            return {}
        result = {}
        for n in range(max(previous) + 1, stop):
            new = self.retro[n].copy()
            new.board.set_at(pos, 0)
            new.turn = color
            for target in flips(new.board, color, pos) + [pos]:
                new.board.set_at(target, color)
            result[n] = new
        return result

    def simulate(self, color, pos):
        """着手を記録した後の状態で、書き換え結果を返す（両端は含めない）"""
        return self._rewrite(color, pos, len(self.retro) - 1)

    def gain(self, color, pos):
        """着手を記録する前の状態で、発動による得点差の増分を返す。

        盤面の複製も石の数え直しもせず、変化するマス数だけから求める。
        """
        z, r, c = pos
        stop = len(self.retro)
        for start in range(stop - 1, -1, -1):       # pos が color だった直近の記録
            if self.retro[start].board.cells[z][r][c] == color:
                break
        else:
            return 0
        total = 0
        for n in range(start + 1, stop):
            board = self.retro[n].board
            old = board.cells[z][r][c]
            board.cells[z][r][c] = 0                # 一時的に空けて判定し、すぐ戻す
            captured = len(flips(board, color, pos))
            board.cells[z][r][c] = old
            total += 1 - old * color + 2 * captured
        return total

    def activate_validated(self, color, pos, flipped_positions):
        """着手直後の反転座標を渡して発動する安全な入口。"""
        if pos not in self.candidates(color, flipped_positions):
            raise ValueError("この座標は遡及対象ではありません")
        rewritten = self.simulate(color, pos)
        for index, snapshot in rewritten.items():
            for side in (BLACK, WHITE):
                self.retro_total[side] += snapshot.count(side) - self.retro[index].count(side)
            self.retro[index] = snapshot      # 置き換えのみ。既存の記録は変更しない
        self.used.add(color)
        return len(rewritten)

    def score_history(self):
        """各時点の累積得点（検証用に全記録から計算する）"""
        totals = {BLACK: 0, WHITE: 0}
        scores = []
        for true_board, snapshot in zip(self.true, self.retro):
            for color in (BLACK, WHITE):
                totals[color] += snapshot.count(color)
            scores.append(tuple(
                totals[color] + sum(row.count(color) for layer in true_board for row in layer)
                for color in (BLACK, WHITE)))
        return scores

    def final_score(self):
        return tuple(
            self.retro_total[color]
            + sum(row.count(color) for layer in self.true[-1] for row in layer)
            for color in (BLACK, WHITE))

    def rescan(self):
        """記録を直接差し替えた場合に累計を作り直す"""
        self.retro_total = {c: sum(s.count(c) for s in self.retro) for c in (BLACK, WHITE)}

    def copy(self):
        new = object.__new__(History)
        new.true = list(self.true)
        new.retro = list(self.retro)          # 記録は書き換えないので共有できる
        new.used = set(self.used)
        new.retro_total = dict(self.retro_total)
        return new