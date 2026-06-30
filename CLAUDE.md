# IDC-16 Signal Conditioner — Claude Code handoff

## Project goal

Generate a KiCad 9+ PCB for a 16-channel signal-conditioning interposer
that sits between two IDC-16 (or 2× IDC-8) connectors. Each channel can
be independently configured at assembly time to do any combination of:

- Series current limiting (multi-position resistor chain for voltage
  rating + power dissipation)
- Series diode (half-wave rectification for AC sources feeding DC opto
  inputs; or for steering)
- Shunt resistor to GND (pull-down, divider, or input bias)
- Shunt capacitor to GND (RC low-pass filter, transient bypass)
- TVS clamp to GND (over-voltage protection)
- Activity LED with current-limit resistor

Population per channel is fully independent — one channel can be a
pass-through 0Ω, the next can be a 118V AC current-limiter with TVS
clamp, the next can be an RC low-pass for a noisy signal.

## Primary use case

Adapter between the `db25_to_idc16_routing_board` matrix output and the
`PiPicoInputBoard`'s input opto. The matrix can patch any signal voltage
class (12 V DC, 28 V DC, 26-115 V AC 400 Hz, 28 V AC, dry contacts) to
any output column, but the PiPico input opto expects ~24 V DC peak into
its series resistor. The signal conditioner sits inline and scales /
filters / clamps each channel to suit.

## Architecture (planned)

### Connector configuration
- Both ends independently selectable:
  - **1× IDC-16 box header** (default — direct mate with matrix output cable)
  - **2× IDC-8 box headers** (matches the matrix's "dual east-conn" mode
    so you can populate either alternative on the source board)
- Same `JJ_Connector_Molex` library entries the routing board uses.
- Convention: WEST = input side (from matrix), EAST = output side (to
  detector / load).

### Per-channel conditioning cell
Each of the 16 channels carries 9 component positions in a fixed layout
between the west input pad and the east output pad:

```
WEST_IN ─┬─ R1 ─┬─ R2 ─┬─ R3 ─┬─ R4 ─┬─ D_series ─┬─ EAST_OUT
         │      │      │      │      │            │
         │     R_shunt C_shunt TVS  (none)       LED + R_LED
         │      │      │      │                   │
         GND   GND    GND    GND                 GND
```

- **R1..R4** — 1206 series resistor positions, populate as needed for
  voltage rating + power dissipation. Default population: R1 = 0Ω
  (pass-through), R2..R4 unpopulated (shorts wired through silk-marked
  bridge jumpers, or just left as the trace).
- **R_shunt** — shunt to GND between R1 and R2 (pull-down, divider, or
  input bias point).
- **C_shunt** — shunt to GND between R2 and R3 (RC LPF cap or transient
  bypass).
- **TVS** — bidirectional TVS diode to GND between R3 and R4 (clamp).
- **D_series** — series diode after R4 (half-wave for AC inputs, or
  steering). SOD-123 footprint, populate with appropriate part.
- **LED + R_LED** — activity indicator from the east output node to
  GND. R_LED sets brightness. LED package: 0805 (TBD).

The cell topology is intentionally over-spec'd — most channels will
populate only 1–3 of these positions. The board carries the optionality
so a single PCB can serve many signal classes.

### Layout (planned)
- 16 channels arranged in 2 rows of 8, stacked vertically
- Per-channel footprint cell: ~10 mm wide × 40 mm tall
- Total board: ~120 mm × 100 mm (approximate; nail down after first
  layout pass)
- Through-hole mounting holes at the 4 corners + 2 mid-span (M3 × 6,
  matching the routing board's standoff convention)
- Front silkscreen: per-channel labels (channel index, populate-class
  legend) + populate guide

### Stackup
- 2-layer FR-4, 1.6 mm, 1 oz Cu (signal conditioner is low-density —
  4-layer would be overkill)
- F.Cu: signal paths, component pads
- B.Cu: GND pour + a few crossing traces

## Implementation plan

### Phase 1: Use the pcbnew Python API
Same pattern as `db25_to_idc16_routing_board`:

```python
import pcbnew
board = pcbnew.NewBoard("signal_conditioner.kicad_pcb")
fp_idc16 = pcbnew.FootprintLoad(...)
# etc.
```

Reuse local footprints from the parent project (`../db25_to_idc16_routing_board/footprints/local.pretty/`)
and the shared `pcb_jurassicjets_common/Connector_Molex.pretty/`.

### Phase 2: Build incrementally
1. Empty board + edge cuts + title block — verify dimensions
2. Place 2× input + 2× output IDC connectors (config-driven)
3. Place all 16 per-channel cells (9 component positions each)
4. Route signals: west_in → R chain → east_out per channel
5. Place GND pour on B.Cu
6. Add mounting holes (4 corners + 2 mid-span)
7. Add silkscreen labels per channel
8. DRC programmatically

### Phase 3: Fab outputs
Same `kicad-cli pcb export gerbers / drill / pos / pdf` pipeline as the
routing board. `generate.py --fab` emits a `fab/` directory + `fab.zip`
ready to upload to PCBWay.

## Configuration knobs (Config dataclass — planned)

```python
@dataclass
class Config:
    west_conn: str = "idc16"          # "idc16" or "idc8-pair"
    east_conn: str = "idc16"          # "idc16" or "idc8-pair"
    include_tvs: bool = True          # populate TVS positions in layout
    include_lpf: bool = True          # populate C_shunt positions
    include_led: bool = True          # populate LED indicator positions
    n_channels: int = 16              # always 16 for now (matches IDC-16)
    board_margin_mm: float = 5.0
    channel_pitch_mm: float = 10.0    # column-to-column spacing
    cell_height_mm: float = 40.0      # per-channel vertical extent
    mounting_hole_dia_mm: float = 3.2 # M3 clearance
    title: str = "IDC-16 Signal Conditioner"
```

## Files (planned)

- `generate.py` — top-level entry point (mirrors routing board)
- `generate_pcb.py` — main PCB generator
- `generate_schematic.py` — hierarchical schematic generator
- `BOM.md` — BOM with per-component-position rationale + recommended
  parts for each conditioning use case
- `README.md` — user-facing usage
- `output_<config>/` — generated artifacts (per build config)

## Open questions

1. **Exact channel pitch.** 10 mm is a placeholder. Driven by component
   widths + spacing rules. Nail down after first cell layout pass.
2. **TVS part choice.** Voltage rating varies by use case. Default
   suggestion: SMAJ24CA (bidirectional, 24 V working) for 28 V DC class;
   SMAJ170CA for 118 V AC class. BOM lists alternates.
3. **LED color and current.** Green or yellow at 1-2 mA is enough to be
   visible on a bench. R_LED sized accordingly (e.g. 10 kΩ for 28 V DC).
4. **Activity LED placement** — does it need a buffer/level-shifter to
   avoid loading the conditioned signal? Probably not at our typical
   currents but worth checking on the 4-20 mA loop case.
5. **Mating cable convention** — should the IDC connector pinout match
   the routing board's "ribbon-out-to-cable-end" convention exactly, or
   should we add a 1:1 ribbon-flip slot to handle either polarity? TBD.
