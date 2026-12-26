"""All spec-verified constants for the Ms. Pac-Man replica.

Source of truth: docs/MS-PAC-SPEC.md. Every value carries a provenance marker
there ([V] verified, [R] reference-sourced, [T] transcription/feel). Never take a
constant from memory — if it is not in the spec, add it there first with its source.
"""

# ---------------------------------------------------------------- grid & timestep
TILE_PX = 8             # arcade tile is 8x8 pixels
TILES_X = 28            # playfield columns
TILES_Y = 31            # playfield rows (arcade *screen* is 36 rows; +3 = HUD band)
SCREEN_ROWS = 36
HUD_TOP_ROWS = 3
HUD_BOTTOM_ROWS = 2
FPS = 60
DT = 1.0 / FPS

# Playfield pixel size
FIELD_W = TILES_X * TILE_PX      # 224
FIELD_H = TILES_Y * TILE_PX      # 248
SCREEN_W = FIELD_W               # 224
SCREEN_H = SCREEN_ROWS * TILE_PX # 288

# Positions are stored in PIXELS, as the actor's *centre*. A tile centre sits at
# (8*t + 4). Integer arithmetic throughout: every speed is an integer number of
# 1-pixel steps per frame, so positions never need rounding.
MID = TILE_PX // 2               # 4 — offset of a tile centre inside its tile

# ---------------------------------------------------------------- directions
UP, LEFT, DOWN, RIGHT = 0, 1, 2, 3
DIR_VEC = {UP: (0, -1), LEFT: (-1, 0), DOWN: (0, 1), RIGHT: (1, 0)}
DIR_NAME = {UP: 'up', LEFT: 'left', DOWN: 'down', RIGHT: 'right'}
# Tie-break order for ghost turn selection (and the order the ROM tests turns in).
TURN_ORDER = (UP, LEFT, DOWN, RIGHT)


def opposite(d):
    return (d + 2) % 4


# ---------------------------------------------------------------- speeds
# Arcade speed is a 16-frame pattern of "how many 1-pixel steps to take this frame".
# 100% speed = 1.25 px/frame = 75 px/s = 9.375 tiles/s (1 step = 1 pixel).
STEP_PATTERNS = {
    # band -> {pattern -> 16 characters of 0/1/2}
    1: {
        'pacman':        '1111111111111111',
        'ghost':         '0111111111111111',
        'pacman_fright': '1111211111112111',
        'ghost_fright':  '0110110101101101',
        'ghost_tunnel':  '0101010101010101',
        'elroy1':        '1111111111111111',
        'elroy2':        '1111111121111111',
    },
    2: {
        'pacman':        '1111211111112111',
        'ghost':         '1111111121111111',
        'pacman_fright': '1111211112111121',
        'ghost_fright':  '0110110110110111',
        'ghost_tunnel':  '0110101011010101',
        'elroy1':        '1111211111112111',
        'elroy2':        '1111211112111121',
    },
    5: {
        'pacman':        '1121112111211121',
        'ghost':         '1111211112111121',
        'pacman_fright': '1121112111211121',
        'ghost_fright':  '0111011101110111',
        'ghost_tunnel':  '0110110101101101',
        'elroy1':        '1121112111211121',
        'elroy2':        '1121121121121121',
    },
    21: {
        'pacman':        '1111211111112111',
        'ghost':         '1111211112111121',
        'pacman_fright': '0000000000000000',
        'ghost_fright':  '0000000000000000',
        'ghost_tunnel':  '0110110101101101',
        'elroy1':        '1121112111211121',
        'elroy2':        '1121121121121121',
    },
}

# Ms. Pac-Man slows ghosts in the side tunnels on the first three rounds.
# ROM 95C3: `ld a,(4E13) / cp #03 / jp p,#2534`. `JP P` is taken when bit 7 of the 8-bit
# result of `A - 3` is clear, i.e. for boards 3..130, so the "slow ghost" bit (bit 6 of the
# colour grid) is painted only for boards 0-2 = rounds 1-3. The disassembly flags the guard
# as "should be JP NC, not JP P"; with JP NC the same boards 0-2 fall through, so the two
# only differ from board 131 on, where the wrapped result makes the ROM paint the bit again.
# Independently confirmed by *Wiki*, "Differences from Pac-Man": "the slowdown applied to the
# ghosts in the warp tunnels only applies to the first three rounds in this game".
GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL = 3

