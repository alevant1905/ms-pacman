"""Per-level lookups: board/map/colour selection, difficulty, scatter-chase frames, fright,
speeds, Elroy, house release and fruit. All tables live in core/constants.py (documented in
docs/MS-PAC-SPEC.md); this module only selects from them.

Every per-level quantity is reached the way the arcade reaches it. Maps and pens come from the
board byte at 4E13 and the routines that index the tables at 94DF and 95AE; speeds, house
counters, Elroy thresholds, fright time and house-exit units come from the *difficulty number*
the pointer at 4E0A has arrived at (ROM 0712 loads `A` from it, then uses `IX = 0796 + 6 * A`).
`maze_selection` and `difficulty_row` are the two places where a round becomes ROM data, so a
DIP change, a wrapped board byte or a stuck pointer is modelled once and every lookup below
follows it.
"""
import collections

from . import constants as C

# One round's selection results: the board byte at 4E13, the map from 94DF, the maze-colour code
# from 95AE, whether each came from the ROM's fold loop or from indexing its table straight, and
# the routines that would have indexed past their table on this board.
Selection = collections.namedtuple(
    'Selection', 'board maze colour maze_folded colour_folded overrun')


# ---------------------------------------------------------------- board, maps, colours
def boards_cleared(level):
    """How many boards this round follows. The difficulty pointer's view: it never wraps."""
    return level - 1


def board_for_level(level):
    """The byte at ROM 4E13 for this round: 0 = round 1.

    ROM 0A90 bumps it with `inc (hl)` on a single byte, so it wraps back to 0 at round 257 and
    every board-indexed table (maps, pens, tunnel paint, cut scenes, fruit) starts its cycle
    again. The disassembly carries GCC's own patches for the wrap -- "level 141 mspac fix" and
    "level 255 pac fix", both commented out at 0A90 in the board this replica models -- so the
    wrap is what the hardware actually does.
    """
    return (level - 1) & C.BOARD_COUNTER_MASK


def _s8(value):
    """The signed value the Z80 sees in an 8-bit result."""
    value &= 0xFF
    return value - 0x100 if value & 0x80 else value


def _jp_p(value):
    """What `JP P` really tests: bit 7 of the result, i.e. "not negative".

    Every board guard in these routines is written `cp / jp p` and annotated in the
    disassembly "should be JP NC, not JP P". For results in -128..127 the two tests agree, so
    the bug changes nothing; it only changes the answer when a subtraction wraps into 128..255,
    which is exactly where the board byte runs past the end of its table.
    """
    return _s8(value) >= 0


def _folded_index(board, gate, period):
    """The fold at 94D4 / 95A3: `sub #gate`, then `sub #period` while the result stays
    not-negative (`jp p` counts 0 as positive), then `add #gate`.

    That loop leaves A in [-period, -1], so its answer is `(board - gate) % period +
    gate - period` -- it always lands in [gate - period, gate - 1]: 5..12 for the 13-byte map
    table, 5..20 for the 21-byte pen table. A folded board therefore never runs off the end of
    its table, which is the whole point of the loop.

    Python's `%` is floor-mod, so it is the loop's answer for every board the ROM actually
    folds (board - gate in 0..127) and a sane stand-in where the ROM would have indexed past
    its table instead.
    """
    return (board - gate) % period + gate - period


def _select_table_entry(board, gate, period, table):
    """ROM 94BD + 94D4 (maps) and ROM 9590 + 95A3 (pens), as one helper.

    The ROM's trace::

        ld   a,(4E13)          ; the board byte
        cp   #gate             ; #0d for the maps, #15 for the pens
        jp   p,#fold           ; taken when A - gate is 0..127
        <use A straight as the index into table>
        fold: sub #gate
        loop: sub #period      ; #08 for the maps, #10 for the pens
              jp   p,#loop
              add  a,#gate
              jr   <use A straight as the index into table>

    Returns (index, folded, overrun). `overrun` is not None where the ROM would use the board
    straight as an index past its table's end; this replica folds instead, which is on the
    Divergences list in docs/MS-PAC-SPEC.md.
    """
    if _jp_p(board - gate):
        return _folded_index(board, gate, period), True, None
    if 0 <= board < len(table):
        return board, False, None
    return (_folded_index(board, gate, period), True,
            'board %d indexes past the %d-byte table (ROM %s)' % (
                board, len(table),
                '94DF' if table is C.MAZE_ORDER_TABLE else '95AE'))


