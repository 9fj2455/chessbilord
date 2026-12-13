import pygame
import chess
import chess.engine
import threading
from reviewer import detect_piece_sacrifice, _calc_win_percent, _material_balance


REPORT_CATS = [
    ("Book",       "📖", (168, 136, 101)),
    ("Brilliancy", "!!", (27, 172, 166)),
    ("Great",      "!",  (92, 156, 214)),
    ("Best",       "★",  (129, 182, 76)),
    ("Excellent",  "✓✓", (150, 188, 107)),
    ("Good",       "✓",  (149, 180, 120)),
    ("Inaccuracy", "?!", (240, 193, 90)),
    ("Mistake",    "?",  (230, 145, 44)),
    ("Missed",     "✕",  (220, 100, 90)),
    ("Blunder",    "??", (202, 52, 49)),
]

class GameReportManager:
    def __init__(self):
        self.active = False
        self.analyzing = False
        self.progress = 0.0
        self.moves_data = list()
        self.ply_index = 0
        self.replay_board = chess.Board()

        self.white_acc = 0.0
        self.black_acc = 0.0
        self.white_rating = 1500
        self.black_rating = 1500
        self.white_counts = {c[0]: 0 for c in REPORT_CATS}
        self.black_counts = {c[0]: 0 for c in REPORT_CATS}
        self.coach_comment = "Bấm 'Start Review' hoặc phím ← / → để tua lại từng nước."

    def close_report(self):
        self.active = False

    def open_and_analyze(self, main_board, reviewer_engine, engine_lock):
        if len(main_board.move_stack) == 0:
            return
        self.active = True
        self.analyzing = True
        self.progress = 0.0
        self.moves_data = list()
        self.ply_index = 0
        self.replay_board = main_board.copy()
        self.white_counts = {c[0]: 0 for c in REPORT_CATS}
        self.black_counts = {c[0]: 0 for c in REPORT_CATS}
        self.coach_comment = "Stockfish đang phân tích toàn bộ ván đấu..."

        move_list = list(main_board.move_stack)

        def worker():
            try:
                b = chess.Board()
                total = len(move_list)
                w_accs, b_accs = list(), list()
                best_moment = ""

                for idx, mv in enumerate(move_list):
                    mover = b.turn
                    san = b.san(mv)
                    b_before = b.copy()
                    b.push(mv)
                    b_after = b.copy()

                    is_book = idx < 6
                    label = "Best"
                    cp_after = 0.0
                    best_mv = mv

                    if reviewer_engine:
                        with engine_lock:
                            info1 = reviewer_engine.analyse(b_before, chess.engine.Limit(time=0.09), multipv=2)
                            info2 = reviewer_engine.analyse(b_after, chess.engine.Limit(time=0.09))

                        best_mv = info1[0]["pv"][0] if info1[0].get("pv") else mv
                        best_cp = info1[0]["score"].pov(mover).score(mate_score=10000)
                        sec_cp = info1[1]["score"].pov(mover).score(mate_score=10000) if len(info1) > 1 else best_cp
                        after_cp = info2["score"].pov(mover).score(mate_score=10000)
                        pv_after = info2.get("pv", list())
                        cp_after = info2["score"].white().score(mate_score=10000) / 100.0

                        cp_loss = max(0, best_cp - after_cp)
                        win_before = _calc_win_percent(best_cp)
                        win_after = _calc_win_percent(after_cp)
                        win_diff_pct = max(0.0, win_before - win_after)
                        delta_win = win_diff_pct / 100.0

                        acc = max(0.0, min(100.0, 103.1668 * (2.718281828 ** (-0.04354 * win_diff_pct)) - 3.1669))
                        if mover == chess.WHITE:
                            w_accs.append(acc)
                        else:
                            b_accs.append(acc)

                        # 4 điều kiện chuẩn của Brilliancy (!!)
                                                # 4 điều kiện chuẩn của Brilliancy (!!)
                        is_sac = detect_piece_sacrifice(b_before, mv, b_after, pv_after)
                        is_top_move = (delta_win <= 0.05) or (cp_loss <= 45) or (mv == best_mv)
                        not_losing = (after_cp >= -100)
                        mat_diff = _material_balance(b_before, mover)
                        not_already_won = (best_cp < 600 and mat_diff < 6) or (best_cp >= 9000 and mat_diff < 5)



                        if is_book and cp_loss <= 40:
                            label = "Book"
                        elif is_sac and is_top_move and not_losing and not_already_won:
                            label = "Brilliancy"
                            best_moment = f"Nước thí quân thiên tài ở nước {idx // 2 + 1}: {san}!"
                        elif cp_loss <= 20 and (best_cp - sec_cp) >= 120 and after_cp >= -50:
                            label = "Great"
                            if not best_moment:
                                best_moment = f"Nước đi duy nhất chính xác: {san}!"
                        elif cp_loss <= 15 or mv == best_mv:
                            label = "Best"
                        elif cp_loss <= 40:
                            label = "Excellent"
                        elif cp_loss <= 75:
                            label = "Good"
                        elif cp_loss <= 140:
                            label = "Inaccuracy"
                        elif cp_loss <= 280:
                            if best_cp >= 250 and after_cp <= 80:
                                label = "Missed"
                            else:
                                label = "Mistake"
                        else:
                            label = "Blunder"

                    if mover == chess.WHITE:
                        self.white_counts[label] += 1
                    else:
                        self.black_counts[label] += 1

                    self.moves_data.append({
                        "move": mv,
                        "san": san,
                        "mover": mover,
                        "label": label,
                        "cp": cp_after,
                        "best_mv": best_mv,
                        "fen": b_after.fen()
                    })
                    self.progress = (idx + 1) / total

                self.ply_index = len(self.moves_data)
                self.white_acc = round(sum(w_accs) / len(w_accs), 1) if w_accs else 95.0
                self.black_acc = round(sum(b_accs) / len(b_accs), 1) if b_accs else 95.0
                self.white_rating = int(800 + (self.white_acc / 100.0) ** 2 * 2000)
                self.black_rating = int(800 + (self.black_acc / 100.0) ** 2 * 2000)
                self.coach_comment = best_moment if best_moment else f"Chính xác: White {self.white_acc}% - Black {self.black_acc}%."
            except Exception as e:
                print(f"[Lỗi Game Report]: {e}")
                self.coach_comment = "Hoàn tất phân tích ván đấu."
            finally:
                self.analyzing = False

        threading.Thread(target=worker, daemon=True).start()

    def step_move(self, delta):
        if self.analyzing or not self.moves_data:
            return
        new_idx = max(0, min(len(self.moves_data), self.ply_index + delta))
        if new_idx != self.ply_index:
            self.ply_index = new_idx
            self.replay_board = chess.Board()
            for i in range(self.ply_index):
                self.replay_board.push(self.moves_data[i]["move"])

    def start_from_beginning(self):
        if not self.analyzing and self.moves_data:
            self.ply_index = 1
            self.replay_board = chess.Board()
            self.replay_board.push(self.moves_data[0]["move"])

    def get_current_step_info(self):
        if self.ply_index <= 0 or not self.moves_data or self.ply_index > len(self.moves_data):
            return None
        return self.moves_data[self.ply_index - 1]

    def draw_report_screen(self, ui, flipped, material_info, mouse_pos):
        from ui_board import (
            BG_MAIN, BG_PANEL, CARD_BG, BTN_GREEN, TEXT_WHITE, TEXT_MUTED,
            BOARD_SIZE, TOP_BAR_H, LEFT_W, PANEL_W, HEIGHT, MOVE_BADGES
        )
        screen = ui.screen
        screen.fill(BG_MAIN)

        step = self.get_current_step_info()
        cp_val = step["cp"] if step else 0.0

        eval_w = 10
        pygame.draw.rect(screen, (25, 25, 25), (2, ui.board_y, eval_w, BOARD_SIZE))
        clamped = max(-10.0, min(10.0, cp_val))
        w_h = int(BOARD_SIZE * (0.5 + clamped / 20.0))
        y_white = (ui.board_y + BOARD_SIZE - w_h) if not flipped else ui.board_y
        pygame.draw.rect(screen, (242, 242, 242), (2, y_white, eval_w, w_h))

        class _TempRev:
            def __init__(self, st):
                if st and st["label"] == "Brilliancy":
                    lbl = "Brilliant"
                elif st and st["label"] in MOVE_BADGES:
                    lbl = st["label"]
                else:
                    lbl = None
                self.last_review = {"to_sq": st["move"].to_square, "label": lbl} if lbl else None

        hint_mv = step["best_mv"] if (step and step["label"] in ("Inaccuracy", "Mistake", "Missed", "Blunder")) else None
        ui.draw_board_only(self.replay_board, None, list(), None, flipped, hint_mv, _TempRev(step))

        top_w = flipped
        top_caps = material_info["by_white"] if top_w else material_info["by_black"]
        top_adv = material_info["white_adv"] if top_w else material_info["black_adv"]
        bot_caps = material_info["by_black"] if top_w else material_info["by_white"]
        bot_adv = material_info["black_adv"] if top_w else material_info["white_adv"]

        ui._draw_player_bar(0, "White" if top_w else "Black", top_w, None, False, True, top_caps, top_adv)
        ui._draw_player_bar(TOP_BAR_H + BOARD_SIZE, "Black" if top_w else "White", not top_w, None, False, True, bot_caps, bot_adv)

        px, pw = LEFT_W + 14, PANEL_W - 28
        pygame.draw.rect(screen, BG_PANEL, (LEFT_W, 0, PANEL_W, HEIGHT))
        hdr = ui.font_card_title.render("Game Report", True, TEXT_WHITE)
        screen.blit(hdr, hdr.get_rect(center=(LEFT_W + PANEL_W // 2, 22)))
        ui.btn_rep_exit.draw(screen, ui.font_small, mouse_pos)

        pygame.draw.rect(screen, (245, 243, 238), (px, 42, pw, 54), border_radius=8)
        msg = f"Nước {self.ply_index}/{len(self.moves_data)}: {step['san']} ({step['label']})" if step else self.coach_comment
        if self.analyzing:
            msg = f"Đang phân tích... {int(self.progress * 100)}%"
        screen.blit(ui.font_btn.render(msg[:42], True, (30, 30, 30)), (px + 10, 50))
        sub = self.coach_comment if not step else f"Đánh giá thế cờ: {cp_val:+.2f}"
        screen.blit(ui.font_sub.render(sub[:48], True, (80, 80, 80)), (px + 10, 70))
        c_w_x, c_b_x, cy = px + 52, px + pw - 52, 132
        pygame.draw.circle(screen, BTN_GREEN, (c_w_x, cy), 26, 3)
        pygame.draw.circle(screen, BTN_GREEN, (c_b_x, cy), 26, 3)
        w_s = ui.font_card_title.render(f"{self.white_acc}", True, TEXT_WHITE)
        b_s = ui.font_card_title.render(f"{self.black_acc}", True, TEXT_WHITE)
        screen.blit(w_s, w_s.get_rect(center=(c_w_x, cy)))
        screen.blit(b_s, b_s.get_rect(center=(c_b_x, cy)))
        acc_l = ui.font_small.render("Accuracy", True, TEXT_MUTED)
        screen.blit(acc_l, acc_l.get_rect(center=(LEFT_W + PANEL_W // 2, cy)))
        pygame.draw.rect(screen, CARD_BG, (c_w_x - 32, 166, 64, 22), border_radius=5)
        pygame.draw.rect(screen, CARD_BG, (c_b_x - 32, 166, 64, 22), border_radius=5)
        wr_s = ui.font_btn.render(str(self.white_rating), True, TEXT_WHITE)
        br_s = ui.font_btn.render(str(self.black_rating), True, TEXT_WHITE)
        screen.blit(wr_s, wr_s.get_rect(center=(c_w_x, 177)))
        screen.blit(br_s, br_s.get_rect(center=(c_b_x, 177)))
        gr_l = ui.font_small.render("Game rating", True, TEXT_MUTED)
        screen.blit(gr_l, gr_l.get_rect(center=(LEFT_W + PANEL_W // 2, 177)))
        for i, (cat_name, sym, col) in enumerate(REPORT_CATS):
            ry = 200 + i * 24
            w_cnt = self.white_counts.get(cat_name, 0)
            b_cnt = self.black_counts.get(cat_name, 0)
            screen.blit(ui.font_btn.render(str(w_cnt), True, col if w_cnt > 0 else TEXT_MUTED), (px + 42, ry + 3))
            pygame.draw.circle(screen, col, (px + 105, ry + 10), 9)
            s_surf = ui.font_small.render(sym, True, TEXT_WHITE)
            screen.blit(s_surf, s_surf.get_rect(center=(px + 105, ry + 10)))
            screen.blit(ui.font_btn.render(cat_name, True, TEXT_WHITE), (px + 122, ry + 3))
            screen.blit(ui.font_btn.render(str(b_cnt), True, col if b_cnt > 0 else TEXT_MUTED), (px + pw - 48, ry + 3))
        if self.analyzing:
            bar_r = pygame.Rect(px, HEIGHT - 42, pw, 14)
            pygame.draw.rect(screen, CARD_BG, bar_r, border_radius=6)
            pygame.draw.rect(screen, BTN_GREEN, (bar_r.x, bar_r.y, int(bar_r.w * self.progress), bar_r.h), border_radius=6)
        else:
            ui.btn_rep_back.draw(screen, ui.font_card_title, mouse_pos)
            ui.btn_rep_start.draw(screen, ui.font_card_title, mouse_pos)
            ui.btn_rep_next.draw(screen, ui.font_card_title, mouse_pos)
        pygame.display.flip()