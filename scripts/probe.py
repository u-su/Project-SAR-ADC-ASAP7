#!/usr/bin/env python3
"""What is drawn around a point? usage: probe.py file.gds x y half_size layer [layer ...]"""
import sys
import klayout.db as db
ly = db.Layout()
ly.read(sys.argv[1])
x, y, h = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
u = ly.dbu
box = db.Box(round((x - h) / u), round((y - h) / u), round((x + h) / u), round((y + h) / u))
top = ly.top_cells()[-1]
for layer in sys.argv[5:]:
    it = db.RecursiveShapeIterator(ly, top, ly.layer(int(layer), 0), box, True)
    while not it.at_end():
        b = it.shape().bbox().transformed(it.trans()).to_dtype(u)
        cells = "/".join(ly.cell(e.inst().cell_index).name for e in it.path())
        print(layer, f"({b.left:.3f},{b.bottom:.3f};{b.right:.3f},{b.top:.3f})", cells[-60:] or "top")
        it.next()
