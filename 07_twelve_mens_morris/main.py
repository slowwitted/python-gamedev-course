"""
بازی ۷: دوز ۱۲ تایی (Twelve Men's Morris / Morabaraba)
======================================================
مفاهیم آموزشی این پروژه:
1. مدل‌سازی تخته بازی به صورت «گراف ۲۴ رأسی» با لیست مجاورت (Adjacency List)
   - ۳ مربع هم‌مرکز که هم وسط اضلاع و هم گوشه‌ها به هم وصل هستند و داخل مربع مرکزی خطی رد نمی‌شود.
2. مدیریت ماشین حالت دو فازی + زیرحالت حذف (PLACEMENT -> SLIDING و CAPTURE):
   - هر بازیکن ۱۲ مهره دارد؛ در فاز اول در هر نقطه خالی دلخواه می‌گذارد.
   - در فاز دوم هر مهره فقط یک اسلایس (به گره همسایه متصل) حرکت می‌کند.
   - با ساخت هر ۳تایی در یک راستا (Mill)، یک مهره حریف (از روی صفحه یا از دست حریف)
     به داخل مربع وسطی (قبرستان مهره‌ها) منتقل می‌شود.
3. پیاده‌سازی هوش مصنوعی مبتنی بر تابع امتیازدهی (Heuristic AI) + حالت ۲ نفره
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Optional

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.game_utils import record_game_result, set_game_icon  # noqa: E402

# =============================================================================
# بخش ۱: ثوابت و هندسه گراف ۲۴ رأسی تخته دوز ۱۲ تایی
# =============================================================================
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 720
FPS = 60

BOARD_ORIGIN_X = 95
BOARD_ORIGIN_Y = 125
GRID_STEP = 82  # فاصله بین هر واحد از شبکه ۶×۶ تخته

NODE_RADIUS = 17
CLICK_RADIUS = 24

# پالت رنگی
BG_COLOR = (20, 24, 35)
PANEL_COLOR = (30, 36, 52)
BOARD_BG = (38, 46, 66)
CENTER_BOX_COLOR = (26, 31, 46)
LINE_COLOR = (132, 148, 182)
NODE_EMPTY = (56, 68, 96)
P1_COLOR = (242, 86, 102)       # بازیکن ۱: قرمز
P2_COLOR = (64, 186, 242)       # بازیکن ۲ / AI: آبی
SELECT_COLOR = (250, 212, 84)   # طلایی برای مهره انتخاب‌شده
VALID_MOVE_COLOR = (72, 224, 142)
CAPTURE_COLOR = (255, 120, 60)
TEXT_COLOR = (236, 240, 248)
SUBTEXT_COLOR = (158, 172, 198)
BTN_ACTIVE = (76, 132, 238)
BTN_IDLE = (48, 58, 80)

# مختصات شبکه‌ای (0..6, 0..6) برای ۲۴ نقطه تقاطع:
# 0..7: مربع بیرونی | 8..15: مربع میانی | 16..23: مربع داخلی
NODE_GRID_COORDS: dict[int, tuple[int, int]] = {
    # مربع بیرونی (ساعت‌گرد از بالا-چپ)
    0: (0, 0), 1: (3, 0), 2: (6, 0), 3: (6, 3),
    4: (6, 6), 5: (3, 6), 6: (0, 6), 7: (0, 3),
    # مربع میانی
    8: (1, 1), 9: (3, 1), 10: (5, 1), 11: (5, 3),
    12: (5, 5), 13: (3, 5), 14: (1, 5), 15: (1, 3),
    # مربع داخلی (داخل آن هیچ خطی رد نمی‌شود)
    16: (2, 2), 17: (3, 2), 18: (4, 2), 19: (4, 3),
    20: (4, 4), 21: (3, 4), 22: (2, 4), 23: (2, 3),
}

# لیست مجاورت گراف (Adjacency List): هر گره دقیقاً به کدام گره‌ها با یک اسلایس وصل است
ADJACENCY: dict[int, list[int]] = {
    0: [1, 7, 8],       1: [0, 2, 9],        2: [1, 3, 10],       3: [2, 4, 11],
    4: [3, 5, 12],      5: [4, 6, 13],       6: [5, 7, 14],       7: [6, 0, 15],
    8: [9, 15, 0, 16],  9: [8, 10, 1, 17],   10: [9, 11, 2, 18],  11: [10, 12, 3, 19],
    12: [11, 13, 4, 20], 13: [12, 14, 5, 21], 14: [13, 15, 6, 22], 15: [14, 8, 7, 23],
    16: [17, 23, 8],    17: [16, 18, 9],     18: [17, 19, 10],    19: [18, 20, 11],
    20: [19, 21, 12],   21: [20, 22, 13],    22: [21, 23, 14],    23: [22, 16, 15],
}

# تمام ۲۰ خط ۳تایی (Mill) ممکن روی تخته دوز ۱۲ تایی:
# ۴ ضلع بیرونی + ۴ ضلع میانی + ۴ ضلع داخلی + ۴ خط وسط اضلاع + ۴ خط قطری گوشه‌ها
MILLS: list[tuple[int, int, int]] = [
    # اضلاع مربع بیرونی
    (0, 1, 2), (2, 3, 4), (4, 5, 6), (6, 7, 0),
    # اضلاع مربع میانی
    (8, 9, 10), (10, 11, 12), (12, 13, 14), (14, 15, 8),
    # اضلاع مربع داخلی
    (16, 17, 18), (18, 19, 20), (20, 21, 22), (22, 23, 16),
    # اتصالات وسط اضلاع بین ۳ مربع
    (1, 9, 17), (3, 11, 19), (5, 13, 21), (7, 15, 23),
    # اتصالات قطری گوشه‌ها بین ۳ مربع
    (0, 8, 16), (2, 10, 18), (4, 12, 20), (6, 14, 22),
]

# برای سرعت بیشتر، از قبل برای هر گره مشخص می‌کنیم عضو کدام Millها است
NODE_TO_MILLS: dict[int, list[tuple[int, int, int]]] = {
    n: [m for m in MILLS if n in m] for n in range(24)
}


def node_pixel_pos(node: int) -> tuple[int, int]:
    """تبدیل شماره گره (0..23) به مختصات پیکسلی روی صفحه."""
    gx, gy = NODE_GRID_COORDS[node]
    return (BOARD_ORIGIN_X + gx * GRID_STEP, BOARD_ORIGIN_Y + gy * GRID_STEP)


# =============================================================================
# بخش ۲: کلاس منطق بازی دوز ۱۲ تایی + هوش مصنوعی Heuristic
# =============================================================================
class TwelveMensMorrisGame:
    """مدیریت کامل قوانین بازی، گراف ۲۴ رأسی، تشخیص دوز، انتقال به مربع وسط و AI."""

    def __init__(self) -> None:
        self.mode: str = "AI"  # "2P" یا "AI"
        self.reset()

    def reset(self) -> None:
        # وضعیت هر ۲۴ گره: 0 (خالی)، 1 (بازیکن قرمز)، 2 (بازیکن آبی)
        self.board: list[int] = [0] * 24
        self.in_hand: dict[int, int] = {1: 12, 2: 12}
        # مهره‌های حذف‌شده هر بازیکن که داخل مربع وسطی نمایش داده می‌شوند
        self.captured_center: list[int] = []

        self.current_player: int = 1
        self.awaiting_capture: bool = False
        self.selected_node: Optional[int] = None
        self.winner: Optional[int] = None
        self.win_reason: str = ""
        self.result_recorded: bool = False
        self.last_mill: Optional[tuple[int, int, int]] = None
        self.status_msg: str = "Player 1: Place a piece on any empty node."

    def set_mode(self, mode: str) -> None:
        if mode != self.mode:
            self.mode = mode
            self.reset()

    def opponent(self, player: Optional[int] = None) -> int:
        p = self.current_player if player is None else player
        return 2 if p == 1 else 1

    def pieces_on_board(self, player: int) -> int:
        return sum(1 for cell in self.board if cell == player)

    def total_pieces(self, player: int) -> int:
        return self.in_hand[player] + self.pieces_on_board(player)

    def phase_of(self, player: int) -> str:
        """فاز ۱ (PLACEMENT) تا وقتی مهره در دست هست؛ پس از آن فاز ۲ (SLIDING)."""
        return "PLACEMENT" if self.in_hand[player] > 0 else "SLIDING"

    def forms_mill(self, node: int, player: int) -> Optional[tuple[int, int, int]]:
        """بررسی می‌کند آیا مهره player در گره node یک خط ۳تایی (Mill) ساخته است یا نه."""
        for mill in NODE_TO_MILLS[node]:
            if all(self.board[idx] == player for idx in mill):
                return mill
        return None

    def get_capturable_board_nodes(self, target_player: int) -> list[int]:
        """
        مهره‌های روی صفحه حریف که قابل انتقال به مربع وسطی هستند:
        طبق قانون استاندارد، اول مهره‌هایی که داخل دوز نیستند؛ اگر همه داخل دوز بودند، همه مجازند.
        """
        opp_nodes = [i for i, v in enumerate(self.board) if v == target_player]
        non_mill = [n for n in opp_nodes if self.forms_mill(n, target_player) is None]
        return non_mill if non_mill else opp_nodes

    def can_capture_from_hand(self, target_player: int) -> bool:
        """بررسی آیا می‌توان از مهره‌های داخل دست حریف یکی را به مربع وسطی برد."""
        return self.in_hand[target_player] > 0

    def valid_moves_from(self, node: int) -> list[int]:
        """همسایه‌های خالی متصل به گره node (حرکت دقیقاً یک اسلایس)."""
        return [nb for nb in ADJACENCY[node] if self.board[nb] == 0]

    def has_any_legal_move(self, player: int) -> bool:
        """بررسی آیا بازیکن در نوبت خود حداقل یک حرکت مجاز دارد."""
        if self.in_hand[player] > 0:
            return any(cell == 0 for cell in self.board)
        for i, cell in enumerate(self.board):
            if cell == player and self.valid_moves_from(i):
                return True
        return False

    # -------------------------------------------------------------------------
    # اعمال کنش‌های بازیکن (Place / Slide / Capture)
    # -------------------------------------------------------------------------
    def click_node(self, node: int) -> bool:
        """پردازش کلیک روی یکی از ۲۴ نقطه تخته."""
        if self.winner is not None:
            return False

        p = self.current_player
        opp = self.opponent(p)

        # حالت الف: بازیکن ۳تایی ساخته و باید یک مهره حریف را به مربع وسطی منتقل کند
        if self.awaiting_capture:
            if node in self.get_capturable_board_nodes(opp):
                self.board[node] = 0
                self.captured_center.append(opp)
                self._finish_capture()
                return True
            return False

        # حالت ب: فاز ۱ (چینش مهره از دست در هر نقطه خالی)
        if self.phase_of(p) == "PLACEMENT":
            if self.board[node] != 0:
                return False
            self.board[node] = p
            self.in_hand[p] -= 1
            self._after_piece_placed_or_moved(node)
            return True

        # حالت ج: فاز ۲ (انتخاب مهره خودی و حرکت یک اسلایس به همسایه خالی)
        if self.board[node] == p:
            self.selected_node = node
            return True

        if self.selected_node is not None and node in self.valid_moves_from(self.selected_node):
            self.board[self.selected_node] = 0
            self.board[node] = p
            self.selected_node = None
            self._after_piece_placed_or_moved(node)
            return True

        return False

    def capture_from_opponent_hand(self) -> bool:
        """انتقال یکی از مهره‌های داخل دست حریف به مربع وسطی (در حالت Capture)."""
        if self.winner is not None or not self.awaiting_capture:
            return False
        opp = self.opponent()
        if self.in_hand[opp] <= 0:
            return False
        self.in_hand[opp] -= 1
        self.captured_center.append(opp)
        self._finish_capture()
        return True

    def _after_piece_placed_or_moved(self, dest_node: int) -> None:
        """بررسی ساخت ۳تایی (Mill) پس از گذاشتن یا حرکت دادن مهره."""
        mill = self.forms_mill(dest_node, self.current_player)
        opp = self.opponent()
        if mill is not None and (
            self.get_capturable_board_nodes(opp) or self.can_capture_from_hand(opp)
        ):
            self.last_mill = mill
            self.awaiting_capture = True
            self.status_msg = f"MILL! Player {self.current_player}: Remove an opponent piece (board or hand)."
        else:
            self.last_mill = None
            self._switch_turn()

    def _finish_capture(self) -> None:
        """پایان مرحله حذف مهره، بررسی شرط برد (رسیدن حریف به ۲ سنگ) و تغییر نوبت."""
        self.awaiting_capture = False
        self.last_mill = None
        opp = self.opponent()

        # به محض اینکه کل مهره‌های حریف (روی صفحه + در دست) به ۲ یا کمتر برسد، حریف بازنده است
        if self.total_pieces(opp) <= 2:
            self._declare_winner(self.current_player, f"Opponent reduced to {self.total_pieces(opp)} pieces!")
            return

        self._switch_turn()

    def _declare_winner(self, winner: int, reason: str) -> None:
        """ثبت برنده نهایی و ذخیره نتیجه در جدول آمار و رنکینگ."""
        self.winner = winner
        self.win_reason = reason
        who = "AI (Blue)" if (self.mode == "AI" and winner == 2) else f"Player {winner}"
        self.status_msg = f"{who} Wins! ({reason})"
        if not self.result_recorded:
            self.result_recorded = True
            remaining = self.total_pieces(winner)
            won_flag = (winner == 1) if self.mode == "AI" else True
            record_game_result("dooz12", score=remaining * 10, won=won_flag, detail=f"{who} ({self.mode})")

    def _switch_turn(self) -> None:
        """تغییر نوبت و بررسی اینکه آیا بازیکن بعدی حرکتی برای انجام دادن دارد."""
        self.current_player = self.opponent()
        self.selected_node = None

        if not self.has_any_legal_move(self.current_player):
            self._declare_winner(self.opponent(), "Opponent has no legal moves!")
            return

        phase_txt = "Place a piece" if self.phase_of(self.current_player) == "PLACEMENT" else "Slide a piece 1 step"
        who = "AI (Blue)" if (self.mode == "AI" and self.current_player == 2) else f"Player {self.current_player}"
        self.status_msg = f"{who}: {phase_txt}."

    # -------------------------------------------------------------------------
    # بخش هوش مصنوعی (Heuristic AI برای بازیکن ۲)
    # -------------------------------------------------------------------------
    def perform_ai_step(self) -> None:
        """انجام یک تصمیم هوشمند توسط کامپیوتر (بازیکن ۲)."""
        if self.winner is not None or self.current_player != 2:
            return

        # ۱. اگر در حالت حذف مهره حریف (Capture) است
        if self.awaiting_capture:
            board_targets = self.get_capturable_board_nodes(1)
            if board_targets:
                # بهترین مهره برای حذف: مهره‌ای که بازیکن ۱ با آن نزدیک به ساخت دوز است
                best_target = max(board_targets, key=lambda n: self._threat_score(n, player=1))
                self.click_node(best_target)
            elif self.can_capture_from_hand(1):
                self.capture_from_opponent_hand()
            return

        # ۲. اگر در فاز ۱ (چینش) است
        if self.phase_of(2) == "PLACEMENT":
            empty = [i for i, v in enumerate(self.board) if v == 0]
            if not empty:
                return
            best_node = max(empty, key=self._evaluate_placement)
            self.click_node(best_node)
            return

        # ۳. اگر در فاز ۲ (حرکت یک اسلایس) است
        moves: list[tuple[int, int]] = []
        for src, v in enumerate(self.board):
            if v == 2:
                for dst in self.valid_moves_from(src):
                    moves.append((src, dst))
        if not moves:
            return

        best_src, best_dst = max(moves, key=lambda m: self._evaluate_slide(m[0], m[1]))
        self.selected_node = best_src
        self.click_node(best_dst)

    def _threat_score(self, node: int, player: int) -> float:
        """میزان خطرناک بودن مهره player در گره node (چند خط ۲تایی دارد و درجه گره چقدر است)."""
        score = len(ADJACENCY[node]) * 2.0 + random.uniform(0, 1.5)
        for mill in NODE_TO_MILLS[node]:
            vals = [self.board[i] for i in mill]
            if vals.count(player) == 2 and vals.count(0) == 1:
                score += 40.0
        return score

    def _evaluate_placement(self, node: int) -> float:
        """تابع امتیازدهی (Heuristic) برای انتخاب بهترین گره در فاز چینش."""
        score = len(ADJACENCY[node]) * 4.0 + random.uniform(0, 2.0)

        # شبیه‌سازی گذاشتن مهره AI (آیا دوز می‌سازد؟)
        self.board[node] = 2
        if self.forms_mill(node, 2) is not None:
            score += 120.0
        for mill in NODE_TO_MILLS[node]:
            vals = [self.board[i] for i in mill]
            if vals.count(2) == 2 and vals.count(0) == 1:
                score += 22.0
        self.board[node] = 0

        # شبیه‌سازی گذاشتن مهره حریف (آیا باید جلوی دوز حریف را بگیریم؟)
        self.board[node] = 1
        if self.forms_mill(node, 1) is not None:
            score += 95.0
        self.board[node] = 0

        return score

    def _evaluate_slide(self, src: int, dst: int) -> float:
        """تابع امتیازدهی برای انتخاب بهترین حرکت یک‌خانه‌ای در فاز ۲."""
        score = len(ADJACENCY[dst]) * 3.0 + random.uniform(0, 2.0)

        self.board[src] = 0
        self.board[dst] = 2
        if self.forms_mill(dst, 2) is not None:
            score += 120.0
        for mill in NODE_TO_MILLS[dst]:
            vals = [self.board[i] for i in mill]
            if vals.count(2) == 2 and vals.count(0) == 1:
                score += 20.0
        self.board[dst] = 0

        # آیا مقصد جلوی ساخت دوز حریف را می‌گیرد؟
        self.board[dst] = 1
        if self.forms_mill(dst, 1) is not None:
            score += 70.0
        self.board[dst] = 0
        self.board[src] = 2

        return score


# =============================================================================
# بخش ۳: رابط گرافیکی و حلقه بازی (Pygame App)
# =============================================================================
class TwelveMensMorrisApp:
    def __init__(self) -> None:
        pygame.init()
        set_game_icon("dooz12")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("07 - Twelve Men's Morris (Dooz 12)")
        self.clock = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("segoeui", 26, bold=True)
        self.font_big = pygame.font.SysFont("segoeui", 34, bold=True)
        self.font_hud = pygame.font.SysFont("segoeui", 18, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 15)
        self.font_tiny = pygame.font.SysFont("segoeui", 13)

        self.game = TwelveMensMorrisGame()
        self.ai_timer: float = 0.0

        # دکمه‌های رابط کاربری در پنل سمت راست
        panel_x = 635
        self.btn_2p = pygame.Rect(panel_x, 95, 110, 36)
        self.btn_ai = pygame.Rect(panel_x + 122, 95, 110, 36)
        self.btn_capture_hand = pygame.Rect(panel_x, 420, 232, 44)
        self.btn_restart = pygame.Rect(panel_x, 635, 232, 42)

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.game.reset()
                        self.ai_timer = 0.0
                    elif event.key == pygame.K_ESCAPE:
                        running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self._handle_click(event.pos)

            # اجرای حرکت AI با تأخیر کوتاه تا بازیکن بتواند روند بازی را ببیند
            if self.game.mode == "AI" and self.game.winner is None and self.game.current_player == 2:
                self.ai_timer += dt
                if self.ai_timer >= 0.45:
                    self.ai_timer = 0.0
                    self.game.perform_ai_step()
            else:
                self.ai_timer = 0.0

            self._draw()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_click(self, pos: tuple[int, int]) -> None:
        mx, my = pos

        if self.btn_2p.collidepoint(mx, my):
            self.game.set_mode("2P")
            return
        if self.btn_ai.collidepoint(mx, my):
            self.game.set_mode("AI")
            return
        if self.btn_restart.collidepoint(mx, my):
            self.game.reset()
            return

        # جلوگیری از کلیک انسان در نوبت AI
        if self.game.mode == "AI" and self.game.current_player == 2:
            return

        # دکمه انتقال مهره از دست حریف به مربع وسطی
        if (
            self.game.awaiting_capture
            and self.game.can_capture_from_hand(self.game.opponent())
            and self.btn_capture_hand.collidepoint(mx, my)
        ):
            self.game.capture_from_opponent_hand()
            return

        # تشخیص کلیک روی نزدیک‌ترین گره از ۲۴ نقطه تخته (فاصله اقلیدسی)
        for node in range(24):
            nx, ny = node_pixel_pos(node)
            if math.hypot(mx - nx, my - ny) <= CLICK_RADIUS:
                self.game.click_node(node)
                return

    def _draw(self) -> None:
        self.screen.fill(BG_COLOR)

        # عنوان و پیام وضعیت بالای صفحه
        title = self.font_title.render("TWELVE MEN'S MORRIS (DOOZ 12)", True, TEXT_COLOR)
        self.screen.blit(title, (36, 20))
        status_col = CAPTURE_COLOR if self.game.awaiting_capture else SELECT_COLOR
        status = self.font_hud.render(self.game.status_msg, True, status_col)
        self.screen.blit(status, (36, 58))

        self._draw_board()
        self._draw_side_panel()

        # بنر واضح اعلام پیروزی روی تخته هنگام رسیدن حریف به ۲ سنگ یا بن‌بست
        if self.game.winner is not None:
            overlay = pygame.Surface((566, 150), pygame.SRCALPHA)
            overlay.fill((12, 16, 26, 215))
            self.screen.blit(overlay, (42, 310))
            pygame.draw.rect(self.screen, SELECT_COLOR, (42, 310, 566, 150), width=3, border_radius=12)
            who = "AI (BLUE)" if (self.game.mode == "AI" and self.game.winner == 2) else f"PLAYER {self.game.winner}"
            w_txt = self.font_big.render(f"{who} WINS!", True, SELECT_COLOR)
            r_txt = self.font_hud.render(self.game.win_reason, True, TEXT_COLOR)
            h_txt = self.font_small.render("Press R or click Restart Game to play again", True, SUBTEXT_COLOR)
            self.screen.blit(w_txt, (325 - w_txt.get_width() // 2, 328))
            self.screen.blit(r_txt, (325 - r_txt.get_width() // 2, 378))
            self.screen.blit(h_txt, (325 - h_txt.get_width() // 2, 415))

    def _draw_board(self) -> None:
        # کادر پس‌زمینه تخته
        board_rect = pygame.Rect(42, 92, 566, 588)
        pygame.draw.rect(self.screen, BOARD_BG, board_rect, border_radius=16)

        # ۱. رسم همه یال‌های گراف (۳ مربع هم‌مرکز + وسط اضلاع + گوشه‌ها)
        drawn_edges: set[tuple[int, int]] = set()
        for u, neighbors in ADJACENCY.items():
            for v in neighbors:
                edge = (min(u, v), max(u, v))
                if edge not in drawn_edges:
                    drawn_edges.add(edge)
                    pygame.draw.line(self.screen, LINE_COLOR, node_pixel_pos(u), node_pixel_pos(v), 4)

        # ۲. رسم مربع مرکزی (بدون هیچ خط عبوری) به عنوان جایگاه مهره‌های خارج‌شده
        c_left, c_top = node_pixel_pos(16)
        c_right, c_bottom = node_pixel_pos(20)
        center_rect = pygame.Rect(c_left + 18, c_top + 18, (c_right - c_left) - 36, (c_bottom - c_top) - 36)
        pygame.draw.rect(self.screen, CENTER_BOX_COLOR, center_rect, border_radius=10)
        pygame.draw.rect(self.screen, (72, 86, 118), center_rect, width=2, border_radius=10)

        lbl = self.font_tiny.render("CAPTURED", True, SUBTEXT_COLOR)
        self.screen.blit(lbl, (center_rect.centerx - lbl.get_width() // 2, center_rect.top + 6))

        # نمایش مهره‌های منتقل‌شده به مربع وسطی در یک شبکه مرتب
        for idx, owner in enumerate(self.game.captured_center):
            col = idx % 5
            row = idx // 5
            px = center_rect.left + 20 + col * 22
            py = center_rect.top + 32 + row * 22
            if py < center_rect.bottom - 10:
                color = P1_COLOR if owner == 1 else P2_COLOR
                pygame.draw.circle(self.screen, color, (px, py), 8)
                pygame.draw.circle(self.screen, (255, 255, 255), (px, py), 8, 1)

        # ۳. برجسته کردن خط دوزِ ساخته‌شده
        if self.game.last_mill:
            a, _, c = self.game.last_mill
            pygame.draw.line(self.screen, SELECT_COLOR, node_pixel_pos(a), node_pixel_pos(c), 7)

        # ۴. محاسبه گره‌های مجاز برای هایلایت آموزشی
        valid_dests = (
            set(self.game.valid_moves_from(self.game.selected_node))
            if self.game.selected_node is not None
            else set()
        )
        capturable = (
            set(self.game.get_capturable_board_nodes(self.game.opponent()))
            if self.game.awaiting_capture
            else set()
        )

        # ۵. رسم ۲۴ گره و مهره‌ها
        for node in range(24):
            pos = node_pixel_pos(node)
            val = self.game.board[node]

            if val == 0:
                if node in valid_dests:
                    pygame.draw.circle(self.screen, VALID_MOVE_COLOR, pos, 11)
                else:
                    pygame.draw.circle(self.screen, NODE_EMPTY, pos, 8)
                    pygame.draw.circle(self.screen, LINE_COLOR, pos, 8, 2)
            else:
                color = P1_COLOR if val == 1 else P2_COLOR
                pygame.draw.circle(self.screen, color, pos, NODE_RADIUS)
                pygame.draw.circle(self.screen, (245, 248, 255), pos, NODE_RADIUS, 2)

                if node == self.game.selected_node:
                    pygame.draw.circle(self.screen, SELECT_COLOR, pos, NODE_RADIUS + 5, 3)
                elif node in capturable:
                    pygame.draw.circle(self.screen, CAPTURE_COLOR, pos, NODE_RADIUS + 5, 3)

    def _draw_side_panel(self) -> None:
        panel_rect = pygame.Rect(622, 92, 256, 588)
        pygame.draw.rect(self.screen, PANEL_COLOR, panel_rect, border_radius=16)

        # دکمه‌های 2P و AI
        pygame.draw.rect(self.screen, BTN_ACTIVE if self.game.mode == "2P" else BTN_IDLE, self.btn_2p, border_radius=8)
        pygame.draw.rect(self.screen, BTN_ACTIVE if self.game.mode == "AI" else BTN_IDLE, self.btn_ai, border_radius=8)
        t1 = self.font_small.render("2 Players", True, TEXT_COLOR)
        t2 = self.font_small.render("vs AI", True, TEXT_COLOR)
        self.screen.blit(t1, t1.get_rect(center=self.btn_2p.center))
        self.screen.blit(t2, t2.get_rect(center=self.btn_ai.center))

        # کارت وضعیت بازیکن ۱ (قرمز) و بازیکن ۲ (آبی)
        self._draw_player_card(635, 152, 1, "Player 1 (Red)", P1_COLOR)
        p2_name = "AI (Blue)" if self.game.mode == "AI" else "Player 2 (Blue)"
        self._draw_player_card(635, 282, 2, p2_name, P2_COLOR)

        # دکمه حذف مهره از دست حریف (فقط وقتی در حالت Capture و حریف مهره در دست دارد)
        if self.game.awaiting_capture and self.game.can_capture_from_hand(self.game.opponent()):
            pygame.draw.rect(self.screen, CAPTURE_COLOR, self.btn_capture_hand, border_radius=8)
            ct = self.font_small.render("Capture from Opponent Hand", True, (18, 20, 28))
            self.screen.blit(ct, ct.get_rect(center=self.btn_capture_hand.center))

        # راهنمای خلاصه قوانین
        rules = [
            "Rules Summary:",
            "- 12 pieces per player",
            "- Phase 1: Place anywhere",
            "- Phase 2: Slide 1 step",
            "- 3 in a row = Remove 1",
            "  enemy piece to center",
            "- 2 pieces left or stuck = Lose",
        ]
        for i, line in enumerate(rules):
            c = SELECT_COLOR if i == 0 else SUBTEXT_COLOR
            self.screen.blit(self.font_tiny.render(line, True, c), (638, 480 + i * 20))

        # دکمه شروع مجدد
        pygame.draw.rect(self.screen, BTN_IDLE, self.btn_restart, border_radius=8)
        rt = self.font_small.render("Restart Game (R)", True, TEXT_COLOR)
        self.screen.blit(rt, rt.get_rect(center=self.btn_restart.center))

    def _draw_player_card(
        self, x: int, y: int, player: int, name: str, color: tuple[int, int, int]
    ) -> None:
        rect = pygame.Rect(x, y, 232, 114)
        border = SELECT_COLOR if (self.game.current_player == player and self.game.winner is None) else (60, 72, 100)
        pygame.draw.rect(self.screen, BOARD_BG, rect, border_radius=10)
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=10)

        pygame.draw.circle(self.screen, color, (x + 20, y + 24), 9)
        self.screen.blit(self.font_hud.render(name, True, TEXT_COLOR), (x + 38, y + 12))

        phase = self.game.phase_of(player)
        info1 = f"In Hand: {self.game.in_hand[player]}   |   On Board: {self.game.pieces_on_board(player)}"
        info2 = f"Phase: {phase}"
        self.screen.blit(self.font_tiny.render(info1, True, SUBTEXT_COLOR), (x + 14, y + 52))
        self.screen.blit(self.font_tiny.render(info2, True, VALID_MOVE_COLOR if phase == "SLIDING" else SELECT_COLOR), (x + 14, y + 78))


if __name__ == "__main__":
    TwelveMensMorrisApp().run()
