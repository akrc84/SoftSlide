"""Softslide - a pastel sliding tile puzzle for Android and desktop, built with Kivy.

Controls: tap a tile (or a whole row/column) to slide it, drag a tile toward the gap, or swipe outside the tiles.
Desktop extras: arrow keys / WASD, N or R = new game, 3-6 = board size, H = hint.
Modes: Chill, Daily Puzzle, Picture, Time Rush and Move Limit.
Solving boards earns coins to spend on cosmetics in the Store.
Star ratings, win streaks, XP levels, achievements and a daily login reward keep players coming back.

Run with --debug (or SLIDE_DEBUG=1) to use a separate save that starts with 10000 coins.
"""
import colorsys
import contextlib
import datetime
import json
import math
import os
import random
import sys
import threading
import time

# Must be stripped before Kivy parses sys.argv.
DEBUG = "--debug" in sys.argv or os.environ.get("SLIDE_DEBUG") == "1"
if "--debug" in sys.argv:
    sys.argv.remove("--debug")

# SDL2 audio plays short sound effects with low latency (also on Android); must be set before Kivy loads.
os.environ.setdefault("KIVY_AUDIO", "sdl2")

from kivy.config import Config  # noqa: E402

Config.set("graphics", "width", "480")
Config.set("graphics", "height", "690")
Config.set("input", "mouse", "mouse,multitouch_on_demand")
# Anti-aliasing; Kivy caps this at 4 and falls back to none if the device can't do it.
Config.set("graphics", "multisamples", "4")

from kivy.animation import Animation  # noqa: E402
from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.image import Image as CoreImage  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.graphics import Color, Ellipse, Fbo, Mesh, Quad, Rectangle, RoundedRectangle, SmoothLine  # noqa: E402
from kivy.graphics.texture import Texture  # noqa: E402
from kivy.properties import NumericProperty  # noqa: E402
from kivy.core.text import LabelBase  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402
from kivy.utils import get_color_from_hex as hx, platform  # noqa: E402

# Fonts (SIL Open Font License, made by tools/make_fonts.py): Nunito replaces Kivy's default Roboto for all
# text (ExtraBold for bold=True); Fredoka is the rounded title font for the logo, headings and tile numbers.
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")


def _register_fonts():
    try:
        LabelBase.register("Roboto", fn_regular=os.path.join(FONT_DIR, "Nunito-Medium.ttf"),
                           fn_bold=os.path.join(FONT_DIR, "Nunito-ExtraBold.ttf"))
        LabelBase.register("Title", fn_regular=os.path.join(FONT_DIR, "Fredoka-SemiBold.ttf"))
        return "Title"
    except Exception:  # missing font files: keep Kivy's Roboto
        return "Roboto"


TITLE_FONT = _register_fonts()

import billing  # noqa: E402
import daily  # noqa: E402
import device  # noqa: E402
import solver  # noqa: E402

# Layout is designed on a 480x690 canvas (y grows downward) and scaled to fit the screen.
DW, DH = 480, 690
BOARD_X, BOARD_Y, BOARD_SIZE = 30, 180, 420
# Tall screens (most phones): the main screen is three bands, header (y < ZONE_BOARD), board, and the button
# row (y >= ZONE_BUTTONS). Extra height goes into safe margins at the top and bottom (status bar, camera cutout,
# gesture bar) and the gaps between the bands, never inside a band. Menus and popups stay one centered block.
ZONE_BOARD, ZONE_BUTTONS = 172, 612
SAFE_TOP, SAFE_BOTTOM, MAX_GAP = 44, 40, 90
PAD, GAP = 12, 10
ANIM_TIME = 0.12
TITLE = "softslide"
# Soft "berry dusk" interface palette; theme-specific colors live in SHOP backgrounds.
UI = dict(
    primary="#e8749a", primary_hi="#f28fb0", lilac="#9d82d9", lilac_hi="#b29be3",
    mint="#4fb99a", mint_hi="#66cdb0", peach="#f29e6b", peach_hi="#f7b48a",
    gold="#e3a63c", gold_hi="#efbb5c", accent="#ffb3c8",
    title="#fff4f8", title_shadow="#3a1838", text="#fbe3ef", text_soft="#e3c3d9", text_muted="#c79fbc",
    shadow="#1a0c1f", shadow_soft="#1f0f24", panel="#2c1a35", overlay="#2e1b38",
    card="#3b2346", card_border="#6a4572", card_won="#4a2c4f", locked_text="#d2b8cc",
    tab="#4b2c56", tab_hi="#5e3a6a", disabled="#4d3a55", disabled_hi="#5d4866",
    lost="#3a1a32", lost_border="#ff8a8a", star_off="#5a3f63", star_shadow="#2a1530",
    today="#5a3a1e", preview="#24142c", bg="#2a1633",
)
CONFETTI = ["#ffafcc", "#ffd6a5", "#fdffb6", "#caffbf", "#a0c4ff", "#cdb4db", "#ffffff"]
GOLD = ["#ffd166", "#f4b400", "#ffe08a", "#e6a100"]
WIN_WORDS = ["Iconic!", "Chef's kiss!", "Gorgeous!", "Big brain!", "You did it!", "Nailed it!", "So smooth!"]
AFFIRMATIONS = [
    "You're doing amazing, keep going", "Small steps still count", "Proud of you for showing up",
    "One puzzle at a time", "Hydrate, stretch, solve puzzles", "Protect your peace (and your streak)",
    "You've got this", "Soft life, sharp mind",
]
DIRS = {"up": (1, 0), "w": (1, 0), "down": (-1, 0), "s": (-1, 0),
        "left": (0, 1), "a": (0, 1), "right": (0, -1), "d": (0, -1)}
ARROW_KEYS = {273: "up", 274: "down", 275: "right", 276: "left"}
TOUCH = platform in ("android", "ios")
SIZES = (3, 4, 5, 6)
DEBUG_COINS = 10000

# Coins earned per solved board, by size, plus a bonus for beating your best.
REWARD = {3: 10, 4: 25, 5: 60, 6: 120}
NEW_BEST_BONUS = 15
HINT_COST = 10

# Max moves for 3 and 2 stars; stars multiply the coin reward.
STAR_MOVES = {3: (40, 80), 4: (120, 240), 5: (300, 550), 6: (600, 1100)}
STAR_MULT = {1: 1.0, 2: 1.5, 3: 2.0}
# Each consecutive solve adds +10% coins, capped at +50%. Starting a new game mid-board resets it.
STREAK_STEP, STREAK_CAP = 0.1, 0.5
DAILY = [20, 30, 40, 50, 60, 80, 150]
PROGRESS = {"level": 1, "xp": 0, "wins": 0, "streak": 0, "daily_streak": 0,
            "daily_count": 0, "daily_moves": 0, "daily_time": 0, "daily_stars": 0}

MODES = {
    "classic": dict(name="Chill", tag="No timer, no pressure. Just vibes"),
    "daily": dict(name="Daily Puzzle", tag="Same 4×4 board for everyone today"),
    "picture": dict(name="Picture", tag="Dreamy pictures or your own photo"),
    "timed": dict(name="Time Rush", tag="Race the clock for 1.5x coins"),
    "moves": dict(name="Move Limit", tag="Every move counts. 1.5x coins"),
}
MODE_MULT = {"timed": 1.5, "moves": 1.5}
# Picture mode: the Preview button shows the finished picture for PREVIEW_TIME seconds; holding the board for
# PREVIEW_HOLD shows it until release. Solving with numbers off from the first move multiplies the coins.
PREVIEW_TIME, PREVIEW_HOLD = 3.0, 0.45
# First-time players: a 3x3 first board, a "how to play" card, and the best tile glowing (free) for
# the first few moves. The daily treat waits until after the first win.
GUIDED_MOVES = 3
UNLOCKS_SHOWN = 6  # thumbnails of new unlocks in the win panel after a level-up
MODES_TIP_WINS = 2  # after this many wins, point the player to the Modes menu (once)
SWIPE_TILE, SWIPE_PAGE = 30, 50  # design units a finger must travel to slide a tile / turn a page
GUIDE_MAX_N = 4  # the guide solves on the UI thread; bigger boards could stall a slow phone
NO_NUMBERS_MULT = 1.25
TIME_LIMIT = {3: 60, 4: 180, 5: 360, 6: 600}
MOVE_LIMIT = {3: 80, 4: 240, 5: 550, 6: 1100}
DAILY_CHALLENGE_BONUS = 50
# Appended to the Daily share text (matches package.domain + package.name in buildozer.spec).
SHARE_URL = "https://play.google.com/store/apps/details?id=io.github.akrc84.softslide"
BACK_EXIT_WINDOW = 2.0  # seconds: a second back press within this closes the app

# Picture gallery: display name, price and level per picture (price 0 = owned from the start).
# Solving a picture for the first time adds it to the gallery and pays PICTURE_BONUS.
# Ids are the PNG names in assets/pictures/ ("Artist_Title"): public-domain art, cropped from the
# originals in assets/Art/. The artist is the part of the id before "_".
KH, BP, OK, RE = "Katsushika Hokusai_", "Beatrix Potter_", "Ohara Koson_", "Pierre-Joseph Redoute_"
KG, EB, JW, CL = "Kate Greenaway_", "Elsa Beskow_", "Jessie Willcox Smith_", "Carl Larsson_"
GALLERY = {
    # Free from the start
    KH + "The Great Wave": dict(name="Great Wave", price=0),
    BP + "Hedgehog": dict(name="Hedgehog", price=0),
    OK + "Owl, Cherry Blossoms and Moon": dict(name="Owl & Moon", price=0),
    RE + "Cabbage Rose": dict(name="Cabbage Rose", price=0),
    KG + "The Garden Seat": dict(name="Garden Seat", price=0),
    EB + "Flower Festival": dict(name="Flower Party", price=0),
    # Level rewards: yours for free on reaching the level (never bought or saved, see available_pictures)
    RE + "Crown Imperial": dict(name="Crown Lily", price=0, level=2, reward=True),
    OK + "Pheasant on a Cherry Branch": dict(name="Pheasant", price=0, level=3, reward=True),
    RE + "Musk Rose": dict(name="Musk Rose", price=0, level=4, reward=True),
    JW + "Alice in Wonderland": dict(name="Alice", price=0, level=5, reward=True),
    EB + "Sleep Little Willow": dict(name="Willow Dream", price=0, level=6, reward=True),
    KG + "The Stick Fire": dict(name="Bonfire", price=0, level=7, reward=True),
    CL + "Name Day at the Storehouse": dict(name="Name Day", price=0, level=8, reward=True),
    BP + "Toads Tea Party": dict(name="Toad Tea", price=0, level=9, reward=True),
    RE + "White Rose": dict(name="White Rose", price=0, level=10, reward=True),
    OK + "Sumo Wrestling Toads": dict(name="Sumo Toads", price=0, level=11, reward=True),
    JW + "Little Red Riding Hood": dict(name="Riding Hood", price=0, level=12, reward=True),
    BP + "Guinea Pig at the Mirror": dict(name="Guinea Pig", price=0, level=13, reward=True),
    # Softslide Plus: the "Garden Gallery" (owned with Plus, never sold for coins)
    OK + "Irises": dict(name="Irises", price=0, plus=True),
    BP + "Bunny and Carrots": dict(name="Bunny", price=0, plus=True),
    CL + "Azalea": dict(name="Azalea", price=0, plus=True),
    JW + "Among the Poppies": dict(name="Poppies", price=0, plus=True),
    RE + "Bouquet": dict(name="Bouquet", price=0, plus=True),
    KG + "The Cherry Woman": dict(name="Cherries", price=0, plus=True),
    EB + "Christmas Gnome": dict(name="Winter Gnome", price=0, plus=True),
    OK + "Heron and Full Moon": dict(name="Moon Heron", price=0, plus=True),
}
# Artists for the win-panel credit and the Credits screen: id prefix -> (name, life dates).
ARTISTS = {
    KH: ("Katsushika Hokusai", "1760–1849"), BP: ("Beatrix Potter", "1866–1943"),
    OK: ("Ohara Koson", "1877–1945"), RE: ("Pierre-Joseph Redouté", "1759–1840"),
    KG: ("Kate Greenaway", "1846–1901"), EB: ("Elsa Beskow", "1874–1953"),
    JW: ("Jessie Willcox Smith", "1863–1935"), CL: ("Carl Larsson", "1853–1919"),
}
ART_SOURCES = "Scans: The Met, Rijksmuseum, Library of Congress, Wikimedia Commons"


def art_credit(key):
    """(artwork title, artist name) for a gallery picture, or None (e.g. the player's photo)."""
    prefix, _, title = key.partition("_")
    artist = ARTISTS.get(prefix + "_")
    return (title, artist[0]) if key in GALLERY and artist else None


PICTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "pictures")
# A picture without its PNG is left out of the game (the old generated art is kept outside the repo, in archive/).
GALLERY = {p: info for p, info in GALLERY.items() if os.path.exists(os.path.join(PICTURE_DIR, p + ".png"))}
GALLERY_PAGE = 12  # cards per gallery page (4 x 3)
PICTURES = tuple(GALLERY)
# Pictures that are bought with coins (or free from the start); the others come from Plus or levels.
COIN_PICTURES = tuple(p for p, info in GALLERY.items() if not (info.get("plus") or info.get("reward")))
# What Collector needs: every picture except Plus ones (an award must never require a purchase).
COLLECTOR_PICTURES = tuple(p for p, info in GALLERY.items() if not info.get("plus"))
# The art is drawn by pictures.py and rendered offline by tools/make_pictures.py into these PNGs.
PRESPLASH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "presplash.png")
PIC_PX = 720  # picture PNG size (pictures.SIZE); divisible by 3, 4, 5 and 6
PICTURE_BONUS = 30
PHOTO, RANDOM = "photo", "random"  # special picture choices next to the GALLERY ids
THUMB = 120  # gallery thumbnail PNG size (pictures.THUMB)
PHOTO_PX = 720  # the photo's center square is resized to this; divisible by 3, 4, 5 and 6


def _style_shader(body):
    """GLSL ES fragment shader for a photo style; `body` turns vec4 c into vec3 rgb (l = luminance)."""
    return ("$HEADER$\nvoid main(void) {\n"
            "    vec4 c = frag_color * texture2D(texture0, tex_coord0);\n"
            "    float l = dot(c.rgb, vec3(0.299, 0.587, 0.114));\n"
            f"    vec3 rgb = c.rgb;\n{body}\n"
            "    gl_FragColor = vec4(clamp(rgb, 0.0, 1.0), c.a);\n}\n")


# Looks for the player's photo puzzle, run on the GPU (a per-pixel Python filter would take seconds).
# "original" is free; the others are part of Softslide Plus.
PHOTO_STYLES = {
    "original": dict(name="Original", fs=None),
    "pastel": dict(name="Pastel", fs=_style_shader(
        "    rgb = mix(vec3(l), rgb, 0.75);\n    rgb = mix(rgb, vec3(1.0, 0.86, 0.92), 0.22);")),
    "dreamy": dict(name="Dreamy", fs=_style_shader(
        "    rgb = (rgb - 0.5) * 0.8 + 0.5;\n    rgb = mix(rgb, vec3(0.80, 0.72, 1.0), 0.25);")),
    "vintage": dict(name="Vintage", fs=_style_shader(
        "    vec3 sepia = vec3(dot(rgb, vec3(0.393, 0.769, 0.189)), dot(rgb, vec3(0.349, 0.686, 0.168)),"
        " dot(rgb, vec3(0.272, 0.534, 0.131)));\n"
        "    rgb = mix(rgb, sepia, 0.6) * 0.88 + vec3(0.07, 0.05, 0.03);")),
    "mono": dict(name="Soft Mono", fs=_style_shader(
        "    rgb = vec3(l * 0.9 + 0.06) * vec3(1.0, 0.98, 0.97);")),
}

# Sound name and optional (milliseconds, strength 1-255) vibration for game events.
FEEDBACK = {
    "slide": ("slide", (12, 60)), "tap": ("tap", (8, 40)), "win": ("win", (60, 200)),
    "lose": ("lose", (90, 120)), "coin": ("coin", (30, 120)), "hint": ("hint", None),
    "star1": ("star1", (15, 80)), "star2": ("star2", (15, 100)), "star3": ("star3", (20, 140)),
}

# Achievements are checked after every solve, purchase and level-up; `test` gets the game.
ACHIEVEMENTS = [
    dict(id="first", name="First Slide", desc="Solve your first puzzle", reward=20,
         test=lambda g: g.wins >= 1),
    dict(id="stars", name="Star Student", desc="Earn 3 stars on a board", reward=30,
         test=lambda g: g.won and g.stars == 3),
    dict(id="streak5", name="On Fire", desc="Reach a 5-win streak", reward=50,
         test=lambda g: g.streak >= 5),
    dict(id="streak10", name="Unstoppable", desc="Reach a 10-win streak", reward=150,
         test=lambda g: g.streak >= 10),
    dict(id="speed", name="Speed Demon", desc="Solve 3×3 in under 20 sec", reward=40,
         test=lambda g: g.won and g.n == 3 and g.elapsed < 20),
    dict(id="big5", name="Big League", desc="Solve a 5×5 board", reward=60,
         test=lambda g: g.won and g.n == 5),
    dict(id="big6", name="Big Brain", desc="Solve a 6×6 board", reward=150,
         test=lambda g: g.won and g.n == 6),
    dict(id="daily1", name="Daily Dose", desc="Finish a daily puzzle", reward=40,
         test=lambda g: g.daily_count >= 1),
    dict(id="daily7", name="Daily Ritual", desc="Finish 7 daily puzzles", reward=150,
         test=lambda g: g.daily_count >= 7),
    dict(id="picture", name="Art Lover", desc="Solve a picture puzzle", reward=40,
         test=lambda g: g.won and g.mode == "picture"),
    dict(id="timed", name="Beat the Clock", desc="Win a Time Rush game", reward=50,
         test=lambda g: g.won and g.mode == "timed"),
    dict(id="moves", name="Move Master", desc="Win a Move Limit game", reward=50,
         test=lambda g: g.won and g.mode == "moves"),
    dict(id="pure", name="Pure Skill", desc="Solve 5×5 with no hints", reward=100,
         test=lambda g: g.won and g.n >= 5 and g.hints_used == 0),
    dict(id="level10", name="Veteran", desc="Reach level 10", reward=200,
         test=lambda g: g.level >= 10),
    dict(id="wins50", name="Obsessed", desc="Solve 50 puzzles", reward=200,
         test=lambda g: g.wins >= 50),
    dict(id="collector", name="Collector", desc="Own every cosmetic", reward=0, unlocks="Crown Jewels set",
         test=lambda g: all(i in g.owned for i, item in ITEMS.items() if not (item.get("plus") or item.get("award")))
         and all(p in g.available_pictures for p in COLLECTOR_PICTURES)),
]


