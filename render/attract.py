"""Attract mode (M15): the arcade's own title screens, pixel for pixel.

Every coordinate, pen and bitmap in this file was decoded off attract captures at the
arcade's native 224x288 and reproduced with 0 disagreeing pixels (docs/MS-PAC-SPEC.md,
"Attract mode"). The only invented numbers are the page order and the two timings, and they
are marked [F]; they live in core/constants.py (C.ATTRACT_*).

What the captures establish, and what that means for the drawing:

* Attract pages sit on a plain black board. Rows 24..271 of both lettering captures hold no
  maze, no pellets and no actors, so an attract frame must not blit the wall art or pellets.
* Both lettering pages carry the same HUD: `1UP`, `HIGH SCORE`, `2UP` (459 white pixels in
  rows 0..20 = 76 + 248 + 87 + 48), the score shown as `00` under `1UP`, nothing at all under
  `HIGH SCORE`, and `CREDIT n` in the bottom band -- no life icons.
* The bottom band of both pages also carries the red `© MIDWAY MFG CO` / `1980/1981` line and
  the Midway "M" logo to its left.
* The intermission demos carry no HUD text at all (measured white ink in the HUD band = 0)
  and only the fruit-history row.

Text goes through the caller's Font object so a test can record the strings a page asked for.
"""
import pygame

from core import constants as C
from render import font8, pixelart

# Measured pens. Same values as render/draw.py and render/pixelart.py (a test asserts the
# three never drift).
ARC_WHITE = (222, 222, 255)
YELLOW = (255, 255, 0)
RED = (255, 0, 0)
PEACH = (255, 184, 81)
DEEP_PEACH = (222, 151, 81)
FRIGHT_BLUE = (33, 33, 255)

# ------------------------------------------------------------------- lettering
# Each line is (text, first 8 px slot, ink top row, pen), measured tile by tile; every one of
# them reproduces the capture's ink exactly (all drawn pixels present, none missing).
TITLE_LINES = (
    # The title really is quoted, and the ROM closes it with the mirrored quote glyph.
    ('"MS PAC-MAN\u201d', 10, 56, PEACH),        # ink x82..174, rows 56..62
    ('STARRING', 10, 104, ARC_WHITE),            # 228 px
    ('MS PAC-MAN', 10, 128, YELLOW),             # 250 px
)
INSTRUCTION_LINES = (
    ('PUSH START BUTTON', 6, 120, PEACH),        # 406 px
    ('1 PLAYER ONLY', 8, 136, PEACH),            # 283 px
    ('ADDITIONAL', 2, 192, DEEP_PEACH),          # 267 px
    ('AT', 16, 192, DEEP_PEACH),                 # 48 px
)
# `ADDITIONAL [life icon] AT 10000 pts`: the icon is the arcade's own Ms. Pac-Man life sprite
# at x104..119, the number right-aligns on tile 23 (ink x154..191) and `pts` is printed from
# font8's 5 row set two rows lower, at x200..216 rows 194..198.
EXTRA_LIFE_LAST_SLOT = 23
EXTRA_LIFE_INK_Y = 192
LIFE_ICON_AT = (104, 184)
PTS_AT = (200, 194)

