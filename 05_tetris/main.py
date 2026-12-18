"""
بازی ۵: تتریس (Tetris)
======================
مفاهیم آموزشی این پروژه:
1. مدل‌سازی صفحه ۱۰×۲۰ با ماتریس ۲بعدی و ذخیره رنگ هر خانه
2. نمایش ۷ قطعه کلاسیک (Tetromino) با ماتریس‌های کوچک و چرخش ۹۰ درجه ماتریس
3. الگوریتم 7-Bag Randomizer برای توزیع منصفانه قطعات (استاندارد تتریس مدرن)
4. پیاده‌سازی Wall-Kick (اصلاح موقعیت هنگام چرخش کنار دیوار)، قطعه شبح (Ghost Piece) و Hard Drop
"""

from __future__ import annotations

import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.game_utils import get_best_score, record_game_result, set_game_icon  # noqa: E402

# =============================================================================
# بخش ۱: ثوابت و تعریف ۷ قطعه تتریس
# =============================================================================
COLS = 10
ROWS = 20
CELL_SIZE = 30
BOARD_W = COLS * CELL_SIZE
BOARD_H = ROWS * CELL_SIZE
SIDE_PANEL_W = 210
MARGIN = 24
WINDOW_WIDTH = BOARD_W + SIDE_PANEL_W + MARGIN * 3
WINDOW_HEIGHT = BOARD_H + MARGIN * 2
FPS = 60

BG_COLOR = (18, 22, 32)
BOARD_BG = (24, 30, 44)
GRID_COLOR = (36, 44, 62)
PANEL_BG = (28, 34, 48)
TEXT_COLOR = (236, 240, 248)
SUBTEXT_COLOR = (155, 168, 194)
ACCENT_COLOR = (250, 212, 90)

# شکل و رنگ هر ۷ قطعه کلاسیک تتریس
SHAPES: dict[str, tuple[list[list[int]], tuple[int, int, int]]] = {
    "I": ([[1, 1, 1, 1]], (56, 208, 238)),
    "O": ([[1, 1], [1, 1]], (250, 212, 82)),
    "T": ([[0, 1, 0], [1, 1, 1]], (174, 108, 242)),
    "S": ([[0, 1, 1], [1, 1, 0]], (72, 216, 132)),
    "Z": ([[1, 1, 0], [0, 1, 1]], (242, 88, 104)),
    "J": ([[1, 0, 0], [1, 1, 1]], (78, 136, 244)),
    "L": ([[0, 0, 1], [1, 1, 1]], (248, 152, 74)),
}

# امتیاز حذف ۱، ۲، ۳ و ۴ ردیف هم‌زمان (ضرب در سطح فعلی)
LINE_SCORES = {1: 100, 2: 300, 3: 500, 4: 800}


# =============================================================================
# بخش ۲: کلاس قطعه و منطق بازی تتریس
# =============================================================================
@dataclass
class Piece:
    """نماینده یک قطعه در حال سقوط روی صفحه."""

    name: str
    matrix: list[list[int]]
    color: tuple[int, int, int]
    x: int
    y: int

    def rotated_cw(self) -> list[list[int]]:
        """
        چرخش ۹۰ درجه ساعت‌گرد یک ماتریس ۲بعدی:
        ابتدا سطرها را برعکس می‌کنیم (matrix[::-1]) و سپس ترانهاده (zip) می‌گیریم.
        """
        return [list(row) for row in zip(*self.matrix[::-1])]


