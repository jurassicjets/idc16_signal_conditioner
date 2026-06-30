"""
IDC-16 Signal Conditioner — one-shot schematic generator.

Emits two KiCad 9 `.kicad_sch` files:

  - `channel.kicad_sch`            — hierarchical sub-sheet for ONE
                                     conditioning channel (9-position
                                     "Swiss army knife" topology)
  - `signal_conditioner.kicad_sch` — top-level sheet: 2× IDC-16 + 16
                                     channel sheet instances + GND

After running, open `signal_conditioner.kicad_sch` in KiCad's eeschema,
run Tools → Annotate, then File → Save All. From there the schematic
is yours — hand-edit values, swap symbols, run Tools → Update PCB from
Schematic to drive a hand-laid-out PCB. See CLAUDE.md for the cell
topology rationale.

Reuses the s-expression / lib-symbol helpers from the sibling
`db25_to_idc16_routing_board/generate_schematic.py` (via sys.path
import) so we don't duplicate ~500 lines of formatting machinery.

Usage:
    kipython generate_schematic.py
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
SIBLING = HERE.parent / "db25_to_idc16_routing_board"
if not (SIBLING / "generate_schematic.py").exists():
    sys.exit(f"sibling not found: {SIBLING}/generate_schematic.py\n"
             f"clone db25_to_idc16_routing_board next to this project.")
sys.path.insert(0, str(SIBLING))
import generate_schematic as gs  # noqa: E402


# ---------------------------------------------------------------------------
# Per-channel topology
# ---------------------------------------------------------------------------
# Coordinates in eeschema mm (KiCad default 2.54mm = 0.1" grid).
# Layout:
#
#                            GND power flag (top, off-sheet)
#                                  │
#   [IN]──[R1]──N1──[R2]──N2──[R3]──N3──[R4]──[Dser]──N4──┬──[OUT]
#                  │       │       │                       │
#                 Rsh     Csh     TVS                     LED
#                  │       │       │                       │
#                 GND     GND     GND                    Rled
#                                                          │
#                                                         GND

CH_Y_SIGNAL  = 50.80          # signal line Y
CH_Y_BRANCH  = 63.50          # branch-component Y (centred between sig + GND rail)
CH_Y_LED     = 67.31          # LED Y
CH_Y_RLED    = 77.47          # R_LED Y
CH_Y_GND_RAIL = 86.36         # GND power-flag Y (off the schematic top is messy; bottom rail OK)

# X coordinates picked so each series component is ~7.62 mm east of
# the preceding one (matches KiCad's preferred 2.54 mm grid; gives
# clean wire stretches). Branches (Rsh, Csh, TVS) tap the signal
# wire at points BETWEEN adjacent series resistors. The DSER + LED
# tail sit east of R4 with extra room so they don't collide.
CH_X_IN       = 25.40
CH_X_R1       = 38.10
CH_X_BR_RSH   = 48.26          # Rsh branch X (between R1 and R2)
CH_X_R2       = 58.42
CH_X_BR_CSH   = 68.58          # Csh branch (between R2 and R3)
CH_X_R3       = 78.74
CH_X_BR_TVS   = 88.90          # TVS branch (between R3 and R4)
CH_X_R4       = 99.06
CH_X_DSER     = 111.76
CH_X_N4       = 121.92         # OUT junction (also LED branch X)
CH_X_OUT      = 134.62
CH_X_LED      = CH_X_N4        # LED on the OUT node, branched down


@dataclass
class Comp:
    ref: str
    lib_id: str
    value: str
    footprint: str
    x: float
    y: float
    angle: int = 0


CHANNEL_COMPONENTS: list[Comp] = [
    # Series resistor chain (R1..R4) — horizontal, angle=90 rotates the
    # default-vertical KiCad R symbol so pins are on east/west sides.
    Comp("R1",   "Device:R",   "0R",      "Resistor_SMD:R_1206_3216Metric",
         CH_X_R1, CH_Y_SIGNAL, angle=90),
    Comp("R2",   "Device:R",   "0R",      "Resistor_SMD:R_1206_3216Metric",
         CH_X_R2, CH_Y_SIGNAL, angle=90),
    Comp("R3",   "Device:R",   "0R",      "Resistor_SMD:R_1206_3216Metric",
         CH_X_R3, CH_Y_SIGNAL, angle=90),
    Comp("R4",   "Device:R",   "0R",      "Resistor_SMD:R_1206_3216Metric",
         CH_X_R4, CH_Y_SIGNAL, angle=90),

    # Branch components — vertical (angle=0), pins above + below
    # symbol centre. Top pin connects to signal line; bottom pin to GND.
    Comp("Rsh",  "Device:R",   "DNP",     "Resistor_SMD:R_1206_3216Metric",
         CH_X_BR_RSH, CH_Y_BRANCH, angle=0),
    Comp("Csh",  "Device:C",   "DNP",     "Capacitor_SMD:C_0805_2012Metric",
         CH_X_BR_CSH, CH_Y_BRANCH, angle=0),
    Comp("TVS",  "Device:D_TVS","DNP",    "Diode_SMD:D_SMA",
         CH_X_BR_TVS, CH_Y_BRANCH, angle=0),

    # Series diode (D_series) — horizontal, anode west, cathode east.
    Comp("Dser", "Device:D",   "DNP",     "Diode_SMD:D_SOD-123",
         CH_X_DSER, CH_Y_SIGNAL, angle=90),

    # LED + R_LED tail — vertical, signal-line tap above LED, GND below R_LED.
    Comp("LED",  "Device:LED", "DNP",     "LED_SMD:LED_0805_2012Metric",
         CH_X_LED, CH_Y_LED, angle=0),
    Comp("Rled", "Device:R",   "10k",     "Resistor_SMD:R_0805_2012Metric",
         CH_X_LED, CH_Y_RLED, angle=0),
]

# Wires connecting the components. Each tuple is (x1, y1, x2, y2).
# KiCad Device:R has pins at (0, ±3.81) when angle=0 (vertical), or
# (±3.81, 0) when angle=90 (horizontal). C / LED / D / D_TVS use the
# same pin offsets.
PIN_OFFSET = 3.81  # mm from symbol centre to either pin

CHANNEL_WIRES: list[tuple[float, float, float, float]] = [
    # Signal-line stretches between adjacent series components. Each
    # series R/D pin at PIN_OFFSET (3.81 mm) east/west of its centre X.
    (CH_X_IN,                CH_Y_SIGNAL, CH_X_R1   - PIN_OFFSET, CH_Y_SIGNAL),
    (CH_X_R1 + PIN_OFFSET,   CH_Y_SIGNAL, CH_X_R2   - PIN_OFFSET, CH_Y_SIGNAL),
    (CH_X_R2 + PIN_OFFSET,   CH_Y_SIGNAL, CH_X_R3   - PIN_OFFSET, CH_Y_SIGNAL),
    (CH_X_R3 + PIN_OFFSET,   CH_Y_SIGNAL, CH_X_R4   - PIN_OFFSET, CH_Y_SIGNAL),
    (CH_X_R4 + PIN_OFFSET,   CH_Y_SIGNAL, CH_X_DSER - PIN_OFFSET, CH_Y_SIGNAL),
    (CH_X_DSER + PIN_OFFSET, CH_Y_SIGNAL, CH_X_OUT,                CH_Y_SIGNAL),

    # Branch verticals — signal-line down to branch-top pin, then
    # branch-bottom pin down to GND rail.
    (CH_X_BR_RSH, CH_Y_SIGNAL,            CH_X_BR_RSH, CH_Y_BRANCH - PIN_OFFSET),
    (CH_X_BR_RSH, CH_Y_BRANCH + PIN_OFFSET, CH_X_BR_RSH, CH_Y_GND_RAIL),
    (CH_X_BR_CSH, CH_Y_SIGNAL,            CH_X_BR_CSH, CH_Y_BRANCH - PIN_OFFSET),
    (CH_X_BR_CSH, CH_Y_BRANCH + PIN_OFFSET, CH_X_BR_CSH, CH_Y_GND_RAIL),
    (CH_X_BR_TVS, CH_Y_SIGNAL,            CH_X_BR_TVS, CH_Y_BRANCH - PIN_OFFSET),
    (CH_X_BR_TVS, CH_Y_BRANCH + PIN_OFFSET, CH_X_BR_TVS, CH_Y_GND_RAIL),

    # LED tail: signal-line down through LED then R_LED to GND rail.
    (CH_X_LED, CH_Y_SIGNAL,             CH_X_LED, CH_Y_LED   - PIN_OFFSET),
    (CH_X_LED, CH_Y_LED   + PIN_OFFSET, CH_X_LED, CH_Y_RLED  - PIN_OFFSET),
    (CH_X_LED, CH_Y_RLED  + PIN_OFFSET, CH_X_LED, CH_Y_GND_RAIL),
]


# ---------------------------------------------------------------------------
# Top-level
# ---------------------------------------------------------------------------

N_CHANNELS = 16

TOP_PAPER = "A3"

# Top-sheet layout:
#   - West IDC-16 at left, oriented vertically
#   - East IDC-16 at right, oriented vertically
#   - 16 channel sheets arranged in a 2-column × 8-row grid in between
#     (just for schematic readability; the PCB layout is independent)
#   - GND power flag near each sheet's GND port

TOP_IDC_W_X    = 38.10
TOP_IDC_E_X    = 254.0
TOP_IDC_Y_TOP  = 38.10        # IDC-16 pin 1 Y (vertical orientation)

# Channel sheet grid (2 col × 8 row).
TOP_SHEET_W       = 60.96
TOP_SHEET_H       = 25.40
TOP_SHEET_PITCH_Y = 27.94             # 8 rows × 27.94 ≈ 224 mm; fits A3 (297mm)
TOP_SHEET_COL_X   = (76.20, 165.10)   # left col, right col


def _channel_ref(base: str, ch: int) -> str:
    """Per-instance ref: e.g. base='R1', ch=3 -> 'R1_ch3'."""
    return f"{base}_ch{ch}"


def build_channel_sheet(out_path: Path, sheet_uuids: list[str],
                        root_uuid: str) -> None:
    """Emit channel.kicad_sch with the 9-position conditioning cell.

    `sheet_uuids` — one per channel instance; used to declare each
    component's per-instance ref in the (instances ...) block of every
    symbol so KiCad's annotator + ERC + PCB parity check resolve refs
    uniquely.
    """
    # Collect lib_symbol blocks (one per unique lib_id).
    seen_libs: set[str] = set()
    lib_blocks: list[str] = []
    for c in CHANNEL_COMPONENTS:
        if c.lib_id in seen_libs:
            continue
        seen_libs.add(c.lib_id)
        lib_name, sym_name = c.lib_id.split(":", 1)
        lib_blocks.append(gs.extract_lib_symbol(lib_name, sym_name))

    # Also need the power:GND symbol for the GND rail.
    seen_libs.add("power:GND")
    lib_blocks.append(gs.extract_lib_symbol("power", "GND"))

    items: list[str] = []

    # Component instances.
    for c in CHANNEL_COMPONENTS:
        # Per-instance refs: one entry per channel-sheet instance.
        instance_paths = [(sheet_uuids[ch], _channel_ref(c.ref, ch))
                          for ch in range(N_CHANNELS)]
        items.append(gs.emit_symbol_instance(
            lib_id=c.lib_id,
            ref=c.ref,             # template-displayed ref
            value=c.value,
            x=c.x, y=c.y,
            angle=c.angle,
            footprint=c.footprint,
            instance_paths=instance_paths,
            root_uuid=root_uuid,
        ))

    # Wires.
    for x1, y1, x2, y2 in CHANNEL_WIRES:
        items.append(gs.emit_wire(x1, y1, x2, y2))

    # Junctions where branches tap the signal line.
    for branch_x in (CH_X_BR_RSH, CH_X_BR_CSH, CH_X_BR_TVS, CH_X_LED):
        items.append(gs.emit_junction(branch_x, CH_Y_SIGNAL))

    # Hierarchical labels — these are the channel-sheet's I/O pins
    # as seen by the parent.
    items.append(gs.emit_hierarchical_label("IN",  CH_X_IN,  CH_Y_SIGNAL,
                                            angle=180, shape="input"))
    items.append(gs.emit_hierarchical_label("OUT", CH_X_OUT, CH_Y_SIGNAL,
                                            angle=0,   shape="output"))

    # GND power-flag instances on each branch-bottom + LED-bottom.
    # `power:GND` is a 2-pin power flag (one pin at (0,0)); the symbol
    # gets dropped onto the GND rail wire so KiCad auto-connects all
    # GND nets globally.
    for gnd_x in (CH_X_BR_RSH, CH_X_BR_CSH, CH_X_BR_TVS, CH_X_LED):
        items.append(gs.emit_symbol_instance(
            lib_id="power:GND",
            ref="#PWR",
            value="GND",
            x=gnd_x, y=CH_Y_GND_RAIL,
            angle=0,
            footprint="",
            instance_paths=[(sheet_uuids[ch], "#PWR")
                            for ch in range(N_CHANNELS)],
            root_uuid=root_uuid,
        ))

    # File-level sheet_instances — one (path, page) per parent
    # instance. KiCad requires this to resolve hierarchical pin refs.
    sheet_instances = [(f"/{root_uuid}/{su}", ch + 1)
                       for ch, su in enumerate(sheet_uuids)]

    gs.write_schematic(
        path=out_path,
        title=f"Signal Conditioner — Channel (1 of {N_CHANNELS})",
        paper="A4",
        lib_symbol_blocks=lib_blocks,
        items=items,
        sheet_instances=sheet_instances,
    )


def build_top_sheet(out_path: Path, channel_sheet_uuids: list[str],
                    root_uuid: str) -> None:
    """Emit signal_conditioner.kicad_sch — top-level with 2× IDC-16 +
    16 channel sheet instances + per-pin net labels."""
    items: list[str] = []

    # West + East IDC-16 symbols. KiCad doesn't have a dedicated IDC
    # symbol library — use the generic 2×8 odd/even-numbered header
    # symbol with the IDC-Header footprint assigned.
    idc_lib_id = "Connector_Generic:Conn_02x08_Odd_Even"
    seen_libs = {idc_lib_id, "power:GND"}
    lib_blocks = [gs.extract_lib_symbol(*idc_lib_id.split(":", 1)),
                  gs.extract_lib_symbol("power", "GND")]

    items.append(gs.emit_symbol_instance(
        lib_id=idc_lib_id,
        ref="J_W1", value="IDC-16",
        x=TOP_IDC_W_X, y=TOP_IDC_Y_TOP + (16 - 1) * 2.54 / 2,
        angle=0,
        footprint="Connector_IDC:IDC-Header_2x08_P2.54mm_Vertical",
        root_uuid=root_uuid,
    ))
    items.append(gs.emit_symbol_instance(
        lib_id=idc_lib_id,
        ref="J_E1", value="IDC-16",
        x=TOP_IDC_E_X, y=TOP_IDC_Y_TOP + (16 - 1) * 2.54 / 2,
        angle=0,
        footprint="Connector_IDC:IDC-Header_2x08_P2.54mm_Vertical",
        root_uuid=root_uuid,
    ))

    # 16 channel sheet instances arranged in a 2 col × 8 row grid.
    for ch in range(N_CHANNELS):
        col = ch // 8
        row = ch % 8
        sx = TOP_SHEET_COL_X[col]
        sy = TOP_IDC_Y_TOP + row * TOP_SHEET_PITCH_Y
        items.append(gs.emit_sheet(
            name=f"channel_{ch}",
            file_rel="channel.kicad_sch",
            x=sx, y=sy,
            w=TOP_SHEET_W, h=TOP_SHEET_H,
            pins=[
                ("IN",  "input",  sx,                 sy + 7.62,  180),
                ("OUT", "output", sx + TOP_SHEET_W,   sy + 7.62,  0),
            ],
            sheet_uuid=channel_sheet_uuids[ch],
            page_num=ch + 2,   # page 1 = top sheet itself
            root_uuid=root_uuid,
        ))

        # Net labels connecting sheet IN/OUT pins to local nets
        # W_pin_N and E_pin_N. The IDC-pin → net-label wiring is
        # left for you to hand-route in eeschema (it's 16 short wires
        # per IDC, easier to draw with the mouse than to compute
        # routing coordinates here).
        items.append(gs.emit_label(f"W_pin_{ch}",
                                   sx - 5.08, sy + 7.62, angle=180))
        items.append(gs.emit_label(f"E_pin_{ch}",
                                   sx + TOP_SHEET_W + 5.08, sy + 7.62,
                                   angle=0))

    gs.write_schematic(
        path=out_path,
        title="IDC-16 Signal Conditioner — Top",
        paper=TOP_PAPER,
        lib_symbol_blocks=lib_blocks,
        items=items,
        file_uuid=root_uuid,
        sheet_instances=[("/", 1)],
    )


def _patch_kicad_pro(pro_path: Path, root_uuid: str) -> None:
    """Update the project file's `sheets` entry to reference the
    freshly-generated root sheet UUID. The .kicad_pro is otherwise
    user-editable (DRC rules, ERC severities, net classes), so we
    only touch the one field that has to stay in sync with the
    schematic root."""
    import json
    if pro_path.exists():
        pro = json.loads(pro_path.read_text())
    else:
        # Bootstrap a minimal project file. KiCad fills in defaults
        # for missing fields on first open.
        pro = {
            "meta": {"filename": pro_path.name, "version": 3},
            "sheets": [],
        }
    pro["sheets"] = [[root_uuid, "signal_conditioner"]]
    pro_path.write_text(json.dumps(pro, indent=2) + "\n")


def main() -> int:
    root_uuid = gs.u()
    channel_sheet_uuids = [gs.u() for _ in range(N_CHANNELS)]

    out_dir = HERE
    print(f"output: {out_dir}")
    print(f"root uuid: {root_uuid}")
    print()

    print("building channel.kicad_sch...")
    build_channel_sheet(out_dir / "channel.kicad_sch",
                        channel_sheet_uuids, root_uuid)
    print(f"  → {out_dir / 'channel.kicad_sch'}")

    print("building signal_conditioner.kicad_sch (top)...")
    build_top_sheet(out_dir / "signal_conditioner.kicad_sch",
                    channel_sheet_uuids, root_uuid)
    print(f"  → {out_dir / 'signal_conditioner.kicad_sch'}")

    print("patching signal_conditioner.kicad_pro (sheets entry)...")
    _patch_kicad_pro(out_dir / "signal_conditioner.kicad_pro", root_uuid)
    print(f"  → {out_dir / 'signal_conditioner.kicad_pro'}")

    print()
    print("done. Next steps:")
    print(f"  1. Open {out_dir / 'signal_conditioner.kicad_sch'} in KiCad")
    print(f"  2. Tools → Annotate (assigns unique R1_ch0..R4_ch15 etc.)")
    print(f"  3. Run ERC, then File → Save All")
    print(f"  4. Hand-draw the IDC-pin → W_pin_N / E_pin_N wiring")
    print(f"  5. Open the .kicad_pcb (or create a fresh one), then")
    print(f"     Tools → Update PCB from Schematic")
    return 0


if __name__ == "__main__":
    sys.exit(main())
