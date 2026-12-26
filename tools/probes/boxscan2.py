"""Print the raw colour runs along the title box borders of a capture.

Usage: python tools/probes/boxscan.py docs/captures/a6.png
"""
import os
import sys

sys.path.insert(0, os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman'))
from PIL import Image

from core import constants as C


def main(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    sx, sy = float(w) / C.SCREEN_W, float(h) / C.SCREEN_H
    px = im.load()
    print('%s %dx%d  capture/board = %.4f' % (path, w, h, sx))

    def runs(y_board, x0, x1):
        """Colour runs along a board row, reported in board x (capture x averaged)."""
        y = int(round(y_board * sy))
        out = []
        for x in range(x0, x1 + 1):
            cx0, cx1 = int(round(x * sx)), int(round((x + 1) * sx - 1e-6))
            cols = [px[cx, y] for cx in range(max(cx0, 0), min(cx1, w - 1) + 1)]
            if not cols:
                continue
            c = max(cols, key=lambda rgb: max(rgb))
            out.append((x, c if max(c) >= 40 else None))
        merged = []
        for x, c in out:
            key = None if c is None else tuple(c)
            if merged and merged[-1][2] == key:
                merged[-1][1] = x
            else:
                merged.append([x, x, key])
        return merged

    print('--- top border, board row 88 ---')
    for x0, x1, c in runs(88, 58, 196):
        print('  x%3d..%3d  %s' % (x0, x1, 'gap' if c is None else c))
    print('--- left border, board x60 (rows 90..148) ---')
    x = int(round(60 * sx))
    for y in range(90, 149):
        cy = int(round(y * sy))
        c = px[x, cy]
        if max(c) >= 40:
            print('  y%3d  %s' % (y, c))


if __name__ == '__main__':
    main(sys.argv[1])
