# Musics

Tools for designing sounds on a Roland JD-XA.

## `jdxa`: control the JD-XA from Windows

A small command-line tool that talks to the JD-XA over USB MIDI. It can:

- play notes, send control changes (CC) and program changes
- set any synth parameter with Roland SysEx (DT1), with the checksum computed for you
- read parameters back from the synth (RQ1)
- send whole patches written as readable YAML or JSON files
- turn a patch file into a `.syx` file without a synth attached

### Setup on Windows (one time)

1. **Install the JD-XA USB driver** from Roland's support page for the JD-XA
   (Updates & Drivers), then connect the synth with USB and turn it on.
2. **Install Python 3.12** from https://www.python.org/downloads/ (tick
   "Add python.exe to PATH"), or in a terminal: `winget install Python.Python.3.12`.
   Use 3.12 rather than 3.13 or newer: the MIDI library (`python-rtmidi`) only
   ships ready-made Windows builds up to 3.12.
3. **Get this repository** and install the tool. In PowerShell:

   ```powershell
   git clone https://github.com/chr1st3chi3/musics.git
   cd musics
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -e .
   ```

   If PowerShell refuses to run `Activate.ps1`, run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use
   `.venv\Scripts\activate.bat` from `cmd` instead.

Each new terminal: `cd musics` and `.\.venv\Scripts\Activate.ps1`, then use `jdxa`.

### Check that it works

Run these in order with the synth on:

```powershell
jdxa ports        # should list a port with JD-XA in its name
jdxa identity     # should print "JD-XA confirmed" and the Device ID
jdxa note C4 E4 G4                       # you should hear a chord (MIDI channel 1)
jdxa set program.level 80 -v             # program level drops to 80
jdxa read program                        # prints the current program's name, level, tempo...
jdxa send patches/example-warm-pad.yaml -v
```

Only one program can use a MIDI port at a time on Windows, so close the JD-XA
editor, a DAW, or anything else that might hold the port.

If `identity` prints a Device ID other than 17, add `--device-id <that number>`
to the commands, or put `device_id: <number>` in your patch files.

### Commands

| Command | What it does |
| --- | --- |
| `jdxa ports` | List MIDI inputs and outputs |
| `jdxa identity` | Ask the synth to identify itself |
| `jdxa note C4 E4 G4 -c 1 -l 1.5` | Play notes on channel 1 for 1.5 s |
| `jdxa cc 74 90 -c 1` | Send CC 74 = 90 on channel 1 |
| `jdxa pc 12 --bank-msb 85 --bank-lsb 0` | Bank select + program change |
| `jdxa set analog1.pan -20` | Set a named parameter (display units) |
| `jdxa set "18 00 00 0C" 100` | Set raw bytes at a SysEx address |
| `jdxa get "18 00 00 00" 0x6B` | Read raw bytes from the synth |
| `jdxa read program reverb analog1` | Read sections and print them as a patch file |
| `jdxa send my-patch.yaml` | Send a patch file |
| `jdxa build my-patch.yaml -o my-patch.syx` | Convert a patch file to `.syx` (no synth needed) |
| `jdxa listen` | Print every MIDI message the synth sends (turn knobs to see them) |
| `jdxa params [section]` | List named parameters, addresses and ranges |

Options for every command: `--port <part of name>`, `--device-id 17-32`,
`-n/--dry-run` (print the bytes, send nothing), `-v/--verbose`.

`jdxa read program > patches/current.yaml` saves the synth's current settings as a
patch file you can edit and send back.

### Patch files

See [`patches/example-warm-pad.yaml`](patches/example-warm-pad.yaml). Each top-level
key is a section, and values are in the units the synth shows on screen:

```yaml
name: Warm Pad
program: { level: 100, tempo: 96 }
reverb:  { switch: ON, level: 90 }
analog1: { pan: -12, cutoff_offset: -8, attack_offset: 30 }
raw:
  - { address: "18 00 00 0C", data: [100] }
```

Sections: `program`, `reverb`, `delay`, `vocoder`, `tfx1`, `tfx2`,
`analog1`-`analog4`, `digital1`-`digital4` (part settings), `setup`, `system`.
Patches edit the temporary (currently loaded) program; nothing is saved until you
press WRITE on the synth.

### What has been verified

The SysEx format and addresses come from Roland's *JD-XA MIDI Implementation*
v1.00 (May 13, 2015):

- Header `F0 41 <dev> 00 00 00 0F`, DT1 = `12H`, RQ1 = `11H`, Device ID 10H-1FH (17-32 on screen).
- Identity reply `F0 7E dev 06 02 41 0F 03 ...`.
- Addresses of Setup, System, Temporary Program and its Common, Reverb, Delay,
  Vocoder, TFX and Part blocks, with the parameter ranges used here.

Not yet verified, so not given names in the tool:

- The **tone** parameters (oscillators, filter, envelopes, LFO for the analog
  parts; partials for the digital parts). The temporary tone blocks start at
  `19 00 00 00` (analog 1), `19 20 00 00`, `19 40 00 00`, `19 60 00 00`, and
  `1A 00 00 00` (digital 1) to `1A 60 00 00`, but the tables inside them still
  need checking. Use `raw:` entries or `jdxa get` to work with them meanwhile.
- The checksum is Roland's standard one (the same in every Roland MIDI
  implementation); the JD-XA document's own checksum page wasn't read.
- The default Device ID (17) is Roland's usual default; `jdxa identity` shows the real one.

### Running the tests

```powershell
pip install -e ".[test]"
pytest
```

The tests check message layout, checksums, address arithmetic and patch
conversion without needing the synth.
