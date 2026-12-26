"""The arcade's own character set: Ms. Pac-Man's text, glyph by glyph.

Every glyph here was decoded off the arcade screenshots tile by tile: 7 ink rows (8 for the
copyright sign) inside an 8-pixel character slot. `pad` is the blank gap between the left edge
of the slot and the first ink column; `rows` is the ink itself ('#' ink, '.' nothing). Because the glyphs
are measured rather than drawn, the HUD labels, the scores, `READY!` and `GAME  OVER` land on
the same pixels the arcade uses (docs/MS-PAC-SPEC.md, "Text & HUD").

J, K, Q, X, Z and '.' are the only glyphs no available screenshot showed; they are rebuilt in
the same 7-row style and kept in a separate table so the measured half stays pure.
"""
import pygame

CELL = 8              # the arcade character slot is 8 px wide
INK_MAX_ROWS = 8      # letters and digits use 7 rows; '©' fills all 8

# ------------------------------------------------------------------ measured glyphs
_MEASURED = {
    'A': (1, (
        '..###..',
        '.##.##.',
        '##...##',
        '##...##',
        '#######',
        '##...##',
        '##...##',
)),
    'B': (1, (
        '######.',
        '##...##',
        '##...##',
        '######.',
        '##...##',
        '##...##',
        '######.',
)),
    'C': (1, (
        '..####.',
        '.##..##',
        '##.....',
        '##.....',
        '##.....',
        '.##..##',
        '..####.',
)),
    'D': (1, (
        '#####..',
        '##..##.',
        '##...##',
        '##...##',
        '##...##',
        '##..##.',
        '#####..',
)),
    'E': (2, (
        '######',
        '##....',
        '##....',
        '#####.',
        '##....',
        '##....',
        '######',
)),
    'F': (1, (
        '#######',
        '##.....',
        '##.....',
        '######.',
        '##.....',
        '##.....',
        '##.....',
)),
    'G': (1, (
        '..#####',
        '.##....',
        '##.....',
        '##..###',
        '##...##',
        '.##..##',
        '..#####',
)),
    'H': (1, (
        '##...##',
        '##...##',
        '##...##',
        '#######',
        '##...##',
        '##...##',
        '##...##',
)),
    'I': (2, (
        '######',
        '..##..',
        '..##..',
        '..##..',
        '..##..',
        '..##..',
        '######',
)),
    'L': (2, (
        '##....',
        '##....',
        '##....',
        '##....',
        '##....',
        '##....',
        '######',
)),
    'M': (1, (
        '##...##',
        '###.###',
        '#######',
        '#######',
        '##.#.##',
        '##...##',
        '##...##',
)),
    'N': (1, (
        '##...##',
        '###..##',
        '####.##',
        '#######',
        '##.####',
        '##..###',
        '##...##',
)),
    'O': (1, (
        '.#####.',
        '##...##',
        '##...##',
        '##...##',
        '##...##',
        '##...##',
        '.#####.',
)),
    'P': (1, (
        '######.',
        '##...##',
        '##...##',
        '##...##',
        '######.',
        '##.....',
        '##.....',
)),
    'R': (1, (
        '######.',
        '##...##',
        '##...##',
        '##..###',
        '#####..',
        '##.###.',
        '##..###',
)),
    'S': (1, (
        '.####..',
        '##..##.',
        '##.....',
        '.#####.',
        '.....##',
        '##...##',
        '.#####.',
)),
    'T': (2, (
        '######',
        '..##..',
        '..##..',
        '..##..',
        '..##..',
        '..##..',
        '..##..',
)),
    'U': (1, (
        '##...##',
        '##...##',
        '##...##',
        '##...##',
        '##...##',
        '##...##',
        '.#####.',
)),
    'V': (1, (
        '##...##',
        '##...##',
        '##...##',
        '###.###',
        '.#####.',
        '..###..',
        '...#...',
)),
    'W': (1, (
        '##...##',
        '##...##',
        '##.#.##',
        '#######',
        '#######',
        '###.###',
        '##...##',
)),
    'Y': (2, (
        '##..##',
        '##..##',
        '##..##',
        '.####.',
        '..##..',
        '..##..',
        '..##..',
)),
    '0': (1, (
        '..###..',
        '.#..##.',
        '##...##',
        '##...##',
        '##...##',
        '.##..#.',
        '..###..',
)),
    '1': (2, (
        '..##..',
        '.###..',
        '..##..',
        '..##..',
        '..##..',
        '..##..',
        '######',
)),
    '2': (1, (
        '.#####.',
        '##...##',
        '....###',
        '..####.',
        '.####..',
        '###....',
        '#######',
)),
    '3': (1, (
        '.######',
        '....##.',
        '...##..',
        '..####.',
        '.....##',
        '##...##',
        '.#####.',
)),
    '4': (1, (
        '...###.',
        '..####.',
        '.##.##.',
        '##..##.',
        '#######',
        '....##.',
        '....##.',
)),
    '5': (1, (
        '######.',
        '##.....',
        '######.',
        '.....##',
        '.....##',
        '##...##',
        '.#####.',
)),
    '6': (1, (
        '..####.',
        '.##....',
        '##.....',
        '######.',
        '##...##',
        '##...##',
        '.#####.',
)),
    '7': (1, (
        '#######',
        '##...##',
        '....##.',
        '...##..',
        '..##...',
        '..##...',
        '..##...',
)),
    '8': (1, (
        '.####..',
        '##...#.',
        '###..#.',
        '.####..',
        '#..####',
        '#....##',
        '.#####.',
)),
    '9': (1, (
        '.#####.',
        '##...##',
        '##...##',
        '.######',
        '.....##',
        '....##.',
        '.####..',
)),
    '!': (2, (
        '..###',
        '..###',
        '.###.',
        '.##..',
        '.#...',
        '.....',
        '#....',
)),
    '"': (2, (
        '##.##',
        '##.##',
        '#..#.',
        '.#..#',
)),
    # The ROM prints a different glyph when a quoted string *closes*: rows 3 and 4 are the
    # mirror of the opening quote. Measured on the title screen, where the quoted title opens
    # at tile 10 with the glyph above (12/12 ink pixels) and closes at tile 21 with this one.
    '\u201d': (2, (
        '##.##',
        '##.##',
        '.#..#',
        '#..#.',
)),
    '-': (3, (
        '###',
)),
    '/': (1, (
        '......#',
        '.....#.',
        '....#..',
        '...#...',
        '..#....',
        '.#.....',
        '#......',
)),
    '©': (0, (
        '..####..',
        '.#....#.',
        '#..##..#',
        '#.#....#',
        '#.#....#',
        '#..##..#',
        '.#....#.',
        '..####..',
)),
}

