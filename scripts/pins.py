#!/usr/bin/env python3
"""Print the pin list of a subcircuit as test-bench node names (supplies become vdd and 0, unused data pins stay open nodes).
usage: pins.py <spice file> <subcircuit>"""
import re, sys
text = re.sub(r"\n\+", " ", open(sys.argv[1]).read())
m = re.search(r"(?im)^\.subckt\s+%s\s+(.*)$" % re.escape(sys.argv[2]), text)
ren = {"VDD": "vdd", "VSS": "0"}
print(" ".join(ren.get(p.upper(), p.lower()) for p in m.group(1).split()))
