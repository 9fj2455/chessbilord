import pygame
import chess
import urllib.request
import threading
import json
import os
from ui_board import ChessUI, LEFT_W, PANEL_W

_HOST = "https://raw" + ".githubusercontent.com"
_REPO = "/lichess-org/chess-openings/master/"
ECO_URLS = [
    _HOST + _REPO + "a.tsv",
    _HOST + _REPO + "b.tsv",
    _HOST + _REPO + "c.tsv",
    _HOST + _REPO + "d.tsv",
    _HOST + _REPO + "e.tsv",
]

def _board_fen_key(board):
    """Lấy 4 phần đầu của FEN (vị trí quân, lượt đi, nhập thành, bắt tốt qua đường)."""
    return " ".join(board.fen().split()[:4])

def _pgn_to_fen_key(pgn_str):
    b = chess.Board()
    for token in pgn_str.split():
        if "." in token:
            continue
        try:
            mv = b.parse_san(token)
            b.push(mv)
        except Exception:
            break
    return _board_fen_key(b)

# Kho khai cuộc cơ bản lưu theo FEN (nhận diện chuẩn kể cả khi chuyển vị nước đi)
_RAW_FALLBACK = [
    ("B00", "King's Pawn Game", "1. e4"),
    ("C20", "King's Pawn Game: Open Game", "1. e4 e5"),
    ("C60", "Ruy Lopez (Spanish Game)", "1. e4 e5 2. Nf3 Nc6 3. Bb5"),
    ("C50", "Italian Game", "1. e4 e5 2. Nf3 Nc6 3. Bc4"),
    ("C44", "Scotch Game", "1. e4 e5 2. Nf3 Nc6 3. d4"),
    ("C30", "King's Gambit", "1. e4 e5 2. f4"),
    ("B20", "Sicilian Defense", "1. e4 c5"),
    ("B90", "Sicilian Defense: Najdorf Variation", "1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6"),
    ("C00", "French Defense", "1. e4 e6"),
    ("C10", "French Defense: Rubinstein / Classical", "1. e4 e6 2. d4 d5 3. Nc3"),
    ("B10", "Caro-Kann Defense", "1. e4 c6"),
    ("B12", "Caro-Kann Defense", "1. e4 c6 2. d4 d5"),
    ("B12", "Caro-Kann Defense: Classical / Two Knights", "1. e4 c6 2. d4 d5 3. Nc3"),
    ("B13", "Caro-Kann Defense: Exchange Variation", "1. e4 c6 2. d4 d5 3. exd5 cxd5"),
    ("B12", "Caro-Kann Defense: Advance Variation", "1. e4 c6 2. d4 d5 3. e5"),
    ("B01", "Scandinavian Defense", "1. e4 d5"),
    ("B02", "Alekhine's Defense", "1. e4 Nf6"),
    ("B07", "Pirc Defense", "1. e4 d6"),
    ("A40", "Queen's Pawn Game", "1. d4"),
    ("D06", "Queen's Gambit", "1. d4 d5 2. c4"),
    ("D30", "Queen's Gambit Declined", "1. d4 d5 2. c4 e6"),
    ("D20", "Queen's Gambit Accepted", "1. d4 d5 2. c4 dxc4"),
    ("D10", "Slav Defense", "1. d4 d5 2. c4 c6"),
    ("D00", "London System", "1. d4 d5 2. Bf4"),
    ("E60", "King's Indian Defense", "1. d4 Nf6 2. c4 g6"),
    ("E20", "Nimzo-Indian Defense", "1. d4 Nf6 2. c4 e6 3. Nc3 Bb4"),
    ("A10", "English Opening", "1. c4"),
    ("A04", "Réti Opening", "1. Nf3"),
]

FALLBACK_OPENINGS = {_pgn_to_fen_key(pgn): (eco, name) for eco, name, pgn in _RAW_FALLBACK}

class OpeningBook:
    def __init__(self, base_dir):
        self.cache_path = os.path.join(base_dir, "eco_openings_fen.json")
        self.db = dict(FALLBACK_OPENINGS)
        self.current_eco = ""
        self.current_name = "Starting Position"
        self.downloading = False

        if os.path.exists(self.cache_path):
            self._load_cache()
        else:
            self._download_full_database_async()

    def _load_cache(self):
        try:
            with open(self.cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and len(data) > 100:
                    self.db = data
        except Exception as e:
            print(f"[Lỗi đọc cache khai cuộc]: {e}")

    def _download_full_database_async(self):
        self.downloading = True

        def worker():
            new_db = dict(FALLBACK_OPENINGS)
            try:
                for url in ECO_URLS:
                    req = urllib.request.urlopen(url, timeout=10)
                    lines = req.read().decode("utf-8").splitlines()
                    for line in lines[1:]:
                        parts = line.split("\t")
                        if len(parts) >= 3:
                            eco, name, pgn = parts[0].strip(), parts[1].strip(), parts[2].strip()
                            fen_key = _pgn_to_fen_key(pgn)
                            if fen_key:
                                new_db[fen_key] = (eco, name)

                if len(new_db) > 500:
                    self.db = new_db
                    with open(self.cache_path, "w", encoding="utf-8") as f:
                        json.dump(new_db, f, ensure_ascii=False)
                    print(f"[Openings] Đã tải xong {len(new_db)} thế cờ khai cuộc ECO!")
            except Exception as e:
                print(f"[Openings Offline Mode]: {e}")
            finally:
                self.downloading = False

        threading.Thread(target=worker, daemon=True).start()

    def detect(self, board):
        """Dò ngược từ thế cờ hiện tại về đầu ván theo FEN để bắt chuẩn cả khi chuyển vị."""
        if not board.move_stack:
            self.current_eco = ""
            self.current_name = "Starting Position"
            return self.current_eco, self.current_name

        temp_b = board.copy()
        steps = min(len(temp_b.move_stack), 32)
        for _ in range(steps):
            key = _board_fen_key(temp_b)
            if key in self.db:
                self.current_eco, self.current_name = self.db[key]
                return self.current_eco, self.current_name
            temp_b.pop()

        return self.current_eco, self.current_name

# --- TỰ ĐỘNG GẮN HIỂN THỊ KHAI CUỘC VÀO UI ---
_base_dir = os.path.dirname(os.path.abspath(__file__))
_opening_book = OpeningBook(_base_dir)
_orig_ui_render_openings = ChessUI.render

def _render_with_opening(self, board, selected_sq, legal_moves, anim_data, flipped,
                         white_time, black_time, selected_time, game_over_info,
                         battle, reviewer, exporter, material_info, p2p, p2p_active, code_input, input_focused,
                         dragging, drag_piece, mouse_pos):
    _orig_ui_render_openings(self, board, selected_sq, legal_moves, anim_data, flipped,
                             white_time, black_time, selected_time, game_over_info,
                             battle, reviewer, exporter, material_info, p2p, p2p_active, code_input, input_focused,
                             dragging, drag_piece, mouse_pos)

    eco, name = _opening_book.detect(board)
    if _opening_book.downloading:
        display_txt = "Đang tải từ điển 3.600+ khai cuộc..."
    elif eco:
        display_txt = f"{eco}: {name}"
    else:
        display_txt = name

    pygame.draw.rect(self.screen, (38, 36, 33), (LEFT_W + 10, 34, PANEL_W - 20, 12))
    op_surf = self.font_sub.render(display_txt[:46], True, (214, 182, 110))
    self.screen.blit(op_surf, op_surf.get_rect(center=(LEFT_W + PANEL_W // 2, 39)))
    pygame.display.flip()

ChessUI.render = _render_with_opening
