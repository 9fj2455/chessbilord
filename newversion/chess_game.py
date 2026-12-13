import pygame
import chess
import tkinter as tk
from tkinter import filedialog
import sys
import os
import annotations
import openings
import annotations
import openings
import pgn_report
import os
from setup_stockfish import ensure_stockfish_installed
ensure_stockfish_installed(os.path.dirname(os.path.abspath(__file__)))



from battle import BattleManager
from reviewer import MoveReviewer
from exporter import GameExporter
from material import MaterialTracker
from network import P2PNetwork
from game_report import GameReportManager
from ui_board import ChessUI, BOARD_SIZE, LEFT_W, PANEL_W, HEIGHT

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FPS = 60

def pick_engine_exe():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.askopenfilename(
        title="Chọn file thực thi Engine cờ vua (.exe)",
        filetypes=[("Chess Engine Executable", "*.exe"), ("All Files", "*.*")]
    )
    root.destroy()
    return file_path

def copy_to_clipboard(text):
    root = tk.Tk()
    root.withdraw()
    root.clipboard_clear()
    root.clipboard_append(text)
    root.update()
    root.destroy()

def main():
    pygame.init()
    clock = pygame.time.Clock()

    ui = ChessUI(BASE_DIR)
    battle = BattleManager(BASE_DIR)
    reviewer = MoveReviewer(battle.get_stockfish_path())
    exporter = GameExporter(BASE_DIR)
    p2p = P2PNetwork()
    report = GameReportManager()

    board = chess.Board()
    selected_sq = None
    legal_moves = list()
    dragging = False
    drag_piece = None

    p2p_active = False
    code_input = ""
    input_focused = False

    selected_time = 300.0
    white_time = selected_time
    black_time = selected_time
    game_over_info = None
    anim_data = None
    dragging_slider = None

    def get_flipped():
        if p2p_active:
            return p2p.connected and (not p2p.is_host)
        if battle.mode == battle.MODE_PVB:
            return battle.player_color == chess.BLACK
        return False

    def reset_game(send_net=False):
        nonlocal selected_sq, legal_moves, white_time, black_time, game_over_info, anim_data
        board.reset()
        selected_sq = None
        legal_moves = list()
        white_time = selected_time
        black_time = selected_time
        game_over_info = None
        anim_data = None
        battle.reset_state()
        reviewer.reset()
        report.close_report()
        if send_net and p2p_active and p2p.connected:
            p2p.send_reset()

    def trigger_export_png():
        ui.draw_board_only(board, None, list(), None, get_flipped(), battle.hint_move, reviewer)
        exporter.export_board_png(ui.screen, ui.board_x, ui.board_y, BOARD_SIZE)

    def trigger_move(move, from_network=False):
        nonlocal anim_data, selected_sq, legal_moves
        if board.piece_at(move.from_square).piece_type == chess.PAWN:
            if chess.square_rank(move.to_square) in (0, 7) and move.promotion is None:
                move.promotion = chess.QUEEN

        board_before = board.copy()
        san_str = board.san(move)

        flipped = get_flipped()
        piece = board.piece_at(move.from_square)
        sx, sy = ui.sq_to_coords(move.from_square, flipped)
        ex, ey = ui.sq_to_coords(move.to_square, flipped)

        board.push(move)
        board_after = board.copy()

        anim_data = {
            'piece': piece.symbol(),
            'start_pos': (sx, sy),
            'end_pos': (ex, ey),
            'to_sq': move.to_square,
            'elapsed': 0.0,
            'duration': 0.14
        }
        selected_sq = None
        legal_moves = list()
        battle.hint_move = None

        if p2p_active and p2p.connected and not from_network:
            p2p.send_move(move.uci())

        reviewer.analyze_move(board_before, move, board_after, san_str, board)

    while True:
        dt = clock.tick(FPS) / 1000.0
        mouse_pos = pygame.mouse.get_pos()
        flipped = get_flipped()
        exporter.update(dt)

        # Nhận nước đi & lệnh từ đối thủ P2P
        if p2p_active:
            while p2p.incoming_commands:
                cmd = p2p.incoming_commands.pop(0)
                if cmd == "reset":
                    reset_game(send_net=False)
            while p2p.incoming_moves and not anim_data:
                uci_str = p2p.incoming_moves.pop(0)
                try:
                    net_mv = chess.Move.from_uci(uci_str)
                    if net_mv in board.legal_moves:
                        trigger_move(net_mv, from_network=True)
                except Exception:
                    pass

        # Cập nhật đồng hồ (tạm dừng khi đang mở trang Game Report)
        if not report.active and not game_over_info and len(board.move_stack) > 0 and selected_time is not None:
            if board.turn == chess.WHITE:
                white_time -= dt
                if white_time <= 0:
                    white_time = 0
                    game_over_info = ("BLACK THẮNG", "White hết thời gian")
            else:
                black_time -= dt
                if black_time <= 0:
                    black_time = 0
                    game_over_info = ("WHITE THẮNG", "Black hết thời gian")

        # Kiểm tra kết thúc ván
        if not game_over_info and board.is_game_over():
            if board.is_checkmate():
                winner = "BLACK THẮNG" if board.turn == chess.WHITE else "WHITE THẮNG"
                game_over_info = (winner, "Bằng chiếu bí (Checkmate)")
            elif board.is_stalemate():
                game_over_info = ("HÒA CỜ", "Hết nước đi (Stalemate)")
            elif board.is_insufficient_material():
                game_over_info = ("HÒA CỜ", "Không đủ quân chiếu bí")
            else:
                game_over_info = ("HÒA CỜ", "Theo luật FIDE")

        # Bot tự động đi khi đang ở chế độ Bot và không mở Report
        if not p2p_active and not report.active:
            battle.update(board, bool(game_over_info), bool(anim_data), trigger_move)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                p2p.disconnect()
                battle.close()
                reviewer.close()
                pygame.quit()
                sys.exit()

            # Xử lý sự kiện riêng khi đang ở trang Game Report
            if report.active:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_LEFT:
                        report.step_move(-1)
                    elif event.key == pygame.K_RIGHT:
                        report.step_move(1)
                    elif event.key == pygame.K_ESCAPE:
                        report.close_report()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if ui.btn_rep_exit.is_clicked(pos):
                        report.close_report()
                    elif ui.btn_rep_back.is_clicked(pos):
                        report.step_move(-1)
                    elif ui.btn_rep_next.is_clicked(pos):
                        report.step_move(1)
                    elif ui.btn_rep_start.is_clicked(pos):
                        report.start_from_beginning()
                continue

            if event.type == pygame.KEYDOWN:
                if input_focused and p2p_active:
                    if event.key == pygame.K_BACKSPACE:
                        code_input = code_input[:-1]
                    elif event.key == pygame.K_RETURN and code_input:
                        p2p.join_room(code_input)
                        reset_game(send_net=False)
                        input_focused = False
                    elif event.key == pygame.K_v and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                        root = tk.Tk()
                        root.withdraw()
                        try:
                            clip = root.clipboard_get().strip().upper()[:6]
                            code_input = clip
                        except Exception:
                            pass
                        root.destroy()
                    elif event.unicode.isalnum() and len(code_input) < 6:
                        code_input += event.unicode.upper()
                    continue

                if event.key == pygame.K_r:
                    reset_game(send_net=True)
                elif event.key == pygame.K_h:
                    battle.request_hint(board)
                elif event.key == pygame.K_p:
                    trigger_export_png()
                elif event.key == pygame.K_s:
                    exporter.export_game_pgn(board, battle)
                elif event.key == pygame.K_z and not p2p_active and not anim_data and not battle.ai_thinking:
                    if battle.mode == battle.MODE_PVB and len(board.move_stack) >= 2:
                        board.pop()
                        board.pop()
                    battle.hint_move = None
                    reviewer.last_review = None
                    game_over_info = None

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                input_focused = ui.input_box_rect.collidepoint(pos) if p2p_active else False

                if ui.card_bot.is_clicked(pos) and p2p_active:
                    p2p_active = False
                    p2p.disconnect()
                    reset_game()
                elif ui.card_p2p.is_clicked(pos) and not p2p_active:
                    p2p_active = True
                    reset_game()

                if not p2p_active:
                    if ui.btn_side_w.is_clicked(pos):
                        battle.set_mode(battle.MODE_PVB)
                        battle.player_color = chess.WHITE
                        reset_game()
                    elif ui.btn_side_b.is_clicked(pos):
                        battle.set_mode(battle.MODE_PVB)
                        battle.player_color = chess.BLACK
                        reset_game()
                    elif ui.btn_bvb.is_clicked(pos) and battle.set_mode(battle.MODE_BVB):
                        reset_game()
                    elif ui.btn_eng_w.is_clicked(pos):
                        battle.cycle_white_engine()
                    elif ui.btn_eng_b.is_clicked(pos):
                        battle.cycle_black_engine()
                    elif ui.btn_browse.is_clicked(pos):
                        chosen_exe = pick_engine_exe()
                        if chosen_exe:
                            ok, msg = battle.add_engine_from_path(chosen_exe)
                            exporter.status_msg = msg
                            exporter.msg_timer = 4.0
                            if ok:
                                sf_path = battle.get_stockfish_path()
                                if sf_path:
                                    reviewer.close()
                                    reviewer = MoveReviewer(sf_path)
                                reset_game()
                    elif ui.slider_w_rect.inflate(10, 12).collidepoint(pos) and battle.has_engine:
                        dragging_slider = "w"
                    elif ui.slider_b_rect.inflate(10, 12).collidepoint(pos) and battle.has_engine:
                        dragging_slider = "b"
                else:
                    if ui.btn_host_p2p.is_clicked(pos):
                        code_input = p2p.host_room()
                        reset_game(send_net=False)
                    elif ui.btn_join_p2p.is_clicked(pos) and code_input:
                        p2p.join_room(code_input)
                        reset_game(send_net=False)
                    elif ui.btn_copy_code.is_clicked(pos) and code_input:
                        copy_to_clipboard(code_input)
                        exporter.status_msg = f"Đã copy mã: {code_input}"
                        exporter.msg_timer = 3.0

                if ui.btn_hint.is_clicked(pos):
                    battle.request_hint(board)
                elif ui.btn_new.is_clicked(pos):
                    reset_game(send_net=True)
                elif ui.btn_png.is_clicked(pos):
                    trigger_export_png()
                elif ui.btn_pgn.is_clicked(pos):
                    exporter.export_game_pgn(board, battle)
                elif ui.btn_report.is_clicked(pos) and len(board.move_stack) > 0:
                    report.open_and_analyze(board, reviewer.engine, reviewer.lock)
                elif ui.btn_undo.is_clicked(pos) and not p2p_active and not anim_data and not battle.ai_thinking:
                    if battle.mode == battle.MODE_PVB and len(board.move_stack) >= 2:
                        board.pop()
                        board.pop()
                    battle.hint_move = None
                    reviewer.last_review = None
                    game_over_info = None

                for btn, sec in ui.time_buttons:
                    if btn.is_clicked(pos):
                        selected_time = sec
                        reset_game(send_net=True)

                can_move = False
                if not game_over_info and not anim_data:
                    if p2p_active:
                        if p2p.connected:
                            my_color = chess.WHITE if p2p.is_host else chess.BLACK
                            can_move = board.turn == my_color
                        else:
                            can_move = True
                    else:
                        can_move = not battle.is_bot_turn(board.turn)

                if can_move:
                    sq = ui.coords_to_sq(*pos, flipped)
                    if sq is not None:
                        chosen_move = next(
                            (m for m in legal_moves if m.to_square == sq),
                            None
                        )
                        if chosen_move:
                            trigger_move(chosen_move)
                        else:
                            piece = board.piece_at(sq)
                            if piece and piece.color == board.turn:
                                selected_sq = sq
                                legal_moves = [
                                    m for m in board.legal_moves
                                    if m.from_square == sq
                                ]
                                dragging = True
                                drag_piece = piece.symbol()
                            else:
                                selected_sq = None
                                legal_moves = list()

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if dragging_slider:
                    dragging_slider = None
                    battle.apply_all_elos()
                if dragging:
                    dragging = False
                    sq = ui.coords_to_sq(*event.pos, flipped)
                    if sq is not None and sq != selected_sq:
                        chosen_move = next(
                            (m for m in legal_moves if m.to_square == sq),
                            None
                        )
                        if chosen_move:
                            trigger_move(chosen_move)
                    drag_piece = None

            elif event.type == pygame.MOUSEMOTION and dragging_slider:
                mx, my = event.pos
                rect = ui.slider_w_rect
                ratio = max(0.0, min(1.0, (mx - rect.x) / rect.w))
                val = (int(1320 + ratio * (3250 - 1320)) // 10) * 10
                if dragging_slider == "w":
                    battle.white_elo = val
                elif dragging_slider == "b":
                    battle.black_elo = val

        if anim_data:
            anim_data['elapsed'] += dt
            if anim_data['elapsed'] >= anim_data['duration']:
                anim_data = None

        if report.active:
            rep_mat = MaterialTracker.get_captured_info(report.replay_board)
            ui.render_report(report, flipped, rep_mat, mouse_pos)
        else:
            material_info = MaterialTracker.get_captured_info(board)
            ui.render(
                board, selected_sq, legal_moves, anim_data, flipped,
                white_time, black_time, selected_time, game_over_info,
                battle, reviewer, exporter, material_info,
                p2p, p2p_active, code_input, input_focused,
                dragging, drag_piece, mouse_pos
            )


if __name__ == "__main__":
    main()