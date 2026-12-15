// =============================================================================
// sar_afe.v - analog front end of the 10-bit SAR ADC
// =============================================================================
// This file describes analog circuitry with digital tools. It contains no logic
// equations: every instance is one real component, either a standard cell of the
// ASAP7 library (names ending in _ASAP7_75t_R) or a macro made by the scripts in
// scripts/gen_*.py:
//   cdac9s, cdac9sm   capacitor array (512 unit capacitors) and its mirror image
//   sh_swn, sh_swp    NMOS and PMOS halves of an analog switch
//   drv_n, drv_p      NMOS and PMOS that switch one capacitor bottom plate
// Synthesis keeps every instance exactly as written, and config.json forbids the
// flow to buffer, resize or optimise anything in here.
//
// The circuit, seen from the inputs:
//
//          sampling switch           capacitor array (cdac9sm, left)
//   vinp ---[ u_spn / u_spp ]---+--- vp --- 17 bottom plates, driven from vref / ground
//                               |     |
//              calibration      |     +----------------+
//              switch           |                      |  comparator  |--- cmp
//              u_scn / u_scp    |     +----------------+
//                               |     |
//   vinn ---[ u_snn / u_snp ]---+--- vn --- 17 bottom plates, driven from vref / ground
//          sampling switch           capacitor array (cdac9s, right)
//
// Sections below: 1 constants, 2 plate drivers, 3 analog switches,
// 4 capacitor arrays, 5 comparator. See also section 4 of docs/README.md.
// =============================================================================
module sar_afe (
    input  wire       clk,       // clock, used only by the constant generator
    input  wire       rst_n,     // reset, active low
    input  wire       vinp,      // analog input, positive side
    input  wire       vinn,      // analog input, negative side
    input  wire       vref,      // reference voltage of the capacitor DAC
    input  wire [8:0] ap,        // plate controls from sar_logic: vp side, halves resting at vref
    input  wire [8:1] zp,        //   vp side, halves resting at ground
    input  wire [8:0] an,        //   vn side, halves resting at vref
    input  wire [8:1] zn,        //   vn side, halves resting at ground
    input  wire       samp,      // 1: vinp is connected to vp
    input  wire       sampn,     // 1: vinn is connected to vn
    input  wire       sampc,     // 1: vp and vn are connected to each other (calibration)
    input  wire       cmp_clk,   // 1: the comparator makes a decision
    output wire       cmp        // the decision: 1 when vp > vn
);
    wire       vp, vn;                  // top plates of the two capacitor arrays
    wire [8:0] bap, ban;                // bottom plates
    wire [8:1] bzp, bzn;
    wire       lo;                      // constant 0
    wire       hi;                      // constant 1, biases the n-wells of the PMOS switches
    wire       sampb, sampnb, sampcb;   // inverted switch controls, for the PMOS halves
    wire       cmp_clkb;                // inverted comparator clock
    wire       rp, rn, rpb, rnb, qb;    // NOR3 comparator

    // ---- 1. Constants ---------------------------------------------------------
    // The analog part needs a constant 0 (lo) and a constant 1 (hi). The usual way
    // is a tie cell, but the layouts of TIELOx1 and TIEHIx1 fail the KLayout DRC deck
    // of the PDK. Instead a flip-flop is cleared while rst_n is low and then keeps
    // feeding its own 0 back to itself (lo_d = lo AND rst_n); an inverter makes hi.
    wire       lo_d;
    AND2x2_ASAP7_75t_R  u_zd    (.A(lo), .B(rst_n), .Y(lo_d));
    DFFLQx4_ASAP7_75t_R u_zero  (.CLK(clk), .D(lo_d), .Q(lo));
    INVx2_ASAP7_75t_R   u_hi    (.A(lo), .Y(hi));

    // ---- 2. Bottom-plate drivers -------------------------------------------------
    // Every bottom plate of the two capacitor arrays (34 in total) has its own driver
    // of three parts, for example for plate ap[8]:
    //
    //   INVx2 u_iap8   inverts the control:            ap_b8 = NOT ap[8]
    //   drv_p u_pap8   PMOS from the plate to vref:     on when ap_b8 = 0, i.e. ap[8] = 1
    //   drv_n u_nap8   NMOS from the plate to ground:   on when ap_b8 = 1, i.e. ap[8] = 0
    //
    // So a control bit of 1 puts its plate at vref and 0 puts it at ground, and only
    // one of the two transistors conducts at a time. The charge that moves the
    // capacitor arrays therefore comes from the vref pin, not from the logic supply.
    // Each side discharges into its own ground (gnd_p, gnd_n): the output of a large
    // inverter whose input is held high, kept apart from the ground of the logic.
    wire       gnd_p, gnd_n;
    INVx13_ASAP7_75t_R u_gp (.A(hi), .Y(gnd_p));
    INVx13_ASAP7_75t_R u_gn (.A(hi), .Y(gnd_n));
    // inverted control of each driver (the gate signal of its two transistors)
    wire       ap_b8;
    wire       ap_b7;
    wire       ap_b6;
    wire       ap_b5;
    wire       ap_b4;
    wire       ap_b3;
    wire       ap_b2;
    wire       ap_b1;
    wire       ap_b0;
    wire       zp_b8;
    wire       zp_b7;
    wire       zp_b6;
    wire       zp_b5;
    wire       zp_b4;
    wire       zp_b3;
    wire       zp_b2;
    wire       zp_b1;
    wire       an_b8;
    wire       an_b7;
    wire       an_b6;
    wire       an_b5;
    wire       an_b4;
    wire       an_b3;
    wire       an_b2;
    wire       an_b1;
    wire       an_b0;
    wire       zn_b8;
    wire       zn_b7;
    wire       zn_b6;
    wire       zn_b5;
    wire       zn_b4;
    wire       zn_b3;
    wire       zn_b2;
    wire       zn_b1;

    // vp side, A halves (rest at vref, switched to ground): bit 8 = 128 units ... bit 0 = 1 unit
    INVx2_ASAP7_75t_R u_iap8 (.A(ap[8]), .Y(ap_b8));
    drv_p u_pap8 (.D(bap[8]), .G(ap_b8), .S(vref), .B(vref));
    drv_n u_nap8 (.D(bap[8]), .G(ap_b8), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap7 (.A(ap[7]), .Y(ap_b7));
    drv_p u_pap7 (.D(bap[7]), .G(ap_b7), .S(vref), .B(vref));
    drv_n u_nap7 (.D(bap[7]), .G(ap_b7), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap6 (.A(ap[6]), .Y(ap_b6));
    drv_p u_pap6 (.D(bap[6]), .G(ap_b6), .S(vref), .B(vref));
    drv_n u_nap6 (.D(bap[6]), .G(ap_b6), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap5 (.A(ap[5]), .Y(ap_b5));
    drv_p u_pap5 (.D(bap[5]), .G(ap_b5), .S(vref), .B(vref));
    drv_n u_nap5 (.D(bap[5]), .G(ap_b5), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap4 (.A(ap[4]), .Y(ap_b4));
    drv_p u_pap4 (.D(bap[4]), .G(ap_b4), .S(vref), .B(vref));
    drv_n u_nap4 (.D(bap[4]), .G(ap_b4), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap3 (.A(ap[3]), .Y(ap_b3));
    drv_p u_pap3 (.D(bap[3]), .G(ap_b3), .S(vref), .B(vref));
    drv_n u_nap3 (.D(bap[3]), .G(ap_b3), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap2 (.A(ap[2]), .Y(ap_b2));
    drv_p u_pap2 (.D(bap[2]), .G(ap_b2), .S(vref), .B(vref));
    drv_n u_nap2 (.D(bap[2]), .G(ap_b2), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap1 (.A(ap[1]), .Y(ap_b1));
    drv_p u_pap1 (.D(bap[1]), .G(ap_b1), .S(vref), .B(vref));
    drv_n u_nap1 (.D(bap[1]), .G(ap_b1), .S(gnd_p));
    INVx2_ASAP7_75t_R u_iap0 (.A(ap[0]), .Y(ap_b0));
    drv_p u_pap0 (.D(bap[0]), .G(ap_b0), .S(vref), .B(vref));
    drv_n u_nap0 (.D(bap[0]), .G(ap_b0), .S(gnd_p));
    // vp side, Z halves (rest at ground, switched to vref): bit 8 = 128 units ... bit 1 = 1 unit
    INVx2_ASAP7_75t_R u_izp8 (.A(zp[8]), .Y(zp_b8));
    drv_p u_pzp8 (.D(bzp[8]), .G(zp_b8), .S(vref), .B(vref));
    drv_n u_nzp8 (.D(bzp[8]), .G(zp_b8), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp7 (.A(zp[7]), .Y(zp_b7));
    drv_p u_pzp7 (.D(bzp[7]), .G(zp_b7), .S(vref), .B(vref));
    drv_n u_nzp7 (.D(bzp[7]), .G(zp_b7), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp6 (.A(zp[6]), .Y(zp_b6));
    drv_p u_pzp6 (.D(bzp[6]), .G(zp_b6), .S(vref), .B(vref));
    drv_n u_nzp6 (.D(bzp[6]), .G(zp_b6), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp5 (.A(zp[5]), .Y(zp_b5));
    drv_p u_pzp5 (.D(bzp[5]), .G(zp_b5), .S(vref), .B(vref));
    drv_n u_nzp5 (.D(bzp[5]), .G(zp_b5), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp4 (.A(zp[4]), .Y(zp_b4));
    drv_p u_pzp4 (.D(bzp[4]), .G(zp_b4), .S(vref), .B(vref));
    drv_n u_nzp4 (.D(bzp[4]), .G(zp_b4), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp3 (.A(zp[3]), .Y(zp_b3));
    drv_p u_pzp3 (.D(bzp[3]), .G(zp_b3), .S(vref), .B(vref));
    drv_n u_nzp3 (.D(bzp[3]), .G(zp_b3), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp2 (.A(zp[2]), .Y(zp_b2));
    drv_p u_pzp2 (.D(bzp[2]), .G(zp_b2), .S(vref), .B(vref));
    drv_n u_nzp2 (.D(bzp[2]), .G(zp_b2), .S(gnd_p));
    INVx2_ASAP7_75t_R u_izp1 (.A(zp[1]), .Y(zp_b1));
    drv_p u_pzp1 (.D(bzp[1]), .G(zp_b1), .S(vref), .B(vref));
    drv_n u_nzp1 (.D(bzp[1]), .G(zp_b1), .S(gnd_p));
    // vn side, A halves
    INVx2_ASAP7_75t_R u_ian8 (.A(an[8]), .Y(an_b8));
    drv_p u_pan8 (.D(ban[8]), .G(an_b8), .S(vref), .B(vref));
    drv_n u_nan8 (.D(ban[8]), .G(an_b8), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian7 (.A(an[7]), .Y(an_b7));
    drv_p u_pan7 (.D(ban[7]), .G(an_b7), .S(vref), .B(vref));
    drv_n u_nan7 (.D(ban[7]), .G(an_b7), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian6 (.A(an[6]), .Y(an_b6));
    drv_p u_pan6 (.D(ban[6]), .G(an_b6), .S(vref), .B(vref));
    drv_n u_nan6 (.D(ban[6]), .G(an_b6), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian5 (.A(an[5]), .Y(an_b5));
    drv_p u_pan5 (.D(ban[5]), .G(an_b5), .S(vref), .B(vref));
    drv_n u_nan5 (.D(ban[5]), .G(an_b5), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian4 (.A(an[4]), .Y(an_b4));
    drv_p u_pan4 (.D(ban[4]), .G(an_b4), .S(vref), .B(vref));
    drv_n u_nan4 (.D(ban[4]), .G(an_b4), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian3 (.A(an[3]), .Y(an_b3));
    drv_p u_pan3 (.D(ban[3]), .G(an_b3), .S(vref), .B(vref));
    drv_n u_nan3 (.D(ban[3]), .G(an_b3), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian2 (.A(an[2]), .Y(an_b2));
    drv_p u_pan2 (.D(ban[2]), .G(an_b2), .S(vref), .B(vref));
    drv_n u_nan2 (.D(ban[2]), .G(an_b2), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian1 (.A(an[1]), .Y(an_b1));
    drv_p u_pan1 (.D(ban[1]), .G(an_b1), .S(vref), .B(vref));
    drv_n u_nan1 (.D(ban[1]), .G(an_b1), .S(gnd_n));
    INVx2_ASAP7_75t_R u_ian0 (.A(an[0]), .Y(an_b0));
    drv_p u_pan0 (.D(ban[0]), .G(an_b0), .S(vref), .B(vref));
    drv_n u_nan0 (.D(ban[0]), .G(an_b0), .S(gnd_n));
    // vn side, Z halves
    INVx2_ASAP7_75t_R u_izn8 (.A(zn[8]), .Y(zn_b8));
    drv_p u_pzn8 (.D(bzn[8]), .G(zn_b8), .S(vref), .B(vref));
    drv_n u_nzn8 (.D(bzn[8]), .G(zn_b8), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn7 (.A(zn[7]), .Y(zn_b7));
    drv_p u_pzn7 (.D(bzn[7]), .G(zn_b7), .S(vref), .B(vref));
    drv_n u_nzn7 (.D(bzn[7]), .G(zn_b7), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn6 (.A(zn[6]), .Y(zn_b6));
    drv_p u_pzn6 (.D(bzn[6]), .G(zn_b6), .S(vref), .B(vref));
    drv_n u_nzn6 (.D(bzn[6]), .G(zn_b6), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn5 (.A(zn[5]), .Y(zn_b5));
    drv_p u_pzn5 (.D(bzn[5]), .G(zn_b5), .S(vref), .B(vref));
    drv_n u_nzn5 (.D(bzn[5]), .G(zn_b5), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn4 (.A(zn[4]), .Y(zn_b4));
    drv_p u_pzn4 (.D(bzn[4]), .G(zn_b4), .S(vref), .B(vref));
    drv_n u_nzn4 (.D(bzn[4]), .G(zn_b4), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn3 (.A(zn[3]), .Y(zn_b3));
    drv_p u_pzn3 (.D(bzn[3]), .G(zn_b3), .S(vref), .B(vref));
    drv_n u_nzn3 (.D(bzn[3]), .G(zn_b3), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn2 (.A(zn[2]), .Y(zn_b2));
    drv_p u_pzn2 (.D(bzn[2]), .G(zn_b2), .S(vref), .B(vref));
    drv_n u_nzn2 (.D(bzn[2]), .G(zn_b2), .S(gnd_n));
    INVx2_ASAP7_75t_R u_izn1 (.A(zn[1]), .Y(zn_b1));
    drv_p u_pzn1 (.D(bzn[1]), .G(zn_b1), .S(vref), .B(vref));
    drv_n u_nzn1 (.D(bzn[1]), .G(zn_b1), .S(gnd_n));

    // ---- 3. Analog switches --------------------------------------------------------
    // Each switch is a transmission gate: an NMOS (sh_swn) and a PMOS (sh_swp) in
    // parallel. The NMOS conducts well near 0 V and the PMOS near VDD, so together
    // they pass any voltage in between. The NMOS is on when its gate is 1, the PMOS
    // when its gate is 0, so the PMOS gets the inverted control; its n-well (pin B)
    // is tied to hi. The standard-cell library has no transmission-gate cell with a
    // layout, so these are PDK transistors wrapped as macros.
    //
    // Sampling: while samp and sampn are 1, the top plates vp and vn follow the
    // inputs. When they go to 0, the input voltages are held on the capacitors.
    INVx2_ASAP7_75t_R u_sampb  (.A(samp),  .Y(sampb));
    INVx2_ASAP7_75t_R u_sampnb (.A(sampn), .Y(sampnb));
    INVx2_ASAP7_75t_R u_sampcb (.A(sampc), .Y(sampcb));
    sh_swn u_spn (.D(vp), .G(samp),   .S(vinp));
    sh_swp u_spp (.D(vp), .G(sampb),  .S(vinp), .B(hi));
    sh_swn u_snn (.D(vn), .G(sampn),  .S(vinn));
    sh_swp u_snp (.D(vn), .G(sampnb), .S(vinn), .B(hi));
    // Calibration: a transmission gate between the two top plates. Used once, after
    // reset: with the input switches open it connects vp to vn, so both settle at their
    // common mode with no difference between them. The conversion that follows then
    // measures only the comparator's own offset.
    sh_swn u_scn (.D(vn), .G(sampc),  .S(vp));
    sh_swp u_scp (.D(vn), .G(sampcb), .S(vp), .B(hi));

    // ---- 4. Capacitor arrays -------------------------------------------------------
    // 2 x 512 unit capacitors. TOP is the common top plate (vp or vn). A and Z are the
    // bottom plates of the binary-weighted groups, driven by section 2. BD is one extra
    // unit whose bottom plate always stays at ground (lo), so that each array has 512
    // units. cdac9sm is the mirror image of cdac9s, for the left side of the core.
    cdac9sm u_cdp (.TOP(vp), .A(bap), .Z(bzp), .BD(lo));
    cdac9s u_cdn (.TOP(vn), .A(ban), .Z(bzn), .BD(lo));

    // ---- 5. Comparator --------------------------------------------------------------
    // How it decides: the two NOR3 gates feed each other, forming a latch that can
    // fall either way.
    //   cmp_clk = 0: cmp_clkb = 1 forces both NOR outputs (rp, rn) to 0. It waits.
    //   cmp_clk = 1: cmp_clkb = 0 releases them. Both outputs start to rise, but the
    //                side whose input (vp or vn, on pin C) is lower has the stronger
    //                PMOS pull-up and rises faster; it then holds the other side down.
    //                So rn rises when vp > vn.
    // The NAND2 pair is an SR latch that keeps the decision on cmp while the
    // comparator resets for the next one.
    //
    // NOR3 dynamic comparator with PMOS inputs. The common mode of vp and vn is the same at
    // every decision, so an imbalance of the two halves (wiring capacitance) shows up as a
    // constant offset of the converter and not as an input-dependent error.
    // The analog inputs use pin C of the 3-input gates. That is the transistor next
    // to the supply rail, so the internal nodes of the stack are reset to the rail
    // and carry no input-dependent charge into the next decision. Inverters keep
    // the state of the SR latch away from the regenerating nodes. rn rises when vp > vn.
    // These seven cells are placed by hand (MANUAL_GLOBAL_PLACEMENTS in config.json).
    INVx2_ASAP7_75t_R     u_ckb   (.A(cmp_clk), .Y(cmp_clkb));
    NOR3x2_ASAP7_75t_R    u_cn_a  (.A(rn), .B(cmp_clkb), .C(vp), .Y(rp));
    NOR3x2_ASAP7_75t_R    u_cn_b  (.A(rp), .B(cmp_clkb), .C(vn), .Y(rn));
    INVx2_ASAP7_75t_R     u_cn_ia (.A(rp), .Y(rpb));
    INVx2_ASAP7_75t_R     u_cn_ib (.A(rn), .Y(rnb));
    NAND2xp5_ASAP7_75t_R  u_cn_q  (.A(rnb), .B(qb),  .Y(cmp));
    NAND2xp5_ASAP7_75t_R  u_cn_qb (.A(rpb), .B(cmp), .Y(qb));
endmodule
