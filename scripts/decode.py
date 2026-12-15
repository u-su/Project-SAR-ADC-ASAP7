#!/usr/bin/env python3
"""Read the output codes of the two conversions from a Xyce CSV of spice/tb_full.cir.
A conversion ends with the rising edge of eoc. The parallel result is read from data[9:0]
just after that edge, the serial result from dout: bit 9 in the cycle in which eoc rises,
then one bit per clock cycle. The first conversion after reset is the offset calibration and raises no eoc.
The sampling error is the held top-plate difference minus the applied differential input.
usage: [VDD=0.7] decode.py <csv> <c1> <c2>      c = position on the code axis"""
import csv, os, sys
VDD = float(os.environ.get("VDD", "0.7"))
TH = VDD / 2
rows = list(csv.reader(open(sys.argv[1])))
c = [float(sys.argv[2]), float(sys.argv[3])]
head = [h.strip().upper() for h in rows[0]]
data = [[float(x) for x in r] for r in rows[1:] if len(r) == len(head)]
def at(t):
    return min(data, key=lambda r: abs(r[0] - t))
col = {h: i for i, h in enumerate(head)}
vp = next(i for i, h in enumerate(head) if h.endswith("U_AFE.VP)"))
vn = next(i for i, h in enumerate(head) if h.endswith("U_AFE.VN)"))
bit = [next(i for i, h in enumerate(head) if h.endswith(f"DATA_{b})")) for b in range(10)]
eoc, dout = col["V(EOC)"], col["V(DOUT)"]
ends = [r[0] for p, r in zip(data, data[1:]) if r[0] > 60e-9 and p[eoc] < TH <= r[eoc]]
out = [f"input at code position {c[0]}, then {c[1]} from 470 ns; simulated to {data[-1][0] * 1e9:.0f} ns, {len(ends)} conversions"]
for n, te in enumerate(ends[:2]):
    r = at(te + 8e-9)
    code = sum((r[bit[b]] > TH) << b for b in range(10))
    ser = sum((at(te + 5e-9 + 20e-9 * (9 - b))[dout] > TH) << b for b in range(10))
    ideal = int(c[n])
    vd = (c[n] / 512 - 1) * VDD
    h, f = at(te - 190e-9), at(te - 2e-9)          # 10 ns after the hold edge, and at the last decision
    out.append(f"  conversion {n + 1}: code {code}, serial {ser}, ideal {ideal} (error {code - ideal:+d} LSB), eoc at {te * 1e9:.0f} ns, "
               f"input {vd * 1e3:+.2f} mV, sampling error {((h[vp] - h[vn]) - vd) * 1e3:+.3f} mV, final top plates {f[vp] * 1e3:.0f} / {f[vn] * 1e3:.0f} mV")
print("\n".join(out))
