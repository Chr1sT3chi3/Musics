"""Command line interface: `jdxa <command> ...` (or `python -m jdxa ...`)."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from . import params, patch
from .sysex import (DEFAULT_DEVICE_ID, IDENTITY_FAMILY, IDENTITY_REQUEST, add_addr, dt1, fmt,
                    int_to_addr,
                    parse_addr, parse_dt1, rq1)

NOTE_RE = re.compile(r"^([A-Ga-g])([#b]?)(-?\d+)$")
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def note_number(text: str) -> int:
    """'60', 'C4' (= 60, Roland's convention), 'F#3', 'Bb2'."""
    if text.isdigit():
        n = int(text)
    else:
        m = NOTE_RE.match(text)
        if not m:
            raise argparse.ArgumentTypeError(f"bad note {text!r}; use e.g. C4, F#3 or 60")
        letter, acc, octave = m.groups()
        n = SEMITONES[letter.upper()] + {"": 0, "#": 1, "b": -1}[acc] + (int(octave) + 1) * 12
    if not 0 <= n <= 127:
        raise argparse.ArgumentTypeError(f"note {text} is outside 0-127")
    return n


def channel(text: str) -> int:
    c = int(text)
    if not 1 <= c <= 16:
        raise argparse.ArgumentTypeError("MIDI channel must be 1-16")
    return c - 1


def byte(text: str) -> int:
    v = int(text, 0)
    if not 0 <= v <= 127:
        raise argparse.ArgumentTypeError("value must be 0-127")
    return v


def _out(args):
    from .midi_io import open_output

    return open_output(args.port)


def _dev(args) -> int:
    return patch.device_id_from(args.device_id) if args.device_id is not None else DEFAULT_DEVICE_ID


def _show(msg, args, label=""):
    if args.verbose or args.dry_run:
        print(f"{fmt(msg)}" + (f"   ; {label}" if label else ""))


def _send_all(args, messages):
    """messages: list of (bytes, label). Honors --dry-run."""
    if args.dry_run:
        for m, label in messages:
            _show(m, args, label)
        return
    from .midi_io import send_sysex

    with _out(args) as out:
        for m, label in messages:
            _show(m, args, label)
            send_sysex(out, m)
            time.sleep(args.gap / 1000)


# --- commands ---------------------------------------------------------------


def cmd_ports(args):
    from .midi_io import list_ports

    outs, ins = list_ports()
    print("MIDI outputs:")
    for n in outs:
        print(f"  {n}")
    print("MIDI inputs:")
    for n in ins:
        print(f"  {n}")
    if not any("jd-xa" in n.lower() for n in outs):
        print("\nNo port named JD-XA found. Is the synth on, the USB cable in, and the "
              "Roland JD-XA driver installed? Close other apps that might hold the port.")


def cmd_identity(args):
    from .midi_io import open_input, receive_sysex, send_sysex

    with open_input(args.port) as inp, _out(args) as out:
        send_sysex(out, IDENTITY_REQUEST)
        for msg in receive_sysex(inp, args.timeout, until_count=1):
            print(f"Reply: {fmt(msg)}")
            if len(msg) > 8 and msg[1] == 0x7E and msg[3:5] == [0x06, 0x02]:
                ok = tuple(msg[5:8]) == IDENTITY_FAMILY
                print(f"Device ID: {msg[2] + 1}  ({'JD-XA confirmed' if ok else 'not a JD-XA?'})")
            return
    print("No reply. Check the port (jdxa ports) and that the synth is on.")
    sys.exit(1)


def cmd_note(args):
    import mido

    msgs = []
    for n in args.notes:
        msgs.append(mido.Message("note_on", channel=args.channel, note=n, velocity=args.velocity))
    if args.dry_run:
        for m in msgs:
            print(m)
        return
    with _out(args) as out:
        for m in msgs:
            out.send(m)
        time.sleep(args.length)
        for m in msgs:
            out.send(mido.Message("note_off", channel=args.channel, note=m.note))


def cmd_cc(args):
    import mido

    m = mido.Message("control_change", channel=args.channel, control=args.control, value=args.value)
    if args.dry_run:
        print(m)
        return
    with _out(args) as out:
        out.send(m)


def cmd_pc(args):
    import mido

    msgs = []
    if args.bank_msb is not None:
        msgs.append(mido.Message("control_change", channel=args.channel, control=0, value=args.bank_msb))
    if args.bank_lsb is not None:
        msgs.append(mido.Message("control_change", channel=args.channel, control=32, value=args.bank_lsb))
    msgs.append(mido.Message("program_change", channel=args.channel, program=args.program - 1))
    if args.dry_run:
        for m in msgs:
            print(m)
        return
    with _out(args) as out:
        for m in msgs:
            out.send(m)


def cmd_set(args):
    dev = _dev(args)
    if " " in args.target or re.fullmatch(r"[0-9A-Fa-f]{8}", args.target):
        addr = parse_addr(args.target)
        data = [int(v, 0) for v in args.value]
        label = f"raw {fmt(addr)}"
    else:
        sec, p = params.find(args.target)
        if len(args.value) != 1:
            raise SystemExit("give one value for a named parameter")
        value = args.value[0]
        addr, data = sec.address_of(p), p.encode(value)
        label = f"{args.target} = {value}"
    _send_all(args, [(dt1(addr, data, dev), label)])


def _request(args, addr, size):
    """Send RQ1 and return the merged data of the DT1 replies."""
    from .midi_io import open_input, receive_sysex, send_sysex

    dev = _dev(args)
    req = rq1(addr, size, dev)
    _show(req, args, "RQ1")
    if args.dry_run:
        return None
    data: list[int] = []
    with open_input(args.port) as inp, _out(args) as out:
        send_sysex(out, req)
        for msg in receive_sysex(inp, args.timeout):
            try:
                _, chunk = parse_dt1(msg)
            except ValueError:
                continue
            _show(msg, args, "reply")
            data.extend(chunk)
            if len(data) >= size:
                break
    return data


def cmd_get(args):
    addr = parse_addr(args.address)
    size = int(args.size, 0)
    data = _request(args, addr, size)
    if data is None:
        return
    if not data:
        print("No reply. The address or size may be wrong (sizes must match the synth's "
              "block size), or the Device ID differs (try --device-id 17 or 127).")
        sys.exit(1)
    for i in range(0, len(data), 16):
        print(f"+{i:04X}: {fmt(data[i:i + 16])}")


def cmd_read(args):
    """Read a section and print it as patch-file YAML/JSON."""
    result = {}
    for sec_name in args.sections:
        sec = params.SECTIONS.get(sec_name)
        if sec is None:
            raise SystemExit(f"unknown section {sec_name!r}; known: {', '.join(params.SECTIONS)}")
        mem: dict[int, int] = {}  # section offset -> byte
        complete = True
        for off, size in sec.read_blocks():
            data = _request(args, add_addr(sec.base, int_to_addr(off)), size)
            if data is None:
                complete = False
                continue
            if len(data) < size:
                print(f"# {sec_name}: no complete reply at +{off:04X} ({len(data)}/{size} bytes)",
                      file=sys.stderr)
                complete = False
                continue
            mem.update({off + i: b for i, b in enumerate(data)})
        if not complete:
            continue
        result[sec_name] = {p.name: p.decode([mem[p.offset + i] for i in range(p.size)])
                            for p in sec.params}
    if args.dry_run:
        return
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        import yaml

        print(yaml.safe_dump(result, sort_keys=False, allow_unicode=True), end="")


def _patch_messages(args):
    data = patch.load(args.file)
    dev = _dev(args) if args.device_id is not None else (
        patch.device_id_from(data.get("device_id")) or DEFAULT_DEVICE_ID)
    return patch.to_messages(data, dev)


def cmd_send(args):
    msgs = _patch_messages(args)
    _send_all(args, msgs)
    if not args.dry_run:
        print(f"Sent {len(msgs)} parameter change(s) from {args.file}.")


def cmd_build(args):
    msgs = _patch_messages(args)
    out = Path(args.output or Path(args.file).with_suffix(".syx"))
    out.write_bytes(bytes(b for m, _ in msgs for b in m))
    for m, label in msgs:
        print(f"{fmt(m)}   ; {label}")
    print(f"Wrote {len(msgs)} message(s) to {out}")


def cmd_play(args):
    from . import sequence

    seq = patch.load(args.file)
    events = sequence.to_events(seq, note_number)
    ppath = None if args.no_patch else sequence.patch_path(seq, args.file)
    print(f"{args.file}: {len(events) // 2} notes, {sequence.duration(events):.1f} s"
          + (f", patch {ppath}" if ppath else ""))
    if args.dry_run:
        for e in events:
            print(f"{e.time:7.3f}s  ch{e.channel + 1:<2} {e.kind:8} {e.note:3} vel {e.velocity}")
        return
    if ppath:
        args.file = str(ppath)
        _send_all(args, _patch_messages(args))
        time.sleep(0.5)  # let the synth settle after the parameter changes
    with _out(args) as out:
        def show(e):
            if args.verbose:
                print(f"{e.time:7.3f}s  ch{e.channel + 1:<2} {e.kind:8} {e.note}")
        try:
            sequence.play(out, events, show)
        except KeyboardInterrupt:
            print("Stopped.")


def cmd_listen(args):
    from .midi_io import open_input

    print("Listening; press Ctrl+C to stop.")
    with open_input(args.port) as inp:
        try:
            for msg in inp:
                if msg.type in ("clock", "active_sensing"):
                    continue
                if msg.type == "sysex":
                    print("sysex", fmt([0xF0, *msg.data, 0xF7]))
                else:
                    print(msg)
        except KeyboardInterrupt:
            pass


def cmd_params(args):
    for name, sec in params.SECTIONS.items():
        if args.section and name != args.section:
            continue
        print(f"[{name}]  base {fmt(sec.base)}")
        for p in sec.params:
            lo, hi = p.decode_raw(p.raw_min), p.decode_raw(p.raw_max)
            rng = "text" if p.text_len else (
                "/".join(p.choices) if p.choices else f"{lo}..{hi}")
            print(f"  {p.name:24} {fmt(sec.address_of(p))}  {rng}"
                  + (f"   ({p.note})" if p.note else ""))
        if args.section is None:
            print()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="jdxa", description="Control a Roland JD-XA over MIDI.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--port", help="part of the MIDI port name (default: JD-XA)")
    common.add_argument("--device-id", help="synth Device ID as shown on screen, 17-32 (default 17)")
    common.add_argument("-n", "--dry-run", action="store_true", help="print messages, send nothing")
    common.add_argument("-v", "--verbose", action="store_true", help="print every message sent")
    common.add_argument("--gap", type=float, default=20, help="ms between SysEx messages (default 20)")
    common.add_argument("--timeout", type=float, default=1.0, help="seconds to wait for replies")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ports", parents=[common], help="list MIDI ports").set_defaults(func=cmd_ports)
    sub.add_parser("identity", parents=[common], help="ask the synth to identify itself"
                   ).set_defaults(func=cmd_identity)

    p = sub.add_parser("note", parents=[common], help="play notes, e.g. `jdxa note C4 E4 G4`")
    p.add_argument("notes", nargs="+", type=note_number)
    p.add_argument("-c", "--channel", type=channel, default=0, help="1-16 (default 1)")
    p.add_argument("--velocity", type=byte, default=100)
    p.add_argument("-l", "--length", type=float, default=0.8, help="seconds (default 0.8)")
    p.set_defaults(func=cmd_note)

    p = sub.add_parser("cc", parents=[common], help="send a control change, e.g. `jdxa cc 74 90`")
    p.add_argument("control", type=byte)
    p.add_argument("value", type=byte)
    p.add_argument("-c", "--channel", type=channel, default=0)
    p.set_defaults(func=cmd_cc)

    p = sub.add_parser("pc", parents=[common], help="program change (with optional bank select)")
    p.add_argument("program", type=int, help="1-128")
    p.add_argument("--bank-msb", type=byte)
    p.add_argument("--bank-lsb", type=byte)
    p.add_argument("-c", "--channel", type=channel, default=0)
    p.set_defaults(func=cmd_pc)

    p = sub.add_parser("set", parents=[common],
                       help="set one parameter: `jdxa set analog1.pan -20` or `jdxa set \"18 00 00 0C\" 100`")
    p.add_argument("target", help="section.param, or a 4-byte hex address")
    p.add_argument("value", nargs="+")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("get", parents=[common], help="read raw bytes: `jdxa get \"18 00 00 00\" 0x6B`")
    p.add_argument("address")
    p.add_argument("size", help="number of bytes, e.g. 12 or 0x0C")
    p.set_defaults(func=cmd_get)

    p = sub.add_parser("read", parents=[common], help="read sections as a patch file, e.g. `jdxa read program reverb`")
    p.add_argument("sections", nargs="+")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_read)

    p = sub.add_parser("send", parents=[common], help="send a patch file (YAML/JSON) to the synth")
    p.add_argument("file")
    p.set_defaults(func=cmd_send)

    p = sub.add_parser("build", parents=[common], help="convert a patch file to a .syx file (no synth needed)")
    p.add_argument("file")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("play", parents=[common],
                       help="play a note sequence file (sends its patch first), e.g. `jdxa play patches/neon-rain/demo.yaml`")
    p.add_argument("file")
    p.add_argument("--no-patch", action="store_true", help="play the notes without sending the patch")
    p.set_defaults(func=cmd_play)

    sub.add_parser("listen", parents=[common], help="print everything the synth sends"
                   ).set_defaults(func=cmd_listen)

    p = sub.add_parser("params", parents=[common], help="list named parameters and addresses")
    p.add_argument("section", nargs="?")
    p.set_defaults(func=cmd_params)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (ValueError, KeyError) as e:
        raise SystemExit(f"error: {e.args[0] if e.args else e}")


if __name__ == "__main__":
    main()
