"""The NAMCO 3-voice waveform sound generator, plus a routine-by-routine port of
Ms. Pac-Man's own sound code.  Nothing in this file is invented: every table comes from
`core/soundrom.py` (verbatim ROM bytes) and every state machine step is mapped to the
Z80 address it models, using the byte-exact disassembly in `docs/ref/mspac.asm`.

1. `NamcoWsg` - the chip  (MAME: namco.cpp `namco_wsg_device`)
    clock      18.432 MHz / 6 / 32 = 96 kHz   (pacman.cpp NAMCO_WSG config)
    registers  0x05/0x0a/0x0f waveform select, 0x10-0x14 voice 1 frequency + 0x15 volume,
               0x16-0x19 voice 2 frequency + 0x1a volume, 0x1b-0x1e voice 3 + 0x1f volume
    `pacman_sound_w` masks every write with 0x0f.
    `namco_update_one` emits  (PROM[n] - 8) * volume  for the current counter *before*
    advancing it, and `sound_stream_update` only advances a voice whose volume is
    non-zero.  So voice pitch = freq20 * 96000 / 2**20 = freq20 * 0.09155 Hz.
    Voice 1 is special: its frequency is regs[0x10] | regs[0x11]<<4 | ... | regs[0x14]<<16,
    i.e. the fifth nibble is *bit 0-3*, so the ROM's 4 nibbles at 4E8C-4E8F give an
    unscaled 16-bit frequency.  Voices 2 and 3 have no 0x10 nibble, so their 4 nibbles
    (4E92-4E95 / 4E97-4E9A) are a 16-bit frequency shifted up by 4.

2. `SoundEngine` - the ROM's VBLANK sound handling
    018c-01bf  VBLANK: SOUND_COUNTER++ (4C84), effects (2D0C) then waves (2CC1/2CC4)
    009d-00d2  latch 4E8C-4E9B -> ports 0x10-0x1f; waveform select = W_SEL when the
               channel's song mask is non-zero, otherwise the effect record's E_TABLE0
    2D0C-2D43  per channel: process effect, store its volume, then CH1_FREQ4 := 0
    2CC4-2D0B  per channel: process wave; its volume only wins while W_NUM != 0
    2DEE-2ECC  effects: 8-byte EFFECT_TABLE records, duration/repeat cycles, direction
               reversal, base/delta arithmetic
    2D44-2DD6  songs: fetch stream bytes, F0-F4 control bytes, FF terminator
    364E       pick which song of the channel's table to play
    2DA5-2DD7  note bytes: duration, octave, NOTE_FREQ_TABLE pitch
    2EE8       split a 16-bit frequency into the four latch nibbles
    2EFE-2F54  volume slides: 0 hold, 1 every frame, 2 every 2nd, 3 every 4th, 4 every
               8th (all others do nothing)

One `SoundEngine.tick()` == one arcade frame: it runs the VBLANK handlers, writes the
chip registers and renders the frame's 1600 chip clocks.
"""

from __future__ import annotations

from itertools import chain, repeat

from . import soundrom as R

# ------------------------------------------------------------------ chip timing
CHIP_HZ = 96000                    # 18.432 MHz / 6 / 32
FPS = 60
TICKS_PER_FRAME = CHIP_HZ // FPS   # 1600 chip clocks in one 1/60 s arcade frame
COUNTER_MASK = (1 << 20) - 1       # the phase counter is 20 bits wide
WAVE_SHIFT = 15                    # at 96 kHz the PROM index is (counter >> 15) & 31

# ------------------------------------------------------------------ hardware ports
WAVE_PORTS = (0x05, 0x0a, 0x0f)    # 5045 / 504A / 504F
LATCH_INDICES = range(0x10)        # latch[i] -> ports 0x5050+i = registers 0x10+i

