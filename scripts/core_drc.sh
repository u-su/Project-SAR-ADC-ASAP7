#!/bin/bash
# KLayout DRC of the repaired core layout (core/sar_adc.gds), result per rule. Fails on any violation.
K=${PDK_ROOT:-/foss/pdks}/asap7/libs.tech/klayout
python3 scripts/fix_core.py || exit 1
klayout -b -r $K/drc/asap7.lydrc -rd input=core/sar_adc.gds -rd topcell=sar_adc -rd report=$PWD/core/sar_adc_drc.lyrdb > core/drc.log 2>&1
python3 scripts/drc_summary.py core/sar_adc_drc.lyrdb