# ---- the slow paint itself: ROM 95C3 walks a chain of colour-grid deltas ----
# 95CB `ld hl,#95df` then 95CE `call #94bd`. 94BD returns BC = the 16-bit little-endian value
# at (the caller's HL + 2*map_number), so the 2-entry pointer table at 95DF decides which
# chain a map gets: map 0 (maze 1) -> #8b3d, map 1 (maze 2) -> #8e28. Maps 3 and 4 are never
# painted at all -- they first appear on board 5, and the gate above stops painting after
# board 2. Each chain byte is the distance from the *previous* cell (`rst 10` is `hl += a`,
# the ROM's own restart vector at 0010), the cell it lands on gets `set 6,(hl)`, and a 0 byte
# ends the chain. `core/maze.py::decode_slow_paint` walks it exactly this way and the cells it
# lands on are each map's `ghost_slow_cells` in mazes/mazeN.json: the slow zones in this game
# are ROM data, not a rule we derived. See docs/MS-PAC-SPEC.md, "Tunnels".
GHOST_SLOW_PAINT_TABLES = {
    # 8b3d: "data table used for drawing slow down tunnels on levels 1 and 2"
    1: (0x49, 0x09, 0x17, 0x09, 0x17, 0x09, 0x0E, 0xE0, 0xE0, 0xE0,
        0x29, 0x09, 0x17, 0x09, 0x17, 0x09, 0x00, 0x00),
    # 8e28: "data table used for drawing slow down tunnels on level 3"
    2: (0x42, 0x16, 0x0A, 0x16, 0x0A, 0x16, 0x0A, 0x20, 0x30, 0x20, 0x20, 0xDE,
        0xE0, 0x22, 0x20, 0x20, 0x20, 0x20, 0x16, 0x0A, 0x16, 0x16, 0x00, 0x00),
}
# Colour-grid addressing. #202D is the conversion behind `rst 0` (`jp #202d`): `sub #20` off
# both axes, `sla h` x5 with the two overflow bits caught by `rl b` (that is *32), then
# `ld bc,#4040 / add hl,bc`. Colour cells are the tile cells + #400 (2052: `ld de,#0400`).
# Fitted against the ROM's own power-pellet tables (8b35 for maze 1, 8e20 for maze 2) -- all
# eight addresses land on the four `o` tiles of those maps -- and corroborated by the Pac-Man
# code Ms. Pac-Man replaces at 24f9, which steps between columns with `ld de,#0020`:
#     offset(x, field_y) = 929 - 32*x + field_y
# i.e. group = offset // 32 = 29 - x and row = offset % 32 = field_y + 1. The page is 32 groups
# of 32 bytes: groups 2..29 are the 28 map columns (right to left, starting 65 bytes in), groups
# 0, 1, 30 and 31 are the 2-tile tunnel margin either side of the map (32 margin-included
# columns, which is exactly the ROM's wrap distance), and each group holds 32 rows -- the 31 map
# rows plus exactly *one* spare row immediately above the maze (field_y = -1). Nothing walks in
# the spare row, but both the maze draw chain and maze 1's slow chain write cells there.
#
# The axis directions are stated outright by the ROM's own memory map:
#     4d3a  pacman X tile position (0x1e..0x3d) (left-right = decrease)
#     4d39  pacman Y tile position (0x22..0x3e) (bottom-top = decrease)
# (the same note appears for every ghost pair at 4d00..4d07). So x = 0x3B - X maps the map plus
# its margin (x -2..29) onto exactly those 32 X bytes, and y = Y - 0x21 maps the walkable rows
# (1..29; row 0 and row 30 are wall in all four mazes) onto exactly those 29 Y bytes -- see
# tests/test_mazes.py::RomSlowPaint. `#202D` reads the pair with `ld hl,(pos)`, which puts the X
# byte in H, and multiplies *H* by 32: the 32-byte stride is the column axis. And 27be
# `ld de,#2040 ; lower right corner destination` against 2806 `ld de,#3b40 ; lower left corner
# destination` says which way it runs: X 0x20 is the *right* edge, X 0x3B the left one.
COLOUR_GRID_BASE = 0x4400          # 95d1 `ld hl,#4400 ; start of color memory`
COLOUR_GRID_ORIGIN = 929
COLOUR_GRID_COLUMN_BYTES = 32      # 0508 `ld de,#0020 ; offset for columns`
COLOUR_GRID_BYTES = 1024           # #4000..#43FF tiles, #4400..#47FF colours: 32 groups x 32
COLOUR_GRID_ROWS = 32              # 31 map rows + the spare row at field_y = -1
COLOUR_SLOW_BIT = 6                # `set 6,(hl)` painting it / `bit 6,a` checking it
# Pac-Man's own paint, for the cross-check in tests/test_mazes.py: 250c `ld a,#1b` then three
# cells at #4440+#0e/#0f/#10 and at #4720+#0e/#0f/#10, five columns each side (`add ix,de`).
PACMAN_SLOW_PAINT_BASES = (0x4440, 0x4720)
PACMAN_SLOW_PAINT_CELL_DELTAS = (0x0E, 0x0F, 0x10)
PACMAN_SLOW_PAINT_COLUMNS = 5

# Eyes (eaten ghosts) and ghosts entering the house move at a fixed 2 px/frame.
EYES_STEPS_PER_FRAME = 2
# Ghosts pacing in / leaving the house use the level-1 tunnel pattern.
HOUSE_PATTERN_LEVEL = 1

# Eating drag: Pac-Man pauses 1 frame per dot, 3 frames per energizer. This *derives*
# the Dossier's "Pac-Man Dots Speed" column (80% -> ~71% at level 1) — do not add a
# second slowdown on top of it.
EAT_PAUSE_DOT_FRAMES = 1
EAT_PAUSE_ENERGIZER_FRAMES = 3
ENERGIZER_BLINK_FRAMES = 16        # power pellets flash: on 16 frames, off 16 frames