def maze_selection(level):
    """ROM 94BD and ROM 9590 for one round: board byte, map 1..4, maze-colour pen code.

    Maps: boards 0-12 index the 13-byte table at 94DF straight (maze 1,1,2,2,2,3,3,3,3,4,4,4,4);
    every board from 13 folds onto 5..12, so from round 14 on the maps cycle 3,3,3,3,4,4,4,4 with
    period 8 boards. Pens: boards 0-20 index the 21-byte table at 95AE straight; every board from
    21 folds onto 5..20, so from round 14 on the pens cycle lilac, salmon, brown, dark blue with
    period 16 boards. 16 is a multiple of 8, so the cycles stay locked together: maze 3 is only
    ever brown or lilac, maze 4 only ever dark blue or salmon.
    """
    board = board_for_level(level)
    map_index, maze_folded, maze_overrun = _select_table_entry(
        board, C.MAZE_ORDER_GATE, C.MAZE_ORDER_PERIOD, C.MAZE_ORDER_TABLE)
    colour_index, colour_folded, colour_overrun = _select_table_entry(
        board, C.MAZE_COLOUR_GATE, C.MAZE_COLOUR_PERIOD, C.MAZE_COLOUR_CODES)
    return Selection(board, C.MAZE_ORDER_TABLE[map_index] + 1,
                     C.MAZE_COLOUR_CODES[colour_index],
                     maze_folded, colour_folded,
                     tuple(o for o in (maze_overrun, colour_overrun) if o))


def maze_for_level(level):
    """Which of the four maps this round plays (1..4), from ROM 94DF via 94BD."""
    return maze_selection(level).maze


def maze_colour_code(level):
    """The maze-colour pen code ROM 95AE writes for this round.

    `constants.MAZE_COLOUR_PENS` gives the pens a code stands for; each map's `colour_codes`
    block in mazes/mazeN.json lists exactly the palettes the ROM can assign to it.
    """
    return maze_selection(level).colour


def rom_selection_overruns(level):
    """Rounds where the ROM's own guard would index past the end of its table ([] normally).

    Both guards read a *signed* byte, so a board of 141 (maps) or 149 (pens) wraps `A - gate`
    negative, the fold is skipped and the board byte becomes the index. Rounds 1-141 and 1-149
    are clean; the thresholds are asserted in tests/test_game_flow.py.
    """
    return maze_selection(level).overrun


def act_for_level(level):
    """Act 1 = levels 1-2, act 2 = 3-5, act 3 = 6-9, act 4 = 10-13, then 4 levels each.

    This is our label for the arcade's level groups -- what the intermissions are named after and
    the shape the *Levels* table in docs/MS-PAC-SPEC.md prints. It selects nothing: the map comes
    from ROM 94DF and the pens from ROM 95AE.
    """
    if level <= 2:
        return 1
    if level <= 5:
        return 2
    return 3 + (level - 6) // 4


def intermission_for_level(level):
    """The intermission clearing this level plays (1/2/3), or None for none.

    Not the same thing as an act boundary: the arcade plays Act I after round 2, Act II after
    round 5, and Act III after rounds 9, 13 and 17 -- then nothing at all, even though the map
    rotation carries on. ROM 0A3B clamps the board byte to 20 and dispatches through the 21-entry
    table at 0A45, whose cut-scene entries sit at boards 1, 4, 8, 12 and 16 (entry 20 exists so
    the clamped case is safe). Because the dispatch reads the board byte, the cut scenes return
    when it wraps: round 258 plays Act I again.
    """
    return C.INTERMISSIONS.get(board_for_level(level))


# ---------------------------------------------------------------- difficulty
def difficulty_number(level, dip=C.DIFFICULTY_DIP):
    """The difficulty number this round runs with.

    The pointer at 4E0A starts on the first byte of the sequence and walks one byte further on
    every cleared board (ROM 0A90), but stops for good as soon as the byte it points at is 20
    (ROM 0A98: `cp #14 / ret z`). That is modelled by clamping the index, so the normal DIP is
    simply min(level - 1, 20) and the hard DIP reaches 20 on round 16.
    """
    seq = C.DIFFICULTY_SEQUENCES[dip]
    # The pointer at 4E0A is a separate thing from the board byte: it walks once per cleared
    # board and sticks at 20 for good, so it is driven by the count of cleared boards, not by
    # the wrapping board byte (a wrapped board must not send difficulty back down to 0).
    return seq[min(boards_cleared(level), len(seq) - 1)]


