"""
ماژول مشترک ابزارهای بازی: آیکون اختصاصی پنجره + ذخیره آمار و رنکینگ (JSON)
==========================================================================
این ماژول برای جلوگیری از تکرار کد بین ۷ بازی طراحی شده است:
1. تولید گرافیکی آیکون ۳۲×۳۲ برای هر بازی بدون نیاز به فایل PNG خارجی.
2. ذخیره و بازیابی رکوردها، تعداد برد/باخت و جدول ۵ رنک برتر هر بازی در stats.json.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

STATS_FILE = Path(__file__).resolve().parent.parent / "stats.json"


# =============================================================================
# بخش ۱: مدیریت آمار و جدول رنکینگ‌ها (Persistent JSON Stats)
# =============================================================================
def load_stats() -> dict[str, Any]:
    """بارگذاری آمار ذخیره‌شده از فایل stats.json."""
    if not STATS_FILE.exists():
        return {}
    try:
        return json.loads(STATS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_stats(data: dict[str, Any]) -> None:
    """ذخیره امن آمار در فایل stats.json."""
    try:
        STATS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def record_game_result(
    game_key: str,
    score: int = 0,
    won: bool | None = None,
    detail: str = "",
    lower_is_better: bool = False,
) -> None:
    """
    ثبت نتیجه یک دست بازی در جدول آمار و رنکینگ‌ها:
    - game_key: نام کلید بازی (مثلاً 'snake'، 'breakout'، 'dooz12')
    - score: امتیاز یا رکورد عددی (مثلاً زمان هزارتو یا امتیاز اسنیک)
    - won: True (برد)، False (باخت)، None (مساوی یا بازی امتیازی)
    - lower_is_better: برای بازی‌هایی مثل هزارتو که زمان کمتر بهتر است
    """
    data = load_stats()
    entry = data.setdefault(
        game_key,
        {
            "games_played": 0,
            "wins": 0,
            "losses": 0,
            "draws": 0,
            "best_score": None,
            "rankings": [],
        },
    )

    entry["games_played"] += 1
    if won is True:
        entry["wins"] += 1
    elif won is False:
        entry["losses"] += 1
    else:
        entry["draws"] += 1

    # به‌روزرسانی بهترین رکورد
    if score > 0:
        best = entry["best_score"]
        if best is None or (score < best if lower_is_better else score > best):
            entry["best_score"] = score

        entry["rankings"].append(
            {
                "score": score,
                "detail": detail,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        )
        entry["rankings"].sort(key=lambda r: r["score"], reverse=not lower_is_better)
        entry["rankings"] = entry["rankings"][:5]  # نگهداری ۵ رنک برتر

    save_stats(data)


def get_best_score(game_key: str, default: int = 0) -> int:
    """دریافت بهترین امتیاز ذخیره‌شده یک بازی برای نمایش در HUD."""
    data = load_stats()
    val = data.get(game_key, {}).get("best_score")
    return int(val) if isinstance(val, (int, float)) else default


def reset_all_stats() -> None:
    """پاک کردن کامل آمار و رنکینگ‌ها."""
    save_stats({})


# =============================================================================
# بخش ۲: تولید آیکون گرافیکی ۳۲×۳۲ برای پنجره هر بازی
# =============================================================================
def set_game_icon(game_key: str) -> None:
    """ساخت و تنظیم آیکون اختصاصی پنجره Pygame برای بازی مشخص‌شده."""
    import pygame

    surf = pygame.Surface((32, 32), pygame.SRCALPHA)
    # پس‌زمینه گرد تیره برای همه آیکون‌ها
    pygame.draw.rect(surf, (24, 30, 46), (0, 0, 32, 32), border_radius=7)
    pygame.draw.rect(surf, (78, 96, 134), (0, 0, 32, 32), width=1, border_radius=7)

    if game_key == "tic_tac_toe":
        # خطوط شبکه + X و O
        pygame.draw.line(surf, (110, 128, 165), (16, 4), (16, 28), 2)
        pygame.draw.line(surf, (110, 128, 165), (4, 16), (28, 16), 2)
        pygame.draw.line(surf, (244, 96, 114), (6, 6), (13, 13), 2)
        pygame.draw.line(surf, (244, 96, 114), (13, 6), (6, 13), 2)
        pygame.draw.circle(surf, (66, 200, 232), (23, 23), 4, 2)

    elif game_key == "snake":
        # بدن مار سبز + سیب قرمز
        pygame.draw.rect(surf, (46, 178, 108), (5, 19, 14, 6), border_radius=3)
        pygame.draw.rect(surf, (72, 224, 138), (13, 11, 6, 12), border_radius=3)
        pygame.draw.rect(surf, (72, 224, 138), (13, 8, 10, 6), border_radius=3)
        pygame.draw.circle(surf, (246, 92, 104), (25, 22), 4)

    elif game_key == "breakout":
        # آجرهای رنگی بالا، توپ سفید و تخته آبی پایین
        pygame.draw.rect(surf, (239, 71, 111), (4, 5, 11, 5), border_radius=2)
        pygame.draw.rect(surf, (255, 209, 102), (17, 5, 11, 5), border_radius=2)
        pygame.draw.rect(surf, (6, 214, 160), (9, 12, 14, 5), border_radius=2)
        pygame.draw.circle(surf, (250, 250, 255), (16, 21), 3)
        pygame.draw.rect(surf, (86, 178, 250), (7, 26, 18, 4), border_radius=2)

    elif game_key == "maze":
        # دیوارهای هزارتو + نقطه سبز بازیکن و قرمز مقصد
        pygame.draw.rect(surf, (100, 128, 188), (4, 4, 24, 24), width=2)
        pygame.draw.line(surf, (100, 128, 188), (12, 4), (12, 20), 2)
        pygame.draw.line(surf, (100, 128, 188), (20, 12), (20, 28), 2)
        pygame.draw.circle(surf, (72, 224, 152), (8, 8), 3)
        pygame.draw.rect(surf, (244, 92, 112), (22, 22, 4, 4))

    elif game_key == "tetris":
        # قطعه T بنفش + بلوک‌های رنگی
        pygame.draw.rect(surf, (174, 108, 242), (12, 7, 8, 8), border_radius=2)
        pygame.draw.rect(surf, (174, 108, 242), (4, 15, 8, 8), border_radius=2)
        pygame.draw.rect(surf, (174, 108, 242), (12, 15, 8, 8), border_radius=2)
        pygame.draw.rect(surf, (174, 108, 242), (20, 15, 8, 8), border_radius=2)
        pygame.draw.rect(surf, (56, 208, 238), (4, 24, 24, 4), border_radius=1)

    elif game_key == "pacman":
        # پک‌من زرد با دهان باز + نقطه
        pygame.draw.circle(surf, (255, 214, 48), (14, 16), 10)
        pygame.draw.polygon(surf, (24, 30, 46), [(14, 16), (25, 10), (25, 22)])
        pygame.draw.circle(surf, (248, 224, 178), (26, 16), 2)

    elif game_key == "dooz12":
        # ۳ مربع هم‌مرکز + اتصالات قطری و وسط اضلاع + دو مهره قرمز و آبی
        pygame.draw.rect(surf, (148, 166, 204), (4, 4, 24, 24), width=1)
        pygame.draw.rect(surf, (148, 166, 204), (8, 8, 16, 16), width=1)
        pygame.draw.rect(surf, (148, 166, 204), (12, 12, 8, 8), width=1)
        pygame.draw.line(surf, (148, 166, 204), (4, 4), (12, 12), 1)
        pygame.draw.line(surf, (148, 166, 204), (28, 4), (20, 12), 1)
        pygame.draw.line(surf, (148, 166, 204), (4, 28), (12, 20), 1)
        pygame.draw.line(surf, (148, 166, 204), (28, 28), (20, 20), 1)
        pygame.draw.circle(surf, (242, 86, 102), (8, 8), 3)
        pygame.draw.circle(surf, (64, 186, 242), (24, 24), 3)

    pygame.display.set_icon(surf)