# ---------------------------------------------------------------- ghosts
GHOST_NAMES = ('blinky', 'pinky', 'inky', 'sue')
GHOST_COLORS = {
    'blinky': (255, 0, 0),
    'pinky':  (255, 184, 255),
    'inky':   (0, 255, 255),
    'sue':    (255, 184, 81),
}
# The skirt alternates between the two measured shapes (render/pixelart.py, GHOST_SKIRTS).
# Both shapes were measured under all four facings, so the cycle is per-ghost and does not
# depend on which way a ghost is facing; the period is ours [F], the shapes are measured.
GHOST_SKIRT_FRAMES = 16
# ---------------------------------------------------------- ghost-house geometry
# The reference gives these as arcade *screen* pixels; our playfield y is (screen y -
# 3 tiles) because the arcade screen carries a 3-row HUD band above the playfield:
#   ANTEPORTAS_X    = 14*8      enter/leave point: the seam between the two door tiles
#   ANTEPORTAS_Y    = 14*8 + 4  -> 92   (centre of our row 11)
#   homeTopPixel    = 17*8      -> 112  upper pacing limit
#   homeBottomPixel = 18*8      -> 120  lower pacing limit
#   seat row        = 17*8 + 4  -> 116  (centre of our row 14)
#   seats           = 14*8, 12*8, 16*8 -> 112, 96, 128
DOOR_X = 14 * TILE_PX                       # 112
DOOR_Y = 11 * TILE_PX + MID                 # 92
HOUSE_PACE_TOP_Y = 14 * TILE_PX             # 112
HOUSE_PACE_BOTTOM_Y = 15 * TILE_PX          # 120
SEAT_ROW = 14
SEAT_Y = SEAT_ROW * TILE_PX + MID           # 116
# Tile the eaten eyes steer toward: the reference doorTile (13, 14) minus the HUD rows.
EYES_TARGET = (13, 11)
# Column each ghost occupies inside the house; 14 sits directly under the door seam.
HOUSE_SLOT_X = {'blinky': 14, 'pinky': 14, 'inky': 12, 'sue': 16}
HOUSE_SEAT_X = {name: x * TILE_PX for name, x in HOUSE_SLOT_X.items()}
GHOST_START_POS = {
    'blinky': (DOOR_X, DOOR_Y),             # outside, hovering over the door
    'pinky': (HOUSE_SEAT_X['pinky'], SEAT_Y),
    'inky': (HOUSE_SEAT_X['inky'], SEAT_Y),
    'sue': (HOUSE_SEAT_X['sue'], SEAT_Y),
}
GHOST_START_DIR = {'blinky': LEFT, 'pinky': DOWN, 'inky': UP, 'sue': UP}
# Blinky re-leaves the house immediately after being eaten; the others pace inside.
GHOST_ARRIVE_HOME_MODE = {'blinky': 'leaving', 'pinky': 'house', 'inky': 'house', 'sue': 'house'}
# Pac-Man starts one tile right of the board's exact centre tile, on row 23 in all four
# maps (the arcade centres him under the ghost house).
PACMAN_START_TILE = (14, 23)
PACMAN_START_POS = (PACMAN_START_TILE[0] * TILE_PX, PACMAN_START_TILE[1] * TILE_PX + MID)

SCATTER_TARGETS = {
    'blinky': (25, -3),
    'pinky':  (2, -3),
    'inky':   (27, 31),
    'sue':    (0, 31),
}
# Ms. Pac-Man only: blinky & pinky pick a *random* corner while scattering.
MSPAC_RANDOM_SCATTER = ('blinky', 'pinky')

PINKY_LOOKAHEAD = 4
INKY_INTERMEDIATE_LOOKAHEAD = 2
# The 8-bit overflow bug: when Pac-Man faces UP the lookahead shifts left as well as
# up. Implement it exactly — it is authentic behaviour, not a bug in our code.
OVERFLOW_EXTRA = 4           # Pinky facing up -> 4 up AND 4 left
INKY_OVERFLOW_EXTRA = 2      # Inky's intermediate tile -> 2 up and 2 left
SUE_SCATTER_DISTANCE_SQUARED = 64    # >8 tiles -> chase Pac-Man, else his corner

# ---------------------------------------------------------------- red zones
# The arcade forbids upward turns in the two corridors that flank the ghost house
# (the Dossier's "Areas To Exploit"). Reference coords x 11-16 && (y == 14 || y == 26)
# -> playfield rows 11 (the doormat row) and 23 (Pac-Man's start row).
# Enforced in scatter and chase only: frightened ghosts and returning eyes ignore it.
RED_ZONE_ROWS = (11, 23)
RED_ZONE_X = (11, 16)

# ---------------------------------------------------------------- ghost house
DOOR_TILES = ((13, 12), (14, 12))
HOUSE_INTERIOR = {(x, y) for x in range(11, 17) for y in range(13, 16)}   # 18 tiles

# Personal dot limits (dots Pac-Man must eat before the ghost is released).
# ROM 0843 is the table; ROM 083A copies the row picked by difficulty-row byte 2 into
# 4DB8 / 4DB9 / 4DBA, and ROMs 207E / 20A1 / 20C9 compare those against the live counters
# 4E0F / 4E10 / 4E11 with `cp (hl) / ret c`, i.e. a ghost is released when counter >= limit.
# Byte 2 runs 1, 2, 3, 3 ... 3, so index 0 is never reached on either difficulty DIP and index
# 1 is round 1. `levels.house_release_limit` does the lookup; it agrees with the *Dossier*
# (round 1 Inky 30 / Sue 60, round 2 Sue 50, nothing from round 3 on).
HOUSE_RELEASE_COUNTERS = ((20, 30, 70), (0, 30, 60), (0, 0, 50), (0, 0, 0))
# Only one personal counter runs at a time, in this priority order -- which is also the byte
# order inside every HOUSE_RELEASE_COUNTERS row.
HOUSE_COUNTER_PRIORITY = ('pinky', 'inky', 'sue')
# After Pac-Man dies a global counter takes over instead (same on every level),
# and it deactivates only when Sue is released at 32.
GLOBAL_RELEASE = {'pinky': 7, 'inky': 17, 'sue': 32}
# ROM 0873 -> 4D95, indexed by difficulty-row byte 5 (d 0-1 -> 240, d 2-3 -> 240,
# d 4+ -> 180): the frames a ghost may sit in the house without eating a dot before it
# is pushed out. Rounds 1-4 get 4 s, round 5 on gets 3 s.
HOUSE_EXIT_UNITS = (240, 240, 180)

