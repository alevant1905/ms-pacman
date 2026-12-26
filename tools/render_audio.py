"""Render the arcade's own sound to WAV files, so it can be heard without playing the game.

Run:  python3 tools/render_audio.py [scene ...] [--out DIR] [--volume V] [--rate R]

Scenes (default: ready):
  ready     the READY! tune -- the ROM's "SONATA FOR UNACCOMPANIED VIDEO GAME"
  tunes     all four song streams: startup, Act I, Act II, Act III
  effects   every effect record the game can arm, one at a time, plus the five siren levels
  play      a whole round under the autopilot: READY!, waka, siren, fright, fruit, eyes, death

Nothing here is a sample and nothing is chosen by ear.  Each WAV is what `core.wsg` -- the NAMCO
3-voice waveform chip plus Ms. Pac-Man's VBLANK sound handlers -- produces when it is stepped 60
times a second, exactly the way `main.py` steps it; this tool only collects the samples the engine
writes and puts a RIFF header on them.  It exists so the sound can be compared with the arcade by
ear.  The game never reads a WAV back: see *Sound* in `docs/MS-PAC-SPEC.md`.

Every scene prints where each item starts in its file, so a sound can be found by name.
"""

import argparse
import os
import sys
import tempfile
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import constants as C
from core.audio import DEFAULT_VOLUME, MIXER_RATE, AudioEngine
from core.game import Game
from tools.screenshots import Autopilot

GAP = 12                  # frames of silence between items in a scene


def new_engine(volume: float, rate: int) -> AudioEngine:
    """An engine with the mixer closed and the sample collector open."""
    return AudioEngine(volume=volume, enable_output=False, rate=rate, capture=True)


def run(audio: AudioEngine, frames: int) -> None:
    for _ in range(frames):
        audio.end_frame()


def sample_to_frame(audio: AudioEngine, samples: int) -> int:
    return samples * C.FPS // audio.rate


# ---------------------------------------------------------------------- scenes
def scene_ready(volume: float, rate: int):
    """066C-0670: a new game arms the startup tune on voice 1 (harmony) and voice 2 (melody)."""
    audio = new_engine(volume, rate)
    audio.begin_game()
    run(audio, 300)                            # the tune is 253 frames, the rest is its tail
    return audio, [('READY! tune (9695 melody, 96B6 harmony)', 0, 253)]


def scene_tunes(volume: float, rate: int):
    """Every entry of the song tables, played one at a time.

    364E-366A picks the intermission mask's entry from the board byte, which is still the board
    being cleared: 1 -> Act I (clearing round 2), 4 -> Act II (round 5), anything else -> Act III
    (rounds 9, 13, 17).  The startup mask always uses entry 0.  Voice 3 has no tune to play.
    """
    plan = (('startup   9695 / 96B6', 0, 0x01, 253),
            ('act 1     96D6 / 9719', 1, 0x02, 513),
            ('act 2     3C58 / 3BD4', 4, 0x02, 257),
            ('act 3     974F / 9772', 8, 0x02, 297))
    audio = new_engine(volume, rate)
    items = []
    for name, board, mask, length in plan:
        audio.engine.reset()                   # 2DF4-2E1A + 0A7C: nothing armed anywhere
        audio.engine.set_level(board)          # 4E13
        audio.engine.set_songs(mask)           # 3619-361C
        run(audio, GAP)
        items.append((name, sample_to_frame(audio, len(audio.captured)), length))
        run(audio, length + GAP)
        audio.engine.clear_songs()
    return audio, items


