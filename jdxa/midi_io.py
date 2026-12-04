"""MIDI port handling (mido + python-rtmidi)."""

from __future__ import annotations

import time
from typing import Iterator, Sequence

DEFAULT_PORT_HINT = "JD-XA"


def _mido():
    try:
        import mido
    except ImportError as e:  # pragma: no cover
        raise SystemExit("mido is not installed. Run:  pip install -r requirements.txt") from e
    return mido


def list_ports() -> tuple[list[str], list[str]]:
    mido = _mido()
    return mido.get_output_names(), mido.get_input_names()


def _pick(names: list[str], hint: str | None, kind: str) -> str:
    hint = hint or DEFAULT_PORT_HINT
    exact = [n for n in names if n == hint]
    if exact:
        return exact[0]
    matches = [n for n in names if hint.lower() in n.lower()]
    if not matches:
        listing = "\n  ".join(names) or "(none)"
        raise SystemExit(f"No MIDI {kind} port matching {hint!r}. Available:\n  {listing}\n"
                         "Use --port with part of the name (see `jdxa ports`).")
    # Roland drivers on Windows often add a second port (e.g. "MIDIOUT2 (JD-XA)");
    # prefer the shortest, plain name, which is the main port.
    matches.sort(key=lambda n: (len(n), n))
    return matches[0]


def open_output(hint: str | None = None):
    mido = _mido()
    return mido.open_output(_pick(mido.get_output_names(), hint, "output"))


def open_input(hint: str | None = None):
    mido = _mido()
    return mido.open_input(_pick(mido.get_input_names(), hint, "input"))


def send_sysex(out, msg: Sequence[int]) -> None:
    mido = _mido()
    m = list(msg)
    if m[0] != 0xF0 or m[-1] != 0xF7:
        raise ValueError("SysEx must start with F0 and end with F7")
    out.send(mido.Message("sysex", data=m[1:-1]))


def receive_sysex(inp, timeout: float, until_count: int | None = None) -> Iterator[list[int]]:
    """Yield SysEx messages (with F0/F7) until timeout passes with nothing new."""
    deadline = time.monotonic() + timeout
    got = 0
    while time.monotonic() < deadline:
        msg = inp.poll()
        if msg is None:
            time.sleep(0.002)
            continue
        if msg.type == "sysex":
            got += 1
            deadline = time.monotonic() + timeout
            yield [0xF0, *msg.data, 0xF7]
            if until_count and got >= until_count:
                return
