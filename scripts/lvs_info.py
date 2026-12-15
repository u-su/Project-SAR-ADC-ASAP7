#!/usr/bin/env python3
"""Print what KLayout LVS extracted and how it compared (reads a .lvsdb)."""
import collections, sys
import klayout.db as db
lvs = db.LayoutVsSchematic()
lvs.read(sys.argv[1])
for title, nl in (("layout", lvs.netlist()), ("schematic", lvs.reference)):
    print(f"== {title} netlist")
    for c in nl.each_circuit():
        devs = collections.Counter()
        caps = collections.defaultdict(float)
        for d in c.each_device():
            devs[d.device_class().name] += 1
            if d.device_class().name == "CMOM":
                a, b = (d.net_for_terminal(i) for i in (0, 1))
                key = tuple(sorted((a.expanded_name() if a else "?", b.expanded_name() if b else "?")))
                caps[key] += d.parameter("C")
        subs = sum(1 for _ in c.each_subcircuit())
        pins = sum(1 for _ in c.each_pin())
        nets = sum(1 for _ in c.each_net())
        print(f"  {c.name}: {pins} pins, {nets} nets, {subs} subcircuits, devices {dict(devs)}")
        for k, v in sorted(caps.items(), key=lambda kv: -kv[1])[:16]:
            print(f"      CMOM {k[0]:>8s} - {k[1]:<8s} {v * 1e15:10.4f} fF")
xr = lvs.xref()
if xr:
    for cp in xr.each_circuit_pair():
        a, b = cp.first(), cp.second()
        print(f"== compare {a.name if a else '-'} / {b.name if b else '-'}: {cp.status()}")
        bad = [(p.first(), p.second(), p.status()) for p in xr.each_net_pair(cp) if p.status() != db.NetlistCrossReference.Match]
        for f, s, st in bad[:12]:
            print(f"      net {f.expanded_name() if f else '-'} / {s.expanded_name() if s else '-'}: {st}")
        badd = [(p.first(), p.second(), p.status()) for p in xr.each_device_pair(cp) if p.status() != db.NetlistCrossReference.Match]
        for f, s, st in badd[:12]:
            print(f"      device {f.expanded_name() if f else '-'} / {s.expanded_name() if s else '-'}: {st}")
