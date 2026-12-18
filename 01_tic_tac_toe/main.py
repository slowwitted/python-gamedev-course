"""
بازی ۱: دوز ۳×۳ (Tic-Tac-Toe)
=============================
مفاهیم آموزشی این پروژه:
1. نمایش صفحه بازی با ماتریس ۲بعدی (3x3)
2. تبدیل مختصات کلیک ماوس به سطر و ستون جدول
3. جداسازی منطق بازی (Model) از رسم گرافیکی (View)
4. پیاده‌سازی هوش مصنوعی با الگوریتم بازگشتی Minimax (سطح سخت) و تصادفی هوشمند (سطح آسان)
"""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Optional

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.game_utils import record_game_result, set_game_icon  # noqa: E402

# =============================================================================
# بخش ۱: ثوابت و تنظیمات ظاهری (Constants)
# =============================================================================
WINDOW_WIDTH = 540
WINDOW_HEIGHT = 680
BOARD_SIZE = 450
CELL_SIZE = BOARD_SIZE // 3
BOARD_OFFSET_X = (WINDOW_WIDTH - BOARD_SIZE) // 2
BOARD_OFFSET_Y = 120
FPS = 60

# پالت رنگی مدرن (تم تیره برای خوانایی بهتر)
BG_COLOR = (22, 27, 38)
PANEL_COLOR = (34, 41, 56)
GRID_COLOR = (74, 88, 118)
HOVER_COLOR = (45, 55, 75)
TEXT_COLOR = (236, 240, 248)
SUBTEXT_COLOR = (158, 170, 194)
X_COLOR = (244, 96, 114)       # قرمز-مرجانی برای X
O_COLOR = (66, 200, 232)       # آبی-فیروزه‌ای برای O
WIN_LINE_COLOR = (250, 212, 90)
BTN_ACTIVE = (76, 132, 238)
BTN_IDLE = (48, 58, 80)


