#!/usr/bin/env python3
"""sar_adc_chip: pad frame, ESD diodes, supply ring, decoupling, edge ring and fill around the routed core.

Everything outside the core is drawn here on M8 (horizontal) and M9 (vertical):
  * 10 pads (PDK pad plate, 40 x 40 um on a 60 um pitch): 8 signals, VDD, VSS
  * per pad an ndio to VSS and a pdio to VDD (PDK junction devices)
  * a VSS and a VDD rail on every side, joined at the corners into two rings
  * every core signal: M5 pin -> via staircase -> M9 column -> its own M8 track -> pad
  * core supplies: the labelled M5 straps of the core -> wide staircase -> west rails
  * two MOM decoupling blocks between VDD and VSS
  * an edge ring on M8/M9 tied to VSS, and floating M8/M9 fill tiles
No two nets share a track or a column, so wires of one layer never cross.

Writes chip/sar_adc_chip.gds and chip/sar_adc_chip.cdl.
usage: python3 scripts/gen_chip.py        (run scripts/core_info.py first)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chiplib import gen, db, METAL, L_BOUNDARY, W7, hwire, vwire, via, via8, up78, stair, labels_of, r

NAME = "sar_adc_chip"
DIE = 276.0
PAD, PAD_IN = 40.0, 8.0                 # pad size and distance from the die edge
VSS_R, VDD_R = 59.0, 63.0               # rail centre lines, distance from the die edge
RAIL_W, SEAL_C = 2.0, 3.0
WW = 0.4                                # routing width on M8/M9
CX, CY = 110.0, 90.0                  # origin of the core
NFIN, M = 6, 16                         # ESD diodes
DECAP_W, DECAP_H = 25.2, 24.03
SIG = ["vinp", "vinn", "vref", "eoc", "dout", "clk", "rst_n", "start"]   # bonded signals, analog ones on the lowest tracks; data[9:0] stays inside the chip
ALIAS = {}                              # core pins without a pad, joined to the track of another signal (none)
JUMP = {"clk": 65.4, "rst_n": 66.9, "start": 68.4, "eoc": 170.5, "dout": 172.0}   # M9 columns to the west and east pads
STRIPE = {"vinp": 10, "vinn": 4, "vref": 0}   # pad stripe a south pad is left on, chosen clear of the pin columns
TRACK = {n: 66.5 + 1.5 * i for i, n in enumerate(SIG)}
PADS = [("S", 78, "vinp"), ("S", 138, "vinn"), ("S", 198, "vref"), ("W", 78, "clk"), ("W", 138, "rst_n"), ("W", 198, "start"),
        ("E", 78, "eoc"), ("E", 138, "dout"), ("N", 108, "VDD"), ("N", 168, "VSS")]
DECAPS = [(112.0, 115.0, "W"), (140.0, 115.0, "E")]     # origin and the rails the block connects to


def main():
    info = json.load(open("chip/core_info.json"))
    par = gen.load_parameters()
    ly = db.Layout()
    ly.read(info["gds"])                                   # the routed core with all its cells
    core = ly.cell("sar_adc")
    ly.read("pads/decap_mom.gds")
    decap = ly.cell("decap_mom")
    top = gen.Cell(layout=ly, cell=ly.create_cell(NAME))
    u = ly.dbu
    top.cell.insert(db.CellInstArray(core.cell_index(), db.Trans(db.Point(round(CX / u), round(CY / u)))))

    # --- supply rails (two rings) and the edge ring ------------------------------------
    rail = {}
    for net, d, x0 in (("VSS", VSS_R, 28.0), ("VDD", VDD_R, 58.0)):
        rail[net, "S"] = hwire(top, 8, x0, DIE - 58, d, RAIL_W)
        rail[net, "N"] = hwire(top, 8, 58, DIE - 58, DIE - d, RAIL_W)
        rail[net, "W"] = vwire(top, 9, d, 58, DIE - 58, RAIL_W)
        rail[net, "E"] = vwire(top, 9, DIE - d, 58, DIE - 58, RAIL_W)
        for h in "SN":
            for v in "WE":
                via8(top, rail[net, h], rail[net, v])
    seal = {"S": hwire(top, 8, 2, DIE - 2, SEAL_C, RAIL_W), "N": hwire(top, 8, 2, DIE - 2, DIE - SEAL_C, RAIL_W),
            "W": vwire(top, 9, SEAL_C, 2, DIE - 2, RAIL_W), "E": vwire(top, 9, DIE - SEAL_C, 2, DIE - 2, RAIL_W)}
    for h in "SN":
        for v in "WE":
            via8(top, seal[h], seal[v])
    tie = vwire(top, 9, 52, 2.2, 60.2, WW)                 # edge ring to VSS
    via8(top, seal["S"], tie)
    via8(top, rail["VSS", "S"], tie)

    # --- ESD diodes: pins of the PDK devices, found once ------------------------------
    dio = {}
    for dev in ("ndio", "pdio"):
        probe = gen.Cell("probe_" + dev)
        gen.draw_junction(par, probe, dev, NFIN, M)
        dio[dev] = labels_of(probe)

    def diode(dev, ox, oy):
        """Draws the device at (ox, oy) and a staircase to M7 from each terminal: down from
        the M2 strap (pad terminal), up from the tap (body terminal). Returns both M7 boxes."""
        gen.draw_junction(par, top.at(ox, oy), dev, NFIN, M)
        out = {}
        for n, b in dio[dev].values():
            if n == 2:
                out["pad"] = stair(top, r(ox + b[2] - 0.5), r(oy + (b[1] + b[3]) / 2), 2, 7, 1, -1, W7)
            else:
                out["body"] = stair(top, r(ox + (b[0] + b[2]) / 2), r(oy + (b[1] + b[3]) / 2), 1, 7, 1, 1, W7)
        return out

    def m7_to(x, box, yv):
        """Extends the M7 wire box of a staircase to the via position yv and a little past it."""
        s = 1 if yv > (box[1] + box[3]) / 2 else -1
        vwire(top, 7, x, box[1] if s > 0 else box[3], yv + s * 0.15, W7)

    cdl = []
    colx = {}

    def pin_column(name, yt):
        """Core pin -> staircase -> M8 stub -> M9 column down to the track at yt. Returns the column."""
        pin = info["pins"][name][0]["box"]
        xc = r(CX + (pin[0] + pin[2]) / 2)
        vwire(top, 5, xc, CY - 0.8, CY + 0.1)
        xm, _, box = stair(top, xc, r(CY - 0.5), 5, 7, 1, -1, W7)
        m7_to(xm, box, CY - 1.35)
        stub = up78(top, xm, CY - 1.35, CY - 3.0)
        col = vwire(top, 9, xm, CY - 2.0, yt - 0.5, WW)
        via8(top, stub, col)
        return xm, col

    for side, pos, net in PADS:
        horiz = side in "SN"
        if horiz:                                          # pad along the south or north edge
            px, py = pos - PAD / 2, (PAD_IN if side == "S" else DIE - PAD_IN - PAD)
        else:
            px, py = (PAD_IN if side == "W" else DIE - PAD_IN - PAD), pos - PAD / 2
        gen.draw_pad(top.at(px, py), PAD, PAD)
        stripes = [(r(px + 1.0 + 2.5 * k), r(py + 0.5), r(px + 2.0 + 2.5 * k), r(py + PAD - 0.5)) for k in range(15)]
        top.label(METAL[9][0], net, r(px + 1.5), r(py + 1.5))
        # M8 collector across all stripes of the pad
        if horiz:
            cy = py + PAD - 2 if side == "S" else py + 2
            coll = hwire(top, 8, px + 0.5, px + PAD - 0.5, cy, WW)
        else:
            cy = pos
            xj = JUMP[net]
            coll = hwire(top, 8, px + 0.5, xj + 0.5, cy, WW) if side == "W" else hwire(top, 8, xj - 0.5, px + PAD - 0.5, cy, WW)
        for s in stripes:
            via8(top, coll, s)

        # ESD diodes between the pad and the rails
        for dev, rnet in (("ndio", "VSS"), ("pdio", "VDD")):
            if net == rnet:
                continue                                   # no diode from a supply pad to itself
            if horiz:
                ox, oy = pos + (2.0 if dev == "ndio" else -8.0), (52.0 if side == "S" else DIE - 52.3)
            else:
                ox, oy = (52.0 if side == "W" else DIE - 54.0), pos + (3.0 if dev == "ndio" else -6.0)
            t = diode(dev, ox, oy)
            # pad terminal: M7 to a stub that ends in the collector
            x, _, box = t["pad"]
            s = 1 if (box[1] + box[3]) / 2 > cy else -1    # side of the collector the wire comes from
            yv = cy + s * 0.8
            m7_to(x, box, yv)
            up78(top, x, yv, cy)
            # body terminal: on to its rail
            x, y, box = t["body"]
            d = VSS_R if rnet == "VSS" else VDD_R
            if horiz:                                      # M7 runs to a stub that ends in the M8 rail
                yr = d if side == "S" else DIE - d
                s = 1 if (box[1] + box[3]) / 2 > yr else -1
                yv = yr + s * 1.8
                m7_to(x, box, yv)
                up78(top, x, yv, yr)
            else:                                          # stub, then an M8 wire to the M9 rail
                up78(top, x, y, y + 0.8)
                xr = d + 1.5 if side == "W" else DIE - d - 1.5
                m8 = hwire(top, 8, x - 0.08 if xr > x else x + 0.08, xr, y + 0.6, WW)
                via8(top, m8, rail[rnet, side])
            cdl.append(f"XD{dev[0].upper()}_{net} " + (f"VSS {net} ndio" if dev == "ndio" else f"{net} VDD pdio") + f" nfin={NFIN} m={M}")

        # supply pads: first stripe on to its rail
        if net in ("VDD", "VSS"):
            d = VSS_R if net == "VSS" else VDD_R
            ext = vwire(top, 9, stripes[0][0] + 0.5, DIE - d - 1.5, py + 1.0, 1.0)
            via8(top, rail[net, side], ext)
            continue

        # signal: core pin -> staircase -> M8 stub -> M9 column -> M8 track -> pad
        yt = TRACK[net]
        xm, col = pin_column(net, yt)
        colx[net] = xm
        if horiz:
            xd = stripes[STRIPE.get(net, 0)][0] + 0.5
            ext = vwire(top, 9, xd, py + PAD - 1.0, yt + 0.5, 1.0) if side == "S" else vwire(top, 9, xd, yt - 0.5, py + 1.0, 1.0)
        else:
            xd = xj
            ext = vwire(top, 9, xj, yt - 0.5, cy + 0.5, WW)
            via8(top, coll, ext)
        track = hwire(top, 8, min(xm, xd) - 0.7, max(xm, xd) + 0.7, yt, WW)
        via8(top, track, col)
        via8(top, track, ext)

    for name, net in ALIAS.items():                        # pins that share the track of another signal
        yt = TRACK[net]
        xm, col = pin_column(name, yt)
        track = hwire(top, 8, min(xm, colx[net]) - 0.7, max(xm, colx[net]) + 0.7, yt, WW)
        via8(top, track, col)

    # --- core supplies: labelled M5 straps -> wide staircase -> west rails ---------------
    for net, dy, dx in (("VDD", 0.5, 1.7), ("VSS", 3.4, 1.0)):
        s = info["pins"][net][0]["box"]
        xc = r(CX + (s[0] + s[2]) / 2)
        m5 = vwire(top, 5, xc, CY - 4.0 - dy, CY + s[1] + 0.2, r(s[2] - s[0]))
        m6 = hwire(top, 6, xc - 2.0, xc + 0.3, CY - 3.7 - dy, 0.288)
        via(top, 5, m5, m6)
        m7 = vwire(top, 7, xc - dx, CY - 3.4 - dy, CY - 5.3 - dy, 0.288)
        via(top, 6, m6, m7)
        yv = CY - 5.0 - dy
        up78(top, r(xc - dx), yv, yv - 1.3, 0.288)
        d = VSS_R if net == "VSS" else VDD_R
        m8 = hwire(top, 8, d - 1.5, xc - dx + 0.144, yv - 1.1, WW)
        via8(top, m8, rail[net, "W"])

    # --- decoupling blocks: the east one is mirrored so that its trunks face the east rails
    for i, (x0, y0, side) in enumerate(DECAPS):
        if side == "E":
            top.cell.insert(db.CellInstArray(decap.cell_index(), db.Trans(db.Trans.M90, db.Point(round((x0 + DECAP_W) / u), round(y0 / u)))))
        else:
            top.cell.insert(db.CellInstArray(decap.cell_index(), db.Trans(db.Point(round(x0 / u), round(y0 / u)))))
        for net, xl, dyw in (("VDD", 0.128, 1.1), ("VSS", 1.408, 3.0)):
            xt = r(x0 + DECAP_W - xl - W7 / 2) if side == "E" else r(x0 + xl + W7 / 2)   # centre of the trunk
            up78(top, xt, y0 + 0.3, y0 + dyw + 0.2)
            d = VSS_R if net == "VSS" else VDD_R
            m8 = hwire(top, 8, xt - 0.08, DIE - d + 1.5, y0 + dyw, WW) if side == "E" else hwire(top, 8, d - 1.5, xt + 0.08, y0 + dyw, WW)
            via8(top, m8, rail[net, side])
        cdl.append(f"XCD{i} VDD VSS decap_mom")

    # --- floating fill tiles on M8 and M9, away from everything else ---------------------
    keep = db.Region()
    for layer in (METAL[8][0], METAL[9][0], 96):
        keep += db.Region(top.cell.begin_shapes_rec(ly.layer(layer, 0)))
    keep = keep.sized(round(3.0 / u))
    for x0, y0, x1, y1 in [(CX, CY, CX + info["bbox"][2], CY + info["bbox"][3])] + [(x, y, x + DECAP_W, y + DECAP_H) for x, y, _ in DECAPS]:
        keep.insert(db.Box(round((x0 - 3) / u), round((y0 - 3) / u), round((x1 + 3) / u), round((y1 + 3) / u)))
    keep.merge()
    tiles = db.Region()
    x = 8.0
    while x + 2 <= DIE - 8:
        y = 8.0
        while y + 2 <= DIE - 8:
            tiles.insert(db.Box(round(x / u), round(y / u), round((x + 2) / u), round((y + 2) / u)))
            y += 6.0
        x += 6.0
    tiles = tiles.outside(keep)
    for n in (8, 9):
        top.cell.shapes(ly.layer(METAL[n][0], 0)).insert(tiles)

    top.box(L_BOUNDARY, 0, 0, DIE, DIE)
    ly.write(f"chip/{NAME}.gds")
    ports = SIG + ["VDD", "VSS"]
    core_ports = " ".join(ALIAS.get(p, p) for p in info["ports"])
    lines = [f"* {NAME}: core, {len(cdl) - len(DECAPS)} ESD diodes, {len(DECAPS)} decoupling blocks",
             f".SUBCKT {NAME} " + " ".join(ports), f"Xcore {core_ports} sar_adc"] + cdl + [".ENDS", ""]
    open(f"chip/{NAME}.cdl", "w").write("\n".join(lines))
    print(f"die {DIE:g} x {DIE:g} um, {len(PADS)} pads, {len(cdl) - len(DECAPS)} ESD diodes, "
          f"{len(DECAPS)} decoupling blocks, {tiles.count()} fill tiles per layer")
    print(f"wrote chip/{NAME}.gds and chip/{NAME}.cdl")


if __name__ == "__main__":
    main()