# ------------------------------------------------------------------ Z80 RAM
# Output latch.  LATCH[0] <-> 4E8C <-> port 0x10, and so on up to 4E9B <-> 0x1F.
LATCH_SIZE = 16
# Nibble bases and volume slots per voice, straight out of 2D0C/2CC4:
#   voice 1  iy=4E8C -> nibbles 4E8C-4E8F (ports 0x10-0x13), volume 4E91 (0x15)
#   voice 2  iy=4E92 -> nibbles 4E92-4E95 (ports 0x16-0x19), volume 4E96 (0x1A)
#   voice 3  iy=4E97 -> nibbles 4E97-4E9A (ports 0x1B-0x1E), volume 4E9B (0x1F)
NIBBLE_BASE = (0, 6, 11)
VOLUME_SLOT = (5, 10, 15)
CH1_FREQ4 = 4                      # 2D3F-2D40 forces CH1_FREQ4 (port 0x14) to 0 every frame

# State blocks, indexed by the ROM's ix offsets.
BLOCK_SIZE = 16
E_NUM, E_CUR_BIT = 0, 2            # 4E9C/4EAC/4EBC, 4E9E/4EAE/4EBE
E_TABLE0 = 3                       # E_TABLE0..E_TABLE7 live at ix+3..ix+10
E_TYPE, E_DURATION = 11, 12        # ix+0B, ix+0C
E_DIR, E_BASE_FREQ, E_VOL = 13, 14, 15
W_NUM, W_CUR_BIT = 0, 2            # 4ECC/4EDC/4EEC, 4ECE/4EDE/4EEE
W_SEL, W_OCTAVE = 3, 4             # ix+03 (waveform), ix+04 (the `F2` octave add)
W_OFFSET1, W_OFFSET2 = 6, 7        # ix+06/07: the 16-bit song stream pointer
W_VOL_LEVEL, W_TYPE = 9, 11        # ix+09 (`F3` volume), ix+0B (`F4` slide type)

# 4C84 is a 16-bit counter; the slide handlers only read its low byte.
SOUND_COUNTER_MASK = 0xFF

# 2F02-2F21 jump table.  Index 5..15 all `ret` (2F4A-2F54) with A left holding the low
# byte of the table entry itself - a ROM quirk, kept here so the volume latch matches.
SLIDE_ENTRY_LOW = tuple(range(0x4A, 0x55))


def _find_bit(mask: int):
    """2E1B-2E28 / 2D4B-2D58: the mask's highest set bit and the ROM's B (index + 1)."""
    bit = 0x80
    b = 8
    while b:
        if mask & bit:
            return bit, b
        bit >>= 1
        b -= 1
    return 0, 0