def difficulty_row(level, dip=C.DIFFICULTY_DIP):
    """The 6-byte row at ROM 0796 this round uses: speed block, unused byte, house counters,
    Elroy thresholds, fright time, house-exit units."""
    return C.DIFFICULTY_ROWS[difficulty_number(level, dip)]


# ---------------------------------------------------------------- scatter / chase
def phase_frames(level):
    """Ms. Pac-Man frame table: only commands up to 27 s fire, and every one of them
    switches the ghosts to *chase*, so the ghosts reverse twice and then chase forever.

    Keyed by the reversal-timing band: we have transcribed the timing blocks for the round-1,
    round-2-4 and round-5-20 bands, and rounds 21+ reuse the round-5-20 block (the *Dossier*
    prints the same timings for those levels).
    """
    band = 1 if level == 1 else (2 if level <= 4 else 5)
    out = []
    for frame, _arcade_cmd in C.ARCADE_PHASE_FRAMES[band]:
        if frame > C.MSPAC_SCATTER_CUTOFF_FRAMES:
            break
        out.append((frame, 'chase'))
    return out


def phase_command(level, frame):
    """'scatter' during the opening window, 'chase' from the first reversal on.

    In Ms. Pac-Man only the commands at frame <= 27 s fire and each one selects
    *chase*, so there is exactly one scatter window per round and the ghosts chase
    for the rest of it. `phase_frames` still lists every reversal (the second one is
    a pure reversal with no mode change — that is the authentic behaviour).
    """
    frames = phase_frames(level)
    if frames and frame < frames[0][0]:
        return 'scatter'
    return 'chase'


def scatter_active(level, frame):
    return phase_command(level, frame) == 'scatter'


# ---------------------------------------------------------------- frightened mode
def fright_frames(level):
    """Frames the ghosts stay blue after one energizer (ROM 0861 -> 4DBD -> 4DCB).

    The counter is decremented twice per frame, so frames = raw / 2; a raw value of 1 lands
    below a single frame, which is a round with no frightened period at all.
    """
    raw = C.FRIGHT_RAW[difficulty_row(level)[4]]
    return raw // C.FRIGHT_RAW_DECREMENTS_PER_FRAME


def fright_seconds(level):
    return fright_frames(level) / C.FPS


