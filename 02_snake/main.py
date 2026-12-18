"""
بازی ۲: اسنیک پیشرفته (Snake)
=============================
مفاهیم آموزشی این پروژه:
1. حرکت مبتنی بر شبکه (Grid) با تایمر مستقل از FPS و صف دوطرفه (collections.deque)
2. میوه‌های متنوع با شکل و رنگ‌های مختلف (سیب، پرتقال، انگور، لیمو، توت)
3. آیتم‌های ویژه زمان‌دار:
   - میوه طلایی ۲ برابر (2x Score Multiplier به مدت ۱۲ ثانیه)
   - الماس ۳ برابر (3x امتیاز آنی)
   - آیتم بدمزه/انگل‌مانند (کوتاه‌تر کردن مار + معکوس و سخت شدن کنترل به مدت ۶ ثانیه)
4. آیکون اختصاصی پنجره و ذخیره رکوردها در stats.json
"""

from __future__ import annotations

import math
import random
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.game_utils import get_best_score, record_game_result, set_game_icon  # noqa: E402

# =============================================================================
# بخش ۱: ثوابت بازی
# =============================================================================
GRID_COLS = 24
GRID_ROWS = 20
CELL_SIZE = 28
HUD_HEIGHT = 68
WINDOW_WIDTH = GRID_COLS * CELL_SIZE
WINDOW_HEIGHT = GRID_ROWS * CELL_SIZE + HUD_HEIGHT
FPS = 60

UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)

BG_COLOR = (18, 22, 30)
HUD_COLOR = (26, 32, 44)
GRID_LINE = (28, 35, 48)
SNAKE_HEAD = (72, 224, 138)
SNAKE_BODY = (46, 178, 108)
SNAKE_BODY_DARK = (36, 148, 88)
SNAKE_DIZZY_HEAD = (196, 110, 246)
SNAKE_DIZZY_BODY = (146, 82, 198)
TEXT_COLOR = (236, 240, 248)
ACCENT_COLOR = (250, 212, 90)
DIAMOND_COLOR = (68, 228, 250)
PARASITE_COLOR = (176, 86, 224)

FRUIT_TYPES = ["apple", "orange", "grape", "lemon", "berry"]


@dataclass
class SpecialItem:
    """آیتم‌های ویژه موقت روی صفحه: double_fruit (2x)، diamond (3x) یا parasite (انگل)."""

    kind: str  # "double_fruit" | "diamond" | "parasite"
    pos: tuple[int, int]
    ttl: float  # زمان باقی‌مانده تا ناپدید شدن (ثانیه)