# ---------------------------------------------------------------- scatter / chase
# Arcade frame table (60 fps). In Ms. Pac-Man only the commands at frame <= 27 s are
# issued, so the ghosts reverse twice and then chase forever.
ARCADE_PHASE_FRAMES = {
    1:  [(7 * FPS, 'chase'), (27 * FPS, 'scatter'), (34 * FPS, 'chase'),
         (54 * FPS, 'scatter'), (59 * FPS, 'chase'), (79 * FPS, 'scatter'),
         (84 * FPS, 'chase')],
    2:  [(7 * FPS, 'chase'), (27 * FPS, 'scatter'), (34 * FPS, 'chase'),
         (54 * FPS, 'scatter'), (59 * FPS, 'chase'),
         (1092 * FPS, 'scatter'), (1092 * FPS + 1, 'chase')],
    5:  [(5 * FPS, 'chase'), (25 * FPS, 'scatter'), (30 * FPS, 'chase'),
         (50 * FPS, 'scatter'), (55 * FPS, 'chase'),
         (1092 * FPS, 'scatter'), (1092 * FPS + 1, 'chase')],
}
MSPAC_SCATTER_CUTOFF_FRAMES = 27 * FPS     # commands after 27 s never fire

# ---------------------------------------------------------------- difficulty (ROM tables)
# Machine-verified from the Ms. Pac-Man ROM (annotated disassembly, `94BD`/
# `0A90`/
# `0712`). The board counter at 4E13 is 0-based (0 = round 1, and the fruit routine at
# 875F uses it directly as a 0-based fruit index). On every cleared board the counter
# increments and a pointer at 4E0A walks one byte further into a per-DIP sequence of
# *difficulty numbers*, stopping for good once the number it points at is 20 (ROM 0A98:
# `cp #14 / ret z`). The difficulty number indexes the 6-byte rows at 0796.
#   ROM 0068 (difficulty DIP = normal): 00 01 02 03 ... 14
#   ROM 007D (difficulty DIP = hard):   01 03 04 06 07 08 09 0A 0B 0C 0D 0E 0F 10 11 14
DIFFICULTY_SEQUENCES = {
    'normal': tuple(range(21)),
    'hard': (1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20),
}
DIFFICULTY_DIP = 'normal'          # the DIP our replica models (difficulty OFF)
DIFFICULTY_MAX = 20                # the number the pointer sticks on
# ROM 0796: 21 rows of 6 bytes, indexed by difficulty number d. Row byte 0 selects a
# 42-byte block of speed patterns at 330F, byte 2 the ghost-house counters at 0843,
# byte 3 the Cruise Elroy thresholds at 084F, byte 4 the fright time at 0861 and byte 5
# the house-exit units at 0873. Byte 1 is copied to 4DB0 and never read.
DIFFICULTY_ROWS = (
    (0x03, 0x01, 0x01, 0x00, 0x02, 0x00),   # d 0  round 1
    (0x04, 0x01, 0x02, 0x01, 0x03, 0x00),   # d 1
    (0x04, 0x01, 0x03, 0x02, 0x04, 0x01),   # d 2
    (0x04, 0x02, 0x03, 0x02, 0x05, 0x01),   # d 3
    (0x05, 0x00, 0x03, 0x02, 0x06, 0x02),   # d 4
    (0x05, 0x01, 0x03, 0x03, 0x03, 0x02),   # d 5
    (0x05, 0x02, 0x03, 0x03, 0x06, 0x02),   # d 6
    (0x05, 0x02, 0x03, 0x03, 0x06, 0x02),   # d 7
    (0x05, 0x00, 0x03, 0x04, 0x07, 0x02),   # d 8
    (0x05, 0x01, 0x03, 0x04, 0x03, 0x02),   # d 9
    (0x05, 0x02, 0x03, 0x04, 0x06, 0x02),   # d10
    (0x05, 0x02, 0x03, 0x05, 0x07, 0x02),   # d11
    (0x05, 0x00, 0x03, 0x05, 0x07, 0x02),   # d12
    (0x05, 0x02, 0x03, 0x05, 0x05, 0x02),   # d13
    (0x05, 0x01, 0x03, 0x06, 0x07, 0x02),   # d14
    (0x05, 0x02, 0x03, 0x06, 0x07, 0x02),   # d15
    (0x05, 0x02, 0x03, 0x06, 0x08, 0x02),   # d16
    (0x05, 0x02, 0x03, 0x06, 0x07, 0x02),   # d17
    (0x05, 0x02, 0x03, 0x07, 0x08, 0x02),   # d18
    (0x05, 0x02, 0x03, 0x07, 0x08, 0x02),   # d19
    (0x06, 0x02, 0x03, 0x07, 0x08, 0x02),   # d20  rounds 21 and every round after
)
# Row byte 0 -> our STEP_PATTERNS band (ROM 0733: `hl = 330F + 42 * byte0`).
SPEED_BANDS = {0x03: 1, 0x04: 2, 0x05: 5, 0x06: 21}

# ---------------------------------------------------------------- Cruise Elroy
# ROM 20D7: B := #F4 - pellets eaten, and each flag trips when the threshold loaded at
# 4DBB / 4DBC is >= B, i.e. when pellets eaten >= 244 - threshold. 244 is a constant inherited
# from Pac-Man's own maze total, *not* this maze's total, so on the smaller Ms. Pac-Man mazes a
# late stage is unreachable (maze 1 has 224 pellets, so Elroy 2 on round 1 would need 234).
# The nine pairs are byte-for-byte the *Dossier*'s Cruise Elroy table, which settles the old
# "rounds 12-14: 70 or the Dossier's 80?" conflict in favour of 80 (ROM 0859 = `50 28`).
ELROY_PELLETS_BASE = 0xF4          # 244
ELROY_THRESHOLDS = ((20, 10), (30, 15), (40, 20), (50, 25), (60, 30),
                    (80, 40), (100, 50), (120, 60), (140, 70))   # ROM 084F

