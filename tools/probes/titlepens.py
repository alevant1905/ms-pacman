"""Which conveyor phases does a title-page capture actually permit, pen for pen?

Usage: python tools/probes/titlepens.py docs/captures/a22.png 0
       python tools/probes/titlepens.py docs/captures/a6.png 0

The 82-dash box ring is ink at every phase (ARC_WHITE or RED), so an ink-only comparison
cannot see the conveyor at all.  This asks the capture directly: at every dash position our
render paints, what colour is the capture there, and does it match?  Dash coordinates come
from render/attract.box_dashes, i.e. from the model under test.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman'))
sys.path.insert(0, HERE)

import math
from collections import Counter

from PIL import Image

from core import constants as C
from render import attract

WHITE = attract.ARC_WHITE
RED = attract.RED


def load(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    sx, sy = C.SCREEN_W / float(w), C.SCREEN_H / float(h)
    return w, h, sx, sy, im.load()


def classify(rgb):
    """Pen of one capture sample.

    The only difference between the two dash pens is blue: ARC_WHITE is (222,222,255) and RED is
    (255,0,0).  Analogue captures smear a dash over several capture pixels and shift its red
    level (measured on a6: red samples r=44..255 b<=11, white samples b>=217), so the blue
    channel alone decides.
    """
    r, g, b = rgb[:3]
    if max(rgb[:3]) < 40:
        return None
    if b >= 150:
        return 'W'
    if r >= 120:
        return 'R'
    return '?'


def pen_at(px, w, h, sx, sy, bx, by):
    """Majority pen of every capture sample covering the 2x2 dash at board (bx, by)."""
    cx0, cx1 = math.floor((bx - 1) / sx), math.ceil((bx + 2) / sx)
    cy0, cy1 = math.floor((by - 1) / sy), math.ceil((by + 2) / sy)
    tally = Counter()
    for cy in range(max(cy0, 0), min(cy1, h)):
        for cx in range(max(cx0, 0), min(cx1, w)):
            kind = classify(px[cx, cy])
            if kind:
                tally[kind] += 1
    if not tally:
        return None
    return tally.most_common(1)[0][0]


def main(path, credits):
    w, h, sx, sy, px = load(path)
    print('%s  %dx%d  board/capture = %.4f' % (path, w, h, 1 / sx))
    print('%5s  %-7s  %-7s  %-7s  %s' % ('phase', 'W ink', 'R ink', 'mismatch', 'white dash ring ids'))
    for phase in range(C.ATTRACT_BOX_WHITE_DASHES):
        dashes = attract.box_dashes(phase)
        white_ids = [i for i, (_x, _y, pen) in enumerate(dashes) if pen == WHITE]
        agree = clash = unseen = 0
        clash_detail = []
        for (x, y, pen) in dashes:
            kind = pen_at(px, w, h, sx, sy, x, y)
            want = 'W' if pen == WHITE else 'R'
            if kind is None:
                unseen += 1
            elif kind == want:
                agree += 1
            else:
                clash += 1
                clash_detail.append((x, y, want, kind))
        print('%5d  %d/%-3d  %d/%-3d  %-7s  %s'
              % (phase, len(white_ids), len(dashes), len(dashes) - len(white_ids), len(dashes),
                 '%d unseen' % unseen if clash == 0 and unseen else ('%d CLASH' % clash if clash else '0'),
                 ','.join(str(i) for i in white_ids)))
        if clash and os.environ.get('VERBOSE'):
            for x, y, want, kind in clash_detail:
                print('        x%3d y%3d model=%s capture=%s' % (x, y, want, kind))


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]))
