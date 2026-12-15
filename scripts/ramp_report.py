#!/usr/bin/env python3
"""Report of the transistor-level ramp (spice/ramp/results.txt, written by scripts/ramp.py).
Each code was converted once, with the input in the middle of the code. A straight line is
fitted through output code against input position; INL is the distance from that line.
usage: python3 scripts/ramp_report.py"""
pts, bad, ser = [], 0, 0
for l in open("spice/ramp/results.txt"):
    t = l.split()
    if len(t) != 6:
        bad += 1
        continue
    a, b, c1, s1, c2, s2 = float(t[0]), float(t[1]), int(t[2]), int(t[3]), int(t[4]), int(t[5])
    pts += [(a, c1), (b, c2)]
    ser += (c1 != s1) + (c2 != s2)
pts.sort()
n = len(pts)
mx = sum(x for x, _ in pts) / n
my = sum(y + 0.5 for _, y in pts) / n
g = sum((x - mx) * (y + 0.5 - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)
o = my - g * mx
inl = [(y + 0.5 - (g * x + o), x) for x, y in pts]
err = {}
for x, y in pts:
    e = y - int(x)
    err[e] = err.get(e, 0) + 1
codes = sorted(y for _, y in pts)
missing = [c for c in range(codes[0], codes[-1] + 1) if c not in set(codes)]
print(f"{n} conversions read, {bad} jobs failed, serial output differs from the parallel result in {ser}")
print("error against the ideal code (LSB: conversions): " + ", ".join(f"{e:+d}: {err[e]}" for e in sorted(err)))
print(f"fitted line: gain {g:.5f} ({(g - 1) * 100:+.3f} %), offset at mid-scale {g * 512 + o - 512:+.2f} LSB")
print(f"INL after removing gain and offset: {min(inl)[0]:+.2f} LSB at position {min(inl)[1]}, {max(inl)[0]:+.2f} LSB at position {max(inl)[1]}")
print(f"(one sample per code: each value is known to +/-0.5 LSB)")
print(f"output codes that never appeared between {codes[0]} and {codes[-1]}: {len(missing)} {missing[:20]}")
