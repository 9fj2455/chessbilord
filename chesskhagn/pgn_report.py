import pygame
import chess
import chess.pgn
import io
import tkinter as tk
from tkinter import scrolledtext
from ui_board import ChessUI, Button, LEFT_W, PANEL_W

class PGNReportLoader:
    def __init__(self):
        self.white_player = "White"
        self.black_player = "Black"

    def open_paste_ui(self):
        result_pgn = {"text": ""}

        root = tk.Tk()
        root.title("Nhập PGN để chạy Game Report")
        root.geometry("480x360")
        root.configure(bg="#262421")
        root.attributes("-topmost", True)

        root.update_idletasks()
        x = (root.winfo_screenwidth() // 2) - 240
        y = (root.winfo_screenheight() // 2) - 180
        root.geometry(f"480x360+{x}+{y}")

        lbl_title = tk.Label(
            root, text="Dán biên bản PGN vào khung bên dưới (Ctrl + V)",
            bg="#262421", fg="#ffffff", font=("Arial", 11, "bold")
        )
        lbl_title.pack(pady=(12, 6))

        txt_box = scrolledtext.ScrolledText(
            root, width=54, height=13, bg="#363330", fg="#ffffff",
            insertbackground="#ffffff", font=("Consolas", 10), relief="flat", bd=6
        )
        txt_box.pack(padx=14, pady=4, fill="both", expand=True)
        txt_box.focus_set()

        try:
            clip = root.clipboard_get()
            if "1." in clip:
                txt_box.insert("1.0", clip.strip())
                txt_box.tag_add("sel", "1.0", "end")
        except Exception:
            pass

        def on_paste_btn():
            try:
                clip_data = root.clipboard_get()
                txt_box.delete("1.0", "end")
                txt_box.insert("1.0", clip_data.strip())
            except Exception:
                pass

        def on_analyze():
            result_pgn["text"] = txt_box.get("1.0", "end").strip()
            root.destroy()

        btn_frame = tk.Frame(root, bg="#262421")
        btn_frame.pack(pady=10, fill="x", padx=14)

        btn_paste = tk.Button(
            btn_frame, text="Dán (Ctrl+V)", command=on_paste_btn,
            bg="#44413d", fg="#ffffff", font=("Arial", 10, "bold"),
            relief="flat", padx=12, pady=6, cursor="hand2"
        )
        btn_paste.pack(side="left")

        btn_cancel = tk.Button(
            btn_frame, text="Hủy", command=root.destroy,
            bg="#44413d", fg="#aaaaaa", font=("Arial", 10, "bold"),
            relief="flat", padx=12, pady=6, cursor="hand2"
        )
        btn_cancel.pack(side="right", padx=(6, 0))

        btn_run = tk.Button(
            btn_frame, text="▶ Phân tích ngay", command=on_analyze,
            bg="#81b64c", fg="#ffffff", font=("Arial", 10, "bold"),
            relief="flat", padx=16, pady=6, cursor="hand2"
        )
        btn_run.pack(side="right")

        root.mainloop()
        return self._parse_pgn_text(result_pgn["text"])

    def _parse_pgn_text(self, pgn_str):
        if not pgn_str:
            return None
        try:
            game = chess.pgn.read_game(io.StringIO(pgn_str))
            if not game:
                return None

            self.white_player = game.headers.get("White", "White")
            self.black_player = game.headers.get("Black", "Black")

            board = game.board()
            for move in game.mainline_moves():
                board.push(move)

            return board if len(board.move_stack) > 0 else None
        except Exception as e:
            print(f"[Lỗi đọc chuỗi PGN]: {e}")
            return None

# --- GẮN NÚT VÀO CÙNG KHUNG HÌNH VẼ (KHÔNG GỌI FLIP LẦN 2 -> HẾT NHÁY) ---
_pgn_loader = PGNReportLoader()
_orig_ui_init_pgn = ChessUI.__init__
_orig_ui_render_pgn = ChessUI.render

def _patched_init_pgn(self, base_dir):
    _orig_ui_init_pgn(self, base_dir)
    px = LEFT_W + 14
    pw = PANEL_W - 28
    w_rep = int(pw * 0.54)
    w_pgn = pw - w_rep - 6

    self.btn_report = Button((px, 554, w_rep, 26), "Game Report", active=True, accent="green")
    self.btn_report_pgn = Button((px + w_rep + 6, 554, w_pgn, 26), "Dán PGN (Ctrl+V)", active=True, accent="blue")

    # Vẽ chung nút Dán PGN ngay lúc vẽ nút Game Report (trước pygame.display.flip)
    orig_rep_draw = self.btn_report.draw
    def _combined_draw(surface, font, m_pos):
        orig_rep_draw(surface, font, m_pos)
        self.btn_report_pgn.draw(surface, font, m_pos)
    self.btn_report.draw = _combined_draw

def _patched_render_pgn(self, board, selected_sq, legal_moves, anim_data, flipped,
                        white_time, black_time, selected_time, game_over_info,
                        battle, reviewer, exporter, material_info, p2p, p2p_active, code_input, input_focused,
                        dragging, drag_piece, mouse_pos):
    _orig_ui_render_pgn(self, board, selected_sq, legal_moves, anim_data, flipped,
                        white_time, black_time, selected_time, game_over_info,
                        battle, reviewer, exporter, material_info, p2p, p2p_active, code_input, input_focused,
                        dragging, drag_piece, mouse_pos)

    if pygame.mouse.get_pressed()[0] and self.btn_report_pgn.is_clicked(mouse_pos):
        pygame.time.wait(150)
        loaded_board = _pgn_loader.open_paste_ui()
        if loaded_board:
            board.reset()
            for mv in loaded_board.move_stack:
                board.push(mv)
            pygame.event.post(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                {"button": 1, "pos": self.btn_report.rect.center}
            ))

ChessUI.__init__ = _patched_init_pgn
ChessUI.render = _patched_render_pgn
