"""The sound chip, the ROM's sound routines, and how the game drives them.

Every expectation here is either a ROM fact (a table byte, a Z80 address, the chip's
clock) or a number that follows from those by arithmetic that is written out in the
test.  Nothing is asserted against a recording, and no expectation was copied off our
own output: where a value is pinned numerically it is because the ROM bytes plus the
chip's formula produce it.

Chip model (MAME `namco.cpp` + `pacman.cpp`):
    clock 18.432 MHz / 6 / 32 = 96 kHz, 20-bit phase counter, 32-sample PROM,
    sample = (PROM[nibble] & 0x0F) - 8, output = sample * volume, summed for three
    voices with unity gain and no filtering.
"""
import unittest
import zlib

from core import audio as A
from core import constants as C
from core import levels as L
from core import soundrom as R
from core import wsg
from core.game import Game


# ------------------------------------------------------------------ helpers
def pitch_at(channel, bit, frame, frames=None):
    """Arm one effect record and return its pitch (Hz) at `frame`."""
    engine = wsg.SoundEngine()
    engine.set_effect(channel, bit)
    for f in range(frame + 1):
        engine.step()
    return engine.pitch_hz(channel)


def effect_track(channel, bit, frames):
    engine = wsg.SoundEngine()
    engine.set_effect(channel, bit)
    pitches, volumes, masks = [], [], []
    for _ in range(frames):
        engine.step()
        pitches.append(round(engine.pitch_hz(channel), 1))
        volumes.append(engine.volume(channel))
        masks.append(engine.channels[channel].effect_mask)
    return pitches, volumes, masks


def song_track(mask, level, frames, channel):
    engine = wsg.SoundEngine()
    engine.set_level(level)
    engine.set_songs(mask)
    pitches, volumes = [], []
    for _ in range(frames):
        engine.step()
        pitches.append(round(engine.pitch_hz(channel), 1))
        volumes.append(engine.volume(channel))
    return engine, pitches, volumes


def song_terminates(entry, channel_index, cap=3000):
    """Play one real song in isolation and report how many frames it lasts."""
    engine = wsg.SoundEngine()
    channel = engine.channels[channel_index]
    channel.song_table = (entry,)
    channel.set_song_mask(0x01)
    for frame in range(cap):
        engine.step()
        if channel.song_mask == 0:
            return frame + 1
    return None


class Recorder:
    """Stand-in for AudioEngine that records which semantic trigger ran when."""

    def __init__(self):
        self.calls = []
        self.enabled = True
        self.frames = 0

    def _log(self, name, *args):
        self.calls.append((name,) + args)

    calls_of = lambda self, name: [c for c in self.calls if c[0] == name]  # noqa: E731

    def end_frame(self):
        self.frames += 1

    frame = end_frame

    def begin_game(self):
        self._log('begin_game')

    def start_intermission_songs(self):
        self._log('intermission_songs')

    def level_cleared(self):
        self._log('level_cleared')

    def set_level_byte(self, level):
        self._log('set_level_byte', level)

    def siren(self, pills):
        self._log('siren', pills)

    def suppress_ghost_effects(self):
        self._log('suppress_ghost_effects')

    def energizer_eaten(self):
        self._log('energizer_eaten')

    def frightened_end(self):
        self._log('frightened_end')

    def flash_tone(self, on):
        self._log('flash_tone', on)

    def eyes_returning(self, on):
        self._log('eyes_returning', on)

    def dot_eaten(self, pills):
        self._log('dot_eaten', pills)

    def fruit_eaten(self):
        self._log('fruit_eaten')

    def fruit_bounce(self):
        self._log('fruit_bounce')

    def ghost_eaten(self):
        self._log('ghost_eaten')

    def died(self):
        self._log('died')

    def extra_life(self):
        self._log('extra_life')

    def credit(self):
        self._log('credit')


def eat_dots(game, n):
    """Clear pellets directly, bypassing the play loop - for tests that do not care
    which ROM site the sound trigger would have come from."""
    for pellet in list(game.maze.pellets_remaining)[:n]:
        game.maze.eat_pellet(*pellet)
        game.on_dot_eaten()


def eat_one_dot(game):
    """Eat the next plain dot through `Game.eat_check`, which is where the ROM's own
    triggers live (1A06-1A18 waka, 1AC1 energizer): park Pac-Man on the tile and let the
    play loop's own check eat it."""
    tx, ty = next(t for t in game.maze.dots if t in game.maze.pellets_remaining)
    game.pacman.set_pos(*game.pacman.tile_centre(tx, ty))
    game.eat_check()


