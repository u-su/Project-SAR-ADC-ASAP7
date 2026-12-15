#!/usr/bin/env python3
"""List what is connected to the analog nets in the final netlist of the place-and-route run.
The flow must not have added buffers or resized anything on them: every net below may only
reach the macros and the cells written in rtl/sar_afe.v."""
import glob, re
nl = open(sorted(glob.glob("runs/*/final/nl/sar_adc.nl.v"))[-1]).read()
insts = re.findall(r"^\s*(\w+)\s+(\S+)\s*\((.*?)\);", nl, re.S | re.M)
nets = {}
for cell, name, body in insts:
    for pin, net in re.findall(r"\.(\w+)\(\s*(.*?)\s*\)", body, re.S):
        for n in re.split(r"[{},\s]+", net):
            n = n.strip().lstrip(chr(92))
            if n:
                nets.setdefault(n, []).append(name.lstrip(chr(92)).replace("u_afe.", "") + "/" + pin + "(" + cell.replace("_ASAP7_75t_R", "") + ")")
for n in ["vinp", "vinn", "vref", "u_afe.vp", "u_afe.vn", "u_afe.rp", "u_afe.rn"]:
    c = nets.get(n, [])
    print(f"{n:10s} {len(c):3d}  " + "  ".join(c[:5]) + ("  ..." if len(c) > 5 else ""))
plates = sorted(n for n in nets if re.match(r"u_afe\.b[az][pn]", n))
loads = sorted(set(len(nets[n]) for n in plates))
print(f"bottom plates: {len(plates)} nets, connections per net: {loads} (driver pair and array pin)")
