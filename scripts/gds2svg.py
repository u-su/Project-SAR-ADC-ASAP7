#!/usr/bin/env python3
"""GDS to SVG: a vector picture of a layout with the ASAP7 layer colours of KLayout.

The cell hierarchy is kept: every cell becomes one <g> in <defs> and is placed with <use>,
so a standard cell or a via is stored once however often it is used. Inside a cell the shapes
of a layer are merged and written as one <path>. Coordinates are database units, y points up.
Layers can be switched off in a viewer or editor through their class (for example .l19_0 = M1).

usage: python3 scripts/gds2svg.py in.gds out.svg [top cell or -] [width in px, default 2400] [cells drawn as a box only]
The last argument (comma separated cell names) gives a light overview picture: the capacitor
arrays hold most of the shapes of this chip.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET
import klayout.db as db

src, out = sys.argv[1], sys.argv[2]
ly = db.Layout()
ly.read(src)
top = ly.cell(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "-" else ly.top_cells()[-1]
width = int(sys.argv[4]) if len(sys.argv) > 4 else 2400
outline = set(sys.argv[5].split(",")) if len(sys.argv) > 5 else set()

# layer colours from the layer properties file of the PDK
lyp = os.path.join(os.environ.get("PDK_ROOT", "/foss/pdks"), "asap7", "libs.tech", "klayout", "tech", "asap7.lyp")
style = {}
for p in ET.parse(lyp).getroot().iter("properties"):
    m = re.search(r"(\d+)/(\d+)", p.findtext("source") or "")
    if m:
        style[(int(m.group(1)), int(m.group(2)))] = (p.findtext("frame-color") or "#808080", p.findtext("fill-color") or "#808080")

layers = sorted((ly.get_info(li).layer, ly.get_info(li).datatype, li) for li in ly.layer_indexes())
used = set()


def path(poly):
    def ring(pts):
        pts = list(pts)
        return "M" + " ".join(f"{p.x},{p.y}" for p in pts) + "Z"
    return ring(poly.each_point_hull()) + "".join(ring(poly.each_point_hole(h)) for h in range(poly.holes()))


def cell_group(c):
    if c.name in outline:
        b = c.bbox()
        return (f'<g id="c{c.cell_index()}"><rect class="blk" x="{b.left}" y="{b.bottom}" '
                f'width="{b.width()}" height="{b.height()}"/></g>')
    parts = [f'<g id="c{c.cell_index()}">']
    for layer, dt, li in layers:
        r = db.Region(c.shapes(li))
        if r.is_empty():
            continue
        r.merge()
        used.add((layer, dt))
        parts.append(f'<path class="l{layer}_{dt}" d="' + "".join(path(p) for p in r.each()) + '"/>')
    for inst in c.each_inst():
        for i in range(max(inst.na, 1)):
            for j in range(max(inst.nb, 1)):
                t = db.Trans(inst.a * i + inst.b * j) * inst.trans
                o, x, y = t * db.Point(0, 0), t * db.Point(1, 0), t * db.Point(0, 1)
                parts.append(f'<use href="#c{inst.cell_index}" transform="matrix({x.x - o.x} {x.y - o.y} {y.x - o.x} {y.y - o.y} {o.x} {o.y})"/>')
    parts.append("</g>")
    return "\n".join(parts)


cells = [top] + [ly.cell(i) for i in top.called_cells()]
defs = [cell_group(c) for c in reversed(cells)]
b = top.bbox()
m = max(b.width(), b.height()) // 100
vb = (b.left - m, -(b.top + m), b.width() + 2 * m, b.height() + 2 * m)
css = []
for layer, dt in sorted(used):
    frame, fill = style.get((layer, dt), ("#808080", "#808080"))
    css.append(f".l{layer}_{dt}{{fill:{fill};stroke:{frame}}}")
with open(out, "w") as f:
    f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]} {vb[1]} {vb[2]} {vb[3]}" width="{width}" height="{round(width * vb[3] / vb[2])}">\n')
    f.write(f"<title>{top.name}, 1 unit = {ly.dbu * 1000:g} nm</title>\n")
    f.write("<style>.blk{fill:#b060ff;fill-opacity:.3;stroke:#e0c0ff;stroke-width:1px;vector-effect:non-scaling-stroke}path{fill-opacity:.45;fill-rule:evenodd;stroke-width:.6px;vector-effect:non-scaling-stroke}\n" + "\n".join(css) + "</style>\n")
    f.write(f'<rect x="{vb[0]}" y="{vb[1]}" width="{vb[2]}" height="{vb[3]}" fill="#000"/>\n<defs>\n')
    f.write("\n".join(defs))
    f.write(f'\n</defs>\n<g transform="scale(1,-1)"><use href="#c{top.cell_index()}"/></g>\n</svg>\n')
print(f"{out}: {top.name}, {len(cells)} cells, {len(used)} layers, {os.path.getsize(out) / 1e6:.1f} MB")