def fright_flash_frames(level):
    """Frames at the end of the period during which the ghosts blink.

    ROM 0AE7 starts the blinking when 4DCB drops under #0100 raw units (128 frames), so a
    shorter period blinks for its whole length instead of only its last 128 frames.
    """
    return min(fright_frames(level),
               C.FRIGHT_FLASH_START_RAW // C.FRIGHT_RAW_DECREMENTS_PER_FRAME)


def fright_flash_toggle_bounds(level):
    """(first, last): indices of the first toggle that can change a pen, and the last toggle.

    ROM 0AD3/0BD2: the colour counter 4DC8 is cleared when the energizer is eaten (1A97), each
    frame either offers a toggle (when it reads 0) or decrements, and a frame that offers a
    toggle *also* decrements, so the pen is offered a toggle on the 1st, 15th, 29th ... frame of
    the period: every 14 frames, counting from the energizer. A toggle only changes the pen while
    4DCB is under #0100 (ROM 0AE7), so `first` is the first toggle whose frame lies in the blink
    window and `last` is the final toggle before the counter runs out.
    """
    frames = fright_frames(level)
    if frames <= 0:
        return 0, -1
    window = C.FRIGHT_FLASH_START_RAW // C.FRIGHT_RAW_DECREMENTS_PER_FRAME
    interval = C.FRIGHT_FLASH_INTERVAL_FRAMES
    first = max(0, (frames - window + interval - 1) // interval)
    return first, (frames - 1) // interval


def fright_flashes(level):
    """How many white flashes the ghosts make.

    Derived, not transcribed: every other toggle inside the blink window opens a white segment,
    so the count is ceil(toggles / 2). That reproduces the counts *FAQ1298* lists for rounds 1-18
    (5,5,5,5,5,5,5,5,3,5,5,3,3,5,3,3,0,3) exactly, which is why no per-level flash table is
    kept.
    """
    first, last = fright_flash_toggle_bounds(level)
    toggles = last - first + 1
    return (toggles + 1) // 2 if toggles > 0 else 0


def fright_blinks_white(level, frames_left):
    """Is the body pen white this many frames before the period ends (ROM 0AE3-0AE9)?

    The phase is anchored on the energizer, not on the end of the period: the first blink happens
    on the first toggle that falls inside the window and the pen then alternates every 14 frames,
    so a period that does not divide evenly by 14 ends mid-segment (round 1 flashes 14, 14, 14,
    14, 10). On rounds whose whole period is under 128 frames (9, 12, 13, 15, 16, 18 ...) the
    ghosts start blinking the frame the energizer is eaten.
    """
    frames = fright_frames(level)
    if frames_left <= 0 or frames_left > frames:
        return False
    first, last = fright_flash_toggle_bounds(level)
    toggle = (frames - frames_left) // C.FRIGHT_FLASH_INTERVAL_FRAMES
    if toggle < first:
        return False
    return (toggle - first) % 2 == 0


# ---------------------------------------------------------------- speeds
def speed_band(level):
    """STEP_PATTERNS band, straight from difficulty-row byte 0 (ROM 0733: 330F + 42 * byte0)."""
    return C.SPEED_BANDS[difficulty_row(level)[0]]


def step_pattern(level, pattern):
    """The 16-frame pattern of 1-pixel steps for this level/pattern name."""
    return C.STEP_PATTERNS[speed_band(level)][pattern]


def pattern_steps(pattern_table, pattern, frame):
    return int(pattern_table[pattern][frame % 16])


def ghost_tunnel_slowdown_applies(level):
    return level <= C.GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL


def tunnel_pattern(level):
    """House pacing / leaving speed always uses the level-1 tunnel pattern."""
    return C.STEP_PATTERNS[C.HOUSE_PATTERN_LEVEL]['ghost_tunnel']


# ---------------------------------------------------------------- Cruise Elroy
def elroy_dots_eaten_limit(level, stage):
    """Pellets Pac-Man must have eaten before Blinky enters Elroy stage `stage`.

    ROM 20D7 computes `244 - pellets_eaten` and trips the flag when the threshold at 4DBB /
    4DBC (a pair from ROM 084F, selected by difficulty-row byte 3) is not below it, so the
    limit is `244 - threshold` whatever maze is on screen: 244 is Pac-Man's own pellet count,
    hard-coded into the routine. On a smaller Ms. Pac-Man maze the second stage can therefore
    sit past the last pellet and never fire.
    """
    threshold = C.ELROY_THRESHOLDS[difficulty_row(level)[3]][stage - 1]
    return C.ELROY_PELLETS_BASE - threshold


# ---------------------------------------------------------------- ghost house
def house_release_limit(ghost, level):
    """Dots Pac-Man must eat before this ghost is released, from ROM 0843.

    Difficulty-row byte 2 picks the row, and a row's bytes are Pinky / Inky / Sue in
    `HOUSE_COUNTER_PRIORITY` order. Blinky starts outside the house, so the ROM gives him no
    counter at all.
    """
    if ghost == 'blinky':
        return 0
    row = C.HOUSE_RELEASE_COUNTERS[difficulty_row(level)[2]]
    return row[C.HOUSE_COUNTER_PRIORITY.index(ghost)]


def house_timeout_frames(level):
    """Frames a ghost may sit in the house without eating a dot (ROM 0873 -> 4D95)."""
    return C.HOUSE_EXIT_UNITS[difficulty_row(level)[5]]


# ---------------------------------------------------------------- fruit
def fruit_random_index(rng=None):
    """ROM 8768-876F: `ld a,r / and #1f`, then `sub #07` until it borrows.

    The index is `((DRAM refresh counter) & 31) % 7`, so indices 0-3 land 5/32 of the time and
    4-6 land 4/32 -- the distribution Mark Spaeth worked out in the disassembly. A flat 1-in-7
    draw is *not* what the board does.

    `r` is the Z80's DRAM refresh counter, which no replica can reproduce; what is reproduced is
    the *shape* of the draw, fed from this replica's own reproducible per-round stream (`rng`).
    """
    if rng is None:
        import random
        raw = random.randrange(0x100)
    elif hasattr(rng, 'next'):
        raw = rng.next()
    else:
        raw = rng.randrange(0x100)
    return (raw & C.FRUIT_RANDOM_MASK) % C.FRUIT_COUNT


def fruit_for_level(level, rng=None):
    """Boards 0-6 use the seven fruits in board order; board 7 on rolls the ROM's dice."""
    board = board_for_level(level)
    if board <= C.FRUIT_FIXED_MAX_BOARD:
        return C.FRUITS[board]
    return C.FRUITS[fruit_random_index(rng)]