# =============================================================================
# بخش ۲: کلاس منطق بازی اسنیک
# =============================================================================
class SnakeGame:
    """مدیریت وضعیت مار، میوه‌ها، آیتم‌های ویژه ۲x/۳x، انگل و قوانین برخورد."""

    def __init__(self) -> None:
        self.high_score: int = get_best_score("snake", 0)
        self.reset()

    def reset(self) -> None:
        cx, cy = GRID_COLS // 2, GRID_ROWS // 2
        self.snake: deque[tuple[int, int]] = deque([(cx, cy), (cx - 1, cy), (cx - 2, cy)])
        self.snake_set: set[tuple[int, int]] = set(self.snake)

        self.direction: tuple[int, int] = RIGHT
        self.input_queue: deque[tuple[int, int]] = deque(maxlen=2)

        self.score: int = 0
        self.fruits_eaten: int = 0
        self.game_over: bool = False
        self.paused: bool = False
        self.result_recorded: bool = False

        # تایمرهای وضعیت‌های ویژه
        self.double_timer: float = 0.0   # امتیاز ۲ برابر
        self.dizzy_timer: float = 0.0    # گیجی و معکوس شدن کنترل پس از خوردن انگل
        self.toast_msg: str = ""
        self.toast_timer: float = 0.0
        self.toast_color: tuple[int, int, int] = ACCENT_COLOR

        self.special_items: list[SpecialItem] = []
        self.special_spawn_cooldown: float = 4.5

        self.food_type: str = random.choice(FRUIT_TYPES)
        self.food: tuple[int, int] = self._spawn_empty_cell()

    @property
    def move_interval(self) -> float:
        return max(0.058, 0.145 - self.fruits_eaten * 0.0025)

    def update_timers(self, dt: float) -> None:
        """به‌روزرسانی تایمر آیتم‌های ویژه، افکت ۲ برابر و گیجی انگل."""
        if self.game_over or self.paused:
            return

        self.double_timer = max(0.0, self.double_timer - dt)
        self.dizzy_timer = max(0.0, self.dizzy_timer - dt)
        self.toast_timer = max(0.0, self.toast_timer - dt)

        # کاهش زمان ماندگاری آیتم‌های ویژه روی صفحه
        for item in self.special_items[:]:
            item.ttl -= dt
            if item.ttl <= 0:
                self.special_items.remove(item)

        # تولید دوره‌ای آیتم ویژه (الماس ۳x، میوه طلایی ۲x، یا انگل بدمزه)
        self.special_spawn_cooldown -= dt
        if self.special_spawn_cooldown <= 0 and len(self.special_items) < 2:
            self.special_spawn_cooldown = random.uniform(5.5, 8.5)
            kind = random.choices(
                ["double_fruit", "diamond", "parasite"],
                weights=[35, 35, 30],
                k=1,
            )[0]
            pos = self._spawn_empty_cell(avoid_head_dist=4 if kind == "parasite" else 0)
            if pos[0] >= 0:
                ttl = 9.0 if kind != "parasite" else 11.0
                self.special_items.append(SpecialItem(kind=kind, pos=pos, ttl=ttl))

    def queue_direction(self, raw_dir: tuple[int, int]) -> None:
        """افزودن جهت جدید به صف (در حالت گیجی انگل، جهت‌ها معکوس می‌شوند!)."""
        if self.game_over or self.paused:
            return
        new_dir = (-raw_dir[0], -raw_dir[1]) if self.dizzy_timer > 0 else raw_dir
        last_dir = self.input_queue[-1] if self.input_queue else self.direction
        if (new_dir[0] + last_dir[0], new_dir[1] + last_dir[1]) != (0, 0) and new_dir != last_dir:
            self.input_queue.append(new_dir)

    def step(self) -> None:
        """انجام یک گام حرکت مار و بررسی خوردن میوه، الماس یا انگل."""
        if self.game_over or self.paused:
            return

        if self.input_queue:
            self.direction = self.input_queue.popleft()

        head_x, head_y = self.snake[0]
        dx, dy = self.direction
        new_head = (head_x + dx, head_y + dy)

        if not (0 <= new_head[0] < GRID_COLS and 0 <= new_head[1] < GRID_ROWS):
            self._trigger_game_over()
            return

        ate_fruit = new_head == self.food
        hit_special: Optional[SpecialItem] = next(
            (it for it in self.special_items if it.pos == new_head), None
        )
        should_grow = ate_fruit or (hit_special is not None and hit_special.kind in ("double_fruit", "diamond"))

        tail = self.snake[-1]
        if not should_grow:
            self.snake.pop()
            self.snake_set.remove(tail)

        if new_head in self.snake_set:
            self._trigger_game_over()
            return

        self.snake.appendleft(new_head)
        self.snake_set.add(new_head)

        mult = 2 if self.double_timer > 0 else 1

        if ate_fruit:
            pts = 10 * mult
            self.score += pts
            self.fruits_eaten += 1
            self.high_score = max(self.high_score, self.score)
            self.food_type = random.choice(FRUIT_TYPES)
            self.food = self._spawn_empty_cell()

        if hit_special is not None:
            self.special_items.remove(hit_special)
            self._apply_special(hit_special.kind, mult)

    def _apply_special(self, kind: str, mult: int) -> None:
        if kind == "double_fruit":
            self.double_timer = 12.0
            self.score += 20
            self.toast_msg = "2x DOUBLE SCORE (12s)!"
            self.toast_color = ACCENT_COLOR
            self.toast_timer = 2.4
        elif kind == "diamond":
            pts = 30 * mult  # جایزه ۳ برابری الماس
            self.score += pts
            self.toast_msg = f"3x DIAMOND BONUS (+{pts})!"
            self.toast_color = DIAMOND_COLOR
            self.toast_timer = 2.4
        elif kind == "parasite":
            # انگل بدمزه: کوتاه‌تر شدن مار (۲ تکه) + سخت و معکوس شدن کنترل به مدت ۶ ثانیه
            for _ in range(2):
                if len(self.snake) > 2:
                    removed = self.snake.pop()
                    self.snake_set.remove(removed)
            self.dizzy_timer = 6.0
            self.score = max(0, self.score - 5)
            self.toast_msg = "PARASITE! SHRUNK & INVERTED CONTROLS!"
            self.toast_color = PARASITE_COLOR
            self.toast_timer = 2.8

        self.high_score = max(self.high_score, self.score)

    def _trigger_game_over(self) -> None:
        self.game_over = True
        if not self.result_recorded:
            self.result_recorded = True
            self.high_score = max(self.high_score, self.score)
            record_game_result("snake", score=self.score, won=None, detail=f"Len {len(self.snake)}")

    def _spawn_empty_cell(self, avoid_head_dist: int = 0) -> tuple[int, int]:
        occupied = set(self.snake_set)
        if hasattr(self, "food") and self.food[0] >= 0:
            occupied.add(self.food)
        for it in self.special_items:
            occupied.add(it.pos)

        hx, hy = self.snake[0]
        empty = [
            (x, y)
            for x in range(GRID_COLS)
            for y in range(GRID_ROWS)
            if (x, y) not in occupied and (abs(x - hx) + abs(y - hy) >= avoid_head_dist)
        ]
        if not empty:
            return (-1, -1)
        return random.choice(empty)


