# Ms. Pac‑Man (arcade, 1982) — Verified Specification

**This file is the source of truth. Never take a constant from memory; if a value is not
here, add it here first, with its source.** `core/constants.py` opens by pointing here, and
every table below is either encoded in `core/constants.py` or derived from it.

Sessions start cold by design, so this document exists to survive context clears and panic
reboots. It is deliberately shaped like `docs/ARCADE-SPEC.md` (the Pac‑MAN sibling project):
provenance markers on every value, machine-checked invariants, and a list of the places
where we knowingly differ from the arcade.

## Provenance and confidence

Every value below carries a marker. Respect it.

| Marker | Meaning |
|---|---|
| **[V]** | **Verified.** Cross-checked against two independent sources, or machine-checked here. Encoded in tests. |
| **[R]** | **Reference-sourced.** Read straight out of a machine-readable ROM source — the Ms. Pac‑MAN disassemblies in `docs/ref/`, quoted with their ROM addresses, or the Pac‑MAN port `ref:`. Trustworthy; not independently cross-checked. |
| **[T]** | **Transcription.** Community value I could not verify from a machine-readable source. Confirm before asserting it in new tests. |
| **[F]** | **Feel.** Our own design decision, pinned here so it stays stable. Not arcade-pinned; do not claim it as authentic. |
| **[C]** | **Captured.** Measured off an arcade frame in `docs/captures/` at the arcade's own pixel grid and reproduced with zero disagreeing pixels. Stronger than **[V]**: the picture itself is the authority, and the measurement is re-runnable with `tools/probes/`. |

### Sources used

- **The Pac‑Man Dossier**, Jamey Pittman — <https://pacman.holenet.info/> — cited as *Dossier*.
  (Speed Table A.1, house release counters, red zones, targeting, cornering, Cruise Elroy.)
- `floooh/pacman.c`, an accurate Pac‑MAN port — <https://github.com/floooh/pacman.c>.
  Local copy at `/private/tmp/pacman-ref/pacman_reference.c` (4303 lines), cited as `ref:NNNN`.
  It is a lookup convenience, not a dependency.
- **Ms. Pac‑MAN disassemblies — `docs/ref/`** (three local copies; the machine-readable authority
  for every **[R]** value below). Cited by *file:line*, with the ROM address quoted alongside —
  that is how the tables are named inside the files:
  - `docs/ref/mspac_gamedocs.asm` (13,659 lines) — Scott Lawrence's annotated disassembly of the
    Midway/GCC board this replica models. Cited as **gamedocs:NNNN**. Unless another file is named,
    every ROM quote below is copied verbatim from it.
  - `docs/ref/mspac_umlautllama.asm` (13,310 lines) — an earlier revision of the same annotated
    file (`$Id: mspac.asm,v 1.47 2008-06-21`), used to show a claim is not an artefact of one
    revision. Cited as **umlautllama:NNNN**.
  - `docs/ref/mspac.asm` (11,632 lines) — the same ROM with less prose; the second source when a
    value needs two. Cited as **mspac:NNNN**.
- **MAME's Namco sound device** — `src/devices/sound/namco.cpp` and the drivers that clock the chip
  (`src/mame/namco/rallyx.cpp`, `galaga.cpp`, `xevious.cpp`) —
  <https://github.com/mamedev/mame/blob/master/src/devices/sound/namco.cpp>. Every chip figure in
  *Sound* is confirmed here: `NAMCO_WSG(config, m_namco_sound, MASTER_CLOCK/6/32); // 96 KHz` under
  `MASTER_CLOCK = 18.432_MHz_XTAL`, the 20‑bit frequency word read back from three registers, and
  the oversampling we simplify away (`INTERNAL_RATE = 192000`, `m_f_fracbits = clock_multiple + 15`).
  Cited as *MAME*.
- **Alessandro Scotti, "Namco 3‑channel Waveform Sound Generator"** —
  <https://www.walkofmind.com/programming/pie/wsg3.htm> — the chip's `00h`‑`1Fh` register map, the
  20‑bit frequencies stored least‑significant nibble first with voices 2 and 3 missing their lowest
  nibble, "a voice is actually muted if its volume or frequency is zero", and the 96 kHz clock in
  plain prose. Cited as *Scotti*.
- **vgmrips — Namco WSG** — <https://vgmrips.net/wiki/Namco_WSG> — the chip family (Pac‑MAN through
  System 1) and the waveform ROM layout: 8 waveforms of 32 four‑bit steps, 128 bytes.
- **The Pac‑MAN Palette Page** — <https://umjammercammy.neocities.org/pacpal> — the 4A colour-lookup
  PROM read out palette by palette: what each of Ms. Pac‑MAN's five maze codes paints, and which
  sprites share it. Cited as *palette page*.
- **"Ms. Pac‑Man's scatter mode"**, Get Insert Coin — <https://www.getinsertcoin.com/articles/ms-pacman-scatter>.
  The ROM patch (`$0E36: xor a; inc a`) behind our scatter/chase model. Cited as *insertcoin*.
- **Ms. Pac‑MAN Guide and Walkthrough**, GameFAQs FAQ 1298 —
  <https://gamefaqs.gamespot.com/arcade/583976-ms-pac-man/faqs/1298>. Cited as *FAQ1298*.
