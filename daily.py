"""The Daily Puzzle board (pure Python, no Kivy).

Every player gets the same board for the same local date, so **don't change this algorithm**:
a change gives players on different app versions different boards (and breaks shared results).
tests/test_daily.py pins known boards to catch accidental changes.
"""
import datetime
import random

SIZE = 4
EPOCH = datetime.date(2026, 12, 1)  # Daily #1


def board(date, n=SIZE):
    """Flat board (0 = blank) for `date`: a random walk of the blank from the solved state,
    seeded by the date as YYYYMMDD, so it is always solvable."""
    rnd = random.Random(int(date.strftime("%Y%m%d")))
    grid = list(range(1, n * n)) + [0]
    blank, prev = n * n - 1, None
    while True:
        for _ in range(n * n * 40):
            br, bc = divmod(blank, n)
            options = [(br + dr, bc + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                       if 0 <= br + dr < n and 0 <= bc + dc < n and (br + dr) * n + bc + dc != prev]
            prev = blank
            r, c = rnd.choice(options)
            cell = r * n + c
            grid[blank], grid[cell] = grid[cell], 0
            blank = cell
        if grid != list(range(1, n * n)) + [0]:
            return grid


def number(date):
    """Daily puzzle number shown in the share text."""
    return (date - EPOCH).days + 1
