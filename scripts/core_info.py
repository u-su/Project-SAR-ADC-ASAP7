#!/usr/bin/env python3
"""Pins and supply straps of the routed core, read from its final GDS.
Prints one line per pin label (name, layer/datatype, shape under it) and the
wide M5/M6 straps. Used by the chip assembly."""
import glob, json, sys
import klayout.db as db
gds = 'core/sar_adc.gds'   # the routed core after scripts/fix_core.py
ly = db.Layout(); ly.read(gds)
top = ly.top_cell(); u = ly.dbu
info = {'gds': gds, 'bbox': [top.dbbox().left, top.dbbox().bottom, top.dbbox().right, top.dbbox().top], 'pins': {}, 'straps': []}
for li in ly.layer_indexes():
    lp = ly.get_info(li)
    for s in top.shapes(li).each():
        if s.is_text():
            p = db.Point(s.text.x, s.text.y)
            geo = ly.find_layer(lp.layer, 0)
            hit = None
            if geo is not None:
                for g in top.shapes(geo).each():
                    if (g.is_box() or g.is_polygon() or g.is_path()) and g.bbox().contains(p):
                        b = g.bbox().to_dtype(u); hit = [round(v, 4) for v in (b.left, b.bottom, b.right, b.top)]
                        break
            info['pins'].setdefault(s.text.string, []).append({'layer': lp.layer, 'dt': lp.datatype, 'at': [round(p.x * u, 4), round(p.y * u, 4)], 'box': hit})
# port order of the core in the netlist that LVS and the chip netlist use (written by scripts/lvs.sh)
import re
cdl = re.sub(r"\n\+", " ", open('lvs/sar_adc.cdl').read())
info['ports'] = re.search(r"(?im)^\.subckt\s+sar_adc\s+(.*)$", cdl).group(1).split()
json.dump(info, open('chip/core_info.json', 'w'), indent=1)
for n, v in sorted(info['pins'].items()):
    print(n, len(v), v[0])
print('bbox', info['bbox'])
