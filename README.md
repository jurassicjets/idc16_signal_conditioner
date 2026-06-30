# IDC-16 Signal Conditioner

A 16-channel signal-conditioning interposer PCB that sits between two
IDC-16 connectors. Each channel is independently configurable at
assembly time for any of:

- Series current limiting (4-position 1206 resistor chain for voltage
  rating + power dissipation)
- Series diode (half-wave rectification for AC sources feeding DC opto
  inputs, or for steering)
- Shunt resistor to GND (pull-down, divider, or input bias)
- Shunt capacitor to GND (RC low-pass filter, transient bypass)
- Bidirectional TVS clamp to GND (transient over-voltage protection)
- Activity LED with current-limit resistor

**Primary use case**: adapter between the
[`db25_to_idc16_routing_board`](https://github.com/jurassicjets/db25_to_idc16_routing_board)
matrix output and a low-voltage detector (e.g. `PiPicoInputBoard`),
scaling each channel's signal from its source voltage class (12 V DC,
28 V DC, 26-115 V AC 400 Hz, etc.) to a class the downstream board
accepts.

See [`CLAUDE.md`](CLAUDE.md) for design rationale and per-channel
topology.

## Status

✅ **Schematic-driven layout workflow** — Python emits two starter
`.kicad_sch` files. PCB layout is done by hand in pcbnew.

🚧 **PCB layout** — not yet started. The schematic netlist drives the
PCB via KiCad's *Update PCB from Schematic*.

## Prerequisites

- macOS with **KiCad 9** installed at `/Applications/KiCad/KiCad.app`.
- Sibling
  [`db25_to_idc16_routing_board`](../db25_to_idc16_routing_board) repo
  checked out next to this one — we import s-expression helpers from
  its `generate_schematic.py`.
- `kipython` + `kicad-cli` symlinks (run the sibling's `setup.sh` once
  if you haven't).

## Workflow

### 1. Regenerate the schematic skeleton (one time, or after editing the generator)

```bash
kipython generate_schematic.py
```

Emits two files at the repo root:

- `channel.kicad_sch` — hierarchical sub-sheet with the 9-position
  conditioning cell (R1-R4 series, Rsh/Csh/TVS branches, Dser, LED+Rled)
- `signal_conditioner.kicad_sch` — top-level: 2 × IDC-16 + 16
  hierarchical sheet instances + per-channel W_pin_N / E_pin_N net
  labels for the IDC-side wiring

**You hand-edit the schematic from here.** Re-running the generator
overwrites the files, so commit your edits before regenerating.

### 2. Open in KiCad eeschema

```bash
open signal_conditioner.kicad_sch
```

Or use *File → Open* from any running KiCad instance.

### 3. Tasks inside eeschema

1. **Tools → Annotate Schematic** — assigns unique refs across all 16
   channel instances (`R1_ch0`, `R1_ch1`, …, `R1_ch15`, etc.).
2. **Tools → Electrical Rules Checker** — should be clean once IDC
   wiring is drawn (step 4).
3. Adjust component layout, fix any label overlaps from the generator
   output, and replace the `DNP` / `0R` placeholder values with the
   actual parts per channel.
4. **Hand-draw the IDC-pin → W_pin_N / E_pin_N wiring** on the top
   sheet. The generator puts net labels next to each channel-sheet's
   IN/OUT pins but doesn't compute wire routing between the IDC pins
   and those labels — easier to draw with the mouse.

### 4. Create the PCB

1. **File → New Schematic and Board** (or open an existing
   `.kicad_pcb` next to the `.kicad_sch`).
2. **Tools → Update PCB from Schematic** (F8) — KiCad imports all
   footprints and the netlist.
3. Hand-place and route. Use the per-channel cell layout sketch from
   CLAUDE.md as a guide for component positioning if useful, or do
   whatever fits your aesthetic.

## Files

- `generate_schematic.py` — one-shot generator (Python; uses sibling
  repo's helpers)
- `channel.kicad_sch` — hierarchical sub-sheet, hand-editable after
  first generation
- `signal_conditioner.kicad_sch` — top-level sheet, hand-editable
- `CLAUDE.md` — design rationale + per-channel cell topology +
  config knobs
- `.gitignore` — standard exclusions
