"""Hint solver for the sliding puzzle (pure Python, no Kivy).

Solves like a human: fill the top row, then the left column, shrink the board and repeat
until a 3x3 corner remains. Each step is a small weighted-A* search, so even 6x6 boards
solve in well under a second. Solutions are good, not optimal.
"""
import heapq


def _neighbors(n):
    out = []
    for i in range(n * n):
        r, c = divmod(i, n)
        out.append([j for j, ok in ((i - n, r > 0), (i + n, r < n - 1), (i - 1, c > 0), (i + 1, c < n - 1)) if ok])
    return out


def _search(board, n, tiles, locked, adj, budget):
    """Weighted A* over (positions of `tiles`, blank); other tiles are interchangeable."""
    goals = tuple(t - 1 for t in tiles)
    start = (tuple(board.index(t) for t in tiles), board.index(0))

    def h(pos, blank):
        d, near = 0, 99
        for p, g in zip(pos, goals):
            if p != g:
                d += abs(p // n - g // n) + abs(p % n - g % n)
                near = min(near, abs(blank // n - p // n) + abs(blank % n - p % n) - 1)
        return 2 * d + (near if d else 0)

    if start[0] == goals:
        return []
    came = {start: None}
    cost = {start: 0}
    frontier = [(h(*start), 0, start)]
    while frontier:
        _, neg_g, state = heapq.heappop(frontier)
        g = -neg_g
        if g > cost[state]:
            continue
        budget[0] -= 1
        if budget[0] < 0:
            return None
        pos, blank = state
        if pos == goals:
            path = []
            while came[state]:
                state, cell = came[state]
                path.append(cell)
            return path[::-1]
        for nb in adj[blank]:
            if nb in locked:
                continue
            npos = tuple(blank if p == nb else p for p in pos)
            ns = (npos, nb)
            if ns not in cost or g + 1 < cost[ns]:
                cost[ns] = g + 1
                came[ns] = (state, nb)
                heapq.heappush(frontier, (g + 1 + h(npos, nb), -(g + 1), ns))
    return None


def solve(board, n, budget=400_000):
    """Return the cells to slide into the blank, in order, to solve `board` (flat, 0 = blank).

    Returns a partial plan if the search budget runs out.
    """
    b = list(board)
    adj = _neighbors(n)
    plan, locked, budget = [], set(), [budget]
    top = left = 0

    def run(tiles):
        path = _search(b, n, tiles, locked, adj, budget)
        if path is None:
            return False
        for cell in path:
            blank = b.index(0)
            b[blank], b[cell] = b[cell], 0
            plan.append(cell)
        return True

    while n - top > 3 or n - left > 3:
        if n - top >= n - left:
            cells = [top * n + c for c in range(left, n)]
            top += 1
        else:
            cells = [r * n + left for r in range(top, n)]
            left += 1
        for k in range(1, len(cells) + 1):
            if not run([cell + 1 for cell in cells[:k]]):
                return plan
        locked.update(cells)
    run([r * n + c + 1 for r in range(top, n) for c in range(left, n) if r * n + c != n * n - 1])
    return plan
