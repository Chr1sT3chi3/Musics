from pathlib import Path

import pytest

from jdxa import patch, sequence
from jdxa.cli import note_number

ROOT = Path(__file__).resolve().parents[1]


def test_timing_and_order():
    seq = {"tempo": 60, "tracks": [{"channel": 2, "velocity": 70,
                                    "notes": [[0, ["C4", "E4"], 1], [1, "C4", 0.5, 99]]}]}
    ev = sequence.to_events(seq, note_number)
    assert [(e.time, e.kind, e.note) for e in ev] == [
        (0.0, "note_on", 60), (0.0, "note_on", 64),
        (1.0, "note_off", 60), (1.0, "note_off", 64),  # offs before the retrigger
        (1.0, "note_on", 60), (1.5, "note_off", 60)]
    assert ev[0].channel == 1 and ev[0].velocity == 70 and ev[4].velocity == 99


def test_bad_entries():
    with pytest.raises(ValueError):
        sequence.to_events({"tracks": [{"notes": [[0, "C4"]]}]}, note_number)
    with pytest.raises(ValueError):
        sequence.to_events({"tracks": [{"notes": [[0, "H4", 1]]}]}, note_number)
    with pytest.raises(ValueError):
        sequence.to_events({"tracks": [{"channel": 17, "notes": []}]}, note_number)


def test_play_silences_on_stop():
    sent = []

    class Out:
        def send(self, m):
            sent.append(m)
            if len(sent) == 1:
                raise KeyboardInterrupt

    ev = sequence.to_events({"tempo": 600, "tracks": [{"notes": [[0, "C4", 1]]}]}, note_number)
    with pytest.raises(KeyboardInterrupt):
        sequence.play(Out(), ev)
    assert len(sent) == 1  # first send failed, so nothing was sounding


def test_neon_rain_files():
    demo = ROOT / "patches/neon-rain/demo.yaml"
    seq = patch.load(demo)
    ev = sequence.to_events(seq, note_number)
    assert sequence.duration(ev) == pytest.approx(30.0)
    msgs = patch.to_messages(patch.load(sequence.patch_path(seq, demo)), 0x10)
    assert len(msgs) > 100
