"""Visualise where a capture and our render disagree.

Usage: python tools/probes/inkdiff.py OUT.png docs/captures/a4.png instructions 0 1

Output is a 3x nearest-neighbour composite:
  panel 1  the capture (mapped to board space) in green
  panel 2  our render in cyan
  panel 3  overlay: agreement = white, capture-only = green, render-only = magenta
"""
import os
import sys

sys.path.insert(0, os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pygame
from PIL import Image, ImageChops

from core import constants as C
from render import draw
from rows2 import mask_from_capture, mask_from_surface, dilate, ink

SCALE = 3


def main(out, path, page, frame, credits):
    (w, h), cap = mask_from_capture(path)
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    draw.Renderer().draw_attract(surf, credits, frame)
    mine = mask_from_surface(surf)
    cap3 = cap.resize((C.SCREEN_W * SCALE, C.SCREEN_H * SCALE), Image.NEAREST)
    mine3 = mine.resize((C.SCREEN_W * SCALE, C.SCREEN_H * SCALE), Image.NEAREST)

    def tint(mask, colour):
        return Image.merge('RGB', [mask.point(lambda v, c=colour[i]: c if v else 0)
                                   for i in range(3)])

    both = ImageChops.lighter(cap, mine)
    only_cap = ImageChops.subtract(dilate(cap, 0), dilate(mine, 1))
    only_mine = ImageChops.subtract(dilate(mine, 0), dilate(cap, 1))
    overlay = Image.new('RGB', cap3.size, (0, 0, 0))
    for mask, colour in ((both, (255, 255, 255)),
                         (only_cap.resize(cap3.size, Image.NEAREST), (0, 255, 0)),
                         (only_mine.resize(cap3.size, Image.NEAREST), (255, 0, 255))):
        t = tint(mask, colour)
        overlay = ImageChops.lighter(overlay, t)

    panel = Image.new('RGB', (C.SCREEN_W * SCALE * 3 + 20, C.SCREEN_H * SCALE), (12, 12, 12))
    for i, im in enumerate((tint(cap3, (0, 255, 0)), tint(mine3, (0, 255, 255)), overlay)):
        panel.paste(im, (i * (C.SCREEN_W * SCALE + 10), 0))
    panel.save(out)
    print('%s  capture ink %d  render ink %d  capture-only %d  render-only %d'
          % (out, ink(cap), ink(mine), ink(only_cap), ink(only_mine)))


if __name__ == '__main__':
    out, path, page, frame, credits = (sys.argv[1], sys.argv[2], sys.argv[3],
                                       int(sys.argv[4]), int(sys.argv[5]))
    main(out, path, page, frame, credits)
