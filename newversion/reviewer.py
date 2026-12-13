import chess
import chess.engine
import threading
import math
import os

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100
}

def _calc_win_percent(cp):
    """Quy đổi điểm centipawn sang tỷ lệ thắng kỳ vọng (0.0 -> 100.0)."""
    clamped = max(-1000.0, min(1000.0, float(cp)))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * clamped)) - 1.0)

def _material_balance(board, color):
    """Tính tổng điểm chất của phe `color` trừ đi phe đối phương."""
    my_mat = sum(len(board.pieces(pt, color)) * val for pt, val in PIECE_VALUES.items() if pt != chess.KING)
    opp_mat = sum(len(board.pieces(pt, not color)) * val for pt, val in PIECE_VALUES.items() if pt != chess.KING)
    return my_mat - opp_mat

def detect_piece_sacrifice(board_before, move, board_after, pv_after=None):
    """
    Chỉ tính Thí quân (Piece Sacrifice) thực thụ:
    1. Quân thí phải là Mã, Tượng, Xe, Hậu (loại bỏ Tốt và Vua).
    2. Phía đối phương phải có quân tấn công ô đích MÀ đối phương thực sự có lợi khi ăn
       (quân ăn lại của đối phương phải rẻ hơn quân vừa đi, hoặc là Vua ăn vào ô không bảo vệ).
    """
    mover = board_before.turn
    opp = not mover
    piece = board_before.piece_at(move.from_square)

    if not piece or piece.piece_type in (chess.PAWN, chess.KING):
        return False

    to_sq = move.to_square
    moved_val = PIECE_VALUES[piece.piece_type]
    captured = board_before.piece_at(to_sq)
    cap_val = PIECE_VALUES[captured.piece_type] if captured else 0

    if not board_after.is_attacked_by(opp, to_sq):
        return False

    has_defender = board_after.is_attacked_by(mover, to_sq)

    # Tìm quân tấn công HỢP LỆ rẻ nhất của đối phương
    valid_att_vals = list()
    for sq in board_after.attackers(opp, to_sq):
        att_p = board_after.piece_at(sq)
        if not att_p:
            continue
        # Nếu là Vua: chỉ ăn được khi ô đích KHÔNG có quân bảo vệ
        if att_p.piece_type == chess.KING:
            if not has_defender:
                valid_att_vals.append(0)
        else:
            # Kiểm tra nước ăn lại có hợp lệ không (không bị ghim vào Vua)
            if chess.Move(sq, to_sq) in board_after.legal_moves:
                valid_att_vals.append(PIECE_VALUES[att_p.piece_type])

    if not valid_att_vals:
        return False

    min_att_val = min(valid_att_vals)

    # Trường hợp A: Ô đích KHÔNG có quân bảo vệ -> Đối phương ăn xong là mất trắng quân vừa đi
    # Điều kiện: Đối phương dám ăn (min_att_val <= moved_val + cap_val) VÀ mình lỗ ít nhất 2 điểm
    if not has_defender:
        if min_att_val <= (moved_val + cap_val) and (cap_val - moved_val) <= -2:
            return True

    # Trường hợp B: Ô đích CÓ quân bảo vệ -> Mình ăn lại quân rẻ nhất (min_att_val) của đối phương
    # Điều kiện: Tổng thu về (cap_val + min_att_val) vẫn lỗ ít nhất 2 điểm so với quân mình (moved_val)
    else:
        if (cap_val + min_att_val - moved_val) <= -2:
            return True

    return False




class MoveReviewer:
    def __init__(self, stockfish_path):
        self.engine = None
        self.lock = threading.Lock()
        self.last_review = None
        self.eval_score_cp = 0.0

        if stockfish_path and os.path.exists(stockfish_path):
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci(stockfish_path)
                if "UCI_LimitStrength" in self.engine.options:
                    self.engine.configure({"UCI_LimitStrength": False})
            except Exception as e:
                print(f"[Lỗi khởi tạo Reviewer]: {e}")
                self.engine = None

    def reset(self):
        self.last_review = None
        self.eval_score_cp = 0.0

    def analyze_move(self, board_before, move, board_after, san_str, current_board_ref):
        if not self.engine:
            return

        def worker():
            try:
                with self.lock:
                    info_before = self.engine.analyse(
                        board_before, chess.engine.Limit(time=0.16), multipv=2
                    )
                    info_after = self.engine.analyse(
                        board_after, chess.engine.Limit(time=0.16)
                    )

                mover = board_before.turn
                best_entry = info_before[0]
                best_mv = best_entry["pv"][0] if best_entry.get("pv") else None
                best_cp = best_entry["score"].pov(mover).score(mate_score=10000)

                second_cp = best_cp
                if len(info_before) > 1:
                    second_cp = info_before[1]["score"].pov(mover).score(mate_score=10000)

                after_cp = info_after["score"].pov(mover).score(mate_score=10000)
                pv_after = info_after.get("pv", list())
                self.eval_score_cp = info_after["score"].white().score(mate_score=10000) / 100.0

                # Tính mức giảm tỷ lệ thắng kỳ vọng (Delta Win% từ 0.00 -> 1.00)
                win_before = _calc_win_percent(best_cp)
                win_after = _calc_win_percent(after_cp)
                delta_win = max(0.0, (win_before - win_after) / 100.0)
                cp_loss = max(0, best_cp - after_cp)

                # 4 điều kiện chuẩn của Brilliant (!!)
                                # 4 điều kiện chuẩn của Brilliant (!!)
                is_sac = detect_piece_sacrifice(board_before, move, board_after, pv_after)
                is_top_move = (delta_win <= 0.05) or (cp_loss <= 45) or (move == best_mv)
                not_losing = (after_cp >= -100)
                mat_diff = _material_balance(board_before, mover)
                not_already_won = (best_cp < 600 and mat_diff < 6) or (best_cp >= 9000 and mat_diff < 5)


                only_good = (best_cp - second_cp) >= 120 and after_cp >= -50

                if is_sac and is_top_move and not_losing and not_already_won:
                    label = "Brilliant"
                elif cp_loss <= 25 and only_good:
                    label = "Great"
                elif cp_loss <= 25 or move == best_mv:
                    label = "Best"
                elif cp_loss <= 65:
                    label = "Good"
                elif cp_loss <= 140:
                    label = "Inaccuracy"
                elif cp_loss <= 300:
                    label = "Mistake"
                else:
                    label = "Blunder"

                if current_board_ref.fen() == board_after.fen():
                    self.last_review = {
                        "to_sq": move.to_square,
                        "label": label,
                        "san": san_str,
                        "cp": self.eval_score_cp
                    }
            except Exception as e:
                print(f"[Lỗi chấm điểm]: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def close(self):
        if self.engine:
            try:
                self.engine.quit()
            except Exception:
                pass
