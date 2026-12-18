"""
بازی ۴: هزارتوی ماجراجویی (Adventure Maze — DFS & BFS)
======================================================
مفاهیم آموزشی و ویژگی‌های هیجان‌انگیز این پروژه:
1. تولید رویه‌ای هزارتوی کامل با DFS (Recursive Backtracker) + ایجاد چند حلقه کوچک برای تاکتیک فرار
2. کلید طلایی و درِ خروج قفل‌شده (اول باید کلید را از شاخه دور پیدا کنید تا خروج باز شود!)
3. راهنمای هوشمند کوتاه‌ترین مسیر با BFS (کلید H): ابتدا مسیر کلید و سپس مسیر خروج را نشان می‌دهد
4. دشمنان گشت‌زن در راهروها (Patrolling Guards) + ۳ جان + جواهرات امتیازی
5. حالت چراغ‌قوه / مه تاریک (کلید F — Fog of War) برای هیجان بیشتر + حرکت نرم با نگه داشتن کلید
"""

from __future__ import annotations

import math
import random
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.game_utils import record_game_result, set_game_icon  # noqa: E402

# =============================================================================
# بخش ۱: ثوابت و تنظیمات
# =============================================================================
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 720
HUD_HEIGHT = 72
MARGIN = 22
FPS = 60

# (ستون‌ها، سطرها، تعداد دشمنان گشت‌زن، تعداد جواهرات)
DIFFICULTIES: dict[str, tuple[int, int, int, int]] = {
    "Easy": (15, 11, 1, 5),
    "Medium": (23, 17, 2, 8),
    "Hard": (31, 23, 3, 12),
}

WALL = 1
PATH = 0

BG_COLOR = (16, 20, 30)
HUD_COLOR = (26, 32, 46)
WALL_COLOR = (46, 58, 84)
FLOOR_COLOR = (22, 27, 38)
TRAIL_COLOR = (38, 60, 88)
FOG_COLOR = (10, 12, 18)
HINT_COLOR = (250, 204, 84)
PLAYER_COLOR = (72, 224, 152)
KEY_COLOR = (255, 214, 68)
GEM_COLOR = (72, 226, 250)
GUARD_COLOR = (242, 74, 92)
GOAL_LOCKED_COLOR = (140, 108, 66)
GOAL_OPEN_COLOR = (244, 92, 112)
TEXT_COLOR = (236, 240, 248)
SUBTEXT_COLOR = (156, 170, 196)


@dataclass
class Guard:
    """دشمن گشت‌زن در راهروهای هزارتو."""

    pos: tuple[int, int]
    direction: tuple[int, int] = (0, 0)


