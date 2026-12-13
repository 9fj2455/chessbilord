import chess
import chess.engine
import threading
import glob
import json
import os

class BattleManager:
    MODE_PVB = "pvb"  # Người vs Bot
    MODE_BVB = "bvb"  # Bot vs Bot
    MODE_PVP = "pvp"  # Người vs Người

    def __init__(self, base_dir):
        self.base_dir = base_dir
        self.config_file = os.path.join(base_dir, "engines_config.json")
        self.engines_map = self._discover_all_engines()
        self.engine_names = list(self.engines_map.keys())
        self.has_engine = len(self.engine_names) > 0

        self.lock = threading.Lock()
        self.bot_white = None
        self.bot_black = None
        self.hint_engine = None

        self.w_eng_idx = 0
        self.b_eng_idx = 1 if len(self.engine_names) > 1 else 0

        self.mode = self.MODE_PVB if self.has_engine else self.MODE_PVP
        self.player_color = chess.WHITE
        self.white_elo = 1400
        self.black_elo = 1600
        self.hint_elo = 3250

        self.ai_thinking = False
        self.pending_move = None
        self.hint_thinking = False
        self.hint_move = None
        self.hint_text = "Bấm 'Gợi ý' để xem nước tốt nhất"

        if self.has_engine:
            self.reload_engines()

    def _probe_uci_name(self, exe_path):
        if not os.path.exists(exe_path):
            return None
        try:
            eng = chess.engine.SimpleEngine.popen_uci(exe_path, timeout=1.0)
            raw_id = eng.id.get("name", "")
            eng.quit()
            if raw_id:
                parts = raw_id.split()
                return " ".join(parts[:2]) if len(parts) >= 2 else parts[0]
            return os.path.splitext(os.path.basename(exe_path))[0][:14]
        except Exception:
            return None

    def _load_saved_paths(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return list()
        return list()

    def _save_paths(self, paths):
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(list(set(paths)), f, indent=2)
        except Exception as e:
            print(f"[Lỗi lưu danh sách engine]: {e}")

    def _discover_all_engines(self):
        eng_dir = os.path.join(self.base_dir, "engines")
        os.makedirs(eng_dir, exist_ok=True)

        candidate_paths = (
            glob.glob(os.path.join(self.base_dir, "*.exe")) +
            glob.glob(os.path.join(eng_dir, "*.exe")) +
            self._load_saved_paths()
        )

        found = {}
        seen_paths = set()
        for path in candidate_paths:
            norm_path = os.path.normpath(path)
            if norm_path in seen_paths or not os.path.exists(norm_path):
                continue
            seen_paths.add(norm_path)

            uci_name = self._probe_uci_name(norm_path)
            if uci_name:
                display_name = uci_name
                counter = 2
                while display_name in found:
                    display_name = f"{uci_name} ({counter})"
                    counter += 1
                found[display_name] = norm_path
        return found

    def get_stockfish_path(self):
        """Luôn ưu tiên tìm đúng file Stockfish để làm huấn luyện viên chấm điểm & gợi ý."""
        for name, path in self.engines_map.items():
            if "stockfish" in name.lower() or "stockfish" in os.path.basename(path).lower():
                return path
        return self.engines_map[self.engine_names[0]] if self.has_engine else ""

    def add_engine_from_path(self, exe_path):
        norm_path = os.path.normpath(exe_path)
        uci_name = self._probe_uci_name(norm_path)
        if not uci_name:
            return False, "File .exe không phải engine cờ vua UCI!"

        saved = self._load_saved_paths()
        saved.append(norm_path)
        self._save_paths(saved)

        self.engines_map = self._discover_all_engines()
        self.engine_names = list(self.engines_map.keys())
        self.has_engine = len(self.engine_names) > 0

        for idx, name in enumerate(self.engine_names):
            if self.engines_map[name] == norm_path:
                if len(self.engine_names) == 1:
                    self.w_eng_idx = idx
                self.b_eng_idx = idx
                break

        if self.mode == self.MODE_PVP:
            self.mode = self.MODE_PVB
        self.reload_engines()
        return True, f"Đã nạp: {uci_name}"

    def _open_single_engine(self, eng_idx, elo_val):
        if not self.has_engine:
            return None
        name = self.engine_names[eng_idx % len(self.engine_names)]
        path = self.engines_map[name]
        try:
            eng = chess.engine.SimpleEngine.popen_uci(path, timeout=2.0)
            self._apply_elo_to_instance(eng, elo_val)
            return eng
        except Exception as e:
            print(f"[Lỗi mở engine {name}]: {e}")
            return None

    def _apply_elo_to_instance(self, eng, elo_val):
        if not eng:
            return
        options = eng.options
        try:
            # 1. Kiểu Stockfish
            if "UCI_LimitStrength" in options and "UCI_Elo" in options:
                if elo_val >= 3200:
                    eng.configure({"UCI_LimitStrength": False})
                else:
                    min_e = options["UCI_Elo"].min or 1320
                    max_e = options["UCI_Elo"].max or 3190
                    clamped_elo = max(min_e, min(max_e, elo_val))
                    eng.configure({"UCI_LimitStrength": True, "UCI_Elo": clamped_elo})

            # 2. Kiểu RubiChess (LimitNps)
            elif "LimitNps" in options:
                if elo_val >= 3200:
                    eng.configure({"LimitNps": 0})
                else:
                    ratio = max(0.0, min(1.0, (elo_val - 1320) / (3200 - 1320)))
                    nps = int(150 * (3300 ** ratio))
                    eng.configure({"LimitNps": nps})

            # 3. Kiểu Skill Level
            elif "Skill Level" in options:
                if elo_val >= 3200:
                    eng.configure({"Skill Level": 20})
                else:
                    lvl = int((elo_val - 1320) / (3200 - 1320) * 20)
                    eng.configure({"Skill Level": max(0, min(20, lvl))})
        except Exception as e:
            print(f"[Cảnh báo cấu hình Elo]: {e}")

    def reload_engines(self):
        with self.lock:
            self.close()
            self.bot_white = self._open_single_engine(self.w_eng_idx, self.white_elo)
            self.bot_black = self._open_single_engine(self.b_eng_idx, self.black_elo)
            sf_path = self.get_stockfish_path()
            if sf_path:
                try:
                    self.hint_engine = chess.engine.SimpleEngine.popen_uci(sf_path, timeout=2.0)
                    self._apply_elo_to_instance(self.hint_engine, self.hint_elo)
                except Exception as e:
                    print(f"[Lỗi mở Hint Stockfish]: {e}")
                    self.hint_engine = None

    def cycle_white_engine(self):
        if len(self.engine_names) > 1:
            self.w_eng_idx = (self.w_eng_idx + 1) % len(self.engine_names)
            with self.lock:
                if self.bot_white:
                    self.bot_white.quit()
                self.bot_white = self._open_single_engine(self.w_eng_idx, self.white_elo)

    def cycle_black_engine(self):
        if len(self.engine_names) > 1:
            self.b_eng_idx = (self.b_eng_idx + 1) % len(self.engine_names)
            with self.lock:
                if self.bot_black:
                    self.bot_black.quit()
                self.bot_black = self._open_single_engine(self.b_eng_idx, self.black_elo)

    def get_white_engine_name(self):
        return self.engine_names[self.w_eng_idx] if self.has_engine else "Chưa có"

    def get_black_engine_name(self):
        return self.engine_names[self.b_eng_idx] if self.has_engine else "Chưa có"

    def apply_all_elos(self):
        with self.lock:
            self._apply_elo_to_instance(self.bot_white, self.white_elo)
            self._apply_elo_to_instance(self.bot_black, self.black_elo)
            self._apply_elo_to_instance(self.hint_engine, self.hint_elo)

    def set_mode(self, new_mode):
        if new_mode in (self.MODE_PVB, self.MODE_BVB) and not self.has_engine:
            return False
        self.mode = new_mode
        self.reset_state()
        return True

    def reset_state(self):
        self.ai_thinking = False
        self.pending_move = None
        self.hint_thinking = False
        self.hint_move = None
        self.hint_text = "Bấm 'Gợi ý' để xem nước tốt nhất"

    def is_bot_turn(self, turn_color):
        if not self.has_engine:
            return False
        if self.mode == self.MODE_PVP:
            return False
        if self.mode == self.MODE_BVB:
            return True
        return turn_color != self.player_color

    def update(self, board, game_over, anim_active, trigger_move_cb):
        if game_over or anim_active or not self.is_bot_turn(board.turn):
            return

        if self.pending_move is not None:
            mv = self.pending_move
            self.pending_move = None
            if mv in board.legal_moves:
                trigger_move_cb(mv)
        elif not self.ai_thinking:
            self._request_bot_move(board)

    def _request_bot_move(self, board):
        engine = self.bot_white if board.turn == chess.WHITE else self.bot_black
        if not engine:
            return
        self.ai_thinking = True
        b_copy = board.copy()

        def worker():
            try:
                with self.lock:
                    res = engine.play(b_copy, chess.engine.Limit(time=0.35))
                if board.fen() == b_copy.fen():
                    self.pending_move = res.move
            except Exception as e:
                print(f"[Lỗi nước đi Bot]: {e}")
            finally:
                self.ai_thinking = False

        threading.Thread(target=worker, daemon=True).start()

    def request_hint(self, board):
        if not self.hint_engine or self.hint_thinking or board.is_game_over():
            return

        self.hint_thinking = True
        self.hint_text = "Đang tìm nước gợi ý..."
        b_copy = board.copy()

        def worker():
            try:
                with self.lock:
                    res = self.hint_engine.play(
                        b_copy,
                        chess.engine.Limit(time=0.45)
                    )
                if res.move and board.fen() == b_copy.fen():
                    self.hint_move = res.move
                    san = b_copy.san(res.move)
                    tag = "MAX" if self.hint_elo >= 3200 else f"{self.hint_elo}"
                    self.hint_text = f"Gợi ý ({tag}): {san}"
            except Exception as e:
                self.hint_text = "Lỗi tạo gợi ý"
                print(e)
            finally:
                self.hint_thinking = False

        threading.Thread(target=worker, daemon=True).start()

    def close(self):
        for eng in (self.bot_white, self.bot_black, self.hint_engine):
            if eng:
                try:
                    eng.quit()
                except Exception:
                    pass
        self.bot_white = None
        self.bot_black = None
        self.hint_engine = None
        # --- TÍCH HỢP ADAPTER TỐI ƯU RIÊNG CHO RUBICHESS ---
from bot_move_rubichess import RubiChessAdapter

_orig_open_single = BattleManager._open_single_engine
_orig_apply_elo = BattleManager._apply_elo_to_instance
_orig_req_bot = BattleManager._request_bot_move

def _patched_open_single_engine(self, eng_idx, elo_val):
    if self.has_engine:
        name = self.engine_names[eng_idx % len(self.engine_names)]
        path = self.engines_map[name]
        if "rubi" in name.lower() or "rubi" in os.path.basename(path).lower():
            return RubiChessAdapter(path, elo_val)
    return _orig_open_single(self, eng_idx, elo_val)

def _patched_apply_elo(self, eng, elo_val):
    if isinstance(eng, RubiChessAdapter):
        eng.set_elo(elo_val)
    else:
        _orig_apply_elo(self, eng, elo_val)

def _patched_request_bot_move(self, board):
    engine = self.bot_white if board.turn == chess.WHITE else self.bot_black
    if isinstance(engine, RubiChessAdapter):
        self.ai_thinking = True
        b_copy = board.copy()

        def worker():
            try:
                with self.lock:
                    mv = engine.get_best_move(b_copy, think_time=0.35)
                if mv and board.fen() == b_copy.fen():
                    self.pending_move = mv
            finally:
                self.ai_thinking = False

        threading.Thread(target=worker, daemon=True).start()
    else:
        _orig_req_bot(self, board)

BattleManager._open_single_engine = _patched_open_single_engine
BattleManager._apply_elo_to_instance = _patched_apply_elo
BattleManager._request_bot_move = _patched_request_bot_move
