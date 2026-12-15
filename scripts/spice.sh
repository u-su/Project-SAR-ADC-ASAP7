#!/bin/bash
# Transistor-level simulation of the routed netlist with Xyce.
# Every job runs the offset calibration and two conversions. The inputs are given as positions on the code axis:
# 146.5 is the middle of code 146, 511.8 lies 0.2 LSB below the edge to code 512.
# The differential input is (c / 512 - 1) * VDD around the common mode CM. It steps from c1 to c2
# while the first result conversion is running, so that result also checks that the top plates hold.
# usage: [CHIP=1] [PEX=1] [MM=1 SEED=n] [CORNER=tt|ss|ff] [VDD=0.7] [VREF=...] [TC=25] [CM=VDD/2] [NOOP=noop] [TAG=dir]
#        scripts/spice.sh [c1:c2 ...]
#   one Xyce job per pair, run in parallel; results in spice/<TAG>/result_<c1>.txt
#   PEX=1      adds the wire capacitances of the OpenRCX SPEF (ground and coupling, no resistance)
#   MM=1       threshold mismatch on every transistor (model parameter mm); SEED=n selects the sample
#   VREF       DAC reference, default VDD + 0.66 %: this cancels the gain error of the layout
#   TC=temp    temperature in C (not TEMP: Open MPI uses that variable as its scratch directory)
#   NOOP=noop  skips the DC operating point (needed at -40 C and with mismatch, where it does not converge)
#   TAG=name   work directory spice/<name>, so that several corners can run side by side
set -e
[ $# -eq 0 ] && set -- 0.5:1023.5 16.5:1007.5 127.5:895.5 255.8:768.2 383.8:640.2 511.8:512.2
export VDD=${VDD:-0.7}
VREF=${VREF:-$(python3 -c "print(round($VDD * 1.0066, 5))")}; CORNER=${CORNER:-tt}; TC=${TC:-25}
CM=${CM:-$(python3 -c "print($VDD / 2)")}
R=$(ls -td runs/*/ | head -1)
PDKDIR=${PDK_ROOT:-/foss/pdks}/asap7
CDL=$PDKDIR/libs.ref/asap7sc7p5t/cdl/asap7sc7p5t_28_R.cdl
SW="sw/sh_swn.cdl sw/sh_swp.cdl sw/drv_n.cdl sw/drv_p.cdl"
# CHIP=1 simulates the padded chip instead of the core: core + ESD diodes + decoupling blocks
D=spice/${TAG:-full}; [ -n "$CHIP" ] && D=spice/${TAG:-chip}
mkdir -p $D
rm -f $D/tb_* $D/result_*
cat > $D/write_cdl.tcl <<EOF
read_db $R/final/odb/sar_adc.odb
write_cdl -masters {$CDL cdac/cdac9s.cdl cdac/cdac9sm.cdl $SW} $D/sar_adc.cdl
EOF
openroad -exit -no_init $D/write_cdl.tcl > $D/write_cdl.log 2>&1
# The FinFETs are subcircuits of the model library (M... becomes XM...),
# escaped names lose the backslash and bus bits a[3] become a_3.
FIX='s/\\//g; s/\[\([0-9]*\)\]/_\1/g'
# Xyce ignores the multiplier m on these FinFET subcircuits:
# 'nfin=3 m=16' is rewritten to 'nfin={3*16}'.
sed -e 's/^[Mm]/XM/' -e 's/nfin=\([0-9]*\) m=\([0-9]*\)/nfin={\1*\2}/' "$CDL" $SW > $D/cells.spice
sed "$FIX" cdac/cdac9s.cdl cdac/cdac9sm.cdl >> $D/cells.spice
# MM=1 switches on the threshold mismatch of the model library for every transistor (SEED selects the sample)
[ -n "$MM" ] && sed -i "s/ nfin=\([^ ]*\)/ nfin=\1 mm=1/" $D/cells.spice
sed "$FIX" $D/sar_adc.cdl > $D/sar_adc.spice
[ -n "$PEX" ] && python3 scripts/spef2spice.py $R/final/spef/sar_adc..spef $D/sar_adc.spice sar_adc | tee $D/pex.txt
PINS=$(python3 scripts/pins.py $D/sar_adc.spice sar_adc)
TOPN=sar_adc; PRE=xadc; DPRE=
# agauss() only varies inside a Xyce sampling analysis: one sample per run, selected by SEED
SAMP1="*"; SAMP2="*"
[ -n "$MM" ] && SAMP1=".sampling useExpr=true" && SAMP2=".options samples numsamples=1 seed=${SEED:-1}"
if [ -n "$CHIP" ]; then
    sed "$FIX" chip/sar_adc_chip.cdl pads/decap_mom.cdl >> $D/sar_adc.spice
    PINS=$(python3 scripts/pins.py $D/sar_adc.spice sar_adc_chip)
    TOPN=sar_adc_chip; PRE=xadc:xcore; DPRE=xadc:
fi
cd $D
for p in "$@"; do
    c1=${p%:*}; c2=${p#*:}
    V=$(python3 -c "
v, cm = $VDD, $CM
for c in ($c1, $c2):
    d = (c / 512 - 1) * v
    print('%.6f %.6f' % (cm + d / 2, cm - d / 2), end=' ')")
    set -- $V
    sed "s|@PDKDIR@|$PDKDIR|; s/@VP1@/$1/g; s/@VN1@/$2/g; s/@VP2@/$3/g; s/@VN2@/$4/g; s/@CORNER@/$CORNER/g; s/@VDD@/$VDD/g; s/@TC@/$TC/g; s/@NOOP@/$NOOP/; s/@SAMP1@/$SAMP1/; s/@SAMP2@/$SAMP2/; s/@VREF@/$VREF/g; s/@PINS@/$PINS/; s/@TOP@/$TOPN/; s/@PRE@/$PRE/g; s/@DPRE@/$DPRE/g" ../tb_full.cir > tb_$c1.cir
    ( Xyce ${SEED:+-randseed $SEED} tb_$c1.cir > tb_$c1.log 2>&1; python3 ../../scripts/decode.py tb_$c1.cir.csv $c1 $c2 > result_$c1.txt 2>&1 ) &
done
wait
echo "${TAG:-default}: corner $CORNER, VDD $VDD V, vref $VREF V, $TC C, common mode $CM V${PEX:+, with wire capacitance}"
cat result_*.txt
