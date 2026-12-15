#!/usr/bin/env python3
"""cdac9s: 512-unit MOM capacitor array with split capacitors for ASAP7, used once per input side.

Unit capacitors are the PDK device cmom_m4m7, drawn by the PDK generator.
  * 32 columns x 16 rows = 512 units, all with their p plate on the top-plate net TOP.
  * Every binary weight 2^k (k = 8 ... 1) is split into two halves of 2^(k-1) units:
    A[k] rests at VDD and can be switched down, Z[k] rests at VSS and can be switched up.
    The two input sides always switch in opposite directions, so the common mode of the
    two top plates stays where the input put it.
  * A[0] is the single unit of the last step, BD the 512th unit (stays at VSS).

Wiring uses M6 and M7 only, the DRC deck allows no M8/M9 over a MOM capacitor:
  * the outer M7 fingers of a unit are its p and n plates, so they are
    drawn through a whole column: one p rail and one n rail per column.
  * 30 columns carry one net each (A[8] ... Z[5]); their rails end in a channel below the
    array on M6 buses (V6).
  * column 14 is cut in the middle: its lower half is A[4] and ends on a bus below,
    its upper half is Z[4] and ends on a bus above the array.
  * column 0 holds the small groups A[3] ... A[0], Z[3] ... Z[1] and BD. Their n plates
    leave to the left on the last M6 finger of every unit.
  * nineteen M7 trunks on the left bring all nets to pins at the bottom edge.
The groups are interleaved across the array so that gradients average out.

Writes <out>/cdac9s.gds, cdac9s.lef and cdac9s.cdl, and the mirrored twin cdac9sm.*
usage: python3 gen_cdac.py <output directory>
"""
import os
import sys

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"), "asap7")
sys.path.insert(0, os.path.join(PDK, "libs.tech", "klayout", "python"))
import asap7_layout as gen   # PDK layout generator (Cell, draw_cmom, mom_fingers)

db = gen.db
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
NAME = "cdac9s"
BOT, TOP_M = 4, 7                 # capacitor uses M4 ... M7
UW = UL = 0.64                    # unit footprint in um
PITCH = 0.72                      # unit pitch, leaves 80 nm between units
N = 32                            # columns
NR = 16                           # rows
SPLIT_COL = 14                    # column shared by A[4] (rows 0 ... 7) and Z[4] (rows 8 ... 15)
L_M6, L_V6, L_M7 = 60, 65, 70     # GDS layers
L_BOUNDARY = 235                  # prBoundary
W = 0.032                         # M6 / M7 wire width and V6 size
EXT = 0.020                       # wire past a via
TRUNK_X0, TRUNK_PITCH = 0.128, 0.128
BUS_Y0, BUS_PITCH = 0.512, 0.128
AX0, AY0 = 2.688, 1.856           # origin of the array
W_MACRO, H_MACRO = 25.84, 13.5
PIN_LEN = 0.32
BUS_NETS = ["TOP", "A[8]", "Z[8]", "A[7]", "Z[7]", "A[6]", "Z[6]", "A[5]", "Z[5]", "A[4]"]   # M6 buses below the array
COL0_NETS = ["A[3]", "Z[3]", "A[2]", "Z[2]", "A[1]", "Z[1]", "A[0]", "BD"]                  # leave column 0 on M6
NETS = BUS_NETS + COL0_NETS + ["Z[4]"]                                                      # Z[4]: bus above the array
PINS = ["TOP"] + [f"A[{i}]" for i in range(8, -1, -1)] + [f"Z[{i}]" for i in range(8, 0, -1)] + ["BD"]   # port order


def r3(x):
    return round(x, 6)


def net_of(r, c):
    """Bottom-plate net of the unit in row r, column c."""
    if c == 0:                       # the column next to the trunks holds the small groups
        if r % 2 == 1: return "A[3]" if r % 4 == 1 else "Z[3]"
        if r % 4 == 0: return "A[2]" if r % 8 == 0 else "Z[2]"
        return {2: "A[1]", 10: "Z[1]", 6: "A[0]", 14: "BD"}[r]
    if c == SPLIT_COL:
        return "A[4]" if r < NR // 2 else "Z[4]"
    if c % 2 == 1: return "A[8]" if c % 4 == 1 else "Z[8]"          # 16 columns
    if c % 4 == 0 or c == 30: return "A[7]" if c % 8 == 4 else "Z[7]"   # 8 columns (30 replaces 0)
    if c % 8 == 2: return "A[6]" if c % 16 == 2 else "Z[6]"         # 4 columns
    return "A[5]" if c == 6 else "Z[5]"                            # columns 6 and 22


