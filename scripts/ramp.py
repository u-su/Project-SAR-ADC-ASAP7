#!/usr/bin/env python3
"""Transistor-level ramp over all 1024 codes with wire capacitance (Xyce, about 40 hours on 12 cores).
Every job converts the middle of one code k and then the middle of its mirror code 1023 - k.
Results are appended to spice/ramp/results.txt after every batch, so the run can be stopped
and started again: finished codes are skipped.
usage: [JOBS=12] [VREF=...] [CORNER=...] python3 scripts/ramp.py [first job] [last job]     (jobs 0 ... 511)
Report: python3 scripts/ramp_report.py"""
import os, re, subprocess, sys, time
J = int(os.environ.get("JOBS", "12"))
out = "spice/ramp/results.txt"
os.makedirs("spice/ramp", exist_ok=True)
done = set(l.split()[0] for l in open(out)) if os.path.exists(out) else set()
k0 = int(sys.argv[1]) if len(sys.argv) > 1 else 0
k1 = int(sys.argv[2]) if len(sys.argv) > 2 else 511
todo = [(k + 0.5, 1023 - k + 0.5) for k in range(k0, k1 + 1) if str(k + 0.5) not in done]
# bit-reversed order: the codes done so far are always spread evenly over the range
todo.sort(key=lambda p: int(format(int(p[0]), "09b")[::-1], 2))
for i in range(0, len(todo), J):
    batch = todo[i:i + J]
    t0 = time.time()
    env = dict(os.environ, TAG="ramp_run", PEX="1")
    subprocess.run(["bash", "scripts/spice.sh"] + [f"{a}:{b}" for a, b in batch], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(out, "a") as f:
        for a, b in batch:
            try:
                codes = re.findall(r"code (\d+), serial (\d+)", open(f"spice/ramp_run/result_{a}.txt").read())
            except OSError:
                codes = []
            f.write(f"{a} {b} " + (" ".join(c for cs in codes for c in cs) if len(codes) == 2 else "failed") + "\n")
    print(f"{len(done) + i + len(batch)} of 512 jobs, last batch {time.time() - t0:.0f} s", flush=True)