# ============================================================== the chip
class NamcoWsg:
    """Three voices, 32 hardware registers, 96 kHz clock."""

    def __init__(self) -> None:
        self.regs = [0] * 0x20
        self.wave = [0] * 3
        self.volume = [0] * 3
        self.frequency = [0] * 3       # 20-bit frequency word
        self.counter = [0] * 3         # 20-bit phase counter
        self._table: list[list[int]] = [[0] * 32 for _ in range(3)]
        self._table_key = [None] * 3

    # -- registers ------------------------------------------------------------
    def write(self, offset: int, data: int) -> None:
        """`pacman_sound_w`: data is masked to a nibble and only the touched voice moves."""
        data &= 0x0F
        if self.regs[offset] == data:
            return
        self.regs[offset] = data
        if offset < 0x10:
            ch = (offset - 5) // 5
        elif offset == 0x10:
            ch = 0
        else:
            ch = (offset - 0x11) // 5
        if not 0 <= ch < 3:
            return
        relative = offset - ch * 5
        if relative == 0x05:
            self.wave[ch] = data & 7
        elif 0x10 <= relative <= 0x14:
            self._recompute_frequency(ch)
        elif relative == 0x15:
            self.volume[ch] = data
        else:
            return
        self._table_key[ch] = None     # waveform or volume changed: rebuild the sample table

    def _recompute_frequency(self, ch: int) -> None:
        base = 0x10 + ch * 5
        # voice 1 keeps a nibble at 0x10 (its *lowest* 4 bits); voices 2/3 do not, so
        # their 4 nibbles are 4 bits higher than the value the ROM wrote.
        freq = self.regs[0x10] if ch == 0 else 0
        shift = 4
        for nibble in range(1, 5):
            freq += self.regs[base + nibble] << shift
            shift += 4
        self.frequency[ch] = freq & COUNTER_MASK

    def pitch_hz(self, ch: int) -> float:
        """Frequency of a voice, for tests and for the docs."""
        return self.frequency[ch] * CHIP_HZ / (1 << 20)

    # -- output ---------------------------------------------------------------
    def _ensure_table(self, ch: int) -> list[int]:
        key = (self.wave[ch], self.volume[ch])
        if self._table_key[ch] != key:
            offset = (self.wave[ch] & 7) * 32
            volume = self.volume[ch]
            # waveform_r() is (PROM byte & 0x0F) - 8, i.e. signed -8..+7.
            self._table[ch] = [((R.WAVE_ROM[offset + i] & 0x0F) - 8) * volume
                               for i in range(32)]
            self._table_key[ch] = key
        return self._table[ch]

    def render(self, ticks: int) -> list[int]:
        """Mix `ticks` chip clocks into one mono sum (raw range +-360)."""
        out = [0] * ticks
        for ch in range(3):
            if not self.volume[ch]:
                continue                 # sound_stream_update skips silent voices
            table = self._ensure_table(ch)
            freq = self.frequency[ch]
            counter = self.counter[ch]
            if not freq:
                held = table[(counter >> WAVE_SHIFT) & 0x1F]
                if held:
                    out = [a + b for a, b in zip(out, repeat(held, ticks))]
                continue
            runs = []
            left = ticks
            while left:
                index = (counter >> WAVE_SHIFT) & 0x1F
                boundary = (index + 1) << WAVE_SHIFT   # index 31 wraps at 2**20
                steps = (boundary - counter + freq - 1) // freq
                if steps > left:
                    steps = left
                runs.append(repeat(table[index], steps))
                counter = (counter + steps * freq) & COUNTER_MASK
                left -= steps
            out = [a + b for a, b in zip(out, chain.from_iterable(runs))]
            self.counter[ch] = counter
        return out

    def silence(self) -> None:
        for ch in range(3):
            self.counter[ch] = 0


