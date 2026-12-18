"""
بازی ۶: پک‌من (Pac-Man)
=======================
مفاهیم آموزشی این پروژه:
1. طراحی نقشه با Tilemap متنی (ASCII Map) و تبدیل آن به دیوار، نقطه، قرص قدرت و تونل
2. حرکت روان بین خانه‌های شبکه با صف تغییر جهت (Buffered Turn) برای کنترل نرم در پیچ‌ها
3. پیاده‌سازی ماشین حالت متناهی (FSM) برای ۴ روح: حالت‌های CHASE، SCATTER و FRIGHTENED
4. محاسبه مسیر هوشمند ارواح در تقاطع‌ها با هدف‌گیری متفاوت هر روح
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.game_utils import get_best_score, record_game_result, set_game_icon  # noqa: E402

# =============================================================================
# بخش ۱: نقشه بازی (Tilemap) و ثوابت
# نمادها: '#' دیوار | '.' نقطه | 'o' قرص قدرت | 'P' پک‌من | 'G' خانه ارواح | ' ' خالی
# =============================================================================
RAW_MAP = [
    "###################",
    "#........#........#",
    "#o##.###.#.###.##o#",
    "#.................#",
    "#.##.#.#####.#.##.#",
    "#....#...#...#....#",
    "####.### # ###.####",
    "   #.#   G   #.#   ",
    "####.# ## ## #.####",
    "    .  #GGG#  .    ",
    "####.# ##### #.####",
    "   #.#       #.#   ",
    "####.# ##### #.####",
    "#........#........#",
    "#.##.###.#.###.##.#",
    "#o.#.....P.....#.o#",
    "##.#.#.#####.#.#.##",
    "#....#...#...#....#",
    "#.######.#.######.#",
    "#.................#",
    "###################",
]

TILE_SIZE = 30
ROWS = len(RAW_MAP)
COLS = len(RAW_MAP[0])
HUD_HEIGHT = 54
WINDOW_WIDTH = COLS * TILE_SIZE
WINDOW_HEIGHT = ROWS * TILE_SIZE + HUD_HEIGHT
FPS = 60

# بردار جهت‌ها
NONE_DIR = (0, 0)
UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)
ALL_DIRS = [UP, LEFT, DOWN, RIGHT]

# رنگ‌ها
BG_COLOR = (10, 12, 22)
HUD_COLOR = (22, 26, 40)
WALL_COLOR = (36, 78, 198)
WALL_BORDER = (82, 134, 250)
PELLET_COLOR = (248, 224, 178)
POWER_COLOR = (255, 240, 130)
PACMAN_COLOR = (255, 214, 48)
FRIGHT_COLOR = (56, 98, 240)
TEXT_COLOR = (236, 240, 248)
ACCENT_COLOR = (250, 212, 90)


def tile_center(col: int, row: int) -> tuple[float, float]:
    """مختصات پیکسلی مرکز یک کاشی شبکه."""
    return (
        col * TILE_SIZE + TILE_SIZE / 2.0,
        HUD_HEIGHT + row * TILE_SIZE + TILE_SIZE / 2.0,
    )


def pixel_to_tile(x: float, y: float) -> tuple[int, int]:
    """تبدیل مختصات پیکسلی به (ستون، سطر) شبکه."""
    return int(x // TILE_SIZE), int((y - HUD_HEIGHT) // TILE_SIZE)


# =============================================================================
# بخش ۲: کلاس ارواح (Ghost) با ماشین حالت متناهی (FSM)
# =============================================================================
@dataclass
class Ghost:
    """نماینده هر روح با رنگ، نقطه گوشه Scatter و موقعیت شروع اختصاصی."""

    name: str
    color: tuple[int, int, int]
    spawn_tile: tuple[int, int]
    scatter_target: tuple[int, int]
    x: float = 0.0
    y: float = 0.0
    direction: tuple[int, int] = LEFT
    last_decision_tile: tuple[int, int] = (-1, -1)

    def reset(self) -> None:
        self.x, self.y = tile_center(*self.spawn_tile)
        self.direction = random.choice([LEFT, RIGHT, UP])
        self.last_decision_tile = (-1, -1)


# =============================================================================
# بخش ۳: کلاس اصلی بازی پک‌من
# =============================================================================
class PacManApp:
    def __init__(self) -> None:
        pygame.init()
        set_game_icon("pacman")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("06 - Pac-Man (Tilemap & Ghost FSM)")
        self.clock = pygame.time.Clock()

        self.font_hud = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_big = pygame.font.SysFont("segoeui", 36, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 15)

        self.reset_game()

    def reset_game(self) -> None:
        """خواندن نقشه متنی و آماده‌سازی کامل مرحله جدید."""
        self.walls: set[tuple[int, int]] = set()
        self.pellets: set[tuple[int, int]] = set()
        self.power_pellets: set[tuple[int, int]] = set()
        ghost_spawns: list[tuple[int, int]] = []
        self.pac_spawn: tuple[int, int] = (9, 15)

        for r, line in enumerate(RAW_MAP):
            for c, ch in enumerate(line):
                if ch == "#":
                    self.walls.add((c, r))
                elif ch == ".":
                    self.pellets.add((c, r))
                elif ch == "o":
                    self.power_pellets.add((c, r))
                elif ch == "P":
                    self.pac_spawn = (c, r)
                elif ch == "G":
                    ghost_spawns.append((c, r))

        # ساخت ۴ روح کلاسیک با اهداف گوشه‌ای متفاوت در حالت Scatter
        ghost_specs = [
            ("Blinky", (242, 72, 86), (COLS - 2, 1)),
            ("Pinky", (248, 146, 212), (1, 1)),
            ("Inky", (66, 220, 240), (COLS - 2, ROWS - 2)),
            ("Clyde", (250, 168, 66), (1, ROWS - 2)),
        ]
        self.ghosts: list[Ghost] = []
        for i, (name, color, corner) in enumerate(ghost_specs):
            spawn = ghost_spawns[i % len(ghost_spawns)]
            g = Ghost(name=name, color=color, spawn_tile=spawn, scatter_target=corner)
            g.reset()
            self.ghosts.append(g)

        self.score: int = 0
        self.best_score: int = get_best_score("pacman", 0)
        self.lives: int = 3
        self.state: str = "PLAYING"  # PLAYING, PAUSED, GAME_OVER, VICTORY
        self.result_recorded: bool = False
        self.mode_timer: float = 0.0
        self.fright_timer: float = 0.0
        self.ghost_eat_combo: int = 0
        self.anim_time: float = 0.0

        self._reset_positions()

    def _reset_positions(self) -> None:
        """برگرداندن پک‌من و ارواح به نقطه شروع پس از برخورد."""
        self.pac_x, self.pac_y = tile_center(*self.pac_spawn)
        self.pac_dir: tuple[int, int] = LEFT
        self.next_dir: tuple[int, int] = LEFT
        self.fright_timer = 0.0
        for g in self.ghosts:
            g.reset()

    def _is_walkable(self, col: int, row: int) -> bool:
        """بررسی آیا کاشی (col, row) دیوار نیست (با پشتیبانی از تونل چپ و راست)."""
        col = col % COLS
        if row < 0 or row >= ROWS:
            return False
        return (col, row) not in self.walls

    def run(self) -> None:
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.04)
            self.anim_time += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_key(event.key)

            if self.state == "PLAYING":
                self._update(dt)

            self._draw()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        elif key == pygame.K_r:
            self.reset_game()
        elif key == pygame.K_p and self.state in ("PLAYING", "PAUSED"):
            self.state = "PAUSED" if self.state == "PLAYING" else "PLAYING"
        elif key in (pygame.K_UP, pygame.K_w):
            self.next_dir = UP
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.next_dir = DOWN
        elif key in (pygame.K_LEFT, pygame.K_a):
            self.next_dir = LEFT
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.next_dir = RIGHT

    def _update(self, dt: float) -> None:
        self.mode_timer += dt
        if self.fright_timer > 0:
            self.fright_timer = max(0.0, self.fright_timer - dt)

        self._update_pacman(dt)
        self._update_ghosts(dt)
        self._check_collisions()

        if not self.pellets and not self.power_pellets:
            self.state = "VICTORY"
            if not self.result_recorded:
                self.result_recorded = True
                self.best_score = max(self.best_score, self.score)
                record_game_result("pacman", score=self.score, won=True, detail="Cleared")

    def _update_pacman(self, dt: float) -> None:
        """
        حرکت روان پک‌من با صف جهت (Buffered Turn):
        وقتی پک‌من نزدیک مرکز یک کاشی است، بررسی می‌کنیم آیا جهت خواسته‌شده (next_dir)
        باز است؛ اگر باز بود دقیقاً روی مرکز تراز شده و می‌پیچد!
        """
        speed = 135.0
        col, row = pixel_to_tile(self.pac_x, self.pac_y)
        cx, cy = tile_center(col, row)

        # اجازه چرخش ۱۸۰ درجه فوری در هر لحظه
        if (self.next_dir[0] + self.pac_dir[0], self.next_dir[1] + self.pac_dir[1]) == (0, 0):
            self.pac_dir = self.next_dir

        # بررسی پیچیدن در نزدیکی مرکز کاشی
        if abs(self.pac_x - cx) < 5.0 and abs(self.pac_y - cy) < 5.0:
            if self._is_walkable(col + self.next_dir[0], row + self.next_dir[1]):
                if self.next_dir != self.pac_dir:
                    self.pac_x, self.pac_y = cx, cy
                    self.pac_dir = self.next_dir
            # اگر جلوی جهت فعلی دیوار بود، دقیقاً در مرکز بایست
            if not self._is_walkable(col + self.pac_dir[0], row + self.pac_dir[1]):
                self.pac_x, self.pac_y = cx, cy
                return

        self.pac_x += self.pac_dir[0] * speed * dt
        self.pac_y += self.pac_dir[1] * speed * dt

        # عبور از تونل افقی چپ و راست
        if self.pac_x < 0:
            self.pac_x += WINDOW_WIDTH
        elif self.pac_x >= WINDOW_WIDTH:
            self.pac_x -= WINDOW_WIDTH

        # خوردن نقطه‌ها و قرص‌های قدرت
        tile = pixel_to_tile(self.pac_x, self.pac_y)
        if tile in self.pellets:
            self.pellets.remove(tile)
            self.score += 10
        elif tile in self.power_pellets:
            self.power_pellets.remove(tile)
            self.score += 50
            self.fright_timer = 7.5
            self.ghost_eat_combo = 0
            # هنگام ترسیدن، ارواح فوراً برمی‌گردند
            for g in self.ghosts:
                g.direction = (-g.direction[0], -g.direction[1])
                g.last_decision_tile = (-1, -1)

    def _current_ghost_mode(self) -> str:
        """ماشین حالت جهانی ارواح: یا FRIGHTENED، یا تناوب SCATTER (۷ ثانیه) و CHASE (۱۸ ثانیه)."""
        if self.fright_timer > 0:
            return "FRIGHTENED"
        cycle = self.mode_timer % 25.0
        return "SCATTER" if cycle < 7.0 else "CHASE"

    def _update_ghosts(self, dt: float) -> None:
        mode = self._current_ghost_mode()
        pac_tile = pixel_to_tile(self.pac_x, self.pac_y)

        for g in self.ghosts:
            speed = 78.0 if mode == "FRIGHTENED" else 112.0
            col, row = pixel_to_tile(g.x, g.y)
            cx, cy = tile_center(col, row)

            # در مرکز هر کاشی فقط یک‌بار تصمیم مسیر می‌گیریم
            if (col, row) != g.last_decision_tile and abs(g.x - cx) < 4.5 and abs(g.y - cy) < 4.5:
                g.x, g.y = cx, cy
                g.last_decision_tile = (col, row)
                g.direction = self._choose_ghost_dir(g, col, row, mode, pac_tile)

            g.x += g.direction[0] * speed * dt
            g.y += g.direction[1] * speed * dt

            if g.x < 0:
                g.x += WINDOW_WIDTH
            elif g.x >= WINDOW_WIDTH:
                g.x -= WINDOW_WIDTH

    def _choose_ghost_dir(
        self, g: Ghost, col: int, row: int, mode: str, pac_tile: tuple[int, int]
    ) -> tuple[int, int]:
        """انتخاب بهترین جهت مجاز برای روح در تقاطع فعلی."""
        reverse = (-g.direction[0], -g.direction[1])
        valid = [d for d in ALL_DIRS if self._is_walkable(col + d[0], row + d[1])]
        # ارواح جز در بن‌بست، ۱۸۰ درجه برنمی‌گردند
        non_reverse = [d for d in valid if d != reverse]
        choices = non_reverse if non_reverse else valid
        if not choices:
            return NONE_DIR

        if mode == "FRIGHTENED":
            return random.choice(choices)

        if mode == "SCATTER":
            target = g.scatter_target
        else:
            # شخصیت متفاوت ارواح در حالت CHASE:
            # Blinky مستقیماً پک‌من را تعقیب می‌کند، Pinky چهار خانه جلوی پک‌من را هدف می‌گیرد
            if g.name == "Pinky":
                target = (pac_tile[0] + self.pac_dir[0] * 4, pac_tile[1] + self.pac_dir[1] * 4)
            elif g.name == "Clyde":
                # اگر خیلی نزدیک بود، عقب‌نشینی به گوشه خودش
                dist = math.hypot(col - pac_tile[0], row - pac_tile[1])
                target = g.scatter_target if dist < 6 else pac_tile
            else:
                target = pac_tile

        # انتخاب جهتی که کمترین فاصله اقلیدسی تا target را ایجاد می‌کند
        return min(
            choices,
            key=lambda d: (col + d[0] - target[0]) ** 2 + (row + d[1] - target[1]) ** 2,
        )

    def _check_collisions(self) -> None:
        """بررسی برخورد پک‌من با هر یک از ۴ روح."""
        for g in self.ghosts:
            if math.hypot(self.pac_x - g.x, self.pac_y - g.y) < TILE_SIZE * 0.62:
                if self.fright_timer > 0:
                    # خوردن روح ترسیده!
                    self.ghost_eat_combo += 1
                    self.score += 200 * (2 ** (self.ghost_eat_combo - 1))
                    g.reset()
                else:
                    self.lives -= 1
                    if self.lives <= 0:
                        self.state = "GAME_OVER"
                        if not self.result_recorded:
                            self.result_recorded = True
                            self.best_score = max(self.best_score, self.score)
                            record_game_result("pacman", score=self.score, won=False, detail="Game Over")
                    else:
                        self._reset_positions()
                    return

    def _draw(self) -> None:
        self.screen.fill(BG_COLOR)

        # نوار HUD بالای صفحه
        pygame.draw.rect(self.screen, HUD_COLOR, (0, 0, WINDOW_WIDTH, HUD_HEIGHT))
        mode = self._current_ghost_mode()
        hud_l = self.font_hud.render(
            f"Score: {self.score}  Best: {max(self.best_score, self.score)}  Lives: {self.lives}",
            True,
            TEXT_COLOR,
        )
        hud_r = self.font_small.render(f"Ghost AI: {mode}  |  P: Pause  |  R: Reset", True, ACCENT_COLOR)
        self.screen.blit(hud_l, (14, 15))
        self.screen.blit(hud_r, (WINDOW_WIDTH - hud_r.get_width() - 14, 18))

        # ۱. رسم دیوارها
        for c, r in self.walls:
            rect = pygame.Rect(c * TILE_SIZE + 2, HUD_HEIGHT + r * TILE_SIZE + 2, TILE_SIZE - 4, TILE_SIZE - 4)
            pygame.draw.rect(self.screen, WALL_COLOR, rect, border_radius=5)
            pygame.draw.rect(self.screen, WALL_BORDER, rect, width=1, border_radius=5)

        # ۲. رسم نقطه‌ها و قرص‌های قدرت
        for c, r in self.pellets:
            cx, cy = tile_center(c, r)
            pygame.draw.circle(self.screen, PELLET_COLOR, (int(cx), int(cy)), 3)

        pulse = 1.5 * math.sin(self.anim_time * 7)
        for c, r in self.power_pellets:
            cx, cy = tile_center(c, r)
            pygame.draw.circle(self.screen, POWER_COLOR, (int(cx), int(cy)), int(7 + pulse))

        # ۳. رسم پک‌من با انیمیشن باز و بسته شدن دهان
        self._draw_pacman()

        # ۴. رسم ارواح
        for g in self.ghosts:
            self._draw_ghost(g)

        if self.state == "PAUSED":
            self._draw_overlay("PAUSED", "Press P to resume")
        elif self.state == "GAME_OVER":
            self._draw_overlay("GAME OVER", f"Final Score: {self.score}  |  Press R to restart")
        elif self.state == "VICTORY":
            self._draw_overlay("LEVEL CLEARED!", f"Score: {self.score}  |  Press R to play again")

    def _draw_pacman(self) -> None:
        radius = TILE_SIZE // 2 - 2
        px, py = int(self.pac_x), int(self.pac_y)
        pygame.draw.circle(self.screen, PACMAN_COLOR, (px, py), radius)

        # زاویه جهت نگاه پک‌من برای برش مثلثی دهان
        angle_map = {RIGHT: 0, DOWN: 90, LEFT: 180, UP: 270}
        facing = math.radians(angle_map.get(self.pac_dir, 0))
        mouth_open = abs(math.sin(self.anim_time * 12)) * math.radians(38)

        p1 = (px, py)
        p2 = (px + int(math.cos(facing - mouth_open) * (radius + 2)), py + int(math.sin(facing - mouth_open) * (radius + 2)))
        p3 = (px + int(math.cos(facing + mouth_open) * (radius + 2)), py + int(math.sin(facing + mouth_open) * (radius + 2)))
        pygame.draw.polygon(self.screen, BG_COLOR, [p1, p2, p3])

    def _draw_ghost(self, g: Ghost) -> None:
        r = TILE_SIZE // 2 - 2
        gx, gy = int(g.x), int(g.y)
        if self.fright_timer > 0:
            # چشمک زدن سفید در ۲ ثانیه آخر حالت ترسیده
            blink = self.fright_timer < 2.0 and int(self.anim_time * 8) % 2 == 0
            color = (235, 240, 255) if blink else FRIGHT_COLOR
        else:
            color = g.color

        # سر گرد + بدنه پایین روح
        pygame.draw.circle(self.screen, color, (gx, gy - 2), r)
        pygame.draw.rect(self.screen, color, (gx - r, gy - 2, r * 2, r + 2), border_radius=3)
        # چشم‌ها
        pygame.draw.circle(self.screen, (255, 255, 255), (gx - 4, gy - 4), 3)
        pygame.draw.circle(self.screen, (255, 255, 255), (gx + 4, gy - 4), 3)
        pygame.draw.circle(self.screen, (20, 24, 40), (gx - 4 + g.direction[0], gy - 4 + g.direction[1]), 1)
        pygame.draw.circle(self.screen, (20, 24, 40), (gx + 4 + g.direction[0], gy - 4 + g.direction[1]), 1)

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 180))
        self.screen.blit(overlay, (0, 0))
        t = self.font_big.render(title, True, ACCENT_COLOR)
        s = self.font_hud.render(subtitle, True, TEXT_COLOR)
        self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, WINDOW_HEIGHT // 2 - 40))
        self.screen.blit(s, (WINDOW_WIDTH // 2 - s.get_width() // 2, WINDOW_HEIGHT // 2 + 12))


if __name__ == "__main__":
    PacManApp().run()
