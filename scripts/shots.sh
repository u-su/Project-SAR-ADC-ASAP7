#!/bin/bash
# Takes the pictures of docs/README.md. Run it in a maximised terminal of the container desktop,
# after "make all":
#   bash scripts/shots.sh
cd "$(dirname "$0")/.."
mkdir -p docs/img
k() {  # k <name> <gds> [box] [seconds]: open a layout in KLayout, take the picture, close it
  KL_GDS=$2 KL_BOX=$3 klayout -e -rm scripts/kl_view.py > /dev/null 2>&1 &
  scripts/shot.sh $1 ${4:-15}; pkill -9 -f 'klayout -e'; sleep 1
}
gtkwave tb/tb.vcd tb/tb.gtkw tb/gtkwaverc > /dev/null 2>&1 &
scripts/shot.sh 01_wave 8; pkill gtkwave; sleep 1
k 02_cdac cdac/cdac9s.gds
k 03_cdac_corner cdac/cdac9s.gds 0,0,5.76,3.6
k 04_switch sw/sh_swp.gds
k 05_core core/sar_adc.gds
k 06_core_centre core/sar_adc.gds 21.5,1,35.5,9.75
k 07_core_logic core/sar_adc.gds 1,0.3,17,10.3
k 08_core_pins core/sar_adc.gds 9,-0.4,21,7.1
k 09_chip chip/sar_adc_chip.gds "" 25
k 10_chip_pads chip/sar_adc_chip.gds 50,4,166,76.5 25
k 11_chip_esd chip/sar_adc_chip.gds 79.2,50.9,83.2,53.4 25
k 12_chip_core chip/sar_adc_chip.gds 90,80,190,142.5 25
k 13_chip_corner chip/sar_adc_chip.gds 0,0,96,60 25
clear; echo "pictures done"