def xp_needed(level):
    return 100 + 50 * (level - 1)

# Tile skins: hue range across tiles 1..N, gradient as (t, saturation, value) from top to bottom.
# The first item of each category is the free default; any price-0 item is owned from the start.
SHOP = {
    "tiles": [
        dict(id="pastel", name="Pastel Dream", tag="Soft rainbow, zero stress", price=0,
             hue=(0.72, 1.42), grad=[(0, .2, 1.0), (1, .4, .95)], text="dark"),
        dict(id="classic", name="Classic", tag="The original cool-to-warm glow", price=0,
             hue=(0.52, 0.88), grad=[(0, .42, 1.0), (1, .78, .8)]),
        dict(id="strawberry", name="Strawberry Milk", tag="Sweet, pink and a little extra", price=120,
             hue=(0.94, 0.99), grad=[(0, .16, 1.0), (1, .36, .98)], text="dark"),
        dict(id="butter", name="Butter Yellow", tag="Soft, sunny and warm", price=150,
             hue=(0.12, 0.16), grad=[(0, .18, 1.0), (1, .42, .98)], text="dark"),
        dict(id="matcha", name="Matcha Latte", tag="Calm, earthy and creamy", price=200,
             hue=(0.2, 0.3), grad=[(0, .2, .96), (1, .45, .8)], text="dark"),
        dict(id="mint", name="Mint Condition", tag="Fresh, cool and minty clean", price=100,
             hue=(0.40, 0.56), grad=[(0, .2, 1.0), (1, .45, .9)], text="dark"),
        dict(id="sunset", name="Sunset Strip", tag="Golden hour, every hour", price=150,
             hue=(0.93, 1.13), grad=[(0, .45, 1.0), (1, .85, .88)]),
        dict(id="neon", name="Neon Nights", tag="Glow-in-the-dark arcade vibes", price=200,
             hue=(0.92, 0.5), grad=[(0, .7, .24), (1, .8, .1)], text="neon", style="neon"),
        dict(id="bubble", name="Bubble Wrap", tag="Pop-tastic round tiles", price=300,
             hue=(0.0, 0.85), grad=[(0, .3, 1.0), (1, .62, .93)], radius=0.5, style="bubble"),
        dict(id="midas", name="Midas Touch", tag="Everything you slide turns to gold", price=500,
             hue=(0.11, 0.135), grad=[(0, .25, 1.0), (.45, .8, .85), (.55, .9, .72), (1, .55, .98)],
             text="dark", style="metal"),
        dict(id="mono", name="Monochrome", tag="Classy shades of grey", price=150, level=2,
             hue=(0, 0), grad=[(0, 0, .97), (1, 0, .72)], text="dark", tint=0),
        dict(id="y2k", name="Y2K Chrome", tag="Shiny, glossy, very 2003", price=400, level=4,
             hue=(0.82, 0.95), grad=[(0, .04, 1.0), (.45, .22, .82), (.55, .28, .72), (1, .08, .98)],
             text="dark", style="metal"),
        dict(id="seaglass", name="Sea Glass", tag="Smoothed by the tide", price=250, level=3,
             hue=(0.45, 0.62), grad=[(0, .12, 1.0), (1, .5, .86)], text="dark"),
        dict(id="lava", name="Lava Lamp", tag="Groovy molten glow", price=400, level=5,
             hue=(0.0, 0.1), grad=[(0, .8, .3), (1, .9, .12)], text="neon", style="neon"),
        dict(id="velvet", name="Royal Velvet", tag="Fit for puzzle royalty", price=600, level=8,
             hue=(0.72, 0.8), grad=[(0, .35, .95), (.45, .8, .6), (.55, .85, .5), (1, .6, .8)],
             style="metal"),
        dict(id="opal", name="Opal Glow", tag="Iridescent, dreamy shimmer", price=0, plus=True,
             hue=(0.5, 1.3), grad=[(0, .1, 1.0), (.45, .28, .96), (.55, .32, .92), (1, .14, 1.0)],
             text="dark", style="metal"),
        dict(id="cloud", name="Cloud Nine", tag="Soft as a nap in the sky", price=0, plus=True,
             hue=(0.55, 0.68), grad=[(0, .04, 1.0), (1, .2, .97)], radius=0.32, text="dark", style="bubble"),
        dict(id="crown_jewel", name="Crown Jewel", tag="Gem tones for true collectors", price=0, award="collector",
             hue=(0.98, 1.72), grad=[(0, .5, 1.0), (.45, .85, .78), (.55, .92, .64), (1, .62, .96)], style="metal"),
    ],
    "bg": [
        dict(id="dusk", name="Rosy Dusk", tag="Soft sparkles, sunset feels", price=0,
             stops=["#2a1633", "#5c2f5a", "#a8577a"], star="#ffd6e7", star_alpha=0.85,
             panel="#2c1834", border="#ff9ebb", slot="#20112a"),
        dict(id="twilight", name="Twilight", tag="A calm, starry night", price=0,
             stops=["#0f0c29", "#302b63", "#24243e"], star="#b4b4ff",
             panel="#1c1840", border="#4a4290", slot="#141130"),
        dict(id="deep_sea", name="Deep Sea", tag="Dive into the deep blue", price=120,
             stops=["#0a4d68", "#05284a", "#020b1a"], star="#9be7ff", star_alpha=0.35, star_scale=2.2,
             panel="#06263f", border="#1f7a99", slot="#041a2c"),
        dict(id="cherry", name="Cherry Blossom", tag="Petals drifting at dusk", price=200,
             stops=["#2a0c2c", "#5e1f4f", "#2a0c2c"], star="#ffb7d5", star_alpha=0.8, star_scale=1.8,
             petal=True, panel="#2c1030", border="#ff8fb8", slot="#1e0a22"),
        dict(id="aurora", name="Aurora Borealis", tag="Northern lights on demand", price=250,
             stops=["#041322", "#0b5d57", "#2b1452"], star="#d9fff4",
             panel="#0b2030", border="#2fd3a5", slot="#071624"),
        dict(id="golden", name="Golden Hour", tag="That 6pm glow, all day long", price=200,
             stops=["#2b1a3d", "#8a4a6b", "#e59a72"], star="#ffe3b3",
             panel="#2d1a33", border="#ffc59e", slot="#22132a"),
        dict(id="lavender", name="Lavender Haze", tag="Dreamy purple daze", price=250, level=2,
             stops=["#1f1838", "#4a3a7a", "#8e79c4"], star="#efe6ff",
             panel="#251d40", border="#c7b5ff", slot="#1a1430"),
        dict(id="synthwave", name="Synthwave", tag="Retro neon sunset vibes", price=350, level=4,
             stops=["#12062a", "#3d0f5c", "#a3245e"], star="#ff9de6",
             panel="#1d0a33", border="#ff5fa2", slot="#140726"),
        dict(id="forest", name="Midnight Forest", tag="Fireflies in the dark", price=400, level=6,
             stops=["#03140e", "#0b3d2a", "#02100a"], star="#d6ff8a", star_alpha=0.9, star_scale=1.6,
             panel="#062016", border="#3fbf7f", slot="#041610"),
        dict(id="sorbet", name="Peach Sorbet", tag="Sweet, warm and glowy", price=0, plus=True,
             stops=["#3b1d33", "#9c4d62", "#f0a07f"], star="#fff0d9", star_alpha=0.8,
             panel="#34192c", border="#ffc2a8", slot="#261322"),
        dict(id="cafe", name="Starlit Café", tag="Cocoa skies and fairy lights", price=0, plus=True,
             stops=["#1a1020", "#3d2433", "#6b4034"], star="#ffd59e", star_alpha=0.95, star_scale=1.5,
             panel="#24151f", border="#e6b07e", slot="#180d15"),
        dict(id="royal_night", name="Royal Night", tag="Velvet dusk with a golden glow", price=0, award="collector",
             stops=["#1a0b2e", "#43205f", "#14081f"], star="#ffd166", star_alpha=1.0, star_scale=1.4,
             panel="#1f0f33", border="#ffd166", slot="#150a24"),
    ],
    "fx": [
        dict(id="confetti", name="Pastel Confetti", tag="A soft little party", price=0,
             swatch=CONFETTI, pattern="scatter"),
        dict(id="butterflies", name="Butterflies", tag="Fluttery, floaty, magical", price=350, level=2,
             swatch=["#ffafcc", "#cdb4db", "#a0c4ff", "#ffd6a5"], pattern="wings"),
        dict(id="gold_rush", name="Gold Rush", tag="Make it rain coins", price=300,
             swatch=GOLD, pattern="coins"),
        dict(id="fireworks", name="Fireworks Finale", tag="Light up the night sky", price=400,
             swatch=["#ff6b9d", "#4cc9f0", "#ffd166", "#b388ff", "#06d6a0"], pattern="ring"),
        dict(id="love", name="Heart Burst", tag="A big, happy pop of hearts", price=300, level=3,
             swatch=["#ff6b9d", "#ff3d6e", "#ffb3c8", "#ffffff"], pattern="ring"),
        dict(id="snow", name="Snowfall", tag="A quiet winter wonderland", price=450, level=7,
             swatch=["#ffffff", "#dff4ff", "#bfe6ff"], pattern="scatter"),
        dict(id="petals", name="Petal Shower", tag="A soft drift of pink petals", price=0, plus=True,
             swatch=["#ffb7d5", "#ffd1e3", "#ff9ec4", "#fff0f6"], pattern="scatter"),
        dict(id="starlight", name="Starlight", tag="A twinkly burst of tiny stars", price=0, plus=True,
             swatch=["#fff6c9", "#ffd166", "#ffffff", "#cdb4db"], pattern="ring"),
        dict(id="jewel_rain", name="Jewel Rain", tag="Gems and gold, all for you", price=0, award="collector",
             swatch=["#e0115f", "#2a6fdb", "#12a454", "#9b5de5", "#ffd166"], pattern="coins"),
    ],
}
for _cat, _items in SHOP.items():
    for _item in _items:
        _item["cat"] = _cat
ITEMS = {item["id"]: item for items in SHOP.values() for item in items}
# Sets earned with an achievement: achievement id -> (name, tile, background, win effect ids)
AWARD_SETS = {"collector": ("Crown Jewels", "crown_jewel", "royal_night", "jewel_rain")}
DEFAULTS = {cat: items[0]["id"] for cat, items in SHOP.items()}
assert not set(ITEMS) & set(PICTURES), "shop item and picture ids must differ (previews look them up by id)"
TABS = [("tiles", "Tiles"), ("bg", "Backgrounds"), ("fx", "Effects")]
STORE_ROWS = 6


def hsv(h, s, v, a=1.0):
    return (*colorsys.hsv_to_rgb(h % 1.0, s, v), a)


