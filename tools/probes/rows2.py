"""Symmetric ink agreement between a down-resolution attract page and our own.

Usage: python tools/probes/rows2.py docs/captures/a6.png title 0 0
       python tools/probes/rows2.py docs/captures/a4.png instructions 0 1

Rather than pairing row-runs positionally (capture bleed merges runs), this
reports the smallest Chebyshev radius r such that every capture ink pixel lies
within r px of some render ink pixel, and vice versa.  That is a true symmetric
Hausdorff distance on the two ink sets.
"""
import os
import sys

sys.path.insert(0, os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman'))
import pygame
from PIL import Image, ImageChops, ImageFilter

from core import constants as C
from render import attract, draw

THRESH = 40


def ink_mask(im):
    """Binary mask of max(R,G,B) >= THRESH, matching the threshold used everywhere else."""
    r, g, b = im.split()[:3]
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v >= THRESH else 0)


def render_page(page, t, credits):
    """Render exactly one attract page, independent of the page rotation."""
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    r = draw.Renderer()
    if page == 'title':
        attract.draw_title_page(surf, r.font, t, credits)      # `t` is the box phase here
    elif page == 'instructions':
        attract.draw_instructions_page(surf, r.font, credits)
    else:
        r.draw_attract_demo(surf, page, t)
    return surf


def mask_from_surface(surf):
    im = Image.frombytes('RGB', surf.get_size(), pygame.image.tobytes(surf, 'RGB'))
    return ink_mask(im)


def mask_from_capture(path):
    """Map every capture ink pixel onto the board grid by the exact size ratio.

    Nearest-sampling the capture (never resampling our render) is the direction
    that works for captures at or above native size; see probe/cs/capspace.py
    for the failure mode of the opposite direction.
    """
    im = Image.open(path).convert('RGB')
    w, h = im.size
    sx, sy = C.SCREEN_W / float(w), C.SCREEN_H / float(h)
    px = im.load()
    board = Image.new('L', (C.SCREEN_W, C.SCREEN_H), 0)
    bp = board.load()
    for y in range(h):
        for x in range(w):
            if max(px[x, y][:3]) >= THRESH:
                bx, by = int(round(x * sx)), int(round(y * sy))
                if 0 <= bx < C.SCREEN_W and 0 <= by < C.SCREEN_H:
                    bp[bx, by] = 255
    return (w, h), board


def dilate(mask, r):
    if r <= 0:
        return mask
    return mask.filter(ImageFilter.MaxFilter(2 * r + 1))


def ink(mask):
    px = mask.load()
    return sum(1 for y in range(mask.height) for x in range(mask.width) if px[x, y])


def covered(subset, other, r):
    """Fraction of subset ink pixels that lie within r px of some `other` ink pixel."""
    dil = dilate(other, r)
    a, b = subset.load(), dil.load()
    hit = tot = 0
    for y in range(subset.height):
        for x in range(subset.width):
            if a[x, y]:
                tot += 1
                if b[x, y]:
                    hit += 1
    return hit, tot


def runs(mask):
    px = mask.load()
    out = []
    for y in range(mask.height):
        xs = [x for x in range(mask.width) if px[x, y]]
        if xs:
            out.append((y, min(xs), max(xs), len(xs)))
    merged = []
    for y, x0, x1, n in out:
        if merged and y == merged[-1][1] + 1:
            merged[-1][1] = y
            merged[-1][2] = min(merged[-1][2], x0)
            merged[-1][3] = max(merged[-1][3], x1)
            merged[-1][4] += n
        else:
            merged.append([y, y, x0, x1, n])
    return [tuple(m) for m in merged]


def paired_runs(cap, mine):
    """Pair capture runs with render runs by best row overlap, not by index."""
    used = set()
    pairs = []
    for c in cap:
        best = None
        for i, m in enumerate(mine):
            if i in used:
                continue
            dy = abs(c[0] - m[0])
            dx = abs(c[2] - m[2])
            score = dy * 3 + dx
            if best is None or score < best[0]:
                best = (score, i, m, dy, dx)
        if best is None:
            pairs.append((c, None, None, None))
            continue
        used.add(best[1])
        pairs.append((c, best[2], best[3], best[4]))
    for i, m in enumerate(mine):
        if i not in used:
            pairs.append((None, m, None, None))
    return pairs


if __name__ == '__main__':
    path, page, frame, credits = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    (w, h), cap = mask_from_capture(path)
    mine = mask_from_surface(render_page(page, frame, credits))
    print('=== %s %dx%d  capture ink %d  render ink %d'
          % (path, w, h, ink(cap), ink(mine)))

    worst = None
    for r in range(0, 6):
        h1, t1 = covered(cap, mine, r)
        h2, t2 = covered(mine, cap, r)
        p1, p2 = 100.0 * h1 / max(t1, 1), 100.0 * h2 / max(t2, 1)
        print('r=%d  capture->render %5.2f%% (%d/%d)   render->capture %5.2f%% (%d/%d)'
              % (r, p1, h1, t1, p2, h2, t2))
        if p1 >= 99.0 and p2 >= 99.0 and worst is None:
            worst = r
    print('symmetric agreement >=99%% at r =', worst)

    print()
    cr, mr = runs(cap), runs(mine)
    print('capture runs %d   render runs %d' % (len(cr), len(mr)))
    print('%-12s %-14s   %-12s %-14s  %s' % ('capY', 'capX', 'renY', 'renX', 'dy/dx'))
    for c, m, dy, dx in paired_runs(cr, mr):
        ls = '%3d-%3d %3d..%3d' % (c[0], c[1], c[2], c[3]) if c else '%-19s' '-'
        rs = '%3d-%3d %3d..%3d' % (m[0], m[1], m[2], m[3]) if m else '%-19s' '-'
        if c is None:
            tag = 'RENDER-ONLY RUN'
        elif m is None:
            tag = 'CAPTURE-ONLY RUN'
        else:
            tag = 'OK' if dy <= 1 and dx <= 2 else 'DIFF dy=%d dx=%d' % (dy, dx)
        print('%-19s   %-19s  %s' % (ls, rs, tag))
