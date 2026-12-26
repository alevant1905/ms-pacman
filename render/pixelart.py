"""The arcade's sprites, copied pixel for pixel.

Two families live here, and they are the only place in the project where actor art exists:

* **The HUD icons.** The bottom band of the arcade screen shows the lives as Ms. Pac-Man
  icons and a history of the fruit collected, one icon per level played. Those were lifted
  straight off the screenshots in docs/MS-PAC-SPEC.md ("Fruit & life sprites"): the rows are
  the ink as measured, together with the pen each character stands for. `dx`/`dy` place the
  ink inside its cell (a 16 px cell in the band, `dy` measured from the top of the band).
* **The actors.** Ghosts (four facings x two skirt phases), a frightened ghost and the two
  players, as the bitmaps measured off attract and gameplay captures at the arcade's native
  224x288. `render/draw.py` blits them; `render/attract.py` blits the same tables.
* **The intermission props.** The Act III stork and the bundle it carries, measured off the
  capture of that demo the same way (see `STORK_ROWS` below).

Keeping these as bitmaps rather than re-drawing them is what makes the screen read as the
arcade's: the pear really is green, the apple really has a white highlight, a ghost's pupil
really is the same blue pen as her eye, and her mouth really is the same shape in every frame.

One fruit is not coloured the same way in both places it appears: the arcade's *walking* pear
has a deep-peach stem and peach blush where its bottom-band icon has white and teal, so
`blit_centred` draws it from `WALKING_COLOURS` instead of the icon pens. Both colourings are
measured off captures; the icon table is the one the band shows.

The measured facts behind the actor tables (`probe/` scripts in the session scratchpad):

* A ghost is a 14x14 ink box: dome rows 0..5 (widths 4, 8, 10, 12, 12, 12) then four full rows,
  then the two-row skirt. All four facings were measured separately; LEFT is the exact
  horizontal mirror of RIGHT. 126 body pixels for blinky/inky/sue, 128 for pinky, plus 24 W
  and 8 F each.
* The skirt alternates between two shapes; both were measured under every facing, so the phase
  is a per-ghost cycle independent of the direction (`C.GHOST_SKIRT_FRAMES`).
* A frightened ghost keeps the same 14x14 silhouette in all four measured samples with the
  identical face, so the frightened art is facing-independent: 2x2 eyes and a zig-zag mouth in
  the pale-pink pen (255,184,174) on the frightened blue.
* Ms. Pac-Man is one 13x14 bitmap (86 YELLOW + 20 RED + 3 FRIGHT_BLUE pixels). Twenty-two
  measurements across nine independent captures -- the attract title page, the attract
  instructions page and seven gameplay/demo frames at different positions -- produced exactly
  one ink shape per facing, and the four facings are related by a mirror and two 90 degree
  rotations (`rot90ccw(RIGHT)` reproduces the measured UP bitmap with 0 disagreeing pixels).
  No other mouth state appears in any capture, so her walking sprite is not mouth-animated;
  only the death spin is drawn procedurally.
* Pac-MAN (the male, who appears in the intermissions) is one 12x13 bitmap of 110 YELLOW
  pixels with his mouth wide open, measured in both the Act I and the Act III demo.
* An energizer is a 52-pixel octagon that fills its whole 8x8 tile (widths 4, 6, 8, 8, 8, 8,
  6, 4), measured at cell offsets (0, 0) in five captures.
* Act III's props were measured on the frame that also fixes the couple and that demo's fruit
  row. The stork is a 30x10 ink box (118 ARC_WHITE + 8 YELLOW + 1 blanket blue) with its beak
  at the LEFT end and its wing swept up to the right, so it flies right to left; the bundle is
  a 7x8 blanket (34 blanket blue + a 2 px ARC_WHITE knot on top) -- already let go 13 px behind
  the bird, which is what proves the release point. The blanket blue is (71,184,255), the very
  pen maze2 uses for its wall fill (`#47b8ff`).
"""
import pygame

from core import constants as C