# ============================================================== the ROM's sound routines
class Channel:
    """One voice's whole sound state: its effect record, its song, its latch slots."""

    def __init__(self, index: int, effect_records, song_table) -> None:
        self.index = index
        self.effect_records = effect_records
        self.song_table = song_table
        self.nibble_base = NIBBLE_BASE[index]
        self.volume_slot = VOLUME_SLOT[index]
        self.wave_port = WAVE_PORTS[index]
        self.effect = [0] * BLOCK_SIZE     # 4E9C / 4EAC / 4EBC
        self.wave = [0] * BLOCK_SIZE       # 4ECC / 4EDC / 4EEC
        self._data: bytes = b''
        self._base = -1
        self._span = 0
        self.level_byte = 0             # 4E13, read by _song_pointer

    # -- triggers (the ROM writes the mask bytes directly) -------------------
    @property
    def effect_mask(self) -> int:
        return self.effect[E_NUM]

    @property
    def song_mask(self) -> int:
        return self.wave[W_NUM]

    def set_effect_bit(self, bit: int) -> None:      # `set n,(hl)`
        self.effect[E_NUM] |= 1 << bit

    def clear_effect_bit(self, bit: int) -> None:    # `res n,(hl)`
        self.effect[E_NUM] &= ~(1 << bit) & 0xFF

    def clear_effects(self) -> None:                 # `ld (#4eac),a` with a = 0
        self.effect[E_NUM] = 0

    def set_song_mask(self, mask: int) -> None:      # `ld (#4ecc),a`
        self.wave[W_NUM] = mask

    # -- helpers -------------------------------------------------------------
    def _init_param(self, latch: list[int], block: list[int], cur_bit: int) -> int:
        """2DF4-2E1A: nothing to do if no record is current, otherwise zero the state."""
        if block[cur_bit] == 0:
            return 0
        block[cur_bit] = 0
        block[E_DIR] = 0
        block[E_BASE_FREQ] = 0
        block[E_VOL] = 0
        for i in range(4):                           # 2E09-2E15: ld (iy+0..3),0
            latch[self.nibble_base + i] = 0
        return 0

    def _write_nibbles(self, latch: list[int], hl: int) -> None:
        """2EE8-2EFB: (iy+0)=L, (iy+1)=L's high nibble, (iy+2)=H, (iy+3)=H's high nibble.

        The ROM forms the second and fourth bytes with four `rrca`s, which leaves the
        nibbles swapped in RAM; the port write masks them with 0x0F anyway (see
        `NamcoWsg.write`), so the masked nibble is stored here.
        """
        base = self.nibble_base
        latch[base] = hl & 0xFF
        latch[base + 1] = (hl >> 4) & 0xFF
        latch[base + 2] = (hl >> 8) & 0xFF
        latch[base + 3] = (hl >> 12) & 0xFF

    def _slide(self, block: list[int], sound_counter: int) -> int:
        """2EFE-2F54: the volume slide table shared by songs and effects.

        Returns the A the ROM leaves in the volume latch, which is why the untouched
        cases return the *raw* stored volume (the hardware masks it to a nibble).
        """
        kind = block[E_TYPE] & 0x0F                  # both blocks use ix+0B
        if kind == 0:                                # 2F22 hold
            return block[E_VOL]
        if kind >= 5:                                # 2F4A-2F54: ret with junk in A
            return SLIDE_ENTRY_LOW[kind - 5]
        if kind == 2 and (sound_counter & 1):        # 2F2B: the `ld` at 2F30 does not
            return block[E_VOL]                      # touch the flags, so `ret nz` still
        if kind == 3 and (sound_counter & 3):        # tests the counter mask
            return block[E_VOL]
        if kind == 4 and (sound_counter & 7):
            return block[E_VOL]
        volume = block[E_VOL] & 0x0F                 # 2F34-2F38
        if volume == 0:
            return 0
        volume -= 1
        block[E_VOL] = volume
        return volume

    # -- effects: 2DEE-2ECC -------------------------------------------------
    def process_effect(self, latch: list[int], sound_counter: int) -> int:
        block = self.effect
        mask = block[E_NUM]
        if mask == 0:
            return self._init_param(latch, block, E_CUR_BIT)
        bit, b = _find_bit(mask)
        if b == 0:
            return 0                                 # 2E28: ret with A = 0
        if not (block[E_CUR_BIT] & bit):             # 2E29-2E2F: new record -> copy it
            block[E_CUR_BIT] = bit
            record = self.effect_records[b - 1]      # 2E32-2E45: ldir from (table + 8*(b-1))
            block[E_TABLE0:E_TABLE0 + 8] = record
            block[E_DURATION] = block[E_TABLE0 + 3] & 0x7F    # 2E48 E_TABLE3 & 0x7F
            block[E_BASE_FREQ] = block[E_TABLE0 + 1]          # 2E50 E_TABLE1
            byte6 = block[E_TABLE0 + 6]                       # 2E56 E_TABLE6
            kind = (byte6 >> 4) & 0x0F                        # 2E5A E_TYPE
            block[E_TYPE] = kind
            if not (kind & 8):                                # 2E63-2E6A
                block[E_VOL] = byte6
                block[E_DIR] = 0
        return self._effect_step(latch, sound_counter)

    def _effect_step(self, latch: list[int], sound_counter: int) -> int:
        block = self.effect
        block[E_DURATION] = (block[E_DURATION] - 1) & 0xFF    # 2E6E dec (ix+0C)
        if block[E_DURATION]:
            return self._effect_frequency(latch, sound_counter)
        cycles = block[E_TABLE0 + 5]                          # 2E73 E_TABLE5
        if cycles:
            block[E_TABLE0 + 5] = cycles - 1
            if block[E_TABLE0 + 5] == 0:                      # 2E7E-2E86: this record is
                block[E_NUM] &= ~block[E_CUR_BIT] & 0xFF      # done -> re-enter 2DEE, so
                return self.process_effect(latch, sound_counter)   # the next bit plays
        block[E_DURATION] = block[E_TABLE0 + 3] & 0x7F        # 2E89-2E8E re-arm
        skip_increments = False
        if block[E_TABLE0 + 3] & 0x80:                        # 2E91: reverse every cycle
            block[E_TABLE0 + 2] = (-block[E_TABLE0 + 2]) & 0xFF    # 2E97 E_TABLE2 = -E_TABLE2
            if block[E_DIR] & 1:                              # 2E9F-2EA9
                block[E_DIR] &= ~1
            else:
                block[E_DIR] |= 1
                skip_increments = True                        # 2EA7 jr z,#2ecd
        if not skip_increments:                               # 2EAD-2EC8
            block[E_TABLE0 + 1] = (block[E_TABLE0 + 1] + block[E_TABLE0 + 4]) & 0xFF
            block[E_BASE_FREQ] = block[E_TABLE0 + 1]
            block[E_TABLE0 + 6] = (block[E_TABLE0 + 6] + block[E_TABLE0 + 7]) & 0xFF
            if not (block[E_TYPE] & 8):
                block[E_VOL] = block[E_TABLE0 + 6]
        return self._effect_frequency(latch, sound_counter)

    def _effect_frequency(self, latch: list[int], sound_counter: int) -> int:
        block = self.effect
        base = (block[E_BASE_FREQ] + block[E_TABLE0 + 2]) & 0xFF   # 2ECD-2ED3
        block[E_BASE_FREQ] = base
        hl = base                                                 # 2ED6/2ED7: h := 0
        shift = (block[E_TABLE0] & 0x70) >> 4                     # 2ED9-2EDC E_TABLE0 bits 4-6
        if shift:
            hl = (hl << shift) & 0xFFFF                           # 2EE4-2EE6
        self._write_nibbles(latch, hl)
        return self._slide(block, sound_counter)

    # -- songs: 2D44-2DD7 ---------------------------------------------------
    def process_wave(self, latch: list[int], sound_counter: int) -> int:
        block = self.wave
        mask = block[W_NUM]
        if mask == 0:
            return self._init_param(latch, block, W_CUR_BIT)
        bit, _b = _find_bit(mask)
        if not (block[W_CUR_BIT] & bit):                # 2D59-2D62: start this song
            block[W_CUR_BIT] = bit
            return self._fetch(latch, sound_counter, self._song_pointer(bit))
        block[E_DURATION] = (block[E_DURATION] - 1) & 0xFF    # 2D66 dec (ix+0C)
        if block[E_DURATION]:                                 # 2D69 jp nz,#2dd7
            return self._wave_frequency(latch, sound_counter)
        return self._fetch(latch, sound_counter, None)        # 2D6C: reload the pointer

    def _song_pointer(self, bit: int) -> int:
        """364E-366A: which entry of this channel's song table to play.

        Bit 1 (the intermission mask) picks the song from the board byte, which is still the
        board being cleared (0A90 only advances it when the next board is drawn):
        board byte 1 -> song 1 (clearing round 2), 4 -> song 2 (round 5),
        anything else -> song 3 (rounds 9, 13 and 17).  Every other bit uses song 0.
        """
        index = bit.bit_length() - 1
        if index == 1:
            if self.level_byte == 1:
                entry = 1
            elif self.level_byte == 4:
                entry = 2
            else:
                entry = 3
        else:
            entry = 0
        return self.song_table[entry]

    def _stream(self, address: int, count: int = 1) -> bytes:
        if not (self._base <= address < self._base + self._span):
            self._data, self._base = R.song_stream(address)
            self._span = len(self._data)
        offset = address - self._base
        return self._data[offset:offset + count]

    def _fetch(self, latch: list[int], sound_counter: int, pointer: int | None) -> int:
        """2D6C-2D9B: read the next stream byte, and keep reading through control bytes.

        Each handler `ret`s onto 2D6C, so F0-F4 and F5-FE do *not* end the frame; only a
        regular note byte (or the end of the song) does.
        """
        block = self.wave
        if pointer is None:
            pointer = (block[W_OFFSET2] << 8) | block[W_OFFSET1]
        while True:
            byte = self._stream(pointer)[0]
            pointer += 1
            block[W_OFFSET1] = pointer & 0xFF
            block[W_OFFSET2] = (pointer >> 8) & 0xFF
            if byte < 0xF0:
                return self._note(latch, sound_counter, block, byte)
            kind = byte & 0x0F
            if kind == 0:                            # F0 2F55-2F64: jump the stream
                lo, hi = self._stream(pointer, 2)    # the operands *are* the new pointer
                pointer = lo | (hi << 8)
                block[W_OFFSET1] = pointer & 0xFF
                block[W_OFFSET2] = (pointer >> 8) & 0xFF
            elif kind == 1:                          # F1 2F65: waveform select
                block[W_SEL] = self._stream(pointer)[0]
                pointer += 1
            elif kind == 2:                          # F2 2F77: octave add
                block[W_OCTAVE] = self._stream(pointer)[0]
                pointer += 1
            elif kind == 3:                          # F3 2F89: note volume
                block[W_VOL_LEVEL] = self._stream(pointer)[0]
                pointer += 1
            elif kind == 4:                          # F4 2F9B: volume slide type
                block[W_TYPE] = self._stream(pointer)[0]
                pointer += 1
            elif kind == 0x0F:                       # FF 2FAD-2FB7: the song is over
                block[W_NUM] &= ~block[W_CUR_BIT] & 0xFF
                self._init_param(latch, block, W_CUR_BIT)
                # The hardware keeps fetching from here and computes one junk note whose
                # volume is never latched (2CD4 skips the store because W_NUM is 0 now),
                # so stopping here is what you actually hear.
                return 0
            # F5-FE: the table entry is 0x000C, i.e. a bare `ret` - nothing happens.

    def _note(self, latch: list[int], sound_counter: int, block: list[int], byte: int) -> int:
        """2DA5-2DD4: a regular note byte (octave/duration in the top 3 bits, pitch low 4)."""
        if byte & 0x1F:                       # 2DA6-2DAA: otherwise the old W_DIR stands
            block[E_DIR] = byte
        level = block[W_VOL_LEVEL]            # 2DAD-2DB9
        if block[W_TYPE] & 8:
            level = 0
        block[E_VOL] = level
        block[E_DURATION] = R.DURATION_TABLE[(byte >> 5) & 7]      # 2DBC-2DC6
        if byte & 0x1F:                       # 2DC9-2DD4: a rest keeps the previous pitch
            block[E_BASE_FREQ] = R.NOTE_FREQ_TABLE[byte & 0x0F]
        return self._wave_frequency(latch, sound_counter)

    def _wave_frequency(self, latch: list[int], sound_counter: int) -> int:
        """2DD7-2DEB: shift the base frequency by (octave bit + the `F2` add)."""
        block = self.wave
        hl = block[E_BASE_FREQ]               # 2DD7/2DDA: h := 0
        shift = 1 if (block[E_DIR] & 0x10) else 0
        shift += block[W_OCTAVE]
        if shift:
            hl = (hl << shift) & 0xFFFF
        self._write_nibbles(latch, hl)
        return self._slide(block, sound_counter)


