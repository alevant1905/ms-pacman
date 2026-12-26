# Ms. Pac‑MAN (arcade, 1982) — a replica

One board, four mazes, the ghost AI, three intermission acts and the sound chip — reproduced from
the Midway/GCC ROM and the NAMCO hardware that played it.

`docs/MS-PAC-SPEC.md` is the source of truth: every number in `core/` carries a provenance marker
there (**[V]** verified, **[R]** read out of the disassembly, **[C]** measured off an arcade frame,
**[F]** knowingly ours), and the test suite enforces it. Do not change a constant without adding
it to the spec first.

## Play it

**In the browser, no install:** https://alevant1905.github.io/ms-pacman/
(the game runs on Pyodide/WASM — click the page once to let it start, then use the keys below)

Or from a clone:

```sh
python3 main.py                  # pygame 2.5.0
```

| flag | meaning |
|---|---|
| `--scale 3` | window magnification of the arcade's 224×288 screen |
| `--volume 0.75` | master volume, 0 … 1 |
| `--mute` | start with the output muted (the chip still runs) |
| `--level 5` | start on that round |

Keys: **arrows / WASD** steer · **ENTER** or **SPACE** starts a game and skips a cut scene ·
**P** pauses · **M** mutes · **R** restarts · **ESC** quits.

Until the first key the screen runs the arcade's own attract rotation — title page, instructions
page, then replays of the three intermission acts.

## Sound

Nothing you hear is a sample, and nothing was chosen by ear. `core/soundrom.py` holds the ROM's own
bytes — the effect records at `3B30`/`3B40`/`3B80`, the duration and note tables at `3BB0`/`3BB8`,
the song streams the `967D`/`9685`/`968D` tables point at, and the 82s126 waveform PROM — and
`core/wsg.py` models the NAMCO 3‑voice waveform generator (96 kHz, 20‑bit phase counters) together
with Ms. Pac‑MAN's VBLANK sound handlers, routine by routine. The `READY!` tune — the listing's own
*"SONATA FOR UNACCOMPANIED VIDEO GAME"* — plays from the ROM's two startup streams, `9695` melody
and `96B6` harmony. See *Sound* in the spec.

Want to hear it without playing?

```sh
python3 tools/render_audio.py ready tunes effects play
```

That writes four WAVs built from the engine's own samples — the `READY!` tune, all four song
streams, every effect record and the five siren levels, and a whole autopilot round — and prints
where each item starts in its file. Output goes to the system temp folder unless you pass `--out`,
so the repository keeps no audio files; the game never reads a WAV back.

## Tests

```sh
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 -m pytest tests/ -q

# the current count, and which test pins which claim, live in the spec's *Invariant → test map*
```

The probes that produced the **[C]** measurements stay runnable, so a claim can be re-taken rather
than trusted:

```sh
python3 tools/probes/csdiff.py docs/captures/a24.png 1 270      # must print 0 missing / extra / wrong pen
python3 tools/probes/verify_attract.py docs/captures/a22.png 64 --credits 0
python3 tools/probes/paintdecode.py                             # re-derives the tile, colour and pellet grid
python3 tools/screenshots.py                                    # regenerates docs/img/
```

## The browser build

The web version is the *same code* compiled to WASM with [pygbag](https://pygame-web.github.io) —
no port, no drift. `main.py` detects Pyodide (`sys.platform == 'emscripten'`) and runs its frame
loop as an asyncio task inside pygbag's shell instead of blocking; `pygbag.ini` keeps docs, tests
and tools out of the bundle. To rebuild and republish:

```sh
python3 -m pygbag --build --title MsPacMan main.py     # writes build/web/
git subtree push --prefix build/web origin gh-pages    # publishes it
```

The site is served from the `gh-pages` branch at
https://alevant1905.github.io/ms-pacman/ .

## Layout

| | |
|---|---|
| `core/` | the simulation: mazes, speeds, ghost AI, game flow, level tables, the WSG chip, the mixer |
| `render/` | the arcade screen: wall art, sprites, the 8×7 font, HUD, the attract reel |
| `mazes/` | the four boards as text grids and JSON, plus the measured wall art |
| `docs/` | the spec, 48 arcade captures, three disassemblies, generated screenshots |
| `tools/` | `screenshots.py`, `render_audio.py`, and `probes/` — the capture measurements |
| `tests/` | the suite, mapped row by row in the spec's *Invariant → test map* |