# =============================================================== chip timing
class ChipTiming(unittest.TestCase):
    def test_the_chip_clock_is_96_khz_and_1600_clocks_per_arcade_frame(self):
        """pacman.cpp: NAMCO_WSG(18.432_MHz_XTAL / 6 / 32); one VBLANK = 1/60 s."""
        self.assertEqual(wsg.CHIP_HZ, 18432000 // 6 // 32)
        self.assertEqual(wsg.CHIP_HZ, 96000)
        self.assertEqual(wsg.TICKS_PER_FRAME, 1600)

    def test_our_96_khz_model_is_mames_192_khz_model(self):
        """namco.cpp `device_clock_changed` doubles the chip clock until it reaches its 192 kHz
        internal rate and sets `m_f_fracbits = clock_multiple + 15`, so MAME steps the PROM at
        (counter >> 16) with a 192 kHz counter while we step it at (counter >> 15) with a 96 kHz
        counter.  Same samples, same instants, half the work."""
        self.assertEqual(wsg.WAVE_SHIFT, 15)                      # our counter units per PROM step
        self.assertEqual(1 << wsg.WAVE_SHIFT, 32768)
        self.assertEqual(wsg.TICKS_PER_FRAME * 2, 192000 // C.FPS)   # MAME renders 3200 per frame
        for freq in (1, 87 << 2 << 4, (1 << 20) - 1):
            ours = wsg.CHIP_HZ * freq / (1 << 20)
            mame = 192000 * freq / (1 << 21)
            self.assertAlmostEqual(ours, mame, places=9, msg=f'freq {freq}')
        # One PROM step of the slowest possible note takes the same 341 ms either way.
        self.assertAlmostEqual(1e6 * (1 << wsg.WAVE_SHIFT) / wsg.CHIP_HZ, 341333.33, places=2)
        self.assertAlmostEqual(1e6 * (1 << 16) / 192000, 1e6 * (1 << wsg.WAVE_SHIFT) / wsg.CHIP_HZ,
                               places=6)

    def test_pitch_is_frequency_times_clock_over_2_pow_20(self):
        chip = wsg.NamcoWsg()
        chip.write(0x16, 0x0C)          # CH2 nibble 1 -> 0x0C << 4
        chip.write(0x17, 0x05)          # CH2 nibble 2 -> 0x05 << 8
        self.assertEqual(chip.frequency[1], 0x05C0)
        self.assertAlmostEqual(chip.pitch_hz(1), 0x05C0 * 96000 / 1048576, places=9)
        # 5568 is the first READY! note: 87 << 2 (octave) << 4 (voice 2 nibble weight)
        self.assertAlmostEqual(5568 * 96000 / 1048576, 509.765625, places=6)


# =============================================================== chip registers
class ChipRegisters(unittest.TestCase):
    def test_register_map_matches_the_roms_latch(self):
        """009d-00a6 copies 4E8C-4E9B to ports 5050-505F, which are registers 0x10-0x1f.
        Each voice therefore has four frequency nibbles and one volume nibble, and the three
        waveform-select registers are 5045/504A/504F."""
        self.assertEqual(wsg.WAVE_PORTS, (0x05, 0x0a, 0x0f))
        self.assertEqual(wsg.NIBBLE_BASE, (0, 6, 11))
        self.assertEqual(wsg.VOLUME_SLOT, (5, 10, 15))
        self.assertEqual(wsg.LATCH_INDICES, range(0x10))
        self.assertEqual(wsg.CH1_FREQ4, 4)     # 4E90 <-> port 0x14

    def test_every_write_is_masked_to_one_nibble(self):
        """pacman_sound_w: `data &= 0x0f` before anything else."""
        chip = wsg.NamcoWsg()
        chip.write(0x15, 0x1F)
        self.assertEqual(chip.volume[0], 15)
        chip.write(0x05, 0x12)
        self.assertEqual(chip.regs[0x05], 0x02)
        self.assertEqual(chip.wave[0], 2)

    def test_writing_an_unchanged_register_does_nothing(self):
        chip = wsg.NamcoWsg()
        chip.write(0x16, 0x03)
        before = (chip.frequency[1], chip.volume[1], chip.wave[1])
        chip.write(0x16, 0x03)
        chip.write(0x16, 0x13)          # masks to 3: same value -> early return
        self.assertEqual((chip.frequency[1], chip.volume[1], chip.wave[1]), before)

    def test_waveform_select_uses_the_low_three_bits(self):
        chip = wsg.NamcoWsg()
        chip.write(0x0a, 0x0F)
        self.assertEqual(chip.wave[1], 7)
        chip.write(0x0a, 0x08)
        self.assertEqual(chip.wave[1], 0)

    def test_voice_1_frequency_is_unscaled_and_voices_2_and_3_are_shifted_by_4(self):
        """Voice 1 owns register 0x10, so its four ROM nibbles land on bits 0-15.  Voices 2
        and 3 have no 0x10-equivalent, so their four nibbles land on bits 4-19."""
        chip = wsg.NamcoWsg()
        for channel in range(3):
            base = wsg.NIBBLE_BASE[channel]
            for i, nibble in enumerate((0x4, 0x3, 0x2, 0x1)):   # hl = 0x1234, low nibble first
                chip.write(0x10 + base + i, nibble)
        self.assertEqual(chip.frequency[0], 0x1234)
        self.assertEqual(chip.frequency[1], 0x1234 << 4)
        self.assertEqual(chip.frequency[2], 0x1234 << 4)

    def test_voice_1_top_nibble_is_the_roms_fifth_latch_byte(self):
        """4E90 (port 0x14) is voice 1's bits 16-19; 2D3F-2D40 forces it to 0 every frame,
        so a CH1 frequency can never exceed 16 bits."""
        chip = wsg.NamcoWsg()
        chip.write(0x14, 0x02)
        self.assertEqual(chip.frequency[0], 2 << 16)
        engine = wsg.SoundEngine()
        engine.set_effect(0, 0)                       # extra life, which writes nibbles
        for _ in range(5):
            engine.step()
            self.assertEqual(engine.latch[wsg.CH1_FREQ4], 0)
            self.assertLess(chip.frequency[0] if False else engine.chip.frequency[0], 1 << 16)


# =============================================================== chip output
class ChipOutput(unittest.TestCase):
    def test_silent_voices_are_never_advanced(self):
        """namco sound_stream_update skips a voice whose volume register is 0."""
        chip = wsg.NamcoWsg()
        chip.write(0x05, 0)
        out = chip.render(100)
        self.assertEqual(out, [0] * 100)
        self.assertEqual(chip.counter[0], 0)

    def test_zero_frequency_holds_its_current_sample(self):
        """A frequency register of 0 means the counter never advances: the voice holds the
        sample it is sitting on (MAME advances it by 0)."""
        chip = wsg.NamcoWsg()
        chip.write(0x0f, 7)
        chip.write(0x1f, 15)
        chip.counter[2] = 31 << 15           # sitting on the last sample of waveform 7
        held = ((R.WAVE_ROM[7 * 32 + 31] & 0x0F) - 8) * 15
        out = chip.render(40)
        self.assertEqual(set(out), {held})
        self.assertEqual(chip.counter[2], 31 << 15)

    def test_one_chip_clock_yields_exactly_one_sample(self):
        chip = wsg.NamcoWsg()
        chip.write(0x05, 0)
        chip.write(0x15, 15)
        chip.frequency[0] = 12345
        self.assertEqual(len(chip.render(1600)), 1600)
        self.assertEqual(len(chip.render(1)), 1)

    def test_the_counter_is_20_bits_wide(self):
        chip = wsg.NamcoWsg()
        chip.write(0x05, 0)
        chip.write(0x15, 15)
        chip.frequency[0] = 100000
        chip.counter[0] = (1 << 20) - 1
        chip.render(10)
        self.assertLess(chip.counter[0], 1 << 20)

    def test_output_is_the_raw_sum_of_three_voices_with_unity_gain(self):
        """pacman.cpp routes the chip to the speaker with `add_route(..., 1.0)`: no filter,
        no attenuation.  Full scale is 3 voices x 15 volume x (0x0F-8)."""
        self.assertEqual(A.FULL_SCALE, 3 * 8 * 15)               # 3 voices x +-8 x volume 15
        chip = wsg.NamcoWsg()
        for wave_port, vol_port in ((0x05, 0x15), (0x0a, 0x1a), (0x0f, 0x1f)):
            chip.write(wave_port, 7)         # waveform 7 starts at PROM byte 0x00 -> -8
            chip.write(vol_port, 15)
        self.assertEqual(chip.render(1)[0], 3 * (0 - 8) * 15)    # -360, the negative extreme
        chip.silence()
        for channel in range(3):
            chip.frequency[channel] = 1 << 15   # one clock per PROM step, all three in lockstep
        out = chip.render(32)                                    # one whole period, all 3 voices
        self.assertEqual(min(out), 3 * (0 - 8) * 15)
        self.assertEqual(max(out), 3 * (15 - 8) * 15)            # +315, the positive extreme
        self.assertTrue(all(abs(sample) <= A.FULL_SCALE for sample in out))

    def test_the_waveform_rom_is_the_audio_prom_and_its_mean_is_kept(self):
        """82s126.1m: 256 bytes = 8 waveforms x 32 4-bit samples."""
        self.assertEqual(len(R.WAVE_ROM), 256)
        self.assertEqual(zlib.crc32(R.WAVE_ROM), R.WAVE_ROM_CRC32)
        means = [sum((R.WAVE_ROM[w * 32 + i] & 0x0F) - 8 for i in range(32)) / 32
                 for w in range(8)]
        self.assertEqual(means[:4], [-1.0] * 4)
        self.assertEqual(means[4:], [-0.5] * 4)

    def test_there_is_no_dc_block_so_the_roms_own_offset_survives(self):
        """The hardware waveforms average -1 or -0.5, and MAME removes no DC.  The arcade
        output is therefore slightly negative, and so is ours; that is not a bug to fix."""
        for wave in range(8):
            chip = wsg.NamcoWsg()
            chip.write(0x0f, wave)
            chip.write(0x1f, 15)
            chip.frequency[2] = 1 << 15          # one clock per PROM step: exactly one period
            out = chip.render(32)
            expected_mean = sum((R.WAVE_ROM[wave * 32 + i] & 0x0F) - 8 for i in range(32)) * 15 / 32
            self.assertEqual(sum(out) / 32, expected_mean)
            self.assertNotEqual(sum(out), 0)
            self.assertEqual(min(out), -8 * 15)

    def test_full_scale_reached_by_a_waveform(self):
        chip = wsg.NamcoWsg()
        chip.write(0x0f, 12)                 # ascending ramp 00 01 ... 0F
        chip.write(0x1f, 15)
        chip.frequency[2] = 1 << 15
        out = chip.render(32)
        self.assertEqual(min(out), (0 - 8) * 15)
        self.assertEqual(max(out), (15 - 8) * 15)


# =============================================================== ROM tables
class RomSoundTables(unittest.TestCase):
    def test_effect_tables_are_eight_bytes_and_match_the_records_the_game_names(self):
        for table in (R.EFFECT_TABLE_1, R.EFFECT_TABLE_2, R.EFFECT_TABLE_3):
            for record in table:
                self.assertEqual(len(record), 8)
        self.assertEqual(len(R.EFFECT_TABLE_2), 8)     # siren x5, fright, eyes, flash
        self.assertEqual(len(R.EFFECT_TABLE_3), 6)     # dot x2, fruit, ghost, death, bounce
        self.assertEqual(len(R.EFFECT_TABLE_1), 2)     # extra life, credit

    def test_channel_1_has_only_two_records(self):
        """3B30/3B38: bits 0 and 1 are the only CH1 effects the ROM can select."""
        self.assertEqual((R.CH1_EXTRA_LIFE, R.CH1_CREDIT), (0, 1))
        self.assertTrue(all(bit < len(R.EFFECT_TABLE_1) for bit in (R.CH1_EXTRA_LIFE,
                                                                    R.CH1_CREDIT)))

    def test_duration_table_is_powers_of_two_and_note_table_starts_with_silence(self):
        self.assertEqual(list(R.DURATION_TABLE), [1 << i for i in range(8)])
        self.assertEqual(R.NOTE_FREQ_TABLE[0], 0)
        self.assertEqual(list(R.NOTE_FREQ_TABLE), sorted(R.NOTE_FREQ_TABLE))

    def test_song_tables_are_four_pointers_each(self):
        self.assertEqual(len(R.SONG_TABLE_1), 4)
        self.assertEqual(len(R.SONG_TABLE_2), 4)
        self.assertEqual(len(R.SONG_TABLE_3), 4)
        self.assertEqual(R.SONG_TABLE_2[0], R.SONG_BLOB_B_BASE)     # READY! melody at 9695

    def test_every_song_pointer_lands_inside_a_song_blob(self):
        for table in (R.SONG_TABLE_1, R.SONG_TABLE_2, R.SONG_TABLE_3):
            for entry in table:
                data, base = R.song_stream(entry)     # raises if it points nowhere
                self.assertTrue(base <= entry < base + len(data))

    def test_channel_3s_song_is_a_bare_terminator(self):
        """9796 is the byte after the last tune and it is 0xFF, so voice 3 cannot sing even
        if it were armed: the song ends in the frame it starts."""
        data, base = R.song_stream(R.SONG_TABLE_3[0])
        self.assertEqual(data[R.SONG_TABLE_3[0] - base], 0xFF)
        self.assertEqual(song_terminates(R.SONG_TABLE_3[0], 2), 1)

    def test_all_eight_real_songs_terminate(self):
        """Blob A's act-2 tunes loop through `F0`, yet each still reaches an `FF`."""
        for index, table in enumerate((R.SONG_TABLE_1, R.SONG_TABLE_2, R.SONG_TABLE_3)):
            for entry in set(table):
                frames = song_terminates(entry, index)
                self.assertIsNotNone(frames, f'song {entry:04X} never ended')
                self.assertLessEqual(frames, 600, f'song {entry:04X} ran {frames} frames')

    def test_the_act_two_songs_jump_with_absolute_addresses(self):
        """2F55 `F0 lo hi`: the operands are a Z80 address, and blob A uses two of them."""
        for target in (0x3BFB, 0x3C9D):
            data, base = R.song_stream(target)
            self.assertTrue(base <= target < base + len(data))


# =============================================================== READY! tune
class ReadyTune(unittest.TestCase):
    """066C-0670 arms bit 0 of both song masks; 364E then selects table entry 0."""

    def setUp(self):
        self.engine, self.melody, self.harmony = song_track(R.SONG_STARTUP, 0, 40, 1)
        _, self.ch1, self.ch1_volumes = song_track(R.SONG_STARTUP, 0, 40, 0)

    def test_the_melody_starts_on_the_first_frame_after_the_control_bytes(self):
        self.assertAlmostEqual(self.melody[0], 509.8, places=1)      # 87 << 2 << 4
        self.assertAlmostEqual(self.melody[4], 568.4, places=1)
        self.assertAlmostEqual(self.melody[8], 638.7, places=1)
        self.assertAlmostEqual(self.melody[12], 679.7, places=1)

    def test_the_first_three_notes_last_four_frames_each(self):
        """0x41 0x43 0x45: byte >> 5 = 2 -> DURATION_TABLE[2] = 4 frames."""
        self.assertEqual(self.melody[:4], [self.melody[0]] * 4)
        self.assertEqual(self.melody[4:8], [self.melody[4]] * 4)
        self.assertEqual(self.melody[8:12], [self.melody[8]] * 4)
        self.assertNotEqual(self.melody[12], self.melody[8])

    def test_the_melody_holds_its_volume_while_the_harmony_fades(self):
        """9695 opens with `F3 0A F4 00` (volume 10, hold) and 96B6 with `F3 0A F4 02` (volume
        10, slide every 2nd frame).  The slide re-arms from the stored `F3` level at every new
        note, so the harmony falls twice per four-frame note while the melody stays at 10."""
        _, _, melody_volumes = song_track(R.SONG_STARTUP, 0, 12, 1)
        self.assertEqual(set(melody_volumes), {10})
        self.assertEqual(self.ch1_volumes[:8], [10, 9, 9, 8, 10, 9, 9, 8])

    def test_the_harmony_is_voice_1_and_sits_eight_times_below_the_melody_word(self):
        """The ROM writes both tunes the same way, but voice 1's four nibbles land on bits 0-15
        while voice 2's land on bits 4-19, which is 16x.  96B6 then asks for `F2 03` where 9695
        asks for `F2 02`, and that extra octave takes half of it back: the harmony lands exactly
        eight times (three octaves) below the melody word.  That is the arcade's own mix, so it
        is ours too."""
        engine = wsg.SoundEngine()
        engine.set_songs(R.SONG_STARTUP)
        for _ in range(13):
            engine.step()
        self.assertEqual(engine.chip.frequency[0], 116 << 3)         # NOTE_FREQ_TABLE[6] << 3
        self.assertEqual(engine.chip.frequency[1], 116 << 2 << 4)    # same note, one octave less
        self.assertEqual(engine.chip.frequency[1], engine.chip.frequency[0] * 8)
        self.assertAlmostEqual(engine.pitch_hz(0), 84.9609375, places=6)
        self.assertAlmostEqual(engine.pitch_hz(1), 679.6875, places=6)

    def test_the_harmony_opens_with_zero_pitch_notes(self):
        """96B6: `50 70` are not ROM rests (a rest has all five low bits clear; these have bit 4
        set).  Their low *nibbles* are 0, so they index NOTE_FREQ_TABLE[0] = 0 - notes with a
        duration (4 + 8 frames) and no pitch, which leaves voice 1 silent for 12 frames."""
        self.assertEqual(self.ch1[:12], [0.0] * 12)
        self.assertEqual(self.ch1[12], 85.0)

    def test_the_two_voices_use_different_waveforms(self):
        """9695 arms `F1 00`, 96B6 arms `F1 02`."""
        self.assertEqual(self.engine.chip.wave[1], 0)
        self.assertEqual(self.engine.chip.wave[0], 2)

    def test_the_tune_ends_by_itself(self):
        engine = wsg.SoundEngine()
        engine.set_songs(R.SONG_STARTUP)
        self.assertEqual(song_terminates(R.SONG_TABLE_2[0], 1), 253)
        self.assertEqual(song_terminates(R.SONG_TABLE_1[0], 0), 253)
        for _ in range(300):
            engine.step()
        self.assertEqual(engine.channels[0].song_mask, 0)
        self.assertEqual(engine.channels[1].song_mask, 0)
        self.assertEqual(engine.pitch_hz(1), 0.0)

    def test_startup_mask_selects_entry_0_and_intermission_selects_by_board(self):
        """364E-366A: the intermission mask (bit 1) picks the tune from the board byte."""
        engine = wsg.SoundEngine()
        for board, expected in ((0, 3), (1, 1), (4, 2), (7, 3), (11, 3), (15, 3)):
            engine.set_level(board)
            self.assertEqual(engine.channels[1]._song_pointer(0x02), R.SONG_TABLE_2[expected],
                             f'board {board}')
            self.assertEqual(engine.channels[0]._song_pointer(0x02), R.SONG_TABLE_1[expected],
                             f'board {board}')
        # every other bit uses entry 0
        for bit in (0x01, 0x04, 0x08, 0x10):
            self.assertEqual(engine.channels[1]._song_pointer(bit), R.SONG_TABLE_2[0])

    def test_act_songs_are_the_longest_ones(self):
        self.assertEqual(song_terminates(R.SONG_TABLE_2[1], 1), 513)     # board byte 1 = round 2
        self.assertEqual(song_terminates(R.SONG_TABLE_2[3], 1), 297)     # board bytes 8, 12, 16


# =============================================================== song machinery
class SongMachinery(unittest.TestCase):
    """Drive `Channel.process_wave` over a synthetic stream so the F-bytes are exercised."""

    BASE = 0xF000

    def track(self, data, frames, channel_index=1):
        original = R.SONG_BLOBS
        R.SONG_BLOBS = ((self.BASE, bytes(data)),)
        try:
            engine = wsg.SoundEngine()
            channel = engine.channels[channel_index]
            channel.song_table = (self.BASE,)
            channel.set_song_mask(0x01)
            out = []
            for _ in range(frames):
                engine.step()
                out.append((round(engine.pitch_hz(channel_index), 1),
                            engine.volume(channel_index)))
            return engine, out
        finally:
            R.SONG_BLOBS = original

    def test_control_bytes_are_consumed_inside_one_frame(self):
        """Each F-byte handler `ret`s onto 2D6C, so the whole `F1 F2 F3 F4` prefix and the first
        note are all fetched in the first frame.  Note 0x41 = 87 << 2 (octave) << 4 (voice 2)."""
        engine, out = self.track([0xF1, 0x04, 0xF2, 0x02, 0xF3, 0x0A, 0xF4, 0x01, 0x41, 0xFF], 2)
        channel = engine.channels[1]
        self.assertEqual(channel.wave[wsg.W_SEL], 0x04)
        self.assertEqual(channel.wave[wsg.W_OCTAVE], 0x02)
        self.assertEqual(channel.wave[wsg.W_VOL_LEVEL], 0x0A)
        self.assertEqual(channel.wave[wsg.W_TYPE], 0x01)
        self.assertAlmostEqual(out[0][0], 509.8, places=1)
        # 2DA5 stores the `F3` level and 2DD7 calls the slide in the same frame, so kind 1 has
        # already taken one off the 10 before the latch is written.
        self.assertEqual([v for _, v in out], [9, 8])

    def test_f5_to_fe_are_no_ops_that_keep_fetching(self):
        _, out = self.track([0xF5, 0xF6, 0xF9, 0xFE, 0xF2, 0x02, 0x41, 0xFF], 2)
        self.assertAlmostEqual(out[0][0], 509.8, places=1)     # same frame, no lost note

    def test_f0_moves_the_stream_to_an_absolute_address(self):
        """2F55-2F64: the two bytes after `F0` become (ix+06)(ix+07) outright, so the stream can
        restart at any Z80 address - which is how blob A's act-2 tunes loop.  The handler `ret`s
        back onto 2D6C, so the jump and the note it lands on both happen in the same frame and the
        bytes it steps over are never fetched at all."""
        engine, out = self.track([0xF2, 0x02,                      # 0xF000-0xF001: octave + 2
                                  0xF3, 0x0A,                      # 0xF002-0xF003: note volume 10
                                  0xF0, 0x08, 0xF0,                # 0xF004: jump to 0xF008
                                  0x43,                            # 0xF007: never fetched
                                  0x45, 0xFF], 6)                 # 0xF008: the note that plays
        channel = engine.channels[1]
        # 2D73-2D77 increments the pointer and stores it back *before* the fetched byte is even
        # compared with 0xF0, so once the `FF` at 0xF009 has been read the stored pointer sits one
        # past it - the hardware keeps fetching junk from 0xF00A, it just never latches it.
        self.assertEqual(channel.wave[wsg.W_OFFSET1], 0x0A)
        self.assertEqual(channel.wave[wsg.W_OFFSET2], 0xF0)
        self.assertAlmostEqual(out[0][0], 109 * 4 * 16 * 96000 / 1048576, places=1)   # 638.7 Hz
        self.assertEqual([p for p, _ in out[:4]], [638.7] * 4)  # 0x45: pitch 5, duration index 2
        self.assertEqual(out[4][0], 0.0)                        # 0xFF at 0xF009 ends the song
        self.assertEqual(channel.song_mask, 0)

    def test_octave_bit_in_the_note_byte_adds_one_to_the_shift(self):
        """2DDC-2DE5: the shift is bit 4 of the note byte 2DA6 last stored in (ix+0d), plus the
        `F2` add.  Bit 5 is a *duration* index, so 0x69 is the same pitch as 0x49 held for twice as
        long, while 0x59 is the octave above it.  NOTE_FREQ_TABLE[9] = 0x8A = 138."""
        _, low = self.track([0xF3, 0x0A, 0xF2, 0x02, 0x49, 0xFF], 5)    # 138 << (0+2) << 4
        _, high = self.track([0xF3, 0x0A, 0xF2, 0x02, 0x59, 0xFF], 5)   # 138 << (1+2) << 4
        _, long = self.track([0xF3, 0x0A, 0xF2, 0x02, 0x69, 0xFF], 9)   # duration index 3 -> 8
        self.assertAlmostEqual(low[0][0], 138 * 4 * 16 * 96000 / 1048576, places=1)    # 808.6
        self.assertAlmostEqual(high[0][0], 138 * 8 * 16 * 96000 / 1048576, places=1)   # 1617.2
        self.assertAlmostEqual(high[0][0] / low[0][0], 2.0, places=1)
        self.assertEqual([p for p, _ in long[:8]], [808.6] * 8)
        self.assertEqual(long[8][0], 0.0)                            # then 0xFF

    def test_a_rest_keeps_the_previous_pitch_but_not_the_previous_length(self):
        """2DA6-2DAA / 2DC9-2DD4: a byte with the low five bits clear re-arms the duration table
        but leaves (ix+0d) and (ix+0e) alone, so the pitch survives and the length does not."""
        _, out = self.track([0xF2, 0x00, 0x61, 0x20, 0xFF], 12)
        # 0x61: duration index 3 (8 frames), pitch index 1 (87 << 0 << 4).  0x20: rest, 2 frames.
        self.assertAlmostEqual(out[0][0], 87 * 16 * 96000 / 1048576, places=1)   # 127.4 Hz
        self.assertEqual(out[9][0], out[0][0])            # 8 frames + the rest's own 2 frames
        self.assertEqual(out[10][0], 0.0)                 # then FF ends the song

    def test_slide_type_8_clears_the_stored_volume_but_the_chip_still_hears_the_jump_table(self):
        """2DB0-2DB9 clears (ix+0f) when the slide type has bit 3, but 2F01 then dispatches to
        2F4D, a bare `ret` whose A is the low byte of the table entry itself (0x4D).  The note is
        not silent, it is played at the junk volume 13.  No real song uses `F4` >= 8."""
        engine, with_slide = self.track([0xF3, 0x0A, 0xF4, 0x08, 0x41, 0xFF], 1)
        _, plain = self.track([0xF3, 0x0A, 0xF4, 0x00, 0x41, 0xFF], 1)
        self.assertEqual(engine.channels[1].wave[wsg.E_VOL], 0)     # (ix+0f) really was cleared
        self.assertEqual(with_slide[0][1], 0x4D & 0x0F)
        self.assertEqual(plain[0][1], 10)

    def test_terminating_clears_the_mask_and_zeroes_the_latch(self):
        """2FAD-2FB7 clears the song mask, then the re-entry at 2D44 finds nothing current and
        2DF4-2E1A zeroes the voice's four nibbles and its volume byte."""
        engine, out = self.track([0xF3, 0x0A, 0x21, 0xFF], 3)   # 0x21 = 2 frames, then FF
        channel = engine.channels[1]
        self.assertEqual(channel.song_mask, 0)
        base = wsg.NIBBLE_BASE[1]
        self.assertEqual(engine.latch[base:base + 4], [0, 0, 0, 0])
        self.assertEqual(engine.latch[wsg.VOLUME_SLOT[1]], 0)

    def test_song_volume_only_outranks_the_effect_volume_while_the_song_is_armed(self):
        """2CC4-2D0B stores the wave volume *only* when W_NUM != 0."""
        engine = wsg.SoundEngine()
        engine.set_effect(1, 7)                        # flash tone, hold volume 8
        for _ in range(2):
            engine.step()
        self.assertEqual(engine.latch[wsg.VOLUME_SLOT[1]], 8)
        engine.set_songs(R.SONG_STARTUP)               # READY melody, hold volume 10
        engine.step()
        self.assertEqual(engine.latch[wsg.VOLUME_SLOT[1]], 10)
        engine.clear_songs()
        engine.step()
        self.assertEqual(engine.latch[wsg.VOLUME_SLOT[1]], 8)


# =============================================================== effect machinery
class EffectRecords(unittest.TestCase):
    def test_the_highest_armed_bit_wins(self):
        """2E1B-2E28 scans from 0x80 down, so one record plays per frame, the topmost one."""
        engine = wsg.SoundEngine()
        engine.set_siren_bit(0)
        engine.set_effect(1, 7)
        for _ in range(3):
            engine.step()
        self.assertEqual(engine.channels[1].effect_mask, 0x81)
        self.assertAlmostEqual(engine.pitch_hz(1), 750.0, places=1)      # the flash tone
        engine.clear_effect(1, 7)
        engine.step()                                                    # siren resumes
        self.assertEqual(engine.channels[1].effect_mask, 0x01)
        self.assertLess(engine.pitch_hz(1), 2100.0)

    def test_a_record_releases_and_the_next_one_starts_in_the_same_frame(self):
        """2E7E-2E86 clears the mask bit and re-enters 2DEE."""
        engine = wsg.SoundEngine()
        engine.set_effect(0, 0)          # extra life, 120 frames
        engine.set_effect(0, 1)          # credit, 14 frames -> plays first (bit 1)
        frames = []
        for f in range(15):
            engine.step()
            frames.append((round(engine.pitch_hz(0), 1), engine.volume(0),
                           engine.channels[0].effect_mask))
        self.assertEqual(frames[12][2], 0x03)
        self.assertEqual(frames[13], (375.0, 14, 0x01))     # extra life, same frame
        self.assertEqual(frames[14], (375.0, 13, 0x01))

    def test_repeat_counter_zero_means_forever(self):
        _, _, masks = effect_track(1, 0, 400)
        self.assertEqual(set(masks), {0x01})               # the siren never lets go

    def test_repeat_counter_arms_the_number_of_cycles(self):
        pitches, volumes, masks = effect_track(2, 3, 40)   # ghost eaten: E_TABLE5 = 3
        self.assertEqual(masks[28], 0x08)
        self.assertEqual(masks[29], 0x00)                  # 3 cycles of 10 frames
        self.assertEqual(set(volumes[:29]), {12})

    def test_negative_delta_wraps_the_base_frequency_in_eight_bits(self):
        """2ECD-2ED3 keeps the base in a byte, which is what makes the waka warble."""
        pitches, _, _ = effect_track(2, 0, 8)
        self.assertEqual(pitches[7], 0.0)                  # released after one 8-frame cycle
        self.assertEqual(len({p for p in pitches[:7] if p}), 7)
        self.assertIn(49.8, pitches)                       # base wrapped from 273 to 17

    def test_a_duration_with_bit_7_reverses_the_sweep_every_cycle(self):
        """2E91-2EA9: E_TABLE3 & 0x80 negates E_TABLE2 and toggles E_DIR; the first cycle
        also skips the frequency/volume increments (2EA7)."""
        pitches, volumes, masks = effect_track(2, 2, 26)   # fruit eaten, E_TABLE3 = 0x8C, 2 cycles
        self.assertEqual(masks[22], 0x04)
        self.assertEqual(masks[23], 0x00)                  # released at the end of cycle 2
        self.assertEqual(set(volumes[:23]), {8})           # E_TABLE6 = 0x08, kind 0 (hold)
        self.assertEqual(pitches[10], 46.9)                # bottom of the fall (base wrapped)
        self.assertEqual(pitches[11], 93.8)                # and it comes back up
        self.assertEqual(pitches[22], 609.4)               # top of the second climb

    def test_the_cycle_increment_adds_e_table4_to_the_base(self):
        """2EAD-2EC8: every cycle does E_TABLE1 += E_TABLE4 and re-arms the running base from it.
        The ghost-eaten record (3B98) starts at E_TABLE1 = 0 with +7 each cycle, and each note is
        (base + E_TABLE2) << 5 << 4, so a cycle step is 7 << 9 Hz = 328.125 Hz."""
        pitches, _, masks = effect_track(2, 3, 30)
        self.assertAlmostEqual(pitches[0], 93.8, places=1)      # (0 + 2) << 9 Hz
        self.assertAlmostEqual(pitches[9], 421.9, places=1)     # cycle 2: (7 + 2) << 9 Hz
        self.assertAlmostEqual(pitches[19], 750.0, places=1)    # cycle 3: (14 + 2) << 9 Hz
        self.assertAlmostEqual(pitches[9] - pitches[0], (7 << 9) * 96000 / 1048576, places=1)
        self.assertEqual(masks[28], 0x08)
        self.assertEqual(masks[29], 0x00)                       # E_TABLE5 = 3 cycles

    def test_extra_life_is_a_constant_pitch_with_a_per_frame_volume_fall(self):
        pitches, volumes, masks = effect_track(0, 0, 120)
        self.assertEqual(set(pitches[:119]), {375.0})           # 0x20 << 7 = 4096, unscaled
        self.assertEqual(volumes[:11], list(range(14, 3, -1)))  # 0x1F held, slide kind 1
        self.assertEqual(volumes[11], 14)                       # re-armed by E_TABLE6
        self.assertEqual(masks[118], 0x01)
        self.assertEqual(masks[119], 0x00)                      # E_TABLE5 = 0x0A cycles

    def test_credit_sweeps_down_then_up_with_held_volume(self):
        """3B38: E_TABLE1 = 0x20, E_TABLE2 = 0xFB, E_TABLE3 = 0x87 (7 frames, reversed each
        cycle), E_TABLE6 = 0x0F with E_TABLE7 = 0.  Voice 1 is unscaled, and E_TABLE0 = 0x72
        shifts the base by 7."""
        pitches, volumes, masks = effect_track(0, 1, 14)
        self.assertEqual(set(volumes[:13]), {15})               # held while the record is armed
        self.assertAlmostEqual(pitches[0], (0x20 - 5) * 128 * 96000 / 1048576, places=1)   # 316.4
        self.assertAlmostEqual(pitches[5], 23.4, places=1)     # bottom of the fall
        self.assertAlmostEqual(pitches[12], 433.6, places=1)   # reversed by E_TABLE3 & 0x80
        self.assertEqual(masks[12], 0x02)
        self.assertEqual(masks[13], 0x00)                       # E_TABLE5 = 2 cycles

    def test_the_ghost_channel_records_are_continuous_or_long_dated(self):
        """3B40-3B78: none of voice 2's eight records lets go quickly - the five sirens have
        E_TABLE5 = 0 (level 5 alone has 6 cycles), the frightened tone has E_TABLE5 = 0, the eyes
        record is 111 frames long and the flash tone's E_TABLE3 is 0, which `dec` wraps to 255."""
        for bit in range(8):
            _, _, masks = effect_track(1, bit, 30)
            self.assertEqual(set(masks), {1 << bit}, f'bit {bit}')

    def test_the_eyes_record_arms_111_frames(self):
        """3B70 E_TABLE3 = 0x6F."""
        engine = wsg.SoundEngine()
        engine.set_effect(1, 6)
        for frame in range(112):
            engine.step()
            if frame == 110:
                self.assertEqual(engine.channels[1].effect[wsg.E_DURATION], 0x6F)  # re-armed
        self.assertEqual(engine.channels[1].effect_mask, 0x40)

    def test_death_is_four_cycles_of_falling_volume(self):
        """3BA0: E_TABLE5 = 4 cycles, E_TABLE7 = 0xFC drops the held volume by 4 each cycle."""
        pitches, volumes, masks = effect_track(2, 4, 80)
        from itertools import groupby
        plateaus = [(v, len(list(g))) for v, g in groupby(volumes) if v]
        self.assertEqual([v for v, _ in plateaus], [15, 11, 7, 3])
        self.assertEqual(pitches[0], 632.8)          # (0x38 + 0xFE) & 0xFF = 0x36, << 3 << 4
        self.assertLess(pitches[16], pitches[0])                # E_TABLE2 = 0xFE
        self.assertEqual(masks[70], 0x10)
        self.assertEqual(masks[71], 0x00)                       # 1.2 s of death sound

    def test_siren_bit_4_runs_six_cycles_when_left_alone(self):
        """3B60 has E_TABLE5 = 6; the game re-arms the bit every frame, so this is what the
        record does on its own."""
        _, _, masks = effect_track(1, 4, 80)
        self.assertEqual(masks[70], 0x10)
        self.assertEqual(masks[71], 0x00)

    def test_init_param_zeroes_the_frequency_nibbles_and_volume(self):
        """2DF4-2E1A when the mask has gone to zero: (ix+0e), (ix+0f) and the voice's four latch
        nibbles are all cleared in the frame the record releases."""
        engine = wsg.SoundEngine()
        engine.set_effect(2, 2)
        for _ in range(23):                            # fruit eaten: E_TABLE3 = 0x8C x 2 cycles
            engine.step()
        self.assertEqual(engine.channels[2].effect_mask, 0x04)
        self.assertGreater(engine.chip.frequency[2], 0)
        engine.step()                                  # the frame that releases it
        base = wsg.NIBBLE_BASE[2]
        self.assertEqual(engine.latch[base:base + 4], [0, 0, 0, 0])
        self.assertEqual(engine.chip.frequency[2], 0)
        self.assertEqual(engine.chip.volume[2], 0)


# =============================================================== volume slides
class VolumeSlides(unittest.TestCase):
    """2EFE-2F54.  `sound_counter` is the low byte of 4C84, incremented once per frame.

    Every case runs over one block, because each handler reads and rewrites (ix+0f): the volume a
    slide works on is the previous frame's, not a fresh argument.  What the handler leaves in A is
    what lands in the volume latch, so a frame that does not slide returns the stored byte *raw* -
    only the chip's own 0x0F write turns it back into a nibble."""

    def slide_sequence(self, kind, volume, counters):
        channel = wsg.Channel(0, R.EFFECT_TABLE_1, R.SONG_TABLE_1)
        block = channel.effect
        block[wsg.E_TYPE] = kind
        block[wsg.E_VOL] = volume
        return [channel._slide(block, c) for c in counters]

    def test_kind_0_holds_the_volume(self):
        self.assertEqual(self.slide_sequence(0, 9, range(1, 5)), [9, 9, 9, 9])

    def test_kind_1_moves_every_frame(self):
        # 2F26 loads (ix+0f) and jumps straight to 2F34, so it falls every frame.
        self.assertEqual(self.slide_sequence(1, 9, range(1, 5)), [8, 7, 6, 5])

    def test_kind_2_skips_odd_frames_of_the_counter(self):
        """2F2B tests the flags left by the `and #01`, and the `ld a,(ix+#0f)` that follows does
        not touch them, so `ret nz` on an odd counter returns the stored byte untouched."""
        self.assertEqual(self.slide_sequence(2, 9, range(1, 7)), [9, 8, 8, 7, 7, 6])

    def test_kind_3_uses_a_mask_of_3(self):
        # 2F3C masks the counter with #03 and joins 2F30, so it falls on counters 4 and 8.
        self.assertEqual(self.slide_sequence(3, 9, range(1, 9)), [9, 9, 9, 8, 8, 8, 8, 7])

    def test_kind_4_uses_a_mask_of_7(self):
        # 2F43 masks with #07: one fall every eighth frame, and the frames between re-report the
        # volume the last fall left behind.
        self.assertEqual(self.slide_sequence(4, 9, range(1, 17)),
                         [9, 9, 9, 9, 9, 9, 9, 8, 8, 8, 8, 8, 8, 8, 8, 7])

    def test_a_slide_stops_at_zero(self):
        """2F34-2F36: `and #0f / ret z` - a held 0 is never decremented into 0xFF."""
        self.assertEqual(self.slide_sequence(1, 2, range(1, 5)), [1, 0, 0, 0])

    def test_kinds_5_to_15_are_the_roms_jump_table_fallthrough(self):
        """2F02-2F21 is the jump table, and entries 5..15 point at the bare `ret`s 2F4A-2F54.  The
        rst #20 / rst #10 dispatch (0020/0010) loads A with the low byte of the *table entry* on
        the way to the handler, so a bare `ret` leaves 0x4A..0x54 in the volume latch and the chip
        masks it to a nibble.  No song and no effect record uses these kinds; they are ROM dead
        code, kept here because the latch value is what a real board would write."""
        self.assertEqual(self.slide_sequence(0, 0, range(1)), [0])          # sanity: kind 0
        self.assertEqual([self.slide_sequence(kind, 0, range(1))[0]
                          for kind in range(5, 16)], list(range(0x4A, 0x55)))
        self.assertEqual([self.slide_sequence(kind, 0, range(1))[0] & 0x0F
                          for kind in range(5, 16)],
                         [v & 0x0F for v in range(0x4A, 0x55)])    # 0x0A..0x0F, then 0x00..0x04
        self.assertEqual(self.slide_sequence(8, 9, range(1, 5)), [0x4D] * 4)   # 2F4D -> 0x4D
        channel = wsg.Channel(0, R.EFFECT_TABLE_1, R.SONG_TABLE_1)
        channel.effect[wsg.E_TYPE] = 8
        channel.effect[wsg.E_VOL] = 9
        channel._slide(channel.effect, 1)
        self.assertEqual(channel.effect[wsg.E_VOL], 9)   # the junk path never writes (ix+0f)

    def test_the_sound_counter_is_the_low_byte_of_a_16_bit_counter(self):
        engine = wsg.SoundEngine()
        for expected in range(1, 256):
            engine.step()
            self.assertEqual(engine.sound_counter, expected % 0x100)
        engine.step()
        self.assertEqual(engine.sound_counter, 0)

    def test_the_chip_applies_the_latch_nibble_not_the_raw_byte(self):
        """2EE8 stores whole bytes in 4E8C-4E9B, but pacman_sound_w masks them.

        Death (3BA0) starts at E_TABLE1 = 0x38 with E_TABLE2 = 0xFE, and the base is kept in one
        byte: (0x38 + 0xFE) & 0xFF = 0x36.  E_TABLE0 = 0x36 puts bits 4-6 at 3, so hl = 0x36 << 3
        = 0x1B0 and voice 3, having no 0x10 nibble, hears that shifted up by four."""
        engine = wsg.SoundEngine()
        engine.set_effect(2, 4)                  # death
        engine.step()
        base = wsg.NIBBLE_BASE[2]
        self.assertEqual(engine.latch[base], 0xB0)          # (iy+0) = L
        self.assertEqual(engine.latch[base + 1], 0x1B)      # (iy+1) = L after four rrca's
        self.assertEqual(engine.latch[base + 2], 0x01)      # (iy+2) = H
        self.assertEqual(engine.latch[base + 3], 0x00)      # (iy+3) = H after four rrca's
        self.assertEqual(engine.chip.regs[0x1B], 0x00)      # 0xB0 masked to a nibble
        self.assertEqual(engine.chip.regs[0x1C], 0x0B)      # 0x1B masked to a nibble
        self.assertEqual(engine.chip.regs[0x1D], 0x01)      # 0x01 masked to a nibble
        self.assertEqual(engine.chip.frequency[2], 0x1B0 << 4)   # 0x1B00 = 632.8 Hz


# =============================================================== the siren
class Siren(unittest.TestCase):
    def test_the_level_comes_from_pills_eaten_with_the_roms_thresholds(self):
        """0E7C-0EAC compares 4E0E against 228/212/180/116, biggest first (`cp` + `jr c`)."""
        self.assertEqual(R.SIREN_THRESHOLDS, ((228, 4), (212, 3), (180, 2), (116, 1)))
        cases = [(0, 0), (115, 0), (116, 1), (179, 1), (180, 2), (211, 2), (212, 3),
                 (227, 3), (228, 4), (244, 4)]
        for pills, bit in cases:
            self.assertEqual(R.siren_bit_for_pills(pills), bit, f'{pills} pills')

    def test_setting_a_siren_bit_replaces_the_other_siren_bits_but_keeps_bits_5_to_7(self):
        """0E7A: `ld a,#e0 / and (hl) / set n,a`."""
        engine = wsg.SoundEngine()
        engine.set_effect(1, R.CH2_ENERGIZER)
        engine.set_siren_bit(2)
        self.assertEqual(engine.channels[1].effect_mask, 0x24)
        engine.set_effect(1, R.CH2_EYES_RETURNING)
        engine.set_siren_bit(4)
        self.assertEqual(engine.channels[1].effect_mask, 0x60 | 0x10)

    def test_the_siren_sweeps_up_and_repeats(self):
        """3B40: E_TABLE1 = 0x01, E_TABLE2 = 0x06, E_TABLE3 = 8 frames, E_TABLE4 = 0, E_TABLE5 = 0.

        The first sweep is only 7 notes because 2E6E decrements (ix+0c) before the cycle is
        re-armed, so the cycle ends a note early; every cycle after that runs the full 8 notes and,
        because E_TABLE4 = 0 re-arms the base to E_TABLE1 each time, they are identical."""
        pitches, volumes, masks = effect_track(1, 0, 20)
        self.assertAlmostEqual(pitches[0], (1 + 6) * 32 * 16 * 96000 / 1048576, places=1)  # 328.1
        self.assertAlmostEqual(max(pitches[:7]), 2015.6, places=1)      # 1 + 6*7 = 43, index 6
        self.assertEqual(pitches[7], pitches[0])                       # ...and it restarts
        self.assertAlmostEqual(max(pitches[7:15]), 2296.9, places=1)    # 1 + 6*8 = 49
        self.assertEqual(pitches[15], pitches[0])
        self.assertEqual(set(volumes), {2})                     # E_TABLE6 = 2, slide kind 0
        self.assertEqual(set(masks), {1})                       # E_TABLE5 = 0: it never lets go

    def test_siren_records_are_distinguished_by_delta_and_duration(self):
        """3B40-3B60: the five levels differ in E_TABLE1 (start) and E_TABLE3 (length) only - and
        levels 0 and 1 share E_TABLE1 = 0x01, so they differ in length alone."""
        starts = [rec[1] for rec in R.EFFECT_TABLE_2[:5]]
        durations = [rec[3] for rec in R.EFFECT_TABLE_2[:5]]
        cycles = [rec[5] for rec in R.EFFECT_TABLE_2[:5]]
        self.assertEqual(starts, [0x01, 0x01, 0x02, 0x03, 0x04])
        self.assertEqual(durations, [0x08, 0x09, 0x0A, 0x0B, 0x0C])
        self.assertEqual(cycles, [0, 0, 0, 0, 6])      # only the top siren ever stops on its own
        # First note = (E_TABLE1 + E_TABLE2) << 5 << 4: 2ECD adds the delta to the base, 2ED9 shifts
        # by E_TABLE0 = 0x59's bits 4-6 (= 5), and voice 2 scales the four nibbles up by 4.
        for bit, record in enumerate(R.EFFECT_TABLE_2[:5]):
            expected = ((record[1] + record[2]) << 5 << 4) * 96000 / 1048576
            self.assertAlmostEqual(pitch_at(1, bit, 0), expected, places=1, msg=f'bit {bit}')

    def test_our_mazes_reach_the_top_siren_level_only_from_round_3_on(self):
        """The thresholds are absolute pill counts, so a 224-pill board can never reach the
        level that needs 228."""
        for maze in (1, 2, 3, 4):
            total = wsg_total_pellets(maze)
            self.assertGreaterEqual(total, 224)
            reached = R.siren_bit_for_pills(total)
            self.assertEqual(reached, 4 if total >= 228 else 3, f'maze {maze}: {total} pills')
        self.assertEqual(R.siren_bit_for_pills(wsg_total_pellets(1)), 3)
        self.assertEqual(R.siren_bit_for_pills(wsg_total_pellets(2)), 4)


def wsg_total_pellets(maze_number):
    from core.maze import load_maze
    return load_maze(maze_number).total_pellets


# =============================================================== VBLANK order
class VblankFrame(unittest.TestCase):
    def test_effects_run_before_waves_and_the_wave_can_win_the_latch(self):
        engine = wsg.SoundEngine()
        engine.set_songs(R.SONG_STARTUP)
        engine.set_siren_bit(0)
        engine.step()
        self.assertEqual(engine.latch[wsg.VOLUME_SLOT[1]], engine.volume(1))
        self.assertAlmostEqual(engine.pitch_hz(1), 509.8, places=1)   # melody wins the pitch

    def test_the_waveform_select_follows_whichever_source_is_active(self):
        """00a8-00d2: W_SEL when a song is armed, otherwise the effect record's E_TABLE0."""
        engine = wsg.SoundEngine()
        engine.set_siren_bit(0)
        engine.step()
        self.assertEqual(engine.chip.regs[0x0a], R.EFFECT_TABLE_2[0][0] & 0x0F)   # 0x59 -> 9
        engine.set_songs(R.SONG_STARTUP)
        engine.step()
        self.assertEqual(engine.chip.regs[0x0a], engine.channels[1].wave[wsg.W_SEL])

    def test_the_whole_latch_reaches_the_chip_masked(self):
        engine = wsg.SoundEngine()
        engine.set_effect(2, 4)
        for _ in range(20):
            engine.step()
            for index in wsg.LATCH_INDICES:
                self.assertEqual(engine.chip.regs[0x10 + index], engine.latch[index] & 0x0F)

    def test_ch1_frequency_nibble_4_is_zeroed_between_the_two_handlers(self):
        """Extra life (3B30) is E_TABLE1 = 0x20 with E_TABLE0 = 0x73 -> shift 7, so hl = 0x1000 and
        2EE8 writes 0x01 at (iy+3).  2D3F-2D40 then forces 4E90 (port 0x14) to 0 before the wave
        handler runs, so the fifth nibble is never something a song gets to keep."""
        engine = wsg.SoundEngine()
        engine.set_effect(0, 0)
        engine.step()
        self.assertEqual(engine.latch[:4], [0x00, 0x00, 0x10, 0x01])
        self.assertEqual(engine.latch[wsg.CH1_FREQ4], 0)
        self.assertEqual(engine.chip.frequency[0], 0x1000)      # voice 1 is unscaled: 375.0 Hz


# =============================================================== AudioEngine
class AudioEngineOutput(unittest.TestCase):
    def test_one_frame_yields_exactly_rate_over_60_samples(self):
        engine = A.AudioEngine(enable_output=False, capture=True)
        for frames in (1, 2, 60, 600):
            engine2 = A.AudioEngine(enable_output=False, capture=True)
            for _ in range(frames):
                engine2.end_frame()
            self.assertEqual(len(engine2.captured), frames * A.MIXER_RATE // C.FPS)
        self.assertEqual(A.MIXER_RATE, 48000)

    def test_the_resampler_has_no_long_run_drift_at_a_non_multiple_rate(self):
        """Ten seconds must be exactly rate * 10 samples whatever the mixer rate is.  The
        samples-per-frame remainder is carried as an integer, so a rate that is not a multiple of
        60 (32000, 48001) cannot drift or swallow a frame's worth.  44100 = 735 frames is the
        easy case, and it is included to show the two agree."""
        for rate in (48000, 44100, 22050, 32000, 48001):
            engine = A.AudioEngine(enable_output=False, capture=True, rate=rate)
            for _ in range(600):                  # ten seconds
                engine.end_frame()
            self.assertEqual(len(engine.captured), rate * 10, f'rate {rate}')

    def test_the_gain_is_the_chip_full_scale_mapped_to_int16(self):
        engine = A.AudioEngine(enable_output=False, capture=True, volume=1.0)
        engine.engine.chip.render = lambda ticks: [A.FULL_SCALE] * ticks
        for _ in range(3):
            engine.end_frame()
        self.assertEqual(max(engine.captured), 32767)          # clamped, not wrapped
        engine2 = A.AudioEngine(enable_output=False, capture=True, volume=1.0)
        engine2.engine.chip.render = lambda ticks: [100] * ticks
        engine2.end_frame()
        expected = 100 * 32767 / A.FULL_SCALE
        self.assertAlmostEqual(min(engine2.captured), max(engine2.captured), places=0)
        self.assertAlmostEqual(engine2.captured[40], expected, delta=1.0)

    def test_a_constant_stays_constant_because_there_is_no_filter(self):
        engine = A.AudioEngine(enable_output=False, capture=True, volume=0.5)
        engine.engine.chip.render = lambda ticks: [120] * ticks
        for _ in range(10):
            engine.end_frame()
        self.assertEqual(len(set(engine.captured)), 1)
        self.assertLess(abs(engine.captured[0]), 32768)

    def test_muted_output_still_ticks_the_chip(self):
        """The arcade's amplifier can be down while the board still plays; unmuting picks the
        sound up mid-note, so the engine must keep running."""
        engine = A.AudioEngine(enable_output=False, capture=True)
        engine.begin_game()
        for _ in range(30):
            engine.end_frame()
        self.assertEqual(engine.engine.sound_counter, 30)
        self.assertGreater(engine.engine.chip.counter[1], 0)
        before = len(engine.captured)
        self.assertEqual(before, 30 * A.MIXER_RATE // C.FPS)

    def test_a_missing_mixer_is_reported_instead_of_raising(self):
        engine = A.AudioEngine(enable_output=False)
        self.assertFalse(engine.enabled)
        self.assertIsNone(engine.error)
        engine.set_enabled(True)                   # cannot invent an output device
        self.assertFalse(engine.enabled)
        for _ in range(5):
            engine.end_frame()                     # silent, but still ticking
        self.assertEqual(engine.engine.sound_counter, 5)

    def test_default_volume_is_below_full_scale(self):
        self.assertEqual(A.DEFAULT_VOLUME, 0.75)
        engine = A.AudioEngine(enable_output=False, volume=2.0)     # clamped
        self.assertEqual(engine.volume, 1.0)
        engine = A.AudioEngine(enable_output=False, volume=-1.0)
        self.assertEqual(engine.volume, 0.0)

    def test_the_trigger_names_are_one_to_one_with_the_rom_sites(self):
        expected = ['begin_game', 'start_intermission_songs', 'level_cleared', 'set_level_byte',
                    'siren', 'suppress_ghost_effects', 'energizer_eaten', 'frightened_end',
                    'flash_tone', 'eyes_returning', 'dot_eaten', 'fruit_eaten', 'fruit_bounce',
                    'ghost_eaten', 'died', 'extra_life', 'credit']
        for name in expected:
            self.assertTrue(callable(getattr(A.AudioEngine, name)), name)

    def test_real_output_when_an_audio_device_is_available(self):
        try:
            engine = A.AudioEngine(volume=0.2)
        except Exception as exc:                    # pragma: no cover - headless CI
            self.skipTest(f'no mixer: {exc}')
        if not engine.enabled:
            self.skipTest(f'no mixer: {engine.error}')
        try:
            self.assertEqual(pygame_mixer_rate(), A.MIXER_RATE)
            engine.begin_game()
            for _ in range(12):
                engine.end_frame()
            self.assertIsNone(engine.error)
            self.assertEqual(engine.engine.sound_counter, 12)
        finally:
            engine.set_enabled(False)


def pygame_mixer_rate():
    import pygame
    return pygame.mixer.get_init()[0]


# =============================================================== game wiring
class GameSoundWiring(unittest.TestCase):
    def audio_game(self, **kwargs):
        engine = A.AudioEngine(enable_output=False, capture=True)
        game = Game(audio=engine, **kwargs)
        return game, engine

    def test_a_new_game_arms_the_ready_tune_on_the_two_song_channels(self):
        game, engine = self.audio_game()
        self.assertEqual(engine.engine.channels[0].song_mask, R.SONG_STARTUP)
        self.assertEqual(engine.engine.channels[1].song_mask, R.SONG_STARTUP)
        self.assertEqual(engine.engine.channels[2].song_mask, 0)
        self.assertEqual(engine.engine.level, 0)         # 4E13 is 0-based

    def test_the_board_byte_follows_the_round_number(self):
        game, engine = self.audio_game()
        for level in (1, 2, 12, 21):
            game.load_level(level)
            self.assertEqual(engine.engine.level, level - 1)
        game.load_level(8)
        game.state = 'play'
        eat_dots(game, game.maze.total_pellets)
        game.tick()                                      # 0A2C: the level-clear freeze
        # 4E13 is still the round being cleared, because 0A3B dispatches the cut scene on that
        # byte and 364E picks the round-change tune from it.  Only 0A90 bumps it.
        self.assertEqual(engine.engine.level, 7)
        game.next_level()                                # 0A90-0A93: inc (4E13)
        self.assertEqual(engine.engine.level, 8)

    def test_the_siren_arms_on_the_first_play_frame_and_tracks_pills(self):
        game, engine = self.audio_game()
        game.state = 'play'
        game.update_siren()
        self.assertEqual(engine.engine.channels[1].effect_mask & 0x1F, 0x01)
        eat_dots(game, 200)
        game.update_siren()
        self.assertEqual(engine.engine.channels[1].effect_mask & 0x1F, 1 << 2)

    def test_dot_eats_alternate_the_two_waka_variants_on_pill_parity(self):
        game, engine = self.audio_game()
        game.state = 'play'
        eat_one_dot(game)                                # 1A06: pill counter 1 -> odd
        self.assertEqual(game.maze.dots_eaten(), 1)
        self.assertEqual(engine.engine.channels[2].effect_mask, 1 << R.CH3_DOT_2)
        eat_one_dot(game)                                # pill counter 2 -> even
        self.assertEqual(engine.engine.channels[2].effect_mask, 1 << R.CH3_DOT_1)

    def test_an_energizer_arms_the_frightened_tone_and_clears_the_flash_tone(self):
        game, engine = self.audio_game()
        game.state = 'play'
        engine.flash_tone(True)
        engine.energizer_eaten()
        mask = engine.engine.channels[1].effect_mask
        self.assertTrue(mask & (1 << R.CH2_ENERGIZER))
        self.assertFalse(mask & (1 << R.CH2_FLASHING_TONE))
        engine.frightened_end()                          # 13D5
        mask = engine.engine.channels[1].effect_mask
        self.assertEqual(mask & (1 << R.CH2_ENERGIZER), 0)
        self.assertEqual(mask & (1 << R.CH2_FLASHING_TONE), 0)

    def test_a_round_with_no_blue_time_does_not_leave_the_frightened_tone_running(self):
        """Rounds 17, 19, 20, 21 and every round after: 4DBD is 1 raw unit.

        1AC1 still arms the frightened tone, but the blue-time routine that runs later in the
        same frame (1059 -> 1376) counts the counter to zero and 13D5 clears bit 5 again, so
        the tone must not keep looping on a round where the ghosts never turn blue.
        """
        for level in (17, 19, 21):
            game, engine = self.audio_game()
            game.load_level(level)
            game.state = 'play'
            ex, ey = game.maze.energizers[0]
            game.pacman.set_pos(ex * C.TILE_PX + C.MID, ey * C.TILE_PX + C.MID)
            game.eat_check()
            self.assertFalse(game.fright.active, level)
            armed = engine.engine.channels[1].effect_mask & (1 << R.CH2_ENERGIZER)
            self.assertEqual(armed, 0, f'round {level} left the frightened tone armed')
            for _ in range(300):
                game.tick()
            self.assertEqual(engine.engine.channels[1].effect_mask & (1 << R.CH2_ENERGIZER), 0,
                             f'round {level} re-armed the frightened tone with nothing active')

    def test_eaten_ghosts_that_walk_home_arm_the_eyes_tone(self):
        engine = A.AudioEngine(enable_output=False, capture=True)
        game = Game(audio=engine)
        game.state = 'play'
        blinky = game.ghosts['blinky']
        blinky.mode = 'eaten'
        game.update_eyes()
        self.assertTrue(engine.engine.channels[1].effect_mask & (1 << R.CH2_EYES_RETURNING))
        blinky.mode = 'outside'
        game.update_eyes()
        self.assertFalse(engine.engine.channels[1].effect_mask & (1 << R.CH2_EYES_RETURNING))

    def test_death_arms_the_death_tone_and_silences_the_ghosts_every_frame(self):
        engine = A.AudioEngine(enable_output=False, capture=True)
        game = Game(audio=engine)
        game.state = 'play'
        eat_dots(game, 30)
        engine.energizer_eaten()                 # some ghost noise to clear
        game.kill_pacman()
        self.assertTrue(game.audio is not None)
        for _ in range(4):
            game.tick()
        self.assertEqual(game.state, 'dying')
        self.assertTrue(engine.engine.channels[2].effect_mask & (1 << R.CH3_DEATH))
        self.assertEqual(engine.engine.channels[1].effect_mask & 0xE0, 0)

    def test_level_clear_silences_everything_and_arms_the_next_tune_for_the_cutscene(self):
        """Round 2 is the Act-I board (4E13 = 1), so the 0A2C freeze is followed by a cut scene and
        3611 arms the round-change tune that 364E picks from the board byte 0A2C left standing."""
        engine = A.AudioEngine(enable_output=False, capture=True)
        game = Game(audio=engine)
        game.load_level(2)                               # board byte 1 -> Act I intermission
        game.state = 'play'
        engine.flash_tone(True)                          # live effects to be silenced
        engine.fruit_eaten()
        eat_one_dot(game)                                # 1A06: waka on voice 3
        eat_dots(game, game.maze.total_pellets - 1)
        game.tick()                                      # the frame that finds pellets_left()==0
        self.assertEqual(game.state, 'level_clear')
        self.assertEqual(engine.engine.channels[1].effect_mask & 0xE0, 0)
        self.assertEqual(engine.engine.channels[2].effect_mask & 0x3F, 0)
        self.assertEqual(engine.engine.channels[0].song_mask, 0)
        self.assertEqual(engine.engine.channels[1].song_mask, 0)
        for _ in range(C.LEVEL_CLEAR_FREEZE_FRAMES):
            game.tick()
        self.assertEqual(game.state, 'cutscene')
        self.assertEqual(engine.engine.channels[0].song_mask, R.SONG_INTERMISSION)
        self.assertEqual(engine.engine.channels[1].song_mask, R.SONG_INTERMISSION)

    def test_a_frame_of_the_game_is_one_frame_of_the_chip(self):
        game, engine = self.audio_game()
        game.state = 'play'
        for _ in range(10):
            game.tick()
        self.assertEqual(engine.engine.sound_counter, 10)
        self.assertEqual(len(engine.captured), 10 * A.MIXER_RATE // C.FPS)

    def test_triggers_fire_at_their_rom_moments(self):
        rec = Recorder()
        game = Game(audio=rec)
        self.assertEqual(rec.calls_of('begin_game'), [('begin_game',)])
        self.assertEqual(rec.calls_of('set_level_byte'), [('set_level_byte', 0)])
        game.state = 'play'
        for _ in range(64):
            eat_one_dot(game)                    # through 1A06, where the ROM's waka lives
        self.assertEqual(game.maze.dots_eaten(), 64)     # 64 dots summons the first fruit
        self.assertEqual(rec.calls_of('dot_eaten')[-1], ('dot_eaten', 64))
        game.fruit.present = True
        game.fruit.summon()
        for _ in range(C.FRUIT_FRAMES_PER_STEP):
            game.fruit.update()
        self.assertEqual(len(rec.calls_of('fruit_bounce')), 1)   # one thump per 8 px step
        game.state = 'play'
        game.kill_pacman()
        self.assertEqual(rec.calls_of('died'), [('died',)])

    def test_the_sound_api_has_no_leftover_interval_or_sample_based_siren(self):
        """The siren is the ROM's record, not a timer we chose."""
        self.assertFalse(hasattr(C, 'SIREN_BASE_INTERVAL_FRAMES'))
        self.assertFalse(hasattr(C, 'SIREN_MIN_INTERVAL_FRAMES'))
        self.assertFalse(hasattr(C, 'AUDIO_SOUNDS'))


# =============================================================== rendered output
class RenderedAudio(unittest.TestCase):
    """`tools/render_audio.py` is the ear-check, so it is checked here as samples.

    It drives the same `AudioEngine` `main.py` drives, with the mixer closed and the sample
    collector open, so "the song at the start" is verified as real 16-bit output without needing
    an audio device.
    """

    def test_the_ready_tune_renders_as_sound_and_then_stops(self):
        from tools import render_audio as tool
        audio, items = tool.scene_ready(1.0, 48000)
        samples = audio.captured
        self.assertEqual(len(samples), 48000 * 300 // C.FPS)      # 5 s of mono 16-bit
        self.assertEqual(items[0][2], 253)                        # the tune's own stream length
        self.assertGreater(tool.peak_of(samples), 2000)           # audible, nowhere near clipping
        self.assertEqual(set(samples[-4000:]), {0})               # 2DF4: nothing armed -> silence

    def test_the_effects_scene_renders_every_record_the_game_can_arm(self):
        from tools import render_audio as tool
        audio, items = tool.scene_effects(1.0, 48000)
        self.assertEqual(len(items), 11 + 5)                      # 11 records + 5 siren levels
        self.assertTrue(all(item[2] > 0 for item in items))
        self.assertGreater(tool.peak_of(audio.captured), 2000)


class SoundDocumentation(unittest.TestCase):
    def test_the_spec_describes_the_chip_not_an_invented_sound_table(self):
        text = open('docs/MS-PAC-SPEC.md', encoding='utf-8').read()
        self.assertIn('96 kHz', text)
        self.assertIn('READY!', text)
        self.assertNotIn('SIREN_BASE_INTERVAL_FRAMES', text)
        self.assertIn('namco', text.lower())


if __name__ == '__main__':
    unittest.main()