def main():
    par = gen.load_parameters()
    top = gen.Cell(NAME)

    # all unit capacitors drawn flat by the PDK generator. A flat cell keeps every
    # finger gap in one circuit, which is what the LVS deck compares with the CDL.
    for c in range(N):
        for r in range(NR):
            gen.draw_cmom(par, top.at(r3(AX0 + c * PITCH), r3(AY0 + r * PITCH)), BOT, TOP_M, UW, UL)
    f7, _ = gen.mom_fingers(par, 7, UW, UL)
    f6, _ = gen.mom_fingers(par, 6, UW, UL)
    xp, xn = f7[0], f7[-1]            # left edge of the p and the n finger on M7
    yn = f6[-1]                       # lower edge of the n finger on M6

    # unit capacitance from the PDK parameters (fF)
    c_unit = 0.0
    for n in range(BOT, TOP_M + 1):
        pos, along = gen.mom_fingers(par, n, UW, UL)
        c_unit += par["metals"][str(n)]["cc"] * along * (len(pos) - 1)

    trunk = {net: r3(TRUNK_X0 + j * TRUNK_PITCH) for j, net in enumerate(NETS)}   # left edge
    bus = {net: r3(BUS_Y0 + k * BUS_PITCH) for k, net in enumerate(BUS_NETS)}     # lower edge
    count = {net: 0 for net in NETS}
    for r in range(NR):
        for c in range(N):
            count[net_of(r, c)] += 1

    def via(x, y):
        top.box(L_V6, x, y, r3(x + W), r3(y + W))

    y_top = r3(AY0 + (NR - 1) * PITCH + UL)
    y_mid = r3(AY0 + (NR // 2 - 1) * PITCH + UL)     # top of the lower half of the split column
    rail_y0 = r3(BUS_Y0 - 2 * EXT)
    bus["Z[4]"] = r3(y_top + 0.08)                   # the one bus above the array
    bus_end = {net: 0.0 for net in bus}

    def rail(x, net, y0, y1):
        top.box(L_M7, x, y0, r3(x + W), y1)
        via(x, bus[net])
        bus_end[net] = max(bus_end[net], x)

    for c in range(N):
        x0 = AX0 + c * PITCH
        rail(r3(x0 + xp), "TOP", rail_y0, y_top)
        if c == SPLIT_COL:
            rail(r3(x0 + xn), "A[4]", rail_y0, y_mid)
            rail(r3(x0 + xn), "Z[4]", r3(AY0 + (NR // 2) * PITCH), r3(bus["Z[4]"] + W + EXT))
        elif c > 0:
            rail(r3(x0 + xn), net_of(0, c), rail_y0, y_top)

    for net in bus:                    # M6 buses below (and one above) the array
        top.box(L_M6, r3(trunk[net] - EXT), bus[net], r3(bus_end[net] + W + EXT), r3(bus[net] + W))
        via(trunk[net], bus[net])

    for r in range(NR):                # column 0: n plates leave on M6 to the left
        net = net_of(r, 0)
        y = r3(AY0 + r * PITCH + yn)
        top.box(L_M6, r3(trunk[net] - EXT), y, r3(AX0 + 0.01), r3(y + W))
        via(trunk[net], y)

    for net in NETS:                   # M7 trunks with the pins at the bottom edge
        t_end = bus[net] + W + EXT if net in bus else y_top
        top.box(L_M7, trunk[net], 0, r3(trunk[net] + W), r3(t_end))
        top.label(L_M7, net, r3(trunk[net] + W / 2), 0.1)
    top.box(L_BOUNDARY, 0, 0, W_MACRO, H_MACRO)
    top.write(os.path.join(OUT, NAME + ".gds"))

    # LEF abstract: pins on M7, everything else is blocked
    lef = ["VERSION 5.8 ;", 'BUSBITCHARS "[]" ;', 'DIVIDERCHAR "/" ;', "", f"MACRO {NAME}", "  CLASS BLOCK ;",
           "  ORIGIN 0 0 ;", f"  FOREIGN {NAME} 0 0 ;", f"  SIZE {W_MACRO:.3f} BY {H_MACRO:.3f} ;", "  SYMMETRY X Y ;"]
    for net in PINS:
        d = "INOUT" if net == "TOP" else "INPUT"
        lef += [f"  PIN {net}", f"    DIRECTION {d} ;", "    USE SIGNAL ;", "    PORT", "      LAYER M7 ;",
                f"        RECT {trunk[net]:.3f} 0.000 {trunk[net] + W:.3f} {PIN_LEN:.3f} ;", "    END", f"  END {net}"]
    lef.append("  OBS")
    for m in (1, 2, 3, 4, 8, 9):
        lef += [f"    LAYER M{m} ;", f"      RECT 0.000 0.000 {W_MACRO:.3f} {H_MACRO:.3f} ;"]
    for m in (5, 6, 7):                # the strip below the buses stays open for the router
        lef += [f"    LAYER M{m} ;", f"      RECT 0.000 {PIN_LEN + 0.064:.3f} {W_MACRO:.3f} {H_MACRO:.3f} ;"]
    lef += ["  END", f"END {NAME}", "", "END LIBRARY", ""]
    open(os.path.join(OUT, NAME + ".lef"), "w").write("\n".join(lef))

    # CDL / SPICE netlist with the PDK MOM capacitor model
    cdl = [f"* {NAME}: {N * NR} x cmom_m{BOT}m{TOP_M} w={UW}u l={UL}u, {c_unit:.4f} fF each",
           f".SUBCKT {NAME} " + " ".join(PINS)]
    for net in PINS[1:]:
        tag = net.replace("[", "").replace("]", "")
        cdl.append(f"XC{tag} TOP {net} cmom_m{BOT}m{TOP_M} w={UW}u l={UL}u m={count[net]}")
    cdl += [".ENDS", ""]
    open(os.path.join(OUT, NAME + ".cdl"), "w").write("\n".join(cdl))

    # Mirrored twin cdac9sm with the trunks and pins on the right, for the array left of the
    # comparator. A separate cell keeps both instances in orientation N.
    # (Macro origins snap to a 5 nm grid in the flow: choose x so that the M7 pins stay on their 64 nm tracks.)
    ly = db.Layout()
    ly.read(os.path.join(OUT, NAME + ".gds"))
    cell = ly.top_cell()
    cell.transform(db.Trans(db.Trans.M90, db.Point(round(W_MACRO / ly.dbu), 0)))
    cell.name = NAME + "m"
    ly.write(os.path.join(OUT, NAME + "m.gds"))
    text = open(os.path.join(OUT, NAME + ".lef")).read().replace(NAME, NAME + "m")
    for net in PINS:
        text = text.replace(f"RECT {trunk[net]:.3f} 0.000 {trunk[net] + W:.3f} {PIN_LEN:.3f}",
                            f"RECT {W_MACRO - trunk[net] - W:.3f} 0.000 {W_MACRO - trunk[net]:.3f} {PIN_LEN:.3f}")
    open(os.path.join(OUT, NAME + "m.lef"), "w").write(text)
    open(os.path.join(OUT, NAME + "m.cdl"), "w").write("\n".join(cdl).replace(NAME, NAME + "m"))

    print(f"unit capacitor      : {c_unit:.4f} fF  (cmom_m{BOT}m{TOP_M} {UW} x {UL} um)")
    print(f"array capacitance   : {c_unit * N * NR:.1f} fF per side")
    print("units per net       : " + ", ".join(f"{n}={count[n]}" for n in PINS[1:]))
    print(f"macro size          : {W_MACRO} x {H_MACRO} um")
    print(f"wrote {NAME}.gds, {NAME}.lef, {NAME}.cdl in {OUT}")


if __name__ == "__main__":
    main()