# =============================================================================
# بخش ۲: کلاس منطق بازی (Game Logic + AI)
# نکته مهم: این کلاس هیچ وابستگی‌ای به Pygame ندارد! یعنی حتی در ترمینال هم کار می‌کند.
# =============================================================================
class TicTacToeGame:
    """مدیریت کامل وضعیت صفحه، نوبت‌ها، تشخیص برنده و هوش مصنوعی."""

    # تمام ۸ حالت ممکن برای برنده شدن: ۳ سطر، ۳ ستون و ۲ قطر
    WIN_LINES: list[list[tuple[int, int]]] = [
        [(0, 0), (0, 1), (0, 2)],
        [(1, 0), (1, 1), (1, 2)],
        [(2, 0), (2, 1), (2, 2)],
        [(0, 0), (1, 0), (2, 0)],
        [(0, 1), (1, 1), (2, 1)],
        [(0, 2), (1, 2), (2, 2)],
        [(0, 0), (1, 1), (2, 2)],
        [(0, 2), (1, 1), (2, 0)],
    ]

    def __init__(self) -> None:
        # حالت بازی: "2P" (دو نفره)، "AI_EASY" (آسان)، "AI_HARD" (سخت/Minimax)
        self.mode: str = "AI_HARD"
        self.scores: dict[str, int] = {"X": 0, "O": 0, "Draw": 0}
        self.reset_board()

    def reset_board(self) -> None:
        """پاک کردن صفحه برای شروع دست جدید (بدون صفر کردن امتیازها)."""
        # ماتریس ۳ در ۳ که ابتدا همه خانه‌های آن خالی ("") هستند
        self.board: list[list[str]] = [["" for _ in range(3)] for _ in range(3)]
        self.current_player: str = "X"
        self.winner: Optional[str] = None          # "X"، "O"، "Draw" یا None
        self.winning_line: Optional[list[tuple[int, int]]] = None

    def set_mode(self, mode: str) -> None:
        """تغییر حالت بازی و ریست کردن صفحه."""
        if mode != self.mode:
            self.mode = mode
            self.scores = {"X": 0, "O": 0, "Draw": 0}
            self.reset_board()

    def make_move(self, row: int, col: int) -> bool:
        """
        تلاش برای قرار دادن مهره بازیکن فعلی در خانه (row, col).
        اگر حرکت معتبر بود True و در غیر این صورت False برمی‌گرداند.
        """
        if self.winner is not None:
            return False
        if not (0 <= row < 3 and 0 <= col < 3):
            return False
        if self.board[row][col] != "":
            return False

        # ثبت مهره در ماتریس
        self.board[row][col] = self.current_player

        # بررسی برد یا مساوی
        self._update_game_status()

        # اگر بازی تمام نشده، نوبت را عوض کن
        if self.winner is None:
            self.current_player = "O" if self.current_player == "X" else "X"
        return True

    def _update_game_status(self) -> None:
        """بررسی می‌کند آیا کسی برنده شده یا بازی مساوی شده است."""
        winner, line = self._check_winner(self.board)
        if winner is not None:
            self.winner = winner
            self.winning_line = line
            self.scores[winner] += 1
            won_flag = (winner == "X") if self.mode != "2P" else True
            record_game_result("tic_tac_toe", score=100 if won_flag else 0, won=won_flag, detail=f"{winner} ({self.mode})")
            return

        # اگر هیچ خانه خالی نمانده باشد، بازی مساوی است
        if not self._get_empty_cells(self.board):
            self.winner = "Draw"
            self.scores["Draw"] += 1
            record_game_result("tic_tac_toe", score=50, won=None, detail=f"Draw ({self.mode})")

    @classmethod
    def _check_winner(
        cls, board: list[list[str]]
    ) -> tuple[Optional[str], Optional[list[tuple[int, int]]]]:
        """بررسی هر ۸ خط برنده روی ماتریس داده‌شده."""
        for line in cls.WIN_LINES:
            (r1, c1), (r2, c2), (r3, c3) = line
            first = board[r1][c1]
            if first != "" and first == board[r2][c2] == board[r3][c3]:
                return first, line
        return None, None

    @staticmethod
    def _get_empty_cells(board: list[list[str]]) -> list[tuple[int, int]]:
        """لیست تمام مختصات (سطر، ستون) خانه‌های خالی را برمی‌گرداند."""
        return [(r, c) for r in range(3) for c in range(3) if board[r][c] == ""]

    # -------------------------------------------------------------------------
    # بخش هوش مصنوعی (AI)
    # -------------------------------------------------------------------------
    def get_ai_move(self) -> Optional[tuple[int, int]]:
        """انتخاب حرکت کامپیوتر (مهره O) بر اساس سطح سختی."""
        empty = self._get_empty_cells(self.board)
        if not empty:
            return None

        if self.mode == "AI_EASY":
            # در حالت آسان، ۶۵٪ مواقع تصادفی و ۳۵٪ مواقع بهترین حرکت را می‌زند
            if random.random() < 0.65:
                return random.choice(empty)

        # در حالت سخت، با الگوریتم Minimax بهترین حرکت ممکن را محاسبه می‌کنیم
        best_score = -999
        best_moves: list[tuple[int, int]] = []

        for r, c in empty:
            self.board[r][c] = "O"
            score = self._minimax(self.board, depth=0, is_maximizing=False)
            self.board[r][c] = ""  # بازگرداندن صفحه به حالت قبل (Backtracking)

            if score > best_score:
                best_score = score
                best_moves = [(r, c)]
            elif score == best_score:
                best_moves.append((r, c))

        # اگر چند حرکت هم‌ارزش بودند، یکی را تصادفی انتخاب کن تا بازی تکراری نشود
        return random.choice(best_moves)

    def _minimax(self, board: list[list[str]], depth: int, is_maximizing: bool) -> int:
        """
        الگوریتم Minimax:
        - اگر O (کامپیوتر) ببرد: امتیاز مثبت (10 - depth) تا برد سریع‌تر را ترجیح دهد.
        - اگر X (انسان) ببرد: امتیاز منفی (depth - 10) تا باخت را به تأخیر بیندازد.
        - اگر مساوی شود: امتیاز 0.
        """
        winner, _ = self._check_winner(board)
        if winner == "O":
            return 10 - depth
        if winner == "X":
            return depth - 10

        empty = self._get_empty_cells(board)
        if not empty:
            return 0

        if is_maximizing:
            best = -999
            for r, c in empty:
                board[r][c] = "O"
                best = max(best, self._minimax(board, depth + 1, False))
                board[r][c] = ""
            return best
        else:
            best = 999
            for r, c in empty:
                board[r][c] = "X"
                best = min(best, self._minimax(board, depth + 1, True))
                board[r][c] = ""
            return best


