#!/usr/bin/env python3
"""Count the violations per rule in a KLayout report database (.lyrdb).

usage: drc_summary.py <report.lyrdb> [RULE,RULE]
The exit status is 1 if any rule fires that is not in the optional list of expected rules.
"""
import collections, sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
desc = {c.find("name").text: (c.find("description").text or "") for c in root.iter("category") if c.find("name") is not None}
cnt = collections.Counter(i.find("category").text.strip("'") for i in root.find("items"))
print(f"{sum(cnt.values())} violations in {len(cnt)} rules")
for k, v in cnt.most_common():
    print(f"{v:7d}  {k:14s} {desc.get(k, '')[:90]}")
expected = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else set()
if expected & set(cnt):
    print("expected for this cell on its own: " + ", ".join(sorted(expected & set(cnt))))
sys.exit(1 if set(cnt) - expected else 0)
