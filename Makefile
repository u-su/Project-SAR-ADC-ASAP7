# 10-bit SAR ADC on ASAP7 with IIC-OSIC-TOOLS.
# Run "sak-pdk asap7" in this shell first, then "make all". "make help" lists the targets.
KL = klayout -e -rm scripts/kl_view.py
SEED ?= 1

.PHONY: all help sim wave cdac sw macros pnr metrics drc lvs decap chip svg spice spice-mm spice-corners spice-chip ramp shots view view-cdac view-chip clean

all: sim macros pnr drc lvs decap chip svg   ## everything from the RTL to the padded chip; stops at the first failed check

help:           ## list the targets
	@grep -E '^[a-z-]+:.*## ' Makefile | sed 's/:[^#]*## /\t/'

sim:            ## RTL test: 4096 conversions against the ideal ADC, behavioural analog front end
	cd tb && iverilog -g2012 -o tb.vvp tb.v sar_afe_model.v ../rtl/sar_adc.v ../rtl/sar_logic.v && vvp tb.vvp | tee sim.log && grep -q ", 0 errors" sim.log

wave: sim       ## waveforms of the first conversions in GTKWave
	gtkwave tb/tb.vcd tb/tb.gtkw tb/gtkwaverc &

cdac:           ## capacitor arrays cdac9s and cdac9sm: generate, DRC, LVS
	python3 scripts/gen_cdac.py cdac
	scripts/check_macro.sh cdac cdac9s
	scripts/check_macro.sh cdac cdac9sm

sw:             ## switch macros sh_swn, sh_swp, drv_n, drv_p: generate, DRC, LVS
	python3 scripts/gen_sw.py sw
	for m in sh_swp drv_p; do scripts/check_macro.sh sw $$m || exit 1; done
	# an NMOS macro on its own has no substrate tap: ACTIVE.LUP.1 is expected here, and gone in the core
	for m in sh_swn drv_n; do scripts/check_macro.sh sw $$m ACTIVE.LUP.1 || exit 1; done

macros: cdac sw ## all macros of the core

pnr:            ## core: synthesis, placement, routing, extraction, stream-out (LibreLane, run folder runs/build)
	librelane --run-tag build --overwrite config.json

metrics:        ## main numbers of the place-and-route run
	python3 scripts/metrics.py

drc:            ## repair the routed GDS (scripts/fix_core.py), then KLayout DRC of core/sar_adc.gds
	bash scripts/core_drc.sh

lvs:            ## KLayout LVS of the core (needs: drc)
	bash scripts/lvs.sh

decap:          ## decoupling capacitor block: generate, DRC, LVS
	mkdir -p pads
	python3 scripts/gen_decap.py pads
	scripts/check_macro.sh pads decap_mom

chip:           ## pad frame, ESD diodes, rails, decoupling, edge ring, fill around the core; DRC and LVS (needs: lvs, decap)
	mkdir -p chip
	python3 scripts/core_info.py
	python3 scripts/gen_chip.py
	bash scripts/chip_check.sh

svg:            ## vector pictures of the layouts (docs/svg)
	mkdir -p docs/svg
	python3 scripts/gds2svg.py chip/sar_adc_chip.gds docs/svg/sar_adc_chip.svg
	python3 scripts/gds2svg.py chip/sar_adc_chip.gds docs/svg/sar_adc_chip_overview.svg - 2400 cdac9s,cdac9sm,decap_mom
	python3 scripts/gds2svg.py core/sar_adc.gds docs/svg/sar_adc_core.svg
	python3 scripts/gds2svg.py core/sar_adc.gds docs/svg/sar_adc_core_overview.svg - 2400 cdac9s,cdac9sm
	python3 scripts/gds2svg.py cdac/cdac9s.gds docs/svg/cdac9s.svg
	python3 scripts/gds2svg.py pads/decap_mom.gds docs/svg/decap_mom.svg
	for m in sh_swn sh_swp drv_n drv_p; do python3 scripts/gds2svg.py sw/$$m.gds docs/svg/$$m.svg || exit 1; done

spice:          ## transistor level, typical corner: six input pairs over the range (Xyce, one job per pair)
	TAG=pex PEX=1 bash scripts/spice.sh

spice-mm:       ## one mismatch sample (SEED=n), calibrated with the input away from mid-scale
	TAG=mm_$(SEED) MM=1 SEED=$(SEED) NOOP=noop PEX=1 bash scripts/spice.sh 256.5:768.5

spice-corners:  ## slow and fast corners at 125 C and -40 C
	TAG=ss_hot PEX=1 CORNER=ss VDD=0.63 TC=125 bash scripts/spice.sh 255.8:768.2 & \
	TAG=ss_cold PEX=1 CORNER=ss VDD=0.63 TC=-40 NOOP=noop bash scripts/spice.sh 255.8:768.2 & \
	TAG=ff_hot PEX=1 CORNER=ff VDD=0.77 TC=125 bash scripts/spice.sh 255.8:768.2 & \
	TAG=ff_cold PEX=1 CORNER=ff VDD=0.77 TC=-40 NOOP=noop bash scripts/spice.sh 255.8:768.2 & \
	wait

spice-chip:     ## the padded chip: core, ESD diodes, decoupling (needs: chip)
	CHIP=1 PEX=1 TAG=chip bash scripts/spice.sh 146.5:878.5

ramp:           ## all 1024 codes at transistor level (slow, can be stopped and restarted)
	python3 scripts/ramp.py
	python3 scripts/ramp_report.py

shots:          ## pictures of the guide (after make all, in a maximised terminal)
	bash scripts/shots.sh

view:           ## core layout in KLayout
	KL_GDS=core/sar_adc.gds $(KL) &

view-cdac:      ## capacitor array in KLayout
	KL_GDS=cdac/cdac9s.gds $(KL) &

view-chip:      ## complete chip in KLayout
	KL_GDS=chip/sar_adc_chip.gds $(KL) &

clean:          ## remove everything that make all and the simulations produce, including the GDS and SVG files in the repository
	rm -rf runs lvs core chip cdac sw pads docs/svg tb/tb.vvp tb/tb.vcd
	rm -rf spice/pex spice/mm_* spice/ss_* spice/ff_* spice/chip spice/ramp spice/ramp_run