# The red copyright line every attract page carries, and the Midway "M" that sits to its left
# (ink x48..77, rows 224..255; 260 blue + 260 red + 216 white pixels).
BAND_LINES = (
    (u'\xa9 MIDWAY MFG CO', 11, 232, RED),       # 343 px
    ('1980/1981', 14, 248, RED),                 # 198 px
)
MIDWAY_LOGO_AT = (48, 224)
MIDWAY_LOGO_PENS = {'F': FRIGHT_BLUE, 'R': RED, 'W': ARC_WHITE}
MIDWAY_LOGO = (
    '.......FFFFFFFFFFFFFFFFFFFFFFF',
    '.......FFFFFFFFFFFFFFFFFFFFFFF',
    '.......FFFFFFFFFFFFFFFFFFFFFFF',
    '.......FFFFFFFFFFFFFFFFFFFFFFF',
    '......FFFFFFWWWWFFFFWWWWWFFFF.',
    '......FFFFFFWWWWFFFFWWWWWFFFF.',
    '......FFFFFWWWWWFFFWWWWWFFFFF.',
    '......FFFFFWWWWWFFFWWWWWFFFFF.',
    '.....FFFFFFWWFWWFFWWFWWFFFFF..',
    '.....FFFFFFWWFWWFFWWFWWFFFFF..',
    '.....FFFFFWWWFWWFWWFWWWFFFFF..',
    '.....FFFFFWWWFWWFWWFWWWFFFFF..',
    '....FFFFFFWWFFWWWWFFWWFFFFF...',
    '....FFFFFFWWFFWWWWFFWWFFFFF...',
    '....FFFFFWWWFFWWWFFWWWFFFFF...',
    '....FFFFFWWWFFWWWFFWWWFFFFF...',
    '...RRRRRRWWWWRRRRWWWWWRRRR....',
    '...RRRRRRWWWWRRRRWWWWWRRRR....',
    '...RRRRRWWWWWRRRWWWWWRRRRR....',
    '...RRRRRWWWWWRRRWWWWWRRRRR....',
    '..RRRRRRWWRWWRRWWRWWRRRRR.....',
    '..RRRRRRWWRWWRRWWRWWRRRRR.....',
    '..RRRRRWWWRWWRWWRWWWRRRRR.....',
    '..RRRRRWWWRWWRWWRWWWRRRRR.....',
    '.RRRRRRWWRRWWWWRRWWRRRRR......',
    '.RRRRRRWWRRWWWWRRWWRRRRR......',
    '.RRRRRWWWRRWWWRRWWWRRRRR......',
    '.RRRRRWWWRRWWWRRWWWRRRRR......',
    'RRRRRRRRRRRRRRRRRRRRRRR.......',
    'RRRRRRRRRRRRRRRRRRRRRRR.......',
    'RRRRRRRRRRRRRRRRRRRRRRR.......',
    'RRRRRRRRRRRRRRRRRRRRRRR.......',
)

# ---------------------------------------------------------- the dashed title box
# Ink box x60..193, rows 88..149: 2x2 dashes on a 4 px pitch, pen RED. Three of the four
# borders carry dashes (34 on top, 14 on the right, 34 on the bottom) and march clockwise as
# one 82-dash ring; the LEFT border is solid red in every capture, so it is not part of the
# ring and never carries the travelling white dash.
BOX_LEFT_X, BOX_TOP_Y = 60, 88
BOX_RIGHT_X, BOX_BOTTOM_Y = 192, 148
BOX_INK = (60, 88, 193, 149)
DASH_PX, DASH_PITCH = 2, 4
TOP_DASHES, RIGHT_DASHES, BOTTOM_DASHES = 34, 14, 34
BOX_RING = TOP_DASHES + RIGHT_DASHES + BOTTOM_DASHES          # 82


def box_dashes(phase):
    """((x, y, pen), ...) for the box at conveyor phase `phase`.

    A dash is ARC_WHITE when `(ring - phase) % C.ATTRACT_BOX_WHITE_DASHES == 0`, i.e. one
    white dash every 16 dashes. Two captures pin the model down: phase 4 puts whites on top
    dashes 4 and 20, right dash 2 (y100) and bottom dashes 13 and 29; phase 8 puts them on top
    8 and 24, right 6 and bottom 9 and 25. Both frames hold exactly five white dashes, which
    is what an 82 dash ring with a 16 dash period produces.
    """
    white = C.ATTRACT_BOX_WHITE_DASHES
    dashes = []
    for i in range(TOP_DASHES):
        ring = i
        x = BOX_LEFT_X + i * DASH_PITCH
        pen = ARC_WHITE if (ring - phase) % white == 0 else RED
        dashes.append((x, BOX_TOP_Y, pen))
    for j in range(RIGHT_DASHES):
        ring = TOP_DASHES + j
        y = BOX_TOP_Y + DASH_PITCH + j * DASH_PITCH            # 92, 96, ... 144
        pen = ARC_WHITE if (ring - phase) % white == 0 else RED
        dashes.append((BOX_RIGHT_X, y, pen))
    for k in range(BOTTOM_DASHES):
        # Bottom dashes run left to right, but the conveyor runs right to left along it.
        ring = TOP_DASHES + RIGHT_DASHES + (BOTTOM_DASHES - 1 - k)
        x = BOX_LEFT_X + k * DASH_PITCH
        pen = ARC_WHITE if (ring - phase) % white == 0 else RED
        dashes.append((x, BOX_BOTTOM_Y, pen))
    for m in range(RIGHT_DASHES):
        dashes.append((BOX_LEFT_X, BOX_TOP_Y + DASH_PITCH + m * DASH_PITCH, RED))
    return dashes


