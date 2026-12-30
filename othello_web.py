"""立体オセロのブラウザ版サーバー（配置先: プロジェクト直下）

実行: python othello_web.py  →  ブラウザで http://127.0.0.1:8000
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ai.minimax import MAX_DEPTH, TIME_LIMIT, MinimaxAI
from engine.board import BLACK, WHITE
from engine.game import Action, GameState

# ---------- パラメータ ----------
HOST, PORT = "127.0.0.1", 8000     # このPCからだけ接続できる
DEFAULT_SIZE = 4                   # 縦横のマス数
SIZES = (4, 8)                     # 選べる大きさ
AI_TIME_LIMIT = TIME_LIMIT         # AIの1手の制限秒数
PAGE = Path(__file__).with_name("othello_web.html")


class Session:
    """1つの対局"""

    def __init__(self):
        self.id = 0
        self.lock = threading.Lock()
        self.new(DEFAULT_SIZE)

    def new(self, size):
        self.id += 1
        self.size = size
        self.state = GameState(size=size)
        self.notes = [[0, "開始局面"]]     # 記録ごとの [指した色, 内容]
        self.resigned = None

    def apply(self, action):
        mover, before = self.state.turn, len(self.state.history.retro)
        self.state = self.state.apply_action(action)
        z, r, c = action.move
        text = f"{z + 1}段 {'abcdefgh'[c]}{r + 1}"
        self.notes.append([mover, text + ("（遡及を発動）" if action.retro_pos else "")])
        if len(self.state.history.retro) - before == 2:
            self.notes.append([-mover, "パス"])

    def view(self):
        """画面に送る内容"""
        s, history = self.state, self.state.history
        over = bool(self.resigned) or s.is_over()
        moves = [] if over else [
            {"pos": m, "flips": s.flips(m),
             "targets": [{"pos": p, "gain": history.gain(s.turn, p)}
                         for p in s.retro_targets(m)]}
            for m in s.valid_moves()]
        series = history.score_history()
        black, white = series[-1]
        winner = (-self.resigned if self.resigned
                  else BLACK if black > white else WHITE if white > black else 0)
        log = [{"color": note[0], "text": note[1], "cells": snap.board.cells, "true": true}
               for note, snap, true in zip(self.notes, history.retro, history.true)]
        return {"id": self.id, "size": self.size, "cells": s.board.cells, "turn": s.turn,
                "over": over, "resigned": self.resigned, "winner": winner,
                "counts": [s.board.count(BLACK), s.board.count(WHITE)],
                "series": series, "used": list(history.used), "moves": moves,
                "log": log if len(log) > 1 else [], "seconds": AI_TIME_LIMIT}


session = Session()


def play_ai(game_id):
    """探索中はロックを外し、局面が変わっていなければ着手する"""
    with session.lock:
        if game_id != session.id or session.resigned or session.state.is_over():
            return
        state, ply = session.state.copy(), len(session.notes)
    ai = MinimaxAI(depth=MAX_DEPTH, time_limit=AI_TIME_LIMIT)
    action = ai.choose_action(state)
    with session.lock:
        if game_id == session.id and ply == len(session.notes) and not session.resigned:
            session.apply(action)
            print(f"[AI] 読み切った深さ={ai.completed_depth} nodes={ai.nodes}")


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/state":
            with session.lock:
                self.send(200, session.view())
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        # 他のサイトからの操作を防ぐため JSON 以外は受け付けない
        if self.headers.get("Content-Type") != "application/json":
            return self.send(400, {"error": "bad request"})
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/ai":
                play_ai(body["id"])
            with session.lock:
                if self.path == "/api/new" and body["size"] in SIZES:
                    session.new(body["size"])
                elif body.get("id") == session.id and not session.resigned:
                    if self.path == "/api/resign" and body["color"] in (BLACK, WHITE):
                        session.resigned = body["color"]
                    elif self.path == "/api/move":
                        retro = tuple(body["retro"]) if body["retro"] else None
                        action = Action(tuple(body["pos"]), retro)
                        if action in session.state.legal_actions():
                            session.apply(action)
                self.send(200, session.view())
        except (KeyError, ValueError, TypeError):
            self.send(400, {"error": "bad request"})

    def log_message(self, *args):      # アクセスのたびの表示は省く
        pass


if __name__ == "__main__":
    print(f"http://{HOST}:{PORT} をブラウザで開いてください（終了は Ctrl+C）")
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("終了します")