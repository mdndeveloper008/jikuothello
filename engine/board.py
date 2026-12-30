"""盤面（配置先: engine/board.py）"""

# ---------- パラメータ ----------
EMPTY = 0
BLACK = 1
WHITE = -1
LAYERS = 4
DIRECTIONS = [
    (dz, dr, dc)
    for dz in (-1, 0, 1)
    for dr in (-1, 0, 1)
    for dc in (-1, 0, 1)
    if (dz, dr, dc) != (0, 0, 0)
]


class Board:
    """4層・size×sizeの立体盤面。座標は (段, 行, 列)。"""

    def __init__(self, size=8, layers=LAYERS, initialize=True):
        if size < 4 or size % 2:
            raise ValueError("size は4以上の偶数にしてください")
        if layers < 1:
            raise ValueError("layers は1以上にしてください")
        self.size = size
        self.layers = layers
        self.cells = self._empty_cells()
        if initialize:
            self.setup_initial_position()

    def _empty_cells(self):
        return [[[EMPTY] * self.size for _ in range(self.size)]
                for _ in range(self.layers)]

    def setup_initial_position(self):
        self.cells = self._empty_cells()
        center = self.size // 2
        for z in (self.layers // 2 - 1, self.layers // 2):
            if not (0 <= z < self.layers):
                continue
            for r in (center - 1, center):
                for c in (center - 1, center):
                    self.cells[z][r][c] = BLACK if (z + r + c) % 2 else WHITE

    def inside(self, z, r, c):
        return (0 <= z < self.layers
                and 0 <= r < self.size
                and 0 <= c < self.size)

    def at(self, pos):
        z, r, c = pos
        return self.cells[z][r][c]

    def set_at(self, pos, value):
        if value not in (EMPTY, BLACK, WHITE):
            raise ValueError("石の値が不正です")
        z, r, c = pos
        self.cells[z][r][c] = value

    def copy(self):
        # 検査と空盤面の生成を省くため __init__ を通さない
        new = object.__new__(Board)
        new.size = self.size
        new.layers = self.layers
        new.cells = [[row[:] for row in layer] for layer in self.cells]
        return new

    def count(self, color):
        total = 0
        for layer in self.cells:
            for row in layer:
                total += row.count(color)
        return total

    def frozen(self):
        return tuple(tuple(tuple(row) for row in layer) for layer in self.cells)

    @classmethod
    def from_frozen(cls, frozen):
        layers = len(frozen)
        size = len(frozen[0])
        board = cls(size=size, layers=layers, initialize=False)
        board.cells = [[list(row) for row in layer] for layer in frozen]
        return board