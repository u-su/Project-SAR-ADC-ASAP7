#!/bin/bash
# LVS of the final layout with the KLayout deck of the PDK.
# The schematic is the CDL that OpenROAD writes from the routed database, plus the
# cell library CDL and the CDL of the capacitor arrays and the switch macros.
set -e
R=$(ls -td runs/*/ | head -1)
PDKDIR=${PDK_ROOT:-/foss/pdks}/asap7
CDL=$PDKDIR/libs.ref/asap7sc7p5t/cdl/asap7sc7p5t_28_R.cdl
mkdir -p lvs
cat > lvs/write_cdl.tcl <<EOF
read_db $R/final/odb/sar_adc.odb
write_cdl -include_fillers -masters {$CDL cdac/cdac9s.cdl cdac/cdac9sm.cdl sw/sh_swn.cdl sw/sh_swp.cdl sw/drv_n.cdl sw/drv_p.cdl} lvs/sar_adc.cdl
EOF
openroad -exit -no_init lvs/write_cdl.tcl > lvs/write_cdl.log 2>&1
cat lvs/sar_adc.cdl "$CDL" cdac/cdac9s.cdl cdac/cdac9sm.cdl sw/sh_swn.cdl sw/sh_swp.cdl sw/drv_n.cdl sw/drv_p.cdl > lvs/sar_adc_lvs.cdl
klayout -b -r $PDKDIR/libs.tech/klayout/lvs/asap7.lvs -rd input=core/sar_adc.gds \
    -rd topcell=sar_adc -rd schematic=$PWD/lvs/sar_adc_lvs.cdl -rd report=$PWD/lvs/sar_adc.lvsdb 2>&1 | tee lvs/lvs.log | tail -5
grep -q "Netlists match" lvs/lvs.log    # the exit status: fails unless the netlists match
