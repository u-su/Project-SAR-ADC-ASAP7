#!/usr/bin/env python3
"""Post-route repair of the power-grid via stacks of the core, for the KLayout DRC deck of the PDK.

OpenROAD builds the via stacks between the M1 rails and the M5 straps. Two details of them
do not pass the deck, and the router knows neither rule:
  * V3.M4.AUX.2: a V3 cut must be exactly as tall as the M4 above it (24 nm). Each stack has a
    46 x 46 nm M4 patch (added for the minimum-area rule of the technology LEF), which makes
    the M4 46 nm tall at the cut. The patch is replaced by a bar of M4 width with the same
    area (92 x 24 nm), placed where it keeps 40 nm to all other M4. Where no such place
    exists the bar is only 46 nm long and the stack is counted in the report.
  * V5.M5.EN.1: M5 must reach 11 nm past a V5 on two opposite sides. A strap that ends flush
    with the M6 strap it connects to gets an 11 nm stub.
  * M1.S.2: where the router lands a via half on a cell pin, the via pad leaves a notch of
    20 nm in the pin metal. The notch is filled.
  * V1.S.4: two V1 cuts 25 nm apart corner to corner are allowed if both have a 5 nm M2
    end-cap. Cuts of such pairs get the missing end-cap.
  * M1.S.6: a router via whose 2 nm M1 overhang comes within 20 nm of the corner of other M1 gets
    a pad without the overhang.
Connectivity does not change. Reads the final GDS of the last run, writes core/sar_adc.gds.
"""
import glob
import os
import klayout.db as db

src = sorted(glob.glob("runs/*/final/gds/sar_adc.gds"))[-1]
ly = db.Layout()
ly.read(src)
u = ly.dbu
nm = lambda v: round(v * 1e-3 / u)
M4, M5, V5 = (ly.layer(n, 0) for n in (40, 50, 55))
top = ly.top_cell()

# --- M4 patches of the via stacks ---------------------------------------------------
m4 = db.Region(top.begin_shapes_rec(M4))
full = short = 0
for s in list(top.shapes(M4).each()):
    b = s.bbox()
    if not (s.area() == b.area() and b.width() == b.height() and b.height() > nm(24)):
        continue
    cx, cy = b.center().x, b.center().y
    others = m4 - db.Region(b)                     # the pads of the stack itself lie inside the patch
    bar = None
    for a, e in ((-46, 46), (-69, 23), (-23, 69), (-92, 0), (0, 92)):
        cand = db.Box(cx + nm(a), cy - nm(12), cx + nm(e), cy + nm(12))
        if (db.Region(cand.enlarged(nm(40), nm(30))) & others).is_empty():
            bar = cand
            break
    if bar is None:
        bar = db.Box(b.left, cy - nm(12), b.right, cy + nm(12))
        short += 1
    else:
        full += 1
    s.delete()
    top.shapes(M4).insert(bar)

# --- M5 past the V5 at strap ends ---------------------------------------------------
m5 = db.Region(top.begin_shapes_rec(M5))
m5.merge()
need = db.Region()
for p in db.Region(top.begin_shapes_rec(V5)).each():
    b = p.bbox()
    need.insert(db.Box(b.left, b.bottom - nm(11), b.right, b.top + nm(11)))
stubs = need - m5
top.shapes(M5).insert(stubs)

# --- pin access: notches at router vias on M1, end-caps of close V1 pairs ---------------
M1, V1, M2 = (ly.layer(n, 0) for n in (19, 21, 20))
pads = db.Region()
for inst in top.each_inst():
    if inst.cell.name.startswith("VIA_VIA12"):
        for sh in inst.cell.shapes(M1).each():
            pads.insert(sh.bbox().transformed(inst.trans))
m1 = db.Region(top.begin_shapes_rec(M1))
m1.merge()
notches = m1.notch_check(nm(25)).polygons().interacting(pads)
top.shapes(M1).insert(notches)

# router via whose 2 nm M1 overhang comes within 20 nm, corner to corner, of other M1 (M1.S.6):
# the instance is replaced by a copy of the via whose M1 pad is just the cut
corners = m1.space_check(nm(20), False, db.Metrics.Euclidian, None, None, 1).polygons()
trimmed = {}
n_trim = 0
for inst in list(top.each_inst()):
    if not inst.cell.name.startswith("VIA_VIA12"):
        continue
    pad = db.Region()
    for sh in inst.cell.shapes(M1).each():
        pad.insert(sh.bbox().transformed(inst.trans))
    if pad.interacting(corners).is_empty():
        continue
    ci = inst.cell_index
    if ci not in trimmed:
        c = ly.create_cell(inst.cell.name + "_trim")
        c.copy_tree(inst.cell)
        cut = db.Region(c.shapes(V1))
        c.shapes(M1).clear()
        c.shapes(M1).insert(cut)
        trimmed[ci] = c.cell_index()
    inst.cell_index = trimmed[ci]
    n_trim += 1

# V1.M1.EN.1: a router via dropped near the end of an 18 nm wide M1 pin, with the pin ending 1 ... 4 nm
# past the cut. The M1 is extended to 5 nm past the cut there.
m1_all = db.Region(top.begin_shapes_rec(M1)).merged()
bad, caps = db.Region(), db.Region()
for inst in top.each_inst():                  # only the router's via with an M1 pad as small as the cut
    if not inst.cell.name.startswith("VIA_via1_2"):
        continue
    c = db.Region(inst.cell.shapes(V1)).bbox().transformed(inst.trans)
    ey = db.Region(db.Box(c.left, c.bottom - nm(5), c.right, c.top + nm(5)))
    ex = db.Region(db.Box(c.left - nm(5), c.bottom, c.right + nm(5), c.top))
    part = db.Region()                        # M1 ends 1 ... 4 nm past the cut: the deck accepts 0 or >= 5 nm
    for q in (ey - m1_all).each():
        if q.bbox().height() < nm(5): part.insert(q)
    for q in (ex - m1_all).each():
        if q.bbox().width() < nm(5): part.insert(q)
    if not part.is_empty():
        bad.insert(c)
        caps += part
top.shapes(M1).insert(caps)
print(f"  M1 end-caps added at V1 cuts without enclosure: {bad.count()}")

v1 = db.Region(top.begin_shapes_rec(V1))
close = v1.space_check(nm(27), False, db.Metrics.Euclidian).polygons()
m2 = db.Region(top.begin_shapes_rec(M2))
m2.merge()
caps = db.Region()
for c in v1.interacting(close).each():
    b = c.bbox()
    caps.insert(db.Box(b.left - nm(6), b.bottom, b.right + nm(6), b.top))   # the deck needs a little more than 5 nm
caps = (caps - m2).merged()
top.shapes(M2).insert(caps)

os.makedirs("core", exist_ok=True)
ly.write("core/sar_adc.gds")
print(f"{src} -> core/sar_adc.gds")
print(f"  M4 patches of via stacks replaced by bars: {full} of full area, {short} shortened")
print(f"  M5 stubs added at strap ends: {stubs.count()}")
print(f"  M1 notches filled at router vias: {notches.count()}, M2 end-caps added at close V1 pairs: {caps.count()}")
print(f"  router vias with the M1 pad trimmed to the cut: {n_trim}")
