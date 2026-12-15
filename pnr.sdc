# Constraints for place and route: the stock LibreLane constraints, plus one tool setting.
source $::env(SCRIPTS_DIR)/base.sdc

# OpenROAD 26Q4 legalises with its new negotiation legaliser by default. On this floorplan
# (two large macros, a narrow strip of rows) it does not converge and leaves overlapping cells
# (DPL-0033). LibreLane has no variable for the legaliser, so the command is wrapped here to
# select the older diamond-search legaliser. An SDC file is a Tcl script and is read by every
# place-and-route step before it places anything.
if { [info commands ::detailed_placement] ne "" && [info commands ::detailed_placement_negotiation] eq "" } {
    rename ::detailed_placement ::detailed_placement_negotiation
    proc ::detailed_placement { args } {
        uplevel 1 [list ::detailed_placement_negotiation -use_diamond_legalizer {*}$args]
    }
}
