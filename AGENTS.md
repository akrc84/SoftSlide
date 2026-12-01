# Softslide – Agent Instructions

A cozy, pastel sliding tile puzzle (3×3 to 6×6) written in Python. The primary target is **Android via Kivy + Buildozer**; it also runs on desktop.

**Target audience: Gen Z and millennial women.** Keep the style soft and aesthetic (pastels, rosy/lilac UI, sparkles), the wording warm and lightly playful ("Iconic!", "Chef's kiss!", supportive messages on failure, never shaming), and new cosmetics on-trend. Avoid heavy-handed stereotypes; aim for "cozy, cute, self-care" rather than "everything pink". Avoid brand-speak slang ("slay", "ate", "main character"), copy that dates quickly ("this season's..."), jokes at the player's expense, and terms with harmful meanings (e.g. "love bomb").

## Files
- `main.py` – **the game** (Kivy). UI and game logic go here. Buildozer requires this filename.
- `solver.py` – pure-Python hint solver (no Kivy). `solve(board, n)` returns the cells to slide into the blank; it places the top row, then the left column, shrinking to a 3×3 corner, using small weighted-A* searches. Not optimal, but solves 6×6 in ~0.1 s.
- `pictures.py` – procedural images for Picture mode (`PICTURES` maps names to pixel-function factories; `rows()`/`render()` produce `SIZE`×`SIZE` RGBA bytes, row 0 at top). `SIZE` = 360 so 3–6 tiles slice evenly.
- `assets/icon.png` – 512×512 app icon, also used as the presplash. Generated once with Pillow; Pillow is **not** an app dependency.
- `buildozer.spec` – Android packaging config (portrait, arm64-v8a + armeabi-v7a, minapi 24, `requirements = python3,kivy`).
- `.github/workflows/android.yml` – CI build of a debug APK on `ubuntu-24.04`; uploads `bin/*.apk` as an artifact.
- `.vscode/launch.json` – run configs: normal and debug mode.
- `README.md` – short overview for the owner. `AGENTS.md` – this file.

