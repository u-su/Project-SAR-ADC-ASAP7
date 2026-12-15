// Behavioural replacement of sar_afe for RTL simulation.
// The analog inputs come from the real variables tb.vinp_r and tb.vinn_r.
`timescale 1ps/1ps
module sar_afe (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       vinp,
    input  wire       vinn,
    input  wire       vref,
    input  wire [8:0] ap,
    input  wire [8:1] zp,
    input  wire [8:0] an,
    input  wire [8:1] zn,
    input  wire       samp,
    input  wire       sampn,
    input  wire       sampc,
    input  wire       cmp_clk,
    output reg        cmp
);
    parameter real VDD = 0.7;
    parameter real VOFF = 3.01 * 2.0 * 0.7 / 1024.0;   // comparator offset of just over 3 LSB for the calibration to remove
    real vps, vns, vp, vn;
    integer i;
    // top-plate sampling: follows the inputs while samp is high, frozen when it falls
    always @(*) if (samp) vps = tb.vinp_r;
    always @(*) if (sampn) vns = tb.vinn_r;
    always @(posedge sampc) begin vps = (vps + vns) / 2.0; vns = vps; end   // calibration: plates connected
    // a half of 2^(i-1) units moves its top plate by VDD * 2^(i-1) / 512, the single unit a[0] by VDD / 512
    always @(*) begin
        vp = vps; vn = vns;
        if (!ap[0]) vp = vp - VDD / 512.0;
        if (!an[0]) vn = vn - VDD / 512.0;
        for (i = 1; i < 9; i = i + 1) begin
            if (!ap[i]) vp = vp - VDD * (1 << (i - 1)) / 512.0;
            if (zp[i])  vp = vp + VDD * (1 << (i - 1)) / 512.0;
            if (!an[i]) vn = vn - VDD * (1 << (i - 1)) / 512.0;
            if (zn[i])  vn = vn + VDD * (1 << (i - 1)) / 512.0;
        end
    end
    // decision appears a little after the evaluate edge and is then held
    always @(posedge cmp_clk) begin
        #200;
        cmp = (vp - vn + VOFF > 0);
    end
    initial begin cmp = 0; vps = 0.0; vns = 0.0; end
endmodule
