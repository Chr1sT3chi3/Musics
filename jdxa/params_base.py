"""The Param type shared by the parameter tables."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .sysex import from_nibbles, to_nibbles


@dataclass(frozen=True)
class Param:
    name: str
    offset: int                 # byte offset inside its section (7-bit layout)
    raw_min: int
    raw_max: int
    display_offset: int = 0     # display = raw - display_offset
    nibbles: int = 0            # 0 = one plain byte; N = N nibbled bytes
    scale: float = 1            # display = (raw - display_offset) / scale
    choices: tuple[str, ...] = ()  # names for raw values 0..n
    text_len: int = 0           # >0 for ASCII text parameters
    note: str = ""

    @property
    def size(self) -> int:
        if self.text_len:
            return self.text_len
        return self.nibbles or 1

    def encode(self, value) -> list[int]:
        """Display value (or choice name / text) -> raw data bytes."""
        if self.text_len:
            s = str(value)[: self.text_len].ljust(self.text_len)
            raw = [ord(c) for c in s]
            if any(not 32 <= r <= 127 for r in raw):
                raise ValueError(f"{self.name}: only plain ASCII characters are allowed")
            return raw
        names = [c.upper() for c in self.choices]
        if isinstance(value, bool):
            # YAML reads ON/OFF as true/false
            word = "ON" if value else "OFF"
            raw = names.index(word) if word in names else int(value)
        elif self.choices and str(value).strip().upper() in names:
            raw = names.index(str(value).strip().upper())
        elif self.choices and isinstance(value, str):
            raise ValueError(f"{self.name}: {value!r} is not one of {', '.join(self.choices)}")
        else:
            raw = round(float(value) * self.scale) + self.display_offset
        if not self.raw_min <= raw <= self.raw_max:
            lo = self.decode_raw(self.raw_min)
            hi = self.decode_raw(self.raw_max)
            raise ValueError(f"{self.name}: {value} is outside {lo}..{hi}")
        return to_nibbles(raw, self.nibbles) if self.nibbles else [raw]

    def decode_raw(self, raw: int):
        if self.choices and 0 <= raw < len(self.choices):
            return self.choices[raw]
        v = (raw - self.display_offset) / self.scale
        return int(v) if float(v).is_integer() else v

    def decode(self, data: Sequence[int]):
        if self.text_len:
            return "".join(chr(b) for b in data).rstrip()
        raw = from_nibbles(data) if self.nibbles else data[0]
        return self.decode_raw(raw)
