# IDC-16 Signal Conditioner

A 16-channel signal-conditioning interposer PCB that sits between two
IDC-16 (or 2 × IDC-8) connectors. Each channel is independently
configurable at assembly time for any of:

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
matrix output and a low-voltage detector (e.g.
`PiPicoInputBoard`), scaling each channel's signal from its source
voltage class (12 V DC, 28 V DC, 26-115 V AC 400 Hz, etc.) to a class
the downstream board accepts. See
[`CLAUDE.md`](CLAUDE.md) for the design rationale.

## Status

🚧 **Early scaffolding.** Generator skeleton + CLAUDE.md design doc
in place. PCB layout + schematic generation are next.

## Prerequisites

- macOS with **KiCad 9** installed at `/Applications/KiCad/KiCad.app`
  (the official `.app` bundle).
- The sibling
  [`db25_to_idc16_routing_board`](../db25_to_idc16_routing_board) repo
  checked out next to this one — we reuse its `setup.sh` and footprint
  libraries.

## One-time setup

If you've already set up `db25_to_idc16_routing_board`, you're done —
the `kipython` + `kicad-cli` symlinks are shared.

Otherwise run the sibling project's setup script:

```bash
../db25_to_idc16_routing_board/setup.sh
```

## Files

- `CLAUDE.md` — design rationale, per-channel cell topology,
  configuration knobs
- `.gitignore` — standard KiCad / Python / build-output exclusions
- `generate.py`, `generate_pcb.py`, `generate_schematic.py` — TBD
- `BOM.md` — TBD
