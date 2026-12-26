"""Dump the travelling white dashes of the title box from the native capture.

Usage: python tools/probes/whitedashes.py docs/captures/a22.png

Only ARC_WHITE (b >= 200 and r >= 180) counts: the box's 91 red dashes are invisible here.  Each
white dash is a 2x2 block; the block's board top-left is printed, together with its id in the
82-dash conveyor ring of render/attract.py.
"""
import sys, os
from collections import deque

sys.path.insert(0, os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman'))
from PIL import Image

from core import constants as C
from render import attract

BAND = (86, 150)          # rows that hold the box, its borders and the four ghosts


def white_runs(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    sx, sy = float(w) / C.SCREEN_W, float(h) / C.SCREEN_H
    px = im.load()
    board = set()
    for cy in range(h):
        for cx in range(w):
            r, g, b = px[cx, cy]
            if b >= 200 and r >= 180:
                bx, by = int(round(cx / sx)), int(round(cy / sy))
                if BAND[0] <= by <= BAND[1]:
                    board.add((bx, by))
    lit, seen, out = board, set(), []
    for start in sorted(board):
        if start in seen:
            continue
        q, comp = deque([start]), []
        seen.add(start)
        while q:
            x, y = q.popleft()
            comp.append((x, y))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    p = (x + dx, y + dy)
                    if p in lit and p not in seen:
                        seen.add(p)
                        q.append(p)
        xs = [p[0] for p in comp]
        ys = [p[1] for p in comp]
        out.append((min(xs), min(ys), max(xs), max(ys), len(comp)))
    return out


def ring_id(x, y):
    """Id of a dash position in the 82-dash ring, or None if the box has no dash there."""
    if y == attract.BOX_TOP_Y and attract.BOX_LEFT_X <= x <= attract.BOX_RIGHT_X:
        return (x - attract.BOX_LEFT_X) // attract.DASH_PITCH
    if x == attract.BOX_RIGHT_X and y > attract.BOX_TOP_Y:
        j = (y - attract.BOX_TOP_Y - attract.DASH_PITCH) // attract.DASH_PITCH
        if 0 <= j < attract.RIGHT_DASHES:
            return attract.TOP_DASHES + j
    if y == attract.BOX_BOTTOM_Y and attract.BOX_LEFT_X <= x <= attract.BOX_RIGHT_X:
        k = (x - attract.BOX_LEFT_X) // attract.DASH_PITCH
        if 0 <= k < attract.BOTTOM_DASHES:
            return attract.TOP_DASHES + attract.RIGHT_DASHES + (attract.BOTTOM_DASHES - 1 - k)
    return None


if __name__ == '__main__':
    path = sys.argv[1]
    runs = white_runs(path)
    print('%s: %d white clusters in rows %d..%d' % (path, len(runs), BAND[0], BAND[1]))
    for x0, y0, x1, y1, n in sorted(runs, key=lambda r: (r[1], r[0])):
        rid = ring_id(x0, y0)
        print('  x%3d..%3d y%3d..%3d  %2d px  ring id %s'
              % (x0, x1, y0, y1, n, rid if rid is not None else '- (not a dash position)'))
    for phase in range(C.ATTRACT_BOX_WHITE_DASHES):
        ids = sorted(i for i, (_x, _y, pen) in enumerate(attract.box_dashes(phase)) if pen == attract.ARC_WHITE)
        print('phase %2d -> white ring ids %s' % (phase, ids))
