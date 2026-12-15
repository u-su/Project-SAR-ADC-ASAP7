# AMS Layout of a 10-bit SAR-ADC in ASAP7

Verilog to padded chip in the ASAP7 7-nm predictive FinFET PDK, using IIC-OSIC-TOOLS. One `make` target per step.

**Quick start** (inside the IIC-OSIC-TOOLS container):

```
sak-pdk asap7
cd /foss/designs/
git clone https://github.com/u-su/Project-SAR-ADC-ASAP7
cd Project-SAR-ADC-ASAP7
make all
```

![Chip: 276 x 276 um, 10 pads, core in the middle](img/09_chip.png)

*Chip: 276 x 276 um, 10 pads, core in the middle*

## Specification

| | |
|---|---|
| Converter | 10-bit SAR, differential inputs `vinp` / `vinn`, common mode VDD/2 |
| Supply | 0.7 V (ASAP7 nominal) |
| Output code | floor((vinp - vinn + VDD) / (2 VDD) * 1024); 1 LSB = 1.37 mV differential |
| Sampling | Top-plate, on two capacitor arrays of 740 fF each |
| Capacitors | 2 x 512 PDK MOM units (`cmom_m4m7`, 1.4455 fF) |
| Switching | Split-capacitor, constant comparator common mode |
| Reference | Pin `vref` = VDD + 0.66 % (0.7046 V). Cancels the layout gain error at the typical corner |
| Comparator | Dynamic, standard cells, hand-placed |
| Offset calibration | First conversion after reset. Stored offset (up to +/-127 LSB) is subtracted from every later result |
| Speed | 13 clock cycles per conversion: 260 ns at 50 MHz. Up to 3.85 MS/s back to back (logic simulation only) |
| Output | `data[9:0]` and `eoc` in the core. `dout`: serial, MSB first, starting with `eoc` |
| Core | 57.24 x 21.6 um |
| Chip | 276 x 276 um, 10 pads: `vinp vinn vref clk rst_n start eoc dout VDD VSS`. 18 ESD diodes, 3 pF decoupling |

## Interface

| Pin | Direction | Function |
|---|---|---|
| `vinp`, `vinn` | Analogue in | Differential input, 0 to VDD each, common mode VDD/2 |
| `vref` | Analogue in | DAC reference, 0.7046 V at VDD = 0.7 V |
| `clk` | In | Clock, 50 MHz (20 ns period used for timing closure) |
| `rst_n` | In | Synchronous reset, active low. Clears the stored offset |
| `start` | In | Starts a conversion. Sampled only while the converter is idle |
| `eoc` | Out | End of conversion. High from the last decision until the next `start` is taken |
| `dout` | Out | Result, serial, MSB first. Bit 9 in the cycle in which `eoc` rises, then one bit per cycle |
| `VDD`, `VSS` | Supply | 0.7 V, shared by logic and analogue |

`data[9:0]` (parallel result, valid while `eoc` = 1) exists in the core only. It has no pads.

Sequence:

1. Release `rst_n`.
2. First `start`: offset calibration, 15 clock cycles. No `eoc`, no result. Apply valid inputs: the top plates are shorted at the input common mode.
3. Every later `start`: one conversion, 13 clock cycles. Read `dout` for 10 cycles from the rising edge of `eoc`.

Hold `start` high until the converter takes it. A pulse that arrives during a conversion is ignored. The inputs are sampled while the converter is idle and held from the clock edge that takes `start`.

## Requirements

- IIC-OSIC-TOOLS container, release 2026.11
- This repository inside `/foss/designs`


| Tool | Used for | Version |
|---|---|---|
| LibreLane | Synthesis, place and route flow | 3.1.0.dev6 |
| OpenROAD | Placement, routing, extraction, timing | 26Q4-2518-g7b26270095 |
| Yosys | Synthesis | 0.71 |
| KLayout | Layout generation, DRC, LVS, viewing | 0.30.14 |
| Icarus Verilog | Logic simulation | 14.0 (devel) |
| GTKWave | Waveforms | 4.0.0-prealpha |
| Xyce | Transistor-level simulation | 7.10 |


## Operation

### Sampling

- Idle: `vinp` on top plate `vp` of one array, `vinn` on top plate `vn` of the other.
- On the clock edge that takes `start`, the input switches open. Both voltages are held on the arrays.
- No separate sample-and-hold capacitor.

