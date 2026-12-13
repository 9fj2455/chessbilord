import pygame
import chess
import chess.pgn
import datetime
import os

class GameExporter:
    def __init__(self, base_dir):
        self.export_dir = os.path.join(base_dir, "exports")
        os.makedirs(self.export_dir, exist_ok=True)
        self.status_msg = ""
        self.msg_timer = 0.0

    def update(self, dt):
        if self.msg_timer > 0:
            self.msg_timer = max(0.0, self.msg_timer - dt)
            if self.msg_timer == 0:
                self.status_msg = ""

    def export_board_png(self, screen, board_x, board_y, board_size):
        """Chụp riêng vùng bàn cờ (kèm mũi tên/huy hiệu) và lưu thành file PNG."""
        try:
            board_rect = pygame.Rect(board_x, board_y, board_size, board_size)
            board_surf = screen.subsurface(board_rect).copy()

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"chess_board_{timestamp}.png"
            filepath = os.path.join(self.export_dir, filename)

            pygame.image.save(board_surf, filepath)
            self.status_msg = f"Đã lưu ảnh: exports/{filename}"
            self.msg_timer = 4.0
            print(f"[Export PNG] Thành công: {filepath}")
            return filepath
        except Exception as e:
            self.status_msg = "Lỗi khi xuất ảnh PNG!"
            self.msg_timer = 3.0
            print(f"[Lỗi Export PNG]: {e}")
            return None

    def export_game_pgn(self, board, battle):
        """Xuất toàn bộ lịch sử nước đi thành file PGN chuẩn Chess.com."""
        try:
            game = chess.pgn.Game.from_board(board)
            game.headers["Event"] = f"Python Chess ({battle.mode.upper()})"
            game.headers["Site"] = "Local Python App"
            game.headers["Date"] = datetime.datetime.now().strftime("%Y.%m.%d")

            if battle.mode == battle.MODE_PVP:
                game.headers["White"] = "Player White"
                game.headers["Black"] = "Player Black"
            elif battle.mode == battle.MODE_BVB:
                game.headers["White"] = f"Stockfish ({battle.white_elo})"
                game.headers["Black"] = f"Stockfish ({battle.black_elo})"
            else:
                if battle.player_color == chess.WHITE:
                    game.headers["White"] = "Player"
                    game.headers["Black"] = f"Stockfish ({battle.black_elo})"
                else:
                    game.headers["White"] = f"Stockfish ({battle.white_elo})"
                    game.headers["Black"] = "Player"

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"chess_game_{timestamp}.pgn"
            filepath = os.path.join(self.export_dir, filename)

            with open(filepath, "w", encoding="utf-8") as f:
                print(game, file=f)

            self.status_msg = f"Đã lưu PGN: exports/{filename}"
            self.msg_timer = 4.0
            print(f"[Export PGN] Thành công: {filepath}")
            return filepath
        except Exception as e:
            self.status_msg = "Lỗi khi xuất file PGN!"
            self.msg_timer = 3.0
            print(f"[Lỗi Export PGN]: {e}")
            return None

