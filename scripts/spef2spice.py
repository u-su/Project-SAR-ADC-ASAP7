#!/usr/bin/env python3
"""Add the wire capacitances of an OpenRCX SPEF to a SPICE subcircuit.
Ground capacitance becomes one capacitor per net to node 0, coupling capacitance one
capacitor per pair of nets. Wire resistance is not used.
usage: spef2spice.py <spef> <spice file, edited in place> <subcircuit>"""
import re, sys
spef, spice, sub = sys.argv[1:4]
names, unit = {}, 1e-12
gnd, cpl = {}, {}
def clean(n):
    n = n.replace("\\", "")
    return re.sub(r"\[(\d+)\]", r"_\1", n)
lines = [l.split() for l in open(spef)]
lines = [t for t in lines if t]
# pass 1: names, and which net every pin node belongs to
pin, net, sect = {}, None, None
for t in lines:
    if t[0] == "*C_UNIT":
        unit = float(t[1]) * {"PF": 1e-12, "FF": 1e-15}[t[2]]
    elif t[0] == "*D_NET":
        net, sect = clean(names.get(t[1], t[1])), None
    elif t[0] in ("*CONN", "*CAP", "*RES", "*END"):
        sect = t[0]
    elif net is None and len(t) == 2 and t[0][1:].isdigit():
        names[t[0]] = t[1]
    elif sect == "*CONN" and t[0] in ("*I", "*P"):
        pin[t[1]] = net
nets = set()
def net_of(node, cur):
    if node in pin:
        return pin[node]
    n = clean(names.get(node.split(":")[0], node.split(":")[0]))
    return n if n in nets else None
for t in lines:
    if t[0] == "*D_NET":
        nets.add(clean(names.get(t[1], t[1])))
# pass 2: capacitances
net, sect, lost = None, None, 0.0
for t in lines:
    if t[0] == "*D_NET":
        net, sect = clean(names.get(t[1], t[1])), None
    elif t[0] in ("*CONN", "*CAP", "*RES", "*END"):
        sect = t[0]
    elif sect == "*CAP" and len(t) == 3:
        gnd[net] = gnd.get(net, 0.0) + float(t[2]) * unit
    elif sect == "*CAP" and len(t) == 4:
        a, b = net_of(t[1], net), net_of(t[2], net); b = b if a == net else (a if b == net else b)
        c = float(t[3]) * unit
        if b is None:                       # partner unknown: count it as ground capacitance
            gnd[net] = gnd.get(net, 0.0) + c
            lost += c
        elif b != net:
            k = tuple(sorted((net, b)))
            cpl[k] = cpl.get(k, 0.0) + c / 2          # listed in both nets
text = open(spice).read()
m = re.search(r"(?im)^\.subckt\s+%s\s.*?^\.ends.*?$" % re.escape(sub), text, re.S)
body = m.group(0)
known = set(re.split(r"\s+", body))
add, skipped = ["* wire capacitance from %s" % spef], []
for i, (n, c) in enumerate(sorted(gnd.items())):
    if n in known and c > 0:
        add.append("Cpg%d %s 0 %.4g" % (i, n, c))
    else:
        skipped.append(n)
for i, ((a, b), c) in enumerate(sorted(cpl.items())):
    if a in known and b in known and c > 0:
        add.append("Cpc%d %s %s %.4g" % (i, a, b, c))
    else:
        skipped.append(a + "/" + b)
k = body.rfind("\n")
text = text[:m.start()] + body[:k] + "\n" + "\n".join(add) + body[k:] + text[m.end():]
open(spice, "w").write(text)
tg, tc = sum(gnd.values()), sum(cpl.values())
print("wire capacitance: %d nets, %.1f fF to ground, %.1f fF coupling in %d pairs, %d capacitors added, %d skipped %s"
      % (len(gnd), tg * 1e15, tc * 1e15, len(cpl), len(add) - 1, len(skipped), skipped[:6]))
for n in ("u_afe.vp", "u_afe.vn", "u_afe.rp", "u_afe.rn"):
    cc = sum(c for (a, b), c in cpl.items() if n in (a, b))
    print("  %-12s %.2f fF to ground, %.2f fF coupling" % (n, gnd.get(n, 0) * 1e15, cc * 1e15))