# =============================================================================
# بخش ۳: کلاس رابط گرافیکی و حلقه بازی (Pygame App)
# =============================================================================
class TicTacToeApp:
    """نمایش گرافیکی بازی، پردازش کلیک ماوس و اجرای Game Loop."""

    def __init__(self) -> None:
        pygame.init()
        set_game_icon("tic_tac_toe")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("01 - Tic-Tac-Toe (Python Educational Game)")
        self.clock = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("segoeui", 28, bold=True)
        self.font_ui = pygame.font.SysFont("segoeui", 18, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 15)

        self.game = TicTacToeGame()
        self.ai_timer: float = 0.0  # تأخیر کوتاه برای طبیعی‌تر شدن حرکت AI

        # تعریف دکمه‌های انتخاب حالت بازی در بالای صفحه
        self.mode_buttons: dict[str, pygame.Rect] = {
            "2P": pygame.Rect(45, 62, 135, 36),
            "AI_EASY": pygame.Rect(202, 62, 135, 36),
            "AI_HARD": pygame.Rect(360, 62, 135, 36),
        }
        self.restart_button = pygame.Rect(WINDOW_WIDTH // 2 - 90, 625, 180, 38)

    def run(self) -> None:
        """حلقه اصلی بازی (Game Loop)."""
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0

            # ۱. پردازش ورودی‌ها
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.game.reset_board()
                    elif event.key == pygame.K_ESCAPE:
                        running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self._handle_click(event.pos)

            # ۲. به‌روزرسانی (اجرای حرکت AI در نوبت O)
            self._update_ai(dt)

            # ۳. رسم فریم
            self._draw()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_click(self, pos: tuple[int, int]) -> None:
        """تشخیص کلیک روی دکمه‌ها یا روی خانه‌های صفحه ۳×۳."""
        mx, my = pos

        # بررسی کلیک روی دکمه‌های تغییر حالت
        for mode_key, rect in self.mode_buttons.items():
            if rect.collidepoint(mx, my):
                self.game.set_mode(mode_key)
                self.ai_timer = 0.0
                return

        # بررسی کلیک روی دکمه Restart
        if self.restart_button.collidepoint(mx, my):
            self.game.reset_board()
            self.ai_timer = 0.0
            return

        # اگر نوبت AI است، اجازه کلیک انسان را نده
        if self.game.mode != "2P" and self.game.current_player == "O":
            return

        # تبدیل مختصات پیکسل به سطر و ستون (0..2)
        if (
            BOARD_OFFSET_X <= mx < BOARD_OFFSET_X + BOARD_SIZE
            and BOARD_OFFSET_Y <= my < BOARD_OFFSET_Y + BOARD_SIZE
        ):
            col = (mx - BOARD_OFFSET_X) // CELL_SIZE
            row = (my - BOARD_OFFSET_Y) // CELL_SIZE
            if self.game.make_move(row, col):
                # پس از حرکت انسان، کمی تأخیر می‌دهیم تا حرکت AI طبیعی‌تر باشد
                self.ai_timer = 0.35

    def _update_ai(self, dt: float) -> None:
        """اگر نوبت کامپیوتر بود، پس از تأخیر کوتاه حرکت را انجام می‌دهد."""
        if (
            self.game.mode != "2P"
            and self.game.winner is None
            and self.game.current_player == "O"
        ):
            self.ai_timer -= dt
            if self.ai_timer <= 0:
                move = self.game.get_ai_move()
                if move is not None:
                    self.game.make_move(*move)

    def _draw(self) -> None:
        """رسم کامل صفحه، دکمه‌ها، مهره‌ها و وضعیت بازی."""
        self.screen.fill(BG_COLOR)

        # عنوان و امتیازها
        title = self.font_title.render("TIC-TAC-TOE", True, TEXT_COLOR)
        self.screen.blit(title, (WINDOW_WIDTH // 2 - title.get_width() // 2, 16))

        # رسم دکمه‌های انتخاب حالت
        labels = {"2P": "2 Players", "AI_EASY": "vs AI (Easy)", "AI_HARD": "vs AI (Minimax)"}
        for key, rect in self.mode_buttons.items():
            color = BTN_ACTIVE if self.game.mode == key else BTN_IDLE
            pygame.draw.rect(self.screen, color, rect, border_radius=8)
            txt = self.font_small.render(labels[key], True, TEXT_COLOR)
            self.screen.blit(txt, txt.get_rect(center=rect.center))

        # پس‌زمینه تخته بازی
        board_rect = pygame.Rect(BOARD_OFFSET_X, BOARD_OFFSET_Y, BOARD_SIZE, BOARD_SIZE)
        pygame.draw.rect(self.screen, PANEL_COLOR, board_rect, border_radius=14)

        # هایلایت خانه زیر نشانگر ماوس (Hover Effect)
        mx, my = pygame.mouse.get_pos()
        if board_rect.collidepoint(mx, my) and self.game.winner is None:
            hc = (mx - BOARD_OFFSET_X) // CELL_SIZE
            hr = (my - BOARD_OFFSET_Y) // CELL_SIZE
            if self.game.board[hr][hc] == "":
                hover_rect = pygame.Rect(
                    BOARD_OFFSET_X + hc * CELL_SIZE + 6,
                    BOARD_OFFSET_Y + hr * CELL_SIZE + 6,
                    CELL_SIZE - 12,
                    CELL_SIZE - 12,
                )
                pygame.draw.rect(self.screen, HOVER_COLOR, hover_rect, border_radius=10)

        # خطوط شبکه ۳×۳
        for i in range(1, 3):
            # خطوط عمودی
            x = BOARD_OFFSET_X + i * CELL_SIZE
            pygame.draw.line(
                self.screen, GRID_COLOR, (x, BOARD_OFFSET_Y + 12), (x, BOARD_OFFSET_Y + BOARD_SIZE - 12), 5
            )
            # خطوط افقی
            y = BOARD_OFFSET_Y + i * CELL_SIZE
            pygame.draw.line(
                self.screen, GRID_COLOR, (BOARD_OFFSET_X + 12, y), (BOARD_OFFSET_X + BOARD_SIZE - 12, y), 5
            )

        # رسم مهره‌های X و O
        for r in range(3):
            for c in range(3):
                symbol = self.game.board[r][c]
                if symbol:
                    self._draw_symbol(r, c, symbol)

        # رسم خط طلایی روی ۳ خانه برنده
        if self.game.winning_line:
            (r1, c1), _, (r3, c3) = self.game.winning_line
            start = (
                BOARD_OFFSET_X + c1 * CELL_SIZE + CELL_SIZE // 2,
                BOARD_OFFSET_Y + r1 * CELL_SIZE + CELL_SIZE // 2,
            )
            end = (
                BOARD_OFFSET_X + c3 * CELL_SIZE + CELL_SIZE // 2,
                BOARD_OFFSET_Y + r3 * CELL_SIZE + CELL_SIZE // 2,
            )
            pygame.draw.line(self.screen, WIN_LINE_COLOR, start, end, 10)

        # نمایش وضعیت فعلی (نوبت یا نتیجه) و جدول امتیازات
        if self.game.winner == "Draw":
            status_text = "It's a Draw!"
            status_color = WIN_LINE_COLOR
        elif self.game.winner in ("X", "O"):
            status_text = f"Player {self.game.winner} Wins!"
            status_color = X_COLOR if self.game.winner == "X" else O_COLOR
        else:
            turn_label = "AI thinking..." if (self.game.mode != "2P" and self.game.current_player == "O") else f"Turn: Player {self.game.current_player}"
            status_text = turn_label
            status_color = X_COLOR if self.game.current_player == "X" else O_COLOR

        status_surf = self.font_ui.render(status_text, True, status_color)
        self.screen.blit(status_surf, (WINDOW_WIDTH // 2 - status_surf.get_width() // 2, 580))

        score_str = f"X: {self.game.scores['X']}   |   Draws: {self.game.scores['Draw']}   |   O: {self.game.scores['O']}"
        score_surf = self.font_small.render(score_str, True, SUBTEXT_COLOR)
        self.screen.blit(score_surf, (WINDOW_WIDTH // 2 - score_surf.get_width() // 2, 603))

        # دکمه شروع مجدد
        pygame.draw.rect(self.screen, BTN_IDLE, self.restart_button, border_radius=8)
        r_txt = self.font_small.render("New Round (R)", True, TEXT_COLOR)
        self.screen.blit(r_txt, r_txt.get_rect(center=self.restart_button.center))

    def _draw_symbol(self, row: int, col: int, symbol: str) -> None:
        """رسم گرافیکی X یا O در مرکز خانه مشخص‌شده."""
        cx = BOARD_OFFSET_X + col * CELL_SIZE + CELL_SIZE // 2
        cy = BOARD_OFFSET_Y + row * CELL_SIZE + CELL_SIZE // 2
        pad = CELL_SIZE // 3

        if symbol == "X":
            pygame.draw.line(self.screen, X_COLOR, (cx - pad, cy - pad), (cx + pad, cy + pad), 12)
            pygame.draw.line(self.screen, X_COLOR, (cx + pad, cy - pad), (cx - pad, cy + pad), 12)
        else:
            pygame.draw.circle(self.screen, O_COLOR, (cx, cy), pad, 11)


if __name__ == "__main__":
    TicTacToeApp().run()
