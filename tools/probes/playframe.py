"""Which maze is a play capture, and how much of it does our board explain?

Usage: python tools/probes/playframe.py docs/captures/a17.png
       python tools/probes/playframe.py docs/captures/a23.png 2
       python tools/probes/playframe.py docs/captures/a23.png 2 --clusters

Only captures whose size is an exact multiple of 224x288 (the 448x576 set) can be compared
pen for pen: nearest-sampling them into board pixels loses nothing. Analogue captures
(241x310) and thumbnails (121x155) are rejected here; tools/probes/crossres.py and
tools/probes/thumbnail_match.py are the ones that handle those.

Stage 1 fingerprints the maze: for each of the four maps, how much of the capture's board ink
our wall art plus a full set of pellets accounts for. The right map explains about 97% (the
rest is sprites); a wrong map loses a couple of thousand pixels on walls that are not there.

Stage 2 (best map) prints the pen census on both sides and the leftover clusters -- Ms. Pac-Man,
the ghosts, the fruit, any popup, and the READY!/GAME OVER text, each recognisable by its pen
census. It also prints the gap between the arcade's wall ink and ours, which is the measurement
that led to tools/probes/walls_extract.py.
"""
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('PACMAN_REPO') or os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, REPO)

import pygame

from PIL import Image

from core import constants as C
from core.maze import load_maze
from render import draw, pixelart

THRESH = 40
TOP = C.HUD_TOP_ROWS * C.TILE_PX
ROW0, ROW1 = TOP, C.SCREEN_H - 16 - 1          # the bottom band is not part of the board


def lit(pen):
    return max(pen) >= THRESH


def board_rgb(path):
    """Capture -> 224x288 grid of pens, by nearest sampling. Exact for integral sizes only."""
    im = Image.open(path).convert('RGB')
    w, h = im.size
    if w % C.SCREEN_W or h % C.SCREEN_H:
        raise SystemExit('%s is %dx%d: not an exact multiple of 224x288' % (path, w, h))
    k = w // C.SCREEN_W
    if h // C.SCREEN_H != k:
        raise SystemExit('%s is not a uniform scale of the board' % path)
    px = im.load()
    return [[px[k * x, k * y] for x in range(C.SCREEN_W)] for y in range(C.SCREEN_H)]


def board_render(maze, code=None):
    """Our static board layer for `maze`: wall art, door, every pellet, energizers on.

    `code` is a ROM maze-colour code; None means the palette this map wears on its own first
    board, which is the palette every capture in docs/captures/ was shot in.
    """
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill(draw.BLACK)
    fill, stroke, pellet = maze.colors(maze.home_code if code is None else code)
    surf.blit(draw.WallArt(maze, fill, stroke).surface, (0, TOP))
    for (x, y) in maze.pellets_remaining:
        if maze.rows[y][x] == 'o':
            pixelart.blit_rows(surf, pixelart.ENERGIZER_ROWS, x * C.TILE_PX,
                               TOP + y * C.TILE_PX, {'X': draw._rgb(pellet)})
        else:
            pygame.draw.rect(surf, draw._rgb(pellet),
                             pygame.Rect(x * C.TILE_PX + 3, TOP + y * C.TILE_PX + 3, 2, 2))
    return surf


def surf_pens(surf):
    """pixels3d is (w, h, 3); return rows of (r, g, b) tuples."""
    cube = pygame.surfarray.pixels3d(surf).swapaxes(0, 1)
    return [[(int(r), int(g), int(b)) for (r, g, b) in row] for row in cube]


def components(pts):
    out = []
    seen = set(pts)
    for start in sorted(pts):
        if start not in seen:
            continue
        seen.discard(start)
        stack = [start]
        group = []
        while stack:
            x, y = stack.pop()
            group.append((x, y))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q in seen:
                        seen.discard(q)
                        stack.append(q)
        out.append(group)
    return out


def main(path, want_maze=None, show_clusters=False):
    cap = board_rgb(path)
    print('%s  board %dx%d  rows %d..%d' % (path, C.SCREEN_W, C.SCREEN_H, ROW0, ROW1))
    print('\n%5s  %-13s  %-13s  %-13s  %s'
          % ('maze', 'capture ink', 'explained', 'same pen', 'coverage'))
    best = None
    for index in (1, 2, 3, 4):
        mine = surf_pens(board_render(load_maze(index)))
        cap_ink = hit = pen_ok = 0
        for y in range(ROW0, ROW1 + 1):
            for x in range(C.SCREEN_W):
                c = cap[y][x]
                if not lit(c):
                    continue
                cap_ink += 1
                m = mine[y][x]
                if lit(m):
                    hit += 1
                    if m == c:
                        pen_ok += 1
        if best is None or hit > best[1]:
            best = (index, hit, cap_ink, pen_ok, mine)
        print('%5d  %-13d  %-13d  %-13d  %5.1f%%'
              % (index, cap_ink, hit, pen_ok, 100.0 * hit / max(cap_ink, 1)))
    index, hit, cap_ink, pen_ok, mine = best
    print('\nbest: maze %d  %d/%d of the capture explained, %d of them with the same pen'
          % (index, hit, cap_ink, pen_ok))
    ours = sum(1 for y in range(ROW0, ROW1 + 1) for x in range(C.SCREEN_W) if lit(mine[y][x]))
    print('      our board paints %d pixels there, the arcade %d -> wall art is what differs'
          % (ours, cap_ink))

    cc, rc = Counter(), Counter()
    for y in range(ROW0, ROW1 + 1):
        for x in range(C.SCREEN_W):
            if lit(cap[y][x]):
                cc[cap[y][x]] += 1
            if lit(mine[y][x]):
                rc[mine[y][x]] += 1
    print('\npen census (board area)      capture   ours')
    for pen in sorted(set(cc) | set(rc), key=lambda p: -(cc.get(p, 0) + rc.get(p, 0))):
        print('%-24s %8d %8d' % (pen, cc.get(pen, 0), rc.get(pen, 0)))

    pts = [(x, y) for y in range(ROW0, ROW1 + 1) for x in range(C.SCREEN_W)
           if lit(cap[y][x]) and not lit(mine[y][x])]
    groups = sorted(components(pts), key=lambda g: -len(g))
    print('\nink the arcade paints and our board does not: %d pixels in %d clusters'
          % (len(pts), len(groups)))
    for group in groups:
        if len(group) < (1 if show_clusters else 12):
            continue
        xs = [p[0] for p in group]
        ys = [p[1] for p in group]
        census = Counter(cap[y][x] for (x, y) in group)
        print('  (%3d,%3d)-(%3d,%3d) %4d px  %s' % (min(xs), min(ys), max(xs), max(ys), len(group),
              ' '.join('%s:%d' % (c, k) for c, k in census.most_common(4))))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:]]
    show = '--clusters' in args
    args = [a for a in args if a != '--clusters']
    if not args:
        raise SystemExit(__doc__)
    main(args[0], int(args[1]) if len(args) > 1 else None, show)
