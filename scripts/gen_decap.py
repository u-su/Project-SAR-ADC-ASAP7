#!/usr/bin/env python3
"""decap_mom: 32 x 32 MOM unit capacitors (cmom_m4m7) in parallel, for supply decoupling.

Built like the capacitor arrays (scripts/gen_cdac.py): one p rail and one n rail
per column on M7, two M6 buses above the array, two M7 trunks (P, N) on the
left that run down to the bottom edge. The chip assembly connects to the trunks.

Writes <out>/decap_mom.gds and decap_mom.cdl.
usage: python3 gen_decap.py <output directory>
"""
import os
import sys

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"), "asap7")
sys.path.insert(0, os.path.join(PDK, "libs.tech", "klayout", "python"))
import asap7_layout as gen

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
NAME = "decap_mom"
BOT, TOP_M = 4, 7
UW = UL = 0.64
PITCH = 0.72
N = 32
L_M6, L_V6, L_M7, L_BOUNDARY = 60, 65, 70, 235
W, EXT = 0.032, 0.020
TRUNK = {"P": 0.128, "N": 1.408}       # left edge of the trunks
WT = 0.16                             # trunk width: M7 has to be this wide to go up to M8
AX0, AY0 = 1.92, 0.2
BUS_Y0, BUS_PITCH = AY0 + N * PITCH + 0.08, 0.128
W_MACRO, H_MACRO = 25.2, 24.03


def r3(x):
    return round(x, 6)


def main():
    par = gen.load_parameters()
    top = gen.Cell(NAME)
    for c in range(N):
        for row in range(N):
            gen.draw_cmom(par, top.at(r3(AX0 + c * PITCH), r3(AY0 + row * PITCH)), BOT, TOP_M, UW, UL)
    f7, _ = gen.mom_fingers(par, 7, UW, UL)
    c_unit = 0.0
    for n in range(BOT, TOP_M + 1):
        pos, along = gen.mom_fingers(par, n, UW, UL)
        c_unit += par["metals"][str(n)]["cc"] * along * (len(pos) - 1)
    bus = {"P": r3(BUS_Y0), "N": r3(BUS_Y0 + BUS_PITCH)}
    y1 = r3(BUS_Y0 + BUS_PITCH + W + EXT)
    x_last = 0.0
    for c in range(N):
        for net, xf in (("P", f7[0]), ("N", f7[-1])):
            x = r3(AX0 + c * PITCH + xf)
            top.box(L_M7, x, AY0, r3(x + W), y1)
            top.box(L_V6, x, bus[net], r3(x + W), r3(bus[net] + W))
            x_last = max(x_last, x)
    for net in ("P", "N"):
        top.box(L_M6, r3(TRUNK[net] - EXT), bus[net], r3(x_last + W + EXT), r3(bus[net] + W))
        top.box(L_V6, TRUNK[net], bus[net], r3(TRUNK[net] + WT), r3(bus[net] + W))
        top.box(L_M7, TRUNK[net], 0, r3(TRUNK[net] + WT), r3(bus[net] + W + EXT))
        top.label(L_M7, net, r3(TRUNK[net] + WT / 2), 0.1)
    top.box(L_BOUNDARY, 0, 0, W_MACRO, H_MACRO)
    top.write(os.path.join(OUT, NAME + ".gds"))
    cdl = [f"* {NAME}: {N * N} x cmom_m{BOT}m{TOP_M}, {c_unit * N * N:.1f} fF",
           f".SUBCKT {NAME} P N", f"XC P N cmom_m{BOT}m{TOP_M} w={UW}u l={UL}u m={N * N}", ".ENDS", ""]
    open(os.path.join(OUT, NAME + ".cdl"), "w").write("\n".join(cdl))
    print(f"{NAME}: {N * N} units, {c_unit * N * N:.1f} fF, {W_MACRO} x {H_MACRO} um")


if __name__ == "__main__":
    main()
