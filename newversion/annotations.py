import pygame
import math
from ui_board import ChessUI, SQ_SIZE, WIDTH, HEIGHT

ARROW_USER_COLOR = (255, 170, 0, 210)     # Màu cam chuẩn Chess.com
ARROW_PREVIEW_COLOR = (255, 170, 0, 120)  # Màu cam mờ khi đang kéo chuột

class BoardAnnotations:
    def __init__(self):
        self.arrows = list()       # Danh sách các cặp (from_sq, to_sq)
        self.drag_start_sq = None
        self.ui_ref = None
        self.flipped = False

    def draw_arrow(self, surface, ui, from_sq, to_sq, flipped, color):
        x1, y1 = ui.sq_to_coords(from_sq, flipped)
        x2, y2 = ui.sq_to_coords(to_sq, flipped)
        start = (x1 + SQ_SIZE // 2, y1 + SQ_SIZE // 2)
        end = (x2 + SQ_SIZE // 2, y2 + SQ_SIZE // 2)

        dx = end[0] - start[0]
        dy = end[1] - start[1]
        if math.hypot(dx, dy) < 10:
            return

        angle = math.atan2(dy, dx)
        head_len, head_w, shaft_w = 20, 16, 8
        sx = start[0] + math.cos(angle) * 10
        sy = start[1] + math.sin(angle) * 10
        ex = end[0] - math.cos(angle) * (head_len - 4)
        ey = end[1] - math.sin(angle) * (head_len - 4)

        arrow_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.line(arrow_surf, color, (sx, sy), (ex, ey), shaft_w)

        tip = end
        left = (end[0] - head_len * math.cos(angle) + head_w * math.sin(angle),
                end[1] - head_len * math.sin(angle) - head_w * math.cos(angle))
        right = (end[0] - head_len * math.cos(angle) - head_w * math.sin(angle),
                 end[1] - head_len * math.sin(angle) + head_w * math.cos(angle))
        pygame.draw.polygon(arrow_surf, color, [tip, left, right])
        surface.blit(arrow_surf, (0, 0))

    def handle_events(self, events):
        if not self.ui_ref:
            return
        for ev in events:
            if ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1:
                    # Chuột trái -> Xóa toàn bộ mũi tên
                    self.arrows.clear()
                    self.drag_start_sq = None
                elif ev.button == 3:
                    # Chuột phải -> Bắt đầu kéo mũi tên
                    sq = self.ui_ref.coords_to_sq(*ev.pos, self.flipped)
                    if sq is not None:
                        self.drag_start_sq = sq

            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 3:
                if self.drag_start_sq is not None:
                    end_sq = self.ui_ref.coords_to_sq(*ev.pos, self.flipped)
                    if end_sq is not None and end_sq != self.drag_start_sq:
                        pair = (self.drag_start_sq, end_sq)
                        if pair in self.arrows:
                            self.arrows.remove(pair)
                        else:
                            self.arrows.append(pair)
                    self.drag_start_sq = None

    def render_all(self, ui, flipped):
        self.ui_ref = ui
        self.flipped = flipped

        for from_sq, to_sq in self.arrows:
            self.draw_arrow(ui.screen, ui, from_sq, to_sq, flipped, ARROW_USER_COLOR)

        # Vẽ mũi tên xem trước trong lúc đang giữ chuột phải kéo
        if self.drag_start_sq is not None:
            mx, my = pygame.mouse.get_pos()
            hover_sq = ui.coords_to_sq(mx, my, flipped)
            if hover_sq is not None and hover_sq != self.drag_start_sq:
                self.draw_arrow(ui.screen, ui, self.drag_start_sq, hover_sq, flipped, ARROW_PREVIEW_COLOR)

# Tự động gắn vào Pygame & ChessUI khi import file này
_annotator = BoardAnnotations()
_orig_get_events = pygame.event.get
_orig_draw_board = ChessUI.draw_board_only

def _wrapped_get_events(*args, **kwargs):
    evs = _orig_get_events(*args, **kwargs)
    _annotator.handle_events(evs)
    return evs

def _wrapped_draw_board(self, board, selected_sq, legal_moves, anim_data, flipped, hint_move, reviewer):
    _orig_draw_board(self, board, selected_sq, legal_moves, anim_data, flipped, hint_move, reviewer)
    _annotator.render_all(self, flipped)

pygame.event.get = _wrapped_get_events
ChessUI.draw_board_only = _wrapped_draw_board
