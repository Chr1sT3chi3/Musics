# The JD-XA, MIDI and `jdxa`: a guide to building and playing sounds

*[Version française](GUIDE.fr.md)*

This guide explains how the `jdxa` tool talks to the Roland JD-XA, and how to use
it to design new sounds as patch files and play them back as note sequences. It
is based on the code in [`jdxa/`](../jdxa) and the patches in
[`patches/`](../patches), and every byte example below was printed by the tool
itself with `--dry-run`.

> **Hardware status.** All addresses, ranges and the checksum rule were checked
> against Roland's *JD-XA MIDI Implementation* v1.00 (May 13, 2015), and the
> tests check the bytes the tool builds. **Nothing has been tried on a real
> JD-XA yet.** Where something depends on how the synth actually behaves, this
> guide says so. If you find a difference, `jdxa listen` and `jdxa get` are the
> tools for finding out why (see [Troubleshooting](#8-troubleshooting)).

Setup (driver, Python 3.12, `pip install -e .`) is in the [README](../README.md).

## Contents

1. [How the pieces fit together](#1-how-the-pieces-fit-together)
2. [MIDI basics: ports, channels, notes and CC](#2-midi-basics-ports-channels-notes-and-cc)
3. [SysEx: how parameters are set and read](#3-sysex-how-parameters-are-set-and-read)
4. [How the JD-XA's memory is laid out](#4-how-the-jd-xas-memory-is-laid-out)
5. [From a patch file to SysEx](#5-from-a-patch-file-to-sysex)
6. [Building a new sound](#6-building-a-new-sound)
7. [Playing sounds: `note`, `send` and `play`](#7-playing-sounds-note-send-and-play)
8. [Troubleshooting](#8-troubleshooting)
9. [Quick reference](#9-quick-reference)

---

## 1. How the pieces fit together

```
patch.yaml ──► jdxa/patch.py ──► jdxa/params.py ──► jdxa/sysex.py ──► jdxa/midi_io.py ──► USB ──► JD-XA
 (readable)     (sections →        (name → address,    (DT1/RQ1 bytes,     (mido + python-rtmidi,
                 writes)            display → raw)      checksum)           port selection)

demo.yaml ──► jdxa/sequence.py ──► note_on / note_off events, timed in seconds ──► same port
```

| File | Job |
| --- | --- |
| `jdxa/cli.py` | The `jdxa` command and its subcommands |
| `jdxa/midi_io.py` | Finds the JD-XA port, sends and receives SysEx |
| `jdxa/sysex.py` | Builds and parses Roland DT1/RQ1 messages, address arithmetic, checksums, nibbles |
| `jdxa/params_base.py` | The `Param` type: how one parameter converts between screen values and bytes |
| `jdxa/params.py` | Sections (program, effects, parts, setup, system) and their base addresses |
| `jdxa/tone_params.py` | The tone tables: analog tone, digital tone, digital partials, MFX |
| `jdxa/patch.py` | Loads a YAML/JSON patch file and turns it into DT1 messages |
| `jdxa/sequence.py` | Loads a note sequence and plays it in real time |

There are two separate kinds of MIDI traffic:

- **Channel messages** (note on/off, control change, program change) play the
  synth and move its controls, like the keyboard and knobs do. Each goes to one
  MIDI channel.
- **System Exclusive (SysEx)** messages are Roland-specific. They write or read
  any parameter in the synth's memory by address. This is how patch files work.

---

## 2. MIDI basics: ports, channels, notes and CC

### Ports

Over USB, the JD-XA driver creates MIDI input and output ports on the computer.
`jdxa ports` lists them all. Every command opens the port whose name contains
`JD-XA` (`midi_io._pick`): an exact match wins, otherwise the shortest name that
contains the hint. Roland's Windows driver may add a second port such as
`MIDIOUT2 (JD-XA)`; picking the shortest name chooses the main one. If your port
is named differently, pass part of its name with `--port`:

```powershell
jdxa ports
jdxa note C4 --port "JD-XA"
```

On Windows only one program can hold a port at a time, so close the Roland
editor, a DAW or anything else using the synth before running `jdxa`.

> Not yet confirmed on hardware: the exact port names on Windows and macOS.

### Channels and parts

MIDI has 16 channels. The JD-XA has eight parts (analog 1-4, digital 1-4), and
each part listens on its own **receive channel**, which you set in a patch file
with `receive_channel: 1..16` in the part's section (for example `analog1`).
Notes and CCs sent on that channel reach that part. In `jdxa`, channels are
always written 1-16, as on the synth's screen; the tool sends 0-15 on the wire.

### Notes

`jdxa note` and sequence files accept note names or numbers. The tool uses
Roland's convention, **C4 = 60** (middle C), so `A4` = 69, `D2` = 38 and
`Bb1` = 34. Sharps use `#`, flats use `b`. In YAML, quote names with `#`
(`"C#3"`), because `#` would otherwise start a comment.

```powershell
jdxa note C4 E4 G4                 # C major chord on channel 1, 0.8 s
jdxa note D2 -c 2 -l 3 --velocity 110   # a 3-second bass note on channel 2
jdxa note C4 E4 G4 -n              # print the messages instead of sending
```

`-n` prints exactly what would be sent:

```
note_on channel=0 note=60 velocity=100 time=0
note_on channel=0 note=64 velocity=100 time=0
note_on channel=0 note=67 velocity=100 time=0
```

### Control change (CC) and program change

A CC is a controller number (0-127) and a value (0-127) on one channel. Several
part parameters in the JD-XA's tables are documented as doing the same thing as
a CC, which is handy for live tweaks while a note sounds:

| CC | Effect on the part | Patch-file equivalent (part section) |
| --- | --- | --- |
| 7 | Level | `level` |
| 10 | Pan | `pan` |
| 74 | Filter cutoff offset | `cutoff_offset` |
| 71 | Resonance offset | `resonance_offset` |
| 73 | Attack offset | `attack_offset` |
| 75 | Decay offset | `decay_offset` |
| 72 | Release offset | `release_offset` |
| 91 | Reverb send | `reverb_send` |

```powershell
jdxa cc 74 90 -c 1     # open the filter on whatever part listens on channel 1
```

A program change selects a stored program, optionally after a bank select
(CC 0 = bank MSB, CC 32 = bank LSB). Programs are numbered 1-128 on the command
line; the tool subtracts one:

```powershell
jdxa pc 12 --bank-msb 85 --bank-lsb 0 -n
```
```
control_change channel=0 control=0 value=85 time=0
control_change channel=0 control=32 value=0 time=0
program_change channel=0 program=11 time=0
```

> The bank numbers above are only an example. Check the bank select values for
> the JD-XA's program banks in Roland's documentation before relying on them.

The tool does not send pitch bend, aftertouch or mod wheel messages; use a
keyboard or DAW for those.

### Listening

`jdxa listen` prints every message the synth sends (clock and active sensing are
hidden). Turn a knob or play a key to see what it transmits:

```powershell
jdxa listen
```

---

## 3. SysEx: how parameters are set and read

### Message layout

Roland synths use two SysEx commands, both defined in `jdxa/sysex.py`:

```
DT1  (data set, 12H):      F0 41 dev 00 00 00 0F 12  aa bb cc dd  data...       sum F7
RQ1  (data request, 11H):  F0 41 dev 00 00 00 0F 11  aa bb cc dd  ss tt uu vv   sum F7
```

| Bytes | Meaning |
| --- | --- |
| `F0` | Start of SysEx |
| `41` | Roland's manufacturer ID |
| `dev` | Device ID. The synth's screen shows 17-32; the byte is one less, so the default **17 is `10`** |
| `00 00 00 0F` | Model ID of the JD-XA |
| `12` / `11` | Command: DT1 (write) or RQ1 (read request) |
| `aa bb cc dd` | Four-byte address |
| `data...` | One or more data bytes (DT1) |
| `ss tt uu vv` | Number of bytes requested, in the same 4-byte format (RQ1) |
| `sum` | Roland checksum |
| `F7` | End of SysEx |

Every byte between `F0` and `F7` must be 7-bit (`00`-`7F`). The tool refuses
anything larger.

### The checksum

The checksum is the value that makes *address bytes + data bytes + checksum* a
multiple of 128 (`sysex.checksum`):

```python
total = sum(address + data) & 0x7F
checksum = (128 - total) & 0x7F
```

Worked example, setting analog part 1's pan to -20:

```powershell
jdxa set analog1.pan -20 -n
```
```
F0 41 10 00 00 00 0F 12 18 00 20 0A 2C 12 F7   ; analog1.pan = -20
```

- Address `18 00 20 0A`, data `2C` (-20 + 64 = 44 = `2C`)
- Sum: `18 + 00 + 20 + 0A + 2C` = 24 + 0 + 32 + 10 + 44 = 110
- 110 mod 128 = 110; 128 - 110 = 18 = **`12`**

The tests include the worked checksum example from page 20 of Roland's document.

### Addresses are base-128 numbers

Each address byte holds only 7 bits, so the address `00 00 00 7F` plus 1 is
`00 00 01 00`, not `00 00 00 80`. The tool treats an address as a base-128
number (`addr_to_int`, `int_to_addr`, `add_addr`) so that base + offset carries
correctly. This matters for tone parameters, whose offsets run past `7F`.

### Nibbled values

Parameters with a larger range than 0-127 are split into 4-bit pieces
("nibbles"), most significant first, one per byte. Program tempo is 5.00-300.00
BPM, stored as BPM × 100 in four nibbles:

```powershell
jdxa set program.tempo 64 -n
```
```
F0 41 10 00 00 00 0F 12 18 00 00 67 01 09 00 00 77 F7   ; program.tempo = 64
```

64 × 100 = 6400 = `1900` hex, sent as `01 09 00 00`. Effect parameters
(`reverb.param1` and so on) work the same way.

### Text

Names are plain ASCII, one character per byte, padded with spaces to 12
characters:

```
F0 41 10 00 00 00 0F 12 18 00 00 00 4E 65 6F 6E 20 52 61 69 6E 20 20 20 4E F7   ; program.name = Neon Rain
```

### Reading back (RQ1)

`jdxa get` sends an RQ1 and collects the DT1 replies; `jdxa read` does the same
for whole named sections and prints the result as a patch file:

```powershell
jdxa get "18 00 00 00" 0x6B         # raw bytes of the temporary program's common block
jdxa read program reverb             # named values, as YAML
jdxa read analog1_tone > my-tone.yaml
```

A tone section spans several address blocks, so `read` requests each one. For
`analog1_tone` it sends:

```
F0 41 10 00 00 00 0F 11 19 02 00 00 00 00 00 4E 17 F7   ; RQ1  (tone common, 4E bytes)
F0 41 10 00 00 00 0F 11 19 02 01 00 00 00 00 65 7F F7   ; RQ1  (tone partial, 65 bytes)
```

> Not yet confirmed on hardware: that the synth answers these requests with the
> sizes used here, and how it splits long replies. If `read` reports an
> incomplete reply, try `--timeout 3`.

### Pacing

The tool waits 20 ms between SysEx messages (`--gap`, in milliseconds) and
splits any single write longer than 256 data bytes into separate packets, as
Roland's document advises. If the synth drops parameters when you send a big
patch, raise the gap: `jdxa send my.yaml --gap 40`.

---

## 4. How the JD-XA's memory is laid out

Everything `jdxa` writes goes to the **temporary** areas: the program that is
loaded and playing now. Nothing is saved until you press **WRITE** on the synth,
so experimenting is safe; selecting another program throws the edits away.

| Area | Base address | Sections in `jdxa` |
| --- | --- | --- |
| Setup | `01 00 00 00` | `setup` |
| System | `02 00 00 00` | `system` |
| Temporary program | `18 00 00 00` | `program` |
| Program effects | `18 00 02 00` .. `18 00 06 00` | `reverb`, `delay`, `vocoder`, `tfx1`, `tfx2` |
| Program parts | `18 00 20 00` .. `18 00 27 00` | `analog1`..`analog4`, `digital1`..`digital4` |
| Analog tones | `19 x2 00 00` (x = 0, 2, 4, 6) | `analog1_tone`..`analog4_tone` |
| Digital tones | `1A x1 00 00` (x = 0, 2, 4, 6) | `digital1_tone`..`digital4_tone` |
| Digital partials | digital tone + `00 20 00`, `00 21 00`, `00 22 00` | `digital1_partial1`..`digital4_partial3` |
| Tone MFX | tone + `00 02 00` | `analog1_mfx`..`digital4_mfx` |

So analog part 3's tone starts at `19 42 00 00`, and digital part 2's second
partial starts at `1A 21 21 00`.

There is an important difference between **part** sections and **tone**
sections:

- A **part** (`analog1`, `digital1` ...) is how the program uses a sound: its
  MIDI channel, level, pan, octave, and *offsets* that nudge the tone's filter
  and envelopes up or down (-64..+63), like turning the part's knobs.
- A **tone** (`analog1_tone`, `digital1_tone`, `digital1_partial1` ...) is the
  sound itself: oscillators, filter, amp, envelopes and LFOs.

A digital tone has three **partials**, each a complete voice (oscillator,
filter, amp, envelopes, LFOs). The `digitalN_tone` section switches them on and
off (`partial1_switch` etc.) and holds settings shared by the whole tone
(level, mono, unison, portamento, analog feel).

An analog tone has two oscillators plus an AUX noise source feeding one filter
and amp, with LFO 1, LFO 2 and a mod LFO.

---

## 5. From a patch file to SysEx

A patch file is YAML (or JSON). Each top-level key is a section, and each value
is in the units the synth shows on screen. `jdxa/patch.py` turns it into DT1
messages:

1. `device_id` is removed and used for the message header (default 17).
2. `name` is moved into the `program` section as its first entry
   (`program.name`). If the file has no `program` section, one is added at the
   end, so the name is sent after the other sections.
3. Each remaining section, **in the order it appears in the file**, is looked
   up in `params.SECTIONS`, and each parameter in `section.by_name`. An unknown
   section or parameter stops with an error listing the valid names, so a typo
   never sends anything.
4. Each value is converted from display units to bytes (`Param.encode`, below).
5. The address is the section's base address plus the parameter's offset.
6. `raw:` entries are added last, as written.
7. Every write becomes one DT1 message (more if longer than 256 bytes).

One parameter becomes one message. Neon Rain has 181 of them, which at 20 ms
apart takes about 3.6 seconds to send.

### How a value is converted (`Param.encode`)

Each `Param` in the tables knows its offset, raw range and how to convert:

| Kind | Example | On screen → bytes |
| --- | --- | --- |
| Plain 0-127 | `filter_cutoff: 42` | `2A` |
| Bipolar (`display_offset=64`) | `pan: -20` | -20 + 64 = 44 → `2C` |
| Shifted range | `receive_channel: 3` | 3 - 1 = 2 → `02` |
| Choice list | `osc_wave: SUPER-SAW` | position in the list → `06` |
| ON/OFF | `switch: ON` | YAML reads `ON` as `true`; the tool maps it back to `ON` → `01` |
| Nibbled with scale | `tempo: 64` | 64 × 100 = 6400 → `01 09 00 00` |
| Text | `name: Glass Fog` | ASCII, padded to 12 |

A value outside the range is rejected before anything is sent, with the valid
range in the message, for example `pan: -100 is outside -64..63`.

### Raw addresses

For an address the tool has no name for, write it under `raw:`:

```yaml
raw:
  - address: "18 00 00 0C"     # Program Level
    data: [100]
    label: program level via raw address
  - address: "18 00 00 67"     # Program Tempo, as one 4-nibble value
    value: 6400
    nibbles: 4
```

`data` is a list of raw bytes (numbers, or hex strings such as `"7F"`). With
`value` and `nibbles`, the tool splits the value for you. Raw values are bytes,
not display units, so a pan of -20 is `44` here.

### Checking without a synth

```powershell
jdxa send patches/neon-rain/neon-rain.yaml -n          # print every message, send nothing
jdxa build patches/neon-rain/neon-rain.yaml -o nr.syx  # write a .syx file
```

The start of `build`'s output for Neon Rain:

```
F0 41 10 00 00 00 0F 12 18 00 00 00 4E 65 6F 6E 20 52 61 69 6E 20 20 20 4E F7   ; program.name = Neon Rain
F0 41 10 00 00 00 0F 12 18 00 00 0C 64 78 F7   ; program.level = 100
F0 41 10 00 00 00 0F 12 18 00 00 67 01 09 00 00 77 F7   ; program.tempo = 64
F0 41 10 00 00 00 0F 12 18 00 02 00 01 65 F7   ; reverb.switch = True
F0 41 10 00 00 00 0F 12 18 00 02 02 6E 76 F7   ; reverb.level = 110
...
Wrote 181 message(s) to nr.syx
```

(`True` in a label is how YAML read `ON`; the byte `01` is correct.) A `.syx`
file can also be sent with any SysEx librarian.

---

## 6. Building a new sound

### Step 1: find the parameter names

`jdxa params` lists every section, and `jdxa params <section>` lists every named
parameter in it with its address and its range or choices:

```powershell
jdxa params analog1_tone
jdxa params digital1_partial1
jdxa params analog1          # part settings
```

An excerpt of `jdxa params digital1_partial1`:

```
[digital1_partial1]  base 1A 01 20 00
  osc_wave                 1A 01 20 00  SAW/SQR/PW-SQR/TRI/SINE/NOISE/SUPER-SAW/PCM
  osc_pitch                1A 01 20 03  -24..24
  osc_detune               1A 01 20 04  -50..50
  filter_mode              1A 01 20 0A  BYPASS/LPF/HPF/BPF/PKG/LPF2/LPF3/LPF4
  filter_slope             1A 01 20 0B  -12/-24
  filter_cutoff            1A 01 20 0C  0..127
  filter_resonance         1A 01 20 0F  0..127
  filter_env_attack_time   1A 01 20 10  0..127
  ...
  amp_env_release_time     1A 01 20 1A  0..127
  amp_pan                  1A 01 20 1B  -64..63   (L64 - 63R)
  lfo_shape                1A 01 20 1C  TRI/SIN/SAW/SQR/S&H/RND
  ...
  super_saw_detune         1A 01 20 3A  0..127
```

The sections and what they hold:

| Section | What it holds |
| --- | --- |
| `program` | name, level, tempo, mic and poly stack settings |
| `reverb`, `delay`, `vocoder`, `tfx1`, `tfx2` | switch, level, type and numbered effect parameters (`param1`...) |
| `analog1`..`digital4` | part settings: channel, level, pan, tuning, octave, offsets, mute, reverb send |
| `analogN_tone` | OSC 1/2 (waveform, pitch, pulse width, pitch envelope), AUX noise, sync/ring/cross-mod, filter + envelope, amp + envelope, LFO 1/2, mod LFO, unison, legato, portamento, modulation matrix |
| `digitalN_tone` | tone level, partial on/off, mono, unison, portamento, legato, analog feel |
| `digitalN_partial1..3` | OSC (wave, pitch, detune, PWM, super-saw detune, PCM wave), filter + envelope, amp + envelope + pan, LFO, mod LFO |
| `analogN_mfx`, `digitalN_mfx` | each tone's multi-effect |
| `setup`, `system` | selected program, master level and key shift |

A few addresses in Roland's tables have no name and so none in the tool either
(see the README); reach them with `raw:`.

### Step 2: start from what the synth has now (optional)

Load a factory program you like on the synth, then capture it:

```powershell
jdxa read program analog1 analog1_tone > patches/my-sound.yaml
```

Edit the file and send it back. This needs the RQ1 reading to work on hardware,
which hasn't been tested yet; if it doesn't, start from a copy of
`patches/example-warm-pad.yaml` instead.

### Step 3: write the patch

A minimal new sound, an analog pluck on part 1, channel 1:

```yaml
# patches/my-pluck.yaml
name: Pluck One

analog1:
  receive_channel: 1
  level: 110
  mute: OFF

analog1_tone:
  name: Pluck
  osc1_waveform: SAW
  osc2_waveform: SQR
  osc2_pitch_coarse: 12        # an octave up
  osc2_level: 70
  filter_type: LPF2
  filter_cutoff: 30            # start dark...
  filter_resonance: 35
  filter_env_attack_time: 0
  filter_env_decay_time: 45    # ...and let the envelope snap it open and shut
  filter_env_sustain_level: 0
  filter_env_depth: 40
  amp_env_attack_time: 0
  amp_env_decay_time: 60
  amp_env_sustain_level: 0
  amp_env_release_time: 40

reverb: { switch: ON, level: 60 }
```

Check it, then send it and play:

```powershell
jdxa send patches/my-pluck.yaml -n      # catches typos and out-of-range values
jdxa send patches/my-pluck.yaml -v
jdxa note C3 G3 C4 -l 0.5
```

Only the parameters you list are changed. Everything else keeps whatever the
loaded program had, so the same file can sound different on top of different
programs. For a predictable result, set the important parameters explicitly
(as Neon Rain does) or start from a known program.

### Step 4: tweak one thing at a time

`jdxa set` changes a single parameter, which is the fastest way to explore:

```powershell
jdxa set analog1_tone.filter_cutoff 55
jdxa set analog1_tone.filter_env_decay_time 70
jdxa note C3 -l 0.5
```

Or move the part offset live with a CC while a note plays (CC 74 on channel 1).
When it sounds right, copy the values into the YAML file.

### Worked example: how Neon Rain is built

[`patches/neon-rain/neon-rain.yaml`](../patches/neon-rain/neon-rain.yaml) is a
program with four sounds. It's a useful model because it shows each layer of the
format.

**Program and effects.** It names the program, sets the tempo the demo uses,
and turns on a big reverb:

```yaml
name: Neon Rain
program: { level: 100, tempo: 64 }   # 8 bars of 4/4 at 64 BPM = 30 seconds
reverb:  { switch: ON, level: 110 }
delay:   { switch: ON, level: 45 }
```

**Parts: which sound listens where.** Each used part gets its own channel,
level, pan and reverb send; the unused parts are muted so stray notes don't
reach them:

```yaml
analog1:  { receive_channel: 1, level: 105, pan: -10, reverb_send: 100, mute: OFF }  # Brass Swell
analog2:  { receive_channel: 2, level: 112, pan: 0,   reverb_send: 25,  mute: OFF }  # Undertow bass
digital1: { receive_channel: 3, level: 92,  pan: 8,   reverb_send: 120, mute: OFF }  # Glass Fog pad
digital2: { receive_channel: 4, level: 88,  pan: 18,  reverb_send: 127, mute: OFF }  # Ion Bell
analog3:  { receive_channel: 5, level: 105, pan: -10, reverb_send: 100, mute: OFF }  # Brass Swell, 2nd note
analog4:  { receive_channel: 6, level: 105, pan: -10, reverb_send: 100, mute: OFF }  # Brass Swell, 3rd note
digital3: { mute: MUTE }
```

Each analog part plays one note at a time, so a three-note brass chord needs three
analog parts: analog 3 and 4 play the same tone as analog 1 (the file gives them
`analog3_tone: *brass_swell`, a YAML alias of the analog 1 tone), and the demo
sends each note of the chord to its own channel.
(The real file writes these as indented blocks; both YAML styles work.) The
bass keeps a low reverb send so the low end stays tight.

**An analog tone: "Brass Swell".** Two saws detuned against each other give the
thick, beating tone; a slow filter envelope gives the swell; a delayed LFO adds
vibrato on long chords:

```yaml
analog1_tone:
  osc1_waveform: SAW
  osc1_pitch_fine: -6
  osc2_waveform: SAW
  osc2_pitch_fine: 7            # detune: the two saws beat against each other
  aux_level: 6                  # a breath of pink noise
  aux_source: PINK
  filter_type: LPF2
  filter_cutoff: 42             # fairly dark at rest
  filter_env_attack_time: 78    # slow attack on the FILTER envelope = the swell
  filter_env_depth: 34          # how far the envelope opens the filter
  filter_env_velocity_sens: 25  # harder playing = brighter
  amp_env_attack_time: 45
  amp_env_release_time: 92
  lfo1_shape: SIN
  lfo1_rate: 38
  lfo1_fade_time: 85            # vibrato fades in on held notes
  lfo1_pitch_destination: OSC1+2
  lfo1_pitch_depth: 4
```

**An analog bass: "Undertow".** A saw plus a square an octave below, a low
cutoff with drive, and legato portamento for slides between notes:

```yaml
analog2_tone:
  legato_switch: ON
  portamento_switch: ON
  portamento_time: 22
  osc1_waveform: SAW
  osc2_waveform: SQR
  osc2_pitch_coarse: -12
  filter_type: LPF3
  filter_cutoff: 34
  filter_drive: 45
  lfo2_shape: TRI
  lfo2_rate: 8                  # very slow filter "breathing"
  lfo2_filter_depth: 6
```

**A digital tone with two partials: "Glass Fog".** The tone section switches
partials 1 and 2 on; partial 1 is a wide super-saw, partial 2 a softer saw an
octave down. Panning them apart and giving them different LFOs makes the pad
move:

```yaml
digital1_tone:
  partial1_switch: ON
  partial2_switch: ON
  partial3_switch: OFF
  analog_feel: 40               # gentle pitch drift

digital1_partial1:
  osc_wave: SUPER-SAW
  super_saw_detune: 70
  filter_mode: LPF
  filter_slope: -24
  filter_cutoff: 58
  amp_env_attack_time: 85       # slow pad fade-in
  amp_env_release_time: 105
  amp_pan: -20
  lfo_shape: TRI
  lfo_rate: 14
  lfo_filter_depth: 10          # slow drift in brightness

digital1_partial2:
  osc_wave: SAW
  osc_pitch: -12
  osc_detune: 9
  amp_level: 82
  amp_pan: 22
```

**A bell from two partials: "Ion Bell".** A sine fundamental plus a triangle
19 semitones up (an octave and a fifth). Both have zero attack and zero
sustain, so they ring and decay; the overtone decays faster than the body,
which is what makes it read as a bell:

```yaml
digital2_partial1:
  osc_wave: SINE
  filter_mode: BYPASS
  amp_env_attack_time: 0
  amp_env_decay_time: 88
  amp_env_sustain_level: 0

digital2_partial2:
  osc_wave: TRI
  osc_pitch: 19
  amp_level: 62
  amp_env_attack_time: 0
  amp_env_decay_time: 45        # the "ting" dies first
  amp_env_sustain_level: 0
```

### Sound design recipes

These are starting points. Envelope times and levels are 0-127 on the synth's
own scale, not seconds.

| Want | Try |
| --- | --- |
| Pad | Slow amp attack (60-100), long release (90+), detuned saws or `SUPER-SAW`, a slow LFO on filter or pan |
| Pluck | Amp and filter envelopes with attack 0, sustain 0, short decay; positive `filter_env_depth` |
| Brass | Saws, LPF, filter envelope attack slower than the amp's, velocity to filter (`filter_env_velocity_sens`) |
| Bass | Saw + square an octave down (`osc2_pitch_coarse: -12`), low cutoff, `filter_drive`, `legato_switch: ON` |
| Bell | Sine + an inharmonic or high partial (`osc_pitch` 19, 24 or detuned), attack 0, sustain 0, overtone decays faster |
| Width | Detune (`osc*_pitch_fine`, `osc_detune`) and pan partials apart (`amp_pan`) |
| Movement | LFO on filter (`lfo*_filter_depth`) at a low rate, `lfo*_fade_time` to bring vibrato in late |
| Brighter when played hard | Positive `filter_env_velocity_sens` and `amp_level_velocity_sens` |

### Saving a sound on the synth

Sending a patch edits the temporary program only. To keep it, press **WRITE**
on the JD-XA and choose a destination. The YAML file is your copy on the
computer; send it again any time.

---

## 7. Playing sounds: `note`, `send` and `play`

### `jdxa send`: load a sound

```powershell
jdxa send patches/neon-rain/neon-rain.yaml -v
```

Then play it from the synth's keyboard, from a DAW on the parts' channels, or
with `jdxa note`:

```powershell
jdxa note D3 A3 E4 F4 -c 3 -l 4    # the Glass Fog pad (digital 1, channel 3)
jdxa note D2 -c 2 -l 2             # the Undertow bass (analog 2, channel 2)
```

### `jdxa play`: play a sequence

A sequence file is a small score. `jdxa play` sends its patch first (if it
names one), waits half a second for the synth to settle, then plays the notes
in real time:

```powershell
jdxa play patches/neon-rain/demo.yaml -n          # print the timeline, send nothing
jdxa play patches/neon-rain/demo.yaml             # send the patch, then play
jdxa play patches/neon-rain/demo.yaml --no-patch  # play only, keep the current sound
jdxa play patches/neon-rain/demo.yaml -v          # print each note as it plays
```

Ctrl+C stops playback and sends a note off for every note still sounding, so
nothing hangs.

### The sequence format

```yaml
tempo: 64                 # BPM; one beat = one quarter note (default 120)
patch: neon-rain.yaml     # optional, relative to this file; sent before playing
tracks:
  - name: Glass Fog pad   # for your reference only
    channel: 3            # MIDI channel 1-16: which part plays it
    velocity: 80          # default velocity for this track (default 100)
    notes:
      # [start beat, note or [chord], length in beats, optional velocity]
      - [0,  [D3, A3, E4, F4], 8]
      - [8,  [Bb2, F3, A3, D4], 8]
      - [28, [A2, "C#3", E3, A3], 4]
```

- Beats count from 0. In 4/4, bar *N* starts at beat 4 × (*N* - 1).
- Start and length can be fractions (`0.5` = an eighth note, `0.25` = a
  sixteenth).
- A chord is a list of notes; all of them start and stop together.
- The fourth value overrides the track's velocity (1-127) for that note.
- A track's `channel` must match the `receive_channel` of the part you want
  to hear, set in the patch.
- Tracks are independent and may overlap; the tool merges them into one
  timeline. When a note off and a note on fall at the same moment, the note off
  goes first, so a repeated note retriggers cleanly.

`sequence.to_events` turns each note into a `note_on` at
`start × 60 / tempo` seconds and a `note_off` at `(start + length) × 60 / tempo`.
At 64 BPM one beat is 0.9375 s, so the Ion Bell's `[4, A4, 2]` sounds from
3.75 s to 5.625 s. The dry run shows it:

```
patches/neon-rain/demo.yaml: 59 notes, 30.0 s, patch patches/neon-rain/neon-rain.yaml
  0.000s  ch3  note_on   50 vel 80
  0.000s  ch3  note_on   57 vel 80
  0.000s  ch3  note_on   64 vel 80
  0.000s  ch3  note_on   65 vel 80
  0.000s  ch2  note_on   38 vel 92
  3.750s  ch4  note_on   69 vel 84
  5.625s  ch4  note_off  69 vel 0
  ...
```

### Worked example: how the Neon Rain demo is arranged

[`patches/neon-rain/demo.yaml`](../patches/neon-rain/demo.yaml) is an original
8-bar phrase in D minor (Dm(add9), Bbmaj7, Gm9, Asus4 to A, two bars each),
built to show each part:

- **Pad (channel 3)** holds one chord per two bars from beat 0. Its slow amp
  attack means each chord fades in rather than starts.
- **Bass (channel 2)** holds whole notes for the first half, then pulses on every
  beat (`[16, G1, 0.9]`, `[17, G1, 0.9]` ...). Lengths of 0.9 leave a small gap
  so each note retriggers the envelope.
- **Brass (channels 1, 5 and 6, one per chord note)** enters at bar 3 (beat 8) and gets louder each chord
  (velocity 96, 104, 110, 118). Because the brass tone has
  `filter_env_velocity_sens: 25`, the louder chords are also brighter.
- **Bell (channel 4)** plays a short melody on top, with off-beat notes like
  `[21.5, G5, 0.5, 76]`.

To write your own, copy `demo.yaml`, point `patch:` at your patch, and set each
track's channel to a part's `receive_channel`.

### Timing

`jdxa play` uses the computer's clock and sleeps between events. That is fine
for auditioning sounds and sketches, but it is not sample-accurate, and other
load on the computer can add a few milliseconds of jitter. For tight timing,
record or arrange the parts in a DAW.

> Not yet confirmed on hardware: how long the synth needs after a large patch
> before it plays cleanly. If the first notes of `play` sound like the old
> program, send the patch with `send` first and then use `play --no-patch`.

---

## 8. Troubleshooting

| Symptom | Try |
| --- | --- |
| `No MIDI output port matching 'JD-XA'` | `jdxa ports`; check the driver, the USB cable and power; close other apps; pass `--port` |
| `jdxa identity` gets no reply | Wrong port or the synth's port is held by another app. Run `jdxa listen` and press a key to confirm the input works |
| Identity shows a Device ID other than 17 | Add `--device-id <n>` or `device_id: <n>` in the patch file |
| Notes play but SysEx changes nothing | Check the Device ID; check that the synth's settings accept SysEx (see the JD-XA manual); try `-v` to see the bytes |
| Some parameters of a big patch are missing | Raise `--gap` (e.g. 40) |
| A part doesn't sound | Its `receive_channel` doesn't match the channel you play on, or `mute: MUTE`, or its level is 0 |
| A value is rejected | The error gives the valid range; `jdxa params <section>` lists all of them |
| `read` reports an incomplete reply | Raise `--timeout`; check with `jdxa get` on a smaller size |
| Hanging notes after a crash | Run `jdxa play ... --no-patch` and press Ctrl+C, or use the synth's panic/all-notes-off |

To see exactly what the synth sends when you change something on its panel,
run `jdxa listen` and turn the knob. If it sends SysEx, the address in that
message tells you which parameter it is.

---

## 9. Quick reference

```powershell
# discover
jdxa ports
jdxa identity
jdxa params                    # all sections
jdxa params analog1_tone       # one section

# play and control
jdxa note C4 E4 G4 -c 1 -l 1.5 --velocity 100
jdxa cc 74 90 -c 1
jdxa pc 12 --bank-msb 85 --bank-lsb 0

# set and read single parameters
jdxa set analog1.pan -20
jdxa set analog1_tone.filter_cutoff 42
jdxa set "18 00 00 0C" 100     # raw address, raw byte value
jdxa get "18 00 00 00" 0x6B
jdxa read program analog1_tone > current.yaml

# patches and sequences
jdxa send my-patch.yaml -v
jdxa build my-patch.yaml -o my-patch.syx
jdxa play my-song.yaml
```

Options on every command: `--port <part of name>`, `--device-id 17-32`,
`-n/--dry-run`, `-v/--verbose`, `--gap <ms>` (default 20),
`--timeout <s>` (default 1).