# ---------------------------------------------------------------- frightened mode
# ROM 0861 -> 4DBD, copied to 4DCB when an energizer is eaten (ROM 1A70). The blue-time
# routine (1376) decrements 4DCB once, and the core game loop calls it *twice* per frame
# (08EB and 08EE), so frames = raw / 2. A raw value of 1 is under one frame: no
# frightened mode at all, which is the "no blue time" reported from round 17 onwards.
FRIGHT_RAW = (960, 840, 720, 600, 480, 360, 240, 120, 1)   # ROM 0861
FRIGHT_RAW_DECREMENTS_PER_FRAME = 2

# ROM 0AE3-0AE9: with an energizer active the ghosts start blinking once the blue counter at
# 4DCB falls under #0100 (256 raw units = 128 frames). The colour counter 4DC8 is cleared when the
# energizer is eaten (1A97); each frame it either reads 0 -- which reloads it with #0E (0AD9) and
# offers a toggle -- or simply decrements (0BD2), and the reload frame decrements as well, so the
# pen is offered a toggle 1, 15, 29 ... frames after the energizer: every 14 frames.
# levels.fright_flash_toggle_bounds / fright_flashes / fright_blinks_white are that rule, and it
# alone reproduces the flash counts *FAQ1298* prints for rounds 1-18 (5,5,5,5,5,5,5,5,3,5,5,3,3,
# 5,3,3,0,3), so there is no per-level flash table to maintain any more.
FRIGHT_FLASH_START_RAW = 0x0100
FRIGHT_FLASH_RELOAD = 0x0E
FRIGHT_FLASH_INTERVAL_FRAMES = 14   # "the ghosts change color every 14 game cycles"

# ---------------------------------------------------------------- levels & mazes
MAZE_COUNT = 4
MAZE_FILES = {1: 'maze1.txt', 2: 'maze2.txt', 3: 'maze3.txt', 4: 'maze4.txt'}
# ROM 8747: `ld a,(4E0E) / cp #40` summons the first fruit, `cp #B0` the second.
DOT_LIMITS_FOR_FRUIT = (64, 176)     # dots eaten that summon the two fruits
# ---------------------------------------------------------------- board selection (ROM 94BD / 9590)
# The board byte at 4E13 is incremented by `inc (hl)` at ROM 0A90, so it is 0-based and it
# wraps back to 0 at round 257.
BOARD_COUNTER_MASK = 0xFF
# ROM 94DF: which of the four maps each board plays. Boards 0-12 index it directly; a board
# of 13 or more is folded by the loop at 94D4 (`sub #0d` then `sub #08` while the result is
# not negative, then `add #0d`), which maps it onto 5..12 -- so from board 13 the maps cycle
# 3,3,3,3,4,4,4,4 with period 8 boards. `levels.maze_selection` is that routine.
MAZE_ORDER_TABLE = (0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3)
MAZE_ORDER_GATE = 0x0D        # `cp #0d / jp p,#94d4`
MAZE_ORDER_PERIOD = 0x08      # the `sub #08` loop
MAZE_ORDER_LAST_FOLDED_BOARD = 0x8C   # 140: the last board whose fold is taken (see spec)
# ROM 95AE: the maze-colour code per board, boards 0-20 = rounds 1-21. The codes are Namco
# colour-grid pens and their pens are exactly the measured palettes: 0x1D = maze 1's salmon,
# 0x16 = maze 2's light blue, 0x14 = maze 3's brown, 0x07 = maze 4's dark blue, 0x18 = the
# lilac re-colour the captures show when maze 3 returns. A board of 21 or more is folded by
# the loop at 95A3 (`sub #15`, `sub #10` while not negative, `add #15`), which maps it onto
# 5..20 -- so from board 13 the pens cycle lilac, salmon, brown, dark blue with period 16
# boards, which is a multiple of the maps' 8-board period: maze 3 is only ever brown or
# lilac, maze 4 only ever dark blue or salmon. `levels.maze_selection` is that routine.
MAZE_COLOUR_CODES = (0x1D, 0x1D, 0x16, 0x16, 0x16, 0x14, 0x14, 0x14, 0x14,
                     0x07, 0x07, 0x07, 0x07, 0x18, 0x18, 0x18, 0x18,
                     0x1D, 0x1D, 0x1D, 0x1D)
MAZE_COLOUR_GATE = 0x15       # `cp #15 / jp p,#95a3`
MAZE_COLOUR_PERIOD = 0x10     # the `sub #10` loop
MAZE_COLOUR_LAST_FOLDED_BOARD = 0x94  # 148: the last board whose fold is taken (see spec)
# The pens each code paints the grid with, measured off the captures. They are the palettes in
# mazes/*.json: 0x1D = maze1.json `colors`, 0x16 = maze2.json, 0x14 = maze3.json, 0x07 =
# maze4.json, and 0x18 = the lilac palette `mazes/maze3.json` lists second. The *palette page*
# names the same five codes and their pens independently of the captures. tests/test_mazes.py
# asserts that for every round 1-141 the code the ROM would write is a code that map actually
# offers, and that each sidecar palette matches the pens below.
MAZE_COLOUR_PENS = {
    0x1D: ('#FFB8AE', '#FF0000', '#dedeff'),
    0x16: ('#47b8ff', '#dedeff', '#ffff00'),
    0x14: ('#de9751', '#dedeff', '#ff0000'),
    0x07: ('#2121ff', '#ffb851', '#dedeff'),
    0x18: ('#ffb8ff', '#FFFF00', '#00ffff'),
}
GHOST_EATEN_FREEZE_FRAMES = 60       # board frozen while the ghost score pops up
DEATH_FREEZE_FRAMES = 120            # stand-in for the death animation
LEVEL_CLEAR_FREEZE_FRAMES = 120      # board held after the last pellet
CUTSCENE_FRAMES = 8 * FPS            # intermission length (8 s)
# Which intermission the board *after* this one plays: 1 = ACT I "THE MEET", 2 = ACT II
# "THE CHASE", 3 = ACT III "JUNIOR". Keyed by the board byte at 4E13, because that is what the
# ROM reads: 0A3B clamps it to 20 and dispatches through the 21-entry jump table at 0A45, whose
# cut-scene entries sit at boards 1, 4, 8, 12 and 16 (levels 2, 5, 9, 13, 17); every other entry
# is "increment level state and stop sound". Machine-verified from the ROM, and it agrees with the
# official Namco/Midway game description (arcade-history.com, arcadeitalia.net, gamesdatabase.org,
# ExoticA) and StrategyWiki. Entry 20 exists, so boards 21..255 are safe -- but the dispatch reads
# the board byte, so the cut scenes come back when it wraps (board 1 again at round 258).
INTERMISSIONS = {1: 1, 4: 2, 8: 3, 12: 3, 16: 3}

