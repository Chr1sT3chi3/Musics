import pytest

from jdxa import params, patch
from jdxa.sysex import (add_addr, checksum, dt1, dt1_packets, from_nibbles, parse_addr,
                        parse_dt1, rq1, to_nibbles)


def test_roland_checksum_known_example():
    # The well-known GS Reset message: F0 41 10 42 12 40 00 7F 00 41 F7
    assert checksum([0x40, 0x00, 0x7F, 0x00]) == 0x41


def test_checksum_makes_sum_multiple_of_128():
    body = [0x18, 0x00, 0x20, 0x0A, 0x35]
    assert (sum(body) + checksum(body)) % 128 == 0


def test_checksum_zero_case():
    assert checksum([0x00, 0x00, 0x00, 0x00, 0x00]) == 0


def test_dt1_layout():
    msg = dt1((0x18, 0x00, 0x00, 0x0C), [100])
    assert msg[:8] == [0xF0, 0x41, 0x10, 0x00, 0x00, 0x00, 0x0F, 0x12]
    assert msg[8:12] == [0x18, 0x00, 0x00, 0x0C]
    assert msg[12] == 100
    assert msg[-1] == 0xF7
    assert (sum(msg[8:-1])) % 128 == 0
    assert parse_dt1(msg) == ((0x18, 0x00, 0x00, 0x0C), [100])


def test_rq1_layout():
    msg = rq1((0x18, 0x00, 0x00, 0x00), 0x6B)
    assert msg[7] == 0x11
    assert msg[8:16] == [0x18, 0, 0, 0, 0, 0, 0, 0x6B]
    assert sum(msg[8:-1]) % 128 == 0


def test_rq1_size_uses_7bit_bytes():
    msg = rq1((0x18, 0, 0, 0), 0x100)  # 256 bytes = 00 00 02 00
    assert msg[12:16] == [0, 0, 2, 0]


def test_parse_dt1_rejects_bad_checksum():
    msg = dt1((0x18, 0, 0, 0x0C), [100])
    msg[-2] ^= 1
    with pytest.raises(ValueError):
        parse_dt1(msg)


def test_rejects_8bit_data():
    with pytest.raises(ValueError):
        dt1((0x18, 0, 0, 0), [0x80])


def test_address_arithmetic_carries_in_7_bits():
    assert add_addr((0, 0, 0, 0x7F), (0, 0, 0, 1)) == (0, 0, 1, 0)
    assert add_addr((0x18, 0, 0, 0), (0, 0, 0x24, 0), (0, 0, 0, 0x0A)) == (0x18, 0, 0x24, 0x0A)


def test_packets_split_at_256():
    msgs = dt1_packets((0x18, 0, 0, 0), [1] * 300)
    assert len(msgs) == 2
    assert msgs[1][8:12] == [0x18, 0, 2, 0]  # +256 in 7-bit address bytes


@pytest.mark.parametrize("text", ["18 00 20 0A", "18-00-20-0A", "1800200A", "18H 00H 20H 0AH"])
def test_parse_addr(text):
    assert parse_addr(text) == (0x18, 0x00, 0x20, 0x0A)


def test_nibbles():
    assert to_nibbles(0xAB, 2) == [0x0A, 0x0B]
    assert to_nibbles(12000, 4) == [0x2, 0xE, 0xE, 0x0]
    assert from_nibbles([0x2, 0xE, 0xE, 0x0]) == 12000


def test_named_param_addresses():
    sec, p = params.find("program.level")
    assert sec.address_of(p) == (0x18, 0x00, 0x00, 0x0C)
    sec, p = params.find("analog1.pan")
    assert sec.address_of(p) == (0x18, 0x00, 0x20, 0x0A)
    sec, p = params.find("digital4.receive_channel")
    assert sec.address_of(p) == (0x18, 0x00, 0x27, 0x00)
    sec, p = params.find("reverb.level")
    assert sec.address_of(p) == (0x18, 0x00, 0x02, 0x02)
    sec, p = params.find("delay.param30")
    assert sec.address_of(p) == (0x18, 0x00, 0x03, 0x78)
    sec, p = params.find("setup.program_number")
    assert sec.address_of(p) == (0x01, 0x00, 0x00, 0x06)


def test_display_values():
    _, pan = params.find("analog1.pan")
    assert pan.encode(-64) == [0] and pan.encode(0) == [64] and pan.encode(63) == [127]
    with pytest.raises(ValueError):
        pan.encode(64)
    _, ch = params.find("analog1.receive_channel")
    assert ch.encode(1) == [0] and ch.encode(16) == [15]
    _, tempo = params.find("program.tempo")
    assert tempo.encode(120) == to_nibbles(12000, 4)
    assert tempo.decode(to_nibbles(12050, 4)) == 120.5
    _, legato = params.find("analog1.legato")
    assert legato.encode("tone") == [2]
    _, name = params.find("program.name")
    assert name.encode("Pad") == [ord(c) for c in "Pad         "]
    assert name.decode(name.encode("Pad")) == "Pad"
    _, rp = params.find("reverb.param1")
    assert rp.encode(-20000) == to_nibbles(12768, 4)


def test_example_patch_builds():
    data = patch.load("patches/example-warm-pad.yaml")
    msgs = patch.to_messages(data, 0x10)
    assert msgs
    for m, _ in msgs:
        assert m[0] == 0xF0 and m[-1] == 0xF7
        assert sum(m[8:-1]) % 128 == 0


def test_device_id():
    assert patch.device_id_from(17) == 0x10
    assert patch.device_id_from(32) == 0x1F
    assert patch.device_id_from(127) == 0x7F
    with pytest.raises(ValueError):
        patch.device_id_from(5)


def test_raw_entries():
    w = patch.to_writes({"raw": [{"address": "19 00 00 05", "data": [64]},
                                 {"address": "19 00 00 10", "value": 300, "nibbles": 4}]})
    assert w[0][:2] == ((0x19, 0, 0, 5), [64])
    assert w[1][1] == [0, 1, 2, 0xC]
