# AMS Layout of a 10-bit SAR-ADC in ASAP7

Analogue and Mixed-Signal Layout Design of a 10-bit Differential Successive-Approximation Analogue-to-Digital Converter in ASAP7 7-nm predictive FinFET PDK + Verilog.

![Core](docs/img/05_core.png)
![Core-Center](docs/img/06_core_centre.png) 
![Padded chip](docs/img/09_chip.png)

- **Guide:** [docs/README.md](docs/README.md)
- **Build:** `sak-pdk asap7`, then `make all` (IIC-OSIC-TOOLS container). Stops at the first failed check
- **Layouts:** Core: `core/sar_adc.gds`. Chip: `chip/sar_adc_chip.gds`

| Folder | Contents |
|---|---|
| `rtl/` | `sar_adc.v`, `sar_logic.v`, `sar_afe.v` (Analogue Front-end) |
| `tb/` | Logic testbench, Front-end model |
| `scripts/` | Layout, DRC/LVS, Assembly, SPICE |
| `spice/` | Transistor-level testbench |
| `docs/` | Documentation |

ASAP7 is a predictive PDK: the design cannot be manufactured. See [Limitations](docs/README.md#limitations).

**Licence:** Apache-2.0, see [LICENSE](LICENSE).