# ---------------------------------------------------------------- scoring
SCORE_DOT = 10
SCORE_ENERGIZER = 50
GHOST_CHAIN = [200, 400, 800, 1600]
EXTRA_LIFE_SCORE = 10000             # Ms. Pac-Man default: one extra life at 10,000
STARTING_LIVES = 3
DEFAULT_HIGH_SCORE = 10000
MAX_LIVES_DISPLAYED = 5
# The arcade's `1UP` label flashes on and off during play; the on/off period is ours [F].
HUD_1UP_BLINK_FRAMES = 32
STARTING_CREDITS = 1             # no coin slot is modelled; the band always shows 1 [F]

# ----------------------------------------------------------------- HUD layout (measured)
# Arcade text lives in 8 px character slots; every value below is a slot index (x = slot * 8)
# decoded tile by tile off the arcade screenshots, and every *_INK_Y is the top row of the
# 7-row glyph box in *screen* pixels (row 0 is the top of the 3-row HUD band).
HUD_LABEL_INK_Y = 0
HUD_SCORE_INK_Y = 9
HUD_1UP_SLOT = 3              # 1UP   tiles 3-5   (x24-47)
HUD_HIGH_LABEL_SLOT = 9       # HIGH  tiles 9-12 → `HIGH SCORE` spans tiles 9-18 (x72-151),
HUD_SCORE_LABEL_SLOT = 14     # SCORE tiles 14-18  exactly centred on the board (x112)
HUD_2UP_SLOT = 22             # 2UP   tiles 22-24 (x176-199): only ever drawn in 2P games
HUD_SCORE_LAST_SLOT = 6       # the player's score right-aligns on tile 6 (right edge x56)
HUD_HIGH_LAST_SLOT = 16       # the high score right-aligns on tile 16 (right edge x136)
HUD_CREDIT_LABEL_SLOT = 2     # CREDIT tiles 2-7  (x16-63), ink y280
HUD_CREDIT_DIGIT_SLOT = 10    # the credit count sits on tile 10 (x80)
HUD_CREDIT_INK_Y = 280
HUD_BOTTOM_Y = SCREEN_H - HUD_BOTTOM_ROWS * TILE_PX   # 272: top of the 2-row bottom band
# Bottom band geometry: 16 px cells. Lives start at tile 2; the fruit history covers tiles
# 12-18 (x96..207): the first level sits on the last cell (x192) and the row grows leftwards,
# so the newest level is the leftmost icon and only the seven most recent levels fit.
LIFE_CELL_X0 = 16
LIFE_CELL_PX = 16
FRUIT_CELL_X0 = 96
FRUIT_CELL_PX = 16
FRUIT_HISTORY_CELLS = 7
FRUIT_HISTORY_LAST_CELL = 6
# Mid-screen messages, ink top measured at y160 (tiles 9-18 / 11-16).
MSG_INK_Y = 160
READY_SLOT = 11               # READY!     tiles 11-16 (x88-135)
GAME_OVER_SLOT = 9            # GAME  OVER tiles 9-18  (x72-151), spelled with two spaces

# ---------------------------------------------------------------- fruit
FRUITS = [('cherry', 100), ('strawberry', 200), ('orange', 500), ('pretzel', 700),
          ('apple', 1000), ('pear', 2000), ('banana', 5000)]
# ROM 875F uses the board byte straight as the fruit index while it is below 7 -- cherry,
# strawberry, orange, pretzel, apple, pear, banana on boards 0-6 -- and from board 7 on it draws
# with `ld a,r / and #1f` and then `sub #07` until it borrows: the index is
# `((DRAM refresh counter) & 31) % 7`. Indices 0-3 therefore land 5/32 of the time and 4-6 land
# 4/32 of the time (Mark Spaeth's fruit-probability note in the disassembly). Because the rule
# reads the board byte, it restarts when the byte wraps: round 258 is cherry again.
FRUIT_FIXED_MAX_BOARD = 6            # boards 0-6 use the board byte as the fruit index
FRUIT_RANDOM_MASK = 0x1F
FRUIT_COUNT = 7
FRUIT_FRAMES_PER_STEP = 16           # one route character = 8 px spread over 16 frames