# Measured pens. Same values as render/draw.py (a test asserts the two never drift).
YELLOW = (255, 255, 0)
ARC_WHITE = (222, 222, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
TEAL = (71, 184, 174)
DEEP_PEACH = (222, 151, 81)
PEACH = (255, 184, 81)
FRIGHT_BLUE = (33, 33, 255)
FRIGHT_FACE = (255, 184, 174)      # a frightened ghost's eyes and zig-zag mouth
BLANKET_BLUE = (71, 184, 255)      # Act III's blanket: maze2's wall-fill pen

# ------------------------------------------------------------------ the icons
# Each entry: rows (ink, '.' = nothing), dx/dy (ink offset inside the 16 px cell), colours
# (character -> pen). Rows are verbatim from the arcade screenshots.
ICONS = {
    'banana': (
        (
            '..........o.',
            '.........o..',
            '..........oo',
            '........oooo',
            '........oooo',
            '.......o.ooo',
            '......o.ooo.',
            '.....o.oooo.',
            '....o.oooo..',
            '...o.oo+oo..',
            '..o.oo+oo...',
            'ooooo+oo....',
            '.ooooo......',
        ),
        2, 1, {'o': YELLOW, '+': ARC_WHITE}),
    'pear': (
        (
            '.....oo..',
            '....o....',
            '...+++...',
            '...+++...',
            '..+++++..',
            '..+++++..',
            '..+++++..',
            '.+++++++.',
            '.+++++++.',
            '++*++++++',
            '++*++++++',
            '+++*+++++',
            '.+++++++.',
            '..+++++..',
        ),
        4, 1, {'o': ARC_WHITE, '+': GREEN, '*': TEAL}),
    'apple': (
        (
            '......o.....',
            '.+++.o.+++..',
            '+++++o+++++.',
            '++++++++++++',
            '++++++++++++',
            '++++++++++++',
            '+++++++++*++',
            '+++++++++*++',
            '.+++++++*++.',
            '.++++++++++.',
            '..++++++++..',
            '...++.+++...',
        ),
        2, 2, {'o': DEEP_PEACH, '+': RED, '*': ARC_WHITE}),
    'pretzel': (
        (
            '..o++...o.++..',
            '.++++++.+++++.',
            '.++..+..++.o++',
            '++.....++...++',
            '++....++....++',
            '++....++....++',
            '++o..o+.+...++',
            '.++..++.++.++o',
            '..+.++...+.++.',
            '....++...++...',
            '...++.+++.++..',
            '..++..+++.++o.',
            '.++o.......++.',
        ),
        1, 2, {'o': ARC_WHITE, '+': PEACH}),
    'orange': (
        (
            '.......oo...',
            '.....+ooooo.',
            '.....+.ooo..',
            '..**+++***..',
            '.****+*****.',
            '************',
            '************',
            '************',
            '************',
            '.**********.',
            '.**********.',
            '...******...',
        ),
        2, 2, {'o': GREEN, '+': DEEP_PEACH, '*': PEACH}),
    'strawberry': (
        (
            '.....o.....',
            '..+++o+++..',
            '.**+++++**.',
            '*****+***o*',
            '*o*****o***',
            '***o*o*****',
            '********o**',
            '.*o**o****.',
            '.*********.',
            '..**o**o...',
            '...*****...',
            '.....*.....',
        ),
        2, 2, {'o': ARC_WHITE, '+': GREEN, '*': RED}),
    'cherry': (
        (
            '..........oo',
            '........oooo',
            '......oo.o..',
            '.....o...o..',
            '.+++o...o...',
            '+++o++.o....',
            '+++++.+o++..',
            '+*++.++o+++.',
            '++*+.++++++.',
            '.+++.+*++++.',
            '.....++*+++.',
            '......++++..',
        ),
        2, 2, {'o': DEEP_PEACH, '+': RED, '*': ARC_WHITE}),
    # The life icon: Ms. Pac-Man herself, facing left with the mouth nearly shut, red bow,
    # yellow body and a blue eye. Identical in every screenshot that shows the band. The icon
    # is its own sprite: its mouth pose is not the one the in-play sprite uses.
    'life': (
        (
            '...oo........',
            '...ooo++++...',
            '..o*oo++++++.',
            'oo*o+++++++++',
            'ooo+++..+++oo',
            '.oo++.*++....',
            '.++++++......',
            '.++++........',
            '.++++++......',
            '.+++.++++....',
            '..+++++++++oo',
            '..+++++++++++',
            '...+++++++++.',
            '.....+++++...',
        ),
        1, 1, {'o': RED, '+': YELLOW, '*': FRIGHT_BLUE}),
}

FRUIT_NAMES = ('cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear', 'banana')

# The pens the arcade uses when it draws a fruit *walking the maze*, for the fruit whose
# bottom-band icon it colours differently. Six of the seven are coloured identically in both
# places; the pear is not. Measured on the two native frames that carry a walking pear -- a26
# at its ink box (130,155) and a27 at (48,109), both on maze 3's fruit route -- against the
# band icon in a17, a26, a27, a29, a30 and a31 at (116,273):
#
#   band icon   stem/leaf 'o' = ARC_WHITE (222,222,255)   blush '*' = TEAL (71,184,174)
#   walking     stem/leaf 'o' = DEEP_PEACH (222,151,81)   blush '*' = PEACH (255,184,81)
#
# Same rows, same 9x14 shape, same position rules; only these two pens differ. The walking
# fruit's stem pixels are what cover maze 3's wall outline at field (135..136, 131) in a26, so
# the difference is not an artefact of the wall behind it (see docs/MS-PAC-SPEC.md, "Wall art").
WALKING_COLOURS = {
    'pear': {'o': DEEP_PEACH, '*': PEACH},
}


def icon_size(name):
    """(w, h) of the ink box of an icon."""
    rows, _dx, _dy, _colours = ICONS[name]
    return max(len(r) for r in rows), len(rows)


def blit(surf, name, left, top):
    """Draw an icon with its ink box starting at (`left`, `top`)."""
    rows, dx, dy, colours = ICONS[name]
    blit_rows(surf, rows, left + dx, top + dy, colours)


def walking_colours(name):
    """The pens of a fruit walking the maze: its icon pens, plus the measured overrides."""
    colours = dict(ICONS[name][3])
    colours.update(WALKING_COLOURS.get(name, {}))
    return colours


def blit_centred(surf, name, cx, cy):
    """Draw a walking fruit centred on (`cx`, `cy`).

    Same rows and same ink box as the bottom-band icon; `WALKING_COLOURS` is the only difference,
    and it only ever touches the pear.
    """
    w, h = icon_size(name)
    rows, _dx, _dy, _colours = ICONS[name]
    x0 = int(round(cx - w / 2.0))
    y0 = int(round(cy - h / 2.0))
    blit_rows(surf, rows, x0, y0, walking_colours(name))


def only(rows, chars):
    """A copy of a bitmap with every character outside `chars` blanked out.

    An eaten ghost is the eye pixels of her facing bitmap and nothing else -- the same measured
    bitmap with its body pixels dropped, so the eyes cannot drift out of their sockets.
    """
    keep = set(chars)
    return tuple(''.join(ch if ch in keep else '.' for ch in row) for row in rows)


def blit_rows(surf, rows, left, top, pens, scale=1):
    """Draw a sprite bitmap with its grid top-left at (`left`, `top`).

    `pens` maps each row character to its pen; '.' draws nothing, so the maze shows through.
    `scale` (>= 1) draws every ink pixel as a `scale` x `scale` block, which is how the
    intermission sprites are enlarged.
    """
    for row_y, row in enumerate(rows):
        for col, bit in enumerate(row):
            if bit == '.':
                continue
            pen = pens[bit]
            if scale <= 1:
                surf.set_at((left + col, top + row_y), pen)
            else:
                surf.fill(pen, pygame.Rect(left + col * scale, top + row_y * scale, scale, scale))


# --------------------------------------------------------------------- the actors
# `X` is the character's own colour (a ghost's colour, the frightened blue or its white flash),
# `W` the ARC_WHITE eye white, `F` the FRIGHT_BLUE pupil, `k` the frightened face pen,
# `Y` YELLOW and `R` the red of her bow and lips.
ACTOR_PENS = {'W': ARC_WHITE, 'F': FRIGHT_BLUE, 'k': FRIGHT_FACE, 'Y': YELLOW, 'R': RED}


def mirror_rows(rows):
    """Flip a bitmap left/right."""
    return tuple(row[::-1] for row in rows)


def rotate_rows(rows, clockwise):
    """Turn a bitmap a quarter turn. `clockwise` is the direction on screen (y grows down)."""
    height, width = len(rows), len(rows[0])
    if clockwise:
        return tuple(''.join(rows[height - 1 - col][row] for col in range(height))
                     for row in range(width))
    return tuple(''.join(rows[col][width - 1 - row] for col in range(height))
                 for row in range(width))


# A ghost's body + face, 12 rows, one measured variant per facing. LEFT is the mirror of RIGHT.
GHOST_BODY_ROWS = {
    C.RIGHT: (
        '.....XXXX.....',
        '...XXXXXXXX...',
        '..XXXXXXXXXX..',
        '.XXXWWXXXXWWX.',
        '.XXWWWWXXWWWW.',
        '.XXWWFFXXWWFF.',
        'XXXWWFFXXWWFFX',
        'XXXXWWXXXXWWXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
    ),
    C.UP: (
        '.....XXXX.....',
        '...FFXXXXFF...',
        '..WFFWXXWFFW..',
        '.XWWWWXXWWWWX.',
        '.XWWWWXXWWWWX.',
        '.XXWWXXXXWWXX.',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
    ),
    C.DOWN: (
        '.....XXXX.....',
        '...XXXXXXXX...',
        '..XXXXXXXXXX..',
        '.XXXXXXXXXXXX.',
        '.XXWWXXXXWWXX.',
        '.XWWWWXXWWWWX.',
        'XXWWWWXXWWWWXX',
        'XXWFFWXXWFFWXX',
        'XXXFFXXXXFFXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
        'XXXXXXXXXXXXXX',
    ),
}
GHOST_BODY_ROWS[C.LEFT] = mirror_rows(GHOST_BODY_ROWS[C.RIGHT])

# The last two rows, a two-shape cycle: measured in both shapes under all four facings.
GHOST_SKIRTS = (
    ('XXXX.XXXX.XXXX', '.XX...XX...XX.'),     # pinky's deeper wave
    ('XX.XXX..XXX.XX', 'X...XX..XX...X'),
)

# Which of the two shapes each ghost wears in the attract title captures: pinky the deeper wave,
# the other three the shallower one. Both phases appear at every facing, so a ghost's phase is
# her own cycle; this table is her phase at the start of it.
GHOST_SKIRT_PHASES = {'blinky': 1, 'pinky': 0, 'inky': 1, 'sue': 1}

# A frightened ghost: same silhouette, no facing, pale-pink eyes and zig-zag mouth.
FRIGHTENED_BODY_ROWS = (
    '.....XXXX.....',
    '...XXXXXXXX...',
    '..XXXXXXXXXX..',
    '.XXXXXXXXXXXX.',
    '.XXXXXXXXXXXX.',
    '.XXXkkXXkkXXX.',
    'XXXXkkXXkkXXXX',
    'XXXXXXXXXXXXXX',
    'XXXXXXXXXXXXXX',
    'XXkkXXkkXXkkXX',
    'XkXXkkXXkkXXkX',
    'XXXXXXXXXXXXXX',
)

# The 14x14 ink box is centred on the ghost's position, so the grid lands 7 px up and left.
GHOST_ANCHOR = (-7, -7)


def ghost_rows(direction, skirt=0):
    """The 14-row body + skirt bitmap for one facing and one skirt phase."""
    return GHOST_BODY_ROWS[direction] + GHOST_SKIRTS[skirt]


def frightened_rows(skirt=0):
    """The 14-row frightened bitmap; only the skirt changes with the animation."""
    return FRIGHTENED_BODY_ROWS + GHOST_SKIRTS[skirt]


# The players. MS_PAC_ROWS is the measured LEFT-facing art (0 disagreeing pixels against the
# attract title capture); PAC_ROWS is the measured RIGHT-facing art from the Act I / Act III
# demos. Every other facing is a mirror or a 90 degree rotation of that one bitmap.
MS_PAC_ROWS = (
    '........RR...',
    '...YYYYRRR...',
    '.YYYYYYRRFR..',
    'YYYYYYYYYRFRR',
    'RRYYY..YYYRRR',
    '....YYF.YYRR.',
    '......YYYYYY.',
    '........YYYY.',
    '......YYYYYY.',
    '....YYYY.YYY.',
    'RRYYYYYYYYY..',
    'YYYYYYYYYYY..',
    '.YYYYYYYYY...',
    '...YYYYY.....',
)
PAC_ROWS = (
    '....YYYYY...',
    '..YYYYYYYYY.',
    '.YYYYYYYYYYY',
    '.YYYYYYYYYYY',
    'YYYYYYYYYY..',
    'YYYYYYY.....',
    'YYYY........',
    'YYYYYYY.....',
    'YYYYYYYYYY..',
    '.YYYYYYYYYYY',
    '.YYYYYYYYYYY',
    '..YYYYYYYYY.',
    '....YYYYY...',
)


def _anchored(rows):
    """(rows, dx, dy): the grid top-left relative to the actor's position.

    The anchor is measured off the yellow ink box (12 wide x 13 tall in every facing), so her
    body -- not the bow that sticks out of it -- sits on the position the game computed.
    """
    pts = [(col, row) for row, line in enumerate(rows)
           for col, bit in enumerate(line) if bit == 'Y']
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    dx = min(xs) + (max(xs) - min(xs) + 1) // 2
    dy = min(ys) + (max(ys) - min(ys) + 1) // 2
    return rows, -dx, -dy


def _sprite_set(right_facing_rows):
    """The four facings of one measured horizontal bitmap."""
    right = tuple(right_facing_rows)
    return {
        C.RIGHT: _anchored(right),
        C.LEFT: _anchored(mirror_rows(right)),
        C.UP: _anchored(rotate_rows(right, clockwise=False)),    # mouth east -> mouth north
        C.DOWN: _anchored(rotate_rows(right, clockwise=True)),
    }


MS_PAC_SPRITES = _sprite_set(mirror_rows(MS_PAC_ROWS))
PAC_SPRITES = _sprite_set(PAC_ROWS)

# -------------------------------------------------------------- the intermission props
# Act III "JUNIOR", verbatim from the arcade capture of that attract demo (docs/MS-PAC-SPEC.md,
# "Cutscene art measured from captures"). The anchors place each ink box where the capture puts
# it relative to the actor's position, exactly like the actor anchors do: the bird's centre is
# the middle of its 30x10 box, the bundle's is the middle of its 7x8 box.
STORK_ROWS = (
    '........................AAAAA.',
    '......................AAAAAA..',
    '....................AAAAAAA...',
    '..................AAAAAAAA....',
    '...........AAA...AAAAAAAA.....',
    '.........AAABA..AAAAAAAAA.....',
    'CCCCCCCCAAAAAAAAAAAAAAAAAA....',
    '........AAAAAAAAAAAAAAAAAAAAA.',
    '..........AAAAAAAAAAAAAAAAAAAA',
    '................AAAAAAAAA.....',
)
# `A` the body, `B` the eye, `C` the beak: 118 + 1 + 8 = 127 ink pixels.
STORK_PENS = {'A': ARC_WHITE, 'B': BLANKET_BLUE, 'C': YELLOW}
STORK_ANCHOR = (-15, -5)

BUNDLE_ROWS = (
    '...A...',
    '...A...',
    '..BBB..',
    '.BBBBB.',
    'BBBBBBB',
    'BBBBBBB',
    'BBBBBBB',
    '.BBBBB.',
)
BUNDLE_PENS = {'A': ARC_WHITE, 'B': BLANKET_BLUE}
BUNDLE_ANCHOR = (-3, -4)


def bundle_half(keep):
    """One side of the opened blanket: the measured bitmap with the other side blanked.

    `keep` is the pair of ink columns to leave standing, half-open, in the 7-column bitmap; the
    knot column (3) goes with neither half, so opening the bundle drops the knot. Only the
    opening beat uses this -- a closed bundle is `BUNDLE_ROWS` itself.
    """
    lo, hi = keep
    return tuple(''.join(ch if lo <= col < hi else '.' for col, ch in enumerate(row))
                 for row in BUNDLE_ROWS)


# An energizer: a 52-pixel octagon that fills its whole tile, measured at cell offset (0, 0).
ENERGIZER_ROWS = (
    '..XXXX..',
    '.XXXXXX.',
    'XXXXXXXX',
    'XXXXXXXX',
    'XXXXXXXX',
    'XXXXXXXX',
    '.XXXXXX.',
    '..XXXX..',
)
