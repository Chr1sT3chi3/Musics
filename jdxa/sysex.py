"""Roland SysEx encoding for the JD-XA.

Values here come from Roland's "JD-XA MIDI Implementation" v1.00 (May 13, 2015):

    DT1 (data set):     F0 41 dev 00 00 00 0F 12 aa bb cc dd <data...> sum F7
    RQ1 (data request): F0 41 dev 00 00 00 0F 11 aa bb cc dd ss tt uu vv sum F7

Addresses and sizes are 4 bytes, each byte 7-bit (00H-7FH). The checksum is
Roland's, as described on p. 20 of that document: the value that makes
(address + data + checksum) a multiple of 128.
"""

from __future__ import annotations

from typing import Iterable, Sequence

ROLAND_ID = 0x41
MODEL_ID = (0x00, 0x00, 0x00, 0x0F)  # JD-XA
CMD_RQ1 = 0x11
CMD_DT1 = 0x12
DEFAULT_DEVICE_ID = 0x10  # "Device ID 17" on the synth; 7FH = broadcast

# Universal non-realtime identity request: F0 7E dev 06 01 F7
IDENTITY_REQUEST = (0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7)
# Expected reply body (after F0 7E dev 06 02): 41 0F 03 00 00 ...
IDENTITY_FAMILY = (0x41, 0x0F, 0x03)

MAX_DT1_DATA = 256  # larger data must be split into packets ~20 ms apart


def checksum(payload: Iterable[int]) -> int:
    """Roland checksum over address + data bytes."""
    total = sum(payload) & 0x7F
    return (128 - total) & 0x7F


def _check7(values: Iterable[int], what: str) -> list[int]:
    out = list(values)
    for v in out:
        if not 0 <= v <= 0x7F:
            raise ValueError(f"{what} byte {v:#04x} is outside 00H-7FH")
    return out


# --- Addresses -------------------------------------------------------------
# Roland addresses are four 7-bit bytes. Treat them as a base-128 number so
# that base + offset arithmetic carries correctly (e.g. 00 00 00 7F + 1 =
# 00 00 01 00).


def addr_to_int(addr: Sequence[int]) -> int:
    a = _check7(addr, "address")
    if len(a) != 4:
        raise ValueError("an address has exactly 4 bytes")
    return (a[0] << 21) | (a[1] << 14) | (a[2] << 7) | a[3]


def int_to_addr(n: int) -> tuple[int, int, int, int]:
    if not 0 <= n < (1 << 28):
        raise ValueError(f"address {n} out of range")
    return ((n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F)


def add_addr(*parts: Sequence[int]) -> tuple[int, int, int, int]:
    return int_to_addr(sum(addr_to_int(p) for p in parts))


def parse_addr(text: str | Sequence[int]) -> tuple[int, int, int, int]:
    """Parse '18 00 20 0A', '18-00-20-0A', '1800200A' or a list of ints."""
    if not isinstance(text, str):
        return tuple(_check7(text, "address"))  # type: ignore[return-value]
    t = text.replace("-", " ").replace(":", " ").replace(",", " ").strip()
    t = t.replace("0x", "").replace("H", "").replace("h", "")
    parts = t.split()
    if len(parts) == 1 and len(parts[0]) == 8:
        parts = [parts[0][i:i + 2] for i in range(0, 8, 2)]
    if len(parts) != 4:
        raise ValueError(f"cannot read address {text!r}; use e.g. '18 00 20 0A'")
    return tuple(_check7((int(p, 16) for p in parts), "address"))  # type: ignore[return-value]


def fmt(data: Iterable[int]) -> str:
    return " ".join(f"{b:02X}" for b in data)


# --- Nibbled values --------------------------------------------------------
# Parameters marked '#' in the address map span several bytes, 4 bits each,
# most significant nibble first (e.g. ABH is sent as 0AH 0BH).


def to_nibbles(value: int, count: int) -> list[int]:
    if not 0 <= value < (1 << (4 * count)):
        raise ValueError(f"{value} does not fit in {count} nibbles")
    return [(value >> (4 * (count - 1 - i))) & 0x0F for i in range(count)]


def from_nibbles(data: Sequence[int]) -> int:
    v = 0
    for b in data:
        v = (v << 4) | (b & 0x0F)
    return v


# --- Messages ---------------------------------------------------------------


def _header(device_id: int, cmd: int) -> list[int]:
    _check7([device_id], "device id")
    return [0xF0, ROLAND_ID, device_id, *MODEL_ID, cmd]


def dt1(address: Sequence[int], data: Sequence[int],
        device_id: int = DEFAULT_DEVICE_ID) -> list[int]:
    """Build one DT1 (data set) message, including F0 ... F7."""
    a = _check7(address, "address")
    d = _check7(data, "data")
    if len(a) != 4:
        raise ValueError("an address has exactly 4 bytes")
    if not d:
        raise ValueError("DT1 needs at least one data byte")
    body = a + d
    return _header(device_id, CMD_DT1) + body + [checksum(body), 0xF7]


def dt1_packets(address: Sequence[int], data: Sequence[int],
                device_id: int = DEFAULT_DEVICE_ID) -> list[list[int]]:
    """Split long data into DT1 packets of at most 256 data bytes."""
    msgs = []
    base = addr_to_int(address)
    for i in range(0, len(data), MAX_DT1_DATA):
        msgs.append(dt1(int_to_addr(base + i), data[i:i + MAX_DT1_DATA], device_id))
    return msgs


def rq1(address: Sequence[int], size: int,
        device_id: int = DEFAULT_DEVICE_ID) -> list[int]:
    """Build an RQ1 (data request) message. `size` is a byte count."""
    a = _check7(address, "address")
    s = list(int_to_addr(size))  # size uses the same 4 x 7-bit layout
    body = a + s
    return _header(device_id, CMD_RQ1) + body + [checksum(body), 0xF7]


def parse_dt1(msg: Sequence[int]) -> tuple[tuple[int, int, int, int], list[int]]:
    """Return (address, data) from a JD-XA DT1 message; checks the checksum."""
    m = list(msg)
    if m and m[0] == 0xF0:
        m = m[1:]
    if m and m[-1] == 0xF7:
        m = m[:-1]
    if len(m) < 12 or m[0] != ROLAND_ID or tuple(m[2:6]) != MODEL_ID or m[6] != CMD_DT1:
        raise ValueError(f"not a JD-XA DT1 message: {fmt(msg)}")
    body, csum = m[7:-1], m[-1]
    if checksum(body) != csum:
        raise ValueError(f"bad checksum in {fmt(msg)}")
    return tuple(body[:4]), body[4:]  # type: ignore[return-value]
