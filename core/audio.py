"""Audio output: the arcade's own sound chip, driven by the arcade's own sound routines.

Everything you hear here is generated the way the arcade generated it.  `core.wsg` models
the NAMCO 3-voice waveform chip (96 kHz clock) and Ms. Pac-Man's VBLANK sound handlers
opcode by opcode; this class runs one of those frames per arcade frame, resamples the
chip's 96 kHz stream down to the mixer rate, and feeds gap-free chunks to pygame's mixer.
Nothing is pre-rendered, no sound effect is a sample, and no audio file is ever loaded.

Trigger names match the ROM sites 1:1 (see `docs/MS-PAC-SPEC.md`, "Sound"):

    begin_game()              066C-0670  the READY! tune, voice 1 harmony + voice 2 melody
    start_intermission_songs() 3619-361C the round-change tune
    level_cleared()           0A2C-0A7C  voice 2/3 effect masks and both song masks off
    set_level_byte(level)     0A90-0A93  4E13, the 0-based board byte
    siren(pills_eaten)        0E6C-0EAB  every play frame; also mutes the ghosts' tones
                                         while the death animation runs
    energizer_eaten()         1AC1       frightened tone on, flash tone off
    frightened_end()          13D5       frightened + flash tones off
    flash_tone(on)            0AEB/0AF7  toggles with the white/blue flash
    eyes_returning(on)        128B/1112  on while any eaten ghost is walking home
    dot_eaten(pills_eaten)    1A06-1A18  variant A/B alternate on the pill counter's parity
    fruit_eaten()             19C8
    fruit_bounce()            8726       one thump per 16-frame step of the fruit's path
    ghost_eaten()             1783
    died()                    12F9
    extra_life()              2B3A
    credit()                  02F7
"""

from __future__ import annotations

import array
import time

try:
    import pygame
except ImportError:                       # headless / no audio device: simulate only
    pygame = None

from . import constants as C
from . import soundrom as R
from . import wsg

# ---------------------------------------------------------------- mixer settings
MIXER_RATE = 48000            # the chip runs at 96 kHz, so this is an exact 2:1
MIXER_BUFFER = 512
DEFAULT_VOLUME = 0.75

# The chip's mono sum is 3 voices x (waveform +-8) x volume 15.
FULL_SCALE = 3 * 8 * 15

# Keep this many frames of samples queued ahead of the mixer so that a late frame
# callback cannot open an audible gap, and drop the oldest samples if the game stalls
# for longer than that (a paused window, a mode switch) so latency cannot grow.
MIN_LEAD_FRAMES = 3
MAX_LEAD_FRAMES = 8