# The arcade fruit wobbles as it travels: each 8-pixel route step is animated with a
# 16-frame overshoot-and-settle pattern (net movement exactly 8 px).
FRUIT_BOUNCE_FRAMES = {
    '^': ((0, -1), (0, -1), (0, -1), (0, -1), (0, -1), (0, -1), (0, -1), (0, -1),
          (0, -1), (0, 0), (0, -1), (0, 0), (0, 0), (0, 1), (0, 0), (0, 1)),
    '>': ((0, 0), (1, -1), (0, 0), (1, 0), (0, 0), (1, -1), (0, 0), (1, 0),
          (0, 0), (1, 0), (0, 0), (1, 0), (0, 0), (1, 1), (1, 1), (0, 0)),
    '<': ((0, 0), (0, 0), (-1, -1), (0, 0), (-1, 0), (0, 0), (-1, -1), (0, 0),
          (-1, 0), (0, 0), (-1, 0), (0, 0), (-1, 0), (0, 0), (-1, 1), (-1, 1)),
    'v': ((0, 0), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1),
          (0, 1), (0, 1), (0, 1), (0, 1), (0, -1), (0, -1), (0, 0), (0, -1)),
}

# ---------------------------------------------------------------- intermissions
# Titles exactly as the arcade spells them: the mspac.asm text table contains the strings
# "ACT III" (index 0x36), "THEY MEET" (0x32), "THE CHASE" (0x17) and "JUNIOR" (0x15), and
# the official Namco/Midway description numbers the acts I / II / III. Each act is preceded
# by a clapperboard "sign" that carries the number on its side and the title on the right.
CUTSCENE_TITLES = {1: ('ACT I', 'THEY MEET'),
                   2: ('ACT II', 'THE CHASE'),
                   3: ('ACT III', 'JUNIOR')}
CUTSCENE_SIGN_FRAMES = 72        # 1.2 s of clapperboard before every act starts [F]
# The intermissions use the same sprites as play, at the same size: both measured demo frames
# show the ordinary 12x13 / 13x14 / 14x14 art (see docs/MS-PAC-SPEC.md, "Cutscene art").
CUTSCENE_SPRITE_SCALE = 1.0

# Act I "THEY MEET" is measured, not guessed. An arcade capture of the attract replay of this
# demo (2x native, decoded to 224x288) puts every actor on screen at once, in TWO rows, and
# each of the four fits a bitmap in render/pixelart.py pixel for pixel, pen for pen:
#
#   Inky   ink x74..87  y93..106  RIGHT-facing, skirt 0    centre (81, 100)
#   PacMAN ink x115..126 y93..105 RIGHT-facing              centre (121,  99)
#   Ms.    ink x95..107 y173..186 LEFT-facing               centre (101, 180)
#   Pinky  ink x140..153 y173..186 LEFT-facing, skirt 1    centre (147, 180)
#
# so Inky chases Pac-Man along the upper row and Pinky chases Ms. Pac-Man along the lower one
# -- which is exactly the official description ("PacMan runs across the top of the screen being
# chased by Inky, and Ms. PacMan is being chased by Pinky on the bottom of the screen"). The two
# rows are symmetric about the board's middle row (140 - 100 == 180 - 140 == 40), the chasers
# trail by 40 and 46 px, and Pac-Man's row is 1 px higher than Inky's only because his sprite
# is 13 rows tall against her 14: the two ink boxes share their top row, 93.
# That frame is CUTSCENE1_MEASURE_FRAME below; every position on this list is chosen so the
# choreography passes through those four centres exactly, at integer pixels, 1 px per frame.
CUTSCENE1_MEASURE_FRAME = 270    # attract frame 870 == 600 + 270
CUTSCENE1_TOP_ROW = 100          # Inky's row (ink top 93)
CUTSCENE1_PAC_ROW = 99           # Pac-Man's, 1 px up so the two ink tops share row 93
CUTSCENE1_BOTTOM_ROW = 180       # Ms. Pac-Man and Pinky share this row exactly
CUTSCENE1_DODGE_ROW = 79         # the shared row they duck up into: 20 px above Pac-Man's and
                                   # 21 above Inky's, i.e. clear of the column the ghosts run down
CUTSCENE1_MEASURE_CENTRES = {'inky': (81, 100), 'pac': (121, 99),
                             'ms': (101, 180), 'pinky': (147, 180)}
CUTSCENE1_GHOST_SKIRTS = {'inky': 0, 'pinky': 1}   # measured at that frame

CUTSCENE1_STAGES = {'run': (72, 288), 'dodge': (288, 389), 'crash': (341, 357),
                    'face': (389, 429), 'heart': (429, CUTSCENE_FRAMES)}
# Actor keyframes: (start, end, x0, y0, x1, y1, direction). x/y are pixel centres on the
# 224x288 cutscene screen; positions are lerped between the pair of keyframes. Every window
# moves at a whole number of pixels per frame, and the 'run' window covers the measured frame.
CUTSCENE1_ACTORS = {
    # Pac-Man runs in from the left along the upper row, Inky 40 px behind him.
    'pac':   ((72, 288, -77, 99, 139, 99, RIGHT),
              (288, 308, 139, 99, 139, CUTSCENE1_DODGE_ROW, UP),   # ...and the pair duck up
              (308, 389, 139, CUTSCENE1_DODGE_ROW, 139, CUTSCENE1_DODGE_ROW, UP),
              (389, 429, 139, CUTSCENE1_DODGE_ROW, 119, CUTSCENE1_DODGE_ROW, LEFT),
              (429, CUTSCENE_FRAMES, 119, CUTSCENE1_DODGE_ROW, 119, CUTSCENE1_DODGE_ROW, LEFT)),
    'ms':    ((72, 288, 299, 180, 83, 180, LEFT),
              (288, 389, 83, 180, 83, CUTSCENE1_DODGE_ROW, UP),  # 101 px, 1 px/frame, to Pac's row
              (389, 429, 83, CUTSCENE1_DODGE_ROW, 103, CUTSCENE1_DODGE_ROW, RIGHT),
              (429, CUTSCENE_FRAMES, 103, CUTSCENE1_DODGE_ROW, 103, CUTSCENE1_DODGE_ROW, RIGHT)),
    'inky':  ((72, 288, -117, 100, 99, 100, RIGHT),
              (288, 301, 99, 100, 112, 100, RIGHT),    # she keeps running to the centre...
              (301, 341, 112, 100, 112, 140, DOWN)),   # ...and turns down into Pinky
    'pinky': ((72, 288, 345, 180, 129, 180, LEFT),
              (288, 301, 129, 180, 112, 180, LEFT),
              (301, 341, 112, 180, 112, 140, UP)),
}
CUTSCENE1_CROSS_X = 111          # where the pair pass each other (frame 260, one px left of centre)
CUTSCENE1_CRASH_X = 112          # Inky and Pinky meet over the board's centre column
CUTSCENE1_CRASH_Y = 140          # ...and at the board's exact middle row
CUTSCENE1_HEART = (112, 55)      # the heart appears above their heads

