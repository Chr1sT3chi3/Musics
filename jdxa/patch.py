"""Readable patch files (YAML or JSON) -> JD-XA SysEx messages.

Example (YAML):

    name: Warm Pad              # program name, up to 12 characters
    program:
      level: 100
      tempo: 120
    reverb:
      switch: ON
      level: 80
    analog1:
      level: 110
      pan: -10
      cutoff_offset: 12
    raw:                        # any address not named yet
      - address: "19 00 00 05"
        data: [64]

Top-level keys other than `name`, `device_id` and `raw` are section names
from jdxa.params.SECTIONS. All values are in on-screen ("display") units.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import params
from .sysex import dt1_packets, parse_addr

Write = tuple[tuple[int, int, int, int], list[int], str]  # address, data, label


def load(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        return json.loads(text)
    import yaml  # PyYAML

    data = yaml.safe_load(text)
    return data or {}


def device_id_from(value) -> int | None:
    """Accept the synth's on-screen Device ID (17-32) or a raw 10H-1FH/7FH."""
    if value is None:
        return None
    v = int(value, 0) if isinstance(value, str) else int(value)
    if 17 <= v <= 32:
        return v - 1
    if 0x10 <= v <= 0x1F or v == 0x7F:
        return v
    raise ValueError(f"device_id {value} should be 17-32 (as shown on the JD-XA)")


def to_writes(patch: dict[str, Any]) -> list[Write]:
    writes: list[Write] = []
    patch = dict(patch)
    patch.pop("device_id", None)
    raw = patch.pop("raw", []) or []
    if "name" in patch:
        patch.setdefault("program", {})
        patch["program"] = {"name": patch.pop("name"), **(patch["program"] or {})}

    for sec_name, values in patch.items():
        if sec_name not in params.SECTIONS:
            raise ValueError(f"unknown section {sec_name!r}; known: {', '.join(params.SECTIONS)}, raw")
        sec = params.SECTIONS[sec_name]
        for pname, value in (values or {}).items():
            _, p = params.find(f"{sec_name}.{pname}")
            writes.append((sec.address_of(p), p.encode(value), f"{sec_name}.{pname} = {value}"))

    for i, entry in enumerate(raw):
        addr = parse_addr(entry["address"])
        if "data" in entry:
            data = [int(x, 16) if isinstance(x, str) else int(x) for x in entry["data"]]
        else:
            from .sysex import to_nibbles

            n = int(entry.get("nibbles", 0))
            v = int(entry["value"])
            data = to_nibbles(v, n) if n else [v]
        writes.append((addr, data, entry.get("label", f"raw[{i}]")))
    return writes


def to_messages(patch: dict[str, Any], device_id: int) -> list[tuple[list[int], str]]:
    out = []
    for addr, data, label in to_writes(patch):
        for msg in dt1_packets(addr, data, device_id):
            out.append((msg, label))
    return out
