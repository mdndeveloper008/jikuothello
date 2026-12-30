
class TranspositionTable:
    """探索済み局面を保存する簡易テーブル。"""
    def __init__(self):
        self.table = {}
    def get(self, key):
        return self.table.get(key)
    def put(self, key, depth, value, flag, best_action=None):
        old = self.table.get(key)
        if old is None or depth >= old["depth"]:
            self.table[key] = {
                "depth": depth,
                "value": value,
                "flag": flag,  # EXACT / LOWER / UPPER
                "best_action": best_action,
            }
    def clear(self):
        self.table.clear()
    def __len__(self):
        return len(self.table)

