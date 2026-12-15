#!/bin/bash
# DRC and LVS of the complete chip with the KLayout decks of the PDK.
# The LVS schematic is the chip netlist plus the core netlist of scripts/lvs.sh plus the decoupling block.
K=${PDK_ROOT:-/foss/pdks}/asap7/libs.tech/klayout
C=sar_adc_chip
klayout -b -r $K/drc/asap7.lydrc -rd input=chip/$C.gds -rd topcell=$C -rd report=$PWD/chip/${C}_drc.lyrdb > chip/drc.log 2>&1
echo "== $C DRC"
python3 scripts/drc_summary.py chip/${C}_drc.lyrdb || fail=1
cat chip/$C.cdl lvs/sar_adc_lvs.cdl pads/decap_mom.cdl > chip/${C}_lvs.cdl
echo "== $C LVS"
klayout -b -r $K/lvs/asap7.lvs -rd input=chip/$C.gds -rd topcell=$C -rd schematic=$PWD/chip/${C}_lvs.cdl -rd report=$PWD/chip/$C.lvsdb 2>&1 | tee chip/lvs.log | tail -2
grep -q "Netlists match" chip/lvs.log || fail=1
exit ${fail:-0}    # fails on a DRC violation or an LVS mismatch