# ------------------------------------------------------------------ rebuilt glyphs
_REBUILT = {
    'J': (1, (
        '..#####',
        '....##.',
        '....##.',
        '....##.',
        '##.##..',
        '##.##..',
        '.###...',
    )),
    'K': (1, (
        '##...##',
        '##..##.',
        '##.##..',
        '####...',
        '##.###.',
        '##..##.',
        '##...##',
    )),
    'Q': (1, (
        '.#####.',
        '##...##',
        '##...##',
        '##...##',
        '##...##',
        '##.#.##',
        '.####.#',
    )),
    'X': (1, (
        '##...##',
        '##...##',
        '.##.##.',
        '..###..',
        '.##.##.',
        '##...##',
        '##...##',
    )),
    'Z': (1, (
        '#######',
        '.....##',
        '....##.',
        '...##..',
        '..##...',
        '.##....',
        '#######',
    )),
    '.': (3, (
        '##',
        '##',
    )),
}

GLYPHS = dict(_MEASURED)
GLYPHS.update(_REBUILT)

# Vertical placement inside the glyph box. Measured: the hyphen sits at mid height; the period
# sits on the baseline; everything else starts at the top row.
_V_OFFSET = {'-': 3, '.': 5}

for _ch, _entry in GLYPHS.items():
    _pad, _rows = _entry
    if len(_rows) > INK_MAX_ROWS or _pad + max(len(_r) for _r in _rows) > CELL:
        raise ValueError('glyph %r does not fit the %d px slot' % (_ch, CELL))

# ------------------------------------------------- the 5 row set (the word `pts` only)
# The message ROM carries a second, shorter set used only for the word `pts` in the
# dot/energizer legend (`10 pts`, `50 pts`). It is not part of the 7 row character set: the
# glyphs are 5 rows tall, 5 px wide and advance 6 px instead of 8. Measured on the attract
# instructions page at x200..216, rows 194..198, where `pts` sits on the same baseline as the
# 7 row `AT` printed in the row above (ink_y 192), and totals 34 lit pixels.
SMALL_ROWS = 5
SMALL_CELL = 6
_SMALL = {
    'p': (
        '####.',
        '#...#',
        '####.',
        '#....',
        '#....',
    ),
    't': (
        '#####',
        '..#..',
        '..#..',
        '..#..',
        '..#..',
    ),
    's': (
        '.####',
        '#....',
        '.###.',
        '....#',
        '####.',
    ),
}

