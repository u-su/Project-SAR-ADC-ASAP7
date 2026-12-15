#!/usr/bin/env python3
"""Switch macros: single PDK FinFETs wrapped as macros of one row height.

asap7sc7p5t has no transmission-gate cell and its tri-state buffer has no
layout, so the analog switches of the ADC are PDK devices drawn by the PDK
generator (asap7_layout.draw_mos):

  sh_swn   nmos_rvt, 8 fingers   NMOS half of a sampling or calibration switch
  sh_swp   pmos_rvt, 8 fingers   PMOS half, with its n-well tap (pin B)
  drv_n    nmos_rvt, 2 fingers   pulls a bottom plate of the capacitor array to ground
  drv_p    pmos_rvt, 4 fingers   pulls a bottom plate to the reference vref, n-well tap on pin B

Pins: D and S are the M2 straps of the device, G is its M1 gate strip, B the
M1 strip of the well tap. The device is shifted up so that the gate strip
lies on an M2 routing track. The NMOS macros have no substrate tap: a tap tied
to the source shorts the source net to VSS in LVS, and the tap cells of the
standard-cell rows already contact the substrate.

Writes <out>/<name>.gds, .lef and .cdl for the four macros.
usage: python3 gen_sw.py <output directory>
"""
import os
import sys

PDK = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"), "asap7")
sys.path.insert(0, os.path.join(PDK, "libs.tech", "klayout", "python"))
import asap7_layout as gen

db = gen.db
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
NFIN = 3
OY = 0.054                          # gate strip centre lands on an M2 track
H_MACRO = 0.27
L_M1, L_M2, L_BOUNDARY, L_TEXT = 19, 20, 235, 251
# name: (type, threshold, fingers). All switches are RVT: SLVT devices of the same size leak enough
# to move a held top plate by tens of millivolts during a conversion.
MACROS = {"sh_swn": ("n", "rvt", 8), "sh_swp": ("p", "rvt", 8), "drv_n": ("n", "rvt", 2), "drv_p": ("p", "rvt", 4)}


def pins_of(cell):
    """Pin name -> (layer name, box) from the labels the generator wrote."""
    ly, u = cell.layout, cell.layout.dbu
    pins = {}
    for num, name in ((L_M1, "M1"), (L_M2, "M2")):
        boxes = [s.box.to_dtype(u) for s in cell.cell.shapes(ly.layer(num, 0)).each() if s.is_box()]
        for s in cell.cell.shapes(ly.layer(num, L_TEXT)).each():
            if s.is_text():
                p = db.DPoint(s.text.x * u, s.text.y * u)
                pins[s.text.string] = (name, [b for b in boxes if b.contains(p)][0])
    return pins


def shifted(b, dx, dy):
    return db.DBox(round(b.left + dx, 4), round(b.bottom + dy, 4), round(b.right + dx, 4), round(b.top + dy, 4))


def build(par, name, kind, vt, NF):
    # the device once with labels to find its pins, then again at its place in the macro
    probe = gen.Cell("probe")
    gen.draw_mos(par, probe, kind, vt, NFIN, NF, strap=True)
    pins = {n: (layer, shifted(b, 0, OY)) for n, (layer, b) in pins_of(probe).items()}
    w_mos = (NF + 2) * 0.054
    top = gen.Cell(name)
    gen.draw_mos(par, top.at(0, OY), kind, vt, NFIN, NF, strap=True)
    w_macro = w_mos
    if kind == "p":                  # well tap on the right, as the PDK does for pdio
        gen.draw_mos(par, top.at(w_mos, OY), "p", "rvt", NFIN, 1, tap=True)
        tap = gen.Cell("tap")
        gen.draw_mos(par, tap, "p", "rvt", NFIN, 1, tap=True)
        u = tap.layout.dbu
        strip = [s.box.to_dtype(u) for s in tap.cell.shapes(tap.layout.layer(L_M1, 0)).each() if s.is_box()][0]
        pins["B"] = ("M1", shifted(strip, w_mos, OY))
        w_macro = w_mos + 0.108
    for n, (layer, b) in pins.items():
        top.label(L_M1 if layer == "M1" else L_M2, n, round(b.center().x, 4), round(b.center().y, 4))
    top.box(L_BOUNDARY, 0, 0, w_macro, H_MACRO)
    top.write(os.path.join(OUT, name + ".gds"))

    u = top.layout.dbu
    m1 = [s.box.to_dtype(u) for s in top.cell.shapes(top.layout.layer(L_M1, 0)).each() if s.is_box()]
    pin_boxes = [b for _, b in pins.values()]

    def rect(b):
        return f"RECT {b.left:.4f} {b.bottom:.4f} {b.right:.4f} {b.top:.4f} ;"

    lef = ["VERSION 5.8 ;", 'BUSBITCHARS "[]" ;', 'DIVIDERCHAR "/" ;', "", f"MACRO {name}", "  CLASS BLOCK ;",
           "  ORIGIN 0 0 ;", f"  FOREIGN {name} 0 0 ;", f"  SIZE {w_macro:.3f} BY {H_MACRO:.3f} ;", "  SYMMETRY X Y ;"]
    order = [n for n in ("D", "G", "S", "B") if n in pins]
    for n in order:
        layer, b = pins[n]
        lef += [f"  PIN {n}", f"    DIRECTION {'INPUT' if n == 'G' else 'INOUT'} ;", "    USE SIGNAL ;", "    PORT",
                f"      LAYER {layer} ;", "        " + rect(b), "    END", f"  END {n}"]
    lef += ["  OBS", "    LAYER M1 ;"]
    lef += ["      " + rect(b) for b in m1 if not any(abs(b.left - p.left) < 1e-6 and abs(b.bottom - p.bottom) < 1e-6 for p in pin_boxes)]
    lef += ["  END", f"END {name}", "", "END LIBRARY", ""]
    open(os.path.join(OUT, name + ".lef"), "w").write("\n".join(lef))

    model = f"{kind}mos_{vt}"
    body = "B" if kind == "p" else "S"
    cdl = [f"* {name}: {model}, {NF} fingers of {NFIN} fins, l = 20 nm",
           f".SUBCKT {name} " + " ".join(order), f"MM0 D G S {body} {model} l=20n nfin={NFIN} m={NF}", ".ENDS", ""]
    open(os.path.join(OUT, name + ".cdl"), "w").write("\n".join(cdl))
    print(f"{name}: {model} nfin={NFIN} nf={NF}, {w_macro:.3f} x {H_MACRO:.3f} um, pins " +
          ", ".join(f"{n}={pins[n][0]}{pins[n][1]}" for n in order))


def main():
    par = gen.load_parameters()
    for name, (kind, vt, nf) in MACROS.items():
        build(par, name, kind, vt, nf)


if __name__ == "__main__":
    main()
