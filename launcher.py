"""
منوی اجرای سریع ۷ بازی آموزشی پایتون + منوی آمار و جدول رنکینگ (Launcher)
==========================================================================
با اجرای این فایل می‌توانید:
- هر کدام از ۷ بازی مجموعه را با زدن شماره آن اجرا کنید.
- با گزینه [8] منوی آمار، تعداد بازی‌ها، برد/باخت و ۵ رنک برتر هر بازی را ببینید.
- با گزینه [9] آمار ذخیره‌شده در stats.json را ریست کنید.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
from shared.game_utils import load_stats, reset_all_stats  # noqa: E402

GAMES: list[tuple[str, str, str, str]] = [
    ("1", "tic_tac_toe", "Tic-Tac-Toe (2P + Minimax AI)", "01_tic_tac_toe/main.py"),
    ("2", "snake", "Snake (Fruits, 2x/3x Bonus & Parasite)", "02_snake/main.py"),
    ("3", "breakout", "Breakout (6 Levels, 6 Buffs + 6 Penalties)", "03_breakout/main.py"),
    ("4", "maze", "Adventure Maze (Key, Guards, Fog & BFS)", "04_maze/main.py"),
    ("5", "tetris", "Tetris (Matrix Rotation + 7-Bag)", "05_tetris/main.py"),
    ("6", "pacman", "Pac-Man (Tilemap + Ghost FSM)", "06_pacman/main.py"),
    ("7", "dooz12", "Twelve Men's Morris / Dooz 12 (Graph + AI)", "07_twelve_mens_morris/main.py"),
]


def check_pygame() -> bool:
    """بررسی نصب بودن کتابخانه pygame قبل از اجرای یک بازی."""
    if importlib.util.find_spec("pygame") is None:
        print("\n[!] Library 'pygame' is not installed yet.")
        print("    Please run:  pip install -r requirements.txt\n")
        return False
    return True


def show_stats_menu() -> None:
    """نمایش کامل منوی آمار و جدول ۵ رنک برتر برای همه ۷ بازی."""
    stats = load_stats()
    print("\n" + "=" * 66)
    print("              STATISTICS & TOP-5 RANKINGS (stats.json)")
    print("=" * 66)

    if not stats:
        print("  No games recorded yet. Play any game to start tracking ranks!")
        print("=" * 66)
        input("Press Enter to return to main menu...")
        return

    for _, key, title, _ in GAMES:
        entry = stats.get(key)
        if not entry:
            continue
        unit = "s" if key == "maze" else " pts"
        best = f"{entry['best_score']}{unit}" if entry.get("best_score") is not None else "-"
        print(f"\n  * {title}")
        print(
            f"    Played: {entry['games_played']}  |  Wins: {entry['wins']}  |  "
            f"Losses: {entry['losses']}  |  Best: {best}"
        )
        rankings = entry.get("rankings", [])
        if rankings:
            print("    Top Ranks:")
            for idx, r in enumerate(rankings, start=1):
                detail = f" ({r['detail']})" if r.get("detail") else ""
                print(f"      #{idx}  {r['score']}{unit}{detail}  -  {r['date']}")

    print("\n" + "=" * 66)
    input("Press Enter to return to main menu...")


def main() -> None:
    while True:
        print("\n" + "=" * 62)
        print("       Python Educational Games Collection (7 Games)")
        print("=" * 62)
        for num, _, title, _ in GAMES:
            print(f"  [{num}] {title}")
        print("-" * 62)
        print("  [8] Statistics & Top-5 Rankings")
        print("  [9] Reset All Statistics")
        print("  [0] Exit")
        print("=" * 62)

        choice = input("Select an option (0-9): ").strip()
        if choice == "0":
            print("Goodbye!")
            break
        if choice == "8":
            show_stats_menu()
            continue
        if choice == "9":
            confirm = input("Reset all saved stats and rankings? (y/N): ").strip().lower()
            if confirm == "y":
                reset_all_stats()
                print("All statistics cleared.")
            continue

        selected = next((g for g in GAMES if g[0] == choice), None)
        if selected is None:
            print("Invalid choice. Please enter a number from 0 to 9.")
            continue

        if not check_pygame():
            continue

        game_path = BASE_DIR / selected[3]
        print(f"\nLaunching {selected[2]} ...")
        subprocess.run([sys.executable, str(game_path)], check=False)


if __name__ == "__main__":
    main()
