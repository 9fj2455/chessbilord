import chess

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9
}

STARTING_COUNTS = {
    chess.PAWN: 8,
    chess.KNIGHT: 2,
    chess.BISHOP: 2,
    chess.ROOK: 2,
    chess.QUEEN: 1
}

DISPLAY_ORDER = [chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN]

class MaterialTracker:
    @staticmethod
    def get_captured_info(board):
        """
        Trả về danh sách ký hiệu quân bị ăn bởi Trắng, bởi Đen và chênh lệch điểm.
        Lưu ý: Quân Trắng ăn được sẽ là quân Đen ('p', 'n', 'b', 'r', 'q').
        """
        captured_by_white = []
        captured_by_black = []
        white_score = 0
        black_score = 0

        for p_type in DISPLAY_ORDER:
            # Đếm số quân Đen còn lại trên bàn -> suy ra số quân Trắng đã ăn
            rem_black = len(board.pieces(p_type, chess.BLACK))
            lost_black = max(0, STARTING_COUNTS[p_type] - rem_black)
            sym_black = chess.Piece(p_type, chess.BLACK).symbol()
            captured_by_white.extend([sym_black] * lost_black)
            white_score += lost_black * PIECE_VALUES[p_type]

            # Đếm số quân Trắng còn lại trên bàn -> suy ra số quân Đen đã ăn
            rem_white = len(board.pieces(p_type, chess.WHITE))
            lost_white = max(0, STARTING_COUNTS[p_type] - rem_white)
            sym_white = chess.Piece(p_type, chess.WHITE).symbol()
            captured_by_black.extend([sym_white] * lost_white)
            black_score += lost_white * PIECE_VALUES[p_type]

        diff = white_score - black_score
        return {
            "by_white": captured_by_white,
            "by_black": captured_by_black,
            "white_adv": diff if diff > 0 else 0,
            "black_adv": -diff if diff < 0 else 0
        }