- **Official Namco/Midway game description**, as carried by
  [arcade-history.com](https://www.arcade-history.com/game/1698/ms.-pac-man-model-595),
  [arcadeitalia.net](http://adb.arcadeitalia.net/dettaglio_mame.php?game_name=mspacman),
  [gamesdatabase.org](https://www.gamesdatabase.org/game/arcade/ms-pac-man) and
  [ExoticA](https://www.exotica.org.uk/wiki/Lost_In_Translation/Ms._Pac-Man).
  Identical text in all four; cited as *arcade description*.
- **StrategyWiki — Ms. Pac‑Man/Walkthrough** —
  <https://strategywiki.org/wiki/Ms._Pac-Man/Walkthrough>. Cited as *StrategyWiki*.
- **Wikipedia — Ms. Pac‑Man** — <https://en.wikipedia.org/wiki/Ms._Pac-Man>. Cited as *Wiki*.
- **Pac‑Man Wiki — Ms. Pac‑Man (game)** — <https://pacman.fandom.com/wiki/Ms._Pac-Man_(game)>.
  Fruit set/values/paths, "Sue". Cited as *Fandom*.
- **masonicGIT/pacman**, read through
  [calvinjc/pacman_AI on DeepWiki](https://deepwiki.com/calvinjc/pacman_AI/4.3-elroy-mode-and-energizer)
  — house arrive-home behaviour, `waitForClyde`, Elroy threshold table. Cited as *masonicGIT*.
- **ROM configuration table notes** — <https://pacmanc.blogspot.com/2024/05/movement-patterns.html>
  (21 level entries × 6 bytes; the "pills remaining difficulty" index runs 0…7). Cited as *ROM table notes*.
- **Namco Ms. PAC‑MAN user guide** — <http://www.namcogames.com/_guides/User_Guide-Ms._PAC-MAN_by_Namco.pdf>.
- **Arcade captures — `docs/captures/a1.png` … `a48.png`** (48 frames of the real game, 884 KB).
  Three pixel grids, sixteen frames each: **448×576** (2× native, palette-encoded; nearest-resized
  to 224×288 before comparison), **241×310** (an analogue video frame, 1.0759 capture px per board
  px, colours smeared) and **121×155** (a lossy thumbnail, 0.5402 px per board px). Only the frames
  *named* in the sections below are measurement sources; the rest are ordinary play and attract
  frames from the same grab, kept so a measurement can be re-taken from a second frame.
- **Measurement tools — `tools/probes/`** (see *How a capture is measured*): `csdiff.py`,
  `verify_attract.py`, `crossres.py`, `thumbnail_match.py`, `rows2.py`, `titlepens.py`,
  `phasesweep.py`, `whitedashes.py`, `boxscan2.py`, `inkdiff.py`, `playframe.py`,
  `walls_extract.py`, `textcheck.py`. One of them reads the listing instead of a capture:
  `paintdecode.py`, which parses `mspac_gamedocs.asm` into a memory image and re-derives the tile
  and colour grid, the ghost slow-paint chains, the pellet/power-pellet tables and the maze draw
  chains. Run them from the repo root with `/Users/TheIdeal/anaconda3/bin/python3` (it has PIL
  and pygame).

---

### How a capture is measured

Five rules keep a measurement honest. Every **[C]** value below was produced this way, and the
scripts that produce it are in `tools/probes/`.

1. **Never upsample our render.** If the capture is **at or above** native, map the *capture* into
   board space (`x × 224 / width`, `y × 288 / height`) and compare against the native render; the
   maximum deviation is then 1 px. If the capture is **below** native, compare in the *capture's own
   grid* and downsample the render by the same ratio — scaling a 224 px sprite up to 241 px tears it
   into slivers and invents clusters.
2. **Ink is `max(R, G, B) >= 40`**, never `convert('L')`. The arcade's blue pen is (33,33,255),
   whose luma is ≈29 and disappears under a brightness gate. Captures `a17`…`a32` are palette mode
   `P`: always `.convert('RGB')` first.
3. **Compare pens, not only ink.** A match means *zero missing pixels, zero extra pixels, zero wrong
   pens*. An ink-only comparison is blind to anything ink in both pens: the title box's dashes are
   ARC_WHITE or RED, so only a pen-level test (`titlepens.py`) can see the conveyor at all.
4. **Clusters and row runs carry the non-native grids.** Group ink into 8-connected clusters, drop
   speckle under 8 px, match boxes with a 1 px tolerance (a resampled sprite always picks up a ring
   of bleed pixels). For text, compare *runs* instead: the board rows carrying ink and each run's x
   extent (`rows2.py`), checked in both directions — every capture run must be covered by ours, and
   no render run may be one the capture does not show. Where a capture genuinely merges two clusters
   (the pretzel icon at both non-native scales) the test data says so out loud.
5. **The analogue frames corroborate geometry, not pens.** In a 241×310 frame the red level smears
   from 44 to 255, so a 2×2 dash cannot be resolved; the channel that actually distinguishes the two
   dash pens is blue (white b≈255, red b≈0).

---

## Coordinate system  **[V]**

**28 columns × 31 rows. Origin (0,0) is the top-left tile. x increases right, y increases down.**
One tile is 8×8 pixels (`TILE_PX = 8`), the playfield is 224×248 px.

The arcade *screen* is 28×36 rows (`SCREEN_ROWS = 36`, 224×288 px): 3 HUD rows above the
playfield (`HUD_TOP_ROWS = 3`) and 2 rows below it (`HUD_BOTTOM_ROWS = 2`).

> **Every reference value in this document has been converted with
> `y_playfield = y_screen − 3`.** If you consult `ref:` line numbers or the Dossier directly,
> apply the same shift. `C.RED_ZONE_ROWS = (11, 23)` are `ref:1297`'s rows 14 and 26; the
> ghost-house pixels below are `ref`'s screen pixels minus 24.

Time is the arcade frame: **60 fps** (`FPS = 60`, `DT = 1/60`). One `Game.tick()` == one frame.

**Positions are stored in integer pixels as the actor's centre.** A tile centre sits at
`8*t + 4` (`MID = 4`). This matters: every speed is an integer number of 1‑pixel steps per
frame (see *Speeds*), so no position ever needs rounding and every turn happens exactly at a
tile centre. A "half-tile" position such as `x = 14` in `ref` (the seam between tiles 13 and
14) is stored as the pixel `112`, i.e. the *centre of tile 14*.

Directions are `UP=0, LEFT=1, DOWN=2, RIGHT=3`; `TURN_ORDER = (UP, LEFT, DOWN, RIGHT)` is both
the tie-break order for ghost turns and the order the ROM tests exits in.

> **Two coordinate systems inside the code as well.** Every `Maze` query (`tile_at`,
> `is_walkable`, `is_slow_cell`, `tunnel_rows`) takes **tiles**; `Actor.x` / `Actor.y` are
> **pixels**, and `Actor.commit` is the only place the two meet (`Maze.teleport` takes the
> pixel pair and derives the row itself). Crossing that boundary the wrong way raises nothing:
> it just answers a question about a different maze. That is how the tunnel wrap once sat
> broken while every geometry test stayed green, and why
> `tests/test_mazes.py::TunnelWalkthrough` walks real actors instead of calling `teleport`.

> This is **our** coordinate system, and everything in this document uses it. The arcade's own
> storage is different: the ROM keeps a 32 × 32 byte page per layer, addressed by *column* and
> stored **right to left**. `core/maze.py::grid_offset` / `grid_cell` translate between the two;
> the formula and its proof are in *Tunnels*, "The slowdown is painted cell by cell".

---

## The four mazes  **[V]**

Canonical maps: **`mazes/maze1.txt` … `mazes/maze4.txt`** (28×31 grids) with a sidecar
`mazes/mazeN.json` holding the derived metadata: pellet counts, tunnel rows and entrances,
wall/pellet colours, fruit routes, and the map-specific ghost-turn constraint. **Load them,
never retype them.**

Legend: `#` wall · `.` dot · `o` energizer · ` ` walkable void · `-` ghost-house door ·
`H` house interior.

| Maze | Used on rounds | Dots | Energizers | Pellets | Walkable tiles | Tunnel rows |
|---|---|---|---|---|---|---|
| 1 (`maze1.txt`) | 1–2 | **220** | 4 | 224 | 308 | 8, 17 |
| 2 (`maze2.txt`) | 3–5 | **240** | 4 | 244 | 316 | 1, 23 |
| 3 (`maze3.txt`) | 6–9, 14–17, 22–25 | **238** | 4 | 242 | 328 | 9 |
| 4 (`maze4.txt`) | 10–13, 18–21, 26–29 | **234** | 4 | 238 | 314 | 13, 16 |

Dot counts 240 / 238 / 234 for mazes 2/3/4 are stated in the *arcade description*; maze 1's
220 is confirmed here by machine count. **[V]**

Machine-checked invariants — `Maze.validate_invariants()` runs them at load time and
`tests/test_mazes.py::MazeInvariants` asserts each one:

- Exactly **31 rows × 28 columns**; every row is asserted to be exactly 28 characters.
- Dot and energizer counts match the sidecar table above; **4 energizers** in every maze.
- Walkable tile count matches the table above (void ` ` counts as walkable).
- **The ghost house is identical in all four mazes** (see below).
- **Every pellet is reachable** from `PACMAN_START_TILE (14, 23)` by 4-way movement with
  tunnel wrap (BFS in `Maze._assert_all_pellets_reachable`).
- Tunnel geometry matches the sidecar (see *Tunnels*).
- `tests/test_mazes.py::MazeInvariants.test_pacman_start_is_walkable_and_empty` — the start
  tile is corridor and carries no pellet.

**The maps read back out of the ROM [V].** `tools/probes/paintdecode.py` turns the listing into a
memory image and recovers these maps from the ROM's own data without looking at our files:

- The per-maze pellet counts at `94B5` (`#8B2C`, `#8E17`, `#9109`, `#93F9`) are **224 / 244 /
  242 / 238** — the same totals as the table above, in the same order.
- The power-pellet table at `951C` (`#8B35`, `#8E20`, `#9112`, `#93FA`) holds four grid
  addresses per maze, and all sixteen of them land on an `o` of the matching map.
- Each map's draw chain writes wall / door / house codes as a **perfect partition** of that map's
  blocking cells: 560 / 552 / 540 / 554 cells for mazes 1–4, every one written exactly once, no
  corridor cell and no margin cell touched, direct and mirrored halves disjoint.
- Only the **right half** of each map is in the ROM (groups 2..15 = columns 14..27); the left
  half arrives through the mirror step at `x → 27 − x`, which says the maps are wall-for-wall
  left-right symmetric.

A collision map and the arcade's own paint list agreeing cell for cell is the strongest
confirmation available that `mazeN.txt` is the arcade's map.

> **Loader trap (`core/maze.py::_read_rows`):** tunnel rows end in *significant trailing
> spaces*. Strip only the newline — `rstrip('\n')`, never a bare `rstrip()`/`strip()`, which
> silently truncates a tunnel row to 22 characters and breaks the right-hand tunnel. The
> `Maze` constructor asserts every row's length, so a bad load fails loudly.

**Colours** (from *Wiki*/*FAQ1298* + *StrategyWiki*, per-maze `wall_fill` / `wall_stroke` /
`pellet`) **[C for the first cycle — every one of those pens is the pen twelve play frames
paint the walls in — T for the later cycle]**:

| Maze | First appearance | Fill / stroke / pellets |
|---|---|---|
| 1 | rounds 1–2 (pink) | `#FFB8AE` / `#FF0000` / `#DEDEFF` |
| 2 | rounds 3–5 (light blue) | `#47B8FF` / `#DEDEFF` / `#FFFF00` |
| 3 | rounds 6–9 (brown) | `#DE9751` / `#DEDEFF` / `#FF0000` |
| 4 | rounds 10–13 (dark blue) | `#2121FF` / `#FFB851` / `#DEDEFF` |

After round 13 the two recycled mazes are re-coloured. *StrategyWiki*: "the mazes will
alternate between the third one and this one … but their colors will have been changed to
**lilac and pink** respectively". *Wiki* describes the steady state as alternating "between
the brown and dark blue maze". Both are satisfied by a four-step palette cycle applied from
act 5 on, `alt_colors_act5plus[(act − 5) % 4]`: **lilac** (14–17, maze 3) → **pink** (18–21,
maze 4) → **brown** (22–25, maze 3) → **dark blue** (26–29, maze 4) → repeat. **[T]**

---

## Wall art  **[C]**

`mazes/mazeN.txt` is the **collision** map: where Ms. Pac‑MAN and the ghosts may walk.
`mazes/mazeN_walls.txt` is the **picture** the arcade paints on it. They are two files because the
picture is not derivable from the map: the arcade's wall bands are 4 px wide (1 px outline, 2 px
fill, 1 px outline), its corners are chamfered, its outer border thins to a single inset band where
the collision map still carries two wall columns, the picture stops wherever the map has no wall
tile, and the ghost‑house door is a pink bar rather than a wall edge. A filled‑tile model gets none
of that right, which is why the layer is measured rather than derived.

**Asset format.** One line per (pen, field row): `f` = fill run, `s` = stroke run, then inclusive x
ranges — so a wall band is four 1 px‑tall lines. Coordinates are **field** (224×248): row 0 is the
top row of the playfield, not of the screen, so a capture's screen y is `field y + 24`
(`HUD_TOP_ROWS × TILE_PX`). `core/maze.py` reads them into `Maze.wall_runs` as `(pen, y, x0, x1)`
with `pen` in `WALL_PENS = ('f', 's')`; the pen is resolved at draw time to that maze's current
`wall_fill` / `wall_stroke`. `render/draw.py::WallArt` builds one surface per (maze, act) and blits
it — the picture is identical in every act, only the pens change
(`test_the_picture_is_the_same_shape_in_every_act`). `tools/probes/walls_extract.py --emit`
regenerates the four assets and the `wall_art` block of each sidecar
(`json.dumps(meta, indent=1) + '\n'` is the sidecar format).

**Twelve frames, and which maze each one is.** `tools/probes/playframe.py` decides the attribution
by coverage instead of trusting a filename: our wall art plus a full set of pellets explains
94.7–98.5% of a frame's board ink on the right map, while a wrong map loses a couple of thousand
pixels of wall that is not there (`test_the_wrong_maze_does_not_explain_the_frame`).

| Frame | Maze | Board ink | Explained | Same pen | Coverage | Pellets eaten |
|---|---|---|---|---|---|---|
| a17 | 4 | 16581 | 15890 | 15880 | 95.8% | 86 |
| a18 | 1 | 16811 | 15916 | 15916 | 94.7% | 0 |
| a19 | 2 | 16196 | 15531 | 15517 | 95.9% | 761 |
| a21 | 2 | 16295 | 15456 | 15436 | 94.9% | 836 |
| a23 | 2 | 16922 | 16202 | 16202 | 95.8% | 90 |
| a25 | 1 | 16405 | 15628 | 15597 | 95.3% | 288 |
| a26 | 3 | 15960 | 15155 | 15134 | 95.0% | 961 |
| a27 | 3 | 16469 | 15687 | 15677 | 95.3% | 429 |
| a28 | 1 | 16373 | 15634 | 15624 | 95.5% | 282 |
| a29 | 4 | 15559 | 15324 | 15324 | 98.5% | 652 |
| a31 | 3 | 16741 | 16020 | 16000 | 95.7% | 96 |
| a32 | 1 | 16064 | 15270 | 15252 | 95.1% | 646 |

a18 is the **READY!** frame of round 1 (nothing eaten yet, so its explained count is the whole
board) and a29 is the **GAME OVER** frame of a round on maze 4 — the one frame with no actor on the
board at all, which is why its 235 unexplained pixels are exactly the message.

**Consensus, not a copy of one frame.** A single frame can hide a wall pixel behind a ghost, and a
frame can paint a corridor pixel with a pen that also belongs to the maze palette (Blinky *is*
maze 1's stroke, Sue *is* maze 4's, a strawberry is red anywhere), so
`tools/probes/walls_extract.py` judges every board pixel across every frame of that maze:

- painted in the maze's `fill` or `stroke` pen in **some** frame → candidate wall pixel;
- left **black in any** frame → **refuted**, because walls are static while corridors and voids are black;
- inside a pellet cell (the 2×2 dot, or a whole energizer tile) → excluded outright;
- a ≤40 px connected component lying wholly on walkable tiles → dropped as a glyph or a sprite;
- the pen is the majority vote of the frames that show a wall pen at that pixel.

The finished layer is then checked with zero exceptions in all four mazes: **no wall pixel is blank
in any frame** and **no wall pixel shows a pen other than fill or stroke** — which simultaneously
proves the art is static across a round and that in these twelve frames no sprite ever sits on a
wall. Whatever a frame paints besides walls and pellets falls out as clusters whose pen census is
exactly the measured Ms. Pac‑MAN / ghost / fruit / text signature, and the probe prints them so a
reviewer can see that nothing else is hiding on the board.

**Totals** — the `wall_art` block of each `mazes/mazeN.json`, re‑checked by `Maze.validate_invariants`:

| Maze | Runs | Fill px | Stroke px | Total px | 8‑connected parts | Smallest part |
|---|---|---|---|---|---|---|
| 1 | 3016 | 10164 | 4632 | **14796** | 25 | 180 |
| 2 | 3308 | 10356 | 4736 | **15092** | 23 | 244 |
| 3 | 3648 | 10232 | 4692 | **14924** | 25 | 180 |
| 4 | 3598 | 10072 | 4728 | **14800** | 23 | 244 |

The parts are mirror pairs plus whatever straddles the axis, and the smallest one is 180 px: the
picture contains no speckle, so a stray pixel is instantly visible.

**What the picture looks like.** Frozen verbatim in `tests/test_wall_art_captures.py` as
`LANDMARKS` (whole rows), `BANDS` / `COLUMN_BANDS` (cross‑sections) and `TILES` / `UNPAINTED_ROWS`:

- **Bands are 4 px, outline–fill–fill–outline (`sffs`)** wherever the arcade draws a wall at all:
  maze 1's outer border at x0..3 and its mirror, the same border where it sits inset at x16..19,
  the ghost house's top band at x90 (rows 100–103). A band crossing an 8 px tile therefore deposits
  32 px; the full per‑tile ink histogram is 13 / 16 / 32 / 41 / 49 / 64 px — chamfers and end caps,
  the inset border, bands running straight through a tile, and fully painted tiles.
- **Corners are chamfered 4 px deep** on mazes 1 and 3. Maze 1 row 0 is `s 4-219`, row 1
  `f 4-219 s 2-3 s 220-221`, row 2 `f 2-221 s 1-1 s 222-222`: the outline walks out to x0 by row 4,
  so nothing touches a corner diagonally. Maze 2's top border is flush instead — row 0 is a single
  stroke run `s 0-223` and row 1 `f 0-223`.
- **The border thins where the map carries two wall columns.** On these rows mazes 1, 2 and 4 keep
  `#` at columns 0–1 and 26–27 but paint only the inset band at field x16..19 (mirror x204..207),
  leaving the outer tiles empty: maze 1 rows 6, 10–15, 19–21 · maze 2 rows 18–21 · maze 4 rows
  10–11, 18–21. Maze 3 is the only map whose border is painted everywhere. Per map that is **40 /
  16 / 0 / 24** unpainted `#` tiles out of 540 / 532 / 520 / 534.
- **The picture ends where the map ends.** A tunnel row carries no wall tile at its edge, so nothing
  is painted there: maze 4 row 104 begins at x36, and row 116 reopens with the full outlines
  `s 0-34 … s 189-223`.
- **The ghost‑house box leaves the door open.** Rows 100–103 close the top of the house at x84..103
  and x120..139, and row 103 carries only `s 87-103` and `s 120-136` — the 16 px between them is the
  pair of door tiles, which the asset never paints in any maze.

**The door bar [C].** `render/draw.py` adds it; the asset does not carry it: `DOOR_BAR_DY = 5` and
`DOOR_BAR_H = 2`, a 16×2 px bar at field x104..119, y101..102, in `DOOR_PINK = (255,184,255)`.
That is precisely what all twelve frames show — those 32 px lit in that pen, and every other pixel
of the door tiles black (the only extra ink there is in a18, where Blinky stands in the house above
the bar in maze 1's red). On act 5 the bar can no longer be counted as its own pen, because that
act's fill pen *is* `#ffb8ff`.

**Pen collisions — why “0 wrong pen” needs a static layer, not one frame.** Half the maze palettes
are also sprite pens, so a lone frame cannot tell a wall from an actor:

| Pen | Also the wall pen of |
|---|---|
| RED (255,0,0) | maze 1 stroke — and of `GAME  OVER` |
| ARC_WHITE (222,222,255) | maze 2 **and** maze 3 stroke |
| PEACH (255,184,81) | maze 4 stroke |
| DEEP_PEACH (222,151,81) | maze 3 **fill** |
| FRIGHT_FACE (255,184,174) | maze 1 fill |
| FRIGHT_BLUE (33,33,255) | maze 4 fill |
| act 5, all four mazes | fill `#ffb8ff` == `DOOR_PINK`, stroke `#FFFF00`, pellet `#00ffff` |

YELLOW is nobody's wall pen. Because a mid‑round frame has already eaten dots, and ghosts walk over
the pellets that remain, the capture gates judge the **wall layer** (asset + door bar) separately
from the pellet layer: `dark` and `wrong` count wall pixels only, and `explained − same_pen` reads
as pellet pixels shown in an actor's pen (a ghost standing on a dot), not as a wall error.

**Our static board *is* the arcade's board.** wall art + 32 door px + 4 px per dot + 52 px per
energizer = **15916 / 16292 / 16116 / 15976** px for mazes 1–4 — the same number in every frame of a
maze whatever the act's palette — and the two layers never overlap (a dot is a 2×2 at cell offset
(3,3); an energizer is a 52 px octagon inside its own 8 px tile). Each frame's *explained* count
falls short of that by exactly the number of pellets the arcade has already eaten in it, and that
shortfall is measured a second way, as black pixels at pellet positions; the two measurements must
agree (`test_our_static_board_explains_the_arcade_board_ink`). Everything a capture lights that our
board does not is an actor or a message: 665–895 px in the eleven frames that carry sprites, and
235 px of `GAME  OVER` in a29.

**The only wrong‑pen wall pixels in the whole set: an actor over a wall.** Maze 3 field
(135..136, 131) = screen (135..136, 155) carries the asset's stroke pen (ARC_WHITE) and a26 shows
(222,151,81). Those are the two `o` stem pixels of row 0 of `pixelart.ICONS['pear']`, in the walking
pear whose ink box in a26 is (130,155): the fruit is drawn *over* the wall. They are also maze 3's
fill pen, which is exactly why the multi‑frame vote could not see them for what they are. The pear's
two palettes are measured in *Fruit & life sprites*.

**Machine‑checked.** `Maze._validate_wall_art()` runs at load time: the sidecar totals match the
runs, every run stays inside the 224×248 field, a run only ever crosses `#` tiles, runs of one pen
never overlap on a row, and the layer is left–right symmetric in shape *and* pen on every row,
exactly like the grid. `tests/test_wall_art_captures.py` then freezes the measurements themselves —
`WallArtAsset` (9) against the asset, `WallArtCaptures` (9) against the twelve frames, and
`MessageGlyphs` (3) against the two frames whose leftover board ink is text (see *Text & HUD*).
The probes that produced it: `playframe.py` (attribution and coverage), `walls_extract.py` (the
extraction and its verification), `textcheck.py` (the message rows).

---

## Tunnels  **[V]**

A row is a tunnel row when **both** its ends are corridor (`Maze.tunnel_rows`). Walking off
either end wraps to the other side (`Maze.teleport`, wrap distance 256 px = 32 tiles, so an
actor is allowed 2 tiles of travel off-board before reappearing).

### The wrap is a tile byte, and it is stated outright in the listing  **[V]**

`ref:993-996` gives the actor column range verbatim:

> PACMAN TILE CONFIGURATION — tile position x can go from `0x1e` to `0x3d`.
> `0x1d == wraparound -> 0x3d` · `0x3e == wraparound -> 0x1e`

and `#1ED0` (`ref:6024-6033`, called for Pac‑MAN at `#1A3A` and for each ghost at `#1BF9`,
`#1CD0`, `#1DA7`, `#1E7E`) is the routine that does it: `cp #1d` → `ld (hl),#3d`,
`cp #3e` → `ld (hl),#1e`, otherwise `sub #21 / jp c` reports "on the far right edge".
The byte never leaves `#1E..#3D`, and map column 0 is X `#3B` (see "Grid addressing" below),
so our tile index `t` is the ROM's `X = #3B - t`:

| tile `t` | ROM X | where the actor is |
|---|---|---|
| −3 (`x = −17`) | `#3E` | **wrap trigger** → the ROM writes `#1E`, i.e. `t = 29` |
| −2 (`x = −16`) | `#3D` | 2 tiles off the left edge — where a wrap from the right leaves you |
| −1 | `#3C` | 1 tile off the left edge |
| 0 … 27 | `#3B` … `#20` | the 28 map columns |
| 28 | `#1F` | 1 tile off the right edge |
| 29 (`x = 239`) | `#1E` | 2 tiles off the right edge — where a wrap from the left leaves you |
| 30 (`x = 240`) | `#1D` | **wrap trigger** → the ROM writes `#3D`, i.e. `t = −2` |

Three things fall out of the table, and all three are what `Maze.teleport` implements:

- the wrap distance is one whole 32‑column grid (`#3D − #1D = 32` tiles = `TUNNEL_SHIFT_PX`
  = 256 px), not the 28‑column field, which is why an actor is *allowed* the 2‑tile margin
  (`TUNNEL_MARGIN_TILES`) instead of bouncing at the edge;
- the trigger is the first pixel whose **tile** is out of range: `x = −17` is `t = −3` and
  `x = 240` is `t = 30`, so 4 of the 32 tiles in a crossing are off‑screen — her centre sits
  outside `0..223` for 32 px of travel, which is 32 frames (0.53 s) at the level‑1 rate of
  1 px/frame. Pac‑MAN really does vanish for half a second; the arcade does not teleport her
  edge to edge in one frame.
- the ROM tests X alone and never the row. That is safe, because a column outside
  `0..27` is walkable only where the row is a tunnel, which is the same condition
  `Maze.is_walkable` applies off‑board. `#1ED0` is applied to Pac‑MAN and to all four
  ghosts, so the wrap is not a player-only rule.

Because the arcade tests a tile byte, our call must convert: `Maze.teleport` receives the
actor's *pixel* position (that is what `Actor.commit` holds) and derives the row itself.
`tests/test_mazes.py::TunnelWalkthrough` (7) runs the real `Player` and `Ghost` update paths
over all seven mouths — both directions, a 1500‑frame shuttle that asserts nobody ever ends
up outside `−16..239`, and a full `Game.tick` crossing with input held — because a
`teleport` call made with a *tile* row passes every geometry test while doing nothing at all
in the game.

A tunnel row has three parts: the **blind stretch** at each end (no turn is possible there)
and the open corridor between them. The **entrance** is the first junction seen when walking
in from the mouth: the first tile that has an opening above or below
(`core/maze.py::find_tunnel_entrances`).

| Maze | Row | Left entrance | Right entrance |
|---|---|---|---|
| 1 | 8 | 3 | 24 |
| 1 | 17 | 3 | 24 |
| 2 | 1 | 6 | 21 |
| 2 | 23 | 3 | 24 |
| 3 | 9 | 1 | 26 |
| 4 | 13 | 3 | 24 |
| 4 | 16 | 3 | 24 |

**This is data, not a magic number per map.** `Maze.validate_invariants` checks the derived
entrances equal the sidecar's, that each entrance really is a junction, and that everything
outside them is junction-free (`tests/test_mazes.py::TunnelGeometry`).

The entrances describe **where a turn becomes possible** — they define the blind stretch, which
is what the *player* experiences. They are **not** the ghost slowdown zone, and the two do not
agree on maze 2. The slowdown is ROM-painted cell by cell; see the next subsection.

**Cross-check against the Pac‑MAN ROM [V]:** the Pac‑MAN ROM hardcodes its tunnel slow zone
as `y == 17 && (x <= 5 || x >= 22)` (`ref:1289`, screen rows). Running *our junction rule*
over Pac‑MAN's own playfield reproduces exactly **columns 6 and 21** — so the derived rule
and the ROM's hardcoded columns agree. The fixture
`tests/fixtures/pacman_playfield.txt` is Pac‑MAN's 31×28 grid copied verbatim from
`game_init_playfield()` (`ref:1378‑1421`); it exists only for this cross-check (it is Pac‑MAN,
not Ms. Pac‑Man). `tests/test_mazes.py::PacManRomCrossCheck` asserts it.

(Pac‑MAN's own *paint* covers columns 0–4 and 23–27 — see the last subsection — so Pac‑MAN's
runtime test and Pac‑MAN's own paint disagree by one column at each edge: x = 5 and x = 22 are
slowed by the test but never stamped. That is a Pac‑MAN quirk and it does not reach us; the
fixture is used only for the junction cross-check.)

> Gotcha: run the derivation on the **whole 31-row grid**, not on the tunnel row plus a few
> padded rows. On the full grid maze B gives 6; in isolation, row 16 x=9 is void and the
> answer becomes 9. Padding rows must be real map rows.

**Ghost tunnel slowdown applies only on rounds 1–3** (`GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL = 3`)
— *Wiki*, "Differences from Pac‑Man": "The slowdown applied to the ghosts in the warp tunnels
only applies to the first three rounds in this game." **[V]**

### The two mouth columns are a band the ROM treats differently  **[V]**

Before the joystick is read, the listing tests Ms. Pac‑MAN's X tile byte twice
(`#1852-#185F`, `ref:5054-5063`):

```
ld   hl,#4d3a          ; her X tile byte
sub  #21               ; #1858  jr c   -> "is pacman past the right edge of the screen?"   X <= #20
sub  #3b               ; #185C/#185E/#185F  jr nc -> "pas the left edge"                    X >= #3B
jr   #1864             ; the tunnel branch; #1866 then sets the flag byte #4DBF
```

With `X = #3B - t` (see the tile-byte table above) the two tests describe the *same* columns:

| test | byte condition | tile `t` |
|---|---|---|
| `#1858` `sub #21` / `jr c`, "past the right edge" | `X <= #20` | `t >= 27` |
| `#185C` `sub #3b` / `jr nc`, "pas the left edge" | `X >= #3B` | `t <= 0` |

**The band is `t <= 0` or `t >= 27`**: the two mouth columns plus the off-board margin, never the
interior of a tunnel and never an entrance. `core/maze.py::Maze.in_tunnel_band` returns exactly
that. The test is X-only and ignores the row, which is safe because on all four maps **no row but
a tunnel row has a walkable mouth column** (`…::test_no_row_but_a_tunnel_has_a_walkable_mouth`),
so a match can only ever be a tunnel.

Two consequences follow from that branch, and they are different in kind.

**1. Up and down are not read at a mouth — and not remembered.** The tunnel branch samples the
stick through `#1886` (`ref:5094`, `bit 1` = left) and `#1899` (`ref:5103`, `bit 2` = right)
**only**, and on no press jumps to `#1950`. It never writes the wanted direction `#4d26` or the
wanted orientation `#4d3c`, which the normal path sets at `#1ac9-#1b05` (`ref:5469-5501`). A
vertical press inside the band is therefore not merely refused: it leaves no trace, and cannot
steer her several tiles later at the far entrance. `Player.steer` drops it for the same reason.

The band is decided **once per frame, from the tile she occupies when the frame begins** — `#1852`
runs before anything moves, it is a tile test rather than a pixel test, and `#4DBF` is the latch.
We mirror that with `Player.in_band`, set at the top of `Player.update`, instead of re-deriving it
per step, which matters because she can cross a tile boundary inside one frame. Ghosts never
consult it: `#1864` is Pac‑MAN's input branch.

What a player actually feels: at a mouth, **tapping** up or down does nothing; **holding** up or
down still turns her at the entrance, because every entrance — 3, 24, 1, 26 — sits outside the band
(`…::test_the_band_never_covers_an_entrance`).

**2. The eat check is skipped on a band frame.** `#198E-#199a` (`ref:5270-5274`) read `#4dbf`,
clear it, and `ret nz`, returning before the whole "check for items eaten" block. It is inert here,
and the reason is asserted rather than assumed: **no dot and no energizer sits in the band on any
board, on any row** (`…::test_no_item_sits_in_the_band`). The one reachable exception is fruit
routing — on maze 4 the routes that start at `y = 132` (row 16) with `start_x = -4 / 228` travel
through the band tiles `(0,16)` and `(27,16)`, and row 16 *is* a tunnel row. We do not reproduce
the skip; see *Divergences* 19.

Finally, the band is an *input* rule, not a turn rule. `Maze.constrain_turns` must still block
nothing at columns 0 and 27 while maze 3's rule table keeps blocking DOWN at x = 1 and x = 26
(`…::test_the_band_is_not_a_ghost_turn_rule`).

`tests/test_mazes.py::TunnelBand` (7) pins the band's extent derived from the `#21`/`#3b` bytes
themselves, its relationship to the entrances, the row-blindness, the absence of items, both input
consequences, and the separation from the ghost turn rules.

### The slowdown is painted cell by cell  **[V]**

Ms. Pac‑MAN has no tunnel slow *rule*. Level setup stamps a bit into the colour
grid, and a ghost standing on a cell reads that bit (`205A → 2052 → 0065 →
366F`, which ends at `bit 6,a`). Our model has the same shape:
`Maze.slow_cells` / `Maze.is_slow_cell` is a lookup, and `core/actors.py` adds
the level gate. Nothing in the codebase asks "is this a tunnel row?".

**Which boards get painted.** `95C3` is `3A 13 4E FE 03 F2 34 25` = `ld
a,(#4e13) / cp #03 / jp p,#2534`. `#4e13` is 0-based (`0690 ld (#4e13),a ;
current board level = 0`), and `JP P` takes the branch as soon as `A - 3` is
**not negative** (P follows the sign bit, and 0 counts as positive), so boards
0, 1 and 2 – **rounds 1, 2 and 3** – are painted. That is
`levels.ghost_tunnel_slowdown_applies`. The chain is then picked from the
pointer table `95DF`, which has exactly **two** entries, `#8B3D` (map 0) and
`#8E28` (map 1): **mazes 3 and 4 have no slow paint at all** and their tunnels
run at full speed on every round. Round 4 shows maze 2 but is outside the gate,
so maze 2 is slowed on round 3 only.

**The chain format.** `hl` starts at `#4400`, the colour grid. Each table byte
is a distance from the cell the previous byte landed on – `rst 10` there is `hl
+= a; a = (hl)` – the cell `hl` lands on gets `set 6,(hl)`, and a `00` byte
ends the chain.

**Grid addressing** (`rst 0` is `jp #202d`). `#202D` subtracts `#20` from both
tile bytes, multiplies the X byte by 32 (`sla h` five times – 2039, 203B, 203D,
203F, 2043, with the overflow bits caught by `rl b` at 2041/2045), then `ld
bc,#4040 / add hl,bc`. The result is

    offset(x, field_y) = 929 - 32*x + field_y
    group = offset // 32 = 29 - x        row = offset % 32 = field_y + 1

which matches `#202D`'s own bytes for all 28 × 31 map cells. Map column 0 is X
`#3B`, map row 0 is Y `#21`, and `#2052` adds `#0400` to turn a tile cell into
the *colour* cell of the same place – one offset names both. The grid is 32
groups of 32 bytes (`#4000–#43FF` tiles, `#4400–#47FF` colours) and **columns
run right to left**:

- groups **2..29** are the 28 map columns, `x = 29 - group`;
- groups **0, 1, 30, 31** are the 2-tile tunnel margin on either side of the
  map – 32 margin-included columns, which is exactly the ROM's wrap distance;
- each group holds 32 rows: the 31 map rows plus exactly **one** spare row
  immediately above the maze (`field_y = -1`).

The spare row is a real part of the grid, not a three-row band: both draw
chains paint it in all 28 columns (the `FC` direct / `FD` mirrored codes) and
maze 1's slow chain lands in it four times. Nothing walks there, so those
landings change nothing. `Maze.grid_cell` returning `None` for the margin
groups is not a convenience, either: for X `#1E`/`#1F` the `sub #20` borrows,
that borrow seeds the `sla h` chain, and the multiply wraps (`X #1E Y #32 →
#4430`, `X #1F Y #32 → #4450`). Groups 0 and 1 – the **right-hand** margin –
cannot be addressed through `#202D` at all, so the right side of a tunnel can
never be slow; `tools/probes/paintdecode.py` §10 reads the grid the way a ghost
does and gets "not slow" at both margins of all seven tunnel rows.

**What actually gets painted** (`Maze.slow_cells`, pinned as `ghost_slow_cells`
in `mazes/mazeN.json`, re-derivable from the listing with
`tools/probes/paintdecode.py` §13):

| Maze | Rounds painted | Cells stamped with colour bit 6 |
|---|---|---|
| 1 | 1–2, chain `#8B3D` | rows **8** and **17** at x **0, 1, 2, 25, 26, 27** – the blind stretches – plus four landings in the spare row at x 3, 10, 17, 24 |
| 2 | 3 only, chain `#8E28` | row **1** at x **23–27** · row **23** at x **25–27** · row **17** at x **0–5** and **20, 21, 22** · row **15** at x **6, 13** · row **7** at x **0**; two further bytes overrun into group 30 (x = -1, offsets `#3C8`, `#3DE`), off the map and inert |
| 3 | never | — |
| 4 | never | — |

Three consequences, each tested:

- **Maze 2's tunnel slowdown is asymmetric.** Row 1 paints x ≥ 23, *not* x ≥
  22, so x = 22 is blind but runs at full speed; the left mouth of row 1 is not
  painted at all; row 23 paints only x 25–27. Round 3 is the only round that
  shows this map while the slowdown is armed, so the asymmetry is visible play
  (`test_speeds.py::SpeedModel`,
  `test_round_3_tunnels_are_slow_only_on_the_right_hand_half`).
- **Twelve of maze 2's painted cells have nothing to do with a tunnel.** Rows
  17, 15 and 7 are not tunnel rows. Most of them sit on wall, door or house
  tiles, so nothing walks onto them — but **(3, 17), (6, 15) and (21, 17) are
  open corridor**, and a ghost standing on one of them on round 3 runs the
  tunnel pattern, because the ROM tests a colour bit rather than a row. One of
  the twelve, (13, 15), lands *inside* the ghost house. (`SpeedModel`,
  `test_collateral_painted_cells_slow_ghosts_too`;
  `RomSlowPaint::test_maze_2_paints_twelve_cells_that_are_not_tunnel_cells`.)
- **Maze 1's two painted row bands (8 and 17) *are* its two tunnel rows**, so
  on maze 1 the painted cells and the blind stretches coincide exactly – which
  is why a "slow zone = blind stretch" shortcut looks right on maze 1 and
  breaks on maze 2.

**Where a "three-row band" idea would come from:** the Pac‑MAN paint that Ms.
Pac‑MAN *replaces* at `24f9` is explicit instead of chained, and it steps
between columns with `ld de,#0020 ; load DE with column offset` – the ROM's own
comment that 32 is a column. It stamps columns **23–27** at `#4440` and columns
**0–4** at `#4720`, each at rows **13, 14, 15**: five columns by three rows
around Pac‑MAN's single tunnel row. That is Pac‑MAN's model, not this game's;
Ms. Pac‑MAN's replacement is the chained cell list above. Both are decoded by
`tools/probes/paintdecode.py` §14.

---

## Starting positions and ghost-house geometry  **[R]**

`ref` gives the house in arcade **screen pixels**; playfield values are those minus 24 px
(3 rows).

| Constant | Value | Meaning |
|---|---|---|
| `DOOR_X` | 112 | the seam between the two door tiles (`14*8`), i.e. centre of tile 14 |
| `DOOR_Y` | 92 | centre of playfield row 11 — the **doormat** line (`ref` ANTEPORTAS_Y `17*8+4` → 140) |
| `HOUSE_PACE_TOP_Y` | 112 | upper pacing limit (`ref` homeTopPixel `17*8` → 136) |
| `HOUSE_PACE_BOTTOM_Y` | 120 | lower pacing limit (`ref` homeBottomPixel `18*8` → 144) |
| `SEAT_Y` | 116 | centre of seat row 14 (`SEAT_ROW = 14`) |
| `HOUSE_SEAT_X` | blinky/pinky **112**, inky **96**, sue **128** | columns 14, 12, 16 |
| `EYES_TARGET` | tile **(13, 11)** | the tile the eaten eyes steer to (`ref` doorTile (13,14)) |
| `DOOR_TILES` | (13,12), (14,12) | drawn as a flat bar; walkable only in forced house states |
| `HOUSE_INTERIOR` | x 11–16, y 13–15 | 18 tiles, identical in all four mazes |

Actors start on **tile centres**, never on tile faces (a ghost parked on a face would make
junction decisions against the wrong row):

| Actor | Start pixel | Start tile | Start direction | State at round start |
|---|---|---|---|---|
| Ms. Pac‑Man | (112, 188) | (14, 23) | LEFT | play (after READY) |
| Blinky | (112, 92) | (14, 11) | LEFT | **outside**, hovering over the door |
| Pinky | (112, 116) | (14, 14) | DOWN | pacing in the house |
| Inky | (96, 116) | (12, 14) | UP | pacing in the house |
| Sue | (128, 116) | (16, 14) | UP | pacing in the house |

Ms. Pac‑MAN starts **one tile right of the board's exact centre tile**, on row 23 in all four
maps (`PACMAN_START_TILE`), facing left. She starts *above* the tunnel row — the earlier note
that she "starts on the tunnel row" was wrong.

Ghost names are **blinky, pinky, inky, sue** — the orange ghost is called Sue in Ms. Pac‑MAN
(*Wiki*, *Fandom*) **[V]**. Her colour is `#FFB851` (255,184,81).

---

## Movement rules  **[V]**

Implemented in `core/actors.py`.

1. **A ghost never reverses voluntarily.** `open_tiles()` closes the exit we came from —
   *unless it is the only opening at all*, in which case it stays open, because the arcade
   never traps an actor in a dead end (`tests/test_ghosts.py::TurnSelection.test_a_dead_end_may_be_reversed_out_of`).
2. At a junction a ghost looks one tile ahead and takes the exit whose **next tile** has the
   smallest **squared straight-line tile distance** to its target (`best_dir`; tile
   coordinates, no square roots). This is a deliberate choice — see *Divergences*.
3. **Ties break in the order up → left → down → right** (`TURN_ORDER`). Right is a
   last resort by construction.
4. A ghost decides **1 px past the tile centre** (`just_past_mid`) and commits the decision
   when it reaches the next centre (`at_mid`). It therefore turns only at exact tile centres.
5. **A forced reversal** (scatter↔chase transition, energizer) is applied at the next centre
   before any decision is made, and is the one case where rule 1 does not apply.
6. **Ms. Pac‑MAN may corner** (`Player.cornering = True`): a direction requested before a
   junction is remembered (`next_dir`) and takes effect at the next tile that has an opening
   in it, and she drifts 1 px per step toward the centre line of the corridor she is in.
   **Cornering is Pac‑MAN/Ms. Pac‑MAN only** — ghosts move exactly along their heading and stay
   aligned with the corridor (*Dossier* describes it as Pac‑MAN's technique; see *Divergences*).
7. She never walks past the middle of a tile that has a wall in front of her (`stopped`).
8. **Eating drag**: 1 frame paused per dot, 3 per energizer (`EAT_PAUSE_DOT_FRAMES`,
   `EAT_PAUSE_ENERGIZER_FRAMES`). This *is* the Dossier's "Pac‑MAN Dots Speed" reduction —
   no second slowdown exists anywhere (`tests/test_speeds.py::…derives_the_documented_dot_speed_reduction`).
9. Off-board is walkable only on a tunnel row; door and interior tiles are walkable only in
   the forced house states (`Ghost.house_ok`), so steering never sees them and eyes can only
   enter the house through the forced `entering` movement.
10. **At a mouth column she does not read up or down** (`Player.in_band`, `Maze.in_tunnel_band`):
    the arcade switches to a joystick branch that samples only left and right, so a vertical press
    there is neither taken nor buffered — rule 6's `next_dir` never sees it. Ghosts are unaffected.
    See *Tunnels*, "The two mouth columns are a band the ROM treats differently".

---

## Map turn restrictions  **[R] with [T] extrapolation**

### Red zones (upward turns forbidden)

The Pac‑MAN ROM forbids a ghost from choosing **UP** in

```
x ∈ [11,16] and (y == 14 or y == 26)      # ref:1297, screen rows
```

which is playfield rows **11** (the doormat row) and **23** (Ms. Pac‑MAN's start row):
`RED_ZONE_ROWS = (11, 23)`, `RED_ZONE_X = (11, 16)` (`tests/test_mazes.py::PacManRomCrossCheck`
pins the conversion against the reference). **[V]** for the rectangle.

The Pac‑MAN ROM has only one maze. Ms. Pac‑MAN has four, and *FAQ1298*/*Dossier*-style
write-ups list the affected tiles only for the dark-blue maze. We therefore **apply the same
rectangle to all four maps** — a deliberate extrapolation **[T]**. What that does per map
(`tests/test_ghosts.py::RedZones.test_the_rectangle_bites_on_two_of_the_four_maps`):

| Maze | Tiles where the zone actually bites |
|---|---|
| 1 | none (complete no-op) |
| 2 | (11,23), (16,23) |
| 3 | none (complete no-op) |
| 4 | (12,11), (15,11), (12,23), (15,23) — the four tiles community specs list for this maze |

Rules enforced, all machine-checked:

- UP is closed at every affected tile and every incoming heading.
- **The zone beats the chase target**: a ghost whose target is directly above still cannot
  turn up there (maze 2 at (11,23); maze 4 at (12,11)).
- The same UP turn **is** legal one tile outside the zone (maze 2 at (3,23); maze 4 at
  (3,11), (24,11), (18,23)).
- **Frightened ghosts ignore the zones** (*Dossier*: "during both scatter and chase modes …
  in frightened mode the red zones are ignored temporarily"). `pacman_reference.c:2028`
  applies them regardless; **we follow the Dossier** — see *Divergences*.
- **Eyes returning home ignore them** as well (the Dossier exempts dead ghosts; `ref` does
  not, but eyes steer home on their own rules).
- **A rule never removes the last way out.** `Maze.constrain_turns` collects the blocked
  directions and, if *no* opening survives, applies nothing. The ROM has no such fallback —
  `next_dir` keeps its stale value and `can_move` blocks the step forever, which is survivable
  on Pac‑MAN's map but would **strand a chase ghost in maze 4's start pocket** (row 23,
  columns 12–15 are walled left and right, and both exits at columns 12 and 15 sit inside the
  red zone); Ms. Pac‑MAN also dropped the late mode reversals, so nothing would unfreeze it.
  Our rule is a deliberate safety divergence **[D]**. `tests/test_ghosts.py::RedZones.test_a_rule_never_removes_the_only_way_out`
  and the 4000-frame simulation `tests/test_ghosts.py::GhostSimulation` cover it.

### Maze‑specific rule table

Maze 3 (the brown maze, single tunnel pair at row 9) blocks the **DOWN** turn at its tunnel
mouths while travelling toward them: `mazes/maze3.json` → `tile_y: 9`, `x=1` heading right
forbids DOWN, `x=26` heading left forbids DOWN. No other map has one
(`tests/test_mazes.py::MazeInvariants.test_only_maze3_has_a_ghost_turn_constraint`), the rule
is checked against the map itself (`…test_maze3_constraint_blocks_the_down_turn_it_claims_to`),
and the same turn is legal one tile later
(`tests/test_ghosts.py::TurnSelection.test_the_same_down_turn_is_allowed_one_tile_later`). **[R]**

Both kinds of restriction are applied to the tile the ghost is **entering**, and only to a
ghost that is steering toward a target (`Ghost.steer`).

---

## Scatter / chase  **[V]**

**Ms. Pac‑MAN does not run Pac‑MAN's scatter/chase cycles.** *insertcoin* documents the ROM
patch (`$0E36: xor a; inc a`) that makes every issued mode command select **chase**, and only
the commands at frame ≤ 27 s are ever reached: one scatter window, then a second reversal that
changes nothing, then chase forever. Our model, `core/levels.py::phase_frames` /
`phase_command` (tested by `tests/test_ghosts.py::ScatterChase`):

| Rounds | Reversal frames | Scatter duration | After that |
|---|---|---|---|
| 1 | **420** (7 s) and **1620** (27 s) | 420 frames (7 s) | chase forever |
| 2–4 | **420** and **1620** | 420 frames (7 s) | chase forever |
| 5+ | **300** (5 s) and **1500** (25 s) | 300 frames (5 s) | chase forever |

`MSPAC_SCATTER_CUTOFF_FRAMES = 1620`; every command after it never fires. Both commands force
**all outside ghosts to reverse**, even the second one, which is a pure no-op reversal —
authentic, not a leftover bug.

- The phase timer is `Game.phase_frame`, which **pauses while an energizer is active**
  (`tests/test_ghosts.py::ScatterChase.test_phase_timer_pauses_while_an_energizer_is_active`).
- Ghosts in the house / eyes / entering are **not** reversed by a phase command.
- **Blinky and Pinky pick a random corner while scattering**
  (`MSPAC_RANDOM_SCATTER = ('blinky','pinky')`; *Wiki*: "Blinky (red) and Pinky (pink) move
  randomly in the first several seconds of each level, until the first reversal"). Inky and
  Sue use their own corners. Our implementation re-rolls the corner at every decision; the
  ROM re-rolls at every new tile (`ld a,r; and $06`, ≈7×/s) — **the same behaviour at
  our decision granularity**, recorded as an interpretation.
- **Cruise Elroy ignores scatter** — while Elroy is active Blinky keeps targeting Pac‑MAN
  (*Dossier*), but still reverses with each command.

Scatter corners (playfield coords, deliberately unreachable — never clamp them):

| Ghost | Target | Corner |
|---|---|---|
| Blinky | (25, −3) | top-right |
| Pinky | (2, −3) | top-left |
| Inky | (27, 31) | bottom-right |
| Sue | (0, 31) | bottom-left |

---

## Ghost targeting  **[V]**

- **Blinky** — Ms. Pac‑MAN's current tile.
- **Pinky** — 4 tiles ahead (`PINKY_LOOKAHEAD = 4`).
- **Inky** — `blinky + 2 * (two_ahead − blinky)`, i.e. the tile 2 ahead, vectored from Blinky
  and doubled.
- **Sue** — Ms. Pac‑MAN's tile when the squared distance to her is **> 64** (> 8 tiles);
  otherwise her own scatter corner (`SUE_SCATTER_DISTANCE_SQUARED`).
- **Frightened** — no target at all: a random legal exit at every junction
  (`Ghost.random_turn`, drawn from `Game.rng`).
- **Eyes** — `EYES_TARGET (13, 11)`, then the doormat funnel below.

### The 8-bit overflow bug — implement it, do not fix it  **[V]**

When Ms. Pac‑MAN faces **up**, the original 8-bit arithmetic overflowed and shifted the
lookahead left as well as up:

- **Pinky**, facing up → target is **4 up and 4 left** (`OVERFLOW_EXTRA = 4`).
- **Inky**, facing up → the intermediate tile is **2 up and 2 left** before doubling
  (`INKY_OVERFLOW_EXTRA = 2`).

`ref` deliberately omits this (`FIXME: does not reproduce 'diagonal overflow'`); we diverge
from it on purpose. Do not "correct" our behaviour to match `ref`.

### Eyes: the doormat funnel  **[R]**

Eyes use normal target steering until they sit **centred on the doormat line** (`y == DOOR_Y`
and row 11). From there target steering stops: they slide along that line to the door seam
(`x == DOOR_X`) and drop straight down (`Ghost.doormat_funnel`) — the reference does the same
("targetting = false" at ANTEPORTAS, then a fixed x-alignment / DOWN rule). Only the centred
row counts: forcing an alignment at a row boundary would drag a ghost sideways through a wall.

---

## Ghost house  **[V]**

States: `outside` → `eaten` (eyes) → `entering` → `house` (pacing) → `leaving` → `outside`.

### Release, personal counters **[V]**

Dots Ms. Pac‑MAN must eat before each ghost is released (`HOUSE_RELEASE_LIMITS`):

| Ghost | Round 1 | Round 2 | Round 3+ |
|---|---|---|---|
| Blinky | 0 (starts outside) | 0 | 0 |
| Pinky | 0 | 0 | 0 |
| Inky | **30** | 0 | 0 |
| Sue | **60** | **50** | 0 |

Per-level values verified against the *Dossier*. **[V]** Only **one** personal counter runs at
a time, in priority order `('pinky','inky','sue')`: the first house ghost that is neither
satisfied nor already queued gets the next dot
(`tests/test_ghosts.py::GhostHouse.test_only_one_personal_counter_runs_at_a_time`).

### Release, global counters after a death **[V]**

After Ms. Pac‑MAN dies, a **global** dot counter replaces the personal ones (identical on
every round): **Pinky 7 · Inky 17 · Sue 32**. It deactivates once Sue's 32 is reached, and the
personal counters are restored and zeroed (`Game.update_release`,
`tests/test_ghosts.py::GhostHouse.test_after_a_death_the_global_counters_take_over`).

### Release, timeout **[R]**

`HOUSE_TIMEOUT_FRAMES`: **4 s** on rounds 1–4, **3 s** on rounds 5+. The timer resets on every
dot eaten and may only force out the ghost that is currently being counted
(`tests/test_ghosts.py::GhostHouse.test_timeout_forces_a_ghost_out_even_without_dots`).

### Leaving, arriving, pacing  **[R]**

- A ghost that leaves the house exits the door **heading left** (`ref` sets LEAVEHOUSE→normal
  to DIR_LEFT).
- Pacing in the house is UP/DOWN between `HOUSE_PACE_TOP_Y` (112) and `HOUSE_PACE_BOTTOM_Y`
  (120) at the level‑1 tunnel speed.
- An arriving ghost walks to its own seat column at `SEAT_Y`, then takes its
  `arriveHomeMode`: **Blinky re-leaves immediately; Pinky, Inky and Sue resume pacing**
  (`GHOST_ARRIVE_HOME_MODE`; *masonicGIT*'s `arriveHomeMode`).
  `PINKY_RELEASE_LIMITS['pinky'] == 0` at every round, so an eaten Pinky walks back out of
  the house as soon as it arrives — recorded in *Divergences*.
- House pacing / leaving speed always uses the **level‑1 `ghost_tunnel` pattern**
  (`HOUSE_PATTERN_LEVEL = 1`), whatever the round.

---

## Frightened mode  **[R]**

The ROM keeps one global switch, **4DA6** ("a power pill is active"), a 16-bit blue countdown
**4DCB**, a colour-toggle counter **4DC8**, a kill counter **4DD0**, and **four per-ghost blue
flags, 4DA7–4DAA**. `Game.fright` is 4DA6 + 4DCB; `Ghost.scared` is one of the flags.

### Eating an energizer — 1A6A–1AB1

+50 points, the 3-frame drag, `ghost_chain = 0`, no scatter/chase reversals while the pill runs
(0E36 returns at once when 4DA6 ≠ 0 — *"we never reverse dir. when power pill is on"*), then
1A70–1A93: 4DCB := 4DBD (this round's 0861 value), 4DA6 := 1, **all four blue flags set**
(1A7B–1A84), a change-orientation flag for each ghost plus Pac‑MAN (1A87–1A93 — the forced
reversal), 4DC8 and 4DD0 cleared (1A96–1A9A), and every ghost sprite switched to the edible shape
with a blue body (1AA1–1AB1).

Nothing in that block looks at a ghost's state, and the listing notes that the block *"is also
called even on boards where energizers have 'no effect'"*. So **every** ghost gets its flag —
including one whose eyes are walking home and one still sitting in the house. There is no immunity
anywhere in the ROM: a ghost eaten earlier in the round turns blue again on the next energizer,
which is what an arcade player sees
(`tests/test_game_flow.py::FrightenedMode.test_second_energizer_frightens_a_ghost_that_was_eaten_before`).

### The countdown — 1376, twice per frame (`Fright.tick`)

1376 returns immediately when 4DA6 == 0. Otherwise it ORs the four flags and, **if all four are
clear, jumps straight to the end block** (137B–138B) — eating every ghost finishes the effect as
soon as the last pair of eyes reaches its seat, whatever the countdown says. Only when at least
one flag is set does it decrement 4DCB, and then **once** (1391).

1017 is called twice per arcade frame (08EB and 08EE) and ends with `call #1376` (1059), so a
frame spends **two units** of 4DCB: **frames = raw ÷ 2** (`FRIGHT_RAW_DECREMENTS_PER_FRAME = 2`).
The ROM's own seconds labels corroborate the halving — 960 is labelled "8 seconds" and 120
"1 second", which is raw ÷ 2 ÷ 60 fps exactly.

Two early returns in 1017 freeze the countdown, and our board freezes match them: 101E returns
while Pac‑MAN is dead (4DA5 ≠ 0) and 1043 returns when a ghost has just been eaten (4DA4 ≠ 0), so
neither the death animation nor the 200/400/800/1600 popup costs the frightened period any time.

### The period ending — 1398–13D5

1398–13C2 clears a blue flag **only for ghosts whose state is alive** (it tests 4DAC–4DAF), so
eyes still walking home keep theirs, and 10FE / 1156 / 11C3 / 122F clear a ghost's flag when it
arrives at its seat — `Ghost.home_steer` does the same, and that is the moment a revived ghost
becomes deadly again even while the pill is still running
(`…FrightenedMode.test_a_ghost_home_during_an_energizer_is_deadly_again`). 4DCB, 4DCC, 4DA6, 4DC8
and 4DD0 are then zeroed (13C5–13D2) and the ch2 energizer tone is switched off (`res 5` /
`res 7` at 13D5–13DA — `audio.frightened_end()`). Pac‑MAN's colour entry goes back to 09 (1398)
and 0AFE / 0B21 restore each ghost's own pen from its flag.

### Durations — 0861, byte 4 of the difficulty row

`C.FRIGHT_RAW` is the ROM's table verbatim, with its annotator's labels:

| raw | 960 | 840 | 720 | 600 | 480 | 360 | 240 | 120 | 1 |
|---|---|---|---|---|---|---|---|---|---|
| label | 8 s (not used) | 7 s (not used) | 6 s | 5 s | 4 s | 3 s | 2 s | 1 s | **0 s** |

Byte 4 of the round's 0796 row selects one of them (`levels.fright_frames`); the difficulty
pointer walks one byte per cleared board but stops for good at 20 (0A98 `cp #14 / ret z`), so
every round from 21 on uses row 20's value:

| Lvl | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Secs | 6 | 5 | 4 | 3 | 2 | 5 | 2 | 2 | 1 | **5** | 2 | 1 | 1 |

| Lvl | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21+ |
|---|---|---|---|---|---|---|---|---|
| Secs | 3 | 1 | 1 | **0** | 1 | **0** | **0** | **0** |

Round 10 is **5 s**, not the 4 s *FAQ1298*'s layout table prints — the ROM's own label on 600 is
"5 seconds". Rounds **17, 19, 20 and 21+ have no frightened period at all**, and that is
authentic rather than a missing feature: their row carries byte 4 = 8, which the listing writes as
`0871 01 00 ; 0001 (1) 0 seconds`.

On a raw value of 1, 1A73 loads 1 and the 1376 that runs later **in the very same frame** already
counts it to zero, so 4DCB is empty before that frame's collision passes (1039 / 103C) and before
the pen routine 0AC3 has drawn anything: nobody is ever blue and nobody is ever edible. 13D5
clears the ch2 energizer tone in that same frame too — and because `E_TABLE5 = 0` means "forever",
an `activate()` that never disarmed it would leave the tone humming for the rest of the round, so
`Fright.activate()` arms and immediately calls `deactivate()`, and `eat_check` fires
`audio.frightened_end()` right after the energizer chirp
(`tests/test_sound.py::GameSoundWiring.test_a_round_with_no_blue_time_does_not_leave_the_frightened_tone_running`).
Eating an energizer on those rounds still awards 50 points and still reverses the ghosts, because
1A87–1A90 ran anyway. At band 21 the fright speed patterns are all zeros and fall back to the
normal patterns rather than freezing the actors.

### Flashing — 0AC3 / 0AE3–0AE9

4DC8 is compared with 0 every frame and reloaded with `#0E`
(`FRIGHT_FLASH_RELOAD`) on a frame that reads 0, so a toggle is offered on the 1st, 15th, 29th …
frame of the period: **every 14 frames, counted from the energizer**, not from the end of it
(*Dossier*: "the ghosts change color every 14 game cycles"). A pen only actually changes while
4DCB sits under `#0100` raw (`FRIGHT_FLASH_START_RAW` — the last 128 frames), where 0B0C–0B1E flip
blue (11) ↔ white (12); 0AFE steps straight past a ghost whose flag is 0, which is why a
zero-fright round never draws blue. The blink window is therefore the **lesser** of 128 frames and
the whole period — rounds 9, 12, 13, 15, 16 and 18 start blinking the frame the energizer is eaten
— and a period that does not divide by 14 ends mid-segment (round 1 flashes 14, 14, 14, 14, 10).
0AEB–0AF7 arms and clears ch2 bit 7 while flashing (the "time's up" chirp).

White-flash counts are **derived from that rule**, not tabulated: `levels.fright_flashes` =
ceil(toggles ÷ 2) reproduces *FAQ1298*'s counts for rounds 1–18 (5,5,5,5,5,5,5,5,3,5,5,3,3,5,3,3,0,3)
exactly, so rounds 19+ need no extrapolation.

### Frightened ghosts

They steer to a random legal exit (no target) and ignore the red zones and the maze‑3 rule.
Ghosts in the house or walking home are affected by the flags exactly as the ROM
sets them; what makes them non-edible is their state, not any per-ghost immunity.

### Collisions — 171D / 1763–1788 / 1789–1803

`Game.check_collisions`: 1763–1772 name
the colliding ghost, **1773 reads that ghost's blue flag and Pac‑MAN dies when it is 0**, and
1776–1788 eat it instead — kill counter++, `set 3,(4EBC)`, board frozen while the value pops up
(`GHOST_EATEN_FREEZE_FRAMES = 60`, 200 → 400 → 800 → 1600). Neither 4DD0 nor the flag is cleared
by the eat — which is what lets 137B end the period once the last pair of eyes is home — so
`eat_ghost` clears neither. 1789–1803 is the second pass, armed only while 4DA6 ≠ 0: it tests every
**alive** ghost within ±4 px and ignores the flag entirely. Eyes (state 1) and ghosts still in the
house are skipped by both passes, which is our `deadly` skipping `eaten` and `entering`. Ms. Pac‑MAN
can never walk into the house, so the alive-ghost test covering house ghosts has no observable
consequence for her (see *Divergences* 2).

---

## Speeds  **[V]**

Arcade speed is a **16-frame pattern of "how many 1‑pixel steps to take this frame"**, rotated
by one bit each frame (*ROM table notes*; `ref` uses the same model). 100% = **1.25 px/frame
= 75 px/s = 9.375 tiles/s**. Level bands select the pattern table: `speed_band(level)` =
1 (round 1), 2 (rounds 2–4), 5 (rounds 5–20), 21 (rounds 21+).

| Band | pacman | ghost | pacman_fright | ghost_fright | ghost_tunnel | elroy1 | elroy2 |
|---|---|---|---|---|---|---|---|
| 1 | `1111111111111111` | `0111111111111111` | `1111211111112111` | `0110110101101101` | `0101010101010101` | `1111111111111111` | `1111111121111111` |
| 2 | `1111211111112111` | `1111111121111111` | `1111211112111121` | `0110110110110111` | `0110101011010101` | `1111211111112111` | `1111211112111121` |
| 5 | `1121112111211121` | `1111211112111121` | `1121112111211121` | `0111011101110111` | `0110110101101101` | `1121112111211121` | `1121121121121121` |
| 21 | `1111211111112111` | `1111211112111121` | `000…0` (n/a) | `000…0` (n/a) | `0110110101101101` | `1121112111211121` | `1121121121121121` |

Each pattern's steps/16 are the *Dossier* Table A.1 percentage of the 1.25 px/frame base,
asserted character-by-character in `tests/test_speeds.py::SpeedModel`:

| Band | Pac‑MAN | Ghost | Pac‑MAN frightened | Ghost frightened | Ghost tunnel | Elroy 1 | Elroy 2 |
|---|---|---|---|---|---|---|---|
| 1 | 80% | 75% | 90% | 50% | 40% | 80% | 85% |
| 2 | 90% | 85% | 95% | 55% | 45% | 90% | 95% |
| 5 | 100% | 95% | 100% | 60% | 50% | 100% | 105% |
| 21 | 90% | 95% | — | — | 50% | 100% | 105% |

**"Pac‑MAN Dots Speed" is not a pattern** — the Dossier's ~71%/~79%/~87% column is what the
1-frame-per-dot eating drag produces when walking a dotted corridor
(`tests/test_speeds.py::…derives_the_documented_dot_speed_reduction`). Never add a second
slowdown.

Other speeds:

- **Eyes and `entering` ghosts: 2 px/frame flat** (`EYES_STEPS_PER_FRAME = 2`).
- **House pacing/leaving: band‑1 `ghost_tunnel` pattern** (0.5 px/frame), any round.
- Ghost tunnel slowdown on rounds 1–3 only, and only where the ROM painted colour bit 6 — mazes
  1–2, never mazes 3–4 (see *Tunnels*, "The slowdown is painted cell by cell").

---

## Cruise Elroy  **[R]**

Blinky speeds up twice per round as pellets run out; while Elroy is active he **ignores
scatter and keeps chasing** (*Dossier*). Thresholds are in **pellets remaining for this
maze** (`ELROY_DOTS_LEFT[stage][min(level,21) − 1]`, converted by
`elroy_dots_eaten_limit = total_pellets − dots_left`, so it adapts to each maze's own 224…244
pellet total).

| Round | 1st trigger (left) | 1st speed | 2nd trigger (left) | 2nd speed |
|---|---|---|---|---|
| 1 | 20 | 80% | 10 | 85% |
| 2 | 30 | 90% | 15 | 95% |
| 3–5 | 40 | 90% | 20 | 95% |
| 6–8 | 50 | 100% | 25 | 105% |
| 9–11 | 60 | 100% | 30 | 105% |
| **12–14** | **70** | 100% | 40 | 105% |
| 15–18 | 100 | 100% | 50 | 105% |
| 19+ | 120 | 100% | 60 | 105% |

> **Rounds 12–14: 70, not the Dossier's 80.** The *Dossier* table says 80; the ROM's own level
> configuration is an index 0…7 into an 8-entry "pills remaining difficulty" table
> (*ROM table notes*), and the values implied by accurate ports are 20, 30, 40, 50, 60, **70**,
> 100, 120 (*masonicGIT*, carried by calvinjc/pacman_AI). We keep 70 and record the conflict.
> The "dots remaining" figures count **all pellets including the 4 energizers** — the Dossier's
> own glossary defines "dots" as the 244 objects in the maze.

**`wait_for_clyde` / Elroy after a death** **[V]**: when a life is lost, Elroy is suspended
until Sue stops pacing in the house and starts to leave, then normal behaviour resumes
regardless of dot count (*Dossier*; `Game.update_elroy`,
`tests/test_ghosts.py::CruiseElroy.test_elroy_stays_off_until_sue_has_left_the_house_after_a_death`).
Being eaten also clears Elroy (`eat_ghost` sets `elroy = 0`).

---

## Scoring, lives, HUD  **[V]**

| Event | Points |
|---|---|
| Dot | 10 |
| Energizer | 50 |
| Ghosts, one energizer | **200 → 400 → 800 → 1600** (`GHOST_CHAIN`) |
| Fruit | 100 … 5000 (see *Fruit*) |
| Extra life | at **10,000** (`EXTRA_LIFE_SCORE`), awarded once per game |

- The ghost chain resets at each energizer; all four ghosts on one energizer = 3000.
- A game starts with **3 lives**; the 10,000-point life **adds** one. `MAX_LIVES_DISPLAYED = 5`
  caps what the HUD can show.
- `high_score` starts at **10,000** (`DEFAULT_HIGH_SCORE`, the arcade's power-on high score)
  and follows the current score while it is higher. **[T]**
- The arcade keeps two score registers; `Game.score2` mirrors it and resets each round.

**Life cycle** **[V with [F] timings]**: touching a deadly ghost → `dying` for
`DEATH_FREEZE_FRAMES = 120` (2 s, our stand-in for the death animation) → lives −1 → if
lives remain the round restarts with **the pellets surviving**, actors back at their starts,
the phase timer and fright reset, `frame` and the RNG reset, immunity cleared, the fruit
removed, `global_release_active = True` and `wait_for_clyde = True`. No lives left →
`game_over`.

`ready` state: **2 s** ("READY!") at the start of every round and every life. Clearing all
pellets → `level_clear` held for `LEVEL_CLEAR_FREEZE_FRAMES = 120` frames.

### Text & HUD

**HUD layout** (`render/draw.py::draw_hud`) **[C for every position, F for the blink period]**:

The arcade lays its text out in **8 px character slots**, and every `C.HUD_*` constant is a slot
index (`x = slot × 8`), with each `*_INK_Y` the top row of the 7-row glyph box in **screen** pixels.
All of them were decoded tile by tile off the captures.

| Item | Slots / ink |
|---|---|
| `1UP` | tiles 3–5 (x24–47), ink row 0 (`HUD_LABEL_INK_Y = 0`) |
| `HIGH SCORE` | one 10-slot string, tiles 9–18 (x72–151) — exactly centred on the board |
| `2UP` | tiles 22–24 (x176–199) — printed only by a 2-player game, so never during play; both attract pages do print it |
| player score | right-aligned, ends on tile 6 (right edge x56), ink row 9 (`HUD_SCORE_INK_Y = 9`) |
| high score | right-aligned, ends on tile 16 (x136), ink row 9 |
| `CREDIT n` | label tiles 2–7 (x16–63), digit tile 10 (x80), ink y280 (`HUD_CREDIT_INK_Y`) |
| spare lives | 16 px cells from `LIFE_CELL_X0 = 16` (tile 2), `lives − 1` icons |
| fruit history | 16 px cells, tiles 12–18 (x96..207), anchored on the last cell x192 |
| `READY!` / `GAME  OVER` | ink top y160 (`MSG_INK_Y`); READY! on tiles 11–16 (x88–135) in YELLOW, `GAME  OVER` — spelled with **two spaces** — on tiles 9–18 (x72–151) in RED, i.e. directly under `HIGH SCORE` |

- Scores **right-align** to their slot; they do not start at one. `1UP` is the only label the arcade
  flashes on and off during play (`HUD_1UP_BLINK_FRAMES = 32` — the *period* is ours **[F]**, the
  fact that it flashes is not).
- **The arcade prints no level number anywhere.** No capture shows one, so `draw_hud` prints none;
  the `LEVEL n` readout some write-ups draw is not in the game.
- `CREDIT n` is measured **present at game over and on the attract pages, absent from every frame of
  play**. `STARTING_CREDITS = 1` is ours **[F]** — no coin slot is modelled.
- Spare lives are `lives − 1` icons (the arcade's readout of lives *beyond* the one in play), each one
  the arcade's own Ms. Pac‑MAN life sprite, facing right with the mouth nearly shut; only
  `MAX_LIVES_DISPLAYED = 5` of them can be shown.
- **The fruit row grows leftwards**: one icon per round played, each round's own fruit, the *first*
  round sitting at the right end of the row (x192) and each newer round one cell to its left, so
  round 1 → cherry on x192 … round 7 → banana on x96, seven rounds fill the row exactly, and older
  rounds fall off the left end. (`FRUIT_CELL_X0 = 96`, `FRUIT_HISTORY_LAST_CELL = 6`.)

**The two board messages, stroke by stroke** **[C]**. Only two play frames carry text rather than
sprites on the board: `a18` (maze 1, `READY!`) and `a29` (maze 4, `GAME  OVER`) — and a29 has no
actor on its board at all. Each message occupies **seven inked rows**, screen rows **160..166**
(`MSG_INK_Y = 160`): the 8×7 glyph box starts one row below the slot it sits in, so the last row of
every character is blank. `READY!` is 154 px in YELLOW spanning x89..134; `GAME  OVER` — with **two
spaces** — is 235 px in RED spanning x73..151, i.e. directly under `HIGH SCORE`. The strict runs are
never merged, so every stroke of every glyph is pinned (`tools/probes/textcheck.py` prints them, and
`TEXT` in `tests/test_wall_art_captures.py` freezes them):

```
READY!      160  89-94 98-103 107-109 113-117 122-123 126-127 132-134
            161  89-90 94-95 98-99 106-107 109-110 113-114 117-118 122-123 126-127 132-134
            162  89-90 94-95 98-99 105-106 110-111 113-114 118-119 122-123 126-127 131-133
            163  89-90 93-95 98-102 105-106 110-111 113-114 118-119 123-126 131-132
            164  89-93 98-99 105-111 113-114 118-119 124-125 131-131
            165  89-90 92-94 98-99 105-106 110-111 113-114 117-118 124-125
            166  89-90 93-95 98-103 105-106 110-111 113-117 124-125 130-130
GAME  OVER  160  75-79 83-85 89-90 94-95 98-103 122-126 129-130 134-135 138-143 145-150
            161  74-75 82-83 85-86 89-91 93-95 98-99 121-122 126-127 129-130 134-135 138-139 145-146 150-151
            162  73-74 81-82 86-87 89-95 98-99 121-122 126-127 129-130 134-135 138-139 145-146 150-151
            163  73-74 77-79 81-82 86-87 89-95 98-102 121-122 126-127 129-131 133-135 138-142 145-146 149-151
            164  73-74 78-79 81-87 89-90 92-92 94-95 98-99 121-122 126-127 130-134 138-139 145-149
            165  74-75 78-79 81-82 86-87 89-90 94-95 98-99 121-122 126-127 131-133 138-139 145-146 148-150
            166  75-79 81-82 86-87 89-90 94-95 98-103 122-126 132-132 138-143 145-146 149-151
```

Two cautions, both of which the test states out loud. A capture is not a clean room: maze 1's wall
stroke *is* the `GAME  OVER` red, and a18 carries 86 further YELLOW pixels on the board (Ms. Pac‑MAN
at her start, x106..117 rows 206..218) plus a yellow life icon in the bottom band — so a pen total
can only be claimed on **our own** message layer, which is where 154 / 235 are measured
(`MessageGlyphs`, 3 tests: capture rows vs this table, our rows vs this table, our pen totals and
boxes). `render/font8.py` is the glyph set that produces them.

---

## Fruit  **[V] with one [T] conflict**

Ms. Pac‑MAN's fruit **moves**: it enters through a tunnel mouth, laps once around the ghost
house ("pen path"), then leaves through a tunnel — the exit is chosen at random, not the
matching entrance (*Fandom*, *StrategyWiki*).

| Round | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8+ |
|---|---|---|---|---|---|---|---|---|
| Fruit | cherry | strawberry | orange | pretzel | apple | pear | banana | **random of the seven** |
| Points | 100 | 200 | 500 | 700 | 1000 | 2000 | 5000 | 100…5000 |

(`FRUITS`, `FRUIT_RANDOM_FROM_LEVEL = 8` — *Fandom*, *StrategyWiki*, *FAQ1298*.) **[V]**
Note "orange" is called *peach* in some sources; the value 500 is what matters.

**Two fruits per round**, summoned when dots eaten reach **64** and **176**
(`DOT_LIMITS_FOR_FRUIT`) **[T]**.

> **Conflict on record:** *FAQ1298* says the second fruit appears "when there are **66 dots
> left**", i.e. 174 eaten on the 240-dot maze. We use 176 eaten (48 left on maze 1) because
> that is the pair used by the accuracy-focused ports and it is what our round tests pin. Keep
> the second threshold in mind as unverified.

**Rounds 1–7 use the same symbol for both fruits. From round 8 the two fruits are drawn
independently at random**, so a round can show e.g. an orange and a banana (*Fandom*) **[V]**;
`Fruit.pending` holds this round's two draws, seeded per round by `Rng.fork(level)` so a
given round always draws the same pair (`tests/test_game_flow.py::Fruit`).

Routes and timing **[R]**: each route character in `mazes/mazeN.json` (`fruit_entrances[].path`,
`pen_path`, `fruit_exits[]`) is an **8‑pixel** move spread over **16 frames** with the arcade's
overshoot-and-settle wobble (`FRUIT_BOUNCE_FRAMES`, net movement exactly 8 px), so the fruit
travels at **0.5 px/frame = 3.75 tiles/s**. A fruit is on screen exactly as long as its route
takes: 18.1–25.9 s on maze 1, 17.6–29.6 s on maze 2, 22.4–26.4 s on maze 3, 18.7–26.4 s on
maze 4 (min/max over that maze's entrance×exit combinations). Fruit never enters the ghost
house or crosses the door; the lap runs along the corridors just above (row 11) and just
below (row 17) it. Eaten when Ms. Pac‑MAN's centre is within half a tile of it (a *feel*
rule **[F]**); awards its value and a 60-frame popup.

**The pear looks different on the board than in the history row.** Six of the seven fruits are drawn
with one palette in both places; the walking pear is drawn with DEEP_PEACH / PEACH where its
bottom-band icon uses ARC_WHITE / TEAL — six pixels, measured **[C]**. See *Fruit & life sprites*.

---

## Levels, acts, maze rotation, intermissions  **[V]**

| Rounds | Act | Maze | Length |
|---|---|---|---|
| 1–2 | 1 | 1 (pink) | 2 |
| 3–5 | 2 | 2 (light blue) | 3 |
| 6–9 | 3 | 3 (brown) | 4 |
| 10–13 | 4 | 4 (dark blue) | 4 |
| 14–17, 22–25, … | 5, 7, … | 3 | 4 |
| 18–21, 26–29, … | 6, 8, … | 4 | 4 |

`levels.act_for_level` / `levels.maze_for_level`; asserted by
`tests/test_game_flow.py::ActsAndMazes.test_act_boundaries` and `…test_maze_assignment`.
"The pink, light blue, and dark blue mazes have two sets of warp tunnels, as opposed to only
one in the original maze" — maze 3 is the single-tunnel map (*Wiki*, *arcade description*) **[V]**.

**Intermissions** (the arcade's "coffee breaks") **[V]** — the *arcade description* (identical
in arcade-history, arcadeitalia, gamesdatabase and ExoticA) and *StrategyWiki* agree exactly:

| Clearing round | Intermission |
|---|---|
| 2 | **Act I — "THE MEET"** |
| 5 | **Act II — "THE CHASE"** |
| 9, 13, 17 | **Act III — "JUNIOR"** (repeats) |
| 18 and later | **none at all** |

So an intermission is *not* the same thing as an act boundary: rounds 21, 25 … are act
boundaries with **no cutscene**, while the maze rotation keeps alternating every four rounds.
Encoded in `C.INTERMISSIONS = {2:1, 5:2, 9:3, 13:3, 17:3}` + `levels.intermission_for_level`;
asserted by `test_intermissions_play_after_rounds_2_5_9_13_and_17_only`,
`test_mazes_keep_rotating_after_the_intermissions_stop` and
`test_clearing_round_17_runs_act_iii_then_round_18_with_no_cutscene`.

`Game.cutscene_act` is therefore the **intermission index (1/2/3)**, not the level's act.
Intermission length `CUTSCENE_FRAMES = 8 s`, skippable with ENTER/SPACE (the skip affordance and
the `PRESS ENTER TO SKIP` legend are ours **[F]**). The *art* is not a placeholder: Acts I and III
are measured off arcade captures bitmap for bitmap and reproduced with zero disagreeing pixels, and
the intermissions use the ordinary play sprites at their ordinary size
(`CUTSCENE_SPRITE_SCALE = 1.0`) — see *Cutscene art measured from captures*. Act II is the one act
with **no capture at any resolution**, so its geometry (`CUTSCENE2_ROW`, `CUTSCENE2_GAP`) stays
**[F]**, as do the clapperboard design, the crash burst and the heart.

Level advance: score, lives and high score carry over; pellets, actors, phase timer, fright,
house counters and fruit reset; the new round's tables apply.

---

## Cutscene art measured from captures  **[C]**

The intermissions are the strictest gate in the project. Two frames of them survive as clean arcade
captures — actually captures of the **attract mode's demo replay** of each act — decoded to the
arcade's native 224×288:

| Capture | Act | Attract frame | Frames into the act | Capture ink | Our ink | Missing / extra / wrong pen |
|---|---|---|---|---|---|---|
| `docs/captures/a24.png` | I "THEY MEET" | 870 | `CUTSCENE1_MEASURE_FRAME = 270` | 699 (6 clusters) | 699 | **0 / 0 / 0** |
| `docs/captures/a30.png` | III "JUNIOR" | 1859 | `CUTSCENE3_MEASURE_FRAME = 299` | 982 (12 clusters) | 982 | **0 / 0 / 0** |

Re-run the gates from the repo root:
`/Users/TheIdeal/anaconda3/bin/python3 tools/probes/csdiff.py docs/captures/a24.png 1 270` and
`… tools/probes/csdiff.py docs/captures/a30.png 3 299`. The rendered page is the **attract demo page**
(`Renderer.draw_attract_demo` = `draw_act` + the fruit row), which is what the captures show: no maze,
no HUD text at all (measured ink in the 3-row HUD band = **0**), and the fruit history of the round the
act follows — 162 px of fruit on the Act I page (2 icons, round 2) and 600 px on the Act III page
(7 icons, rounds 1–7).

`tests/test_cutscene_captures.py::MeasuredCutsceneFrames` (9 tests) carries the decoded bitmaps and
asserts `test_the_measured_frame_is_the_only_frame_that_matches`: a frame either side of the measured
one must **not** match. The choreography is therefore anchored to one measured instant and
extrapolated around it at exactly 1 px/frame.

**Act I, frame 270** — four actors on screen at once, in two rows:

| Actor | Ink box | Facing | Skirt | Centre |
|---|---|---|---|---|
| Inky | x74–87, y93–106 (14×14) | RIGHT | 0 | (81, 100) |
| Pac‑MAN | x115–126, y93–105 (12×13) | RIGHT | — | (121, 99) |
| Ms. Pac‑MAN | x95–107, y173–186 (13×14) | LEFT | — | (101, 180) |
| Pinky | x140–153, y173–186 (14×14) | LEFT | 1 | (147, 180) |

Inky chases Pac‑MAN along the upper row, Pinky chases Ms. Pac‑MAN along the lower one — exactly the
*arcade description* ("PacMan runs across the top of the screen being chased by Inky, and Ms. PacMan is
being chased by Pinky on the bottom of the screen"). The rows are symmetric about the board's middle
row (140 − 100 = 180 − 140 = 40) and the chasers trail by 40 and 46 px. Pac‑MAN's row is 1 px higher
than Inky's **only** because his bitmap is 13 rows against her 14: the two ink boxes share their top
row, 93. `CUTSCENE1_GHOST_SKIRTS = {'inky': 0, 'pinky': 1}` is measured at this frame, and a cutscene
skirt uses `t // C.GHOST_SKIRT_FRAMES + offset` — never `pixelart.GHOST_SKIRT_PHASES`, which is an
attract-*title* measurement.

**Act III, frame 299** — the stork's ink box is x108–137, y104–113: a 30×10 bitmap of 127 pixels
(118 ARC_WHITE + 8 YELLOW + 1 BLANKET_BLUE) whose beak points LEFT, wing swept back, so it flies
right→left; anchor `STORK_ANCHOR = (−15, −5)`. The bundle is x133–139, y141–148: 7×8, 34 BLANKET_BLUE
+ 2 ARC_WHITE; `BUNDLE_ANCHOR = (−3, −4)`. Because the bundle is 13 px to the **right** of a bird that
flies left, it has already been let go, and it falls straight down the column it was released in.
The couple sits bottom-left at (31, 207) and (48, 208), both facing RIGHT — watching the bundle fall
90 px in front of them.

> **Anchor gotcha.** `pixelart._anchored` measures an actor's anchor off the **yellow** ink box (12 wide
> × 13 tall in every facing), not off the whole bitmap, so her *body* — not the bow sticking out of it —
> lands on the position the game computed. The stork and the bundle follow the same convention: their
> anchors put the middle of the measured ink box on the actor's position.

> **Choreography is not a bug list.** Keyframe windows are half-open, so at the crash frame 341 Ms.
> Pac‑MAN is legitimately mid-climb at (83, 127) while Pac‑MAN already stands on
> `CUTSCENE1_DODGE_ROW = 79`. That is the measured beat, not an error to smooth away.

**Corroborated at three pixel grids.** Both instants survive in two *other* captures each, grabbed by a
different route and stored at a different size: Act I as `docs/captures/a8.png` (241×310) and
`a40.png` (121×155), Act III as `a14.png` (241×310) and `a46.png` (121×155). None is native, so none
can be matched pen for pen; what they do is confirm the geometry from the outside — **every ink cluster
in each one lands on the cluster our renderer paints, in the same place, within 1 px**, and the cluster
*count* is right too. The single expected disagreement is the pretzel icon, whose two clusters merge
into one at both non-native scales; the test data declares those merged clusters out loud instead of
hiding them. Encoded in `tests/test_capture_corroboration.py::CrossResolutionCaptures` (6 tests),
measured with `tools/probes/crossres.py` and `tools/probes/thumbnail_match.py`.

---

## Attract mode  **[C] for content, [F] for the rotation**

Attract mode is **front-end only**: `main.py` counts an attract clock and passes it as
`Renderer.draw(..., attract_frame=...)` until the first key, and `core/game.py` is never ticked — and
so never sees any of this — before that key. `render/attract.py` draws the pages.

**The rotation** (`C.ATTRACT_PAGES`, **[F]**): title 300 frames · instructions 300 · Act I 480 ·
Act II 480 · Act III 480 = `ATTRACT_PAGE_FRAMES = 1860`. The page *order* and *lengths* are ours; what
the captures prove is each page's **content**. Attract pages sit on a plain black board — rows 24..271
of both lettering captures carry no maze, no pellets and no actors — so an attract frame must not blit
the wall art or the pellets, and must not print `PRESS ENTER`.

**Title page** (native capture `docs/captures/a22.png`, attract frame 64 → box phase 8):

| Element | Measured |
|---|---|
| `"MS PAC‑MAN”` | PEACH, slot 10, ink x82–174 rows 56–62 — the title really is quoted, and the ROM closes it with the mirrored quote glyph |
| `STARRING` | ARC_WHITE, slot 10, ink y104, 228 px |
| `MS PAC‑MAN` | YELLOW, slot 10, ink y128, 250 px |
| dashed box | ink x60–193, rows 88–149: 2×2 dashes on a 4 px pitch, `BOX_LEFT_X = 60`, `BOX_TOP_Y = 88`, `BOX_RIGHT_X = 192`, `BOX_BOTTOM_Y = 148` |
| four ghosts | ink x41–54, 14 rows tall, tops y86 / y102 / y117 / y133 (blinky, pinky, inky, sue), all facing **UP**: 126 body px each, 128 for pinky, plus 24 ARC_WHITE eye px and 8 FRIGHT_BLUE pupils |
| Ms. Pac‑MAN | ink x120–132, rows 157–170: 86 YELLOW + 20 RED + 3 FRIGHT_BLUE, LEFT-facing, drawn **static** — the capture proves this frame, and a mouth cycle here would be invented |
| HUD | `1UP` + `HIGH SCORE` + `2UP` + a score printed as `00` = **459 white px** in rows 0–20 (76 + 248 + 87 + 48); nothing at all under `HIGH SCORE`; **no life icons** |
| bottom band | `CREDIT 0`, then the red `© MIDWAY MFG CO` (slot 11, y232) / `1980/1981` (slot 14, y248) and the Midway "M" logo at (48, 224), 32×32 = 260 blue + 260 red + 216 white px |

Total ink **3790**, pen census RED 1311 · ARC_WHITE 1194 · PEACH 400 · YELLOW 336 · FRIGHT_BLUE 295 ·
pink 128 · cyan 126. `tools/probes/verify_attract.py docs/captures/a22.png 64 --credits 0` →
3790 / 3790, **0 missing, 0 extra, 0 wrong pen**.

**Instructions page** (native capture `docs/captures/a20.png`, attract frame 300): `PUSH START BUTTON`
PEACH slot 6 y120, `1 PLAYER ONLY` PEACH slot 8 y136, then `ADDITIONAL [life icon] AT 10000 pts` all in
DEEP_PEACH — `ADDITIONAL` at slot 2 y192, the arcade's own Ms. Pac‑MAN life sprite at (104, 184), `AT`
at slot 16 y192, `10000` right-aligned on tile 23 (ink x154–191) and `pts` in the 5-row small font at
x200–216 rows 194–198. Same HUD and band, but `CREDIT 1`. Total ink **3168**, pen census ARC_WHITE 845 ·
RED 821 · PEACH 689 · DEEP_PEACH 464 · FRIGHT_BLUE 263 · YELLOW 86.
`tools/probes/verify_attract.py docs/captures/a20.png 300 --credits 1` → **0 / 0 / 0**.

Both pages are cross-checked against the 241×310 analogues (`docs/captures/a6.png` = title,
`a4.png` = instructions) as **ink row runs** — `tools/probes/rows2.py docs/captures/a6.png title 8 0`,
`… docs/captures/a4.png instructions 0 1`. The check runs **both ways at a 1 px bleed margin**: every
run the camera saw lands on a run we paint (top row, bottom row and x extent each within 1 px of the
union of our runs inside it), and every run we paint lands inside a run the camera saw. The analogue
source merges the HUD's two text rows into a single run, which is expected and allowed.
`tests/test_capture_corroboration.py::AttractLetteringCaptures` (8 tests) pins those runs, both native
ink totals, the empty row bands that prove the lettering sits on a plain black board, the fact that the
arcade has **two** lettering pages rather than one (the title frame has ink at rows 56–62 where the
instructions frame is blank, and vice versa at 185–199), and the conveyor phase.

**The dashed box conveyor.** Dashes are 2×2 px on a 4 px pitch, pen RED, and three borders carry them:
the top row spans the full width (34 dashes, x60 → x192, so the ring's first dash is the box's top-left
corner and its 34th the top-right), the right column holds 14 dashes *between* the corners (y92…y144),
and the bottom row spans the full width again. Together they march clockwise as a single **82-dash
ring** (`attract.BOX_RING == 82`). The **left border is solid red in every capture**: its 14 dashes are
drawn, but they are not part of the ring and never carry the travelling white dash.

A dash is ARC_WHITE when `(ring − phase) % 16 == 0` — one white dash every 16 dashes — which is why every
title frame shows exactly **five** white dashes on an 82-dash ring. Note what the two constants mean:
`C.ATTRACT_BOX_WHITE_DASHES = 16` is the white **period**, not a dash count.

- The period is **measured**, not chosen: a ring of 82 showing five evenly spaced whites 16 dashes apart
  is what the native frame shows, and no other period reproduces it.
- `C.ATTRACT_BOX_DASH_FRAMES = 8` is the **speed** — one 4 px dash every 8 frames — and it is **[F]**:
  the measured constraints are that the march happens at all (the two title captures sit four dashes
  apart) and that the native frame is at phase 8; how fast the conveyor runs between them is ours.
- The **phase is measured**. At phase 8 the capture's five ARC_WHITE dashes sit at (92, 88), (156, 88),
  (192, 116), (96, 148), (160, 148) and all **96 of 96** dash positions agree with the capture's pens;
  every other phase of 0..15 clashes at ten of them (`tools/probes/titlepens.py docs/captures/a22.png 0`,
  `… whitedashes.py docs/captures/a22.png`). The ink-only sweep additionally rules out phases 0–7,
  because the render→capture ink match is 100 % only for phases 8–15 — which also fixes the direction of
  the ghost bob described below.
- There is only **one** native title frame, so the conveyor's *phase* is measured and its *direction*
  is not; and the 241×310 analogue `a6.png` cannot resolve individual 2×2 dash pens (it clashes at every
  phase, fewest at 8) — it corroborates geometry only.

**Ghost bob.** The two title captures put inky and sue exactly 1 px lower in the later one (117/133 →
118/134) while blinky and pinky hold 86 and 102, with the bitmap itself unchanged. Two frames cannot
give a cycle, so the cycle is **[F]**, tied to the measured dash march: half of every 16-dash march sits
1 px lower (`attract.ghost_bob`), which reproduces both frames.

**Demo pages** replay the three acts with `C.ATTRACT_DEMO_LEVELS = {'act1': 2, 'act2': 5, 'act3': 7}`
so each one's fruit row reproduces the capture's; they print **no HUD text whatsoever** and only the
fruit row.

---

## Sound  **[R]** for the ROM's data and the chip's rules, **[F]** only for the DAC

Nothing you hear is a sample and nothing was chosen by ear. `core/soundrom.py` holds the arcade's
own sound bytes, `core/wsg.py` models the NAMCO 3-voice waveform chip **and** Ms. Pac‑MAN's VBLANK
sound handlers routine by routine, and `core/audio.py` runs one of those frames per arcade frame,
resamples it and applies the master volume. **There is no audio file anywhere in this project, and
no frequency, waveform, duration or interval was picked by us.** `tests/test_sound.py` (95 tests)
derives every number below from the ROM byte or the chip formula that produces it; none of it is
asserted against a recording.

### The chip  **[V]**

NAMCO 3‑voice waveform generator — PROM wavetable, the Pac‑MAN / Pengo / Galaga family. *MAME*
models it as `namco_wsg_device` and the drivers that use it configure the clock as
`MASTER_CLOCK/6/32`, commented `// 96 KHz` (`src/devices/sound/namco.cpp`, `rallyx.cpp`).
Alessandro Scotti's hardware write‑up says the same thing more plainly: "the chip itself is clocked
at 96 KHz, which is the main CPU clock (3.072 MHz) divided by 32".

| | |
|---|---|
| chip clock | 18.432 MHz ÷ 6 ÷ 32 = **96 kHz** — the Z80 clock ÷ 32 |
| clocks per arcade frame | 96 000 ÷ 60 = **1600** |
| phase counter | 20 bits per voice, `counter += frequency` once per chip clock |
| waveform ROM | 8 waveforms × 32 four‑bit samples in PROM **82s126.1m** — CRC32 `a9cc86bf`, SHA1 `bbcec057…`, byte‑identical to Pac‑MAN's (the twin PROM `82s126.3m` is not audio) |
| PROM index | the counter's 5 most significant bits: `(counter >> 15) & 31` at 96 kHz |
| one sample | `(PROM[n] & 0x0F) − 8`, i.e. −8 … +7 |
| one voice | `sample × volume`, volume 0 … 15 |
| the mix | the three voices summed at unity gain, **no filter and no DC removal**; a voice whose volume is 0 is never advanced |
| full scale | 3 × 8 × 15 = **±360** raw |
| pitch | `freq20 × 96000 ÷ 2²⁰` = `freq20 × 0.09155` Hz |

**The chip's own DC offset is kept on purpose.** Waveforms 0–3 average −1 and waveforms 4–7 average
−0.5, and neither the hardware nor *MAME* removes it, so the mix idles slightly negative here exactly
as it does on the board (`ChipOutput.test_there_is_no_dc_block_so_the_roms_own_offset_survives`).
Waveforms 0–3 also top out at +6 and never reach +7.

**Ours** **[F]**: *MAME* oversamples this chip at 192 kHz with a 15‑bit fractional counter step
(`INTERNAL_RATE = 192000`, `m_f_fracbits = clock_multiple + 15`). Running the counter at 96 kHz and
taking `(counter >> 15)` walks the same 32 samples for half the work.

### The latch: how the ROM drives the chip  **[R]**

gamedocs:798‑815 names the 16 output bytes, and the comment above them is the whole contract —
*"these 16 values are copied to the hardware every vblank interrupt"*: the `ldir` at 009D‑00A6
writes 4E8C‑4E9B to 5050‑505F.

| voice | frequency nibbles (RAM → register) | volume |
|---|---|---|
| 1 | `CH1_FREQ0-4` 4E8C‑4E90 → 0x10‑0x14 | `CH1_VOL` 4E91 → 0x15 |
| 2 | `CH2_FREQ1-4` 4E92‑4E95 → 0x16‑0x19 | `CH2_VOL` 4E96 → 0x1A |
| 3 | `CH3_FREQ1-4` 4E97‑4E9A → 0x1B‑0x1E | `CH3_VOL` 4E9B → 0x1F |

Waveform select is a separate port per voice — 0x05 / 0x0A / 0x0F (5045 / 504A / 504F) — and only
its low 3 bits are used. `pacman_sound_w` masks **every** write to one nibble, which is why a volume
byte of `0x1F` in RAM (the extra‑life record) arrives at the chip as 15.

**Voice 1 is not wired like voices 2 and 3.** It alone has a fifth nibble (`CH1_FREQ4`, register
0x14), and the ROM pins it to 0 every frame at 2D3F‑2D40. 2EE8‑2EFB packs the computed 16‑bit
frequency as `l`, `l>>4`, `h`, `h>>4`, so voice 1's four nibbles land on bits 0‑15 and voices 2–3's
land on bits 4‑19. **[V]** The same word written to voice 1 and voice 2 is therefore 16× apart, and
the ROM exploits that rather than fighting it — see *The READY! tune*.

### One arcade frame of sound  **[R]**

VBLANK at 018C opens with `call #01dc`, whose first act is `inc (hl)` on `SOUND_COUNTER` (4C84) —
the byte the volume slides read. After the coin and credits block come `call #2d0c` at 01B9
(**effects**, all three voices) and `call #2cc1` at 01BC (**songs**). Then 009D‑00A6 pushes the
latch out and 00A8‑00D2 chooses each voice's waveform: `W_SEL` while that voice's song mask is
non‑zero, otherwise the effect record's `E_TABLE0` (gamedocs:1190‑1226). Ms. Pac‑MAN's own patch
routes 2CC1 through the sprite handler at 9797, which re‑enters the song code at 2CC4 with
`HL = 9685`.

`process_effect` (2DEE‑2ECC), per voice:

- The mask is scanned **downwards from 0x80** (2E1B‑2E28): one record per voice per frame, and the
  **topmost armed bit wins**.
- A bit that is not the running one copies its 8‑byte record out of the table with `ldir`
  (2E42‑2E45) and starts from its own bytes.
- When a record's last cycle ends it clears its own mask bit and jumps back to 2DEE (2E7E‑2E86), so
  the next armed bit starts **on the same frame** — consecutive sounds have no gap between them.
- A voice with nothing to play zeroes its four nibbles and its volume (2DF4‑2E1A): sounds end at 0,
  not at a stale pitch.
- 2D3F‑2D40 zeroes `CH1_FREQ4` between the effect handler and the song handler.

`process_wave` (2CC4‑2D0B) writes its own volume into the same slot, but the store happens only
while `W_NUM != 0`: **a song takes that voice's volume away from the effect while it plays**, and
the effect's pitch keeps being computed underneath it.

### Effect records  **[R]**

`EFFECT_TABLE_1` / `_2` / `_3` at `3B30` / `3B40` / `3B80` (gamedocs:820‑822), 8 bytes per record,
copied into 4E9F‑4EAB the first time a bit is seen. All arithmetic is 8‑bit Z80 `add`, so `0xFE` in
a delta byte is −2 and `0x8B` is −117 by wrapping.

| ix | ROM name | meaning (address) |
|---|---|---|
| +3 | `E_TABLE0` | bits 4‑6 = shift count: `freq = base × 2^n` (2ED9‑2EE6) |
| +4 | `E_TABLE1` | running base frequency; `+ E_TABLE4` at each cycle (2EAD‑2EB6) |
| +5 | `E_TABLE2` | delta added to the base **every frame**, 8‑bit wrap (2ECD‑2ED3) — the warble |
| +6 | `E_TABLE3` | low 7 bits = cycle length in frames; bit 7 = negate `E_TABLE2` and flip direction every cycle (2E91‑2EA9) |
| +7 | `E_TABLE4` | base increment per cycle |
| +8 | `E_TABLE5` | cycles to run; **0 = forever** |
| +9 | `E_TABLE6` | volume byte: low nibble = volume, high nibble = slide kind; when bit 3 is set the ROM never loads it (2E63‑2E6A, 2EC3‑2EC8) |
| +10 | `E_TABLE7` | volume byte increment per cycle |

| ch | bit | ROM | bytes | what those bytes produce |
|---|---|---|---|---|
| 1 | 0 | 3B30 | `73 20 00 0C 00 0A 1F 00` | **extra life** — 10 cycles × 12 frames of one 375.0 Hz note (`0x20 << 7`, voice 1 unscaled) with the volume falling 14→4 each cycle |
| 1 | 1 | 3B38 | `72 20 FB 87 00 02 0F 00` | **credit**, the ROM's coin test, never triggered here — 2 cycles of 7 frames, `E_TABLE3 & 0x80` reversing the sweep: 316.4 → 23.4 Hz then back to 433.6 Hz |
| 2 | 0‑4 | 3B40‑3B60 | see *The siren* | the five siren levels |
| 2 | 5 | 3B68 | `24 00 06 08 02 00 0A 00` | **frightened** — a low rising sweep 35.2 → 468.8 Hz every 8 frames at volume 10; `E_TABLE5 = 0`, so it only stops when `frightened_end()` (13D5) releases it |
| 2 | 6 | 3B70 | `36 07 87 6F 00 00 04 00` | **eyes walking home** — 111 frames at volume 4; `E_TABLE2 = 0x87` (−121) wraps the base every frame, which is the warble |
| 2 | 7 | 3B78 | `70 04 00 00 00 00 08 00` | **frightened flash tone** — a steady 750.0 Hz hum at volume 8 while the white/blue flash runs; `E_TABLE3 = 0` makes the `dec` wrap it to 255 frames |
| 3 | 0, 1 | 3B80, 3B88 | `1C 70 8B 08 00 01 06 00` | **waka** — 8 frames at volume 6. The two records are **byte‑identical**, so the A/B alternation is inaudible; the sound *is* the −117‑per‑frame base wrap: 735.4, 392.6, 49.8, 457.0, 114.3, 521.5, 178.7 Hz |
| 3 | 2 | 3B90 | `56 0C FF 8C 00 02 08 00` | **fruit eaten** — 2 cycles of 12 reversed frames: 515.6 Hz down to 46.9 and back up to 609.4, volume 8 |
| 3 | 3 | 3B98 | `56 00 02 0A 07 03 0C 00` | **ghost eaten** — 3 rising runs of 10 frames, each beginning 328.1 Hz higher than the last (`E_TABLE4 = 7`) |
| 3 | 4 | 3BA0 | `36 38 FE 12 F8 04 0F FC` | **death** — 4 cycles × 18 frames, each frame 23.4 Hz lower, volume 15 → 11 → 7 → 3 (`E_TABLE7 = 0xFC`): ≈1.2 s |
| 3 | 5 | 3BA8 | `22 01 01 06 00 01 07 00` | **fruit bounce** — 6 frames at volume 7, 11.7 → 35.2 Hz: the thump under a walking fruit |

Which event arms which bit. `AudioEngine`'s trigger methods are named after these ROM sites:

| ROM site | event | mask bit |
|---|---|---|
| 066D‑0670 | the READY! tune | `4ECC`/`4EDC` bit 0 |
| 3617‑361C | the round‑change tune — skipped in attract mode: *"no sounds during attract mode"* (gamedocs:10350) | `4ECC`/`4EDC` bit 1 |
| 0A2C‑0A38, 0A75‑0A78, 0A7D‑0A80 | level clear: `4EAC`/`4EBC` first, then both song masks | all |
| 0E6C‑0EAB | the siren, every play frame; 0E6C‑0E76 also mutes `4EAC` for the whole death animation | ch 2, bits 0‑4 |
| 1AC1 / 13D5 | energizer eaten on / frightened over off | ch 2 bit 5 |
| 128B / 1112 | any eaten ghost walking home on / off | ch 2 bit 6 |
| 0AEB / 0AF7 | frightened flash on / off | ch 2 bit 7 |
| 1A06‑1A18 | dot eaten, bit 0 and bit 1 alternating on the pill counter's parity | ch 3 bits 0, 1 |
| 19C8 / 8726 | fruit eaten / one 16‑frame step of a walking fruit | ch 3 bits 2, 5 |
| 1783 | frightened ghost eaten | ch 3 bit 3 |
| 12F9 | Pac‑MAN dying | ch 3 bit 4 |
| 2B3A / 02F7 | extra life / credit test | ch 1 bits 0, 1 |

### The siren  **[R]**

The siren is not a tempo: it is one of the five records at `3B40`‑`3B60`, re‑armed **every play
frame** from an absolute count of pills eaten (`4E0E`), tested biggest‑first with `cp` / `jr c`
(0E7C‑0EAC).

| pills eaten | bit | record | `E_TABLE1` | cycle | cycles |
|---|---|---|---|---|---|
| ≥ 228 | 4 | 3B60 | 0x04 | 12 frames | **6, then silence** |
| ≥ 212 | 3 | 3B58 | 0x03 | 11 frames | forever |
| ≥ 180 | 2 | 3B50 | 0x02 | 10 frames | forever |
| ≥ 116 | 1 | 3B48 | 0x01 | 9 frames | forever |
| else | 0 | 3B40 | 0x01 | 8 frames | forever |

Everything else is identical across the five (`E_TABLE2 = 6`, `E_TABLE0 = 0x59` → shift 5, volume 2),
so a level is only a different starting note and a different cycle length. The first note is
`(E_TABLE1 + E_TABLE2) << 5 << 4` → 328.1 Hz for levels 0 and 1. Level 0 sweeps to 2015.6 Hz in its
first cycle — 7 notes, because 2E6E decrements the duration *before* the cycle is re‑armed — and to
2296.9 Hz in every later cycle, then restarts: about 7½ sweeps a second. Changing level drops the
old bit and starts a fresh record, so what the player hears is the sweep, not a held note.

Two consequences of the thresholds being absolute counts. First, arming a siren bit clears the other
four but keeps bits 5‑7 — `ld b,#E0 / and (hl) / set n,a` at 0E7A — so the frightened, eyes and
flash tones survive a level change. Second, **a maze with fewer than 228 pills can never reach the
top level**: maze 1 has 224 and is used only on rounds 1–2, while mazes 2, 3 and 4 have 244, 242 and
238, so the top siren first becomes possible on round 3.

### Songs  **[R]**

Three 4‑pointer tables — `967D` (voice 2), `9685` (voice 1), `968D` (voice 3) — listed as *startup /
act 1 / act 2 / act 3* (gamedocs:13364‑13378). Which entry plays is decided at 364E‑366A: the
startup mask (bit 0) always uses entry 0, and the round‑change mask (bit 1) uses entry 1 when the
board byte `4E13` is 1, entry 2 when it is 4, and entry 3 otherwise. Board bytes 1, 4, 8, 12 and 16
are the five cut‑scene boards — rounds 2, 5, 9, 13 and 17 — so clearing round 2 starts Act I's tune
and Act III's covers the rest. **`4E13` is still the round being cleared when the tune is chosen**:
0A3B dispatches the cut scene from the byte as it stands, and 0A90‑0A93 increments it only when the
next board is about to be drawn.

Voice 3 never sings. All four of its pointers are `9796`, the byte after the last tune, which is
`0xFF`, so its song ends in the frame it starts.

**Stream format.** Bytes below `0xF0` are notes; the rest are control bytes dispatched through
`rst #20` at 2D84 with the return address pushed as 2D6C, so a whole `F1 F2 F3 F4` prefix *and* the
first note are consumed inside one frame.

| byte | handler | meaning |
|---|---|---|
| `00`‑`EF` | 2DA5 | a note: `>> 5` indexes `3BB0` (1, 2, 4 … 128 frames); bit 4 (`0x10`) adds one octave (2DDC‑2DE5); the low 4 bits index `3BB8`; low 5 bits 0 is a rest, which keeps the previous pitch and re‑arms the duration. `NOTE_FREQ_TABLE[0] = 0` is a *zero‑pitch* note — silence with a duration. `F4` with bit 3 set makes every following note silent (2DB0‑2DB9) |
| `F0` | 2F55 | jump the stream to an **absolute Z80 address**: the next two bytes *are* the new pointer |
| `F1` | 2F65 | waveform select |
| `F2` | 2F77 | octave add |
| `F3` | 2F89 | note volume |
| `F4` | 2F9B | volume slide kind |
| `F5`‑`FE` | 000C | no‑ops — the jump‑table entries are bare `ret`s (2F4A‑2F54) |
| `FF` | 2FAD‑2FB7 | end of song: clear the mask bit, jump to 2DF4 |

The pointer is incremented and stored *before* the byte is examined (2D72‑2D77), so after an `FF` it
sits one byte past the terminator and the hardware goes on fetching — but `W_NUM` is 0 by then, so
2CD4 skips the volume store and nothing is heard.

**Volume slides**, shared by songs and effects (2EFE‑2F54): kind 0 holds, kind 1 falls every frame,
kind 2 when `SOUND_COUNTER & 1 == 0`, kind 3 when `& 3 == 0`, kind 4 when `& 7 == 0`. The fall is
`and #0F / ret z / dec` (2F34‑2F38), so a held 0 is never decremented into 0xFF. Kinds 5‑15 are the
jump table's fallthrough: each is a bare `ret` that leaves A equal to the low byte of the table entry
itself (`0x4A`…`0x54`, an artefact of `rst #20` being wired to 0020‑0022), and that byte is what
reaches the volume latch, masked to `0x0A`…`0x04` by `pacman_sound_w`. Kept exactly as the ROM has
it.

**The tunes**, measured by running each stream through the engine's own `FF` handler:

| tune | voice 2 | voice 1 | frames | seconds |
|---|---|---|---|---|
| startup (**READY!**) | 9695 | 96B6 | 253 | 4.22 |
| act 1 | 96D6 | 9719 | 513 | 8.55 |
| act 2 | 3C58 | 3BD4 | 249 / 257 | 4.15 / 4.28 |
| act 3 | 974F | 9772 | 297 | 4.95 |

Act I's tune is 33 frames longer than `CUTSCENE_FRAMES = 480` and Act III's ends 183 frames before
its cut scene does; both are the ROM's lengths, not ours. Act 2's streams live in the block the
listing labels *act 2 song* — `3BD4`, `3BF3`, `3C58`, `3C95` — which is the same ROM block the
non‑Ms. Pac‑MAN build points its song tables at (`3BC8` / `3BCC` / `3BD0`, gamedocs:828‑831): Ms.
Pac‑MAN re‑uses Pac‑MAN's own tune data for THE CHASE and loops it with two `F0` jumps, to `3BFB`
and `3C9D`.

### The READY! tune — "the song at the start"  **[V]**

The listing gives it its own title card: *"MELODY = 0 / HARMONY = 1"*, **"SONATA FOR UNACCOMPANIED
VIDEO GAME"** (gamedocs:13388‑13391). Voice 2 carries the melody and voice 1 the harmony, exactly as
the ROM says.

| | voice 2 — melody, 9695 | voice 1 — harmony, 96B6 |
|---|---|---|
| control bytes | `F1 00 F2 02 F3 0A F4 00` | `F1 02 F2 03 F3 0A F4 02` |
| waveform | 0 | 2 |
| octave add | 2 | 3 |
| volume | 10, held | 10, falling every 2nd frame: 10, 9, 9, 8, 10, … |
| opening | `41 43 45` — 509.8 / 568.4 / 638.7 Hz, 4 frames each | `50 70` — low nibble 0 → `NOTE_FREQ_TABLE[0]`, so silent for the first 12 frames (4 + 8) |
| then | 679.7 Hz | 85.0 Hz — `0x86` is table index 6 = 116, `F2 03` → `116 << 3`, voice 1 unscaled |

The two voices land exactly **8× apart** — `116 << 3` against `116 << 2 << 4` — because voice 1's
word is unscaled while voice 2's is `<< 4` (16×), and the harmony's extra `F2` octave takes half of
that back. That is the arcade's own mix, so it is ours.

`Game()` arms it the way 066D‑0670 does — `#01` into both song masks — on the first frame of the
READY state. It runs 253 frames, so it outlasts our 120‑frame `ready` hold by two seconds.

### Output  **[F]** for the DAC only

`AudioEngine.end_frame()` is one VBLANK plus the chip's 1600 clocks. The chip's raw ±360 sum is
resampled 96 kHz → `MIXER_RATE = 48000` by absolute phase (exactly 800 samples per arcade frame at
48 kHz, and drift‑free at 44 100, 32 000 and 48 001 as well), scaled by `volume × 32767 / 360`, and
handed to the mixer as gapless chunks with `MIN_LEAD_FRAMES = 3` frames queued ahead and stale
samples dropped past `MAX_LEAD_FRAMES = 8`, so a late callback can neither open a gap nor grow
latency. Mono int16, **no filtering, no DC removal, no sample files**.

**Ours** **[F]**: the 48 kHz mixer rate, the linear gain map (`--volume`, `DEFAULT_VOLUME = 0.75`)
and the fact that `M` mutes the output while the chip keeps ticking. The board's 4‑bit weighted R‑2R
DAC, its LS273 latch and its discrete amplifier (*namco.cpp* header) are not modelled — we output
the chip's sum directly.

**Hear it** — `tools/render_audio.py [ready|tunes|effects|play]` writes WAVs from the engine's own
samples: the `READY!` tune, all four song streams, every effect record and the five siren levels,
then a whole autopilot round. Output goes to the system temp folder unless `--out` says otherwise,
so the repo keeps no audio files, and each file is printed with the frame offset of every item.
`tests/test_sound.py::RenderedAudio` checks those samples are real (length, audibility, and true
silence once nothing is armed). The game never reads a WAV back.

---

## Determinism  **[F]**

`Game.rng` is a xorshift32 (`Rng`) with a fixed seed, **reset at every `load_level` and every
death** — so a given round reproduces the same frightened-ghost paths and the same scatter
corner rolls. `Rng.fork(salt)` derives the per-round fruit stream. `Game()` takes no `seed=`
argument; determinism comes from the fixed seed plus the resets. Tests that need a spread of
outcomes loop over explicit seeds or vary the level, not the seed.

---

## Rendering conventions  **[C] for the art, [F] for the presentation**

**Ours** **[F]**: the 224×288 board is scaled by `--scale` (default 3); the energizer blink period
(16 on / 16 off, `ENERGIZER_BLINK_FRAMES`); the 32-frame `1UP` blink.

**The walls are not ours.** An earlier draft of this spec drew walls as "filled tiles with a 2 px
stroke on every wall edge that borders a non-wall tile", Ms. Pac‑MAN's solid fill per *Wiki*. That
model is retired: the arcade's own picture is stored in `mazes/mazeN_walls.txt` and painted by
`render/draw.py::WallArt`, and the door bar is the one measured prop `draw.py` adds on top. See
*Wall art* — `tests/test_wall_art_captures.py` is what keeps a procedural wall model from creeping
back in.

**Measured** **[C]** — decoded off `docs/captures/` and asserted shape by shape in
`tests/test_render.py::SpriteLook`, `…ArcadeIcons` and `…ArcadeFont`:

- **Pellets.** A dot is a 2×2 square at **cell offset (3, 3)** and it *never* blinks. An energizer is
  not a small square: it is the measured octagon `pixelart.ENERGIZER_ROWS` — **52 px, row widths
  4, 6, 8, 8, 8, 8, 6, 4** — drawn at cell offset (0, 0) so it fills its whole tile. Both use the
  current maze's pellet pen.
- **Walking sprites do not animate.** Twenty-two measurements across nine captures give exactly **one
  ink shape per facing**, so `render/pixelart.py` holds static bitmaps: `MS_PAC_ROWS` is 13×14
  (86 YELLOW + 20 RED + 3 FRIGHT_BLUE) and `PAC_ROWS` is 12×13 (110 YELLOW); the other facings are one
  mirror and two 90° turns of the same bitmap. `pacman_sprite` accepts a `frame` argument for the
  cutscene calls and **ignores it** — there is no 4-frame mouth cycle, no `draw_mspacman_marks`, and no
  mole. The bow, lips and eye come from the bitmap itself (`ms=False` selects the male Pac‑MAN of the
  intermissions).
- **The only animated sprite is `pie_sprite`**: Ms. Pac‑MAN's death spin (one full turn while the mouth
  opens from shut to wide — the *spin* and its order are the arcade's **[V]**, per *Wiki*: "she spins
  around … rather than folding in on herself as the original Pac‑MAN did"; the widening curve is ours
  **[F]**) and Junior's mouth (`pie_sprite` at `scale = 0.8`, drawn as a line while the blanket opens).
- **Ghosts** are 14×14 (`GHOST_ANCHOR = (−7, −7)`, so the ink box is centred on the actor's position).
  The skirt cycles every `GHOST_SKIRT_FRAMES = 16` frames from her own phase:
  `skirt = frame // 16 + GHOST_SKIRT_PHASES[name]`, `GHOST_SKIRT_PHASES = {blinky: 1, pinky: 0, inky: 1,
  sue: 1}` — measured off the attract title captures, where pinky wears the deeper wave and the other
  three the shallower one. Both shapes appear under all four facings, so the phase is her own cycle.
  `look` is `face_dir` while outside or eaten (the direction the AI last decided on, matching the
  reference) and `dir` inside the house.
- **Frightened** is a *facing-independent* bitmap, `frightened_rows(skirt)`: same silhouette, no eyes,
  the pale-pink `FRIGHT_FACE = (255, 184, 174)` for the eyes and zig-zag mouth, and the body pen
  alternating FRIGHT_BLUE ↔ ARC_WHITE during the last flashes — the captures show the face holding its
  colour while the blue frame alternates.
- **Eaten** ghosts are the **eye rows only** (`only(GHOST_BODY_ROWS[look], 'WF')`), nothing else.
  The pupil is always the blue pen (33,33,255) — the same pen Ms. Pac‑MAN's eye uses — never black.
- **The font is the arcade's own**: `render/font8.py` is the 8×7 glyph set in 8 px slots, with the
  closing quote drawn as the opening one mirrored, and a separate 5-row set used only for `pts`
  (6 px per glyph). Characters advance one slot each; numbers **right-align** and never zero-pad; a
  string with no glyph for one of its characters is an error, not a blank.
- Only `1UP` flashes. Nothing else in the HUD blinks.

### Sprite measurements

The ink counts the sprite tests assert, all of them measured rather than designed. Twenty-two
measurements across nine captures give exactly one ink shape per facing.

| Sprite | Ink box | Pen census |
|---|---|---|
| Ms. Pac‑MAN (`MS_PAC_ROWS`) | 13×14, 109 px | 86 YELLOW body (12×13 of it) + 20 RED bow/lips + 3 FRIGHT_BLUE eye |
| Pac‑MAN (`PAC_ROWS`) | 12×13, 110 px | 110 YELLOW |
| Ghost, deeper skirt | 14×14 | 128 body + 24 ARC_WHITE + 8 FRIGHT_BLUE pupils |
| Ghost, shallower skirt | 14×14 | 126 body + 24 ARC_WHITE + 8 FRIGHT_BLUE pupils |
| Frightened | 14×14 | same silhouette, no eyes, `FRIGHT_FACE` face + zig-zag mouth |
| Eaten | 14×14 | the eye rows only, nothing else |
| Energizer (`ENERGIZER_ROWS`) | 8×8 tile, 52 px | octagon rows 4, 6, 8, 8, 8, 8, 6, 4 |
| Dot | 2×2 at cell offset (3, 3) | the maze's pellet pen |

A ghost's dome is rows 0..5 with widths 4, 8, 10, 12, 12, 12, then four full rows, then the two-row
skirt; all four facings were measured separately and LEFT is the exact horizontal mirror of RIGHT.
Whichever ghost it is, the pupil is always (33,33,255) — the pen her eye uses — never black.

### Fruit & life sprites

`render/pixelart.py::ICONS` holds the eight band icons as measured bitmaps: the seven fruit and the
Ms. Pac‑MAN life icon, each with the `dx` / `dy` that places its ink inside its 16 px band cell
(`dy` measured from the top of the band). Ink totals and boxes:

| Icon | Box | Ink | Pens | Band ink box |
|---|---|---|---|---|
| cherry | 12×12 | 71 | RED 50, DEEP_PEACH 17, ARC_WHITE 4 | (194, 274) |
| strawberry | 11×12 | 91 | RED 67, ARC_WHITE 12, GREEN 12 | (178, 274) |
| orange | 12×12 | 104 | PEACH 88, GREEN 10, DEEP_PEACH 6 | (162, 274) |
| pretzel | 14×13 | 90 | PEACH 82, ARC_WHITE 8 | (145, 274) |
| apple | 12×12 | 112 | RED 106, DEEP_PEACH 3, ARC_WHITE 3 | (130, 274) |
| pear | 9×14 | 77 | GREEN 71, ARC_WHITE 3, TEAL 3 | (116, 273) |
| banana | 12×13 | 55 | YELLOW 52, ARC_WHITE 3 | (98, 273) |
| life | 13×14 | 109 | YELLOW 86, RED 20, FRIGHT_BLUE 3 | — |

The band boxes are the measured top-left corners of every fruit instance in the bottom row of the
twelve play frames (`BAND_FRUITS` / `BAND_FRAMES` in `tests/test_wall_art_captures.py`), and they sit
exactly where the `16 px` fruit cells of *Text & HUD* put them. The **life icon is Ms. Pac‑MAN's
attract sprite exactly** — the same 109 px and the same census — and it is the sprite the HUD shows
for each spare life.

**The pear is coloured twice, differently** **[C]**. Six of the seven fruits are drawn with the icon
pens wherever they appear. The pear is not: measured on the two frames that carry a walking pear
(a26 at ink box (130,155), a27 at (48,109), both on maze 3's fruit route) against the band icon in
a17, a26, a27, a29, a30 and a31 at (116,273):

| Context | stem / leaf `o` | blush `*` |
|---|---|---|
| bottom-band icon | ARC_WHITE (222,222,255) | TEAL (71,184,174) |
| walking the maze | DEEP_PEACH (222,151,81) | PEACH (255,184,81) |

Same rows, same 9×14 shape, same placement rules — only those two pens differ, and each palette is
wrong on exactly those 6 px in the other context. `pixelart.WALKING_COLOURS` is the override,
applied by `walking_colours()` / `blit_centred()` and **not** by `blit()`, which draws band icons.
The walking pear's stem is also the actor that covers maze 3's wall outline — see *Wall art*.

`tools/screenshots.py` regenerates `docs/img/` headlessly (`SDL_VIDEODRIVER=dummy`) using an
`Autopilot` (BFS to the nearest pellet with a ghost-threat penalty) that only ever calls
`pacman.press()`, so the shots come from the real input path. Current shot list:
`maze1.png` … `maze4.png` (rounds 1/3/6/10), `ready.png`, `attract_title.png`,
`attract_instructions.png`, `attract_demo1.png`, `attract_demo3.png`, `fright.png`, `fruit.png`,
`ghost_eaten.png`, `dying.png`, `game_over.png`, `cutscene_sign.png`, `cutscene1.png`,
`cutscene2.png`, `cutscene3.png`.

---

## Divergences and interpretations — the complete list

Every place our model knowingly differs from an authority, with the authority we followed.

1. **Squared straight-line tile distance** for turn choice (tile coords, no square roots).
   Chosen for exactness of ties; a BFS-distance model would pick different turns in some
   mazes. (*Dossier* describes the Euclidean rule.)
2. **Collision = pixel distance² < 8².** `ref` treats it as "same tile". A sub-tile radius is
   what the arcade's sprite overlap looks like.
3. **Fruits at 64 and 176 dots eaten**, not Pac‑MAN's 70/170. *FAQ1298*'s "66 left" for the
   second fruit conflicts with this; flagged as **[T]**.
4. **`arriveHomeMode`: Blinky re-leaves the house at once; Pinky, Inky and Sue resume pacing**
   (*masonicGIT*). `PINKY`'s release limit is 0 at every round, so an eaten Pinky walks back
   out immediately rather than pacing.
5. **Eyes are exempt from the red zones and the maze rule table.** `ref:2028` applies them to
   eyes; the Dossier and the behaviour of the original game exempt dead ghosts.
6. **Frightened ghosts ignore the red zones** (*Dossier*), contradicting `ref:2028`, which
   applies them in frightened mode too.
7. **A turn rule never removes a ghost's last legal exit.** The ROM has no fallback (a ghost
   would block forever); without this guard a chase ghost can freeze in maze 4's start pocket.
8. **The red-zone rectangle is applied to all four maps**, using Pac‑MAN's `x∈[11,16]`,
   `y∈{11,23}`. Mazes 1 and 3 are complete no-ops, maze 2 bites at (11,23) and (16,23), maze 4
   at the four tiles community specs list. **[T]** extrapolation.
9. **The 16-frame *Dossier*/ROM step patterns are authoritative** over the approximate
   "tiles/second" figures other write-ups give.
10. **Cornering (lateral drift) is Ms. Pac‑MAN only**; ghosts stay exactly on their corridor
    line.
11. **`open_tiles()` keeps a dead-end's only exit open** rather than forbidding the reversal.
12. **Tunnel entrances are derived from junction geometry** rather than hardcoded per map —
    cross-checked against the Pac‑MAN ROM's own columns (6, 21).
13. **`GHOST_ARRIVE_HOME_MODE['pinky'] == 'house'` with a release limit of 0**, so Pinky
    crosses the house and comes straight back out.
14. **Random scatter corners are re-rolled per decision** (ours) instead of per new tile
    (the ROM's `ld a,r; and $06` at ≈7 Hz). Same behaviour at our granularity.
15. **Elroy rounds 12–14 trigger at 70 pellets left**, not the Dossier's 80 (see *Cruise
    Elroy*).
16. **`ref`'s omission of the 8-bit overflow is wrong for us**: we implement Pinky's and
    Inky's upward overflow, as the *Dossier* requires.
17. **Timings, art and props that are ours, not the arcade's**: `DEATH_FREEZE_FRAMES = 120`,
    `LEVEL_CLEAR_FREEZE_FRAMES = 120`, `GHOST_EATEN_FREEZE_FRAMES = 60`, `CUTSCENE_FRAMES = 480`,
    `ready = 120` frames, half-a-tile fruit pickup radius, the death spin's widening curve,
    the **Act II row and gap** (no capture exists), the clapperboard
    design, the Act I crash burst and heart, the stork not flapping, `PRESS ENTER TO SKIP`, the attract
    page order/lengths and the title-box dash speed, `STARTING_CREDITS`, the 32-frame `1UP` blink and
    the 16/16 energizer blink.
18. **Ghost slowdown zones are the ROM's painted cells, not a junction rule.** Every write-up
    describes the slowdown as the blind stretch of a tunnel row. On maze 1 that is exactly what the
    ROM paints, which is why the shortcut looks universally true. On maze 2 it is wrong: row 1 slows
    x ≥ 23 only (x = 22 is blind but fast), the left mouth is never slowed, and twelve painted
    cells lie on rows 7, 15 and 17 where no tunnel is. On mazes 3 and 4 the ROM paints **nothing**,
    so the slowdown every write-up describes there does not exist at all. We follow the chain
    bytes. See *Tunnels*, "The slowdown is painted cell by cell".
19. **The band frame's skipped eat check is documented, not reproduced.** `#198E-#199a`
    (`ref:5270-5274`) returns out of the "check for items eaten" block on a frame where her X tile
    byte sits at or past a mouth. It can never hide a pellet, because no pellet is ever in the band
    on any board; the only tile it could affect is a fruit crossing a maze‑4 tunnel mouth on row
    16. Reproducing it would mean a visibly missed fruit that no source or capture reports, so our
    eat check stays unconditional. See *Tunnels*, "The two mouth columns are a band the ROM treats
    differently".
20. **Keyboard input keeps last-press priority.** The ROM reads IN0 in a fixed order at
    `#18c8-#18d9` (`ref:5137-5146`) — left, right, up, down, active-low — so a stick held on a
    diagonal resolves to whichever axis comes first in the scan, not to how the player touched it.
    Emulating that on a keyboard would make "hold LEFT, then press UP" do nothing at all, so we
    resolve a mixed input by the most recent press.
21. **A buffered turn survives releasing the key.** `#18dc` (`ref:5151`) resets the wanted tile
    change back to the current one whenever the stick is centred, i.e. the arcade *drops* a pending
    turn as soon as the joystick returns to centre, while our `next_dir` persists until it is used
    or replaced. Cornering is the whole feel of Ms. Pac‑MAN and this is its least-documented part,
    so it is recorded rather than changed.
22. **Audio plumbing that is ours, not the arcade's** (see *Sound*): the 48 kHz mixer and its linear
    resampler of the chip's 96 kHz stream (*MAME* oversamples at 192 kHz instead); the linear gain
    map `volume × 32767 / 360` and `DEFAULT_VOLUME = 0.75`; the chip's raw ±360 sum going straight to
    the output with none of the board's 4‑bit weighted R‑2R DAC, its LS273 latch or its discrete
    amplifier modelled; voice phase counters resetting with the engine instead of running for the
    life of the cabinet; the attract reel being silent because `main.py` never ticks `Game` before
    the first key, where the ROM keeps running its VBLANK sound handlers throughout attract (only
    the intermission *song* is explicitly skipped, at 3611‑3615); and the ROM's coin‑test sound at
    02F7 never firing because no coin drop is modelled. The waveforms, pitches, durations, volumes,
    slides, effect records and siren levels are the ROM's — nothing you hear is invented.

---

## Invariant → test map

Run them with: `/Users/TheIdeal/anaconda3/bin/python3 -m unittest discover -s tests -t .`
(currently **385 tests**, ~22 s; set `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`).

Per class: `test_mazes` 17 + 4 + 7 + 7 + 12 + 4 · `test_speeds` 16 + 2 + 5 ·
`test_ghosts` 7 + 8 + 8 + 9 + 7 + 2 + 1 + 3 ·
`test_game_flow` 5 + 9 + 9 + 5 + 8 + 3 + 9 ·
`test_render` 7 + 13 + 14 + 9 + 7 + 15 + 4 + 7 ·
`test_cutscene_captures` 9 · `test_capture_corroboration` 6 + 8 ·
`test_wall_art_captures` 9 + 9 + 3 ·
`test_sound` 3 + 6 + 8 + 8 + 9 + 14 + 8 + 5 + 9 + 4 + 9 + 12 + 2 + 1 = 98.

The capture measurements are frozen as unit tests, and the probes that produced them stay runnable
from the repo root so a claim can be re-taken rather than trusted:
`tools/probes/csdiff.py docs/captures/a24.png 1 270`, `… a30.png 3 299`,
`tools/probes/verify_attract.py docs/captures/a22.png 64 --credits 0`,
`… docs/captures/a20.png 300 --credits 1` — all four must print **0 missing / 0 extra / 0 wrong
pen**; plus `tools/probes/playframe.py docs/captures/a23.png 2` for maze attribution,
`tools/probes/textcheck.py --ours` for the message rows, and
`tools/probes/paintdecode.py` (no arguments) for the tile/colour grid, the ghost slow paint, the
power-pellet tables and the maze draw chains — it must exit 0.

| Area | File | What it pins |
|---|---|---|
| Maze data | `tests/test_mazes.py::MazeInvariants` | grid size, pellet counts, walkable counts, tunnel rows, identical house, start tile, full pellet reachability, teleport both ways, house not walkable normally, maze 3's constraint, colours, fruit routes |
| Tunnel geometry | `tests/test_mazes.py::TunnelGeometry` (4) | per-maze entrances table, sidecar vs derivation, "entrance = first junction from the mouth", the ROM slow cells pinned in the sidecars |
| Tunnel walkthrough | `tests/test_mazes.py::TunnelWalkthrough` (7) | the wrap trigger pixels are the ROM's `#3E`/`#1D` tile bytes and the far side it writes, both directions on all seven mouths, a ghost wraps too, a 1500-frame shuttle in which no actor ever leaves `-16..239`, a full `Game.tick` crossing with input held, and `teleport` being a no-op off a tunnel row |
| Tunnel mouth band | `tests/test_mazes.py::TunnelBand` (7) | the band derived from the `#21` / `#3b` byte tests is `t <= 0 or t >= 27` on all four maps, no entrance lies in it, no row but a tunnel has a walkable mouth column, no dot or energizer lies in it, a vertical tap at a mouth is neither taken nor buffered (she then runs the blind stretch to her own row's wall without turning), a held vertical still turns at the entrance, and no ghost turn rule fires in the band while maze 3's DOWN blocks survive |
| ROM grid & slow paint | `tests/test_mazes.py::RomSlowPaint` (12) | the chain bytes at `#8B3D` / `#8E28` verbatim from the listing, the `95DF` pointer table, `offset(x, field_y) = 929 - 32*x + field_y` putting the ROM's pellet addresses on the `o` tiles, the actor byte ranges == the grid, one spare row and no aliasing in the inverse, maze 1's painted cells, maze 2's asymmetric paint + 12 non-tunnel cells + the two map overruns, mazes 3–4 never painted, paint only on the rounds the ROM can apply it |
| ROM cross-check | `tests/test_mazes.py::PacManRomCrossCheck` (4) | the Pac‑MAN fixture, entrances 6/21 == `ref:1289`, `RED_ZONE_ROWS`/`RED_ZONE_X` == `ref:1297`, Pac‑MAN's 5×3 tunnel-mouth paint |
| Speed model | `tests/test_speeds.py` | pattern tables, level bands, 1.25 px/frame = 100%, level‑1 80%/75%, tunnel slowdown rounds 1–3, eyes 2 px/frame, house pacing pattern, eating drag 1/3 frames and the derived dots speed, Elroy patterns |
| Scatter/chase | `tests/test_ghosts.py::ScatterChase` | only two commands fire and both select chase, 7 s scatter then chase forever, reversals only for outside ghosts, phase timer pauses while frightened, random corners for Blinky/Pinky only, 5 s variant on round 5 |
| Targets & turn rules | `tests/test_ghosts.py::ChaseTargets`, `…TurnSelection` | per-ghost targets, both overflow bugs, no voluntary reversal, dead-end exception, centre-only turning, maze 3 rule, eyes exempt, frightened randomness |
| Ghost house | `tests/test_ghosts.py::GhostHouse` | personal limits per round, one counter at a time, timeout, global counters after death, eyes → door column → seat, doormat DOWN case, Blinky re-leaves, no unrequested escape |
| Red zones | `tests/test_ghosts.py::RedZones` | affected tiles per maze, UP closed, zone beats the target, legal just outside, frightened and eyes exempt, anti-strand guard |
| Eyes end-to-end | `tests/test_ghosts.py::EyesGoHome` | all 4 mazes × 4 ghosts: enter through the door seam at tile (14,11) = pixel (112,92) and reach the seat within 600 frames |
| Long simulation | `tests/test_ghosts.py::GhostSimulation` | 4000 frames per round: never inside a wall, never off-board outside a tunnel row, ≥100 px of motion per 600-frame window (no freezes) |
| Flow | `tests/test_game_flow.py` | acts, maze rotation, intermissions 2/5/9/13/17 only, READY, pellet reset, scoring & chain & extra life, death/level flow, fruit draws/routes/values/history |
| Frightened mode | `tests/test_game_flow.py::FrightenedMode` (8) | durations per round (6,5,4,3,2,5,2,2,1,**5**,2,1,1 / 3,1,1,0,1,0,0,0 / 0 from 21), the period ending exactly at its last frame, ghosts deadly again once it is over, an energizer flagging **every** ghost including one already eaten or home, a revived ghost killing during a live pill, the period ending early when the last eyes arrive, round 17 having no blue time at all |
| ROM board selection | `tests/test_game_flow.py::RomBoardSelection` (9) | the 13-byte map table `94DF`, the fold from board 13 (maze 3 ×4 then maze 4 ×4), the per-board colour table `9590`, checked against an independent reading of the same instructions |
| Sprite art | `tests/test_render.py::SpriteLook` (7) | one walking shape per facing, the measured ink boxes, the four facings as one bitmap + mirror + two turns, the body (not the bow) on the computed position, a doubled sprite as whole 2 px blocks, the measured ghost bitmaps, the bow/lips/eye flag |
| Cutscene script | `tests/test_render.py::CutsceneScript` (13) | titles are the arcade's own text table, Act I run→dodge→face windows, the pair ducks before the ghosts collide, Inky and Pinky meet at the centre and vanish, the heart above them, Act II windows tile the act with five crossings + pause + double speed + the documented gap, off-screen entry per crossing, the stork lets go exactly overhead, Act III beat order, the bundle lands in front of the couple |
| Cutscene drawing | `tests/test_render.py::CutsceneDrawing` (14) | every frame of every act draws something, the skip prompt, the sign before every act, "THEY MEET" not "THE MEET", the clapper shuts within 12 frames, Act I shows the ghosts then loses them, the burst collapses from the meeting point and only during its window, the heart only after the pair faces |
| Play rendering | `tests/test_render.py::PlayRendering` (9) | wall art, dots at cell offset (3,3), the energizer octagon and its blink, ghosts with skirt phases, frightened pens, eaten eyes, popups, the attract frame drawing no board |
| HUD layout | `tests/test_render.py::HudLayout` (7) | labels/scores in the measured slots and pens, `READY!` and `GAME  OVER` at y160, life icons in 16 px cells from tile 2, the fruit row anchored on x192 and growing left, no `2UP` and no level number in play, `CREDIT` only at game over |
| Attract screen | `tests/test_render.py::AttractScreen` (15) | both title frames pen for pen, the instructions page pen for pen, text in the arcade's own slots, the arcade's own words, HUD + `00` + `CREDIT`, white ink closing on text/logo/dashes, the 82-dash ring with one white every 16, the left border solid red, the four ghost bitmaps, the 1-row bob of inky and sue only, her attract sprite being the life icon exactly, the Midway logo on every lettering page, demo pages replaying an act with its own fruit row, a demo board being the real intermission less our prompt, page rotation and clock wrap |
| Arcade icons | `tests/test_render.py::ArcadeIcons` (4) | the icon bitmaps verbatim, the walking fruit reusing the same bitmap, the pear walking in its own two pens and no other fruit doing so, `pixelart`/`attract`/`draw` never drifting on the measured pens |
| Wall art asset | `tests/test_wall_art_captures.py::WallArtAsset` (9) | the measured run / fill / stroke totals, the `sffs` 4 px band profiles, chamfered corners, landmark rows verbatim, the 16 px door gap in the house box, unpainted border tiles, the 8-connected parts, the layer being the asset + 32 door px in every act and one shape in every act |
| Wall art captures | `tests/test_wall_art_captures.py::WallArtCaptures` (9) | 0 black wall pixels and 0 wrong-pen wall pixels in all twelve frames, the two exceptions being the walking pear's stem over maze 3, the walking pear's palette against the band icon, every fruit instance pixel for pixel, board ink / explained / same-pen totals, the static board being walls + pellets, a wrong maze explaining less, the maze 1 and maze 4 frame identities |
| Arcade lettering | `tests/test_wall_art_captures.py::MessageGlyphs` (3) | `READY!` and `GAME  OVER` row for row against a18 / a29, our renderer against the same run table, our own 154 / 235 px totals and columns |
| Arcade font | `tests/test_render.py::ArcadeFont` (7) | every string the game prints has arcade glyphs, an unglyphable character is an error, the closing quote mirrored, the 5-row `pts` set at 6 px per glyph, no glyph leaking out of its 8 px slot, slot advance and centring, numbers right-aligned and never zero-padded |
| Capture gates | `tests/test_cutscene_captures.py::MeasuredCutsceneFrames` (9) | 0 missing / 0 extra / 0 wrong pen at both measured frames, ink totals 699 and 982, **the measured frame is the only frame that matches**, no HUD lettering plus the fruit row it should carry, the Act I actors and the Act III couple as the play sprites at the measured centres, the stork and bundle as encoded bitmaps, the stork flying left with the bundle behind it, both captures agreeing about the shared fruit row |
| Second-source corroboration | `tests/test_capture_corroboration.py::CrossResolutionCaptures` (6), `…AttractLetteringCaptures` (8) | four more captures at 241×310 and 121×155 agreeing cluster for cluster within 1 px, the measured centres reproduced by a second source, the fruit row present in every capture (which pins `ATTRACT_DEMO_LEVELS`), the lettering pages' ink row runs both ways, native ink totals 3790 / 3168, the two pages being genuinely different pages, the conveyor phase pinned and every other phase clashing, the left border never white, the empty row bands that prove a plain black board |
| Chip clock & output | `tests/test_sound.py::ChipTiming` (3), `…ChipOutput` (8) | 96 kHz = 18.432 MHz ÷ 6 ÷ 32 and 1600 chip clocks per arcade frame, our 96 kHz counter agreeing sample for sample with *MAME*'s 192 kHz model, `pitch = freq × 96000 ÷ 2²⁰`, silent voices never advanced, zero frequency holding its sample, one chip clock giving exactly one sample, the counter being 20 bits wide, the three voices summed raw at unity gain, the waveform PROM's CRC32 `a9cc86bf` and its mean kept, no DC block so the ROM's own offset survives, ±360 full scale |
| Chip registers | `tests/test_sound.py::ChipRegisters` (6) | the register map being the ROM's own 16 latch bytes, every write masked to one nibble, writing an unchanged register doing nothing, waveform select using the low 3 bits, voice 1's frequency unscaled and voices 2–3 shifted by 4, voice 1's top nibble being the ROM's fifth latch byte |
| ROM sound tables | `tests/test_sound.py::RomSoundTables` (8) | the three effect tables being 8 bytes per record and matching the records the game names, channel 1 having only two, the duration table being powers of two and the note table opening with silence, the song tables being four pointers each, every song pointer landing inside a tune blob, channel 3's table being the bare `0xFF` terminator, all eight real tunes terminating, the act 2 streams jumping with absolute addresses |
| Effect records | `tests/test_sound.py::EffectRecords` (14) | the mask scanned down from 0x80 with the topmost armed bit winning, a finished record releasing and the next starting in the same frame, `E_TABLE5 = 0` meaning forever, a negative delta wrapping the base in 8 bits, `E_TABLE3` bit 7 reversing a sweep every cycle, `E_TABLE4` added per cycle, and the named records producing the pitches, volumes and cycle counts of the table in *Effect records* (extra life, credit, eyes at 111 frames, death's four cycles of falling volume, siren bit 4's six cycles); a voice with nothing to play zeroes its nibbles and volume |
| Siren | `tests/test_sound.py::Siren` (5) | the level coming from pills eaten at 228 / 212 / 180 / 116, arming a level replacing the other siren bits but keeping bits 5–7, the sweep rising and repeating, the five records being distinguished only by delta and duration, our mazes (224 / 244 / 242 / 238 pills) reaching the top level only from round 3 |
| Volume slides | `tests/test_sound.py::VolumeSlides` (9) | kinds 0–4 and their `SOUND_COUNTER` masks (1, 3, 7), a slide stopping at 0 instead of wrapping to 0xFF, kinds 5–15 being the `rst #20` jump‑table fallthrough, `SOUND_COUNTER` being the low byte of the 16‑bit VBLANK counter, and the chip hearing the masked latch nibble rather than the raw byte |
| Song machinery | `tests/test_sound.py::SongMachinery` (8) | a whole `F1 F2 F3 F4` prefix *and* the first note consumed inside one frame, `F5`‑`FE` being no‑ops that keep fetching, `F0` moving the stream to an absolute address, the octave bit adding one to the shift, a rest keeping the previous pitch but not the previous length, slide kind 8 clearing the stored volume while the chip still hears the jump table, `FF` clearing the mask and zeroing the latch, and a song's volume outranking the effect's only while its mask bit is armed |
| VBLANK frame order | `tests/test_sound.py::VblankFrame` (4) | effects running before waves so the wave can win the latch, the waveform select following whichever source is active, the whole latch reaching the chip masked, `CH1_FREQ4` being zeroed between the two handlers |
| `READY!` tune | `tests/test_sound.py::ReadyTune` (9) | the melody starting on the first frame after the control bytes, its first three notes lasting 4 frames each, the melody holding its volume while the harmony fades, the harmony being voice 1 sitting exactly 8× below the melody's word, the harmony opening with zero‑pitch notes, the two voices using different waveforms, the tune ending by itself, entry 0 for the startup mask and the board byte choosing the intermission entry, the act tunes being the longest ones |
| Output | `tests/test_sound.py::AudioEngineOutput` (9) | exactly rate ÷ 60 samples per arcade frame, no long‑run resampler drift at 44 100 / 32 000 / 48 001 Hz, gain being the chip's full scale mapped to int16, a constant staying constant because there is no filter, muted output still ticking the chip, a missing mixer being reported instead of raising, `DEFAULT_VOLUME` being below full scale, the trigger names being 1:1 with the ROM sites, real output when an audio device exists |
| Game wiring | `tests/test_sound.py::GameSoundWiring` (12) | a new game arming the `READY!` tune on the two song channels, the board byte following the round number, the siren arming on the first play frame and tracking pills, dot eats alternating the two waka variants on pill parity, an energizer arming the frightened tone and clearing the flash tone, eaten ghosts walking home arming the eyes tone, death arming the death tone and silencing the ghosts every frame, level clear silencing everything and arming the next tune for the cut scene, one game frame being one chip frame, triggers firing at their ROM moments, no round with zero blue time leaving the frightened tone armed, and the sound API having no leftover interval‑ or sample‑based siren |
| Rendered audio | `tests/test_sound.py::RenderedAudio` (2) | `tools/render_audio.py` renders the `READY!` tune as 48 kHz mono int16 whose length matches the tune's own stream, is audible without clipping, and ends in true digital silence once `2DF4` has nothing to play; the effects scene covers all 11 records plus the 5 siren levels |
| Sound spec gate | `tests/test_sound.py::SoundDocumentation` (1) | the spec describing the chip rather than an invented sound table — 96 kHz, `READY!`, *namco*, and no invented siren interval |

---

## Open items — resolve before the milestone that needs them

- [x] **Ms. Pac‑MAN scatter/chase model** — resolved with the *insertcoin* ROM patch; encoded
  in `phase_frames`/`phase_command` and tested.
- [x] **Intermissions after round 17** — resolved: they stop (four independent copies of the
  official game description). Encoded in `C.INTERMISSIONS`.
- [x] **Eyes exemption from the map rules** — restored and tested.
- [x] **Maze 4 start-pocket freeze** — resolved by the anti-strand guard in `constrain_turns`.
- [x] **Colour-grid addressing** — resolved. `offset(x, field_y) = 929 - 32*x + field_y`, columns
  stored right to left, groups 2..29 the 28 map columns, groups 0/1/30/31 the 2-tile tunnel margin,
  31 map rows plus exactly one spare row. Proven from the listing alone by
  `tools/probes/paintdecode.py` (§1–§10, §15) and pinned by `tests/test_mazes.py::RomSlowPaint`.
- [x] **Ghost tunnel slow zones** — resolved as ROM data: the chains at `#8B3D` / `#8E28`, gated to
  rounds 1–3 by `95C3`, with mazes 3 and 4 never painted. The "slow zone = blind stretch" shortcut
  is no longer part of the model (divergence 18).
- [ ] **Second-fruit dot threshold** — 176 vs *FAQ1298*'s "66 left". Decide once a
  machine-readable source is found; until then keep 176 and the conflict on record.
- [ ] **Elroy 12–14: 70 vs Dossier 80** — keep 70 (ROM index table) unless a disassembly
  listing says otherwise.
- [ ] **Colours for rounds 14+** — the lilac/pink/brown/dark-blue cycle is single-sourced
  (*StrategyWiki* + *Wiki* read together). A ROM palette dump would settle it.
- [x] **Fright durations for rounds 19+** and flash counts beyond 18 — resolved as ROM data,
  not extrapolation: 0861's nine values selected by difficulty-row byte 4, and the difficulty
  pointer sticks for good at 20 (0A98 `cp #14 / ret z`), so every round from 21 on uses row 20's
  `0001 (1) 0 seconds`. Flash counts are derived from the blink rule (`levels.fright_flashes`),
  which reproduces *FAQ1298*'s 1–18 list without being tabulated.
- [x] **Attract mode** — resolved. `main.py` runs the arcade rotation (title page → instructions page
  → replays of the three acts) from a front-end attract clock, `core/game.py` is never ticked before
  the first key, and every page's content is measured **[C]** against four captures.
- [x] **Cutscene art** — resolved for Acts I and III: decoded off `docs/captures/a24.png` and
  `a30.png` and reproduced with 0 missing / 0 extra / 0 wrong-pen pixels.
- [x] **Wall art** — resolved: the arcade's own wall picture extracted by multi-frame consensus from
  the twelve native play frames, frozen in `mazes/mazeN_walls.txt`, re-derivable with
  `tools/probes/walls_extract.py --emit`, validated at load and gated by 21 tests. A procedural
  filled-tile wall model is no longer part of this project.
- [x] **Sound** — resolved. What you hear is the ROM's own data run through the NAMCO WSG: the
  effect records at `3B30` / `3B40` / `3B80`, the duration and note tables at `3BB0` / `3BB8`, the
  song streams the `967D` / `9685` / `968D` tables point at, the 82s126 waveform PROM, and the
  VBLANK sound handlers (01DC, 2D0C, 2CC1→2CC4, 2DEE‑2ECC, 2EFE‑2F54, 364E) ported in
  `core/wsg.py`. The `READY!` tune (`9695` melody + `96B6` harmony) arms on the two song channels
  exactly as 066D‑0670 arms it. No sample file, no invented waveform, pitch or interval — see
  *Sound* and the 95 tests in `tests/test_sound.py`.
- [ ] **Attract‑mode audio** — the attract reel is silent here because `main.py` never ticks `Game`
  before the first key, so no chip frame is ever produced, while the ROM runs its VBLANK sound
  handlers during attract too (only the intermission *song* is explicitly skipped, at 3611‑3615).
  Which effects the attract reel actually fires is not pinned by the listing, so the silence stays
  divergence 22 rather than a guess.
- [ ] **Wall art in the act 5+ palette** — the picture is asserted to keep the same shape in every
  act, but no capture in this set is a round 14+ board, so the lilac/pink wall pens stay **[T]**.
- [ ] **Act II "THE CHASE" geometry** — the one act with **no capture at any resolution** (checked at
  all three: 448×576, 241×310 and 121×155). `CUTSCENE2_ROW = 160` and `CUTSCENE2_GAP = 30` stay **[F]**
  unless a new capture turns up.
- [ ] **Title-box conveyor direction** — only one native title frame exists, so the phase (8) is
  measured and the direction of travel is inferred, not observed.
- [ ] **Attract page order, lengths and conveyor speed** — `C.ATTRACT_PAGES` and
  `C.ATTRACT_BOX_DASH_FRAMES` are ours **[F]**; nothing in the capture set shows a rotation.
- [ ] **Coin-drop flow** — no coin slot is modelled: `Game.credits` is a display value
  (`STARTING_CREDITS = 1`) and nothing ever decrements it.
