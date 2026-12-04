"""Tiny note sequences in YAML, played with `jdxa play`.

Example:

    tempo: 64                 # BPM; one beat = one quarter note
    patch: neon-rain.yaml     # optional, sent before playing (relative to this file)
    tracks:
      - name: pad
        channel: 3            # MIDI channel 1-16
        velocity: 80          # default for this track
        notes:
          # [start beat, note or [notes], length in beats, optional velocity]
          - [0, [D3, F3, A3, E4], 16]
          - [16, Bb2, 8, 90]

Beats count from 0. Notes use the same names as `jdxa note` (C4 = 60).
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class Event:
    time: float          # seconds from the start
    kind: str            # "note_on" or "note_off"
    channel: int         # 0-15
    note: int
    velocity: int


def _note(value, to_number: Callable[[str], int]) -> int:
    if isinstance(value, int):
        return value
    try:
        return to_number(str(value))
    except argparse.ArgumentTypeError as e:
        raise ValueError(str(e)) from None


def to_events(seq: dict[str, Any], to_number: Callable[[str], int]) -> list[Event]:
    tempo = float(seq.get("tempo", 120))
    if tempo <= 0:
        raise ValueError("tempo must be above 0")
    beat = 60.0 / tempo
    events: list[Event] = []
    for t_i, track in enumerate(seq.get("tracks") or []):
        ch = int(track.get("channel", 1))
        if not 1 <= ch <= 16:
            raise ValueError(f"track {t_i + 1}: channel must be 1-16")
        default_vel = int(track.get("velocity", 100))
        for n_i, item in enumerate(track.get("notes") or []):
            if not isinstance(item, (list, tuple)) or len(item) not in (3, 4):
                raise ValueError(f"track {t_i + 1} note {n_i + 1}: use [start, note(s), length, velocity?]")
            start, notes, length = float(item[0]), item[1], float(item[2])
            vel = int(item[3]) if len(item) == 4 else default_vel
            if length <= 0 or start < 0 or not 1 <= vel <= 127:
                raise ValueError(f"track {t_i + 1} note {n_i + 1}: bad start, length or velocity")
            for n in notes if isinstance(notes, (list, tuple)) else [notes]:
                num = _note(n, to_number)
                events.append(Event(start * beat, "note_on", ch - 1, num, vel))
                events.append(Event((start + length) * beat, "note_off", ch - 1, num, 0))
    # note_offs first at equal times, so a repeated note retriggers cleanly
    events.sort(key=lambda e: (e.time, e.kind != "note_off"))
    return events


def duration(events: list[Event]) -> float:
    return max((e.time for e in events), default=0.0)


def play(out, events: list[Event], on_event: Callable[[Event], None] | None = None) -> None:
    """Send events on time. Ctrl+C stops and silences every note that is still on."""
    import mido

    sounding: set[tuple[int, int]] = set()
    t0 = time.perf_counter()
    try:
        for e in events:
            wait = e.time - (time.perf_counter() - t0)
            if wait > 0:
                time.sleep(wait)
            out.send(mido.Message(e.kind, channel=e.channel, note=e.note, velocity=e.velocity))
            key = (e.channel, e.note)
            sounding.add(key) if e.kind == "note_on" else sounding.discard(key)
            if on_event:
                on_event(e)
    finally:
        for ch, n in sounding:
            out.send(mido.Message("note_off", channel=ch, note=n, velocity=0))


def patch_path(seq: dict[str, Any], seq_file: str | Path) -> Path | None:
    p = seq.get("patch")
    return (Path(seq_file).parent / p) if p else None
