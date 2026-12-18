"""
بازی ۳: توپ و تخته پیشرفته (Breakout / Brick Breaker)
=====================================================
مفاهیم آموزشی و ویژگی‌های این پروژه:
1. ۶ مرحله متنوع با ارتفاع صفحه بیشتر + سنگ‌های غیرقابل‌تخریب (Stone Obstacles)
2. افتادن متعادل و کنترل‌شده جوایز و پنالتی‌ها (تعداد محدود در هر مرحله)
3. ۶ جایزه مثبت (Power-Ups):
   - W+ (تخته بزرگ)، +2 (چندتوپ)، SH (خط نجات یک‌باره)، ST (چسبندگی + پرتاب با Space)،
   - LZ (شلیک تکی گلوله با زدن Space)، GH (توپ روح: یک‌بار عبور از همه تایل‌ها و سنگ‌ها و تخریب همه به‌جز سنگ!)
4. ۶ پنالتی منفی (Penalties):
   - W- (تخته کوچک)، SP+ (توپ سریع)، x2 (سفتی ۲ برابر تایل‌ها)، SLW (تخته کندتر از توپ)،
   - REV (کنترل معکوس)، BLK (محو شدن توپ به صورت ۳ بار پشت‌سرهم با فاصله)
5. آیکون اختصاصی پنجره و ثبت خودکار رکورد در stats.json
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
# بخش ۱: ثوابت بازی و تعریف جوایز و پنالتی‌ها
# =============================================================================
WINDOW_WIDTH = 860
WINDOW_HEIGHT = 740  # ارتفاع بیشتر برای جا شدن ۶ مرحله متنوع و فضا برای حرکت
HUD_HEIGHT = 70
FPS = 60

BASE_PADDLE_WIDTH = 118
PADDLE_HEIGHT = 16
BASE_PADDLE_SPEED = 540.0
BALL_RADIUS = 9
BASE_BALL_SPEED = 405.0
DROP_SPEED = 185.0
BULLET_SPEED = 640.0

# کنترل تعداد جایزه‌ها در هر مرحله (نه زیاد و نه کم)
DROP_CHANCE = 0.19
MAX_DROPS_PER_LEVEL = 6

BG_COLOR = (18, 22, 32)
HUD_COLOR = (28, 34, 48)
PADDLE_COLOR = (86, 178, 250)
PADDLE_STICKY_COLOR = (72, 224, 152)
PADDLE_LASER_COLOR = (250, 168, 66)
PADDLE_SLOW_COLOR = (186, 98, 232)
BALL_COLOR = (250, 250, 255)
GHOST_BALL_COLOR = (120, 248, 255)
SHIELD_COLOR = (64, 232, 220)
STONE_COLOR = (102, 112, 130)
STONE_BORDER = (165, 176, 196)
TEXT_COLOR = (236, 240, 248)
ACCENT_COLOR = (250, 212, 90)

ROW_COLORS = [
    (239, 71, 111),   # قرمز
    (247, 140, 107),  # نارنجی
    (255, 209, 102),  # زرد
    (6, 214, 160),    # سبز
    (17, 138, 178),   # آبی
    (155, 108, 242),  # بنفش
]

# تعریف جوایز (Buffs) و پنالتی‌ها (Debuffs): (برچسب، رنگ، مثبت است؟، پیام)
POWERUP_DEFS: dict[str, tuple[str, tuple[int, int, int], bool, str]] = {
    # --- ۶ جایزه مثبت ---
    "EXPAND": ("W+", (66, 214, 134), True, "+ BIG PADDLE!"),
    "MULTIBALL": ("+2", (66, 204, 244), True, "+ MULTI-BALL!"),
    "SHIELD": ("SH", (80, 236, 224), True, "+ SAFETY LINE (1 SAVE)!"),
    "STICKY": ("ST", (154, 236, 92), True, "+ STICKY PADDLE (SPACE)!"),
    "LASER": ("LZ", (250, 198, 72), True, "+ SINGLE-SHOT LASER (PRESS SPACE)!"),
    "GHOST": ("GH", (120, 248, 255), True, "+ GHOST BALL (1 TRIP THROUGH ALL)!"),
    # --- ۶ پنالتی منفی ---
    "SHRINK": ("W-", (242, 82, 98), False, "! SMALL PADDLE!"),
    "FAST_BALL": ("SP+", (248, 118, 64), False, "! FAST BALL!"),
    "TOUGH_BRICKS": ("x2", (214, 72, 136), False, "! BRICKS 2x TOUGHER!"),
    "SLOW_PADDLE": ("SLW", (166, 86, 236), False, "! SLOW PADDLE (< BALL)!"),
    "REVERSE": ("REV", (200, 62, 72), False, "! REVERSED CONTROLS!"),
    "BLINK_BALL": ("BLK", (142, 116, 210), False, "! BLINKING BALL (3x VANISH)!"),
}

BUFF_KEYS = [k for k, v in POWERUP_DEFS.items() if v[2]]
PENALTY_KEYS = [k for k, v in POWERUP_DEFS.items() if not v[2]]


# =============================================================================
# بخش ۲: مدل‌های شیءگرا (Brick, PowerUpDrop, Bullet, Paddle, Ball)
# =============================================================================
@dataclass
class Brick:
    """نماینده هر تایل قابل‌تخریب یا سنگ غیرقابل‌تخریب (indestructible=True)."""

    rect: pygame.Rect
    color: tuple[int, int, int]
    hp: int = 1
    max_hp: int = 1
    indestructible: bool = False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        if self.indestructible:
            # رسم سنگ فلزی غیرقابل‌تخریب با خط ضربدری و پیچ‌های گوشه
            pygame.draw.rect(surface, STONE_COLOR, self.rect, border_radius=4)
            pygame.draw.rect(surface, STONE_BORDER, self.rect, width=2, border_radius=4)
            pygame.draw.line(surface, (74, 82, 98), self.rect.topleft, self.rect.bottomright, 2)
            pygame.draw.line(surface, (74, 82, 98), self.rect.topright, self.rect.bottomleft, 2)
            return

        factor = 0.68 + 0.32 * (self.hp / max(1, self.max_hp))
        color = tuple(max(35, min(255, int(c * factor))) for c in self.color)
        pygame.draw.rect(surface, color, self.rect, border_radius=5)
        pygame.draw.rect(surface, (255, 255, 255), self.rect, width=1, border_radius=5)
        if self.hp > 1:
            inner = self.rect.inflate(-10, -8)
            pygame.draw.rect(surface, (255, 255, 255), inner, width=1, border_radius=3)
            hp_txt = font.render(str(self.hp), True, (255, 255, 255))
            surface.blit(hp_txt, hp_txt.get_rect(center=self.rect.center))


@dataclass
class PowerUpDrop:
    """کپسول جایزه یا پنالتی افتادنی."""

    kind: str
    x: float
    y: float
    width: int = 44
    height: int = 22

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - self.width / 2), int(self.y - self.height / 2), self.width, self.height)

    def update(self, dt: float) -> None:
        self.y += DROP_SPEED * dt

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        badge, color, is_buff, _ = POWERUP_DEFS[self.kind]
        r = self.rect
        pygame.draw.rect(surface, color, r, border_radius=10)
        border_col = (245, 255, 245) if is_buff else (40, 12, 20)
        pygame.draw.rect(surface, border_col, r, width=2, border_radius=10)
        txt = font.render(badge, True, (16, 20, 28))
        surface.blit(txt, txt.get_rect(center=r.center))


@dataclass
class Bullet:
    """گلوله تکی شلیک‌شده با کلید Space در حالت جایزه LASER."""

    x: float
    y: float

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 3), int(self.y - 9), 6, 18)

    def update(self, dt: float) -> None:
        self.y -= BULLET_SPEED * dt

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (255, 224, 96), self.rect, border_radius=3)


class Paddle:
    def __init__(self) -> None:
        self.rect = pygame.Rect(
            (WINDOW_WIDTH - BASE_PADDLE_WIDTH) // 2,
            WINDOW_HEIGHT - 56,
            BASE_PADDLE_WIDTH,
            PADDLE_HEIGHT,
        )

    def reset(self) -> None:
        self.set_width(BASE_PADDLE_WIDTH)
        self.rect.centerx = WINDOW_WIDTH // 2

    def set_width(self, new_width: int) -> None:
        center = self.rect.centerx
        self.rect.width = max(68, min(200, new_width))
        self.rect.centerx = center
        self.rect.left = max(8, self.rect.left)
        self.rect.right = min(WINDOW_WIDTH - 8, self.rect.right)

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, speed: float, reversed_ctrl: bool) -> None:
        move = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move += 1.0
        if reversed_ctrl:
            move = -move

        self.rect.x += int(move * speed * dt)
        self.rect.left = max(8, self.rect.left)
        self.rect.right = min(WINDOW_WIDTH - 8, self.rect.right)

    def draw(self, surface: pygame.Surface, sticky: bool, laser_ammo: int, slow: bool) -> None:
        color = PADDLE_COLOR
        if slow:
            color = PADDLE_SLOW_COLOR
        elif laser_ammo > 0:
            color = PADDLE_LASER_COLOR
        elif sticky:
            color = PADDLE_STICKY_COLOR

        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        if laser_ammo > 0:
            # لوله تکی در مرکز تخته (نمایشگر شلیک تکی با Space)
            pygame.draw.rect(surface, (255, 232, 120), (self.rect.centerx - 4, self.rect.top - 9, 8, 10), border_radius=2)
        if sticky:
            pygame.draw.line(surface, (230, 255, 230), (self.rect.left + 8, self.rect.top + 2), (self.rect.right - 8, self.rect.top + 2), 2)


class Ball:
    """توپ بازی با پشتیبانی از چسبندگی و حالت یک‌باره روح (Ghost Ball)."""

    def __init__(self, x: float = 0.0, y: float = 0.0, vx: float = 0.0, vy: float = 0.0, speed: float = BASE_BALL_SPEED) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.speed = speed
        self.stuck_to_paddle: bool = False
        self.stick_offset: float = 0.0
        # حالت روح یک‌باره: تا وقتی یک رفت‌وبرگشت انجام دهد و دوباره به تخته برگردد فعال است
        self.ghost_active: bool = False
        self.ghost_left_paddle: bool = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.x - BALL_RADIUS),
            int(self.y - BALL_RADIUS),
            BALL_RADIUS * 2,
            BALL_RADIUS * 2,
        )

    def attach_to(self, paddle: Paddle, offset: float = 0.0) -> None:
        self.stuck_to_paddle = True
        max_off = paddle.rect.width / 2 - BALL_RADIUS
        self.stick_offset = max(-max_off, min(max_off, offset))
        self.sync_with_paddle(paddle)
        self.vx = 0.0
        self.vy = 0.0

    def sync_with_paddle(self, paddle: Paddle) -> None:
        self.x = float(paddle.rect.centerx + self.stick_offset)
        self.y = float(paddle.rect.top - BALL_RADIUS - 1)

    def launch(self, paddle_width: int, speed: float) -> None:
        self.stuck_to_paddle = False
        self.speed = speed
        ratio = max(-0.85, min(0.85, self.stick_offset / max(1.0, paddle_width / 2)))
        angle = ratio * math.radians(52) if abs(ratio) > 0.08 else math.radians(28)
        self.vx = self.speed * math.sin(angle)
        self.vy = -self.speed * math.cos(angle)

    def draw(self, surface: pygame.Surface, visible: bool = True) -> None:
        if not visible:
            return
        if self.ghost_active:
            # هاله روح‌مانند درخشان
            pygame.draw.circle(surface, (60, 170, 210), (int(self.x), int(self.y)), BALL_RADIUS + 4, 2)
            pygame.draw.circle(surface, GHOST_BALL_COLOR, (int(self.x), int(self.y)), BALL_RADIUS)
        else:
            pygame.draw.circle(surface, BALL_COLOR, (int(self.x), int(self.y)), BALL_RADIUS)


# =============================================================================
# بخش ۳: کلاس اصلی بازی Breakout (۶ مرحله متنوع)
# =============================================================================
class BreakoutApp:
    MAX_LEVELS = 6

    def __init__(self) -> None:
        pygame.init()
        set_game_icon("breakout")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("03 - Breakout (6 Levels, Stones, Ghost Ball & Penalties)")
        self.clock = pygame.time.Clock()

        self.font_hud = pygame.font.SysFont("segoeui", 19, bold=True)
        self.font_big = pygame.font.SysFont("segoeui", 38, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 14)
        self.font_badge = pygame.font.SysFont("segoeui", 12, bold=True)

        self.paddle = Paddle()
        self.best_score: int = get_best_score("breakout", 0)
        self.reset_game()

    def reset_game(self) -> None:
        self.score: int = 0
        self.lives: int = 3
        self.level: int = 1
        self.state: str = "PLAYING"
        self.result_recorded: bool = False
        self.toast_text: str = ""
        self.toast_timer: float = 0.0
        self.toast_color: tuple[int, int, int] = ACCENT_COLOR
        self._load_level(self.level)

    def _clear_effects(self) -> None:
        self.expand_timer: float = 0.0
        self.shrink_timer: float = 0.0
        self.sticky_timer: float = 0.0
        self.laser_ammo: int = 0          # تعداد تیر تکی لیزر (فقط با Space شلیک می‌شود)
        self.laser_cooldown: float = 0.0
        self.fast_ball_timer: float = 0.0
        self.slow_paddle_timer: float = 0.0
        self.reverse_timer: float = 0.0
        self.shield_active: bool = False

        # پنالتی محو شدن توپ: ۳ بار پشت سر هم (هر بار ۱.۸ ثانیه نامرئی، ۱.۲ ثانیه مرئی)
        self.blink_cycles_left: int = 0
        self.blink_phase_timer: float = 0.0
        self.blink_hidden: bool = False

        self.drops: list[PowerUpDrop] = []
        self.bullets: list[Bullet] = []
        self.paddle.set_width(BASE_PADDLE_WIDTH)

    def _load_level(self, level: int) -> None:
        """طراحی ۶ مرحله متنوع با ترکیب تایل‌های عادی، ۲جانه و سنگ‌های غیرقابل‌تخریب."""
        self.bricks: list[Brick] = []
        self.drops_spawned_this_level: int = 0
        self._clear_effects()
        self.paddle.reset()

        first_ball = Ball(speed=self._level_base_ball_speed())
        first_ball.attach_to(self.paddle, 0.0)
        self.balls: list[Ball] = [first_ball]

        # نقشه‌های ۶ مرحله:
        # '.' خالی | '1' تایل عادی | '2' تایل دوجانه | '3' تایل سه‌جانه | 'S' سنگ غیرقابل‌تخریب
        level_maps: dict[int, list[str]] = {
            1: [
                "2222222222",
                "1111111111",
                "1111111111",
                "1111111111",
                ".11111111.",
            ],
            2: [
                "2222222222",
                "1111111111",
                "11S1111S11",
                "11S1221S11",
                "1111111111",
                "..111111..",
            ],
            3: [
                "2222222222",
                "1212121212",
                "1111221111",
                "SS..SS..SS",
                "1111111111",
                ".111..111.",
            ],
            4: [
                "2121212121",
                "1S121212S1",
                "2121212121",
                "121S11S121",
                "2121212121",
                "1111..1111",
            ],
            5: [
                "...2222...",
                "..2S33S2..",
                ".2S2332S2.",
                "2S222222S2",
                ".2S1111S2.",
                "..111111..",
                "...1111...",
            ],
            6: [
                "3222222223",
                "2S122221S2",
                "211S33S112",
                "1122222211",
                "S11S11S11S",
                "1111221111",
                ".11111111.",
            ],
        }

        layout = level_maps[level]
        cols = len(layout[0])
        margin_x = 34
        gap = 7
        brick_w = (WINDOW_WIDTH - 2 * margin_x - (cols - 1) * gap) // cols
        brick_h = 26
        start_y = HUD_HEIGHT + 34

        for r, row_str in enumerate(layout):
            for c, ch in enumerate(row_str):
                if ch == ".":
                    continue
                x = margin_x + c * (brick_w + gap)
                y = start_y + r * (brick_h + gap)
                rect = pygame.Rect(x, y, brick_w, brick_h)
                if ch == "S":
                    self.bricks.append(Brick(rect, STONE_COLOR, hp=999, max_hp=999, indestructible=True))
                else:
                    hp = int(ch)
                    self.bricks.append(Brick(rect, ROW_COLORS[r % len(ROW_COLORS)], hp=hp, max_hp=hp))

    def _level_base_ball_speed(self) -> float:
        return BASE_BALL_SPEED + (self.level - 1) * 26.0

    def _record_final_result(self, won: bool) -> None:
        if not self.result_recorded:
            self.result_recorded = True
            self.best_score = max(self.best_score, self.score)
            record_game_result("breakout", score=self.score, won=won, detail=f"Lvl {self.level}/{self.MAX_LEVELS}")

    def run(self) -> None:
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.03)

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
        elif key == pygame.K_SPACE and self.state == "PLAYING":
            # ۱. اول اگر توپی روی تخته چسبیده، پرتابش کن
            launched_any = False
            for b in self.balls:
                if b.stuck_to_paddle:
                    b.launch(self.paddle.rect.width, self._effective_ball_speed())
                    launched_any = True
            # ۲. اگر تیر لیزر داری، با هر بار زدن Space دقیقاً یک گلوله تکی شلیک کن
            if not launched_any and self.laser_ammo > 0 and self.laser_cooldown <= 0:
                self._fire_single_bullet()

    def _effective_ball_speed(self) -> float:
        base = self._level_base_ball_speed()
        return base * 1.35 if self.fast_ball_timer > 0 else base

    def _fire_single_bullet(self) -> None:
        """شلیک تکی گلوله از وسط تخته فقط با فشردن Space."""
        self.bullets.append(Bullet(float(self.paddle.rect.centerx), float(self.paddle.rect.top - 8)))
        self.laser_ammo -= 1
        self.laser_cooldown = 0.22

    def _maybe_spawn_drop(self, brick: Brick) -> None:
        """افتادن کنترل‌شده و محدود جایزه‌ها و پنالتی‌ها در هر مرحله."""
        if self.drops_spawned_this_level >= MAX_DROPS_PER_LEVEL:
            return
        if random.random() > DROP_CHANCE:
            return
        self.drops_spawned_this_level += 1
        kind = random.choice(BUFF_KEYS) if random.random() < 0.58 else random.choice(PENALTY_KEYS)
        self.drops.append(PowerUpDrop(kind=kind, x=float(brick.rect.centerx), y=float(brick.rect.centery)))

    def _apply_powerup(self, kind: str) -> None:
        _, color, _, msg = POWERUP_DEFS[kind]
        self.toast_text = msg
        self.toast_timer = 2.6
        self.toast_color = color

        # --- ۶ جایزه مثبت ---
        if kind == "EXPAND":
            self.shrink_timer = 0.0
            self.expand_timer = 12.0
        elif kind == "MULTIBALL":
            source = next((b for b in self.balls if not b.stuck_to_paddle), self.balls[0])
            spd = self._effective_ball_speed()
            for deg in (-30, 30):
                if len(self.balls) >= 6:
                    break
                rad = math.radians(deg)
                self.balls.append(Ball(source.x, source.y, spd * math.sin(rad), -abs(spd * math.cos(rad)), spd))
        elif kind == "SHIELD":
            self.shield_active = True
        elif kind == "STICKY":
            self.sticky_timer = 14.0
        elif kind == "LASER":
            self.laser_ammo += 6  # ۶ گلوله تکی با زدن Space
        elif kind == "GHOST":
            # فعال کردن حالت روح یک‌باره روی همه توپ‌های فعلی
            for b in self.balls:
                b.ghost_active = True
                b.ghost_left_paddle = not b.stuck_to_paddle

        # --- ۶ پنالتی منفی ---
        elif kind == "SHRINK":
            self.expand_timer = 0.0
            self.shrink_timer = 10.0
        elif kind == "FAST_BALL":
            self.fast_ball_timer = 9.0
        elif kind == "TOUGH_BRICKS":
            for br in self.bricks:
                if not br.indestructible:
                    br.hp = min(4, br.hp * 2)
                    br.max_hp = max(br.max_hp, br.hp)
        elif kind == "SLOW_PADDLE":
            self.slow_paddle_timer = 9.0
        elif kind == "REVERSE":
            self.reverse_timer = 7.0
        elif kind == "BLINK_BALL":
            # ۳ بار محو شدن متوالی با فاصله (۱.۸ ثانیه نامرئی، ۱.۲ ثانیه مرئی)
            self.blink_cycles_left = 3
            self.blink_hidden = True
            self.blink_phase_timer = 1.8

    def _update_blink_penalty(self, dt: float) -> None:
        """مدیریت چرخه ۳ بار محو شدن و ظاهر شدن توپ."""
        if self.blink_cycles_left <= 0:
            self.blink_hidden = False
            return

        self.blink_phase_timer -= dt
        if self.blink_phase_timer <= 0:
            if self.blink_hidden:
                # پایان یک مرحله نامرئی شدن
                self.blink_cycles_left -= 1
                self.blink_hidden = False
                if self.blink_cycles_left > 0:
                    self.blink_phase_timer = 1.2  # فاصله مرئی بین دو محو شدن
            else:
                # شروع مرحله نامرئی بعدی
                self.blink_hidden = True
                self.blink_phase_timer = 1.8

    def _update(self, dt: float) -> None:
        self.expand_timer = max(0.0, self.expand_timer - dt)
        self.shrink_timer = max(0.0, self.shrink_timer - dt)
        self.sticky_timer = max(0.0, self.sticky_timer - dt)
        self.laser_cooldown = max(0.0, self.laser_cooldown - dt)
        self.fast_ball_timer = max(0.0, self.fast_ball_timer - dt)
        self.slow_paddle_timer = max(0.0, self.slow_paddle_timer - dt)
        self.reverse_timer = max(0.0, self.reverse_timer - dt)
        self.toast_timer = max(0.0, self.toast_timer - dt)
        self._update_blink_penalty(dt)

        if self.expand_timer > 0:
            self.paddle.set_width(172)
        elif self.shrink_timer > 0:
            self.paddle.set_width(72)
        else:
            self.paddle.set_width(BASE_PADDLE_WIDTH)

        paddle_speed = 210.0 if self.slow_paddle_timer > 0 else BASE_PADDLE_SPEED
        keys = pygame.key.get_pressed()
        self.paddle.update(dt, keys, paddle_speed, reversed_ctrl=self.reverse_timer > 0)

        # به‌روزرسانی کپسول‌های افتادنی
        for drop in self.drops[:]:
            drop.update(dt)
            if drop.rect.colliderect(self.paddle.rect):
                self._apply_powerup(drop.kind)
                self.drops.remove(drop)
            elif drop.y > WINDOW_HEIGHT + 24:
                self.drops.remove(drop)

        # به‌روزرسانی گلوله‌های تکی لیزر (سنگ غیرقابل‌تخریب گلوله را متوقف می‌کند ولی نمی‌شکند)
        for bullet in self.bullets[:]:
            bullet.update(dt)
            if bullet.y < HUD_HEIGHT:
                self.bullets.remove(bullet)
                continue
            b_rect = bullet.rect
            for brick in self.bricks:
                if b_rect.colliderect(brick.rect):
                    if not brick.indestructible:
                        self._damage_brick(brick)
                    self.bullets.remove(bullet)
                    break

        # به‌روزرسانی توپ‌ها
        target_speed = self._effective_ball_speed()
        shield_y = WINDOW_HEIGHT - 14
        for ball in self.balls[:]:
            if ball.stuck_to_paddle:
                ball.sync_with_paddle(self.paddle)
                continue

            cur_spd = math.hypot(ball.vx, ball.vy)
            if cur_spd > 0:
                scale = target_speed / cur_spd
                ball.vx *= scale
                ball.vy *= scale

            ball.x += ball.vx * dt
            ball.y += ball.vy * dt

            if ball.ghost_active and ball.y < self.paddle.rect.top - 40:
                ball.ghost_left_paddle = True

            # برخورد با دیوارها و سقف
            if ball.x - BALL_RADIUS <= 0:
                ball.x = float(BALL_RADIUS)
                ball.vx = abs(ball.vx)
            elif ball.x + BALL_RADIUS >= WINDOW_WIDTH:
                ball.x = float(WINDOW_WIDTH - BALL_RADIUS)
                ball.vx = -abs(ball.vx)

            if ball.y - BALL_RADIUS <= HUD_HEIGHT:
                ball.y = float(HUD_HEIGHT + BALL_RADIUS)
                ball.vy = abs(ball.vy)

            # خط نجات یک‌باره
            if self.shield_active and ball.vy > 0 and ball.y + BALL_RADIUS >= shield_y:
                ball.y = float(shield_y - BALL_RADIUS - 1)
                ball.vy = -abs(ball.vy)
                self.shield_active = False
                self.toast_text = "SAFETY LINE SAVED THE BALL!"
                self.toast_timer = 2.0
                self.toast_color = SHIELD_COLOR
                continue

            if ball.y - BALL_RADIUS > WINDOW_HEIGHT:
                self.balls.remove(ball)
                continue

            # برخورد با تخته
            if ball.vy > 0 and ball.rect.colliderect(self.paddle.rect):
                # اگر توپ روح یک دور کامل رفته و برگشته، حالت روح تمام می‌شود (فقط ۱ بار!)
                if ball.ghost_active and ball.ghost_left_paddle:
                    ball.ghost_active = False
                    ball.ghost_left_paddle = False

                offset = ball.x - self.paddle.rect.centerx
                if self.sticky_timer > 0:
                    ball.attach_to(self.paddle, offset)
                else:
                    hit_ratio = max(-1.0, min(1.0, offset / (self.paddle.rect.width / 2)))
                    bounce_angle = hit_ratio * math.radians(60)
                    ball.vx = target_speed * math.sin(bounce_angle)
                    ball.vy = -target_speed * math.cos(bounce_angle)
                    ball.y = float(self.paddle.rect.top - BALL_RADIUS - 1)

            # برخورد با تایل‌ها و سنگ‌ها
            ball_rect = ball.rect
            for brick in self.bricks[:]:
                if ball_rect.colliderect(brick.rect):
                    if ball.ghost_active:
                        # توپ روح: از سنگ بدون تخریب عبور می‌کند، و تایل‌های عادی را در مسیر نابود می‌کند!
                        if not brick.indestructible:
                            self._destroy_brick(brick)
                        # هیچ بازتابی (bounce) رخ نمی‌دهد — مستقیماً عبور می‌کند!
                    else:
                        self._resolve_brick_bounce(ball, ball_rect, brick.rect)
                        if not brick.indestructible:
                            self._damage_brick(brick)
                        break

        if not self.balls:
            self.lives -= 1
            if self.lives <= 0:
                self.state = "GAME_OVER"
                self._record_final_result(won=False)
            else:
                self._clear_effects()
                nb = Ball(speed=self._level_base_ball_speed())
                nb.attach_to(self.paddle, 0.0)
                self.balls = [nb]
            return

        # مرحله زمانی تمام می‌شود که همه تایل‌های قابل‌تخریب (غیر از سنگ‌ها) از بین رفته باشند
        if not any(not b.indestructible for b in self.bricks):
            if self.level < self.MAX_LEVELS:
                self.level += 1
                self._load_level(self.level)
            else:
                self.state = "VICTORY"
                self._record_final_result(won=True)

    def _damage_brick(self, brick: Brick) -> None:
        brick.hp -= 1
        self.score += 10
        if brick.hp <= 0:
            self._destroy_brick(brick)

    def _destroy_brick(self, brick: Brick) -> None:
        if brick in self.bricks:
            self.bricks.remove(brick)
            self.score += 15
            self._maybe_spawn_drop(brick)

    @staticmethod
    def _resolve_brick_bounce(ball: Ball, ball_rect: pygame.Rect, brick_rect: pygame.Rect) -> None:
        overlap_left = ball_rect.right - brick_rect.left
        overlap_right = brick_rect.right - ball_rect.left
        overlap_top = ball_rect.bottom - brick_rect.top
        overlap_bottom = brick_rect.bottom - ball_rect.top
        if min(overlap_left, overlap_right) < min(overlap_top, overlap_bottom):
            ball.vx = -ball.vx
        else:
            ball.vy = -ball.vy

    def _draw(self) -> None:
        self.screen.fill(BG_COLOR)

        pygame.draw.rect(self.screen, HUD_COLOR, (0, 0, WINDOW_WIDTH, HUD_HEIGHT))
        hud_l = self.font_hud.render(
            f"Score: {self.score}   Best: {max(self.best_score, self.score)}   Lvl: {self.level}/{self.MAX_LEVELS}   Lives: {self.lives}",
            True,
            TEXT_COLOR,
        )
        self.screen.blit(hud_l, (16, 10))

        active_tags: list[str] = []
        if self.expand_timer > 0:
            active_tags.append(f"Big:{self.expand_timer:.0f}s")
        if self.shrink_timer > 0:
            active_tags.append(f"Small:{self.shrink_timer:.0f}s")
        if self.shield_active:
            active_tags.append("Shield:ON")
        if self.sticky_timer > 0:
            active_tags.append(f"Sticky:{self.sticky_timer:.0f}s")
        if self.laser_ammo > 0:
            active_tags.append(f"Laser(Space):{self.laser_ammo}")
        if any(b.ghost_active for b in self.balls):
            active_tags.append("GhostBall:1-Trip")
        if self.fast_ball_timer > 0:
            active_tags.append(f"Fast:{self.fast_ball_timer:.0f}s")
        if self.slow_paddle_timer > 0:
            active_tags.append(f"SlowPaddle:{self.slow_paddle_timer:.0f}s")
        if self.reverse_timer > 0:
            active_tags.append(f"Rev:{self.reverse_timer:.0f}s")
        if self.blink_cycles_left > 0:
            active_tags.append(f"Blink({self.blink_cycles_left} left)")

        sub_line = "  |  ".join(active_tags) if active_tags else "A/D or Arrows: Move  |  Space: Launch / Single Laser Shot  |  P: Pause  |  R: Reset"
        sub_col = ACCENT_COLOR if active_tags else (150, 165, 190)
        self.screen.blit(self.font_small.render(sub_line, True, sub_col), (16, 42))

        for brick in self.bricks:
            brick.draw(self.screen, self.font_badge)
        for drop in self.drops:
            drop.draw(self.screen, self.font_badge)
        for bullet in self.bullets:
            bullet.draw(self.screen)

        if self.shield_active:
            pygame.draw.line(self.screen, SHIELD_COLOR, (8, WINDOW_HEIGHT - 14), (WINDOW_WIDTH - 8, WINDOW_HEIGHT - 14), 4)

        self.paddle.draw(
            self.screen,
            sticky=self.sticky_timer > 0,
            laser_ammo=self.laser_ammo,
            slow=self.slow_paddle_timer > 0,
        )
        for ball in self.balls:
            ball.draw(self.screen, visible=not self.blink_hidden)

        if self.toast_timer > 0:
            t = self.font_hud.render(self.toast_text, True, self.toast_color)
            self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, HUD_HEIGHT + 6))

        if self.state == "PLAYING" and any(b.stuck_to_paddle for b in self.balls):
            tip = self.font_hud.render("Press SPACE to launch", True, ACCENT_COLOR)
            self.screen.blit(tip, (WINDOW_WIDTH // 2 - tip.get_width() // 2, WINDOW_HEIGHT - 102))
        elif self.state == "PAUSED":
            self._draw_overlay("PAUSED", "Press P to resume")
        elif self.state == "GAME_OVER":
            self._draw_overlay("GAME OVER", f"Final Score: {self.score}  |  Press R to play again")
        elif self.state == "VICTORY":
            self._draw_overlay("YOU WIN!", f"All {self.MAX_LEVELS} levels cleared! Score: {self.score}  |  Press R")

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 175))
        self.screen.blit(overlay, (0, 0))
        t = self.font_big.render(title, True, ACCENT_COLOR)
        s = self.font_hud.render(subtitle, True, TEXT_COLOR)
        self.screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, WINDOW_HEIGHT // 2 - 42))
        self.screen.blit(s, (WINDOW_WIDTH // 2 - s.get_width() // 2, WINDOW_HEIGHT // 2 + 12))


if __name__ == "__main__":
    BreakoutApp().run()
