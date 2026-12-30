"""αβ法と反復深化（配置先: ai/minimax.py）"""
import math
import time

from engine.board import BLACK
from .evaluation import DEFAULT_WEIGHTS, evaluate, terminal_value
from .transposition import TranspositionTable

# ---------- パラメータ ----------
DEFAULT_DEPTH = 2      # 時間制限なしの場合の深さ（対戦実験用）
TIME_LIMIT = 5.0       # 人との対局でAIが1手にかける秒数
MAX_DEPTH = 64         # 反復深化の深さの上限


class SearchTimeout(Exception):
    """制限時間切れ。途中の深さの結果は捨てる"""


def is_corner(board, pos):
    z, r, c = pos
    return (z in (0, board.layers - 1) and r in (0, board.size - 1)
            and c in (0, board.size - 1))


class MinimaxAI:
    """αβ法。rng を渡すと同点の手をランダムに選ぶ。

    time_limit を指定すると、深さ1から depth まで順に読み、
    時間内に読み切った最も深い結果を使う。
    """

    def __init__(self, depth=DEFAULT_DEPTH, use_transposition=True, rng=None,
                 weights=None, time_limit=None):
        self.depth = depth
        self.time_limit = time_limit
        self.deadline = None
        self.completed_depth = 0      # 直前の手で読み切った深さ
        self.horizon = 0              # 深さ切れで評価した回数（0なら終局まで読めた）
        self.use_transposition = use_transposition
        self.rng = rng
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}
        self.tt = TranspositionTable()
        self.best_moves = {}      # (盤面, 手番) -> 最善手（並べ替え用）
        self.nodes = 0
        self.terminals = 0

    def _key(self, state):
        """状態全体の指紋（テストで状態の不変を確認するために使う）"""
        history = state.history
        return (state.board.frozen(), state.turn, state.passed, state.last_move,
                tuple(history.true),
                tuple(s.board.frozen() for s in history.retro),
                tuple(sorted(history.used)))

    def _order(self, state, actions):
        """置換表の最善手、角、遡及の得点増の順に調べる"""
        best = self.best_moves.get((state.board.frozen(), state.turn))

        def priority(action):
            gain = (state.history.gain(state.turn, action.retro_pos)
                    if action.retro_pos else 0)
            return action == best, is_corner(state.board, action.move), gain

        return sorted(actions, key=priority, reverse=True)

    def choose_action(self, state):
        actions = state.search_actions()
        if not actions:
            return None
        self.nodes = self.terminals = 0
        self.completed_depth = 0
        self.deadline = None
        self.tt.clear()
        self.best_moves.clear()
        if self.time_limit is None:
            action = self._search_root(state, actions, self.depth)
            self.completed_depth = self.depth
            return action

        if len(actions) == 1:                 # 選択の余地がなければ読まない
            return actions[0]
        end = time.perf_counter() + self.time_limit
        root = (state.board.frozen(), state.turn)
        best = None
        for depth in range(1, self.depth + 1):
            # 深さ1は必ず読み切り、手がない状態を避ける
            self.deadline = end if depth > 1 else None
            self.horizon = 0
            try:
                best = self._search_root(state, actions, depth)
            except SearchTimeout:
                break
            self.completed_depth = depth
            self.best_moves[root] = best      # 次の深さで最初に調べる
            if self.horizon == 0 or time.perf_counter() >= end:
                break
        self.deadline = None
        return best

    def _search_root(self, state, actions, depth):
        best_value, ties = float("-inf"), []
        for action in self._order(state, actions):
            # 乱数で選ぶ場合は、同点の手も正確な値になるよう窓を少し広げる
            alpha = best_value if self.rng is None else math.nextafter(best_value, -math.inf)
            value = self._search(state.apply_action(action), depth - 1,
                                 alpha, float("inf"), state.turn)
            if value > best_value:
                best_value, ties = value, [action]
            elif value == best_value and self.rng:
                ties.append(action)
        return self.rng.choice(ties) if self.rng else ties[0]

    def _search(self, state, depth, alpha, beta, perspective):
        self.nodes += 1
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise SearchTimeout
        if state.is_over():
            self.terminals += 1
            return terminal_value(state, perspective)
        if depth <= 0:
            self.horizon += 1
            return evaluate(state, perspective, self.weights)

        # 両者が遡及を使用済みなら、以後は盤面と手番だけで決まる
        use_tt = self.use_transposition and len(state.history.used) == 2
        if use_tt:
            black, white = state.history.final_score()
            base = black - white if perspective == BLACK else white - black
            relative = (state.board.frozen(), state.turn, depth, perspective)
            absolute = relative + (base,)
            # 終局を含まない結果は「ここから先の値」、含む結果は累積点ごとに保存
            for key, offset in ((relative, base), (absolute, 0)):
                entry = self.tt.get(key)
                if not entry:
                    continue
                value, flag = entry["value"] + offset, entry["flag"]
                if (flag == "EXACT" or (flag == "LOWER" and value >= beta)
                        or (flag == "UPPER" and value <= alpha)):
                    self.terminals += key is absolute
                    self.horizon += 1         # 深さ切れを含む可能性がある
                    return value

        seen = self.terminals
        alpha_original, beta_original = alpha, beta
        maximizing = state.turn == perspective
        best_value = float("-inf") if maximizing else float("inf")
        best_action = None
        for action in self._order(state, state.search_actions()):
            value = self._search(state.apply_action(action), depth - 1,
                                 alpha, beta, perspective)
            if maximizing:
                if value > best_value:
                    best_value, best_action = value, action
                alpha = max(alpha, best_value)
            else:
                if value < best_value:
                    best_value, best_action = value, action
                beta = min(beta, best_value)
            if alpha >= beta:
                break

        self.best_moves[(state.board.frozen(), state.turn)] = best_action
        if use_tt:
            flag = ("UPPER" if best_value <= alpha_original else
                    "LOWER" if best_value >= beta_original else "EXACT")
            if self.terminals == seen:
                self.tt.put(relative, depth, best_value - base, flag, best_action)
            else:
                self.tt.put(absolute, depth, best_value, flag, best_action)
        return best_value