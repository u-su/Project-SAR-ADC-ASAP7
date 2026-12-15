// 10-bit differential SAR ADC, built from asap7sc7p5t standard cells,
// two MOM capacitor macros and PDK FinFET switch macros.
// Reference = pin vref (VDD + 0.66 % in the guide). The inputs are sampled on the top plates of the two capacitor
// arrays while the converter waits for start and are held from the clock edge that takes start.
// code = floor((vinp - vinn + VDD) / (2 VDD) * 1024), input common mode VDD/2.
module sar_adc (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       start,
    input  wire       vinp,      // analog inputs, 0 ... VDD each
    input  wire       vinn,
    input  wire       vref,      // reference of the capacitor DAC
    output wire [9:0] data,
    output wire       dout,      // corrected result, serial, MSB first; bit 9 comes with eoc
    output wire       eoc
);
    wire [8:0] ap, an;
    wire [8:1] zp, zn;
    wire       samp, sampn, sampc, cmp_clk, cmp;

    sar_logic u_logic (
        .clk(clk), .rst_n(rst_n), .start(start), .cmp(cmp),
        .ap(ap), .zp(zp), .an(an), .zn(zn), .samp(samp), .sampn(sampn), .sampc(sampc), .cmp_clk(cmp_clk),
        .data(data), .dout(dout), .eoc(eoc)
    );

    sar_afe u_afe (
        .clk(clk), .rst_n(rst_n), .vinp(vinp), .vinn(vinn), .vref(vref),
        .ap(ap), .zp(zp), .an(an), .zn(zn), .samp(samp), .sampn(sampn), .sampc(sampc), .cmp_clk(cmp_clk), .cmp(cmp)
    );
endmodule