# Act II "THE CHASE": the pair chase each other across the board. One leads, the other
# trails, and both change every crossing: five crossings, a pause after the third, then
# the last two at "immense speed" (48 frames per crossing instead of 96). The windows
# tile 72..480 exactly, so the act never idles.
CUTSCENE2_STAGES = (             # (start, frames, direction, leader, crossings)
    (72, 96, RIGHT, 'pac', 1),
    (168, 96, LEFT, 'ms', 1),
    (264, 96, RIGHT, 'pac', 1),
    (360, 24, None, None, 0),          # the pause after three crossings
    (384, 48, LEFT, 'ms', 1),          # immense speed
    (432, 48, RIGHT, 'pac', 1),
)
CUTSCENE2_ROW = 160              # [F] the only act with no capture to measure against
CUTSCENE2_GAP = 30               # [F] how far behind the leader the chaser trails
CUTSCENE2_PAUSE_X = (96, 128)    # where they stand still after three crossings

# Act III "JUNIOR" is measured too. A second arcade capture of the attract replay of this demo
# catches the act mid-flight: the stork ink box x108..137 y104..113 (a 30x10 bitmap whose beak
# points LEFT, wing swept back -- it flies right to left), the bundle ink box x133..139 y141..148
# (7x8, already released and falling), and the couple at the bottom left, PacMAN centre (31, 207)
# and Ms. Pac-Man centre (48, 208), both facing RIGHT -- looking at the bundle, which is falling
# 90 px in front of them. Because the bundle is 13 px to the RIGHT of a bird that flies left, it
# has already been let go, and it falls straight down the column it was released in.
CUTSCENE3_MEASURE_FRAME = 299    # attract frame 1859 == 1560 + 299
CUTSCENE3_MEASURE_STORK = (123, 109)     # centre of the measured 30x10 ink box
CUTSCENE3_MEASURE_BUNDLE = (136, 145)    # centre of the measured 7x8 ink box
CUTSCENE3_MEASURE_COUPLE = ((31, 207, RIGHT), (48, 208, RIGHT))   # PacMAN, then Ms. Pac-Man

# The couple waits at the left; the stork crosses the board from right to left one pixel a
# frame; it lets go exactly over CUTSCENE3_DROP_X and the bundle drops straight down at one
# pixel a frame until it lands in front of the couple, then opens and Junior is revealed.
CUTSCENE3_STAGES = {'wait': (72, 168), 'stork': (168, 452), 'drop': (286, 364),
                    'open': (364, 404), 'junior': (404, CUTSCENE_FRAMES)}
CUTSCENE3_STORK_ROW = 109               # measured flight line (ink rows 104..113)
CUTSCENE3_STORK_X = (254, -30)          # off-board entry (right) and exit (left): the flight is
                                        # as many frames as it is pixels, 1 px/frame exactly
CUTSCENE3_DROP_X = 136                  # the measured fall column
CUTSCENE3_BUNDLE_RELEASE_Y = 132        # where the bird lets go (13 px below its centre)
CUTSCENE3_BUNDLE_REST_Y = 210           # where it lands: its ink bottom row 213, the couple's
CUTSCENE3_JUNIOR_Y = 202                # [F] the baby rises out of the opened blanket

# ---------------------------------------------------------------- attract mode
# Attract mode is front-end only: core/game.py is never ticked and never sees any of this.
# What the captures prove is the *content* of each page (docs/MS-PAC-SPEC.md, "Attract mode");
# the page ORDER, the page lengths and the speed of the title box are ours [F].
ATTRACT_PAGES = (('title', 5 * FPS), ('instructions', 5 * FPS),
                 ('act1', CUTSCENE_FRAMES), ('act2', CUTSCENE_FRAMES),
                 ('act3', CUTSCENE_FRAMES))
ATTRACT_PAGE_FRAMES = sum(frames for _name, frames in ATTRACT_PAGES)
# The white dash creeps one 4 px dash every 8 frames [F]: the only measured constraint is that
# two captured title frames differ by 4 dashes, i.e. that the march at all.
ATTRACT_BOX_DASH_FRAMES = 8
ATTRACT_BOX_WHITE_DASHES = 16    # measured: 5 white dashes on the box's 82-dash ring
# Which round each attract demo replays, so that its fruit row reproduces the capture: the Act
# I demo carries the 2 fruit icons measured on that frame, the Act III demo the 7 measured on
# its frame (the canonical rounds 1-7 row), and Act II the 5 of the round it follows.
ATTRACT_DEMO_LEVELS = {'act1': 2, 'act2': 5, 'act3': 7}

# ---------------------------------------------------------------- audio
# Sound is no longer a list of canned effects: core/wsg.py runs the arcade's own NAMCO chip
# and Ms. Pac-Man's own sound routines, and core/audio.py only plays what that engine
# renders.  The arcade keys the siren to the *pill counter*, not to a replay interval, so the
# siren thresholds live with the ROM tables in core/soundrom.py.
