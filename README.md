# Musics

Tools for designing sounds on a Roland JD-XA.

New here? The [guide](docs/GUIDE.md) explains how the MIDI interface works (ports,
notes and CC, Roland SysEx, addresses and checksums) and how to build new sounds
as patch files and play them with `jdxa send` and `jdxa play`.
Le guide existe aussi [en français](docs/GUIDE.fr.md).
Pour créer des sons et des morceaux multipistes, sur le synthé, avec `jdxa` ou dans un DAW :
[guide des sons et des morceaux](docs/GUIDE-SONS-ET-MORCEAUX.fr.md) (en français).

## `jdxa`: control the JD-XA from Windows or macOS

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

### Setup on macOS (one time)

1. **Install the JD-XA USB driver for macOS** from Roland's support page for the
   JD-XA (Updates & Drivers). Pick the version for your macOS: Driver 1.0.5 is for
   Sonoma 14 or later, and 1.0.4 is for Big Sur 11 to Ventura 13. After installing,
   open **System Settings › Privacy & Security** and allow the Roland software if
   macOS asks, then restart. Connect the synth with USB and turn it on.
2. **Install Python 3.12** from https://www.python.org/downloads/macos/, or with
   Homebrew: `brew install python@3.12`. Use 3.12 rather than 3.13 or newer: the
   MIDI library (`python-rtmidi`) only ships ready-made Mac builds up to 3.12.
3. **Get this repository** and install the tool. In Terminal:

   ```bash
   git clone https://github.com/chr1st3chi3/musics.git
   cd musics
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -e .
   ```

   If `git` isn't found, macOS offers to install the Command Line Tools; accept
   and run the command again.

Each new Terminal window: `cd musics` and `source .venv/bin/activate`, then use `jdxa`.

### Check that it works

Run these in order with the synth on (the same commands work in PowerShell and
in the macOS Terminal):

```powershell
jdxa ports        # should list a port with JD-XA in its name
jdxa identity     # should print "JD-XA confirmed" and the Device ID
jdxa note C4 E4 G4                       # you should hear a chord (MIDI channel 1)
jdxa set program.level 80 -v             # program level drops to 80
jdxa read program                        # prints the current program's name, level, tempo...
jdxa read analog1_tone                   # prints analog part 1's oscillators, filter, envelopes...
jdxa send patches/example-warm-pad.yaml -v
```

Only one program can use a MIDI port at a time on Windows, so close the JD-XA
editor, a DAW, or anything else that might hold the port. macOS usually lets
programs share a port, but close them too if `jdxa identity` gets no reply.

Port names differ between systems. The tool picks the port with "JD-XA" in its
name automatically; if `jdxa ports` shows a different name, pass part of it with
`--port`.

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
| `jdxa play song.yaml` | Send a sequence's patch, then play its notes (Ctrl+C stops) |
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

Sections:

| Section | What it holds |
| --- | --- |
| `program` | name, level, tempo, mic and poly stack settings |
| `reverb`, `delay`, `vocoder`, `tfx1`, `tfx2` | program effects |
| `analog1`-`analog4`, `digital1`-`digital4` | part settings: level, pan, channel, offsets |
| `analog1_tone`-`analog4_tone` | the analog sound: OSC 1/2, AUX, filter, amp, envelopes, LFO 1/2, mod LFO, matrix |
| `digital1_tone`-`digital4_tone` | digital tone common: level, mono, unison, portamento, partial on/off |
| `digital1_partial1`-`digital4_partial3` | each digital partial: OSC, filter, amp, envelopes, LFOs |
| `analog1_mfx`-`digital4_mfx` | each part's tone MFX |
| `setup`, `system` | selected program, master level, key shift |

Run `jdxa params analog1_tone` (or any section) to see every name, its address and
its range or choices.
Patches edit the temporary (currently loaded) program; nothing is saved until you
press WRITE on the synth.

### Sequences and the Neon Rain demo

`patches/neon-rain/` holds a program with four sounds in a dark, cinematic, 80s
film-synth style (brassy swell, super-saw pad, sub bass, glassy bell) and an
original 30-second demo phrase that shows it off:

```powershell
jdxa play patches/neon-rain/demo.yaml -n   # print the note timeline, send nothing
jdxa play patches/neon-rain/demo.yaml      # load the patch and play the demo
```

A sequence file lists tracks, each with a MIDI channel and notes written as
`[start beat, note or [chord], length in beats, optional velocity]`. See
[`jdxa/sequence.py`](jdxa/sequence.py) for the format.

### What has been verified

All addresses, ranges and choice lists come from Roland's *JD-XA MIDI
Implementation* v1.00 (May 13, 2015), including the worked checksum example on
its page 20, which is one of the tests. Header `F0 41 <dev> 00 00 00 0F`,
DT1 = `12H`, RQ1 = `11H`, Device ID 17 = `10H`.

The tone sections live in the temporary tone blocks: analog part *n* at
`19 x2 00 00` and digital part *n* at `1A x1 00 00` (x = 0, 2, 4, 6).

A few tone parameters have no name in Roland's document (for example analog
tone common 00 11, 00 14, 00 16 and partial 00 0A, 00 16, 00 53), so the tool
doesn't name them either. Their addresses can still be set with `raw:` entries.

One inconsistency in Roland's document: the checksum example on page 20 calls
`18 00 02 00` "Reverb Type", but the Program Reverb table puts the reverb switch
there and the type at `18 00 02 01`. The tool follows the table.

Nothing has been tested against a real JD-XA yet.

### Running the tests

```powershell
pip install -e ".[test]"
pytest
```

The tests check message layout, checksums, address arithmetic and patch
conversion without needing the synth.
