"""Named JD-XA parameters and their SysEx addresses.

Every address and range here was read from Roland's "JD-XA MIDI Implementation"
v1.00 (May 13, 2015). The tone tables (oscillators, filter, envelopes, LFO,
MFX) are in tone_params.py. Anything not named can still be sent with a raw
address in a patch file, or read with `jdxa get`.

Values in patch files use the units the synth shows on screen ("display"
values, e.g. pan -64..63, receive channel 1..16). The tool converts them to the
raw byte values the synth expects.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .params_base import Param
from .sysex import add_addr
from . import tone_params as tp


@dataclass
class Section:
    name: str
    base: tuple[int, int, int, int]
    params: list[Param]
    total_size: int | None = None  # from the doc's "Total Size", if known
    note: str = ""
    # For sections made of several address blocks: [(offset, size), ...]
    blocks: list[tuple[int, int]] | None = None
    by_name: dict[str, Param] = field(init=False)

    def __post_init__(self):
        self.by_name = {p.name: p for p in self.params}

    def read_blocks(self) -> list[tuple[int, int]]:
        if self.blocks:
            return self.blocks
        size = self.total_size or max(p.offset + p.size for p in self.params)
        return [(0, size)]

    def address_of(self, p: Param) -> tuple[int, int, int, int]:
        return add_addr(self.base, (0, 0, p.offset >> 7, p.offset & 0x7F))


def _bipolar(name, offset, lo=0, hi=127, note=""):
    """0..127 shown as -64..+63."""
    return Param(name, offset, lo, hi, display_offset=64, note=note)


OFF_ON = ("OFF", "ON")
OFF_ON_TONE = ("OFF", "ON", "TONE")

# --- Temporary Program (the program currently being played/edited) -----------
TEMP_PROGRAM = (0x18, 0x00, 0x00, 0x00)

PROGRAM_COMMON = [
    Param("name", 0x00, 32, 127, text_len=12),
    Param("level", 0x0C, 0, 127),
    Param("mic_level", 0x52, 0, 127),
    Param("mic_mode", 0x53, 0, 3, choices=("OFF", "VOCODER", "MOD", "BYPASS")),
    Param("poly_stack", 0x56, 0, 1, choices=OFF_ON),
    Param("poly_stack_part", 0x57, 0, 3, display_offset=-1),  # shown 1..4
    Param("tempo", 0x67, 500, 30000, nibbles=4, scale=100, note="BPM, 5.00-300.00"),
]

PROGRAM_PART = [
    Param("receive_channel", 0x00, 0, 15, display_offset=-1, note="1-16"),
    Param("level", 0x09, 0, 127, note="same as CC7"),
    _bipolar("pan", 0x0A, note="-64 (L) .. +63 (R), same as CC10"),
    Param("coarse_tune", 0x0B, 16, 112, display_offset=64, note="-48..+48 semitones"),
    Param("fine_tune", 0x0C, 14, 114, display_offset=64, note="-50..+50 cents"),
    Param("legato", 0x0E, 0, 2, choices=OFF_ON_TONE),
    Param("bend_range", 0x0F, 0, 25, note="0-24, 25 = TONE"),
    Param("portamento", 0x10, 0, 2, choices=OFF_ON_TONE),
    Param("portamento_time", 0x11, 0, 128, nibbles=2, note="0-127, 128 = TONE"),
    _bipolar("cutoff_offset", 0x13, note="like CC74"),
    _bipolar("resonance_offset", 0x14, note="like CC71"),
    _bipolar("attack_offset", 0x15, note="like CC73"),
    _bipolar("decay_offset", 0x16, note="like CC75"),
    _bipolar("release_offset", 0x17, note="like CC72"),
    _bipolar("vibrato_rate", 0x18, note="digital parts only"),
    _bipolar("vibrato_depth", 0x19, note="digital parts only"),
    _bipolar("vibrato_delay", 0x1A, note="digital parts only"),
    Param("octave_shift", 0x1B, 61, 67, display_offset=64, note="-3..+3"),
    Param("velocity_sens_offset", 0x1C, 1, 127, display_offset=64, note="-63..+63"),
    Param("key_fade_lower", 0x1F, 0, 127),
    Param("key_fade_upper", 0x20, 0, 127),
    Param("velocity_range_lower", 0x21, 1, 127),
    Param("velocity_range_upper", 0x22, 0, 127),
    Param("velocity_fade_lower", 0x23, 0, 127),
    Param("velocity_fade_upper", 0x24, 0, 127),
    Param("mute", 0x25, 0, 1, choices=("OFF", "MUTE")),
    Param("vocoder_send", 0x2B, 0, 1, choices=OFF_ON),
    Param("reverb_send", 0x2F, 0, 127, note="same as CC91"),
]

REVERB = [
    Param("switch", 0x00, 0, 1, choices=OFF_ON),
    Param("type", 0x01, 0, 6),
    Param("level", 0x02, 0, 127),
]
DELAY = [
    Param("switch", 0x00, 0, 1, choices=OFF_ON),
    Param("level", 0x02, 0, 127),
]
VOCODER = [
    Param("switch", 0x00, 0, 1, choices=OFF_ON),
    Param("reverb_send", 0x04, 0, 127),
]
TFX = [
    Param("switch", 0x00, 0, 1, choices=OFF_ON),
    Param("type", 0x01, 0, 29),
    Param("headmargin", 0x02, 0, 6, note="0-6 = -18..0 dB"),
]

# Effect parameter N (1-based) lives at 04H + 4(N-1) for reverb/delay and
# 07H + 4(N-1) for vocoder/TFX, nibbled, raw 12768-52768 = display -20000..20000.
for i in range(24):
    REVERB.append(Param(f"param{i + 1}", 0x04 + 4 * i, 12768, 52768, display_offset=32768, nibbles=4))
for i in range(30):
    DELAY.append(Param(f"param{i + 1}", 0x04 + 4 * i, 12768, 52768, display_offset=32768, nibbles=4))
for i in range(9):
    VOCODER.append(Param(f"param{i + 1}", 0x07 + 4 * i, 12768, 52768, display_offset=32768, nibbles=4))
for i in range(8):
    TFX.append(Param(f"param{i + 1}", 0x07 + 4 * i, 12768, 52768, display_offset=32768, nibbles=4))

SETUP = [
    Param("bank_msb", 0x04, 0, 127),
    Param("bank_lsb", 0x05, 0, 127),
    Param("program_number", 0x06, 0, 127),
]

SYSTEM_COMMON = [
    Param("master_key_shift", 0x04, 40, 88, display_offset=64, note="-24..+24"),
    Param("master_level", 0x05, 0, 127),
    Param("program_control_channel", 0x11, 0, 15, display_offset=-1),
]


def _p(hi, lo=0):  # "00 hi lo" offset inside the temporary program
    return add_addr(TEMP_PROGRAM, (0, 0, hi, lo))


PART_NAMES = ["analog1", "analog2", "analog3", "analog4",
              "digital1", "digital2", "digital3", "digital4"]

SECTIONS: dict[str, Section] = {
    "program": Section("program", TEMP_PROGRAM, PROGRAM_COMMON, 0x6B),
    "reverb": Section("reverb", _p(0x02), REVERB, 0x64),
    "delay": Section("delay", _p(0x03), DELAY, 0x7C),
    "vocoder": Section("vocoder", _p(0x04), VOCODER, 0x2B),
    "tfx1": Section("tfx1", _p(0x05), TFX, 0x27),
    "tfx2": Section("tfx2", _p(0x06), TFX, 0x27),
    "setup": Section("setup", (0x01, 0, 0, 0), SETUP, 0x0F),
    "system": Section("system", (0x02, 0, 0, 0), SYSTEM_COMMON, 0x3D),
}
for _i, _name in enumerate(PART_NAMES):
    # Program Part blocks are at 00 20 00 .. 00 27 00 inside the program.
    SECTIONS[_name] = Section(_name, _p(0x20 + _i), PROGRAM_PART, 0x4F)

# Temporary Tone blocks: the sound of each part. A tone block holds either a
# SuperNATURAL (digital) tone at +01 00 00 or an Analog tone at +02 00 00.
TEMP_TONE_BASE = {
    "analog1": (0x19, 0x00, 0x00, 0x00),
    "analog2": (0x19, 0x20, 0x00, 0x00),
    "analog3": (0x19, 0x40, 0x00, 0x00),
    "analog4": (0x19, 0x60, 0x00, 0x00),
    "digital1": (0x1A, 0x00, 0x00, 0x00),
    "digital2": (0x1A, 0x20, 0x00, 0x00),
    "digital3": (0x1A, 0x40, 0x00, 0x00),
    "digital4": (0x1A, 0x60, 0x00, 0x00),
}
MFX_SIZE = (0x01 << 7) | 0x11  # Total Size 00 00 01 11

for _name, _base in TEMP_TONE_BASE.items():
    if _name.startswith("analog"):
        tone = add_addr(_base, (0, 0x02, 0, 0))
        SECTIONS[f"{_name}_tone"] = Section(
            f"{_name}_tone", tone, tp.ANALOG_TONE,
            blocks=[(0x0000, 0x4E), (0x0080, 0x65)])  # Common, Partial
    else:
        tone = add_addr(_base, (0, 0x01, 0, 0))
        SECTIONS[f"{_name}_tone"] = Section(
            f"{_name}_tone", tone, tp.DIGITAL_TONE,
            blocks=[(0x0000, 0x40), (0x50 << 7, 0x25)])  # Common, Modify
        for _k in range(3):
            SECTIONS[f"{_name}_partial{_k + 1}"] = Section(
                f"{_name}_partial{_k + 1}", add_addr(tone, (0, 0, 0x20 + _k, 0)),
                tp.DIGITAL_PARTIAL, 0x3D)
    SECTIONS[f"{_name}_mfx"] = Section(f"{_name}_mfx", add_addr(tone, (0, 0, 0x02, 0)),
                                       tp.TONE_MFX, MFX_SIZE)


def find(path: str) -> tuple[Section, Param]:
    """Look up 'section.param', e.g. 'analog1.cutoff_offset'."""
    if "." not in path:
        raise KeyError(f"use section.param, e.g. analog1.level (got {path!r})")
    sec_name, pname = path.split(".", 1)
    sec = SECTIONS.get(sec_name)
    if sec is None:
        raise KeyError(f"unknown section {sec_name!r}; known: {', '.join(SECTIONS)}")
    p = sec.by_name.get(pname)
    if p is None:
        raise KeyError(f"unknown parameter {pname!r} in {sec_name}; known: {', '.join(sec.by_name)}")
    return sec, p