for _ch, _rows in _SMALL.items():
    if len(_rows) != SMALL_ROWS or max(len(_r) for _r in _rows) > SMALL_CELL:
        raise ValueError('small glyph %r does not fit the %d px cell' % (_ch, SMALL_CELL))

_cache = {}
_small_cache = {}


def glyph(ch):
    """(pad, rows) for `ch`. Raises ValueError for a character the ROM has no glyph for."""
    if ch not in GLYPHS:
        raise ValueError('the arcade font has no glyph for %r' % ch)
    return GLYPHS[ch]


def small_glyph(ch):
    """Rows of the 5 row set. Raises ValueError for a character it has no glyph for."""
    if ch not in _SMALL:
        raise ValueError('the arcade 5-row set has no glyph for %r' % ch)
    return _SMALL[ch]


def glyph_surface(ch, colour):
    """A CELL-wide SRCALPHA surface holding `ch` in `colour` (cached per glyph/colour)."""
    key = (ch, colour)
    surf = _cache.get(key)
    if surf is None:
        pad, rows = glyph(ch)
        surf = pygame.Surface((CELL, len(rows)), pygame.SRCALPHA)
        for row_y, row in enumerate(rows):
            for col, bit in enumerate(row):
                if bit == '#':
                    surf.set_at((pad + col, row_y), colour + (255,))
        _cache[key] = surf
    return surf


def small_glyph_surface(ch, colour):
    """A SMALL_CELL-wide SRCALPHA surface holding a 5 row glyph (cached per glyph/colour)."""
    key = (ch, colour)
    surf = _small_cache.get(key)
    if surf is None:
        rows = small_glyph(ch)
        surf = pygame.Surface((SMALL_CELL, SMALL_ROWS), pygame.SRCALPHA)
        for row_y, row in enumerate(rows):
            for col, bit in enumerate(row):
                if bit == '#':
                    surf.set_at((col, row_y), colour + (255,))
        _small_cache[key] = surf
    return surf


def width(text):
    """How far `text` advances: one 8 px slot per character, even for blanks."""
    return CELL * len(text)


def draw_text(surf, text, slot_x, ink_y, colour):
    """Draw `text` with its first glyph in the slot whose left edge is `slot_x`.

    `ink_y` is the top row of the glyph box. Returns the x just past the last slot.
    """
    x = slot_x
    for ch in text:
        if ch != ' ':
            _pad, _rows = glyph(ch)
            surf.blit(glyph_surface(ch, colour), (x, ink_y + _V_OFFSET.get(ch, 0)))
        x += CELL
    return x


def draw_text_center(surf, text, centre_x, ink_y, colour):
    """Draw `text` so that its slot block is centred on `centre_x`."""
    return draw_text(surf, text, centre_x - width(text) // 2, ink_y, colour)


def draw_small_text(surf, text, x, top_y, colour):
    """Draw from the 5 row set. `x` is the left edge of the first glyph, `top_y` its top row.

    Unlike `draw_text` this advances SMALL_CELL (6 px) per character; `top_y` is the ink top
    row, not an `ink_y` slot row, because these glyphs are 2 rows shorter than the rest.
    """
    for ch in text:
        if ch != ' ':
            surf.blit(small_glyph_surface(ch, colour), (x, top_y))
        x += SMALL_CELL
    return x


def draw_number(surf, value, last_slot_x, ink_y, colour, min_digits=1):
    """Right-aligned number: the LAST digit occupies the slot starting at `last_slot_x`.

    The arcade right-aligns and never zero-pads (measured: 5, 4 and 3 digit scores all end on
    the same slot), so `min_digits` only guarantees something is shown for 0.
    """
    digits = str(int(value))
    if len(digits) < min_digits:
        digits = digits.zfill(min_digits)
    return draw_text(surf, digits, last_slot_x - CELL * (len(digits) - 1), ink_y, colour)


class Font:
    """The same three entry points as a swappable object.

    A renderer holds one of these so a test can subclass it and record the exact strings the
    game asked for without changing what is drawn.
    """

    def draw_text(self, surf, text, slot_x, ink_y, colour):
        return draw_text(surf, text, slot_x, ink_y, colour)

    def draw_text_center(self, surf, text, centre_x, ink_y, colour):
        return draw_text_center(surf, text, centre_x, ink_y, colour)

    def draw_number(self, surf, value, last_slot_x, ink_y, colour, min_digits=1):
        return draw_number(surf, value, last_slot_x, ink_y, colour, min_digits)

    def draw_small_text(self, surf, text, x, top_y, colour):
        return draw_small_text(surf, text, x, top_y, colour)
