# Softslide – Agent Instructions

A cozy, pastel sliding tile puzzle (3×3 to 6×6) written in Python. The primary target is **Android via Kivy + Buildozer**; it also runs on desktop.

**Target audience: Gen Z and millennial women.** Keep the style soft and aesthetic (pastels, rosy/lilac UI, sparkles), the wording warm and lightly playful ("Iconic!", "Chef's kiss!", supportive messages on failure, never shaming), and new cosmetics on-trend. Avoid heavy-handed stereotypes; aim for "cozy, cute, self-care" rather than "everything pink". Avoid brand-speak slang ("slay", "ate", "main character"), copy that dates quickly ("this season's..."), jokes at the player's expense, and terms with harmful meanings (e.g. "love bomb").

## Files
- `main.py` – **the game** (Kivy). UI and game logic go here. Buildozer requires this filename.
- `solver.py` – pure-Python hint solver (no Kivy). `solve(board, n)` returns the cells to slide into the blank; it places the top row, then the left column, shrinking to a 3×3 corner, using small weighted-A* searches. Not optimal, but solves 6×6 in ~0.1 s.
- `pictures.py` – procedural images for Picture mode (`PICTURES` maps names to pixel-function factories; `rows()`/`render()` produce `SIZE`×`SIZE` RGBA bytes, row 0 at top). `SIZE` = 360 so 3–6 tiles slice evenly. Both take an optional size for gallery thumbnails; pixel functions get `x`/`y` in full-size units.
- `daily.py` – the Daily Puzzle board: `board(date)` (seeded random walk) and `number(date)` for the share text. **Never change the algorithm**: players on different versions would get different boards. `tests/test_daily.py` pins known boards and runs in CI before the APK build (`python -m unittest discover tests`).
- `device.py` – device features with Android implementations (pyjnius) and desktop fallbacks: `Sounds` (preloads `assets/sounds/*.wav`), `vibrate()`, `share_text()` (share sheet / clipboard), `pick_photo()` (Android `ACTION_GET_CONTENT` + EXIF-aware crop to ≤720 px JPEG; desktop tkinter file dialog + copy). Everything fails soft. No Kivy widgets here.
- `tools/make_sounds.py` – generates the sound effects (stdlib synth, nothing to license) into `assets/sounds/`. Excluded from the APK.
- `assets/icon.png` – 512×512 app icon, also used as the presplash. Generated once with Pillow; Pillow is **not** an app dependency.
- `buildozer.spec` – Android packaging config (portrait, arm64-v8a + armeabi-v7a, minapi 24, `requirements = python3,kivy`).
- `.github/workflows/android.yml` – CI build of a debug APK on `ubuntu-24.04`; uploads `bin/*.apk` as an artifact. Pip packages are pinned to exact versions and actions to commit SHAs (tag in a comment); `buildozer.spec` pins python-for-android to a `develop` commit (`p4a.branch` + `p4a.commit`; the last release can't build the app, see the comment there), which also fixes the Kivy/Python versions. Bump these deliberately.
- `.vscode/launch.json` – run configs: normal and debug mode.
- `README.md` – short overview for the owner. `AGENTS.md` – this file.

## Architecture of `main.py`
- Layout is designed on a fixed **480×690 design canvas with y pointing down** (constants `DW`, `DH`, `BOARD_*`, `PAD`, `GAP`). `PuzzleGame.on_resize` computes scale `u` and offsets `ox`/`oy` to fit any screen; convert with `pt()` (design → screen) and `to_design()` (screen → design). Always draw through these helpers so phone layouts keep working.
- Seven stacked layer widgets, drawn in order: `bg` (background, HUD, buttons, slots), `tile_layer` (`Tile` widgets), `fx` (win-effect particles), `overlay` (win/lose panel), `store` (the shared modal layer), `popup` (daily-reward modal), `toast_layer` (achievement/info banners).
- `rebuild()` clears every layer and redraws everything from state (`grid`, `n`, `mode`, `picture`, `celebrated`, `overlay_visible`, `modal`, `equipped`, `hint_value`). It runs on resize, on new game and when a cosmetic is equipped. Keep all visual state derivable from game state so rebuilds stay correct. `redraw_modal()`, `redraw_overlay()`, `redraw_popup()` and `redraw_toast()` redraw a single layer.
- Modals: `self.modal` is `None`, `"store"`, `"modes"`, `"awards"` or `"gallery"`. `draw_modal()` draws the shared frame, title and Close button, then calls `draw_store` / `draw_modes` / `draw_awards` / `draw_gallery`. Their buttons go in `modal_buttons`. `open_modal()` resets the menu board size; `switch_modal()` (Modes → Gallery) keeps it. The win panel's Share button lives in `overlay_buttons`.
- Sound & haptics: call `self.feedback(event)` (keys of `FEEDBACK`: sound name + optional vibration). Every button press plays `tap` via `press()`. Toggles (`sound_on`, `haptics_on`) are in the Modes modal; Haptics only shows on Android. `KIVY_AUDIO=sdl2` is set before Kivy loads.
- Smooth rendering: 4× MSAA is set via `Config` (Kivy's max; it falls back automatically). Draw rounded shapes with `rounded()` / `rrect()` so corner segments scale with size. Modals, popup, overlay and toasts appear via `fade_in()` / `fade_out()`; tiles ripple in on `new_game()`. The coin counter and XP bar ease toward their values in `step_counters()`, so update `self.coins`/`self.xp` and call `update_hud()` instead of setting their labels directly.
- Colors: interface colors come from the `UI` palette dict (rose `primary`, `lilac`, `mint`, `peach`, `gold`, text and panel shades). Use `UI[...]` instead of new hard-coded hex values; theme-specific colors (board panel, border, slots) come from the equipped `bg` item. Copy lives in `TITLE`, `MODES`, `WIN_WORDS` (random per win) and `AFFIRMATIONS` (one per day in the daily-treat popup).
- Picture images are rendered a few rows per frame on the UI thread (`prerender_step`, ~4 ms/frame budget, starting 1.5 s after launch). The picture on the board jumps the queue with an ~8 ms budget; partial renders are kept per picture in `render_jobs`. Until it's ready, `picture_tiles()` returns `None`, the board shows normal number tiles, and `draw_tiles()` swaps in the picture tiles once it finishes. `reset_state()` prefers already-rendered pictures. **Don't move CPU-heavy pure-Python work to a thread**: the GIL starves the UI (frames stalled for ~3 s in testing). `pictures.rows(name)` yields rows; `pictures.render(name)` renders synchronously (tests only; never call it on the UI thread).
- Game logic: `grid` (0 = blank), `blank`, `slide()` (moves a whole row/column segment toward the blank and returns the tile count), `shuffle(rnd)` (random walk from the solved state, so boards are always solvable), `try_move()`, `win()`, `lose(msg)`, `is_solved()`.
- Scheduled `ClockEvent`s that must not survive a new game go in `self.events`; `reset_state()` cancels them.
- Saved as JSON in `App.user_data_dir/save.json` (writable on Android): `best` (per size), `coins`, `owned`, `equipped`, `last_claim`, `daily_done`, `achievements`, `mode`, `n`, `pictures` (owned), `gallery` (solved), `picture_choice` (a picture id, `"photo"` or `"random"`), `photo` (file name of the saved photo in the data folder, `photo-*`), `sound`, `haptics` and the `PROGRESS` ints (`level`, `xp`, `wins`, `streak`, `daily_streak`, `daily_count`, `daily_moves`). `load_save()` validates each field (and each list/dict entry) on its own, so a bad value resets only that value, and unknown or removed ids are safe. To add a persisted int, add it to `PROGRESS`.
- Input: `on_touch_up` handles tap vs. swipe (threshold `30 * u`); desktop keys go through `Window.bind(on_keyboard=...)`. Return `False` for unhandled keys so the Android back button (key 27) still works. Modals take priority in `button_at()`: popup > modal > overlay buttons + main buttons. Key 27 claims the daily reward / closes the modal. Keys: arrows/WASD, N/R new game, H hint, 3–6 size.
- **Debug mode**: `python main.py --debug` (or `SLIDE_DEBUG=1`). `--debug` is stripped from `sys.argv` before Kivy parses it. Uses `save_debug.json` and tops coins up to `DEBUG_COINS` (10000) on launch; shows a red DEBUG tag.

## Modes, hints & achievements
- `MODES`: `classic`, `daily` (4×4 board from `daily.board()` for the local date; `board_date` is set when the board is dealt, and the win, share number and best all use it, so a board solved after midnight still counts for the day it was dealt; first solve each day pays `DAILY_CHALLENGE_BONUS`, best kept in `daily_moves`), `picture` (tiles show slices of a `pictures.py` image or the player's photo via `picture_tiles()`, cached per picture+size; chosen in the gallery), `timed` (`TIME_LIMIT[n]`, checked in `tick()`), `moves` (`MOVE_LIMIT[n]`, checked in `try_move()`). `MODE_MULT` boosts coins for timed/moves. Losing resets the streak.
- Hints: `hint()` costs `HINT_COST` coins, runs `solver.solve` on a background thread and applies the result via `Clock.schedule_once` (results are dropped if `game_id` or the board changed). The plan is cached; `track_plan()` advances it when the player follows the glowing tile (`Tile.set_hint`).
- `ACHIEVEMENTS`: list of dicts with `id`, `name`, `desc` (≤28 chars), `reward`, `test(game)`. `check_achievements()` runs after every win and purchase, pays the reward and shows a toast. The awards screen fits 16 (2 columns × 8 rows); add paging before adding more.

## Engagement features
- **Gallery** (Modes → Picture → Pick): cards for the player's photo, "Surprise" (random owned picture) and every `GALLERY` picture. `GALLERY` holds name/price/level per `PICTURES` id; price-0 pictures are owned from the start, the rest are bought with coins (`buy_picture`). The first solve of each picture adds it to `gallery` and pays `PICTURE_BONUS`. Only owned pictures are fully prerendered; thumbnails (`THUMB` px) render for all.
- **Own photo**: `pick_photo()` → `photo_picked()` → `load_photo()`, which draws the photo's center square into a `PHOTO_PX` `Fbo` and keeps the RGBA rows in `picture_cache["photo"]`, so it slices like a generated picture. Old `photo-*` files are removed once a new one loads.
- **Daily share**: the Daily win panel has a Share button; `share_text()` builds "Softslide Daily #N" (numbered from `SHARE_EPOCH`) with ★/☆, moves and time. Set `SHARE_URL` once there's a store link.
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
- `RoundedRectangle` **ignores texture regions** (`get_region()`): it maps the whole parent texture, distorted. Give each tile its own texture (blit bytes), as `picture_tiles()` does.
- pyjnius strings: keep shared text to BMP characters (★ is fine, emoji are not).
- Android features in `device.py` can only be tested on a device/APK build; desktop runs exercise the fallbacks.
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
- Package name is `io.github.akrc84.softslide` (`package.domain` + `package.name` in `buildozer.spec`). **Never change it**: Play ties the app to it, and `SHARE_URL` in `main.py` and `docs/` link to it.
- Releases: `store/RELEASE.md` (upload key, GitHub secrets, version bump, tag `v*` → signed AAB). Store listing, privacy policy, data safety and content rating answers: `store/LISTING.md`. Privacy policy page: `docs/privacy.html` (GitHub Pages from `main` `/docs`); update it if the app ever collects or sends data.
- Target API 36 and NDK 28c are set for Play's target-API and 16 KB page-size rules; CI runs `tools/check_16kb.sh` on every build.
- Store art: `python tools/make_store_art.py` regenerates `store/screenshots/` and `store/feature-graphic.png` from the real game.

## To-do (open issues from the security review)
- **Editing the save:** anyone can edit `save.json` to give themselves coins. This doesn't matter while there are no real-money purchases. If purchases are added, they must be verified on a server (a local checksum/HMAC only deters casual edits, because the key ships inside the APK).
