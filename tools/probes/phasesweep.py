"""Sweep the title box conveyor phase and report which phases a capture rules out.

Usage: python tools/probes/phasesweep.py docs/captures/a22.png 0
       python tools/probes/phasesweep.py docs/captures/a6.png 0
       python tools/probes/phasesweep.py docs/captures/a22.png 0 --ghost-bob 0

For every phase 0..C.ATTRACT_BOX_WHITE_DASHES-1 this prints the symmetric ink coverage of
our title page against the capture at r=0 and r=1.  Only the five travelling ARC_WHITE dashes
(and the 1 px ghost bob) change between phases, so coverage isolates them.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman'))
sys.path.insert(0, HERE)

import pygame

from core import constants as C
from rows2 import mask_from_capture, mask_from_surface, render_page, covered, ink


def main(path, credits):
    (_w, _h), cap = mask_from_capture(path)
    print('%s  capture ink %d' % (path, ink(cap)))
    print('%5s  %-28s  %-28s  %s' % ('phase', 'capture->render r=0', 'render->capture r=0', 'verdict'))
    for phase in range(C.ATTRACT_BOX_WHITE_DASHES):
        mine = mask_from_surface(render_page('title', phase, credits))
        h1, t1 = covered(cap, mine, 0)
        h2, t2 = covered(mine, cap, 0)
        c1, c1b = covered(cap, mine, 1)
        exact = (h1 == t1 and h2 == t2)
        tight = (c1 == t1) and (covered(mine, cap, 1)[0] == t2)
        verdict = ('EXACT' if exact else
                   'within 1 px' if tight else 'RULED OUT (%d missing, %d extra)'
                   % (t1 - h1, t2 - h2))
        print('%5d  %6d/%-6d %5.2f%%        %6d/%-6d %5.2f%%        %s'
              % (phase, h1, t1, 100.0 * h1 / max(t1, 1), h2, t2, 100.0 * h2 / max(t2, 1), verdict))


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]))