class TetrisGame:
    """مدیریت کامل ماتریس صفحه، برخوردها، چرخش، حذف ردیف و امتیاز."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        # هر خانه یا None (خالی) است یا تاپل رنگ RGB بلوک قفل‌شده
        self.board: list[list[Optional[tuple[int, int, int]]]] = [
            [None for _ in range(COLS)] for _ in range(ROWS)
        ]
        self.bag: list[str] = []
        self.score: int = 0
        self.best_score: int = get_best_score("tetris", 0)
        self.lines: int = 0
        self.level: int = 1
        self.game_over: bool = False
        self.paused: bool = False
        self.result_recorded: bool = False

        self.next_piece: Piece = self._draw_from_bag()
        self.current: Piece = self._spawn_next()

    def _draw_from_bag(self) -> Piece:
        """
        روش 7-Bag: هر ۷ قطعه را داخل کیسه می‌ریزیم، بُر می‌زنیم و یکی‌یکی بیرون می‌کشیم.
        این کار تضمین می‌کند هیچ‌وقت مثلا ۲۰ نوبت بدون قطعه I نمانید!
        """
        if not self.bag:
            self.bag = list(SHAPES.keys())
            random.shuffle(self.bag)
        name = self.bag.pop()
        base_matrix, color = SHAPES[name]
        matrix = [row[:] for row in base_matrix]
        start_x = (COLS - len(matrix[0])) // 2
        return Piece(name=name, matrix=matrix, color=color, x=start_x, y=0)

    def _spawn_next(self) -> Piece:
        piece = self.next_piece
        self.next_piece = self._draw_from_bag()
        if not self.is_valid_position(piece.matrix, piece.x, piece.y):
            self.game_over = True
            if not self.result_recorded:
                self.result_recorded = True
                self.best_score = max(self.best_score, self.score)
                record_game_result("tetris", score=self.score, won=None, detail=f"Lvl {self.level}, {self.lines}L")
        return piece

    @property
    def drop_interval(self) -> float:
        """زمان سقوط خودکار یک خانه به پایین (با بالا رفتن سطح سریع‌تر می‌شود)."""
        return max(0.08, 0.72 - (self.level - 1) * 0.065)

    def is_valid_position(self, matrix: list[list[int]], px: int, py: int) -> bool:
        """بررسی می‌کند آیا قرار گرفتن ماتریس در (px, py) از دیوارها خارج نشده و با بلوک‌ها برخورد ندارد."""
        for r, row in enumerate(matrix):
            for c, val in enumerate(row):
                if not val:
                    continue
                nx, ny = px + c, py + r
                if nx < 0 or nx >= COLS or ny >= ROWS:
                    return False
                if ny >= 0 and self.board[ny][nx] is not None:
                    return False
        return True

    def move(self, dx: int, dy: int) -> bool:
        """جابه‌جایی قطعه فعلی در صورت مجاز بودن."""
        if self.game_over or self.paused:
            return False
        if self.is_valid_position(self.current.matrix, self.current.x + dx, self.current.y + dy):
            self.current.x += dx
            self.current.y += dy
            return True
        return False

    def rotate(self) -> None:
        """
        چرخش ۹۰ درجه قطعه همراه با Wall-Kick ساده:
        اگر کنار دیوار بود و در جای فعلی نمی‌چرخید، کمی به چپ یا راست هل می‌دهیم.
        """
        if self.game_over or self.paused or self.current.name == "O":
            return
        new_matrix = self.current.rotated_cw()
        for kick_x in (0, -1, 1, -2, 2):
            if self.is_valid_position(new_matrix, self.current.x + kick_x, self.current.y):
                self.current.matrix = new_matrix
                self.current.x += kick_x
                return

    def get_ghost_y(self) -> int:
        """محاسبه پایین‌ترین ردیف مجاز برای نمایش سایه محل فرود (Ghost Piece)."""
        gy = self.current.y
        while self.is_valid_position(self.current.matrix, self.current.x, gy + 1):
            gy += 1
        return gy

    def hard_drop(self) -> None:
        """سقوط آنی قطعه به پایین‌ترین نقطه مجاز و قفل کردن آن."""
        if self.game_over or self.paused:
            return
        target_y = self.get_ghost_y()
        self.score += (target_y - self.current.y) * 2
        self.current.y = target_y
        self.lock_piece()

    def step_gravity(self) -> None:
        """اعمال جاذبه: یک خانه پایین می‌آید و اگر نتوانست، قفل می‌شود."""
        if not self.move(0, 1):
            self.lock_piece()

    def lock_piece(self) -> None:
        """ثبت دائمی بلوک‌های قطعه فعلی داخل ماتریس صفحه و بررسی حذف ردیف‌های کامل."""
        for r, row in enumerate(self.current.matrix):
            for c, val in enumerate(row):
                if val:
                    ny = self.current.y + r
                    nx = self.current.x + c
                    if 0 <= ny < ROWS and 0 <= nx < COLS:
                        self.board[ny][nx] = self.current.color

        self._clear_full_lines()
        self.current = self._spawn_next()

    def _clear_full_lines(self) -> None:
        """حذف ردیف‌هایی که تمام ۱۰ خانه آن‌ها پر شده است و اضافه کردن ردیف خالی در بالا."""
        remaining = [row for row in self.board if any(cell is None for cell in row)]
        cleared = ROWS - len(remaining)
        if cleared > 0:
            new_rows = [[None for _ in range(COLS)] for _ in range(cleared)]
            self.board = new_rows + remaining
            self.lines += cleared
            self.score += LINE_SCORES.get(cleared, 800) * self.level
            self.level = 1 + self.lines // 10


# =============================================================================
# بخش ۳: رابط گرافیکی و حلقه بازی
# =============================================================================
class TetrisApp:
    def __init__(self) -> None:
        pygame.init()
        set_game_icon("tetris")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("05 - Tetris (Python Educational Game)")
        self.clock = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("segoeui", 24, bold=True)
        self.font_hud = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 15)
        self.font_big = pygame.font.SysFont("segoeui", 36, bold=True)

        self.game = TetrisGame()
        self.gravity_timer: float = 0.0

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_key(event.key)

            if not self.game.game_over and not self.game.paused:
                self.gravity_timer += dt
                if self.gravity_timer >= self.game.drop_interval:
                    self.gravity_timer = 0.0
                    self.game.step_gravity()

            self._draw()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        elif key == pygame.K_r:
            self.game.reset()
            self.gravity_timer = 0.0
        elif key == pygame.K_p and not self.game.game_over:
            self.game.paused = not self.game.paused
        elif key in (pygame.K_LEFT, pygame.K_a):
            self.game.move(-1, 0)
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.game.move(1, 0)
        elif key in (pygame.K_DOWN, pygame.K_s):
            if self.game.move(0, 1):
                self.game.score += 1
                self.gravity_timer = 0.0
        elif key in (pygame.K_UP, pygame.K_w):
            self.game.rotate()
        elif key == pygame.K_SPACE:
            self.game.hard_drop()
            self.gravity_timer = 0.0

    def _draw_block(
        self, x: int, y: int, color: tuple[int, int, int], outline_only: bool = False
    ) -> None:
        rect = pygame.Rect(x + 1, y + 1, CELL_SIZE - 2, CELL_SIZE - 2)
        if outline_only:
            pygame.draw.rect(self.screen, color, rect, width=2, border_radius=4)
        else:
            pygame.draw.rect(self.screen, color, rect, border_radius=4)
            highlight = tuple(min(255, c + 40) for c in color)
            pygame.draw.rect(self.screen, highlight, rect, width=1, border_radius=4)

    def _draw(self) -> None:
        self.screen.fill(BG_COLOR)

        bx, by = MARGIN, MARGIN
        pygame.draw.rect(self.screen, BOARD_BG, (bx, by, BOARD_W, BOARD_H), border_radius=6)

        # خطوط شبکه صفحه
        for c in range(COLS + 1):
            pygame.draw.line(self.screen, GRID_COLOR, (bx + c * CELL_SIZE, by), (bx + c * CELL_SIZE, by + BOARD_H))
        for r in range(ROWS + 1):
            pygame.draw.line(self.screen, GRID_COLOR, (bx, by + r * CELL_SIZE), (bx + BOARD_W, by + r * CELL_SIZE))

        # ۱. رسم بلوک‌های قفل‌شده روی تخته
        for r in range(ROWS):
            for c in range(COLS):
                color = self.game.board[r][c]
                if color is not None:
                    self._draw_block(bx + c * CELL_SIZE, by + r * CELL_SIZE, color)

        # ۲. رسم قطعه شبح (محل فرود) و قطعه فعلی
        if not self.game.game_over:
            ghost_y = self.game.get_ghost_y()
            for r, row in enumerate(self.game.current.matrix):
                for c, val in enumerate(row):
                    if val:
                        gx = bx + (self.game.current.x + c) * CELL_SIZE
                        gy = by + (ghost_y + r) * CELL_SIZE
                        self._draw_block(gx, gy, (120, 132, 160), outline_only=True)

            for r, row in enumerate(self.game.current.matrix):
                for c, val in enumerate(row):
                    if val:
                        px = bx + (self.game.current.x + c) * CELL_SIZE
                        py = by + (self.game.current.y + r) * CELL_SIZE
                        self._draw_block(px, py, self.game.current.color)

        # ۳. پنل سمت راست (اطلاعات و قطعه بعدی)
        px = bx + BOARD_W + MARGIN
        panel_rect = pygame.Rect(px, by, SIDE_PANEL_W, BOARD_H)
        pygame.draw.rect(self.screen, PANEL_BG, panel_rect, border_radius=10)

        self.screen.blit(self.font_title.render("TETRIS", True, ACCENT_COLOR), (px + 20, by + 18))
        self.screen.blit(self.font_hud.render(f"Score: {self.game.score}", True, TEXT_COLOR), (px + 20, by + 60))
        self.screen.blit(self.font_small.render(f"Best: {max(self.game.best_score, self.game.score)}", True, ACCENT_COLOR), (px + 20, by + 88))
        self.screen.blit(self.font_hud.render(f"Level: {self.game.level}", True, TEXT_COLOR), (px + 20, by + 114))
        self.screen.blit(self.font_hud.render(f"Lines: {self.game.lines}", True, TEXT_COLOR), (px + 20, by + 144))

        # پیش‌نمایش قطعه بعدی
        self.screen.blit(self.font_hud.render("Next Piece:", True, SUBTEXT_COLOR), (px + 20, by + 188))
        preview_box = pygame.Rect(px + 20, by + 220, SIDE_PANEL_W - 40, 110)
        pygame.draw.rect(self.screen, BOARD_BG, preview_box, border_radius=8)

        nxt = self.game.next_piece
        pw = len(nxt.matrix[0]) * 24
        ph = len(nxt.matrix) * 24
        start_x = preview_box.centerx - pw // 2
        start_y = preview_box.centery - ph // 2
        for r, row in enumerate(nxt.matrix):
            for c, val in enumerate(row):
                if val:
                    rect = pygame.Rect(start_x + c * 24 + 1, start_y + r * 24 + 1, 22, 22)
                    pygame.draw.rect(self.screen, nxt.color, rect, border_radius=4)

        # راهنمای کلیدها
        controls = [
            "Controls:",
            "A/D or Arrows: Move",
            "W / Up: Rotate",
            "S / Down: Soft Drop",
            "Space: Hard Drop",
            "P: Pause | R: Reset",
        ]
        for i, line in enumerate(controls):
            col = ACCENT_COLOR if i == 0 else SUBTEXT_COLOR
            self.screen.blit(self.font_small.render(line, True, col), (px + 18, by + 370 + i * 26))

        if self.game.paused:
            self._draw_overlay("PAUSED", "Press P to resume")
        elif self.game.game_over:
            self._draw_overlay("GAME OVER", f"Score: {self.game.score}  |  Press R to restart")

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 180))
        self.screen.blit(overlay, (0, 0))
        t = self.font_big.render(title, True, ACCENT_COLOR)
        s = self.font_hud.render(subtitle, True, TEXT_COLOR)
        self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, WINDOW_HEIGHT // 2 - 40))
        self.screen.blit(s, (WINDOW_WIDTH // 2 - s.get_width() // 2, WINDOW_HEIGHT // 2 + 12))


if __name__ == "__main__":
    TetrisApp().run()