class SoundEngine:
    """Frame-by-frame driver: VBLANK handlers, the output latch and the chip."""

    def __init__(self) -> None:
        self.chip = NamcoWsg()
        self.channels = (
            Channel(0, R.EFFECT_TABLE_1, R.SONG_TABLE_1),
            Channel(1, R.EFFECT_TABLE_2, R.SONG_TABLE_2),
            Channel(2, R.EFFECT_TABLE_3, R.SONG_TABLE_3),
        )
        for channel in self.channels:
            channel.level_byte = 0            # `_song_pointer` reads it
        self.latch = [0] * LATCH_SIZE
        self.sound_counter = 0                # 4C84
        self.level = 0                        # 4E13, the 0-based board byte

    # -- state ----------------------------------------------------------------
    def reset(self) -> None:
        self.__init__()

    def set_level(self, level: int) -> None:
        """4E13: the 0-based board byte (level 1 == 0)."""
        self.level = level
        for channel in self.channels:
            channel.level_byte = level

    # -- triggers, one per ROM site ------------------------------------------
    def set_effect(self, channel: int, bit: int) -> None:
        self.channels[channel].set_effect_bit(bit)

    def clear_effect(self, channel: int, bit: int) -> None:
        self.channels[channel].clear_effect_bit(bit)

    def clear_effects(self, channel: int) -> None:
        self.channels[channel].clear_effects()

    def set_siren_bit(self, bit: int) -> None:
        """0E7A-0EAB: `ld a,#e0; and (hl); set n,a` - the other siren bits are dropped,
        the frightened/eyes/flash bits (5-7) survive."""
        channel = self.channels[1]
        value = 0xE0 & channel.effect_mask
        channel.effect[E_NUM] = value | (1 << bit)

    def set_songs(self, mask: int) -> None:
        """066D-0670 / 3619-361C: the same mask on voice 1 and voice 2 (voice 3 has no songs)."""
        self.channels[0].set_song_mask(mask)
        self.channels[1].set_song_mask(mask)

    def clear_songs(self) -> None:
        """0A7C: the level-clear routine zeroes both song masks."""
        self.channels[0].set_song_mask(0)
        self.channels[1].set_song_mask(0)

    # -- one arcade frame ----------------------------------------------------
    def step(self) -> None:
        """Run VBLANK's sound handling and load the chip.  Returns nothing."""
        self.sound_counter = (self.sound_counter + 1) & SOUND_COUNTER_MASK
        for channel in self.channels:                              # 2D0C-2D3C
            self.latch[channel.volume_slot] = channel.process_effect(
                self.latch, self.sound_counter)
        self.latch[CH1_FREQ4] = 0                                  # 2D3F-2D40
        for channel in self.channels:                              # 2CC4-2D0B
            volume = channel.process_wave(self.latch, self.sound_counter)
            if channel.song_mask:
                self.latch[channel.volume_slot] = volume
        for index in LATCH_INDICES:                                # 009d-00a6: ldir 4E8C-4E9B -> 5050-505F
            self.chip.write(0x10 + index, self.latch[index])
        for channel in self.channels:                              # 00a8-00d2
            wave = channel.wave[W_SEL] if channel.song_mask else channel.effect[E_TABLE0]
            self.chip.write(channel.wave_port, wave)

    def tick(self) -> list[int]:
        """One frame: VBLANK plus the chip's 1600 clocks."""
        self.step()
        return self.chip.render(TICKS_PER_FRAME)

    # -- inspection helpers --------------------------------------------------
    def pitch_hz(self, channel: int) -> float:
        return self.chip.pitch_hz(channel)

    def volume(self, channel: int) -> int:
        return self.chip.volume[channel]
