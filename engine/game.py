
from dataclasses import dataclass
from .board import Board, BLACK, WHITE
from .rules import flips, valid_moves, apply_move
from .history import History

@dataclass(frozen=True)
class Action:
    move: tuple
    retro_pos: tuple | None = None

class GameState:
    """GUIに依存しない、AI探索用の完全なゲーム状態。"""
    def __init__(self, size=8, board=None, first=WHITE, swap_colors=False):
        self.board = board.copy() if board else Board(size=size, layers=4)
        if swap_colors:
            self.board.cells = [[[-v for v in row] for row in layer]
                                for layer in self.board.cells]
        self.turn = first
        self.passed = False
        self.last_move = None
        self.history = History(self)

    def inverted(self):
        """盤面・手番・履歴の黒白をすべて反転した状態を返す"""
        new = self.copy()
        flip = lambda layers: tuple(tuple(tuple(-v for v in row) for row in layer) for layer in layers)
        new.board = Board.from_frozen(flip(self.board.frozen()))
        new.turn = -self.turn
        history = new.history
        history.true = [flip(t) for t in history.true]
        for i, old in enumerate(history.retro):
            snapshot = old.copy()
            snapshot.board = Board.from_frozen(flip(old.board.frozen()))
            snapshot.turn = -old.turn
            history.retro[i] = snapshot
        history.used = {-c for c in history.used}
        history.rescan()
        return new

    def copy(self):
        new = object.__new__(GameState)
        new.board = self.board.copy()
        new.turn = self.turn
        new.passed = self.passed
        new.last_move = self.last_move
        new.history = self.history.copy()
        return new
    def flips(self, pos):
        return flips(self.board, self.turn, pos)
    def valid_moves(self):
        return valid_moves(self.board, self.turn)
    def is_over(self):
        return not self.valid_moves()
    def count(self, color):
        return self.board.count(color)
    def retro_targets(self, move):
        """move を打った場合の遡及対象（状態は複製しない）"""
        if self.turn in self.history.used:
            return []
        return [pos for pos in self.flips(move)
                if any(s.board.at(pos) == self.turn for s in self.history.retro)]

    def legal_actions(self):
        """1手は「通常着手 + 遡及を使わない/対象を1つ選ぶ」。"""
        actions = []
        for move in self.valid_moves():
            actions.append(Action(move, None))
            actions.extend(Action(move, pos) for pos in self.retro_targets(move))
        return actions

    def search_actions(self):
        """探索用。今使うと両者が使用済みになる場合は、得点の増分が最大の対象だけ残す"""
        used = self.history.used
        if not (-self.turn in used and self.turn not in used):
            return self.legal_actions()
        actions = []
        for move in self.valid_moves():
            actions.append(Action(move, None))
            targets = self.retro_targets(move)
            if targets:
                best = max(targets, key=lambda p: self.history.gain(self.turn, p))
                actions.append(Action(move, best))
        return actions

    def _play_basic(self, pos):
        mover = self.turn
        changed = apply_move(self.board, mover, pos)
        if changed is None:
            return None
        self.last_move = pos
        self.turn = -mover
        self.passed = False
        if not valid_moves(self.board, self.turn):
            self.turn = mover
            self.passed = bool(valid_moves(self.board, self.turn))
        self.history.add(self)
        return changed
    def apply_action(self, action):
        """Actionを適用した新しいGameStateを返す。元状態は変更しない。"""
        new = self.copy()
        mover = new.turn
        flipped = new._play_basic(action.move)
        if flipped is None:
            raise ValueError(f"不合法手です: {action.move}")
        if action.retro_pos is not None:
            new.history.activate_validated(
                mover, action.retro_pos, flipped
            )
        # 元ゲームでは、遡及判断の後に強制パスの記録を追加する。
        if new.passed:
            new.history.add(new)
        return new
    def terminal_score(self):
        black, white = self.history.final_score()
        return black - white