def vgradient(stops, rows=64):
    """Vertical gradient texture; stops are (t, rgba) with t=0 at the top."""
    buf = bytearray()
    for i in range(rows):
        t = i / (rows - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                k = (t - t0) / (t1 - t0)
                buf += bytes(int(255 * (a + (b - a) * k)) for a, b in zip(c0, c1))
                break
    tex = Texture.create(size=(1, rows), colorfmt="rgba")
    tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
    return tex


def even_stops(hex_colors):
    return [(i / (len(hex_colors) - 1), hx(c)) for i, c in enumerate(hex_colors)]


def box(dx=0, dy=0, dw=0, dh=0):
    """Tile part geometry: offsets in design units relative to the tile square."""
    return lambda x, y, s, u: ((x + dx * u, y + dy * u), (s + dw * u, s + dh * u))


def rounded(radius, **kw):
    """RoundedRectangle with enough corner segments to stay smooth at any size (radius in pixels)."""
    return RoundedRectangle(radius=[radius], segments=max(8, min(48, int(radius / 1.5))), **kw)


def fade_in(widget, d=0.2):
    Animation.cancel_all(widget, "opacity")
    widget.opacity = 0
    Animation(opacity=1, d=d, t="out_quad").start(widget)


def fade_out(widget, then, d=0.15):
    Animation.cancel_all(widget, "opacity")
    anim = Animation(opacity=0, d=d, t="in_quad")
    anim.bind(on_complete=lambda *_: then())
    anim.start(widget)


class Tile(Widget):
    glow = NumericProperty(0)

    def __init__(self, value, frac, skin, size, u, picture=None, numbers=True, **kw):
        super().__init__(size_hint=(None, None), size=(size, size), **kw)
        self.u = u
        h0, h1 = skin["hue"]
        h = h0 + (h1 - h0) * frac
        tint = skin.get("tint", 1.0)
        r = size * (0.12 if picture else skin.get("radius", 0.18))
        style = "picture" if picture else skin.get("style", "gloss")
        self.parts = []
        add = lambda inst, geom: self.parts.append((inst, geom))  # noqa: E731
        with self.canvas:
            if style == "picture":
                Color(0, 0, 0, 0.45)
                add(rounded(r), box(0, -5))
                Color(1, 1, 1, 1)
                add(rounded(r, texture=picture), box())
            elif style == "neon":
                tex = vgradient([(t, hsv(h, s, v)) for t, s, v in skin["grad"]], rows=32)
                Color(*hsv(h, 0.9, 1.0, 0.25))
                add(rounded(r + 4 * u), box(-4, -4, 8, 8))
                Color(*hsv(h, 0.8, 1.0))
                add(rounded(r), box())
                Color(1, 1, 1, 1)
                add(rounded(max(r - 3 * u, 0), texture=tex), box(3, 3, -6, -6))
            else:
                tex = vgradient([(t, hsv(h, s, v)) for t, s, v in skin["grad"]], rows=32)
                Color(*hsv(h, 0.75 * tint, 0.35))
                add(rounded(r), box(0, -5))
                Color(1, 1, 1, 1)
                add(rounded(r, texture=tex), box())
                if style == "bubble":
                    Color(1, 1, 1, 0.55)
                    add(Ellipse(), lambda x, y, s, u: ((x + 0.22 * s, y + 0.62 * s), (0.26 * s, 0.16 * s)))
                else:
                    Color(1, 1, 1, 0.3 if style == "metal" else 0.16)
                    add(rounded(r * 0.7),
                        lambda x, y, s, u: ((x + 6 * u, y + 0.7 * s), (s - 12 * u, 0.3 * s - 4 * u)))
        with self.canvas.after:
            self.glow_color = Color(1, 0.85, 0.3, 0)
            self.glow_line = SmoothLine(width=2.2 * u)
        self.radius = r
        text = "picture" if picture else skin.get("text", "light")
        self.anchor = (0.5, 0.5)
        font = size * 0.42
        if text == "picture":
            fg, shade, self.shade_off = (1, 1, 1, 0.95), (0, 0, 0, 0.6), (1, -1)
            self.anchor, font = (0.17, 0.83), size * 0.2
        elif text == "dark":
            fg, shade, self.shade_off = hsv(h, 0.75 * tint, 0.3), (1, 1, 1, 0.55), (0, -2)
        elif text == "neon":
            fg, shade, self.shade_off = hsv(h, 0.45, 1.0), hsv(h, 0.9, 1.0, 0.45), (0, -2)
        else:
            fg, shade, self.shade_off = (1, 1, 1, 1), hsv(h, 0.85 * tint, 0.42), (1, -3)
        self.shade = Label(text=str(value), font_size=font, bold=True, color=shade, font_name=TITLE_FONT)
        self.text = Label(text=str(value), font_size=font, bold=True, color=fg, font_name=TITLE_FONT)
        self.add_widget(self.shade)
        self.add_widget(self.text)
        self.set_numbers(numbers)
        self.bind(pos=self.layout, glow=self.on_glow)
        self.layout()

    def set_numbers(self, on):
        self.shade.opacity = self.text.opacity = 1 if on else 0

    def on_glow(self, *_):
        self.glow_color.a = self.glow

    def set_hint(self, on):
        Animation.cancel_all(self, "glow")
        if on:
            anim = Animation(glow=1, d=0.35) + Animation(glow=0.25, d=0.35)
            anim.repeat = True
            anim.start(self)
        else:
            self.glow = 0

    def layout(self, *_):
        x, y = self.pos
        s, u = self.width, self.u
        self.glow_line.rounded_rectangle = (x - 3 * u, y - 3 * u, s + 6 * u, s + 6 * u, self.radius + 3 * u)
        for inst, geom in self.parts:
            inst.pos, inst.size = geom(x, y, self.width, self.u)
        cx, cy = x + s * self.anchor[0], y + s * self.anchor[1]
        self.text.center = (cx, cy)
        dx, dy = self.shade_off
        self.shade.center = (cx + dx * u, cy + dy * u)


class PuzzleGame(Widget):
    def __init__(self, save_file, **kw):
        super().__init__(**kw)
        self.save_file = save_file
        self.data_dir = os.path.dirname(save_file)
        self.sounds = device.Sounds()
        self.plus_price, self.buying, self.gallery_page = "€2", False, 0
        self.picture_cache, self.thumb_tex = {}, {}
        self.photo_texture, self.photo_source, self.picking, self.style_fbos = None, None, False, {}
        self.load_save()
        if self.photo_file and not self.load_photo(self.photo_file):
            self.photo_file = ""
        if DEBUG:
            self.coins = max(self.coins, DEBUG_COINS)
        self.u, self.ox, self.oy = 1.0, 0.0, 0.0
        self.zones, self.zone_height, self.centered_layout = (0.0, 0.0, 0.0), DH, False
        self.tiles, self.particles, self.events = {}, [], []
        self.buttons, self.modal_buttons, self.popup_buttons, self.overlay_buttons = [], [], [], []
        self.pressed = None
        self.fx_event = None
        self.xp_fill = None
        self.modal, self.store_tab, self.store_page, self.store_msg = None, "tiles", 0, ""
        self.award_view = "collector"  # which achievement set the "award_set" view shows
        self.menu_n = self.n
        self.popup_visible, self.daily_day, self.popup_kind = False, 1, "daily"
        self.toasts, self.toast_text = [], ""
        self.game_id, self.hint_busy = 0, False
        self.preview_event, self.hold_event = None, None
        self.previewing = self.holding = self.swallow_touch = False
        self.last_back = -BACK_EXIT_WINDOW
        self.modes_glow, self.glow_color = False, None
        self.coins_shown, self.counter_event = float(self.coins), None
        self.lvl_shown, self.frac_shown = self.level, self.xp / xp_needed(self.level)
        self.layers = [Widget() for _ in range(8)]
        (self.bg, self.tile_layer, self.preview, self.fx, self.overlay, self.store, self.popup,
         self.toast_layer) = self.layers
        for layer in self.layers:
            self.add_widget(layer)
        self.guide_left = 0
        if self.mode == "daily" and self.daily_locked():  # saved on the Daily, but today's is already solved
            self.mode = "classic"
        if self.mode == "picture" and not self.has_pictures():  # e.g. its pictures were taken out
            self.mode = "classic"
        if not self.tutorial_done:
            self.mode, self.n = "classic", 3  # a gentle first board
            self.menu_n = 3
        self.reset_state()
        if self.tutorial_done:
            self.check_daily()
        else:
            self.show_howto()
        self.bind(size=self.on_resize, pos=self.on_resize)
        Clock.schedule_interval(self.tick, 0.25)
        Window.bind(on_keyboard=self.on_keyboard)
        # Google Play is the source of truth for Plus; the saved flag only covers offline starts.
        self.billing = billing.Store(self.set_plus, self.set_plus_price, self.plus_message, debug=DEBUG)

    # ---------- images ----------
    def rgba_rows(self, source, size, style="original"):
        """Draw a texture into a size x size offscreen buffer (optionally in a photo style) and return RGBA
        bytes with row 0 at the top: slice-able for tiles, and upright when blitted into a texture."""
        pixels = self.styled(source, style, size).pixels  # bottom row first
        row = size * 4
        return b"".join(pixels[(size - 1 - y) * row:(size - y) * row] for y in range(size))

    @staticmethod
    def texture_from(data, size):
        tex = Texture.create(size=(size, size), colorfmt="rgba")
        tex.blit_buffer(data, colorfmt="rgba", bufferfmt="ubyte")
        return tex

    def load_picture(self, name):
        """RGBA bytes of a gallery picture from its PNG, or None if the file can't be loaded."""
        if name not in self.picture_cache:
            try:
                tex = CoreImage(os.path.join(PICTURE_DIR, name + ".png"), nocache=True).texture
            except Exception:
                return None
            # Only the picture on the board (and the player's photo) stay in memory: 2 MB each.
            for key in [k for k in self.picture_cache if (k[0] if isinstance(k, tuple) else k) != PHOTO]:
                del self.picture_cache[key]
            self.picture_cache[name] = self.rgba_rows(tex, PIC_PX)
        return self.picture_cache[name]

    def thumb(self, name):
        """Gallery thumbnail texture, or None if the file can't be loaded."""
        if name not in self.thumb_tex:
            try:
                tex = CoreImage(os.path.join(PICTURE_DIR, "thumbs", name + ".png"), nocache=True).texture
            except Exception:
                return None
            self.thumb_tex[name] = self.texture_from(self.rgba_rows(tex, THUMB), THUMB)
        return self.thumb_tex[name]

    # ---------- sound & haptics ----------
    def feedback(self, event):
        sound, buzz = FEEDBACK[event]
        if self.sound_on:
            self.sounds.play(sound)
        if buzz and self.haptics_on:
            device.vibrate(*buzz)

    def toggle_sound(self):
        self.sound_on = not self.sound_on
        self.save()
        self.redraw_modal()

    def toggle_haptics(self):
        self.haptics_on = not self.haptics_on
        self.save()
        self.redraw_modal()
        self.feedback("tap")

    # ---------- coordinates ----------
    def on_resize(self, *_):
        self.u = min(self.width / DW, self.height / DH)
        self.ox = self.x + (self.width - DW * self.u) / 2
        self.oy = self.y + (self.height - DH * self.u) / 2  # bottom of the centered block (menus, popups)
        extra = max(0.0, self.height / self.u - DH)  # spare design height on tall screens
        top = min(extra, SAFE_TOP)
        bottom = min(extra - top, SAFE_BOTTOM)
        rest = extra - top - bottom
        gap1 = min(rest / 2, MAX_GAP)
        gap2 = min(rest - gap1, MAX_GAP)
        top += (rest - gap1 - gap2) / 2  # anything left over centers the layout
        self.zones, self.zone_height = (top, gap1, gap2), DH + extra
        self.rebuild()

    @contextlib.contextmanager
    def centered(self):
        """Draw menus and popups as one centered block (they don't fit the main screen's bands)."""
        old, self.centered_layout = self.centered_layout, True
        try:
            yield
        finally:
            self.centered_layout = old

    def pt(self, x, y):
        """Design point (480-wide canvas, y down) to screen pixels."""
        if self.centered_layout:
            return self.ox + x * self.u, self.oy + (DH - y) * self.u
        top, gap1, gap2 = self.zones
        yy = y + top + (gap1 if y >= ZONE_BOARD else 0) + (gap2 if y >= ZONE_BUTTONS else 0)
        return self.ox + x * self.u, self.y + (self.zone_height - yy) * self.u

    def to_design(self, sx, sy):
        """Screen pixels to a design point, for whatever is on top (a menu/popup, or the main screen)."""
        x = (sx - self.ox) / self.u
        if self.modal or self.popup_visible:
            return x, DH - (sy - self.oy) / self.u
        top, gap1, gap2 = self.zones
        yy = self.zone_height - (sy - self.y) / self.u - top
        if yy < ZONE_BOARD:
            return x, yy
        if yy < ZONE_BOARD + gap1:
            return x, ZONE_BOARD - 0.5  # in the gap above the board
        yy -= gap1
        if yy < ZONE_BUTTONS:
            return x, yy
        if yy < ZONE_BUTTONS + gap2:
            return x, ZONE_BUTTONS - 0.5  # in the gap above the buttons
        return x, yy - gap2

    @property
    def cell(self):
        return (BOARD_SIZE - 2 * PAD - (self.n - 1) * GAP) / self.n

    def cell_xy(self, r, c):
        return BOARD_X + PAD + c * (self.cell + GAP), BOARD_Y + PAD + r * (self.cell + GAP)

    def cell_pos(self, r, c):
        x, y = self.cell_xy(r, c)
        return self.pt(x, y + self.cell)

    def cell_at(self, x, y):
        step = self.cell + GAP
        c, r = int((x - BOARD_X - PAD) // step), int((y - BOARD_Y - PAD) // step)
        if 0 <= r < self.n and 0 <= c < self.n:
            cx, cy = self.cell_xy(r, c)
            if cx <= x <= cx + self.cell and cy <= y <= cy + self.cell:
                return r, c
        return None

    # ---------- drawing helpers ----------
    def rrect(self, canvas, x1, y1, x2, y2, r, color, texture=None):
        bottom_left, top = self.pt(x1, y2), self.pt(x1, y1)[1]  # height from both ends, in case of a band gap
        with canvas:
            tint = Color(*color)
            rounded(r * self.u, pos=bottom_left, size=((x2 - x1) * self.u, top - bottom_left[1]), texture=texture)
        return tint

    def bordered(self, canvas, x1, y1, x2, y2, r, fill, border, width=2):
        self.rrect(canvas, x1 - width, y1 - width, x2 + width, y2 + width, r + width, border)
        self.rrect(canvas, x1, y1, x2, y2, r, fill)

    def label(self, parent, text, x, y, size, color, bold=False, left=False, title=False):
        lbl = Label(text=str(text), font_size=size * self.u, bold=bold, color=color, size_hint=(None, None),
                    font_name=TITLE_FONT if title else "Roboto")
        if left:
            lbl.texture_update()
            lbl.size = lbl.texture_size
            sx, sy = self.pt(x, y)
            lbl.pos = (sx, sy - lbl.height / 2)
        else:
            lbl.center = self.pt(x, y)
        parent.add_widget(lbl)
        return lbl

    def coin_icon(self, canvas, cx, cy, r):
        sx, sy = self.pt(cx, cy)
        with canvas:
            for col, k in (("#e6a100", 1.0), ("#ffd166", 0.7)):
                Color(*hx(col))
                Ellipse(pos=(sx - r * k * self.u, sy - r * k * self.u), size=(2 * r * k * self.u,) * 2)

    def coin_amount(self, layer, text, cx, cy, size, color="#ffd166"):
        """Coin icon followed by text (gold by default), centered on (cx, cy)."""
        lbl = Label(text=str(text), font_size=size * self.u, bold=True, color=hx(color), size_hint=(None, None))
        lbl.texture_update()
        lbl.size = lbl.texture_size
        r = size * 0.42
        left = cx - (2 * r + 6 + lbl.width / self.u) / 2
        self.coin_icon(layer.canvas, left + r, cy, r)
        sx, sy = self.pt(left + 2 * r + 6, cy)
        lbl.pos = (sx, sy - lbl.height / 2)
        layer.add_widget(lbl)

    @staticmethod
    def heart_mesh(sx, sy, r):
        """Filled heart centered on screen point (sx, sy); call inside a canvas block after a Color."""
        verts = [sx, sy, 0, 0]
        for k in range(41):
            t = 2 * math.pi * k / 40
            hx_ = 16 * math.sin(t) ** 3
            hy_ = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            verts += [sx + hx_ / 16 * r, sy + (hy_ + 2) / 16 * r, 0, 0]
        Mesh(vertices=verts, indices=list(range(42)), mode="triangle_fan")

    def star(self, canvas, cx, cy, r, color):
        sx, sy = self.pt(cx, cy)
        verts = [sx, sy, 0, 0]
        for k in range(11):
            ang = math.pi / 2 + k * math.pi / 5
            rr = (r if k % 2 == 0 else r * 0.45) * self.u
            verts += [sx + math.cos(ang) * rr, sy + math.sin(ang) * rr, 0, 0]
        with canvas:
            Color(*color)
            Mesh(vertices=verts, indices=list(range(12)), mode="triangle_fan")

    # ---------- scene ----------
    def rebuild(self):
        for layer in self.layers:
            layer.clear_widgets()
            layer.canvas.clear()
        self.particles.clear()
        self.buttons.clear()
        self.modal_buttons.clear()
        self.popup_buttons.clear()
        self.overlay_buttons.clear()
        self.tiles.clear()
        self.xp_fill = None
        if self.glow_color:
            Animation.cancel_all(self.glow_color)
            self.glow_color = None
        self.draw_background()
        self.draw_header()
        bw = (BOARD_SIZE - 48) / 5
        specs = [("New", self.new_game, "primary"),
                 ("Modes", lambda: self.open_modal("modes"), "lilac"),
                 ("Hint", self.hint, "mint"),
                 ("Store", lambda: self.open_modal("store"), "peach"),
                 ("Awards", lambda: self.open_modal("awards"), "gold")]
        for i, (text, action, color) in enumerate(specs):
            x1 = BOARD_X + i * (bw + 12)
            if text == "Hint":  # show what a hint costs, like a price tag
                self.make_button(self.bg, x1, 616, x1 + bw, 668, "", action, hx(UI[color]), hx(UI[color + "_hi"]))
                self.label(self.bg, "Hint", x1 + bw / 2, 633, 16, (1, 1, 1, 1), bold=True)
                self.coin_amount(self.bg, HINT_COST, x1 + bw / 2, 654, 12, color="#ffffff")
                continue
            if text == "Modes" and self.modes_glow:  # a softly pulsing ring until Modes is opened
                self.glow_color = self.rrect(self.bg.canvas, x1 - 4, 612, x1 + bw + 4, 676, 20, hx("#ffd166"))
                pulse = Animation(a=0.25, d=0.8, t="in_out_sine") + Animation(a=1, d=0.8, t="in_out_sine")
                pulse.repeat = True
                pulse.start(self.glow_color)
            self.make_button(self.bg, x1, 616, x1 + bw, 668, text, action, hx(UI[color]), hx(UI[color + "_hi"]),
                             size=16)
        self.draw_slots()
        self.draw_tiles()
        if self.previewing:
            self.draw_preview_picture()
        if self.overlay_visible:
            self.draw_overlay()
        with self.centered():
            if self.modal:
                self.draw_modal()
            if self.popup_visible:
                self.draw_popup()
        if self.toast_text:
            self.draw_toast()
        self.update_hud()

    def tip_text(self):
        if not self.tutorial_done and self.guide_left:
            return "Slide the glowing tile into the empty space"
        if not self.tutorial_done:
            return f"Put the tiles in order, 1 to {self.n * self.n - 1}, empty space last"
        return "Tap or drag a tile to slide it" if TOUCH else "Click or drag a tile, or use the arrow keys"

    @property
    def theme(self):
        return ITEMS[self.equipped["bg"]]

    def draw_background(self):
        th = self.theme
        star = hx(th["star"])
        scale = th.get("star_scale", 1)
        with self.bg.canvas:
            Color(1, 1, 1, 1)
            Rectangle(pos=self.pos, size=self.size, texture=vgradient(even_stops(th["stops"]), rows=256))
            rnd = random.Random(7)
            for _ in range(int(80 * self.width * self.height / (DW * DH * self.u ** 2))):
                s = rnd.choice((0.8, 1, 1, 1.5, 2)) * self.u * scale
                k = rnd.uniform(0.45, 1.0)
                Color(star[0] * k, star[1] * k, star[2] * k, th.get("star_alpha", 1))
                w, h = (2.6 * s, 1.5 * s) if th.get("petal") else (2 * s, 2 * s)
                Ellipse(pos=(rnd.uniform(0, self.width) - w / 2, rnd.uniform(0, self.height) - h / 2), size=(w, h))
        x1, y1, x2, y2 = BOARD_X, BOARD_Y, BOARD_X + BOARD_SIZE, BOARD_Y + BOARD_SIZE
        self.rrect(self.bg.canvas, x1 - 3, y1 + 6, x2 + 3, y2 + 10, 22, hx(UI["shadow_soft"]))
        self.bordered(self.bg.canvas, x1, y1, x2, y2, 20, hx(th["panel"]), hx(th["border"]))

    def draw_header(self):
        self.label(self.bg, TITLE, DW / 2 + 2, 39, 40, hx(UI["title_shadow"]), bold=True, title=True)
        self.label(self.bg, TITLE, DW / 2, 36, 40, hx(UI["title"]), bold=True, title=True)
        if DEBUG:
            self.label(self.bg, "DEBUG", 12, 9, 10, hx("#ff5f5f"), bold=True, left=True)
        if self.mode == "picture":  # show the finished picture for a few seconds
            self.make_button(self.bg, 20, 18, 104, 48, "Preview", self.toggle_preview, hx(UI["primary"]),
                             hx(UI["primary_hi"]), size=13)
        if self.plus:  # supporter heart; tapping it opens the thank-you screen
            sx, sy = self.pt(436, 34)
            with self.bg.canvas:
                tint = Color(*hx("#ff8fb3"))
                self.heart_mesh(sx, sy, 12 * self.u)
            self.buttons.append({"box": (418, 18, 456, 50), "tint": tint, "label": None, "action": self.open_plus,
                                 "color": hx("#ff8fb3"), "hover": hx("#ffc2d6")})
        else:
            self.make_button(self.bg, 400, 18, 460, 48, "Plus", self.open_plus, hx(UI["lilac"]),
                             hx(UI["lilac_hi"]), size=13)
        self.label(self.bg, self.mode_line(), DW / 2, 66, 13, hx(UI["text"]), bold=True)
        if self.wins == 0:
            self.tip_label = self.label(self.bg, self.tip_text(), DW / 2, 89, 13, hx(UI["text_soft"]))
        else:
            self.lv_label = self.label(self.bg, "", 30, 89, 14, hx("#ffd166"), bold=True, left=True)
            self.rrect(self.bg.canvas, 82, 84, 372, 94, 5, hx(UI["shadow_soft"]))
            with self.bg.canvas:
                Color(*hx(UI["accent"]))
                self.xp_fill = rounded(5 * self.u, pos=self.pt(82, 94), size=(0, 0))
            self.xp_label = self.label(self.bg, "", 412, 89, 12, hx(UI["text_soft"]))
        self.stat = {}
        th = self.theme
        cw = (BOARD_SIZE - 36) / 4
        for i, name in enumerate(("MOVES", "TIME", "BEST", "COINS")):
            x1 = BOARD_X + i * (cw + 12)
            self.bordered(self.bg.canvas, x1, 108, x1 + cw, 162, 14, hx(th["panel"]), hx(th["border"]), 1)
            self.label(self.bg, name, x1 + cw / 2, 123, 12, hx(UI["text_muted"]), bold=True)
            color = hx("#ffd166") if name == "COINS" else (1, 1, 1, 1)
            self.stat[name] = self.label(self.bg, "0", x1 + cw / 2, 145, 21, color, bold=True)

    def make_button(self, layer, x1, y1, x2, y2, text, action, color, hover, size=17, into=None):
        self.rrect(layer.canvas, x1, y1 + 4, x2, y2 + 4, 16, hx(UI["shadow_soft"]))
        tint = self.rrect(layer.canvas, x1, y1, x2, y2, 16, color)
        label = self.label(layer, text, (x1 + x2) / 2, (y1 + y2) / 2, size, (1, 1, 1, 1), bold=True)
        btn = {"box": (x1, y1, x2, y2), "tint": tint, "label": label,
               "action": action, "color": color, "hover": hover}
        (self.buttons if into is None else into).append(btn)
        return btn

    def draw_slots(self):
        s = self.cell
        for r in range(self.n):
            for c in range(self.n):
                x, y = self.cell_xy(r, c)
                self.rrect(self.bg.canvas, x, y, x + s, y + s, s * 0.18, hx(self.theme["slot"]))

    def draw_tiles(self):
        self.tile_layer.clear_widgets()
        self.tile_layer.canvas.clear()
        self.tiles.clear()
        for r in range(self.n):
            for c in range(self.n):
                if self.grid[r][c]:
                    self.make_tile(self.grid[r][c], r, c)
        if self.celebrated:
            self.make_tile(self.n * self.n, self.n - 1, self.n - 1)
        if self.hint_value in self.tiles:
            self.tiles[self.hint_value].set_hint(True)

    def make_tile(self, v, r, c):
        skin = ITEMS[self.equipped["tiles"]]
        pics = self.picture_tiles() if self.mode == "picture" else None
        pic = pics[v - 1] if pics else None
        tile = Tile(v, (v - 1) / (self.n * self.n - 1), skin, self.cell * self.u, self.u, picture=pic,
                    numbers=self.numbers_visible() or pic is None, pos=self.cell_pos(r, c))
        self.tile_layer.add_widget(tile)
        self.tiles[v] = tile

    def picture_tiles(self):
        """One texture per tile, sliced from the current picture (cached per picture and size).

        Returns None if the picture can't be loaded; the board then shows number tiles.
        """
        key = (self.picture, self.n)
        if key not in self.picture_cache:
            full = self.picture_cache.get(PHOTO) if self.picture == PHOTO else self.load_picture(self.picture)
            if full is None:
                return None
            size = PHOTO_PX if self.picture == PHOTO else PIC_PX
            step, row = size // self.n, size * 4
            slices = []
            for i in range(self.n * self.n):
                r, c = divmod(i, self.n)
                buf = b"".join(full[(r * step + y) * row + c * step * 4:(r * step + y) * row + (c + 1) * step * 4]
                               for y in range(step))
                tex = Texture.create(size=(step, step), colorfmt="rgba")
                tex.blit_buffer(buf, colorfmt="rgba", bufferfmt="ubyte")
                slices.append(tex)
            self.picture_cache[key] = slices
        return self.picture_cache[key]

    def load_photo(self, name):
        """Load a saved photo (a file name in the data folder) as the PHOTO picture.

        Its center square is drawn into a PHOTO_PX offscreen buffer and kept as RGBA rows (row 0 at the
        top), so it slices into tiles like the generated pictures. Tiles need their own textures:
        RoundedRectangle ignores texture regions.
        """
        try:
            tex = CoreImage(os.path.join(self.data_dir, name), nocache=True).texture
        except Exception:
            tex = None
        if tex is None or min(tex.size) < 12:
            return False
        side = min(tex.size)
        self.photo_source = tex.get_region((tex.width - side) // 2, (tex.height - side) // 2, side, side)
        self.style_fbos = {k: v for k, v in self.style_fbos.items() if k[1] != PHOTO}
        self.apply_photo_style()
        return True

    def styled(self, source, style, size):
        """Offscreen render of `source` in a photo style; returns the Fbo (its .texture can be drawn)."""
        fbo = Fbo(size=(size, size))
        fs = PHOTO_STYLES[style]["fs"]
        if fs:
            fbo.shader.fs = fs
            if not fbo.shader.success:  # the device's GPU rejected the shader: show the photo unstyled
                fbo = Fbo(size=(size, size))
        with fbo:
            Color(1, 1, 1, 1)
            Rectangle(size=(size, size), texture=source)
        fbo.draw()
        return fbo

    def style_preview(self, style, source_key):
        """Small cached preview of a style, on the player's photo or a sample picture."""
        key = (style, source_key)
        if key not in self.style_fbos:
            source = self.photo_source if source_key == PHOTO else self.thumb(source_key)
            if source is None:
                return None
            # Read the pixels back into a plain texture: drawn directly, the Fbo texture shows upside down,
            # and RoundedRectangle ignores texture coordinates, so flipping them doesn't help.
            self.style_fbos[key] = self.texture_from(self.rgba_rows(source, 112, style), 112)
        return self.style_fbos[key]

    def apply_photo_style(self):
        """(Re)build the photo puzzle image in the current style and refresh the tiles."""
        if self.photo_source is None:
            return
        style = self.photo_style if (self.plus or self.photo_style == "original") else "original"
        data = self.rgba_rows(self.photo_source, PHOTO_PX, style)
        for key in [k for k in self.picture_cache if isinstance(k, tuple) and k[0] == PHOTO]:
            del self.picture_cache[key]
        self.picture_cache[PHOTO] = data
        self.photo_texture = self.texture_from(data, PHOTO_PX)
        if getattr(self, "picture", None) == PHOTO and getattr(self, "tiles", None):  # not during startup
            self.draw_tiles()

    def set_photo_style(self, style):
        if PHOTO_STYLES[style]["fs"] and not self.plus:
            self.open_plus()
            return
        self.photo_style = style
        self.apply_photo_style()
        self.save()
        self.redraw_modal()

    def pick_photo(self):
        if not self.picking:
            self.picking = True
            device.pick_photo(self.data_dir, self.photo_picked)

    def photo_picked(self, path, failed):
        self.picking = False
        name = os.path.basename(path) if path else ""
        if name and self.load_photo(name):
            device.remove_photos(self.data_dir, keep=name)
            self.photo_file = name
            self.play_picture(PHOTO)
            return
        if name:
            device.remove_photos(self.data_dir, keep=self.photo_file)
        if path or failed:
            self.toast("Couldn't open that photo. Try another one?")

    # ---------- Softslide Plus ----------
    def owns(self, item_id):
        item = ITEMS[item_id]
        if item.get("plus"):
            return bool(self.plus)
        if item.get("award"):  # earned with an achievement, never bought
            return item["award"] in self.unlocked
        return item_id in self.owned

    @property
    def available_pictures(self):
        plus = {p for p in PICTURES if GALLERY[p].get("plus")} if self.plus else set()
        rewards = {p for p in PICTURES if GALLERY[p].get("reward") and self.level >= GALLERY[p]["level"]}
        return self.owned_pictures | plus | rewards

    def open_plus(self):
        if self.modal:
            self.switch_modal("plus")
        else:
            self.open_modal("plus")

    def buy_plus(self):
        self.buying = True
        self.store_msg = ""
        self.billing.buy()

    def set_plus(self, owned):
        """Called by billing.Store on the Kivy thread whenever Google Play reports the entitlement."""
        if owned == self.plus:
            self.buying = False
            return
        self.plus = owned
        if owned:
            self.store_msg = "Thank you for supporting Softslide!" if self.buying else "Softslide Plus restored"
        else:  # refunded: put back free items
            for cat, item_id in list(self.equipped.items()):
                if ITEMS[item_id].get("plus"):
                    self.equipped[cat] = DEFAULTS[cat]
            if GALLERY.get(self.picture_choice, {}).get("plus"):
                self.picture_choice = RANDOM
            self.photo_style = "original"
            self.apply_photo_style()
        self.save()
        self.rebuild()
        if owned and not self.modal:  # e.g. a pending payment completed while playing
            self.toast(self.store_msg)
        if owned and self.buying:
            self.feedback("coin")
            self.effect_petals()
        self.buying = False

    def set_plus_price(self, price):
        self.plus_price = price
        if self.modal == "plus":
            self.redraw_modal()

    def plus_message(self, text, waiting=False):
        if not waiting:  # the purchase ended without Plus (cancelled, failed, unavailable)
            self.buying = False
        if self.modal:
            self.store_msg = text
            self.redraw_modal()
        else:
            self.toast(text)

    def choose_picture(self):
        choice = self.picture_choice
        if choice == PHOTO and self.photo_texture:
            return PHOTO
        if choice in self.available_pictures:
            return choice
        if not self.available_pictures:
            return PHOTO
        return random.choice(sorted(self.available_pictures))

    def has_pictures(self):
        """Is there anything to play in Picture mode: a picture or the player's photo?"""
        return bool(self.available_pictures) or getattr(self, "photo_texture", None) is not None

    def move_tile(self, v, r, c):
        tile = self.tiles[v]
        Animation.cancel_all(tile, "pos")
        Animation(pos=self.cell_pos(r, c), d=ANIM_TIME, t="out_cubic").start(tile)

    # ---------- game logic ----------
    def reset_state(self):
        for ev in self.events:
            ev.cancel()
        self.events.clear()
        # The Daily board belongs to the date it was dealt on, even if it's solved after midnight.
        self.board_date = datetime.date.today()
        if self.mode == "daily":
            self.n = n = daily.SIZE
            flat = daily.board(self.board_date)
            self.grid = [flat[r * n:(r + 1) * n] for r in range(n)]
            self.blank = divmod(flat.index(0), n)
        else:
            n = self.n
            self.grid = [[r * n + c + 1 for c in range(n)] for r in range(n)]
            self.grid[n - 1][n - 1] = 0
            self.blank = (n - 1, n - 1)
            self.shuffle(random)
        self.picture = self.choose_picture() if self.mode == "picture" else None
        self.moves, self.elapsed, self.started, self.reward = 0, 0.0, False, 0
        self.stars = self.stars_shown = self.level_bonus = self.hints_used = self.daily_bonus = 0
        self.picture_bonus, self.level_unlocks = 0, []
        # The no-numbers bonus needs numbers off from the start (previews are fine).
        self.numbers_seen = self.mode == "picture" and self.show_numbers
        self.cancel_preview_timer()
        self.cancel_hold()
        self.previewing = self.holding = False
        self.won = self.lost = self.celebrated = self.overlay_visible = self.new_best = False
        self.game_id += 1
        self.plan, self.plan_board, self.hint_value = [], None, None

    def new_game(self):
        if self.started and not self.won and self.streak:
            self.streak = 0
            self.save()
        if self.mode == "daily" and self.daily_locked():  # today's Daily is done: carry on with Chill
            self.mode, self.n = "classic", self.menu_n
            self.save()
        self.reset_state()
        tip = not self.modes_tip_shown and self.wins >= MODES_TIP_WINS
        if tip:
            self.modes_tip_shown = self.modes_glow = True
            self.save()
        self.rebuild()
        if tip:
            self.toast("New ways to play are waiting in Modes")
        for r, row in enumerate(self.grid):
            for c, v in enumerate(row):
                if v:
                    tile = self.tiles[v]
                    tile.opacity = 0
                    (Animation(opacity=0, d=(r + c) * 0.025) + Animation(opacity=1, d=0.2, t="out_quad")).start(tile)
        if self.guide_left:
            self.guide_next()  # first-time players keep their glowing guide on a fresh board

    def play_mode(self, mode):
        if mode == "daily" and self.daily_locked():
            self.toast(f"Today's puzzle is solved. A new one in {self.until_midnight()}")
            return
        if mode == "picture" and not self.has_pictures():  # nothing to slice yet: ask for a photo
            self.open_modal("gallery")
            self.store_msg = "Add your own photo to play"
            self.redraw_modal()
            return
        self.mode = mode
        if mode != "daily":
            self.n = self.menu_n
        self.modal = None
        self.save()
        self.new_game()
        if mode == "picture":
            self.preview_tip()

    def guide_next(self):
        """Make the best next tile glow, like a hint but free (first-time players only)."""
        if self.n > GUIDE_MAX_N:
            self.guide_left = 0
            return
        plan = solver.solve(self.flat(), self.n)
        if not plan or self.won:
            self.guide_left = 0
            return
        r, c = divmod(plan[0], self.n)
        self.hint_value = self.grid[r][c]
        if self.hint_value in self.tiles:
            self.tiles[self.hint_value].set_hint(True)

    # ---------- first-time "how to play" ----------
    def show_howto(self):
        self.popup_kind, self.popup_visible = "howto", True
        self.redraw_popup()
        fade_in(self.popup, 0.3)

    def close_howto(self):
        self.popup_visible = False
        self.popup_buttons.clear()
        fade_out(self.popup, self.redraw_popup)
        self.guide_left = GUIDED_MOVES
        self.guide_next()
        if getattr(self, "tip_label", None):
            self.tip_label.text = self.tip_text()

    def close_popup(self):
        (self.close_howto if self.popup_kind == "howto" else self.claim_daily)()

    def draw_howto(self):
        layer, cv = self.popup, self.popup.canvas
        self.rrect(cv, 40, 166, 440, 516, 26, hx(UI["shadow"]))
        self.bordered(cv, 40, 160, 440, 510, 26, hx(UI["panel"]), hx(UI["accent"]))
        self.label(layer, "HOW TO PLAY", DW / 2, 196, 28, (1, 1, 1, 1), bold=True, title=True)
        last = self.n * self.n - 1
        self.label(layer, f"Put the tiles in order, 1 to {last},", DW / 2, 232, 15, hx(UI["text"]))
        self.label(layer, "with the empty space bottom-right.", DW / 2, 252, 15, hx(UI["text"]))
        cell, gap = 38, 6
        size = 3 * cell + 2 * gap
        x0, y0 = DW / 2 - size / 2, 272
        skin = ITEMS[self.equipped["tiles"]]
        for i in range(9):  # a tiny solved board
            r, c = divmod(i, 3)
            x, y = x0 + c * (cell + gap), y0 + r * (cell + gap)
            if i == 8:
                self.rrect(cv, x, y, x + cell, y + cell, 8, hx(self.theme["slot"]))
                continue
            layer.add_widget(Tile(i + 1, i / 8, skin, cell * self.u, self.u, pos=self.pt(x, y + cell)))
        how = "Tap a tile next to the gap, or drag it" if TOUCH else "Click a tile next to the gap, or drag it"
        self.label(layer, how, DW / 2, 424, 13, hx(UI["text_soft"]))
        self.make_button(layer, 160, 444, 320, 488, "Let's go", self.close_howto, hx(UI["primary"]),
                         hx(UI["primary_hi"]), size=20, into=self.popup_buttons)

    def numbers_visible(self):
        return self.show_numbers or self.mode != "picture"

    def no_numbers_bonus(self):
        return self.mode == "picture" and not self.numbers_seen

    def toggle_numbers(self):
        self.show_numbers = not self.show_numbers
        if self.show_numbers and self.started:
            self.numbers_seen = True  # turned on mid-game: no bonus this board
        elif not self.show_numbers:
            self.numbers_seen = self.numbers_seen and self.started  # bonus only when off from the first move
        self.save()
        self.rebuild()

    # ---------- picture preview ----------
    def can_preview(self):
        return (self.mode == "picture" and not (self.won or self.lost)
                and not (self.modal or self.popup_visible or self.overlay_visible))

    def toggle_preview(self):
        (self.end_preview if self.previewing else self.start_preview)()

    def start_preview(self, seconds=PREVIEW_TIME):
        """Show the finished picture over the board. With seconds=None it stays until end_preview()."""
        if not self.can_preview():
            return
        if self.picture_tiles() is None:
            self.toast("This picture can't be shown")
            return
        self.cancel_preview_timer()
        self.previewing = True
        self.redraw_preview()
        fade_in(self.preview)
        if seconds:
            self.preview_event = Clock.schedule_once(self.end_preview, seconds)

    def end_preview(self, *_):
        self.cancel_preview_timer()
        if self.previewing:
            self.previewing = False
            fade_out(self.preview, self.redraw_preview, 0.2)

    def cancel_preview_timer(self):
        if self.preview_event:
            self.preview_event.cancel()
            self.preview_event = None

    def cancel_hold(self):
        if self.hold_event:
            self.hold_event.cancel()
            self.hold_event = None

    def hold_preview(self, *_):
        self.hold_event = None
        self.start_preview(None)
        if self.previewing:
            self.holding = True
            self.feedback("tap")

    def redraw_preview(self):
        self.preview.canvas.clear()
        if self.previewing:
            self.draw_preview_picture()

    def draw_preview_picture(self):
        key = (self.picture, "full")
        if key not in self.picture_cache:
            full = self.picture_cache.get(PHOTO) if self.picture == PHOTO else self.load_picture(self.picture)
            if full is None:
                return
            self.picture_cache[key] = self.texture_from(full, PHOTO_PX if self.picture == PHOTO else PIC_PX)
        x1, y1 = BOARD_X + PAD, BOARD_Y + PAD
        x2, y2 = BOARD_X + BOARD_SIZE - PAD, BOARD_Y + BOARD_SIZE - PAD
        # covers the whole board, so no tile edges show around the picture
        self.rrect(self.preview.canvas, BOARD_X, BOARD_Y, BOARD_X + BOARD_SIZE, BOARD_Y + BOARD_SIZE, 18,
                   hx(self.theme["panel"]))
        self.rrect(self.preview.canvas, x1, y1, x2, y2, 14, (1, 1, 1, 1), texture=self.picture_cache[key])

    # ---------- Daily lock: one solve per day ----------
    def daily_locked(self):
        """True once today's Daily is solved; it unlocks at local midnight."""
        return self.daily_done == datetime.date.today().isoformat()

    @staticmethod
    def until_midnight():
        now = datetime.datetime.now()
        left = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), datetime.time()) - now
        minutes = max(1, int(left.total_seconds() // 60))
        return f"{minutes // 60}h {minutes % 60}m" if minutes >= 60 else f"{minutes}m"

    def preview_tip(self):
        """Tell the player once how to see the finished picture."""
        if not self.preview_tip_shown:
            self.preview_tip_shown = True
            self.toast("Tap Preview or hold the board to see it")
            self.save()

    def play_picture(self, choice):
        self.picture_choice = choice
        self.play_mode("picture")

    def mode_line(self):
        name = MODES[self.mode]["name"]
        if self.mode == "daily":
            return f"{name}  ·  {self.board_date:%b %d}"
        extra = {"timed": f"  ·  {TIME_LIMIT[self.n] // 60}:{TIME_LIMIT[self.n] % 60:02d} limit",
                 "moves": f"  ·  {MOVE_LIMIT[self.n]} moves max"}.get(self.mode, "")
        return f"{name}  ·  {self.n} × {self.n}{extra}"

    def shuffle(self, rnd):
        # Random walk of the blank from the solved state guarantees a solvable board.
        prev = None
        while True:
            for _ in range(self.n ** 2 * 40):
                br, bc = self.blank
                options = [(br + dr, bc + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                           if 0 <= br + dr < self.n and 0 <= bc + dc < self.n
                           and (br + dr, bc + dc) != prev]
                prev = self.blank
                self.slide(*rnd.choice(options), animate=False)
            if not self.is_solved():
                return

    def slide(self, r, c, animate=True):
        """Slide the tile at (r, c) plus any tiles between it and the blank. Returns tiles moved."""
        br, bc = self.blank
        if (r == br) == (c == bc):
            return 0
        dr, dc = (br > r) - (br < r), (bc > c) - (bc < c)
        cr, cc, count = br, bc, 0
        while (cr, cc) != (r, c):
            pr, pc = cr - dr, cc - dc
            v = self.grid[pr][pc]
            self.grid[cr][cc] = v
            if animate:
                self.move_tile(v, cr, cc)
            cr, cc, count = pr, pc, count + 1
        self.grid[r][c] = 0
        self.blank = (r, c)
        return count

    def is_solved(self):
        flat = [v for row in self.grid for v in row]
        return flat == list(range(1, self.n * self.n)) + [0]

    def flat(self):
        return tuple(v for row in self.grid for v in row)

    def try_move(self, r, c):
        if self.won or self.lost or not (0 <= r < self.n and 0 <= c < self.n):
            return
        moved = self.slide(r, c)
        if not moved:
            return
        self.end_preview()  # e.g. an arrow key during a preview
        self.track_plan(r, c, moved)
        self.feedback("slide")
        self.started = True
        self.moves += moved
        if self.guide_left:
            self.guide_left -= 1
            if self.guide_left and not self.is_solved():
                self.guide_next()
            elif self.wins == 0 and getattr(self, "tip_label", None):
                self.tip_label.text = self.tip_text()
        if self.is_solved():
            self.win()
        elif self.mode == "moves" and self.moves >= MOVE_LIMIT[self.n]:
            self.lose("Out of moves!")
        self.update_hud()

    def win(self):
        self.won = True
        first_solve = False
        if not self.tutorial_done:
            self.tutorial_done = True
            self.guide_left = 0
            Clock.schedule_once(lambda dt: self.check_daily(), 2.6)  # the treat lands after the first win
        self.win_word = random.choice(WIN_WORDS)
        if self.mode == "daily":
            day = self.board_date.isoformat()
            first_solve = self.daily_done != day
            if first_solve:
                self.daily_done, self.daily_moves, self.daily_time = day, self.moves, int(self.elapsed)
                self.daily_count += 1
                self.daily_bonus = DAILY_CHALLENGE_BONUS
        else:
            key = str(self.n)
            self.new_best = key not in self.best or self.moves < self.best[key]
            if self.new_best:
                self.best[key] = self.moves
        if self.mode == "picture" and self.picture in PICTURES and self.picture not in self.gallery:
            self.gallery.add(self.picture)
            self.picture_bonus = PICTURE_BONUS
            self.toast(f"{GALLERY[self.picture]['name']} added to your gallery!")
        three, two = STAR_MOVES[self.n]
        self.stars = 3 if self.moves <= three else 2 if self.moves <= two else 1
        if self.mode == "daily" and first_solve:
            self.daily_stars = self.stars
        self.streak += 1
        self.wins += 1
        mult = STAR_MULT[self.stars] * (1 + self.streak_bonus()) * MODE_MULT.get(self.mode, 1)
        if self.no_numbers_bonus():
            mult *= NO_NUMBERS_MULT
        self.reward = (round(REWARD[self.n] * mult) + (NEW_BEST_BONUS if self.new_best else 0)
                       + self.daily_bonus + self.picture_bonus)
        self.xp += 10 * self.n * self.stars
        old_level = self.level
        while self.xp >= xp_needed(self.level):
            self.xp -= xp_needed(self.level)
            self.level += 1
            self.level_bonus += 10 * self.level
        self.level_unlocks = self.unlocked_between(old_level, self.level)
        self.coins += self.reward + self.level_bonus
        self.check_achievements()
        self.save()
        self.events.append(Clock.schedule_once(self.celebrate, ANIM_TIME + 0.06))

    def unlocked_between(self, old, new):
        """Ids that became available by going from level `old` to `new`: free pictures first, then things
        that can now be bought."""
        def fresh(info):
            return old < info.get("level", 0) <= new
        rewards = [p for p, info in GALLERY.items() if info.get("reward") and fresh(info)]
        pics = [p for p, info in GALLERY.items() if info["price"] and fresh(info) and p not in self.owned_pictures]
        items = [i for i, it in ITEMS.items() if it["price"] and fresh(it) and i not in self.owned]
        return (rewards + pics + items)[:UNLOCKS_SHOWN]

    def open_unlock(self, key):
        """Tapping an unlock in the win panel: play a free picture, or go to where the item is sold."""
        if GALLERY.get(key, {}).get("reward"):
            self.menu_n = self.n
            self.play_picture(key)
        elif key in GALLERY:
            self.open_modal("gallery")
        else:
            item = ITEMS[key]
            ids = [i["id"] for i in SHOP[item["cat"]]]
            self.store_tab, self.store_page = item["cat"], ids.index(key) // STORE_ROWS
            self.open_modal("store")

    def lose(self, msg):
        self.lost, self.fail_msg = True, msg
        self.feedback("lose")
        self.streak = 0
        self.save()
        self.events.append(Clock.schedule_once(self.show_overlay, 0.4))

    def check_achievements(self):
        for a in ACHIEVEMENTS:
            if a["id"] not in self.unlocked and a["test"](self):
                self.unlocked.add(a["id"])
                self.coins += a["reward"]
                if a.get("unlocks"):
                    self.toast(f"Achievement: {a['name']}  ·  {a['unlocks']} unlocked!")
                    self.feedback("coin")
                else:
                    self.toast(f"Achievement: {a['name']}  +{a['reward']} coins")

    # ---------- hints ----------
    def hint(self):
        if self.won or self.lost or self.hint_busy:
            return
        if self.coins < HINT_COST:
            self.toast(f"A hint costs {HINT_COST} coins")
            return
        board = self.flat()
        if self.plan and self.plan_board == board:
            self.show_hint()
            return
        self.hint_busy = True
        gid, n = self.game_id, self.n

        def work():
            try:
                plan = solver.solve(board, n)
            except Exception:  # never leave hint_busy stuck: hint_ready reports "No hint available"
                plan = []
            Clock.schedule_once(lambda dt: self.hint_ready(gid, board, plan))
        threading.Thread(target=work, daemon=True).start()

    def hint_ready(self, gid, board, plan):
        self.hint_busy = False
        if gid != self.game_id or board != self.flat() or self.won or self.lost:
            return
        self.plan, self.plan_board = plan, board
        self.show_hint()

    def show_hint(self):
        if not self.plan:
            self.toast("No hint available")
            return
        r, c = divmod(self.plan[0], self.n)
        value = self.grid[r][c]
        if value == self.hint_value:
            return
        if self.coins < HINT_COST:  # coins may have been spent while the solver was running
            self.toast(f"A hint costs {HINT_COST} coins")
            return
        self.coins -= HINT_COST
        self.hints_used += 1
        self.hint_value = value
        self.tiles[value].set_hint(True)
        self.feedback("hint")
        self.save()
        self.update_hud()

    def track_plan(self, r, c, moved):
        """Advance the cached hint plan if the player followed it, otherwise drop it."""
        if self.hint_value in self.tiles:
            self.tiles[self.hint_value].set_hint(False)
        self.hint_value = None
        if self.plan and moved == 1 and self.plan[0] == r * self.n + c:
            self.plan.pop(0)
            self.plan_board = self.flat()
        else:
            self.plan, self.plan_board = [], None

    def move_dir(self, name):
        br, bc = self.blank
        dr, dc = DIRS[name]
        self.try_move(br + dr, bc + dc)

    def drag(self, x, y, name):
        """Swipe from design point (x, y). On a tile, only that tile and any between it and the gap move, and
        only toward the gap. Starting on the gap or outside the board moves the tile next to the gap."""
        if BOARD_X <= x <= BOARD_X + BOARD_SIZE and BOARD_Y <= y <= BOARD_Y + BOARD_SIZE:
            step = self.cell + GAP
            # the nearest cell, so a drag that starts in the thin space between tiles still counts
            c, r = (max(0, min(self.n - 1, int((v + GAP / 2) // step)))
                    for v in (x - BOARD_X - PAD, y - BOARD_Y - PAD))
            br, bc = self.blank
            if (r, c) != (br, bc):
                dr, dc = DIRS[name]  # from the gap to the tile that this direction moves
                if ((r > br) - (r < br), (c > bc) - (c < bc)) == (dr, dc):
                    self.try_move(r, c)
                return
        self.move_dir(name)

    def tick(self, dt):
        if self.started and not (self.won or self.lost or self.modal or self.popup_visible):
            self.elapsed += dt
            if self.mode == "timed" and self.elapsed >= TIME_LIMIT[self.n]:
                self.elapsed = TIME_LIMIT[self.n]
                self.lose("Time's up!")
            self.update_hud()

    def streak_bonus(self):
        return min(STREAK_CAP, STREAK_STEP * (self.streak - 1))

    def update_hud(self):
        t = int(self.elapsed)
        if self.mode == "timed":
            t = max(0, math.ceil(TIME_LIMIT[self.n] - self.elapsed))
            self.stat["TIME"].color = hx("#ff6b6b") if t <= 10 else (1, 1, 1, 1)
        self.stat["TIME"].text = f"{t // 60}:{t % 60:02d}"
        moves = f"{self.moves}/{MOVE_LIMIT[self.n]}" if self.mode == "moves" else str(self.moves)
        self.stat["MOVES"].text = moves
        self.stat["MOVES"].font_size = (21 if len(moves) <= 5 else 15) * self.u
        if self.mode == "daily":
            best = self.daily_moves if self.daily_done == self.board_date.isoformat() else None
        else:
            best = self.best.get(str(self.n))
        self.stat["BEST"].text = str(best) if best else "—"
        if self.xp_fill:
            self.xp_label.text = f"{self.xp}/{xp_needed(self.level)} XP"
        self.draw_counters()
        target = self.xp / xp_needed(self.level)
        if (self.coins_shown, self.lvl_shown, self.frac_shown) != (self.coins, self.level, target):
            if not self.counter_event:
                self.counter_event = Clock.schedule_interval(self.step_counters, 0)

    def draw_counters(self):
        self.stat["COINS"].text = str(round(self.coins_shown))
        if self.xp_fill:
            w = max(10, 290 * self.frac_shown) if self.frac_shown > 0 else 0
            self.xp_fill.size = (w * self.u, 10 * self.u)
            self.lv_label.text = f"LV {self.lvl_shown}"
            self.lv_label.texture_update()
            self.lv_label.size = self.lv_label.texture_size

    def step_counters(self, dt):
        """Ease the coin counter and XP bar toward their real values (wrapping the bar on level-up)."""
        k = min(1.0, dt * 9)
        diff = self.coins - self.coins_shown
        self.coins_shown = float(self.coins) if abs(diff) < 1 else self.coins_shown + diff * k
        target = self.xp / xp_needed(self.level)
        if self.lvl_shown < self.level:
            self.frac_shown += (1 - self.frac_shown) * k + 0.01
            if self.frac_shown >= 1:
                self.lvl_shown, self.frac_shown = self.lvl_shown + 1, 0.0
        else:
            self.lvl_shown = self.level
            d = target - self.frac_shown
            self.frac_shown = target if abs(d) < 0.003 else self.frac_shown + d * k
        self.draw_counters()
        if (self.coins_shown, self.lvl_shown, self.frac_shown) == (self.coins, self.level, target):
            self.counter_event = None
            return False

    # ---------- win effects ----------
    def celebrate(self, *_):
        self.celebrated = True
        self.make_tile(self.n * self.n, self.n - 1, self.n - 1)
        fade_in(self.tiles[self.n * self.n], 0.35)
        effects = {"confetti": self.effect_confetti, "gold_rush": self.effect_gold_rush,
                   "fireworks": self.effect_fireworks, "love": self.effect_love, "snow": self.effect_snow,
                   "butterflies": self.effect_butterflies, "petals": self.effect_petals,
                   "starlight": self.effect_starlight, "jewel_rain": self.effect_jewel_rain}
        effects[self.equipped["fx"]]()
        self.feedback("win")
        self.events.append(Clock.schedule_once(self.show_overlay, 0.9))

    def show_overlay(self, *_):
        self.overlay_visible = True
        self.redraw_overlay()
        fade_in(self.overlay, 0.25)
        for i in range(self.stars if self.won else 0):
            self.events.append(Clock.schedule_once(self.reveal_star, 0.3 + 0.3 * i))

    def reveal_star(self, *_):
        self.stars_shown += 1
        self.feedback(f"star{self.stars_shown}")
        self.redraw_overlay()

    def redraw_overlay(self):
        self.overlay.clear_widgets()
        self.overlay.canvas.clear()
        self.overlay_buttons.clear()
        if self.overlay_visible:
            self.draw_overlay()

    def draw_overlay(self):
        cx, cy = BOARD_X + BOARD_SIZE / 2, BOARD_Y + BOARD_SIZE / 2
        cv, layer = self.overlay.canvas, self.overlay
        if self.lost:
            self.rrect(cv, cx - 150, cy - 64, cx + 150, cy + 76, 24, hx(UI["shadow"]))
            self.bordered(cv, cx - 150, cy - 70, cx + 150, cy + 70, 24, hx(UI["lost"]), hx(UI["lost_border"]))
            self.label(layer, self.fail_msg, cx, cy - 28, 36, (1, 1, 1, 1), bold=True, title=True)
            self.label(layer, "So close! Take a breath, you've got this.", cx, cy + 10, 14, hx(UI["text"]))
            self.label(layer, "Tap to try again", cx, cy + 44, 16, hx("#ffd166"), bold=True)
            return
        share = self.mode == "daily"
        below = 80 if self.level_unlocks else 0  # room for the thumbnails of what a level-up unlocked
        credit = art_credit(self.picture) if self.mode == "picture" and self.picture else None
        if credit:  # a line naming the artwork and its artist
            below += 24
        bottom = cy + (172 if share else 124) + below
        if below:  # keep the taller panel centered on the board
            shift = (bottom - cy - 124) / 2
            cy, bottom = cy - shift, bottom - shift
        self.rrect(cv, cx - 160, cy - 118, cx + 160, bottom + 6, 24, hx(UI["shadow"]))
        self.bordered(cv, cx - 160, cy - 124, cx + 160, bottom, 24, hx(UI["overlay"]), hx(UI["accent"]))
        if share:
            self.make_button(layer, cx - 80, cy + 120 + below, cx + 80, cy + 158 + below, "Share", self.share_daily,
                             hx(UI["primary"]), hx(UI["primary_hi"]), size=17, into=self.overlay_buttons)
        for i in range(3):
            big = i == 1
            sx, sy, r = cx + (i - 1) * 58, cy - 86 - (6 if big else 0), 26 if big else 21
            lit = i < self.stars_shown
            self.star(cv, sx, sy + 2, r + 3, hx("#e6a100" if lit else UI["star_shadow"]))
            self.star(cv, sx, sy, r, hx("#ffd166" if lit else UI["star_off"]))
        self.label(layer, self.win_word, cx, cy - 30, 40, (1, 1, 1, 1), bold=True, title=True)
        t = int(self.elapsed)
        moves = f"{self.moves} move{'s' if self.moves != 1 else ''}"
        self.label(layer, f"{moves}  ·  {t // 60}:{t % 60:02d}", cx, cy + 4, 18, hx(UI["text"]))
        self.coin_amount(layer, f"+{self.reward}", cx, cy + 36, 22)
        details = [f"{self.stars} star{'s' if self.stars != 1 else ''} x{STAR_MULT[self.stars]:g}"]
        if self.streak > 1:
            details.append(f"Streak +{round(self.streak_bonus() * 100)}%")
        if self.mode in MODE_MULT:
            details.append(f"{MODES[self.mode]['name']} x{MODE_MULT[self.mode]:g}")
        if self.new_best:
            details.append(f"Best +{NEW_BEST_BONUS}")
        if self.daily_bonus:
            details.append(f"Daily +{self.daily_bonus}")
        if self.picture_bonus:
            details.append(f"New art +{self.picture_bonus}")
        if self.no_numbers_bonus():
            details.append(f"No numbers x{NO_NUMBERS_MULT:g}")
        self.label(layer, " · ".join(details), cx, cy + 64, 12, hx(UI["text_soft"]))
        if self.level_bonus:
            msg, col = f"LEVEL UP!  Level {self.level}  +{self.level_bonus}", hx("#ffd166")
        elif self.stars < 3:
            msg, col = f"3 stars: solve in {STAR_MOVES[self.n][0]} moves or less", hx(UI["text_muted"])
        else:
            msg, col = "Flawless. Tap for another one", hx("#7fe0c0")
        self.label(layer, msg, cx, cy + 98, 16, col, bold=True)
        if credit:
            self.label(layer, f"{credit[0]}  ·  {credit[1]}", cx, cy + 124, 13, hx(UI["text_soft"]))
        if self.level_unlocks:
            self.draw_unlocks(cx, cy + 116 + (24 if credit else 0))

    def draw_unlocks(self, cx, y):
        """A row of tappable thumbnails: what the level-up unlocked, with "Free!" or its price below."""
        layer, cv, keys = self.overlay, self.overlay.canvas, self.level_unlocks
        s, gap = (56, 14) if len(keys) <= 4 else (42, 9)
        x = cx - (len(keys) * s + (len(keys) - 1) * gap) / 2
        y += (56 - s) / 2
        for key in keys:
            info = GALLERY.get(key) or ITEMS[key]
            free = info.get("reward")
            tint = self.rrect(cv, x - 2, y - 2, x + s + 2, y + s + 2, 14, hx("#ffd166" if free else UI["card_border"]))
            if key in GALLERY:
                tex = self.thumb(key)
                self.rrect(cv, x, y, x + s, y + s, 12, (1, 1, 1, 1) if tex else hx(UI["preview"]), texture=tex)
            else:
                self.draw_preview(info, x, y, s, layer)
            if free:
                self.label(layer, "Free!", x + s / 2, y + s + 14, 12, hx("#7fe0c0"), bold=True)
            else:
                self.coin_amount(layer, info["price"], x + s / 2, y + s + 14, 11)
            self.overlay_buttons.append({"box": (x - 2, y - 2, x + s + 2, y + s + 22), "tint": tint, "label": None,
                                         "action": lambda k=key: self.open_unlock(k),
                                         "color": tuple(tint.rgba), "hover": (1, 1, 1, 1)})
            x += s + gap

    def share_text(self, saved=False):
        """Daily share text for the board just solved, or (saved=True) today's stored result."""
        if saved:
            date, stars, moves, t = datetime.date.today(), self.daily_stars, self.daily_moves, self.daily_time
        else:
            date, stars, moves, t = self.board_date, self.stars, self.moves, int(self.elapsed)
        star_text = "★" * stars + "☆" * (3 - stars)  # BMP-only characters; Android's bridge needs that
        lines = [f"Softslide Daily #{daily.number(date)}", f"{star_text}  {moves} moves · {t // 60}:{t % 60:02d}",
                 "Can you beat it?"]
        return "\n".join(lines + ([SHARE_URL] if SHARE_URL else []))

    def share_daily(self, saved=False):
        result = device.share_text(self.share_text(saved), "Share your result")
        if result == "copied":
            self.toast("Result copied. Paste it anywhere!")
        elif result is None:
            self.toast("Sharing isn't available here")

    def spawn(self, shape, color, x, y, vx, vy, w, h=0.0, gravity=0.35, drag=0.99, va=0.0, life=None, a=None):
        with self.fx.canvas:
            tint = Color(*color)
            g = Quad(points=[0] * 8) if shape == "quad" else Ellipse(size=(0, 0))
        self.particles.append(dict(shape=shape, tint=tint, g=g, x=x, y=y, vx=vx, vy=vy, w=w, h=h,
                                   gravity=gravity, drag=drag, va=va, life=life, age=0.0,
                                   a=random.uniform(0, math.pi) if a is None else a))
        if not self.fx_event:
            self.fx_event = Clock.schedule_interval(self.step_particles, 0)

    def effect_butterflies(self):
        u = self.u
        colors = ITEMS["butterflies"]["swatch"]
        for _ in range(30):
            x = random.uniform(self.x + 30 * u, self.right - 30 * u)
            y = self.oy + random.uniform(-120, 140) * u
            vx, vy = random.uniform(-1.2, 1.2) * u, random.uniform(2.0, 4.0) * u
            w, a, va = random.uniform(7, 11) * u, random.uniform(0, math.pi), random.uniform(0.22, 0.35)
            col = hx(random.choice(colors))
            for side in (-1, 1):
                self.spawn("wing", col, x, y, vx, vy, w, side, gravity=-0.03, drag=1.0, va=va, a=a, life=4.5)

    def effect_confetti(self):
        u = self.u
        for i in range(180):
            left = i % 2 == 0
            self.spawn("quad", hx(random.choice(CONFETTI)), self.x if left else self.right, self.oy,
                       random.uniform(2, 9) * u * (1 if left else -1), random.uniform(11, 20) * u,
                       random.uniform(4, 7) * u, random.uniform(2, 4) * u, va=random.uniform(-0.3, 0.3))

    def effect_gold_rush(self):
        u = self.u
        for _ in range(140):
            self.spawn("coin", hx(random.choice(GOLD)), random.uniform(self.x, self.right),
                       self.top + random.uniform(10, 520) * u, random.uniform(-0.8, 0.8) * u,
                       -random.uniform(2, 5) * u, random.uniform(6, 10) * u,
                       gravity=0.12, va=random.uniform(0.08, 0.25))

    def effect_fireworks(self):
        for i in range(6):
            self.events.append(Clock.schedule_once(lambda dt: self.firework_burst(), i * 0.3))

    def firework_burst(self):
        u = self.u
        x, y = self.pt(random.uniform(90, 390), random.uniform(130, 420))
        hue = random.random()
        for k in range(72):
            ang = 2 * math.pi * k / 72 + random.uniform(-0.05, 0.05)
            sp = random.uniform(2.5, 7.5) * u
            self.spawn("dot", hsv(hue + random.uniform(-0.06, 0.06), random.uniform(0.3, 0.8), 1.0), x, y,
                       math.cos(ang) * sp, math.sin(ang) * sp, random.uniform(2.5, 4.5) * u,
                       gravity=0.06, drag=0.95, life=random.uniform(0.9, 1.4))

    def effect_love(self):
        u = self.u
        x, y = self.pt(DW / 2, BOARD_Y + BOARD_SIZE / 2)
        colors = ITEMS["love"]["swatch"]
        for k in range(72):
            t = 2 * math.pi * k / 72
            hx_, hy_ = 16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            self.spawn("dot", hx("#ff3d6e"), x, y, hx_ * 0.45 * u, hy_ * 0.45 * u, 4 * u,
                       gravity=0, drag=0.95, life=1.8)
        for _ in range(110):
            ang, sp = random.uniform(0, 2 * math.pi), random.uniform(3, 11) * u
            self.spawn("dot", hx(random.choice(colors)), x, y, math.cos(ang) * sp, math.sin(ang) * sp + 3 * u,
                       random.uniform(2.5, 5) * u, gravity=0.12, drag=0.96, life=random.uniform(1.2, 2.0))

    def effect_snow(self):
        u = self.u
        for _ in range(170):
            self.spawn("dot", (1, 1, 1, random.uniform(0.6, 1.0)), random.uniform(self.x, self.right),
                       self.top + random.uniform(0, 500) * u, random.uniform(-0.7, 0.7) * u,
                       -random.uniform(2, 4) * u, random.uniform(1.5, 4) * u, gravity=0, drag=1.0)

    def effect_petals(self):
        """Petals tumbling down (the coin shape flips its width, which reads as a turning petal)."""
        u = self.u
        colors = ITEMS["petals"]["swatch"]
        for _ in range(130):
            self.spawn("coin", hx(random.choice(colors)), random.uniform(self.x, self.right),
                       self.top + random.uniform(10, 560) * u, random.uniform(-1.4, 1.4) * u,
                       -random.uniform(1.2, 2.6) * u, random.uniform(4, 7) * u,
                       gravity=0.04, drag=0.995, va=random.uniform(0.05, 0.14))

    def effect_jewel_rain(self):
        """Tumbling gems and gold coins, then a golden sparkle burst over the board."""
        u = self.u
        colors = ITEMS["jewel_rain"]["swatch"]
        for _ in range(120):
            self.spawn("coin", hx(random.choice(colors)), random.uniform(self.x, self.right),
                       self.top + random.uniform(10, 520) * u, random.uniform(-0.9, 0.9) * u,
                       -random.uniform(2, 4.5) * u, random.uniform(5, 9) * u,
                       gravity=0.1, va=random.uniform(0.08, 0.22))
        x, y = self.pt(DW / 2, BOARD_Y + BOARD_SIZE / 2)
        for _ in range(70):
            ang, sp = random.uniform(0, 2 * math.pi), random.uniform(2, 7) * u
            self.spawn("dot", hx(random.choice(("#ffd166", "#fff3c4", "#ffffff"))), x, y, math.cos(ang) * sp,
                       math.sin(ang) * sp, random.uniform(1.5, 3.5) * u, gravity=0.03, drag=0.95,
                       life=random.uniform(0.8, 1.5))

    def effect_starlight(self):
        for i in range(3):
            self.events.append(Clock.schedule_once(lambda dt: self.starlight_burst(), i * 0.28))

    def starlight_burst(self):
        u = self.u
        x, y = self.pt(DW / 2 + random.uniform(-90, 90), BOARD_Y + BOARD_SIZE / 2 + random.uniform(-90, 90))
        colors = ITEMS["starlight"]["swatch"]
        for _ in range(60):
            ang, sp = random.uniform(0, 2 * math.pi), random.uniform(1.5, 6.5) * u
            self.spawn("dot", hx(random.choice(colors)), x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                       random.uniform(1.5, 3.5) * u, gravity=0.02, drag=0.96, life=random.uniform(0.8, 1.6))

    def step_particles(self, dt):
        f = min(dt * 60, 3)
        u = self.u
        alive = []
        for p in self.particles:
            drag = p["drag"] ** f
            p["vx"] *= drag
            p["vy"] = p["vy"] * drag - p["gravity"] * u * f
            p["x"] += p["vx"] * f
            p["y"] += p["vy"] * f
            p["a"] += p["va"] * f
            p["age"] += dt
            if p["y"] < self.y - 40 * u or (p["life"] and p["age"] > p["life"]):
                p["tint"].a = 0
                continue
            x, y, w = p["x"], p["y"], p["w"]
            if p["shape"] == "quad":
                ca, sa = math.cos(p["a"]), math.sin(p["a"])
                h = p["h"] * abs(math.sin(p["a"] * 2)) + u
                pts = []
                for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h)):
                    pts += [x + dx * ca - dy * sa, y + dx * sa + dy * ca]
                p["g"].points = pts
            elif p["shape"] == "coin":
                cw = w * abs(math.cos(p["a"])) + u
                p["g"].pos, p["g"].size = (x - cw, y - w), (2 * cw, 2 * w)
            elif p["shape"] == "wing":
                # h holds the side (-1 left, 1 right); wings hinge at the body and flap via the angle
                cw = w * abs(math.cos(p["a"])) + u
                p["g"].pos, p["g"].size = (x - 2 * cw if p["h"] < 0 else x, y - 0.8 * w), (2 * cw, 1.6 * w)
            else:
                p["g"].pos, p["g"].size = (x - w, y - w), (2 * w, 2 * w)
                if p["life"]:
                    p["tint"].a = 1 - p["age"] / p["life"]
            alive.append(p)
        self.particles = alive
        if not alive:
            self.fx.canvas.clear()
            self.fx_event = None
            return False

    # ---------- toasts ----------
    def toast(self, text):
        self.toasts.append(text)
        if not self.toast_text:
            self.next_toast()

    def next_toast(self, *_):
        self.toast_text = self.toasts.pop(0) if self.toasts else ""
        self.redraw_toast()
        if self.toast_text:
            fade_in(self.toast_layer)
            Clock.schedule_once(lambda dt: fade_out(self.toast_layer, lambda: None, 0.25), 2.1)
            Clock.schedule_once(self.next_toast, 2.4)

    def redraw_toast(self):
        self.toast_layer.clear_widgets()
        self.toast_layer.canvas.clear()
        if self.toast_text:
            self.draw_toast()

    def draw_toast(self):
        cv = self.toast_layer.canvas
        self.rrect(cv, 40, 12, 440, 54, 21, hx(UI["shadow"]))
        self.bordered(cv, 40, 8, 440, 50, 21, hx(UI["card"]), hx("#ffd166"))
        self.label(self.toast_layer, self.toast_text, DW / 2, 29, 15, (1, 1, 1, 1), bold=True)

    # ---------- modals: store, game modes, achievements ----------
    def open_modal(self, kind):
        if kind == "modes" and (self.modes_glow or not self.modes_tip_shown):
            self.modes_tip_shown, self.modes_glow = True, False  # found it: no tip needed (any more)
            self.save()
            self.rebuild()
        self.modal, self.store_msg, self.menu_n, self.gallery_page = kind, "", self.n, 0
        self.redraw_modal()
        fade_in(self.store, 0.18)

    def switch_modal(self, kind):
        """Go to another modal without resetting the board size picked in the modes menu."""
        self.modal, self.store_msg, self.gallery_page = kind, "", 0
        self.redraw_modal()

    def close_modal(self):
        self.modal = None
        self.modal_buttons.clear()
        fade_out(self.store, self.redraw_modal, 0.12)

    def redraw_modal(self):
        self.store.clear_widgets()
        self.store.canvas.clear()
        self.modal_buttons.clear()
        if self.modal:
            with self.centered():
                self.draw_modal()

    def draw_modal(self):
        layer, cv = self.store, self.store.canvas
        with cv:
            Color(0.06, 0.02, 0.08, 0.78)
            Rectangle(pos=self.pos, size=self.size)
        self.rrect(cv, 20, 26, 460, 684, 26, hx(UI["shadow"]))
        self.bordered(cv, 20, 20, 460, 678, 26, hx(UI["panel"]), hx(UI["accent"]))
        title = {"store": "STORE", "modes": "GAME MODE", "awards": "ACHIEVEMENTS", "gallery": "GALLERY",
                 "plus": "SOFTSLIDE PLUS", "photo": "YOUR PHOTO", "credits": "ART CREDITS",
                 "award_set": AWARD_SETS.get(getattr(self, "award_view", None), ("SET",))[0].upper()}[self.modal]
        self.label(layer, title, DW / 2, 56, 30, (1, 1, 1, 1), bold=True, title=True)
        {"store": self.draw_store, "modes": self.draw_modes, "awards": self.draw_awards,
         "gallery": self.draw_gallery, "plus": self.draw_plus, "photo": self.draw_photo, "credits": self.draw_credits,
         "award_set": self.draw_award_set}[self.modal]()
        self.make_button(layer, 170, 630, 310, 664, "Close", self.close_modal, hx(UI["lilac"]), hx(UI["lilac_hi"]),
                         size=16, into=self.modal_buttons)

    @staticmethod
    def toggle_colors(on):
        return (hx(UI["primary"]), hx(UI["primary_hi"])) if on else (hx(UI["tab"]), hx(UI["tab_hi"]))

    def set_tab(self, tab):
        self.store_tab, self.store_page, self.store_msg = tab, 0, ""
        self.redraw_modal()

    def set_page(self, delta):
        self.store_page, self.store_msg = self.store_page + delta, ""
        self.redraw_modal()

    def store_pages(self, tab):
        return (len(SHOP[tab]) + STORE_ROWS - 1) // STORE_ROWS

    def turn_page(self, delta):
        """Swipe left/right in a paged menu. The Store carries on into the next or previous tab."""
        old = self.store_tab, self.store_page, self.gallery_page
        if self.modal == "store":
            tabs = [cat for cat, _ in TABS]
            page, tab = self.store_page + delta, tabs.index(self.store_tab)
            if 0 <= page < self.store_pages(self.store_tab):
                self.store_page = page
            elif 0 <= tab + delta < len(tabs):
                self.store_tab = tabs[tab + delta]
                self.store_page = 0 if delta > 0 else self.store_pages(self.store_tab) - 1
        elif self.modal == "gallery":
            self.gallery_page = max(0, min(self.gallery_page + delta, self.gallery_pages - 1))
        if old != (self.store_tab, self.store_page, self.gallery_page):
            self.store_msg = ""
            self.feedback("tap")
            self.redraw_modal()

    def leave_game(self):
        """Close the game; on Android it moves to the background, like the home button."""
        self.save()
        if self.modal:
            self.close_modal()
        if not device.move_to_background():
            App.get_running_app().stop()

    def set_menu_size(self, n):
        self.menu_n = n
        self.redraw_modal()

    def buy(self, item):
        if item.get("plus"):
            self.open_plus()
            return
        if item.get("award"):
            self.award_msg(item)
            return
        if self.level < item.get("level", 0) or item["id"] in self.owned:
            return
        if self.coins < item["price"]:
            self.store_msg = f"You need {item['price'] - self.coins} more coins for {item['name']}"
            self.redraw_modal()
            return
        self.coins -= item["price"]
        self.owned.add(item["id"])
        self.feedback("coin")
        self.check_achievements()
        self.equip(item)
        self.store_msg = f"Unlocked {item['name']}!"
        self.redraw_modal()

    def equip(self, item):
        self.equipped[item["cat"]] = item["id"]
        self.store_msg = f"{item['name']} equipped"
        self.save()
        self.rebuild()

    def award_msg(self, item):
        name = next(a["name"] for a in ACHIEVEMENTS if a["id"] == item["award"])
        self.store_msg = f"Earn the {name} achievement to unlock {item['name']}"
        self.redraw_modal()

    def locked_msg(self, item):
        self.store_msg = f"Reach level {item['level']} to unlock {item['name']}"
        self.redraw_modal()

    def draw_store(self):
        layer = self.store
        self.coin_amount(layer, self.coins, DW / 2, 92, 20)
        tw = (400 - 16) / 3
        for i, (cat, title) in enumerate(TABS):
            x1 = 40 + i * (tw + 8)
            self.make_button(layer, x1, 116, x1 + tw, 152, title, lambda c=cat: self.set_tab(c),
                             *self.toggle_colors(cat == self.store_tab), size=15, into=self.modal_buttons)
        items = SHOP[self.store_tab]
        pages = self.store_pages(self.store_tab)
        page = self.store_page = max(0, min(self.store_page, pages - 1))
        for i, item in enumerate(items[page * STORE_ROWS:(page + 1) * STORE_ROWS]):
            self.draw_store_row(item, 168 + i * 72)
        if self.store_msg:
            self.label(layer, self.store_msg, DW / 2, 612, 14, hx("#ffd166"), bold=True)
        if pages > 1:
            self.label(layer, f"{page + 1}/{pages}", 140, 647, 13, hx(UI["text_soft"]), bold=True)
            if page > 0:
                self.make_button(layer, 40, 630, 110, 664, "<", lambda: self.set_page(-1),
                                 *self.toggle_colors(False), size=18, into=self.modal_buttons)
            if page < pages - 1:
                self.make_button(layer, 370, 630, 440, 664, ">", lambda: self.set_page(1),
                                 *self.toggle_colors(True), size=18, into=self.modal_buttons)

    def draw_modes(self):
        layer, cv = self.store, self.store.canvas
        today = datetime.date.today().isoformat()
        icons = {"classic": UI["primary"], "daily": UI["gold"], "picture": UI["mint"], "timed": UI["peach"],
                 "moves": UI["lilac"]}
        for i, (mid, m) in enumerate(MODES.items()):
            y = 86 + i * 72
            current = mid == self.mode
            self.bordered(cv, 40, y, 440, y + 64, 16, hx(UI["card"]),
                          hx("#ffd166" if current else UI["card_border"]), 2 if current else 1)
            self.rrect(cv, 54, y + 14, 90, y + 50, 18, hx(icons[mid]))
            self.label(layer, m["name"][0], 72, y + 32, 18, (1, 1, 1, 1), bold=True)
            tag = m["tag"]
            locked = mid == "daily" and self.daily_done == today
            if locked:
                tag = f"Solved in {self.daily_moves} moves · new in {self.until_midnight()}"
                for k in range(3):  # today's stars next to the name
                    self.star(cv, 222 + k * 17, y + 22, 7, hx("#ffd166" if k < self.daily_stars else UI["star_off"]))
            self.label(layer, m["name"], 104, y + 22, 17, (1, 1, 1, 1), bold=True, left=True)
            self.label(layer, tag, 104, y + 44, 12, hx(UI["text_soft"]), left=True)
            if mid == "picture":  # pictures are chosen in the gallery
                text, action = "Pick", lambda: self.switch_modal("gallery")
            elif locked:
                text, action = "Share", lambda: self.share_daily(saved=True)
            else:
                text, action = "Play", lambda k=mid: self.play_mode(k)
            self.make_button(layer, 352, y + 12, 430, y + 52, text, action,
                             *self.toggle_colors(True), size=15, into=self.modal_buttons)
        self.label(layer, "BOARD SIZE", DW / 2, 462, 12, hx(UI["text_muted"]), bold=True)
        bw = (400 - 24) / 4
        for i, n in enumerate(SIZES):
            x1 = 40 + i * (bw + 8)
            self.make_button(layer, x1, 476, x1 + bw, 514, f"{n} × {n}", lambda k=n: self.set_menu_size(k),
                             *self.toggle_colors(n == self.menu_n), size=15, into=self.modal_buttons)
        self.label(layer, "The Daily is always 4 × 4  ·  Numbers: shown on picture tiles", DW / 2, 534, 12, hx(UI["text_muted"]))
        toggles = [("Sound", self.sound_on, self.toggle_sound), ("Numbers", self.show_numbers, self.toggle_numbers)]
        if device.ANDROID:
            toggles.append(("Haptics", self.haptics_on, self.toggle_haptics))
        tw = (400 - 8 * len(toggles)) / (len(toggles) + 1)  # the toggles and Exit share the row
        self.make_button(layer, 440 - tw, 558, 440, 600, "Exit game", self.leave_game,
                         *self.toggle_colors(False), size=13, into=self.modal_buttons)
        for i, (name, on, action) in enumerate(toggles):
            x1 = 40 + i * (tw + 8)
            self.make_button(layer, x1, 558, x1 + tw, 600, f"{name}: {'on' if on else 'off'}", action,
                             *self.toggle_colors(on), size=13, into=self.modal_buttons)

    def draw_gallery(self):
        layer = self.store
        free = [p for p in PICTURES if not GALLERY[p].get("plus")]
        pages = [[PHOTO] + ([RANDOM] if PICTURES else []) + free]
        pages[0], extra = pages[0][:GALLERY_PAGE], pages[0][GALLERY_PAGE:]
        while extra:
            pages.append(extra[:GALLERY_PAGE])
            extra = extra[GALLERY_PAGE:]
        plus_pics = [p for p in PICTURES if GALLERY[p].get("plus")]
        if plus_pics:
            pages.append(plus_pics)
        self.gallery_pages = len(pages)
        page = self.gallery_page = max(0, min(self.gallery_page, len(pages) - 1))
        plus_page = bool(plus_pics) and page == len(pages) - 1
        if plus_page:
            self.label(layer, "Garden Gallery  ·  Plus", 150, 92, 15, hx(UI["lilac_hi"]), bold=True)
        else:
            solvable = self.available_pictures
            self.label(layer, f"{len(self.gallery & solvable)} / {len(solvable)} solved", 150, 92, 15,
                       hx("#ffd166"), bold=True)
        if COIN_PICTURES and any(GALLERY[p]["price"] for p in COIN_PICTURES):
            self.coin_amount(layer, self.coins, 340, 92, 18)
        else:
            self.make_button(layer, 330, 76, 440, 108, "Credits", lambda: self.switch_modal("credits"),
                             *self.toggle_colors(False), size=14, into=self.modal_buttons)
        cw, ch = (400 - 30) / 4, 150
        for i, key in enumerate(pages[page]):
            x1, y1 = 40 + (i % 4) * (cw + 10), 112 + (i // 4) * (ch + 10)
            self.draw_gallery_card(key, x1, y1, cw, ch)
        if plus_page and not self.plus:
            self.make_button(layer, 170, 588, 310, 618, "See Plus", self.open_plus, hx(UI["lilac"]),
                             hx(UI["lilac_hi"]), size=16, into=self.modal_buttons)
        elif self.store_msg:  # the See Plus button uses this spot
            self.label(layer, self.store_msg, DW / 2, 612, 14, hx("#ffd166"), bold=True)
        self.label(layer, f"{page + 1}/{len(pages)}", 140, 647, 13, hx(UI["text_soft"]), bold=True)
        if page > 0:
            self.make_button(layer, 40, 630, 110, 664, "<", lambda: self.set_gallery_page(-1),
                             *self.toggle_colors(False), size=18, into=self.modal_buttons)
        if page < len(pages) - 1:
            self.make_button(layer, 370, 630, 440, 664, ">", lambda: self.set_gallery_page(1),
                             *self.toggle_colors(True), size=18, into=self.modal_buttons)

    def set_gallery_page(self, delta):
        self.gallery_page, self.store_msg = self.gallery_page + delta, ""
        self.redraw_modal()

    def draw_credits(self):
        """Every artist with their life dates and the titles of their pictures in the game."""
        layer = self.store
        self.label(layer, "All pictures are public-domain artworks. Thank you!", DW / 2, 92, 13,
                   hx(UI["text_soft"]))
        y = 122
        for prefix, (name, life) in ARTISTS.items():
            titles = [p.partition("_")[2] for p in PICTURES if p.startswith(prefix)]
            if not titles:
                continue
            self.label(layer, f"{name}  ({life})", DW / 2, y, 15, (1, 1, 1, 1), bold=True)
            lines, line = [], ""
            for t in titles:  # wrap the titles into short lines
                nxt = f"{line}  ·  {t}" if line else t
                if len(nxt) > 52 and line:
                    lines.append(line)
                    nxt = t
                line = nxt
            lines.append(line)
            for k, text in enumerate(lines):
                self.label(layer, text, DW / 2, y + 19 + k * 16, 12, hx(UI["text_soft"]))
            y += 19 + len(lines) * 16 + 12
        self.label(layer, ART_SOURCES, DW / 2, 612, 11, hx(UI["text_muted"]))
        self.make_button(layer, 40, 630, 110, 664, "<", lambda: self.switch_modal("gallery"),
                         *self.toggle_colors(False), size=18, into=self.modal_buttons)

    def draw_gallery_card(self, key, x1, y1, cw, ch):
        layer, cv = self.store, self.store.canvas
        x2, y2, cx = x1 + cw, y1 + ch, x1 + cw / 2
        info = GALLERY.get(key, {})
        owned = key in (PHOTO, RANDOM) or key in self.available_pictures
        locked = not owned and self.level < info.get("level", 0)
        if key == PHOTO:
            action = (lambda: self.play_picture(PHOTO)) if self.photo_texture else self.pick_photo
        elif key == RANDOM or owned:
            action = lambda k=key: self.play_picture(k)
        elif info.get("plus"):
            action = self.open_plus
        elif locked:
            action = lambda k=key: self.locked_picture(k)
        else:
            action = lambda k=key: self.buy_picture(k)
        chosen = key == self.picture_choice
        if chosen:
            self.rrect(cv, x1 - 2, y1 - 2, x2 + 2, y2 + 2, 16, hx("#ffd166"))
        self.make_button(layer, x1, y1, x2, y2, "", action, hx(UI["card"]), hx(UI["tab_hi"]),
                         into=self.modal_buttons)
        ts = cw - 16
        tx, ty = x1 + 8, y1 + 8
        if key == PHOTO and self.photo_texture:
            self.rrect(cv, tx, ty, tx + ts, ty + ts, 12, (1, 1, 1, 1), texture=self.photo_texture)
        elif key in (PHOTO, RANDOM):
            self.rrect(cv, tx, ty, tx + ts, ty + ts, 12, hx(UI["mint" if key == PHOTO else "lilac"]))
            self.label(layer, "+" if key == PHOTO else "?", cx, ty + ts / 2, 40, (1, 1, 1, 1), bold=True)
        else:
            tex = self.thumb(key)
            color = (1, 1, 1, 1 if owned else 0.4) if tex else hx(UI["preview"])
            self.rrect(cv, tx, ty, tx + ts, ty + ts, 12, color, texture=tex)
        name = {PHOTO: "Your photo", RANDOM: "Surprise"}.get(key) or info["name"]
        self.label(layer, name, cx, y1 + ts + 20, 13, (1, 1, 1, 1) if owned else hx(UI["locked_text"]), bold=True)
        sy = y1 + ts + 46
        if key == PHOTO:
            if self.photo_texture:
                btn = self.make_button(layer, x1 + 8, sy - 14, x2 - 8, sy + 14, "Edit",
                                       lambda: self.switch_modal("photo"),
                                       hx(UI["mint"]), hx(UI["mint_hi"]), size=12, into=self.modal_buttons)
                self.modal_buttons.remove(btn)
                self.modal_buttons.insert(0, btn)  # checked before the card under it
            else:
                self.label(layer, "Add a photo", cx, sy, 12, hx(UI["text_soft"]))
        elif key == RANDOM:
            self.label(layer, "Any picture", cx, sy, 12, hx(UI["text_soft"]))
        elif key in self.gallery:
            self.star(cv, cx - 30, sy, 7, hx("#ffd166"))
            self.label(layer, "Solved", cx + 6, sy, 12, hx("#7fe0c0"), bold=True)
        elif owned:
            self.label(layer, "New", cx, sy, 12, hx(UI["text_soft"]))
        elif info.get("plus"):
            self.label(layer, "Plus", cx, sy, 12, hx(UI["lilac_hi"]), bold=True)
        elif locked:
            self.label(layer, f"Level {info['level']}", cx, sy, 12, hx(UI["text_muted"]), bold=True)
        else:
            self.coin_amount(layer, info["price"], cx, sy, 13)

    def draw_plus(self):
        """The Softslide Plus screen: what's included, the purchase button, and a thank-you once owned."""
        layer, cv = self.store, self.store.canvas
        self.label(layer, "Cozy extras that support a tiny indie game", DW / 2, 90, 14, hx(UI["text_soft"]))
        sample = PHOTO if self.photo_source is not None else next(iter(PICTURES), None)
        rows = [("8 extra pictures", "Garden Gallery  ·  Koson, Potter & more", []),
                ("4 photo styles", "Pastel · Dreamy · Vintage · Soft Mono",
                 [("style", st) for st in ("pastel", "dreamy", "vintage", "mono")]),
                ("2 tile styles", "Opal Glow  ·  Cloud Nine", ["opal", "cloud"]),
                ("2 backgrounds", "Peach Sorbet  ·  Starlit Café", ["sorbet", "cafe"]),
                ("2 win effects", "Petal Shower  ·  Starlight", ["petals", "starlight"]),
                ("Supporter heart", "A little heart on your main screen", [])]
        plus_pics = [p for p in PICTURES if GALLERY[p].get("plus")]
        if plus_pics:  # shown once Plus pictures are in the game (the old art was taken out)
            rows[0] = (f"{len(plus_pics)} extra pictures", rows[0][1], plus_pics[:4])
        else:
            rows.pop(0)
        for i, (name, desc, previews) in enumerate(rows):
            y = 104 + i * 56
            self.bordered(cv, 40, y, 440, y + 50, 14, hx(UI["card"]), hx(UI["card_border"]), 1)
            self.label(layer, name, 54, y + 17, 15, (1, 1, 1, 1), bold=True, left=True)
            self.label(layer, desc, 54, y + 35, 11, hx(UI["text_soft"]), left=True)
            s = 36
            for k, key in enumerate(reversed(previews)):
                x = 430 - (k + 1) * s - k * 6
                if isinstance(key, tuple):
                    tex = self.style_preview(key[1], sample)
                    self.rrect(cv, x, y + 7, x + s, y + 7 + s, 9, (1, 1, 1, 1) if tex else hx(UI["preview"]),
                               texture=tex)
                elif key in PICTURES:
                    tex = self.thumb(key)
                    self.rrect(cv, x, y + 7, x + s, y + 7 + s, 9, (1, 1, 1, 1) if tex else hx(UI["preview"]),
                               texture=tex)
                else:
                    self.draw_preview(ITEMS[key], x, y + 7, s)
            if not previews:
                sx, sy = self.pt(412, y + 25)
                with cv:
                    Color(*hx("#ff8fb3"))
                    self.heart_mesh(sx, sy, 14 * self.u)
        if self.plus:
            sx, sy = self.pt(DW / 2, 458)
            with cv:
                Color(*hx("#ff8fb3"))
                self.heart_mesh(sx, sy, 16 * self.u)
            self.label(layer, "You have Plus. Thank you!", DW / 2, 494, 20, (1, 1, 1, 1), bold=True)
            self.label(layer, "Your support keeps Softslide cozy and ad-free.", DW / 2, 520, 13,
                       hx(UI["text_soft"]))
        else:
            self.make_button(layer, 110, 446, 370, 490, f"Get Plus  ·  {self.plus_price}", self.buy_plus,
                             hx(UI["primary"]), hx(UI["primary_hi"]), size=19, into=self.modal_buttons)
            self.label(layer, "One-time purchase. No ads, no subscriptions.", DW / 2, 512, 12,
                       hx(UI["text_muted"]))
            self.label(layer, "Everything else in Softslide stays free.", DW / 2, 530, 12, hx(UI["text_muted"]))
        if self.billing.simulated:
            if self.plus:
                self.make_button(layer, 170, 556, 310, 588, "Reset (debug)", self.billing.reset_simulated,
                                 *self.toggle_colors(False), size=13, into=self.modal_buttons)
        elif device.ANDROID:
            self.make_button(layer, 160, 556, 320, 588, "Restore purchase", self.billing.restore,
                             *self.toggle_colors(False), size=13, into=self.modal_buttons)
        else:
            self.label(layer, "Purchases are available in the Android app", DW / 2, 572, 12, hx(UI["text_muted"]))
        if self.store_msg:
            self.label(layer, self.store_msg, DW / 2, 612, 14, hx("#ffd166"), bold=True)

    def draw_photo(self):
        """Your photo: big preview, styles (Original free, the rest Plus), choose another, play."""
        layer, cv = self.store, self.store.canvas
        if self.photo_texture is None:
            self.switch_modal("gallery")
            return
        self.rrect(cv, 134, 88, 346, 300, 18, hx(UI["shadow"]))
        self.rrect(cv, 136, 84, 344, 292, 16, (1, 1, 1, 1), texture=self.photo_texture)
        self.label(layer, "STYLE", DW / 2, 322, 12, hx(UI["text_muted"]), bold=True)
        cw = (400 - 4 * 8) / 5
        for i, (style, info) in enumerate(PHOTO_STYLES.items()):
            x1, y1 = 40 + i * (cw + 8), 336
            locked = info["fs"] is not None and not self.plus
            current = style == self.photo_style
            if current:
                self.rrect(cv, x1 - 2, y1 - 2, x1 + cw + 2, y1 + 108, 14, hx("#ffd166"))
            self.make_button(layer, x1, y1, x1 + cw, y1 + 106, "", lambda st=style: self.set_photo_style(st),
                             hx(UI["card"]), hx(UI["tab_hi"]), into=self.modal_buttons)
            tex = self.style_preview(style, PHOTO)
            ts = cw - 12
            self.rrect(cv, x1 + 6, y1 + 6, x1 + 6 + ts, y1 + 6 + ts, 10, (1, 1, 1, 0.45 if locked else 1),
                       texture=tex)
            self.label(layer, info["name"], x1 + cw / 2, y1 + ts + 20, 11, (1, 1, 1, 1), bold=True)
            if locked:
                self.label(layer, "Plus", x1 + cw / 2, y1 + ts + 36, 11, hx(UI["lilac_hi"]), bold=True)
        self.make_button(layer, 60, 468, 232, 508, "New photo", self.pick_photo, hx(UI["mint"]), hx(UI["mint_hi"]),
                         size=15, into=self.modal_buttons)
        self.make_button(layer, 248, 468, 420, 508, "Play", lambda: self.play_picture(PHOTO),
                         *self.toggle_colors(True), size=15, into=self.modal_buttons)
        if not self.plus:
            self.label(layer, "Photo styles are part of Softslide Plus", DW / 2, 534, 12, hx(UI["text_muted"]))
        if self.store_msg:
            self.label(layer, self.store_msg, DW / 2, 612, 14, hx("#ffd166"), bold=True)

    def buy_picture(self, key):
        price = GALLERY[key]["price"]
        if self.coins < price:
            self.store_msg = f"You need {price - self.coins} more coins for {GALLERY[key]['name']}"
        else:
            self.coins -= price
            self.owned_pictures.add(key)
            self.picture_choice = key  # a new picture is the one to play next
            self.feedback("coin")
            self.check_achievements()  # the last missing picture can complete Collector
            self.store_msg = f"{GALLERY[key]['name']} is yours and selected. Tap it to play!"
            self.save()
            self.update_hud()
        self.redraw_modal()

    def locked_picture(self, key):
        info = GALLERY[key]
        self.store_msg = (f"{info['name']} is yours, free, at level {info['level']}" if info.get("reward")
                          else f"Reach level {info['level']} to unlock {info['name']}")
        self.redraw_modal()

    def draw_awards(self):
        layer, cv = self.store, self.store.canvas
        self.label(layer, f"{len(self.unlocked)} / {len(ACHIEVEMENTS)} unlocked", DW / 2, 92, 15,
                   hx("#ffd166"), bold=True)
        cw = (400 - 10) / 2
        for i, a in enumerate(ACHIEVEMENTS):
            x1, y1 = 40 + (i % 2) * (cw + 10), 116 + (i // 2) * 60
            got = a["id"] in self.unlocked
            fill = hx(UI["card_won"] if got else UI["panel"])
            border = 1.5 if got else 1
            self.rrect(cv, x1 - border, y1 - border, x1 + cw + border, y1 + 52 + border, 12 + border,
                       hx("#ffd166" if got else UI["card_border"]))
            tint = self.rrect(cv, x1, y1, x1 + cw, y1 + 52, 12, fill)
            if a["id"] in AWARD_SETS:  # the whole card opens the set it unlocks
                self.modal_buttons.append({"box": (x1, y1, x1 + cw, y1 + 52), "tint": tint, "label": None,
                                           "action": lambda k=a["id"]: self.show_award_set(k),
                                           "color": fill, "hover": hx(UI["tab_hi"])})
            self.star(cv, x1 + 20, y1 + 26, 12, hx("#ffd166" if got else UI["star_off"]))
            self.label(layer, a["name"], x1 + 38, y1 + 17, 13, (1, 1, 1, 1) if got else hx(UI["locked_text"]),
                       bold=True, left=True)
            self.label(layer, a["desc"], x1 + 38, y1 + 36, 11, hx(UI["text_soft"]), left=True)
            if a["id"] in AWARD_SETS:
                btn = self.make_button(layer, x1 + cw - 62, y1 + 7, x1 + cw - 8, y1 + 27, "See set",
                                       lambda k=a["id"]: self.show_award_set(k), hx(UI["gold"]), hx(UI["gold_hi"]),
                                       size=11, into=self.modal_buttons)
                self.modal_buttons.remove(btn)
                self.modal_buttons.insert(0, btn)  # checked before the card under it
            else:
                self.label(layer, f"+{a['reward']}", x1 + cw - 22, y1 + 17, 11, hx("#ffd166"), bold=True)

    def collector_progress(self):
        """How many of the cosmetics the Collector achievement needs are owned: (have, total)."""
        items = [i for i, it in ITEMS.items() if not (it.get("plus") or it.get("award"))]
        have = sum(i in self.owned for i in items) + sum(p in self.available_pictures for p in COLLECTOR_PICTURES)
        return have, len(items) + len(COLLECTOR_PICTURES)

    def show_award_set(self, achievement):
        self.award_view = achievement
        self.switch_modal("award_set")

    def equip_award_set(self):
        name, *ids = AWARD_SETS[self.award_view]
        for item_id in ids:
            self.equipped[ITEMS[item_id]["cat"]] = item_id
        self.save()
        self.rebuild()
        self.store_msg = f"{name} set equipped"
        self.redraw_modal()

    def draw_award_set(self):
        """Preview of a set earned with an achievement: mini board, the three items, and progress or Equip."""
        layer, cv = self.store, self.store.canvas
        name, tile_id, bg_id, fx_id = AWARD_SETS[self.award_view]
        tile, bg = ITEMS[tile_id], ITEMS[bg_id]
        achievement = next(a for a in ACHIEVEMENTS if a["id"] == self.award_view)
        unlocked = self.award_view in self.unlocked
        self.label(layer, f"The reward for the {achievement['name']} achievement", DW / 2, 88, 14,
                   hx(UI["text_soft"]))
        size, x0, y0 = 196, DW / 2 - 98, 104
        self.rrect(cv, x0 - 2, y0 - 2, x0 + size + 2, y0 + size + 2, 18, hx(bg["border"]))
        self.rrect(cv, x0, y0, x0 + size, y0 + size, 16, (1, 1, 1, 1), texture=vgradient(even_stops(bg["stops"]), 64))
        with cv:
            Color(*hx(bg["star"]))
            rnd = random.Random(5)
            for _ in range(14):
                r = rnd.uniform(1, 2.2) * self.u
                sx, sy = self.pt(x0 + rnd.uniform(6, size - 6), y0 + rnd.uniform(6, size - 6))
                Ellipse(pos=(sx - r, sy - r), size=(2 * r, 2 * r))
        pad, gap = 12, 7
        cell = (size - 2 * pad - 2 * gap) / 3
        for i in range(9):  # a mini board in the set's tiles
            r, c = divmod(i, 3)
            x, y = x0 + pad + c * (cell + gap), y0 + pad + r * (cell + gap)
            if i == 8:
                self.rrect(cv, x, y, x + cell, y + cell, 9, hx(bg["slot"]))
                continue
            layer.add_widget(Tile(i + 1, i / 7, tile, cell * self.u, self.u, pos=self.pt(x, y + cell)))
        for k, item_id in enumerate((tile_id, bg_id, fx_id)):
            self.draw_store_row(ITEMS[item_id], 316 + k * 72)
        if unlocked:
            self.label(layer, self.store_msg or "Yours! Equip them one by one or all at once.", DW / 2, 546, 14,
                       hx("#7fe0c0"), bold=True)
            self.make_button(layer, 150, 562, 330, 600, "Equip all", self.equip_award_set, hx(UI["gold"]),
                             hx(UI["gold_hi"]), size=16, into=self.modal_buttons)
        else:
            have, total = self.collector_progress()
            self.label(layer, self.store_msg or f"{achievement['desc']} to unlock it", DW / 2, 548, 14,
                       hx("#ffd166"), bold=True)
            self.label(layer, f"{have} / {total} collected", DW / 2, 574, 13, hx(UI["text_soft"]))
        self.make_button(layer, 40, 630, 130, 664, "Back", lambda: self.switch_modal("awards"),
                         *self.toggle_colors(False), size=15, into=self.modal_buttons)

    def draw_store_row(self, item, y):
        layer, cv = self.store, self.store.canvas
        equipped = self.equipped[item["cat"]] == item["id"]
        self.bordered(cv, 40, y, 440, y + 64, 16, hx(UI["card"]),
                      hx("#ffd166" if equipped else UI["card_border"]), 2 if equipped else 1)
        self.draw_preview(item, 50, y + 6, 52)
        self.label(layer, item["name"], 116, y + 22, 17, (1, 1, 1, 1), bold=True, left=True)
        self.label(layer, item["tag"], 116, y + 44, 12, hx(UI["text_soft"]), left=True)
        x1, y1, x2, y2 = 342, y + 12, 430, y + 52
        if equipped:
            self.label(layer, "Equipped", (x1 + x2) / 2, y + 32, 14, hx("#7fe0c0"), bold=True)
        elif self.owns(item["id"]):
            self.make_button(layer, x1, y1, x2, y2, "Equip", lambda i=item: self.equip(i),
                             hx(UI["mint"]), hx(UI["mint_hi"]), size=15, into=self.modal_buttons)
        elif item.get("plus"):
            self.make_button(layer, x1, y1, x2, y2, "Plus", self.open_plus,
                             hx(UI["lilac"]), hx(UI["lilac_hi"]), size=15, into=self.modal_buttons)
        elif item.get("award"):
            self.make_button(layer, x1, y1, x2, y2, "Award", lambda i=item: self.award_msg(i),
                             hx(UI["gold"]), hx(UI["gold_hi"]), size=15, into=self.modal_buttons)
        elif self.level < item.get("level", 0):
            self.make_button(layer, x1, y1, x2, y2, f"Lv {item['level']}", lambda i=item: self.locked_msg(i),
                             hx(UI["disabled"]), hx(UI["disabled_hi"]), size=15, into=self.modal_buttons)
        else:
            afford = self.coins >= item["price"]
            colors = self.toggle_colors(True) if afford else (hx(UI["disabled"]), hx(UI["disabled_hi"]))
            self.make_button(layer, x1, y1, x2, y2, "", lambda i=item: self.buy(i), *colors,
                             into=self.modal_buttons)
            self.coin_amount(layer, item["price"], (x1 + x2) / 2, (y1 + y2) / 2, 15)

    def draw_preview(self, item, x, y, s, layer=None):
        layer = layer or self.store
        cv, u = layer.canvas, self.u
        if item["cat"] == "tiles":
            layer.add_widget(Tile(7, 0.45, item, s * u, u, pos=self.pt(x, y + s)))
            return
        rnd = random.Random(item["id"])
        if item["cat"] == "bg":
            self.rrect(cv, x - 1, y - 1, x + s + 1, y + s + 1, 13, hx(item["border"]))
            self.rrect(cv, x, y, x + s, y + s, 12, (1, 1, 1, 1), texture=vgradient(even_stops(item["stops"]), 16))
            with cv:
                Color(*hx(item["star"])[:3], item.get("star_alpha", 1))
                for _ in range(8):
                    r = rnd.uniform(0.8, 1.6) * item.get("star_scale", 1) * u
                    sx, sy = self.pt(x + rnd.uniform(8, s - 8), y + rnd.uniform(8, s - 8))
                    Ellipse(pos=(sx - r, sy - r), size=(2 * r * (1.7 if item.get("petal") else 1), 2 * r))
            return
        self.rrect(cv, x, y, x + s, y + s, 12, hx(UI["preview"]))
        cx, cy = self.pt(x + s / 2, y + s / 2)
        with cv:
            if item["pattern"] == "wings":
                for k, (px, py, w) in enumerate(((-10, 9, 7), (11, 4, 6), (-2, -12, 8))):
                    Color(*hx(item["swatch"][k % len(item["swatch"])]))
                    bx, by, w = cx + px * u, cy + py * u, w * u
                    Ellipse(pos=(bx - 1.6 * w, by - 0.8 * w), size=(1.6 * w, 1.6 * w))
                    Ellipse(pos=(bx, by - 0.8 * w), size=(1.6 * w, 1.6 * w))
            elif item["pattern"] == "ring":
                for k in range(14):
                    ang = 2 * math.pi * k / 14
                    Color(*hx(item["swatch"][k % len(item["swatch"])]))
                    rr = (16 if k % 2 else 11) * u
                    Ellipse(pos=(cx + math.cos(ang) * rr - 2 * u, cy + math.sin(ang) * rr - 2 * u), size=(4 * u, 4 * u))
            elif item["pattern"] == "coins":
                for k, (px, py) in enumerate(((-12, 8), (10, 12), (0, -4), (-14, -14), (13, -12))):
                    w = (5 + 3 * (k % 2)) * u
                    Color(*hx(item["swatch"][k % len(item["swatch"])]))
                    Ellipse(pos=(cx + px * u - w, cy + py * u - 7 * u), size=(2 * w, 14 * u))
            else:
                for k in range(10):
                    Color(*hx(item["swatch"][k % len(item["swatch"])]))
                    a = rnd.uniform(0, math.pi)
                    px, py = cx + rnd.uniform(-18, 18) * u, cy + rnd.uniform(-18, 18) * u
                    ca, sa = math.cos(a) * 4 * u, math.sin(a) * 4 * u
                    Quad(points=[px - ca + sa / 2, py - sa - ca / 2, px + ca + sa / 2, py + sa - ca / 2,
                                 px + ca - sa / 2, py + sa + ca / 2, px - ca - sa / 2, py - sa + ca / 2])

    # ---------- input ----------
    def button_at(self, x, y):
        active = (self.popup_buttons if self.popup_visible
                  else self.modal_buttons if self.modal else self.overlay_buttons + self.buttons)
        for b in active:
            x1, y1, x2, y2 = b["box"]
            if x1 <= x <= x2 and y1 <= y <= y2:
                return b
        return None

    def set_pressed(self, btn):
        if self.pressed:
            self.pressed["tint"].rgba = self.pressed["color"]
        if btn:
            btn["tint"].rgba = btn["hover"]
        self.pressed = btn

    def press(self, btn):
        self.feedback("tap")
        btn["action"]()

    def on_touch_down(self, touch):
        x, y = self.to_design(*touch.pos)
        self.set_pressed(self.button_at(x, y))
        self.cancel_hold()
        self.swallow_touch = self.previewing and self.pressed is None
        if self.swallow_touch:  # a tap closes the preview and does nothing else
            self.end_preview()
        elif self.pressed is None and self.can_preview() and self.cell_at(x, y) is not None:
            self.hold_event = Clock.schedule_once(self.hold_preview, PREVIEW_HOLD)
        return True

    def on_touch_move(self, touch):
        if max(abs(touch.x - touch.ox), abs(touch.y - touch.oy)) > SWIPE_TILE * self.u:
            self.cancel_hold()  # it's a swipe
        return True

    def on_touch_up(self, touch):
        self.cancel_hold()
        if self.holding or self.swallow_touch:  # closing a preview never moves a tile
            self.holding = self.swallow_touch = False
            self.end_preview()
            self.set_pressed(None)
            return True
        pressed = self.pressed
        self.set_pressed(None)
        dx, dy = touch.x - touch.ox, touch.y - touch.oy
        if self.modal in ("store", "gallery") and not self.popup_visible:
            if abs(dx) > SWIPE_PAGE * self.u and abs(dx) > 1.5 * abs(dy):
                self.turn_page(1 if dx < 0 else -1)
                return True  # a swipe never presses (or buys) what's under the finger
        if self.popup_visible or self.modal:
            btn = self.button_at(*self.to_design(*touch.pos))
            if btn and btn is pressed:
                self.press(btn)
            return True
        if max(abs(dx), abs(dy)) > SWIPE_TILE * self.u:
            if abs(dx) > abs(dy):
                name = "right" if dx > 0 else "left"
            else:
                name = "up" if dy > 0 else "down"
            self.drag(*self.to_design(touch.ox, touch.oy), name)
            return True
        x, y = self.to_design(*touch.pos)
        btn = self.button_at(x, y)
        if btn and btn is pressed:
            self.press(btn)
        elif self.overlay_visible and BOARD_Y <= y <= BOARD_Y + BOARD_SIZE:
            self.new_game()
        elif (cell := self.cell_at(x, y)):
            self.try_move(*cell)
        return True

    def on_keyboard(self, window, key, scancode, codepoint, modifiers):
        if self.popup_visible:
            if key == 27:
                self.close_popup()
            return True
        if self.modal:
            if key == 27:  # Esc / Android back closes the modal instead of quitting
                self.close_modal()
            return True
        if key == 27 and self.previewing:
            self.end_preview()
            return True
        if key == 27:  # Esc / Android back: ask for a second press so a stray tap doesn't close the game
            now = time.monotonic()
            if now - self.last_back < BACK_EXIT_WINDOW:
                self.leave_game()
                return True
            self.last_back = now
            self.toast("Press back again to exit" if TOUCH else "Press Esc again to quit")
            return True
        k = ARROW_KEYS.get(key) or (codepoint or "").lower()
        if k in DIRS:
            self.move_dir(k)
        elif k in ("n", "r"):
            self.new_game()
        elif k == "h":
            self.hint()
        elif k == "p":
            self.toggle_preview()
        elif k in ("3", "4", "5", "6"):
            self.menu_n = int(k)
            self.play_mode("classic" if self.mode == "daily" else self.mode)
        else:
            return False
        return True

    # ---------- daily reward ----------
    def check_daily(self):
        today = datetime.date.today()
        if self.last_claim == today.isoformat() or not self.tutorial_done or self.popup_visible:
            return
        self.popup_kind = "daily"
        yesterday = (today - datetime.timedelta(days=1)).isoformat()
        self.daily_day = self.daily_streak + 1 if self.last_claim == yesterday else 1
        self.popup_visible = True
        self.redraw_popup()  # must draw it: an invisible popup would swallow every tap (looks frozen)
        fade_in(self.popup, 0.3)

    def claim_daily(self):
        self.coins += DAILY[(self.daily_day - 1) % len(DAILY)]
        self.feedback("coin")
        self.daily_streak = self.daily_day
        self.last_claim = datetime.date.today().isoformat()
        self.popup_visible = False
        self.popup_buttons.clear()
        self.save()
        fade_out(self.popup, self.redraw_popup)
        self.update_hud()
        u = self.u
        x, y = self.pt(DW / 2, 450)
        for _ in range(50):
            self.spawn("coin", hx(random.choice(GOLD)), x, y, random.uniform(-5, 5) * u,
                       random.uniform(8, 16) * u, random.uniform(6, 9) * u, va=random.uniform(0.1, 0.3))

    def redraw_popup(self):
        self.popup.clear_widgets()
        self.popup.canvas.clear()
        self.popup_buttons.clear()
        if self.popup_visible:
            with self.centered():
                self.draw_popup()

    def draw_popup(self):
        layer, cv = self.popup, self.popup.canvas
        with cv:
            Color(0.06, 0.02, 0.08, 0.78)
            Rectangle(pos=self.pos, size=self.size)
        if self.popup_kind == "howto":
            self.draw_howto()
            return
        self.rrect(cv, 40, 176, 440, 516, 26, hx(UI["shadow"]))
        self.bordered(cv, 40, 170, 440, 510, 26, hx(UI["panel"]), hx(UI["accent"]))
        self.label(layer, "DAILY TREAT", DW / 2, 206, 28, (1, 1, 1, 1), bold=True, title=True)
        affirmation = AFFIRMATIONS[datetime.date.today().toordinal() % len(AFFIRMATIONS)]
        self.label(layer, affirmation, DW / 2, 240, 14, hx(UI["text_soft"]))
        day = self.daily_day
        cur = (day - 1) % len(DAILY)
        bw = (360 - 6 * 6) / 7
        for i, amount in enumerate(DAILY):
            x1 = 60 + i * (bw + 6)
            fill, border = ((UI["mint"], UI["mint_hi"]) if i < cur else (UI["today"], "#ffd166") if i == cur
                            else (UI["card"], UI["card_border"]))
            self.bordered(cv, x1, 266, x1 + bw, 340, 10, hx(fill), hx(border), 2 if i == cur else 1)
            self.label(layer, f"Day {i + 1}", x1 + bw / 2, 280, 11, hx(UI["text"]), bold=True)
            self.coin_icon(cv, x1 + bw / 2, 302, 9)
            self.label(layer, amount, x1 + bw / 2, 325, 13, hx("#ffd166"), bold=True)
        self.coin_amount(layer, f"+{DAILY[cur]}", DW / 2, 378, 30)
        streak = f"{day}-day streak. See you tomorrow!" if day > 1 else "Come back daily for bigger treats"
        self.label(layer, streak, DW / 2, 410, 12, hx(UI["text_muted"]))
        self.make_button(layer, 160, 434, 320, 478, "Claim", self.claim_daily, hx(UI["primary"]), hx(UI["primary_hi"]),
                         size=20, into=self.popup_buttons)

    # ---------- persistence ----------
    def load_save(self):
        try:
            with open(self.save_file, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}

        # Each field (and each list/dict entry) is validated on its own, so one bad value
        # only resets that value instead of the whole save.
        def field(key, kind, default):
            value = data.get(key, default)
            return value if type(value) is kind else default

        def ids(key, valid):
            return {i for i in field(key, list, []) if type(i) is str and i in valid}

        best = {k: max(1, v) for k, v in field("best", dict, {}).items() if type(v) is int}
        coins = max(0, field("coins", int, 0))
        owned = ids("owned", {i for i, item in ITEMS.items() if not (item.get("plus") or item.get("award"))})
        self.plus = field("plus", bool, False)  # cached entitlement for offline starts; Play corrects it
        equipped = {c: i for c, i in field("equipped", dict, {}).items()
                    if type(i) is str and i in ITEMS and ITEMS[i]["cat"] == c}
        progress = {k: max(d, field(k, int, d)) for k, d in PROGRESS.items()}
        last_claim = field("last_claim", str, "")
        daily_done = field("daily_done", str, "")
        unlocked = ids("achievements", {a["id"] for a in ACHIEVEMENTS})
        mode = field("mode", str, "classic")
        mode = mode if mode in MODES else "classic"
        n = field("n", int, 4)
        n = n if n in SIZES else 4
        owned_pictures = ids("pictures", COIN_PICTURES)
        gallery = ids("gallery", PICTURES)
        choice = field("picture_choice", str, RANDOM)
        choice = choice if choice in PICTURES or choice in (PHOTO, RANDOM) else RANDOM
        photo = os.path.basename(field("photo", str, ""))  # a file name in the data folder, never a path
        photo = photo if photo.startswith("photo-") else ""
        style = field("photo_style", str, "original")
        self.photo_style = style if style in PHOTO_STYLES else "original"
        self.sound_on = field("sound", bool, True)
        self.show_numbers = field("numbers", bool, False)  # picture tiles show no numbers unless switched on
        self.preview_tip_shown = field("preview_tip", bool, False)
        # Players who already have a win skip the first-time tutorial.
        self.tutorial_done = field("tutorial", bool, False) or field("wins", int, 0) > 0
        # Anyone past the tip's win count when it was added has had time to find Modes.
        self.modes_tip_shown = field("modes_tip", bool, field("wins", int, 0) > MODES_TIP_WINS)
        self.haptics_on = field("haptics", bool, True)
        # A valid save always has xp below the next level; a larger value would stall the level-up loop.
        progress["xp"] = min(progress["xp"], xp_needed(progress["level"]) - 1)
        self.best, self.coins, self.last_claim, self.daily_done = best, coins, last_claim, daily_done
        self.unlocked, self.mode, self.n = unlocked, mode, n
        for k, v in progress.items():
            setattr(self, k, v)
        self.owned = owned | {i for i, item in ITEMS.items()
                              if item["price"] == 0 and not (item.get("plus") or item.get("award"))}
        self.equipped = {**DEFAULTS, **{c: i for c, i in equipped.items() if self.owns(i)}}
        self.owned_pictures = owned_pictures | {p for p in COIN_PICTURES if GALLERY[p]["price"] == 0}
        self.gallery, self.picture_choice, self.photo_file = gallery, choice, photo

    def save(self):
        data = {"best": self.best, "coins": self.coins, "owned": sorted(self.owned), "equipped": self.equipped,
                "last_claim": self.last_claim, "daily_done": self.daily_done,
                "achievements": sorted(self.unlocked), "mode": self.mode, "n": self.n,
                "pictures": sorted(self.owned_pictures), "gallery": sorted(self.gallery),
                "picture_choice": self.picture_choice, "photo": self.photo_file, "photo_style": self.photo_style,
                "sound": self.sound_on, "haptics": self.haptics_on, "plus": self.plus, "numbers": self.show_numbers,
                "tutorial": self.tutorial_done, "preview_tip": self.preview_tip_shown,
                "modes_tip": self.modes_tip_shown,
                **{k: getattr(self, k) for k in PROGRESS}}
        # Write to a temp file and swap it in, so a crash or kill mid-write can't corrupt the save.
        tmp = self.save_file + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, self.save_file)
        except OSError:
            pass


class SlidePuzzleApp(App):
    title = "Softslide"
    icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")

    def build(self):
        Window.clearcolor = hx(UI["bg"])
        if DEBUG:
            self.title += " (debug)"
        name = "save_debug.json" if DEBUG else "save.json"
        return PuzzleGame(os.path.join(self.user_data_dir, name))

    def on_start(self):
        """Fade from the loading screen into the game instead of cutting."""
        try:
            tex = CoreImage(PRESPLASH, nocache=True).texture
        except Exception:  # missing or unreadable: just start
            return
        splash, game = Widget(), self.root

        def draw(*_):
            splash.canvas.clear()
            scale = min(game.width / tex.width, game.height / tex.height)
            size = tex.width * scale, tex.height * scale
            with splash.canvas:
                Color(*hx(UI["bg"]))
                Rectangle(pos=game.pos, size=game.size)
                Color(1, 1, 1, 1)
                Rectangle(texture=tex, size=size, pos=(game.center_x - size[0] / 2, game.center_y - size[1] / 2))

        def finish(*_):
            game.unbind(size=draw)
            game.remove_widget(splash)

        game.bind(size=draw)
        draw()
        game.add_widget(splash)
        fade = Animation(opacity=0, d=0.45, t="in_out_sine")
        fade.bind(on_complete=finish)
        Clock.schedule_once(lambda dt: fade.start(splash), 0.2)  # after the slow first frames

    def on_pause(self):
        return True

    def on_resume(self):
        self.root.check_daily()
        self.root.redraw_popup()


if __name__ == "__main__":
    SlidePuzzleApp().run()
