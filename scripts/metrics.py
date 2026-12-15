#!/usr/bin/env python3
"""Print the main numbers of the last LibreLane run."""
import glob, json
run = sorted(glob.glob('runs/*/'))[-1]
m = json.load(open(run + 'final/metrics.json'))
keys = ['design__die__bbox', 'design__core__bbox', 'design__instance__count', 'design__instance__count__stdcell',
        'design__instance__count__macros', 'design__instance__area__stdcell', 'design__instance__area__macros',
        'route__wirelength', 'route__drc_errors', 'klayout__drc_error__count', 'timing__setup__ws', 'timing__hold__ws',
        'timing__setup_vio__count', 'timing__hold_vio__count', 'design__max_slew_violation__count',
        'design__max_cap_violation__count', 'power__total', 'design__violations', 'design__disconnected_pin__count']
print('run:', run)
for k in keys:
    for kk in sorted(m):
        if kk == k or kk.startswith(k + '__corner'):
            print(f'{kk:55s} {m[kk]}')