# =============================================================================
# بخش ۳: رابط گرافیکی و رسم میوه‌ها، الماس و انگل
# =============================================================================
class SnakeApp:
    def __init__(self) -> None:
        pygame.init()
        set_game_icon("snake")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("02 - Snake (Fruits, 2x/3x Bonus & Parasite)")
        self.clock = pygame.time.Clock()

        self.font_hud = pygame.font.SysFont("segoeui", 19, bold=True)
        self.font_big = pygame.font.SysFont("segoeui", 38, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 14)

        self.game = SnakeGame()
        self.move_timer: float = 0.0
        self.elapsed_time: float = 0.0

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            self.elapsed_time += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_key(event.key)

            self.game.update_timers(dt)
            if not self.game.game_over and not self.game.paused:
                self.move_timer += dt
                if self.move_timer >= self.game.move_interval:
                    self.move_timer -= self.game.move_interval
                    self.game.step()

            self._draw()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_key(self, key: int) -> None:
        key_map = {
            pygame.K_UP: UP,
            pygame.K_w: UP,
            pygame.K_DOWN: DOWN,
            pygame.K_s: DOWN,
            pygame.K_LEFT: LEFT,
            pygame.K_a: LEFT,
            pygame.K_RIGHT: RIGHT,
            pygame.K_d: RIGHT,
        }
        if key in key_map:
            self.game.queue_direction(key_map[key])
        elif key in (pygame.K_p, pygame.K_SPACE) and not self.game.game_over:
            self.game.paused = not self.game.paused
        elif key == pygame.K_r:
            self.game.reset()
            self.move_timer = 0.0
        elif key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def _draw(self) -> None:
        self.screen.fill(BG_COLOR)

        # نوار HUD بالای صفحه
        pygame.draw.rect(self.screen, HUD_COLOR, (0, 0, WINDOW_WIDTH, HUD_HEIGHT))
        score_txt = self.font_hud.render(f"Score: {self.game.score}", True, TEXT_COLOR)
        hi_txt = self.font_hud.render(f"Best: {self.game.high_score}", True, ACCENT_COLOR)
        self.screen.blit(score_txt, (16, 10))
        self.screen.blit(hi_txt, (165, 10))

        # نمایش وضعیت‌های فعال (2x / Dizzy) یا راهنما
        tags: list[str] = []
        if self.game.double_timer > 0:
            tags.append(f"2x SCORE: {self.game.double_timer:.1f}s")
        if self.game.dizzy_timer > 0:
            tags.append(f"DIZZY (INVERTED): {self.game.dizzy_timer:.1f}s")

        info = "  |  ".join(tags) if tags else "Fruits: +10  |  Gold: 2x  |  Diamond: 3x  |  Purple Bug: Avoid!"
        info_col = PARASITE_COLOR if self.game.dizzy_timer > 0 else (ACCENT_COLOR if tags else (150, 164, 190))
        self.screen.blit(self.font_small.render(info, True, info_col), (16, 40))

        # خطوط شبکه
        for x in range(0, WINDOW_WIDTH, CELL_SIZE):
            pygame.draw.line(self.screen, GRID_LINE, (x, HUD_HEIGHT), (x, WINDOW_HEIGHT), 1)
        for y in range(HUD_HEIGHT, WINDOW_HEIGHT, CELL_SIZE):
            pygame.draw.line(self.screen, GRID_LINE, (0, y), (WINDOW_WIDTH, y), 1)

        # رسم میوه اصلی
        if self.game.food[0] >= 0:
            self._draw_fruit(self.game.food, self.game.food_type)

        # رسم آیتم‌های ویژه (2x، الماس 3x، انگل)
        for item in self.game.special_items:
            self._draw_special(item)

        # رسم بدنه و سر مار
        dizzy = self.game.dizzy_timer > 0
        for i, (sx, sy) in enumerate(self.game.snake):
            rect = pygame.Rect(sx * CELL_SIZE + 2, HUD_HEIGHT + sy * CELL_SIZE + 2, CELL_SIZE - 4, CELL_SIZE - 4)
            if i == 0:
                pygame.draw.rect(self.screen, SNAKE_DIZZY_HEAD if dizzy else SNAKE_HEAD, rect, border_radius=8)
                self._draw_eyes(rect)
            else:
                if dizzy:
                    col = SNAKE_DIZZY_BODY if i % 2 == 0 else (112, 60, 160)
                else:
                    col = SNAKE_BODY if i % 2 == 0 else SNAKE_BODY_DARK
                pygame.draw.rect(self.screen, col, rect, border_radius=6)

        if self.game.toast_timer > 0:
            t = self.font_hud.render(self.game.toast_msg, True, self.game.toast_color)
            self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, HUD_HEIGHT + 8))

        if self.game.paused:
            self._draw_overlay("PAUSED", "Press P or Space to resume")
        elif self.game.game_over:
            self._draw_overlay("GAME OVER", f"Final Score: {self.game.score}  |  Press R to restart")

    def _draw_fruit(self, pos: tuple[int, int], kind: str) -> None:
        """رسم گرافیکی ۵ نوع میوه مختلف با رنگ و شکل اختصاصی."""
        cx = pos[0] * CELL_SIZE + CELL_SIZE // 2
        cy = HUD_HEIGHT + pos[1] * CELL_SIZE + CELL_SIZE // 2
        r = int(CELL_SIZE * 0.36 + 1.2 * math.sin(self.elapsed_time * 5))

        if kind == "apple":
            pygame.draw.circle(self.screen, (240, 74, 88), (cx, cy + 1), r)
            pygame.draw.line(self.screen, (140, 95, 50), (cx, cy - r), (cx + 2, cy - r - 4), 2)
            pygame.draw.ellipse(self.screen, (72, 210, 110), (cx + 1, cy - r - 4, 7, 4))
        elif kind == "orange":
            pygame.draw.circle(self.screen, (250, 152, 48), (cx, cy + 1), r)
            pygame.draw.circle(self.screen, (255, 198, 110), (cx - 3, cy - 2), 2)
            pygame.draw.ellipse(self.screen, (70, 200, 100), (cx - 1, cy - r - 3, 7, 4))
        elif kind == "grape":
            # خوشه انگور بنفش با ۵ دانه گرد
            for ox, oy in ((-4, -2), (4, -2), (0, 2), (-3, 5), (3, 5)):
                pygame.draw.circle(self.screen, (166, 92, 240), (cx + ox, cy + oy), 4)
            pygame.draw.line(self.screen, (90, 200, 110), (cx, cy - 7), (cx + 3, cy - 10), 2)
        elif kind == "lemon":
            pygame.draw.ellipse(self.screen, (250, 224, 68), (cx - r - 1, cy - r + 2, (r + 1) * 2, (r - 1) * 2))
            pygame.draw.ellipse(self.screen, (80, 200, 100), (cx + 2, cy - r, 6, 3))
        else:  # berry
            pygame.draw.polygon(self.screen, (246, 86, 146), [(cx - r, cy - 3), (cx + r, cy - 3), (cx, cy + r + 2)])
            pygame.draw.circle(self.screen, (246, 86, 146), (cx - 3, cy - 3), 5)
            pygame.draw.circle(self.screen, (246, 86, 146), (cx + 3, cy - 3), 5)
            pygame.draw.line(self.screen, (72, 210, 110), (cx - 4, cy - 7), (cx + 4, cy - 7), 3)

    def _draw_special(self, item: SpecialItem) -> None:
        cx = item.pos[0] * CELL_SIZE + CELL_SIZE // 2
        cy = HUD_HEIGHT + item.pos[1] * CELL_SIZE + CELL_SIZE // 2
        pulse = 2.0 * math.sin(self.elapsed_time * 8)

        if item.kind == "double_fruit":
            # میوه طلایی ۲ برابر (درخشان)
            r = int(10 + pulse * 0.6)
            pygame.draw.circle(self.screen, (255, 212, 64), (cx, cy), r)
            pygame.draw.circle(self.screen, (255, 248, 190), (cx, cy), r, 2)
            txt = self.font_small.render("2x", True, (24, 20, 12))
            self.screen.blit(txt, txt.get_rect(center=(cx, cy)))
        elif item.kind == "diamond":
            # الماس درخشان ۳ برابر (شکل لوزی)
            r = int(11 + pulse * 0.7)
            pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pygame.draw.polygon(self.screen, DIAMOND_COLOR, pts)
            pygame.draw.polygon(self.screen, (235, 255, 255), pts, 2)
        elif item.kind == "parasite":
            # آیتم بدمزه / انگل‌مانند با بدنه موج‌دار و شاخک
            r = int(8 + pulse * 0.5)
            pygame.draw.circle(self.screen, PARASITE_COLOR, (cx, cy), r)
            pygame.draw.circle(self.screen, (148, 232, 68), (cx - 3, cy - 2), 2)
            pygame.draw.circle(self.screen, (148, 232, 68), (cx + 3, cy - 2), 2)
            for deg in range(0, 360, 60):
                rad = math.radians(deg + self.elapsed_time * 90)
                ex = cx + int(math.cos(rad) * (r + 4))
                ey = cy + int(math.sin(rad) * (r + 4))
                pygame.draw.line(self.screen, (130, 218, 70), (cx, cy), (ex, ey), 2)

    def _draw_eyes(self, head_rect: pygame.Rect) -> None:
        dx, dy = self.game.direction
        cx, cy = head_rect.center
        if dx != 0:
            e1, e2 = (cx + dx * 5, cy - 5), (cx + dx * 5, cy + 5)
        else:
            e1, e2 = (cx - 5, cy + dy * 5), (cx + 5, cy + dy * 5)
        pygame.draw.circle(self.screen, (15, 20, 28), e1, 3)
        pygame.draw.circle(self.screen, (15, 20, 28), e2, 3)

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 170))
        self.screen.blit(overlay, (0, 0))
        t_surf = self.font_big.render(title, True, ACCENT_COLOR)
        s_surf = self.font_hud.render(subtitle, True, TEXT_COLOR)
        self.screen.blit(t_surf, (WINDOW_WIDTH // 2 - t_surf.get_width() // 2, WINDOW_HEIGHT // 2 - 42))
        self.screen.blit(s_surf, (WINDOW_WIDTH // 2 - s_surf.get_width() // 2, WINDOW_HEIGHT // 2 + 10))


if __name__ == "__main__":
    SnakeApp().run()