class AudioEngine:
    """Runs the ROM's sound engine at 60 Hz and plays it through the mixer."""

    def __init__(self, volume: float = DEFAULT_VOLUME, enable_output: bool = True,
                 rate: int = MIXER_RATE, capture: bool = False) -> None:
        self.engine = wsg.SoundEngine()
        self.enable_output = enable_output
        self.capture = capture
        self.captured: array.array | None = array.array('h') if capture else None
        self.enabled = False                  # True while the mixer is live
        self.error: str | None = None         # why the mixer is not live, if it is not
        self._volume = 0.0
        self.volume = volume                  # applies the gain as well
        self.requested_rate = rate
        self.rate = rate
        self._channel = None
        if enable_output:
            self._open_mixer()
        # resampler state
        self._src: list[int] = []             # the chip's samples not yet resampled
        self._src_base = 0                    # absolute index of _src[0]
        self._out_total = 0                   # output samples produced so far
        self._carry = 0                       # samples-per-frame remainder
        # output queue
        self._pending = array.array('h')      # mixer-rate samples waiting to be played
        self._chunk_end: float | None = None  # wall time the current chunk finishes

    # ------------------------------------------------------------------ volume
    @property
    def volume(self) -> float:
        return self._volume

    @volume.setter
    def volume(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        self._volume = value
        self._gain = value * 32767.0 / FULL_SCALE

    # ------------------------------------------------------------------ mixer
    def _open_mixer(self) -> None:
        """(Re)initialise pygame's mixer at our rate; degrade to silence if there is none."""
        if pygame is None:
            self.enabled = False
            return
        want = (self.requested_rate, -16, 1)
        try:
            if pygame.mixer.get_init() != want:
                pygame.mixer.quit()
                pygame.mixer.pre_init(self.requested_rate, -16, 1, MIXER_BUFFER)
                pygame.mixer.init()
            live = pygame.mixer.get_init()
            if live is None:
                raise pygame.error('mixer unavailable')
            self.rate = live[0]
            pygame.mixer.set_reserved(1)
            self._channel = pygame.mixer.Channel(0)
            self.enabled = True
        except Exception as exc:              # no audio device, or SDL refused the settings
            self.error = f'mixer: {exc}'
            self.enabled = False
            self._channel = None
            self.rate = self.requested_rate

    def set_enabled(self, on: bool) -> None:
        """Mute/unmute.  The chip keeps ticking either way, exactly like the arcade."""
        if not self.enable_output:
            self.enabled = False
            return
        if on and not self.enabled:
            self._open_mixer()
        self.enabled = bool(on)
        if not self.enabled:
            self._pending = array.array('h')
            self._chunk_end = None
            if self._channel is not None:
                try:
                    self._channel.stop()
                except Exception:
                    pass

    # ------------------------------------------------------------------ frames
    def end_frame(self) -> None:
        """One arcade frame: run VBLANK's sound handlers, then push the chip's clocks."""
        self.engine.step()
        if not (self.enabled or self.capture):
            return
        samples = self.engine.chip.render(wsg.TICKS_PER_FRAME)
        self._resample(samples)
        if self.enabled:
            self._flush(time.monotonic())

    # Backwards-compatible alias used by older call sites.
    def frame(self) -> None:
        self.end_frame()

    # ------------------------------------------------------------------ resampler
    def _out_frames(self) -> int:
        """How many mixer samples one 60 Hz frame must yield (exact, no drift)."""
        self._carry += self.rate
        out = self._carry // C.FPS
        self._carry -= out * C.FPS
        return out

    def _resample(self, samples: list[int]) -> None:
        """96 kHz -> mixer rate with exact absolute phase (linear interpolation)."""
        self._src.extend(samples)
        out_n = self._out_frames()
        if out_n <= 0:
            return
        step = wsg.CHIP_HZ / self.rate        # chip clocks per mixer sample
        src = self._src
        base = self._src_base
        last = len(src) - 1
        gain = self._gain
        out = array.array('h', [0]) * out_n
        keep_from = 0
        for j in range(out_n):
            pos = (self._out_total + j) * step
            whole = int(pos)
            i = whole - base
            if i < 0:
                i, whole = 0, base
            elif i > last:
                i, whole = last, base + last
            frac = pos - whole
            a = src[i]
            value = a + (src[i + 1] - a) * frac if i < last else a
            value = int(value * gain)
            out[j] = 32767 if value > 32767 else (-32768 if value < -32768 else value)
            keep_from = i
        self._out_total += out_n
        if keep_from > 256:                   # drop the samples we have already read
            del src[:keep_from]
            self._src_base = base + keep_from
        if self.captured is not None:
            self.captured.extend(out)
        if self.enabled:
            self._pending.extend(out)

    # ------------------------------------------------------------------ output
    def _flush(self, now: float) -> None:
        """Hand the mixer one whole chunk at a time, timed off the wall clock."""
        per_frame = self.rate // C.FPS
        if len(self._pending) < per_frame * MIN_LEAD_FRAMES:
            return
        if self._chunk_end is not None and now < self._chunk_end:
            return                            # the current chunk is still playing
        if self._chunk_end is not None and now - self._chunk_end > MAX_LEAD_FRAMES / C.FPS:
            # We fell behind by more than the lead: throw the old samples away so the
            # audio stays in step with the picture.
            self._pending = array.array('h')
            self._chunk_end = None
        samples = bytes(self._pending)
        self._pending = array.array('h')
        try:
            self._channel.play(pygame.mixer.Sound(buffer=samples))
        except Exception as exc:
            self.error = f'play: {exc}'
            self.enabled = False
            return
        self._chunk_end = now + (len(samples) // 2) / self.rate

    # ------------------------------------------------------------------ triggers
    def begin_game(self) -> None:
        """066C-0670: a new game arms the startup song on voice 1 (harmony) and 2 (melody)."""
        self.engine.reset()
        self.engine.set_songs(R.SONG_STARTUP)

    def start_intermission_songs(self) -> None:
        """3611-361C: the round-change tune (never during attract mode)."""
        self.engine.set_songs(R.SONG_INTERMISSION)

    def level_cleared(self) -> None:
        """0A2C-0A7C: the ghosts' two effect masks and both song masks go off.

        4E13 is *not* bumped here, and that is what makes the round-change tune match the cut
        scene.  0A3B dispatches the intermission on the board byte as it still stands (the round
        being cleared), 3611 then arms the tune, and 364E picks it from that same byte.  The
        increment happens later, at 0A90-0A93, i.e. our `set_level_byte` when the next board is
        about to be drawn.
        """
        self.engine.clear_effects(1)          # 0A2C clears 4EAC (the ghosts' channel)
        self.engine.clear_effects(2)          # 0A35 clears 4EBC
        self.engine.clear_songs()             # 0A75/0A7C clear 4ECC/4EDC

    def set_level_byte(self, level: int) -> None:
        self.engine.set_level(level)

    def siren(self, pills_eaten: int) -> None:
        """0E6C-0EAB: recompute the siren level from the pill counter every frame."""
        self.engine.set_siren_bit(R.siren_bit_for_pills(pills_eaten))

    def suppress_ghost_effects(self) -> None:
        """0E6C-0E73: while the death animation runs, the ghosts' channel is silenced."""
        self.engine.clear_effects(1)

    def energizer_eaten(self) -> None:
        self.engine.set_effect(1, R.CH2_ENERGIZER)
        self.engine.clear_effect(1, R.CH2_FLASHING_TONE)

    def frightened_end(self) -> None:
        self.engine.clear_effect(1, R.CH2_ENERGIZER)
        self.engine.clear_effect(1, R.CH2_FLASHING_TONE)

    def flash_tone(self, on: bool) -> None:
        if on:
            self.engine.set_effect(1, R.CH2_FLASHING_TONE)
        else:
            self.engine.clear_effect(1, R.CH2_FLASHING_TONE)

    def eyes_returning(self, on: bool) -> None:
        if on:
            self.engine.set_effect(1, R.CH2_EYES_RETURNING)
        else:
            self.engine.clear_effect(1, R.CH2_EYES_RETURNING)

    def dot_eaten(self, pills_eaten: int) -> None:
        """1A06-1A18: `rrca; jr c` on the pill counter - odd uses variant 2, even variant 1."""
        if pills_eaten & 1:
            self.engine.clear_effect(2, R.CH3_DOT_1)
            self.engine.set_effect(2, R.CH3_DOT_2)
        else:
            self.engine.set_effect(2, R.CH3_DOT_1)
            self.engine.clear_effect(2, R.CH3_DOT_2)

    def fruit_eaten(self) -> None:
        self.engine.set_effect(2, R.CH3_FRUIT)

    def fruit_bounce(self) -> None:
        self.engine.set_effect(2, R.CH3_FRUIT_BOUNCE)

    def ghost_eaten(self) -> None:
        self.engine.set_effect(2, R.CH3_GHOST_EATEN)

    def died(self) -> None:
        self.engine.set_effect(2, R.CH3_DEATH)

    def extra_life(self) -> None:
        self.engine.set_effect(0, R.CH1_EXTRA_LIFE)

    def credit(self) -> None:
        self.engine.set_effect(0, R.CH1_CREDIT)
