"""Generate Google Play store art from the real game: phone screenshots and the feature graphic.

Run from the project root:  python tools/make_store_art.py
Writes store/screenshots/*.png (1080x1920) and store/feature-graphic.png (1024x500).
Uses a throwaway save, so your own progress is untouched.
"""
import os
import random
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "store")
sys.path.insert(0, ROOT)
sys.argv = sys.argv[:1]
os.environ["KIVY_NO_ARGS"] = "1"

import main  # noqa: E402
import solver  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.graphics import Color, Ellipse, Rectangle  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402
from kivy.utils import get_color_from_hex as hx  # noqa: E402

PHONE = (540, 960)  # captured at 2x -> 1080x1920 (9:16)
TMP = tempfile.mkdtemp()


class ArtApp(main.SlidePuzzleApp):
    def build(self):
        Window.size = PHONE
        Window.clearcolor = hx(main.UI["bg"])
        return main.PuzzleGame(os.path.join(TMP, "save.json"))


app = ArtApp()
steps = []


def step(delay):
    def deco(fn):
        steps.append((delay, fn))
        return fn
    return deco


def shot(name):
    os.makedirs(os.path.join(OUT, "screenshots"), exist_ok=True)
    app.root.export_to_png(os.path.join(OUT, "screenshots", name), scale=2)
    print("wrote", name, flush=True)


def lived_in(g):
    """A player a few days in: some coins, levels, wins and unlocks."""
    g.tutorial_done, g.guide_left = True, 0
    g.claim_daily()
    g.toasts.clear()
    g.coins, g.coins_shown = 840, 840.0
    g.level, g.lvl_shown, g.xp, g.wins, g.streak = 4, 4, 120, 23, 3
    g.frac_shown = g.xp / main.xp_needed(g.level)
    g.owned |= {"strawberry", "matcha", "bubble", "cherry", "lavender", "butterflies"}
    g.owned_pictures |= {"moon", "kitty"}
    g.gallery |= {"sunset_sea", "rainbow", "smiley", "moon"}
    g.unlocked |= {"first", "stars", "streak5", "daily1", "picture"}


def play_partway(g, fraction):
    plan = solver.solve(g.flat(), g.n)
    for cell in plan[:int(len(plan) * fraction)]:
        g.try_move(*divmod(cell, g.n))


@step(1.0)
def s_board(g):
    lived_in(g)
    g.sound_on = False
    g.menu_n = 4
    g.play_mode("classic")
    random.seed(3)


@step(0.8)
def s_board_shot(g):
    play_partway(g, 0.35)
    g.elapsed = 47


@step(0.6)
def s1(g):
    shot("1_board.png")
    g.menu_n = 4
    g.play_picture("kitty")


@step(1.5)
def s_picture(g):
    play_partway(g, 0.8)
    g.elapsed = 95


@step(0.6)
def s2(g):
    shot("2_picture.png")
    g.equipped.update(tiles="strawberry", bg="cherry", fx="butterflies")
    g.menu_n = 3
    g.play_mode("classic")


@step(0.8)
def s_win(g):
    g.elapsed = 18
    play_partway(g, 1.0)


@step(2.6)
def s3(g):
    shot("3_win.png")
    g.equipped.update(tiles="pastel", bg="dusk", fx="confetti")
    g.overlay_visible = False
    g.rebuild()
    g.open_modal("gallery")


@step(0.8)
def s4(g):
    shot("4_gallery.png")
    g.close_modal()


@step(0.4)
def s_store(g):
    g.store_tab = "tiles"
    g.open_modal("store")


@step(0.8)
def s5(g):
    shot("5_store.png")
    g.close_modal()


@step(0.4)
def s_daily(g):
    g.equipped.update(bg="lavender")
    g.play_mode("daily")


@step(0.8)
def s_daily_solve(g):
    g.elapsed = 141
    play_partway(g, 1.0)


@step(2.6)
def s6(g):
    shot("6_daily.png")
    feature_graphic(g)


def feature_graphic(g):
    w, h = 1024, 500
    art = Widget(size=(w, h), pos=(0, 0))
    theme = main.ITEMS["dusk"]
    with art.canvas:
        Color(1, 1, 1, 1)
        Rectangle(size=(w, h), texture=main.vgradient(main.even_stops(theme["stops"]), rows=256))
        rnd = random.Random(11)
        for _ in range(90):
            s = rnd.choice((2, 3, 3, 4, 5))
            Color(*hx(theme["star"])[:3], rnd.uniform(0.35, 0.9))
            Ellipse(pos=(rnd.uniform(0, w), rnd.uniform(0, h)), size=(s, s))
    # Board panel with an almost-solved 3x3 board on the right.
    bx, by, bs, pad, gap = 600, 60, 380, 16, 12
    cell = (bs - 2 * pad - 2 * gap) / 3
    with art.canvas:
        Color(*hx(main.UI["shadow_soft"]))
        main.rounded(26, pos=(bx - 4, by - 10), size=(bs + 8, bs + 8))
        Color(*hx(theme["border"]))
        main.rounded(26, pos=(bx - 3, by - 3), size=(bs + 6, bs + 6))
        Color(*hx(theme["panel"]))
        main.rounded(24, pos=(bx, by), size=(bs, bs))
        Color(*hx(theme["slot"]))
        for i in range(9):
            r, c = divmod(i, 3)
            main.rounded(cell * 0.18, pos=(bx + pad + c * (cell + gap), by + bs - pad - (r + 1) * cell - r * gap),
                         size=(cell, cell))
    skin = main.ITEMS["pastel"]
    layout = [1, 2, 3, 4, 5, 6, 7, 0, 8]  # one slide from solved
    for i, v in enumerate(layout):
        if v:
            r, c = divmod(i, 3)
            art.add_widget(main.Tile(v, (v - 1) / 8, skin, cell, 1.6,
                                     pos=(bx + pad + c * (cell + gap), by + bs - pad - (r + 1) * cell - r * gap)))
    for text, size, color, y in (("softslide", 112, main.UI["title"], 290),
                                 ("Cozy sliding puzzles", 38, main.UI["text"], 190),
                                 ("No ads. No pressure. Just calm little wins.", 24, main.UI["text_soft"], 140)):
        if size > 100:
            shadow = Label(text=text, font_size=size, bold=True, color=hx(main.UI["title_shadow"]),
                           font_name=main.TITLE_FONT)
            shadow.texture_update()
            shadow.size = shadow.texture_size
            shadow.pos = (64 + 4, y - 5)
            art.add_widget(shadow)
        lbl = Label(text=text, font_size=size, bold=size > 30, color=hx(color),
                    font_name=main.TITLE_FONT if size > 100 else "Roboto")
        lbl.texture_update()
        lbl.size = lbl.texture_size
        lbl.pos = (64, y)
        art.add_widget(lbl)
    g.add_widget(art)  # attach so the labels render, then capture just this widget

    def capture(dt):
        art.export_to_png(os.path.join(OUT, "feature-graphic.png"))
        g.remove_widget(art)
        print("wrote feature-graphic.png", flush=True)
        app.stop()
    Clock.schedule_once(capture, 0.5)


def run(i=0):
    if i < len(steps):
        delay, fn = steps[i]

        def go(dt):
            fn(app.root)
            run(i + 1)
        Clock.schedule_once(go, delay)


Clock.schedule_once(lambda dt: run(), 0)
app.run()
