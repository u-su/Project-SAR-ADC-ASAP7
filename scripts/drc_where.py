#!/usr/bin/env python3
"""Where are the markers of some rules? usage: drc_where.py report.lyrdb RULE[,RULE...] [max per rule]"""
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
rules = sys.argv[2].split(",")
most = int(sys.argv[3]) if len(sys.argv) > 3 else 6
seen = {}
for i in root.find("items"):
    k = i.find("category").text.strip("'")
    if [q for q in rules if k.startswith(q)]:
        seen[k] = seen.get(k, 0) + 1
        if seen[k] <= most:
            print(k, i.find("cell").text, " ".join((v.text or "")[:70] for v in i.find("values")))