def scene_effects(volume: float, rate: int):
    """Each record on its own channel, armed by the ROM's own trigger."""
    cues = [
        ('dot eaten, variant A (3B80)', lambda a: a.dot_eaten(0), 16, None),
        ('dot eaten, variant B (3B88)', lambda a: a.dot_eaten(1), 16, None),
        ('energizer / frightened tone (3B68)', lambda a: a.energizer_eaten(), 90,
         lambda a: a.frightened_end()),
        ('frightened flash tone (3B78)', lambda a: a.flash_tone(True), 40,
         lambda a: a.flash_tone(False)),
        ('eyes walking home (3B70)', lambda a: a.eyes_returning(True), 60,
         lambda a: a.eyes_returning(False)),
        ('fruit eaten (3B90)', lambda a: a.fruit_eaten(), 40, None),
        ('fruit bounce (3BA8)', lambda a: a.fruit_bounce(), 16, None),
        ('ghost eaten (3B98)', lambda a: a.ghost_eaten(), 40, None),
        ('death (3BA0)', lambda a: a.died(), 80, None),
        ('extra life (3B30)', lambda a: a.extra_life(), 130, None),
        ('credit (3B38 -- never fired here)', lambda a: a.credit(), 40, None),
    ]
    siren_pills = (0, 120, 185, 215, 230)      # pills eaten: 116 / 180 / 212 / 228 change level

    audio = new_engine(volume, rate)
    items = []
    for name, arm, length, stop in cues:
        audio.level_cleared()
        run(audio, GAP)
        arm(audio)
        items.append((name, sample_to_frame(audio, len(audio.captured)), length))
        run(audio, length)
        if stop:
            stop(audio)
        run(audio, GAP)

    for pills in siren_pills:
        audio.level_cleared()
        run(audio, GAP)
        items.append(('siren level %d (%d pills eaten)' % (siren_pills.index(pills), pills),
                      sample_to_frame(audio, len(audio.captured)), 120))
        for _ in range(120):                   # 0E6C-0EAB recomputes it every play frame
            audio.siren(pills)
            audio.end_frame()
        audio.level_cleared()
        run(audio, GAP)
    return audio, items


def scene_play(volume: float, rate: int, frames: int, level: int):
    """A whole round through the player's own input path, so the triggers are the real ones."""
    audio = new_engine(volume, rate)
    game = Game(audio=audio)                   # __init__ arms the READY! tune, as 066C does
    game.load_level(level)                     # state 'ready': the tune plays before the ghosts move
    pilot = Autopilot(game)

    marks = []                                 # (state, frame it changed at)
    previous = None
    for frame in range(frames):
        if game.state == 'play':
            pilot.tick()                       # pacman.press(), never a hand-posed state
        game.tick()                            # Game.tick ends by ticking the chip
        if game.state != previous:
            marks.append((game.state, frame))
            previous = game.state

    items = []
    for i, (state, start) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else frames
        name = 'READY! tune' if state == 'ready' else state
        items.append((name, start, max(1, end - start)))
    return audio, items


# ------------------------------------------------------------------------ emit
def write_wav(audio: AudioEngine, path: str) -> int:
    samples = audio.captured
    with wave.open(path, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(audio.rate)
        out.writeframes(bytes(samples))
    return len(samples)


def peak_of(samples) -> int:
    return max(max(samples), -min(samples))


def report(items, total: int, rate: int, peak: int) -> None:
    for name, start_frame, length in items:
        print('  %-44s starts %6.2f s  runs %5.2f s' % (name, start_frame / C.FPS, length / C.FPS))
    print('  %-44s %9d samples  %5.2f s  peak %d' % ('(whole file)', total, total / rate, peak))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0].split(':', 1)[0])
    ap.add_argument('scenes', nargs='*', default=['ready'],
                    choices=('ready', 'tunes', 'effects', 'play'),
                    help='what to render (default: ready)')
    # Outside the repo by default: the project carries no audio files, and this tool's output
    # is a listening aid, not an asset.  Point --out somewhere else if you want to keep them.
    ap.add_argument('--out', default=os.path.join(tempfile.gettempdir(), 'mspac-audio'),
                    help='output directory (default %(default)s)')
    ap.add_argument('--volume', type=float, default=DEFAULT_VOLUME,
                    help='master volume, 0 to 1 (default %(default)s)')
    ap.add_argument('--rate', type=int, default=MIXER_RATE, help='WAV sample rate')
    ap.add_argument('--frames', type=int, default=1800, help='length of the --play scene, in frames')
    ap.add_argument('--level', type=int, default=1, help='round number for the --play scene')
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for scene in args.scenes:
        if scene == 'ready':
            audio, items = scene_ready(args.volume, args.rate)
        elif scene == 'tunes':
            audio, items = scene_tunes(args.volume, args.rate)
        elif scene == 'effects':
            audio, items = scene_effects(args.volume, args.rate)
        else:
            audio, items = scene_play(args.volume, args.rate, args.frames, args.level)
        total = write_wav(audio, os.path.join(args.out, '%s.wav' % scene))
        print('%s/%s.wav' % (args.out, scene))
        report(items, total, audio.rate, peak_of(audio.captured))


if __name__ == '__main__':
    main()