# =============================================================================
# بخش ۲: کلاس منطق هزارتوی ماجراجویی (DFS + BFS + Key + Guards + Gems)
# =============================================================================
class MazeGame:
    def __init__(self, difficulty: str = "Medium") -> None:
        self.difficulty = difficulty
        self.fog_of_war: bool = False  # با کلید F روشن/خاموش می‌شود
        self.generate_new_maze(difficulty)

    def generate_new_maze(self, difficulty: str | None = None) -> None:
        if difficulty is not None:
            self.difficulty = difficulty
        self.cols, self.rows, num_guards, num_gems = DIFFICULTIES[self.difficulty]

        self.grid: list[list[int]] = [[WALL for _ in range(self.cols)] for _ in range(self.rows)]
        self._carve_maze_dfs(start=(1, 1))
        # باز کردن چند دیوار داخلی تصادفی (حلقه‌های فرار) تا بازیکن بتواند دشمنان را دور بزند!
        self._add_escape_loops(count=max(3, (self.cols * self.rows) // 60))

        self.start: tuple[int, int] = (1, 1)
        self.goal: tuple[int, int] = (self.cols - 2, self.rows - 2)
        self.player: tuple[int, int] = self.start

        # انتخاب محل کلید طلایی در یک نقطه دور و چالش‌برانگیز با کمک فاصله BFS
        dists = self._bfs_distances(self.start)
        candidates = [
            cell for cell, d in dists.items()
            if cell not in (self.start, self.goal) and d >= (self.cols + self.rows) // 3
        ]
        self.key_pos: tuple[int, int] | None = (
            random.choice(candidates) if candidates else (self.cols - 2, 1)
        )
        self.has_key: bool = False

        # چیدن جواهرات امتیازی در مسیرهای مختلف
        all_paths = [
            (c, r) for r in range(1, self.rows - 1) for c in range(1, self.cols - 1)
            if self.grid[r][c] == PATH and (c, r) not in (self.start, self.goal, self.key_pos)
        ]
        random.shuffle(all_paths)
        self.gems: set[tuple[int, int]] = set(all_paths[:num_gems])

        # قرار دادن دشمنان گشت‌زن دور از نقطه شروع بازیکن
        guard_spots = [p for p in all_paths[num_gems:] if dists.get(p, 0) >= 8]
        self.guards: list[Guard] = [Guard(pos=p) for p in guard_spots[:num_guards]]

        self.visited_trail: set[tuple[int, int]] = {self.player}
        self.show_trail: bool = True
        self.hint_path: list[tuple[int, int]] = []
        self.show_hint: bool = False

        self.lives: int = 3
        self.score: int = 0
        self.moves: int = 0
        self.elapsed: float = 0.0
        self.invuln_timer: float = 0.0
        self.toast_msg: str = "Find the GOLDEN KEY to unlock the Exit!"
        self.toast_timer: float = 3.0
        self.won: bool = False
        self.game_over: bool = False

    def _carve_maze_dfs(self, start: tuple[int, int]) -> None:
        sx, sy = start
        self.grid[sy][sx] = PATH
        stack: list[tuple[int, int]] = [(sx, sy)]

        while stack:
            cx, cy = stack[-1]
            neighbors: list[tuple[int, int, int, int]] = []
            for dx, dy in ((0, -2), (0, 2), (-2, 0), (2, 0)):
                nx, ny = cx + dx, cy + dy
                if 1 <= nx < self.cols - 1 and 1 <= ny < self.rows - 1:
                    if self.grid[ny][nx] == WALL:
                        neighbors.append((nx, ny, cx + dx // 2, cy + dy // 2))
            if neighbors:
                nx, ny, wx, wy = random.choice(neighbors)
                self.grid[wy][wx] = PATH
                self.grid[ny][nx] = PATH
                stack.append((nx, ny))
            else:
                stack.pop()

    def _add_escape_loops(self, count: int) -> None:
        """شکستن چند دیوار داخلی بین دو راهرو برای ایجاد مسیرهای فرار از دست دشمنان."""
        candidates: list[tuple[int, int]] = []
        for r in range(2, self.rows - 2):
            for c in range(2, self.cols - 2):
                if self.grid[r][c] == WALL:
                    horiz = self.grid[r][c - 1] == PATH and self.grid[r][c + 1] == PATH
                    vert = self.grid[r - 1][c] == PATH and self.grid[r + 1][c] == PATH
                    if horiz ^ vert:
                        candidates.append((c, r))
        random.shuffle(candidates)
        for c, r in candidates[:count]:
            self.grid[r][c] = PATH

    def _bfs_distances(self, start: tuple[int, int]) -> dict[tuple[int, int], int]:
        """محاسبه فاصله کوتاه‌ترین مسیر از start تا همه خانه‌های هزارتو با BFS."""
        dist: dict[tuple[int, int], int] = {start: 0}
        q: deque[tuple[int, int]] = deque([start])
        while q:
            cx, cy = q.popleft()
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                nxt = (cx + dx, cy + dy)
                if 0 <= nxt[0] < self.cols and 0 <= nxt[1] < self.rows and self.grid[nxt[1]][nxt[0]] == PATH and nxt not in dist:
                    dist[nxt] = dist[(cx, cy)] + 1
                    q.append(nxt)
        return dist

    def _current_bfs_target(self) -> tuple[int, int]:
        """اگر کلید گرفته نشده، راهنما به سمت کلید می‌رود؛ پس از آن به سمت خروج."""
        return self.key_pos if (not self.has_key and self.key_pos is not None) else self.goal

    def move_player(self, dx: int, dy: int) -> bool:
        if self.won or self.game_over:
            return False

        nx, ny = self.player[0] + dx, self.player[1] + dy
        if 0 <= nx < self.cols and 0 <= ny < self.rows and self.grid[ny][nx] == PATH:
            self.player = (nx, ny)
            self.visited_trail.add(self.player)
            self.moves += 1

            # جمع کردن جواهرات
            if self.player in self.gems:
                self.gems.remove(self.player)
                self.score += 25
                self.toast_msg = "+25 GEM COLLECTED!"
                self.toast_timer = 1.6

            # گرفتن کلید طلایی
            if not self.has_key and self.player == self.key_pos:
                self.has_key = True
                self.key_pos = None
                self.score += 50
                self.toast_msg = "KEY FOUND! EXIT IS NOW UNLOCKED!"
                self.toast_timer = 2.6

            if self.show_hint:
                self.hint_path = self.solve_bfs(self.player, self._current_bfs_target())

            self._check_guard_collision()

            # رسیدن به خروج
            if self.player == self.goal:
                if self.has_key:
                    self.won = True
                    time_bonus = max(0, 120 - int(self.elapsed))
                    self.score += 100 + time_bonus
                    record_game_result(
                        "maze",
                        score=max(1, int(round(self.elapsed))),
                        won=True,
                        detail=f"{self.difficulty} ({self.score} pts)",
                        lower_is_better=True,
                    )
                else:
                    self.toast_msg = "EXIT IS LOCKED! Grab the Golden Key first!"
                    self.toast_timer = 2.2
            return True
        return False

    def step_guards(self) -> None:
        """حرکت یک‌گامی همه دشمنان گشت‌زن در راهروها (بدون دور زدن ناگهانی جز در بن‌بست)."""
        if self.won or self.game_over:
            return

        for g in self.guards:
            cx, cy = g.pos
            valid = [
                (dx, dy)
                for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0))
                if self.grid[cy + dy][cx + dx] == PATH
            ]
            if not valid:
                continue
            reverse = (-g.direction[0], -g.direction[1])
            non_rev = [d for d in valid if d != reverse]
            choices = non_rev if non_rev else valid
            g.direction = random.choice(choices)
            g.pos = (cx + g.direction[0], cy + g.direction[1])

        self._check_guard_collision()

    def _check_guard_collision(self) -> None:
        if self.invuln_timer > 0 or self.won or self.game_over:
            return
        if any(g.pos == self.player for g in self.guards):
            self.lives -= 1
            if self.lives <= 0:
                self.game_over = True
                record_game_result("maze", score=0, won=False, detail=f"{self.difficulty} Caught")
            else:
                self.player = self.start
                self.invuln_timer = 2.0
                self.toast_msg = f"CAUGHT BY GUARD! Lives left: {self.lives}"
                self.toast_timer = 2.2
                if self.show_hint:
                    self.hint_path = self.solve_bfs(self.player, self._current_bfs_target())

    def toggle_hint(self) -> None:
        self.show_hint = not self.show_hint
        if self.show_hint:
            self.hint_path = self.solve_bfs(self.player, self._current_bfs_target())
        else:
            self.hint_path = []

    def solve_bfs(self, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]]:
        queue: deque[tuple[int, int]] = deque([start])
        parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        while queue:
            curr = queue.popleft()
            if curr == goal:
                break
            cx, cy = curr
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                nxt = (cx + dx, cy + dy)
                if 0 <= nxt[0] < self.cols and 0 <= nxt[1] < self.rows and self.grid[nxt[1]][nxt[0]] == PATH and nxt not in parent:
                    parent[nxt] = curr
                    queue.append(nxt)
        if goal not in parent:
            return []
        path: list[tuple[int, int]] = []
        node: tuple[int, int] | None = goal
        while node is not None:
            path.append(node)
            node = parent[node]
        path.reverse()
        return path


# =============================================================================
# بخش ۳: رابط گرافیکی (با پشتیبانی از Fog of War و حرکت پیوسته)
# =============================================================================
class MazeApp:
    def __init__(self) -> None:
        pygame.init()
        set_game_icon("maze")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("04 - Adventure Maze (Key, Guards, Gems & Fog of War)")
        self.clock = pygame.time.Clock()

        self.font_hud = pygame.font.SysFont("segoeui", 18, bold=True)
        self.font_big = pygame.font.SysFont("segoeui", 36, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 14)

        self.game = MazeGame("Medium")
        self.guard_timer: float = 0.0
        self.move_repeat_timer: float = 0.0
        self.anim_time: float = 0.0

    def run(self) -> None:
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self.anim_time += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_key(event.key)

            if not self.game.won and not self.game.game_over:
                self.game.elapsed += dt
                self.game.invuln_timer = max(0.0, self.game.invuln_timer - dt)
                self.game.toast_timer = max(0.0, self.game.toast_timer - dt)

                # حرکت نرم هنگام نگه داشتن کلیدهای جهت‌نما یا WASD
                self.move_repeat_timer = max(0.0, self.move_repeat_timer - dt)
                if self.move_repeat_timer <= 0:
                    keys = pygame.key.get_pressed()
                    moved = False
                    if keys[pygame.K_UP] or keys[pygame.K_w]:
                        moved = self.game.move_player(0, -1)
                    elif keys[pygame.K_DOWN] or keys[pygame.K_s]:
                        moved = self.game.move_player(0, 1)
                    elif keys[pygame.K_LEFT] or keys[pygame.K_a]:
                        moved = self.game.move_player(-1, 0)
                    elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                        moved = self.game.move_player(1, 0)
                    if moved:
                        self.move_repeat_timer = 0.11

                # گشت‌زنی دشمنان
                self.guard_timer += dt
                if self.guard_timer >= 0.36:
                    self.guard_timer = 0.0
                    self.game.step_guards()

            self._draw()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        elif key == pygame.K_h:
            self.game.toggle_hint()
        elif key == pygame.K_t:
            self.game.show_trail = not self.game.show_trail
        elif key == pygame.K_f:
            self.game.fog_of_war = not self.game.fog_of_war
            self.game.toast_msg = "TORCH MODE (FOG OF WAR): ON" if self.game.fog_of_war else "TORCH MODE: OFF"
            self.game.toast_timer = 1.8
        elif key in (pygame.K_n, pygame.K_r):
            self.game.generate_new_maze()
        elif key == pygame.K_1:
            self.game.generate_new_maze("Easy")
        elif key == pygame.K_2:
            self.game.generate_new_maze("Medium")
        elif key == pygame.K_3:
            self.game.generate_new_maze("Hard")

    def _is_visible(self, col: int, row: int) -> bool:
        """در حالت Fog of War فقط خانه‌های تا شعاع ۴.۲ اطراف بازیکن دیده می‌شوند."""
        if not self.game.fog_of_war:
            return True
        px, py = self.game.player
        return math.hypot(col - px, row - py) <= 4.3

    def _draw(self) -> None:
        self.screen.fill(BG_COLOR)

        # نوار HUD بالای صفحه
        pygame.draw.rect(self.screen, HUD_COLOR, (0, 0, WINDOW_WIDTH, HUD_HEIGHT))
        key_state = "UNLOCKED" if self.game.has_key else "LOCKED (Find Key)"
        top_text = (
            f"{self.game.difficulty}  |  Score: {self.game.score}  |  Lives: {self.game.lives}  |  "
            f"Time: {self.game.elapsed:05.1f}s  |  Exit: {key_state}"
        )
        controls_text = "Hold WASD/Arrows: Move  |  F: Fog/Torch  |  H: BFS Hint  |  T: Trail  |  1/2/3: Size  |  N: New"
        self.screen.blit(self.font_hud.render(top_text, True, TEXT_COLOR), (16, 10))
        self.screen.blit(self.font_small.render(controls_text, True, SUBTEXT_COLOR), (16, 42))

        avail_w = WINDOW_WIDTH - 2 * MARGIN
        avail_h = WINDOW_HEIGHT - HUD_HEIGHT - 2 * MARGIN
        cell = min(avail_w // self.game.cols, avail_h // self.game.rows)
        offset_x = (WINDOW_WIDTH - cell * self.game.cols) // 2
        offset_y = HUD_HEIGHT + (WINDOW_HEIGHT - HUD_HEIGHT - cell * self.game.rows) // 2

        # ۱. رسم دیوارها، راهروها و مه تاریک (Fog of War)
        for r in range(self.game.rows):
            for c in range(self.game.cols):
                rect = pygame.Rect(offset_x + c * cell, offset_y + r * cell, cell, cell)
                if not self._is_visible(c, r):
                    pygame.draw.rect(self.screen, FOG_COLOR, rect)
                    continue
                if self.game.grid[r][c] == WALL:
                    pygame.draw.rect(self.screen, WALL_COLOR, rect)
                else:
                    color = TRAIL_COLOR if (self.game.show_trail and (c, r) in self.game.visited_trail) else FLOOR_COLOR
                    pygame.draw.rect(self.screen, color, rect)

        # ۲. رسم راهنمای کوتاه‌ترین مسیر BFS (به سمت کلید یا خروج)
        if self.game.show_hint and len(self.game.hint_path) > 1:
            points = [
                (offset_x + x * cell + cell // 2, offset_y + y * cell + cell // 2)
                for (x, y) in self.game.hint_path
            ]
            pygame.draw.lines(self.screen, HINT_COLOR, False, points, max(3, cell // 6))

        # ۳. رسم جواهرات امتیازی
        for gx, gy in self.game.gems:
            if not self._is_visible(gx, gy):
                continue
            cx = offset_x + gx * cell + cell // 2
            cy = offset_y + gy * cell + cell // 2
            r = max(4, cell // 4)
            pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pygame.draw.polygon(self.screen, GEM_COLOR, pts)

        # ۴. رسم کلید طلایی (اگر هنوز برداشته نشده)
        if self.game.key_pos is not None and self._is_visible(*self.game.key_pos):
            kx, ky = self.game.key_pos
            cx = offset_x + kx * cell + cell // 2
            cy = offset_y + ky * cell + cell // 2
            pulse = int(2 * math.sin(self.anim_time * 7))
            pygame.draw.circle(self.screen, KEY_COLOR, (cx - 3, cy), max(4, cell // 5) + pulse // 2, 2)
            pygame.draw.line(self.screen, KEY_COLOR, (cx + 1, cy), (cx + cell // 3, cy), 3)
            pygame.draw.line(self.screen, KEY_COLOR, (cx + cell // 4, cy), (cx + cell // 4, cy + 4), 2)

        # ۵. رسم درِ خروج (قفل‌شده یا باز)
        ex, ey = self.game.goal
        if self._is_visible(ex, ey) or self.game.has_key:
            goal_rect = pygame.Rect(offset_x + ex * cell + 3, offset_y + ey * cell + 3, cell - 6, cell - 6)
            g_col = GOAL_OPEN_COLOR if self.game.has_key else GOAL_LOCKED_COLOR
            pygame.draw.rect(self.screen, g_col, goal_rect, border_radius=5)
            if not self.game.has_key:
                # علامت قفل روی درِ خروج
                pygame.draw.rect(self.screen, KEY_COLOR, goal_rect.inflate(-8, -8), width=2, border_radius=3)

        # ۶. رسم دشمنان گشت‌زن
        for guard in self.game.guards:
            if not self._is_visible(*guard.pos):
                continue
            gx, gy = guard.pos
            cx = offset_x + gx * cell + cell // 2
            cy = offset_y + gy * cell + cell // 2
            r = max(5, cell // 3)
            pygame.draw.circle(self.screen, GUARD_COLOR, (cx, cy), r)
            pygame.draw.circle(self.screen, (255, 255, 255), (cx - 2, cy - 2), 2)
            pygame.draw.circle(self.screen, (255, 255, 255), (cx + 2, cy - 2), 2)

        # ۷. رسم بازیکن
        px, py = self.game.player
        center = (offset_x + px * cell + cell // 2, offset_y + py * cell + cell // 2)
        if not (self.game.invuln_timer > 0 and int(self.anim_time * 12) % 2 == 0):
            pygame.draw.circle(self.screen, PLAYER_COLOR, center, max(5, cell // 3))

        # پیام موقت راهنما/رویداد
        if self.game.toast_timer > 0:
            t = self.font_hud.render(self.game.toast_msg, True, HINT_COLOR)
            self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, HUD_HEIGHT + 4))

        if self.game.won:
            self._draw_overlay(
                "MAZE ESCAPED!",
                f"Score: {self.game.score}  |  Time: {self.game.elapsed:.1f}s  |  Press N for new maze",
            )
        elif self.game.game_over:
            self._draw_overlay("CAUGHT!", f"Score: {self.game.score}  |  Press N to try again")

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 180))
        self.screen.blit(overlay, (0, 0))
        t = self.font_big.render(title, True, HINT_COLOR)
        s = self.font_hud.render(subtitle, True, TEXT_COLOR)
        self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, WINDOW_HEIGHT // 2 - 38))
        self.screen.blit(s, (WINDOW_WIDTH // 2 - s.get_width() // 2, WINDOW_HEIGHT // 2 + 14))


if __name__ == "__main__":
    MazeApp().run()
