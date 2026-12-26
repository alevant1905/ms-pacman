"""The arcade's own READY! / GAME  OVER lettering, measured stroke by stroke.

Usage: python tools/probes/textcheck.py                 # both messages, from the captures
       python tools/probes/textcheck.py ready           # one message
       python tools/probes/textcheck.py --ours          # capture and our renderer, side by side

Only two play captures can pin the font: a18 (maze 1, `READY!`) and a29 (maze 4, `GAME  OVER`).
In every other play frame the ink on the board besides walls and pellets is sprites; in these two
it is text, and a29 has no sprite on the board at all.

Like tools/probes/rows2.py this compares *runs*, not clusters -- but the runs are never merged,
so every stroke of every glyph is pinned. Each glyph box is 8x7 and its ink starts one row below
the slot it sits in, so the message occupies screen rows 160..166 (C.MSG_INK_Y = 160).

The pen is searched one at a time, because a capture is not a clean room: maze 1's wall stroke IS
the `GAME  OVER` red, and a18 carries 86 further YELLOW pixels (Ms. Pac-MAN at her start) plus a
yellow life icon in the bottom band. Only our own message layer isolates a pen completely, which
is what `--ours` prints, and what tests/test_wall_art_captures.py::MessageGlyphs freezes.
"""
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('PACMAN_REPO') or os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)

import pygame

from core import constants as C
from core.game import Game
from render import draw
from playframe import board_rgb

FRAME = {'ready': 18, 'game_over': 29}
PEN = {'ready': draw.YELLOW, 'game_over': draw.RED}
ROW0 = C.MSG_INK_Y
ROWS = 7
BOARD_ROWS = range(C.HUD_TOP_ROWS * C.TILE_PX, C.SCREEN_H - C.HUD_BOTTOM_ROWS * C.TILE_PX)


def runs(grid, pen, y):
    """Exact x-runs of `pen` on row `y`, with no merging of any kind."""
    out = []
    for x in range(C.SCREEN_W):
        if grid[y][x] != pen:
            continue
        if out and x == out[-1][1] + 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return ' '.join('%d-%d' % (a, b) for a, b in out)


def pen_stats(grid, pen):
    """(px on the board rows, leftmost column, rightmost column) of `pen` anywhere."""
    hits = [(x, y) for y in range(C.SCREEN_H) for x in range(C.SCREEN_W) if grid[y][x] == pen]
    if not hits:
        return 0, 0, 0
    board = sum(1 for (_x, y) in hits if y in BOARD_ROWS)
    return board, min(x for x, _y in hits), max(x for x, _y in hits)


def our_message(state):
    """`draw_messages` alone on a black field: the pen then belongs to the text only."""
    pygame.init()
    pygame.display.set_mode((C.SCREEN_W, C.SCREEN_H))
    game = Game()
    game.state = state
    game.state_frames = 30
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    draw.Renderer().draw_messages(game, surf)
    cube = pygame.surfarray.pixels3d(surf).swapaxes(0, 1)
    return [[tuple(int(v) for v in px) for px in row] for row in cube]


def report(state, ours=False):
    label = 'GAME  OVER' if state == 'game_over' else 'READY!'
    pen = PEN[state]
    frame = FRAME[state]
    cap = board_rgb('%s/docs/captures/a%d.png' % (REPO, frame))
    print('%s  (a%d, pen %s, screen rows %d..%d)'
          % (label, frame, pen, ROW0, ROW0 + ROWS - 1))
    lines = [runs(cap, pen, ROW0 + i) for i in range(ROWS)]
    for i, line in enumerate(lines):
        print('  a%d row %d  %s' % (frame, ROW0 + i, line))
    px, x0, x1 = pen_stats(cap, pen)
    print('  capture: %d px of that pen on the board rows (pen also appears at x%d..%d)'
          % (px, x0, x1))
    if ours:
        mine = our_message(state)
        same = all(runs(mine, pen, ROW0 + i) == lines[i] for i in range(ROWS))
        print('  ours:')
        for i in range(ROWS):
            print('    row %d  %s' % (ROW0 + i, runs(mine, pen, ROW0 + i)))
        px, x0, x1 = pen_stats(mine, pen)
        print('  ours: %d px in that pen, columns %d..%d' % (px, x0, x1))
        print('  identical row for row: %s' % ('yes' if same else 'NO'))
    return lines


if __name__ == '__main__':
    args = sys.argv[1:]
    ours = '--ours' in args
    for state in ([a for a in args if a in FRAME] or list(FRAME)):
        report(state, ours)
        print()