## Architecture of `main.py`
- Layout is designed on a fixed **480×690 design canvas with y pointing down** (constants `DW`, `DH`, `BOARD_*`, `PAD`, `GAP`). `PuzzleGame.on_resize` computes scale `u` and offsets `ox`/`oy` to fit any screen; convert with `pt()` (design → screen) and `to_design()` (screen → design). Always draw through these helpers so phone layouts keep working.
- Seven stacked layer widgets, drawn in order: `bg` (background, HUD, buttons, slots), `tile_layer` (`Tile` widgets), `fx` (win-effect particles), `overlay` (win/lose panel), `store` (the shared modal layer), `popup` (daily-reward modal), `toast_layer` (achievement/info banners).
- `rebuild()` clears every layer and redraws everything from state (`grid`, `n`, `mode`, `picture`, `celebrated`, `overlay_visible`, `modal`, `equipped`, `hint_value`). It runs on resize, on new game and when a cosmetic is equipped. Keep all visual state derivable from game state so rebuilds stay correct. `redraw_modal()`, `redraw_overlay()`, `redraw_popup()` and `redraw_toast()` redraw a single layer.
- Modals: `self.modal` is `None`, `"store"`, `"modes"` or `"awards"`. `draw_modal()` draws the shared frame, title and Close button, then calls `draw_store` / `draw_modes` / `draw_awards`. Their buttons go in `modal_buttons`.
- Smooth rendering: 4× MSAA is set via `Config` (Kivy's max; it falls back automatically). Draw rounded shapes with `rounded()` / `rrect()` so corner segments scale with size. Modals, popup, overlay and toasts appear via `fade_in()` / `fade_out()`; tiles ripple in on `new_game()`. The coin counter and XP bar ease toward their values in `step_counters()`, so update `self.coins`/`self.xp` and call `update_hud()` instead of setting their labels directly.
- Colors: interface colors come from the `UI` palette dict (rose `primary`, `lilac`, `mint`, `peach`, `gold`, text and panel shades). Use `UI[...]` instead of new hard-coded hex values; theme-specific colors (board panel, border, slots) come from the equipped `bg` item. Copy lives in `TITLE`, `MODES`, `WIN_WORDS` (random per win) and `AFFIRMATIONS` (one per day in the daily-treat popup).
- Picture images are rendered a few rows per frame on the UI thread (`prerender_step`, ~4 ms/frame budget, starting 1.5 s after launch). **Don't move CPU-heavy pure-Python work to a thread**: the GIL starves the UI (frames stalled for ~3 s in testing). `pictures.rows(name)` yields rows; `pictures.render(name)` renders synchronously as a fallback.
- Game logic: `grid` (0 = blank), `blank`, `slide()` (moves a whole row/column segment toward the blank and returns the tile count), `shuffle(rnd)` (random walk from the solved state, so boards are always solvable), `try_move()`, `win()`, `lose(msg)`, `is_solved()`.
- Scheduled `ClockEvent`s that must not survive a new game go in `self.events`; `reset_state()` cancels them.
- Saved as JSON in `App.user_data_dir/save.json` (writable on Android): `best` (per size), `coins`, `owned`, `equipped`, `last_claim`, `daily_done`, `achievements`, `mode`, `n` and the `PROGRESS` ints (`level`, `xp`, `wins`, `streak`, `daily_streak`, `daily_count`, `daily_moves`). `load_save()` validates everything and falls back to defaults, so unknown or removed ids are safe. To add a persisted int, add it to `PROGRESS`.
- Input: `on_touch_up` handles tap vs. swipe (threshold `30 * u`); desktop keys go through `Window.bind(on_keyboard=...)`. Return `False` for unhandled keys so the Android back button (key 27) still works. Modals take priority in `button_at()`: popup > modal > main buttons. Key 27 claims the daily reward / closes the modal. Keys: arrows/WASD, N/R new game, H hint, 3–6 size.
- **Debug mode**: `python main.py --debug` (or `SLIDE_DEBUG=1`). `--debug` is stripped from `sys.argv` before Kivy parses it. Uses `save_debug.json` and tops coins up to `DEBUG_COINS` (10000) on launch; shows a red DEBUG tag.

## Modes, hints & achievements
- `MODES`: `classic`, `daily` (4×4 board seeded by today's date; first solve each day pays `DAILY_CHALLENGE_BONUS`, best kept in `daily_moves`), `picture` (tiles show slices of a `pictures.py` image via `picture_tiles()`, cached per picture+size), `timed` (`TIME_LIMIT[n]`, checked in `tick()`), `moves` (`MOVE_LIMIT[n]`, checked in `try_move()`). `MODE_MULT` boosts coins for timed/moves. Losing resets the streak.
- Hints: `hint()` costs `HINT_COST` coins, runs `solver.solve` on a background thread and applies the result via `Clock.schedule_once` (results are dropped if `game_id` or the board changed). The plan is cached; `track_plan()` advances it when the player follows the glowing tile (`Tile.set_hint`).
- `ACHIEVEMENTS`: list of dicts with `id`, `name`, `desc` (≤28 chars), `reward`, `test(game)`. `check_achievements()` runs after every win and purchase, pays the reward and shows a toast. The awards screen fits 16 (2 columns × 8 rows); add paging before adding more.

## Engagement features
- **Stars**: 1–3 per solve from `STAR_MOVES[n]` (max moves for 3 and 2 stars); `STAR_MULT` multiplies the coin reward. Stars are revealed one by one in the win panel (`reveal_star` events).
- **Win streak**: +`STREAK_STEP` coins per consecutive solve, capped at `STREAK_CAP`. `new_game()` resets it only if the board was started but not solved.
- **XP / levels**: each solve gives `10 * n * stars` XP; `xp_needed(level)` sets the curve; a level-up pays `25 * new_level` coins. The level bar replaces the hint line once `wins > 0` and is updated in `update_hud()`.
- **Daily reward**: `check_daily()` runs at start and on Android resume; consecutive days follow the `DAILY` table (cycles after 7). Claiming triggers a coin fountain.
- Keep these fair: no real-money purchases, no penalties beyond losing a streak.

## Store & cosmetics
- Coins are earned per solve: `REWARD[n]` × star multiplier × streak bonus × mode multiplier, + `NEW_BEST_BONUS`, plus daily-challenge, level-up, achievement and daily-login rewards. Hints cost coins. There are no real-money purchases; adding them would need Google Play Billing.
- The catalogue is the `SHOP` dict with categories `tiles`, `bg` and `fx`. The **first item of each category is the free default** (`DEFAULTS`); every price-0 item is owned automatically. Every item needs `id`, `name`, `tag` (tagline, ~34 chars max to fit the row), `price`, optional `level` (locked until the player reaches it), plus category fields:
  - `tiles`: `hue` (start, end across tiles 1..N), `grad` [(t, sat, val)...] top→bottom, optional `radius` (fraction of size; 0.5 = circle), `text` (`light`/`dark`/`neon`), `style` (`gloss`/`metal`/`bubble`/`neon`), `tint` (0 = grey text/shadows). Rendered by `Tile`.
  - `bg`: `stops` (hex, top→bottom), `star`, optional `star_alpha`/`star_scale`/`petal`, and `panel`/`border`/`slot` colors used by the board and HUD cards.
  - `fx`: `swatch` + `pattern` (`scatter`/`coins`/`ring`/`wings`) for the store preview; the effect itself is an `effect_<id>` method registered in `celebrate()`. Particles go through `spawn()` (shapes `quad`/`coin`/`dot`/`wing`, optional `life` fades out dots).
- The store pages automatically: `STORE_ROWS` (6) rows per page with `<` / `>` buttons.

## Gotchas
- Kivy `Texture.blit_buffer`: **row 0 renders at the top** of `Rectangle`/`RoundedRectangle`. `vgradient()` relies on this.
- Default Roboto font: avoid glyphs outside Latin-1/General Punctuation (e.g. ★ does not render). A rounded font (e.g. Nunito, OFL) would suit the style, but the dev machine has no internet access for downloading one; don't bundle Windows system fonts (not redistributable).
- `kivy.config.Config.set(...)` must run before importing `kivy.core.window`, which is why the imports have `# noqa: E402`.
- No new runtime dependencies without adding them to `requirements` in `buildozer.spec`; pure-Python packages are fine, but C-extension ones need a python-for-android recipe.

## Local environment (this machine)
- Windows. Use `python` (Anaconda 3.11 at `C:\Python`); Kivy 2.3.2 is installed in its user site.
- **Group policy blocks executables in venvs**, so don't create `.venv`.
- An APK **cannot be built locally**: WSL needs `wsl --update` (admin) and the Docker daemon isn't running. Build through GitHub Actions or ask the user to enable WSL/Docker. Never try to bypass the policy.

## Testing
- Run: `python main.py` (desktop window, 480×690), or `python main.py --debug`.
- For automated visual checks, write a throwaway script in `%TEMP%` that imports `main`, drives `SlidePuzzleApp` with `Clock.schedule_once` steps, and captures with `app.root.export_to_png(path)`. **Don't use `Window.screenshot`**: with MSAA on it returns stale frames, and OS-level grabs can capture other windows. Newly created labels render their text one frame later and fades take ~0.2 s, so wait ~0.5 s after opening a modal or starting a game before capturing. Simulate phones with `Window.size = (400, 860)`.
- Call game methods directly (`try_move`, `move_dir`, `on_keyboard`, `play_mode`, `open_modal`, `hint`, `on_touch_down/up` with a `SimpleNamespace(x, y, ox, oy, pos)` touch). `solver.solve(game.flat(), game.n)` gives a move list to win any board quickly; test `solver.py` on its own without Kivy.
- Delete temp scripts/screenshots and `%APPDATA%\slidepuzzle` (test save data) afterwards. A fresh save always opens the daily-reward popup first; claim it (`claim_daily()`) before driving the game.

## Before publishing
- Change `package.domain` in `buildozer.spec` from `org.example`.
- The Play Store needs a signed release build (`buildozer android release`, AAB) and a current target API (set `android.api`; newer APIs may require the python-for-android `develop` branch – see the Buildozer install docs).

## To-do (open issues from the security review)
- **Editing the save:** anyone can edit `save.json` to give themselves coins. This doesn't matter while there are no real-money purchases. If purchases are added, they must be verified on a server (a local checksum/HMAC only deters casual edits, because the key ships inside the APK).
- **Damaged saves:** `load_save()` uses one `try` for every field, so a single invalid value resets the whole save to defaults. Validate each field on its own, keep the valid ones and default only the invalid ones. Test with damaged-save cases.
- **Picture mode in the first ~12 s:** if a picture isn't cached by `prerender_step` yet, `picture_tiles()` falls back to a synchronous `pictures.render(name)`, which stalls the UI for ~0.6 s. Fix by giving the needed picture priority in the frame-budgeted prerender and showing the tiles when it's ready, or by picking a picture that's already cached. Don't move the rendering to a thread (GIL, see above).
- **Build dependencies:** `.github/workflows/android.yml` installs floating versions. Pin exact versions for reproducible builds, e.g. `buildozer==1.6.0` (requires `cython<3.0`), `cython==0.29.34`, a fixed `setuptools`, and optionally `kivy==2.3.2` in `buildozer.spec` `requirements` plus a fixed `p4a.branch`/tag. Consider pinning GitHub Actions to commit SHAs. Don't fetch full PyPI JSON pages to look up versions; they're huge.
