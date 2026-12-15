#!/bin/bash
# DRC and LVS of one generated macro with the KLayout decks of the PDK. Fails if either does.
# usage: scripts/check_macro.sh <directory> <cell> [RULE,RULE]
# The optional list names DRC rules that are expected to fire on this cell on its own.
K=${PDK_ROOT:-/foss/pdks}/asap7/libs.tech/klayout
cd "$1"
klayout -b -r $K/drc/asap7.lydrc -rd input=$2.gds -rd topcell=$2 -rd report=$2_drc.lyrdb > $2_drc.log 2>&1
echo "== $2 DRC"
python3 "$OLDPWD/scripts/drc_summary.py" $2_drc.lyrdb $3 || fail=1
echo "== $2 LVS"
klayout -b -r $K/lvs/asap7.lvs -rd input=$2.gds -rd topcell=$2 -rd schematic=$PWD/$2.cdl -rd report=$PWD/$2.lvsdb 2>&1 | tee $2_lvs.log | tail -1
grep -q "Netlists match" $2_lvs.log || fail=1
exit ${fail:-0}