### Split capacitors

- 512 units per array. Every weight 2^k is split in two halves: `A[k]` rests at the reference, `Z[k]` at ground.
- After a decision, the higher side switches an `A` half down and the other side switches the matching `Z` half up.
- The top-plate difference shrinks by VDD * 2^k / 512. The mean stays where the inputs put it.
- Same comparator common mode in every decision, so the same offset for every code.

### Decisions

- 10 decisions, MSB first, one per clock cycle. Capacitors settle while the clock is high, the comparator decides while it is low.
- 13 cycles per conversion: 2 sampling, 10 decisions, 1 return to rest.

### Offset calibration

- Small standard cells: mismatch can give the comparator an offset of many LSB.
- First conversion after reset: inputs sampled as usual, input switches open, top plates connected to each other for one cycle.
- Both plates at the common mode, no difference: the conversion returns 512 + offset.
- The logic stores the offset, limited to +/-127 LSB, and subtracts it from every later result. Results are clipped to 0 ... 1023.
- No `eoc` for the calibration conversion. Calibration runs once per reset.

### Reference

- Bottom plates switch between `vref` and ground through FinFET switch macros. DAC charge comes from `vref`, not from the logic supply.
- Top-plate parasitics make every DAC step slightly small. `vref` at VDD + 0.66 % compensates at the typical corner ([Step 9](#step-9-transistor-level-simulation)).

### Blocks

- `sar_logic.v` (synthesised): state machine, bottom-plate controls `ap zp an zn`, offset register with subtraction and clipping, serial output register. Sampling controls: `samp` (vp from vinp), `sampn` (vn from vinn), `sampc` (vp connected to vn).
- `sar_afe.v` (cell by cell, not changed by the flow):
  - 34 bottom-plate drivers: inverter + `drv_p` to `vref` + `drv_n` to a local ground
  - 6 switch macros `sh_swn` / `sh_swp`: 2 sampling switches and 1 calibration switch, each NMOS + PMOS
  - Capacitor arrays `cdac9sm` (left), `cdac9s` (right)
  - Comparator: two cross-coupled NOR3x2 gates with inverters, NAND2 latch

## Step 1: Logic simulation

```
make sim
make wave
```

`make sim`: 4096 conversions against the ideal code, with a 3 LSB comparator offset in the front-end model. Fails on any error.

![First conversions in GTKWave](img/01_wave.png)

*First conversions in GTKWave: calibration, then normal conversions*



## Step 2: Capacitor arrays

```
make cdac
```

Generates `cdac9s` and its mirror image `cdac9sm`, then runs DRC and LVS on both. Fails on a violation or a mismatch.

Construction:

- 32 columns x 16 rows of 0.64 x 0.64 um units, 0.72 um pitch, plates on M4 to M7.
- Outer M7 fingers of a unit are its two plates. Two vertical rails per column: common top plate, bottom-plate group.
- Groups spread over the array to average gradients. Smallest groups share the first column.
- All pins on M7 at the bottom edge. Nothing on M8 or M9 above the capacitors (forbidden by the deck).

![cdac9s: 512 unit capacitors](img/02_cdac.png)

*cdac9s: 512 unit capacitors*

![cdac9s, lower left corner: M7 trunks and M6 buses collecting the column rails](img/03_cdac_corner.png)

*cdac9s, lower left corner: M7 trunks and M6 buses collecting the column rails*

## Step 3: Switch macros

```
make sw
```

No transmission gate with a layout in the standard-cell library. Switches are single PDK FinFETs (RVT, 3 fins per finger), drawn by the PDK generator, wrapped as one-row macros:

| Macro | Device | Used as |
|---|---|---|
| `sh_swn` | NMOS, 8 fingers | NMOS half of the 2 sampling switches and the calibration switch |
| `sh_swp` | PMOS, 8 fingers, n-well tap | PMOS half of the same 3 switches |
| `drv_n` | NMOS, 2 fingers | Bottom plate to ground (34 instances) |
| `drv_p` | PMOS, 4 fingers, n-well tap | Bottom plate to `vref` (34 instances) |


DRC and LVS of all four. The NMOS macros have no substrate tap, so `ACTIVE.LUP.1` fires on them alone and is accepted there. In the core the standard-cell tap cells provide it.

![sh_swp: eight fingers and the n-well tap](img/04_switch.png)

*sh_swp: eight fingers and the n-well tap*


## Step 4: Place and route

```
make pnr
make metrics
```

Settings in `config.json` and the files it refers to:

| Setting | Why |
|---|---|
| `DIE_AREA` 57.24 x 21.6 um, `CORE_AREA` 1.08 um inside | Two arrays side by side, 3 um gap, standard cells in a strip below |
| `MACROS`: arrays at x = 1.200 and 30.080 um | Macro origins are rounded to 5 nm. These values keep the M7 pins of both arrays on their 64 nm routing tracks |
| 74 switch macros in the gap between the arrays | Drivers next to the array pins they drive. Sampling and calibration switches next to the top-plate pins |
| `FP_MACRO_HORIZONTAL_HALO` 1.6 | No standard-cell rows in the gap, where the power grid could not reach them |
| `MANUAL_GLOBAL_PLACEMENTS` for the 7 comparator cells | Comparator halves side by side: similar wiring on their internal nodes |
| `RSZ_DONT_TOUCH_RX` on `vinp`, `vinn`, `vref`, `u_afe.*` | No buffering or resizing in the analogue part |
| `EXTRA_EXCLUDED_CELLS`: `DFFHQ*`, `AO211x2*`, `AOI211x1*`, `TIE*` | These cells fail the KLayout deck inside the cell. Synthesis maps to the clean `DFFLQx4`. The constant 0 of the analogue part comes from a flip-flop cleared by `rst_n` |
| `FP_TRACKS_INFO` (`tracks.info`): every other M4 and M5 track | The deck requires wires on neighbouring M4/M5 tracks to overlap by at least 44 nm or not at all. The router does not know this rule |
| `PDN_VWIDTH` 0.024, `PDN_VPITCH` 2.7 | Power straps exactly as wide as the vias the deck allows on them |
| `PDN_OBSTRUCTIONS` on M5 and M6 over the arrays | No power straps over the capacitors |
| `PDN_CFG` (`pdn_cfg.tcl`) | Stock grid without the macro grid: the macros have no supply pins |
| `PNR_SDC_FILE` (`pnr.sdc`) | Selects OpenROAD's diamond-search legaliser. The default negotiation legaliser of this version does not converge on this floorplan |
| `OpenROAD.CTS` disabled | The clock tree step fails on this design in this version. Timing closes without a tree (one clock inverter per flip-flop, covered by the timing analysis) |
| `IO_PIN_ORDER_CFG` (`pin_order.cfg`) | All pins on the south edge, in pad-frame order |

## Step 5: DRC of the core

```
make drc
```

`scripts/fix_core.py` repairs the routed GDS for deck rules the router does not model and writes `core/sar_adc.gds`. The PDK KLayout deck then runs on it. Fails on any violation.

## Step 6: LVS of the core

```
make lvs
python3 scripts/check_analog_nets.py
```

`make lvs`: routed netlist against the devices extracted from `core/sar_adc.gds`. Fails on a mismatch. `check_analog_nets.py` lists what is connected to the analogue nets: only the macros and the cells of `sar_afe.v`.

![Core: two capacitor arrays, switch macros in the gap, logic below](img/05_core.png)

*Core: two capacitor arrays, switch macros in the gap, logic below*

![Centre of the core: driver and switch macros in the gap, comparator below](img/06_core_centre.png)

*Centre of the core: driver and switch macros in the gap, comparator below*

![Standard-cell strip](img/07_core_logic.png)

*Standard-cell strip*

![Pins on the south edge](img/08_core_pins.png)

*Pins on the south edge*

## Step 7: Chip

```
make decap
make chip
```

Decoupling block, then the pad frame around the core, with DRC and LVS of the whole chip. Fails on a violation or a mismatch.

![Complete chip](img/09_chip.png)

*Complete chip*

![Two south pads with their diodes and the supply rings](img/10_chip_pads.png)

*Two south pads with their diodes and the supply rings*

![ESD diode pair: pad wire on the left, rail connection on the right](img/11_chip_esd.png)

*ESD diode pair: pad wire on the left, rail connection on the right*

![Core and the two decoupling blocks](img/12_chip_core.png)

*Core and the two decoupling blocks*

![Chip corner: edge ring, rings and fill](img/13_chip_corner.png)

*Chip corner: edge ring, rings and fill*

## Step 8: Vector drawings

`make all` ends with `make svg`: layout drawings in KLayout's ASAP7 colours, written to `docs/svg`. One CSS class per layer.

| File | Contents |
|---|---|
| `sar_adc_chip.svg` | Complete chip, every shape |
| `sar_adc_chip_overview.svg` | Complete chip, capacitor arrays and decoupling blocks as boxes |
| `sar_adc_core.svg`, `sar_adc_core_overview.svg` | Core, same two forms |
| `cdac9s.svg`, `decap_mom.svg` | Capacitor macros |
| `sh_swn.svg`, `sh_swp.svg`, `drv_n.svg`, `drv_p.svg` | Switch macros |

Use the overview files in documents. The full files are large: the capacitor arrays hold most of the shapes. `sar_adc_chip.svg`, `sar_adc_core.svg`, `cdac9s.svg` and `decap_mom.svg` are not in the repository; `make svg` writes them.

## Step 9: Transistor-level simulation

Xyce, routed layout, transistor by transistor. Needs the finished build (`make all`).

```
make spice & make spice-mm & make spice-corners & make spice-chip & wait
```

`scripts/spice.sh`, per job:

1. OpenROAD writes the netlist of the routed database. Standard cells, switch macros and capacitor arrays are filled in from their CDL files and the PDK FinFET models.
2. `scripts/spef2spice.py` adds the extracted wire capacitances (`PEX=1`): one capacitor to ground per net, one per pair of coupled nets.
3. `spice/tb_full.cir`: reset, calibration, two conversions. Inputs through 1 kOhm source resistors. They change mid-way through the first result conversion, so that result also checks that the held samples hold.
4. `scripts/decode.py`: reads the parallel result after each `eoc` and the serial word from `dout`. Compares both with the ideal code.

Inputs are positions on the code axis: position p is the differential input (p - 512) x 1 LSB. 255.8 is 0.2 LSB below the edge between codes 255 and 256, and should read 255. Results: `spice/<target>/result_*.txt`. The files behind the tables below are in the repository.

| Target | Checks |
|---|---|
| `make spice` | 6 jobs. Typical corner, 0.7 V, 25 C: 12 conversions over the range, including both ends and both sides of mid-scale |
| `make spice-mm` | 1 job. Random threshold mismatch on every transistor (model parameter `mm`, `SEED=n` picks the sample). Input away from mid-scale during calibration |
| `make spice-corners` | 4 jobs. Slow devices at 0.63 V and fast devices at 0.77 V, each at 125 C and -40 C |
| `make spice-chip` | 1 job. Complete chip netlist: core, pads with ESD diodes, decoupling |

Simulator settings:

- `.options linsol type=klu`: keeps Xyce on its direct solver. Above 10000 unknowns it would change to an iterative one that does not converge on this circuit.
- `NOOP=noop` (corner and mismatch targets): starts the transient without a DC operating point.

### Results

**Typical corner** (`make spice`, 0.7 V, 25 C). Error against the ideal code floor(position):

| Position | 0.5 | 16.5 | 127.5 | 255.8 | 383.8 | 511.8 | 512.2 | 640.2 | 768.2 | 895.5 | 1007.5 | 1023.5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Code | 1 | 16 | 127 | 256 | 384 | 512 | 512 | 640 | 768 | 895 | 1007 | 1023 |
| Error (LSB) | +1 | 0 | 0 | +1 | +1 | +1 | 0 | 0 | 0 | 0 | 0 | 0 |

All twelve within 1 LSB. The +1 results are 0.2 LSB below a code edge or at the bottom end of the range: consistent with an offset of a few tenths of an LSB remaining after calibration.

**Mismatch** (`make spice-mm`, sample 1): positions 256.5 and 768.5 read 256 and 768, exact. The removed offset is not reported.

**Corners** (`make spice-corners`, positions 255.8 and 768.2, ideal 255 and 768):

| Corner | Code at 255.8 | Code at 768.2 |
|---|---|---|
| Slow, 0.63 V, 125 C | 257 | 768 |
| Slow, 0.63 V, -40 C | 256 | 767 |
| Fast, 0.77 V, 125 C | 256 | 769 |
| Fast, 0.77 V, -40 C | 255 | 768 |

In every corner `vref` = VDD x 1.0066. Seven of eight within 1 LSB. Slow, hot corner: 257 at position 255.8, two codes above ideal (1.2 LSB from the input position). Two positions cannot separate an offset from a gain error, so the cause is not established. The 0.66 % gain trim was set at the typical corner.

**Complete chip** (`make spice-chip`): positions 146.5 and 878.5 read 146 and 878, exact.

Serial word on `dout` equals the parallel result in every conversion.

Waveforms: open a job's CSV file (for example `spice/pex/tb_255.8.cir.csv`) in any plotting tool. `v(xadc:u_afe.vp)` and `v(xadc:u_afe.vn)`: the two top plates approaching each other during every conversion.

## Summary

| Check | Result |
|---|---|
| Logic simulation | 4096 conversions with a 3 LSB model offset, 0 errors |
| Capacitor arrays, switch macros, decoupling block | DRC clean (NMOS switch macros: the expected latch-up marker when checked on their own), LVS match |
| Core | 57.24 x 21.6 um, DRC 0 violations, LVS match |
| Timing | 5.91 ns worst setup slack, 28 ps worst hold slack, no violations |
| Chip | 276 x 276 um, 10 pads, DRC 0 violations, LVS match |
| Transistor level, typical corner | 12 conversions over the range, all within 1 LSB |
| Transistor level, mismatch sample | Exact at both positions after calibration |
| Transistor level, corners | 7 of 8 within 1 LSB. Slow, hot corner 2 codes high at one position |
| Transistor level, complete chip | Exact at both positions |
| Serial output | Equal to the parallel result in every conversion |

## Limitations

- Predictive PDK: not manufacturable. The DRC deck has no density, antenna or bond-pad rules.
- Verification covers 12 input positions at the typical corner, 2 per slow/fast corner, and 1 mismatch sample. No INL, DNL, noise or dynamic (SNDR, ENOB) figures.
- The slow, hot corner is 2 codes high at one position. The cause is not established.
- The `vref` trim of +0.66 % is set for the typical corner and needs an external reference above VDD.
- The back-to-back rate of 13 cycles per conversion (2 cycles of sampling) is checked in logic simulation only. The transistor-level runs space conversions 14 cycles apart.
- Simulation capacitors are ideal and perfectly matched. Wire resistance, noise and the inside of the capacitor macros are not extracted.
- The mismatch figure is an assumption of the model library (ASAP7 has no variability data).
- Offset is measured once, after reset, with valid inputs applied. Range +/-127 LSB. A large offset costs that many codes at one end of the range. Drift after calibration is not corrected.
- No clock tree. Pads are PDK pad plates with simple diodes, not a full I/O library. One supply for logic and analogue.
- `fix_core.py` repairs the GDS after routing. The routed database in `runs/build` does not contain those repairs.

## Rebuild

```
make clean
make all
```

`make clean` also deletes the GDS, SVG and result files that are in the repository; `make all` writes them again. The shipped macro GDS files are for viewing: the build regenerates them together with their LEF and CDL.


## Files

| File | Contents |
|---|---|
| `rtl/sar_logic.v` | State machine, capacitor control, calibration, output registers |
| `rtl/sar_afe.v` | Analogue Front-end, cell by cell |
| `rtl/sar_adc.v`, `rtl/macros_bb.v` | Top level, macro black boxes |
| `tb/tb.v`, `tb/sar_afe_model.v`, `tb/tb.gtkw` | Logic testbench, behavioural front-end model, GTKWave layout |
| `scripts/gen_cdac.py`, `scripts/gen_sw.py`, `scripts/gen_decap.py` | Macro generators |
| `scripts/check_macro.sh`, `scripts/drc_summary.py` | Macro DRC and LVS, DRC summary per rule |
| `scripts/fix_core.py`, `scripts/core_drc.sh`, `scripts/lvs.sh` | Core repair, DRC, LVS |
| `scripts/metrics.py`, `scripts/check_analog_nets.py` | Place-and-route numbers, analogue net check |
| `scripts/core_info.py`, `scripts/gen_chip.py`, `scripts/chiplib.py`, `scripts/chip_check.sh` | Chip assembly and checks |
| `scripts/spice.sh`, `scripts/spef2spice.py`, `scripts/pins.py`, `scripts/decode.py`, `spice/tb_full.cir` | Transistor-level simulation |
| `scripts/ramp.py`, `scripts/ramp_report.py` | Full-range ramp at transistor level |
| `scripts/gds2svg.py`, `scripts/kl_view.py`, `scripts/shot.sh`, `scripts/shots.sh` | Drawings, viewer, screenshots |