def draw_box(surf, phase):
    for x, y, pen in box_dashes(phase):
        pygame.draw.rect(surf, pen, (x, y, DASH_PX, DASH_PX))


# ------------------------------------------------------------- the four ghosts
# Ink x41..54 (14 px wide), 14 rows tall, tops at y86 / y102 / y117 / y133: 126 body pixels for
# blinky, inky and sue, 128 for pinky, plus 24 ARC_WHITE eye pixels and 8 FRIGHT_BLUE pupils.
# The bitmaps come from render/pixelart.py (the one home of actor art); an attract ghost faces
# UP and wears the skirt shape the capture caught her in.
GHOST_LEFT_X = 41
GHOST_TOPS = {'blinky': 86, 'pinky': 102, 'inky': 117, 'sue': 133}
GHOST_FACING = C.UP
GHOST_ROW_PENS = {'W': ARC_WHITE, 'F': FRIGHT_BLUE}
# The lower pair does not sit still: the two captured title frames put inky and sue exactly 1 px
# lower in the later one (117/133 -> 118/134) while blinky and pinky stay on 86 and 102, and the
# bitmap itself is identical -- only its row moves. Two frames cannot give a cycle, so the cycle
# is ours [F], tied to the measured white-dash cycle: half of every 16 dash march sits 1 px
# lower. That reproduces both frames (phase 4 -> 0 px, phase 8 -> 1 px).
GHOST_BOB_GHOSTS = ('inky', 'sue')


def ghost_bob(phase, name):
    """Extra rows for a ghost at conveyor phase `phase`."""
    if name not in GHOST_BOB_GHOSTS:
        return 0
    return 1 if (phase % C.ATTRACT_BOX_WHITE_DASHES) >= C.ATTRACT_BOX_WHITE_DASHES // 2 else 0


def ghost_rows(name):
    """The 14 rows of one attract ghost: the UP-facing bitmap plus her own skirt phase."""
    return pixelart.ghost_rows(GHOST_FACING, pixelart.GHOST_SKIRT_PHASES[name])


def draw_ghost(surf, name, phase=0, colour=None):
    """One attract ghost, straight from the measured bitmap."""
    top = GHOST_TOPS[name] + ghost_bob(phase, name)
    pens = dict(GHOST_ROW_PENS, X=colour or C.GHOST_COLORS[name])
    pixelart.blit_rows(surf, ghost_rows(name), GHOST_LEFT_X, top, pens)


# ------------------------------------------------------------- attract Ms. Pac-Man
# Ink x120..132 (13 px wide), rows 157..170: 86 YELLOW, 20 RED and 3 FRIGHT_BLUE pixels --
# the same pen census as the life icon in pixelart.ICONS['life']. She faces LEFT, which is the
# canonical orientation of pixelart.MS_PAC_ROWS, so this page blits that bitmap directly. She is
# drawn static: the capture proves this frame, and a mouth cycle would be invented.
MS_PAC_AT = (120, 157)
MS_PAC_PENS = {'Y': YELLOW, 'R': RED, 'F': FRIGHT_BLUE}


def draw_mspacman(surf):
    left, top = MS_PAC_AT
    pixelart.blit_rows(surf, pixelart.MS_PAC_ROWS, left, top, MS_PAC_PENS)


