# Softslide

A cozy, pastel sliding tile puzzle for Android and desktop, written in Python with Kivy. Slide the tiles into order (1, 2, 3, …) with the empty space in the bottom-right corner.

**Audience:** Gen Z and millennial women. Soft "berry dusk" palette, pastel tiles, friendly copy ("Iconic!", "Chef's kiss!"), daily affirmations, no pressure in the default Chill mode, and trendy cosmetics (Matcha Latte, Butter Yellow, Y2K Chrome, Butterflies).

## Features
- **Board sizes**: 3×3 to 6×6. Every shuffle is solvable.
- **Modes**: Chill, Daily Puzzle (same board for everyone each day), Picture (rebuild a dreamy image: retro rainbow, smiley, sunset, rings, planet), Time Rush and Move Limit (1.5× coins).
- **Hints**: shows the next tile to move (costs 10 coins).
- **Controls**: tap or drag a tile (it moves together with any tiles between it and the gap), or use arrow keys/WASD on desktop.
- **Stats**: moves, timer, best score per size, coin balance.
- **Stars**: 1–3 stars per solve based on move count; more stars = more coins.
- **Win streak**: consecutive solves give up to +50% coins.
- **Levels**: earn XP per solve, level up for bonus coins and to unlock store items.
- **Achievements**: 16 goals with coin rewards.
- **Daily treat**: 7-day login calendar with growing coin rewards and a daily affirmation.
- **Store**: spend coins on 25 cosmetics (no real money); some unlock at higher levels:
  - Tiles: Strawberry Milk, Butter Yellow, Matcha Latte, Mint Condition, Sunset Strip, Neon Nights, Bubble Wrap, Midas Touch, Monochrome, Y2K Chrome, Sea Glass, Lava Lamp, Royal Velvet
  - Backgrounds: Deep Sea, Cherry Blossom, Aurora Borealis, Golden Hour, Lavender Haze, Synthwave, Midnight Forest
  - Win effects: Butterflies, Gold Rush, Fireworks Finale, Heart Burst, Snowfall
  - Free: Pastel Dream + Classic tiles, Rosy Dusk + Twilight backgrounds, Pastel Confetti
- Progress is saved automatically.

## Run on desktop
```
pip install kivy
python main.py
```
Desktop shortcuts: `N`/`R` new game, `H` hint, `3`–`6` board size, `Esc` close a menu.

**Debug mode** (for testing): `python main.py --debug`, or pick "Softslide (debug mode, 10000 coins)" in VS Code's Run and Debug panel. It uses a separate save file and starts with 10,000 coins, so your real progress isn't touched.

## Build for Android
Push to GitHub. The workflow in `.github/workflows/android.yml` builds a debug APK, which you can download from the run's **Artifacts** section. Locally, building needs Linux (WSL or Docker) and `buildozer android debug`.

Before publishing to the Play Store, change `package.domain` in `buildozer.spec` and make a signed release build.

## Files
- `main.py` – the game
- `solver.py` – puzzle solver used for hints
- `pictures.py` – the images for Picture mode (drawn in code)
- `buildozer.spec` – Android build settings
- `assets/icon.png` – app icon and splash screen
- `.vscode/launch.json` – run configs (normal and debug mode)
- `AGENTS.md` – notes for AI coding agents