# -------------------------------------------------------------------- page clock
# The rotation itself lives in core/constants.py (C.ATTRACT_PAGES); these two turn the front
# end's frame counter into a page and a box phase.
def page_at(frame):
    """(page name, frames into that page) for the attract clock."""
    t = frame % C.ATTRACT_PAGE_FRAMES
    for name, frames in C.ATTRACT_PAGES:
        if t < frames:
            return name, t
        t -= frames
    raise AssertionError('C.ATTRACT_PAGES must sum to C.ATTRACT_PAGE_FRAMES')


def box_phase(frame):
    """Conveyor phase of the title box: it keeps marching across the whole rotation."""
    return frame // C.ATTRACT_BOX_DASH_FRAMES


# -------------------------------------------------------------------- drawing
def draw_text_lines(surf, font, lines):
    for text, slot, ink_y, pen in lines:
        font.draw_text(surf, text, slot * C.TILE_PX, ink_y, pen)


def draw_midway_logo(surf):
    left, top = MIDWAY_LOGO_AT
    for row_y, row in enumerate(MIDWAY_LOGO):
        for col, ch in enumerate(row):
            if ch != '.':
                surf.set_at((left + col, top + row_y), MIDWAY_LOGO_PENS[ch])


def draw_band(surf, font, credits):
    """The red Midway credit line, its logo, and `CREDIT n` in the 2-row bottom band."""
    draw_text_lines(surf, font, BAND_LINES)
    draw_midway_logo(surf)
    font.draw_text(surf, 'CREDIT', C.HUD_CREDIT_LABEL_SLOT * C.TILE_PX,
                   C.HUD_CREDIT_INK_Y, ARC_WHITE)
    font.draw_number(surf, credits, C.HUD_CREDIT_DIGIT_SLOT * C.TILE_PX,
                     C.HUD_CREDIT_INK_Y, ARC_WHITE)


def draw_hud(surf, font, credits):
    """The HUD both lettering pages carry.

    Measured: 1UP + HIGH SCORE + 2UP + `00` = 459 white pixels and nothing else in rows
    0..20 -- the high score slot stays empty in attract, the player score prints as `00`, and
    the bottom band is CREDIT alone (no life icons).
    """
    font.draw_text(surf, '1UP', C.HUD_1UP_SLOT * C.TILE_PX, C.HUD_LABEL_INK_Y, ARC_WHITE)
    font.draw_text(surf, 'HIGH SCORE', C.HUD_HIGH_LABEL_SLOT * C.TILE_PX,
                   C.HUD_LABEL_INK_Y, ARC_WHITE)
    font.draw_text(surf, '2UP', C.HUD_2UP_SLOT * C.TILE_PX, C.HUD_LABEL_INK_Y, ARC_WHITE)
    font.draw_number(surf, 0, C.HUD_SCORE_LAST_SLOT * C.TILE_PX, C.HUD_SCORE_INK_Y,
                     ARC_WHITE, min_digits=2)
    draw_band(surf, font, credits)


def draw_title_page(surf, font, box_phase, credits):
    draw_box(surf, box_phase)
    for name in C.GHOST_NAMES:
        draw_ghost(surf, name, box_phase)
    draw_mspacman(surf)
    draw_text_lines(surf, font, TITLE_LINES)
    draw_hud(surf, font, credits)


def draw_instructions_page(surf, font, credits):
    draw_text_lines(surf, font, INSTRUCTION_LINES)
    font.draw_number(surf, C.EXTRA_LIFE_SCORE, EXTRA_LIFE_LAST_SLOT * C.TILE_PX,
                     EXTRA_LIFE_INK_Y, DEEP_PEACH)
    font.draw_small_text(surf, 'pts', PTS_AT[0], PTS_AT[1], DEEP_PEACH)
    pixelart.blit(surf, 'life', LIFE_ICON_AT[0], LIFE_ICON_AT[1])
    draw_hud(surf, font, credits)
