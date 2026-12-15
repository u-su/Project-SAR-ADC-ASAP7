// 10-bit SAR control logic of the differential, top-plate sampled converter (synthesizable)
// Split-capacitor switching with a constant common mode: every binary weight exists twice
// on each side, one half resting at the reference (a) and one half resting at ground (z). After a
// decision the side with the higher top plate switches an a half down and the other side
// switches the matching z half up, so the comparator sees the same common mode at every decision.
//
// Offset calibration: in the first conversion after reset the inputs are sampled as usual, then
// the two top plates are connected to each other for one cycle (sampc). Both then sit at the
// common mode of the inputs, with no difference between them. Its result minus 512 is the offset of the comparator. It is
// stored and subtracted from every later result. The calibration conversion raises no eoc.
//
// One conversion takes at least 13 clock cycles:
//   TRACK + IDLE (>= 2 cycles: sampling switches closed) -> 10 x CONVERT -> RESET
// Output: data[9:0] and eoc after the last decision. dout sends the same corrected word
// serially, bit 9 in the cycle in which eoc rises, then one bit per cycle.
module sar_logic (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       start,     // sampled in IDLE
    input  wire       cmp,       // comparator: 1 when vp > vn
    output reg  [8:0] ap,        // vp side: halves resting at the reference, 0 = switched down
    output reg  [8:1] zp,        // vp side: halves resting at ground, 1 = switched up
    output reg  [8:0] an,        // vn side
    output reg  [8:1] zn,
    output reg        samp,      // 1: vp follows vinp
    output reg        sampn,     // 1: vn follows vinn (normal conversions)
    output reg        sampc,     // 1: vp and vn are connected to each other (calibration)
    output wire       cmp_clk,   // comparator evaluate, active high
    output reg  [9:0] data,      // corrected result, valid when eoc = 1
    output reg        dout,      // corrected result, serial, MSB first, starting with eoc
    output reg        eoc        // end of conversion, stays high until the next start
);
    localparam IDLE = 3'd0, CONVERT = 3'd1, RESET = 3'd2, TRACK = 3'd3, EQ1 = 3'd4, EQ2 = 3'd5;

    reg  [2:0] state;
    reg  [3:0] idx;
    reg        comparing;
    reg        cal_done;
    reg  [9:1] raw;                                  // decisions of the running conversion
    reg  signed [7:0] off;                           // stored offset in LSB
    reg  [9:0] sr;                                   // serial output register
    wire [3:0] k = idx - 4'd1;                       // capacitor that follows decision idx

    wire [9:0] full = {raw, cmp};                    // complete result at the last decision
    wire signed [11:0] dev  = $signed({2'b00, full}) - 12'sd512;
    wire signed [7:0]  devs = (dev > 12'sd127) ? 8'sd127 : (dev < -12'sd127) ? -8'sd127 : dev[7:0];
    wire signed [11:0] cor  = $signed({2'b00, full}) - off;
    wire [9:0] corr = (cor < 12'sd0) ? 10'd0 : (cor > 12'sd1023) ? 10'd1023 : cor[9:0];

    assign cmp_clk = comparing & ~clk;

    always @(posedge clk) begin                      // synchronous reset
        if (!rst_n) begin
            state     <= TRACK;
            idx       <= 4'd9;
            ap        <= 9'h1ff;
            an        <= 9'h1ff;
            zp        <= 8'h00;
            zn        <= 8'h00;
            samp      <= 1'b1;
            sampn     <= 1'b1;
            sampc     <= 1'b0;
            comparing <= 1'b0;
            cal_done  <= 1'b0;
            raw       <= 9'd0;
            off       <= 8'sd0;
            sr        <= 10'd0;
            data      <= 10'd0;
            eoc       <= 1'b0;
            dout      <= 1'b0;
        end else begin
            dout <= sr[8];                           // serial output keeps shifting
            sr   <= {sr[8:0], 1'b0};
            case (state)
                TRACK: state <= IDLE;                // guarantees two cycles of acquisition
                IDLE: begin
                    idx <= 4'd9;
                    if (start) begin
                        samp  <= 1'b0;               // hold: the inputs are frozen on the top plates
                        sampn <= 1'b0;
                        eoc   <= 1'b0;
                        if (cal_done) begin
                            comparing <= 1'b1;       // the first decision needs no capacitor
                            state     <= CONVERT;
                        end else
                            state     <= EQ1;        // calibration: equalise the top plates first
                    end
                end
                EQ1: begin                           // inputs are open: connect vp and vn to each other
                    sampc <= 1'b1;
                    state <= EQ2;
                end
                EQ2: begin                           // both plates now sit at the common mode: open again
                    sampc     <= 1'b0;
                    comparing <= 1'b1;
                    state     <= CONVERT;
                end
                CONVERT: begin
                    if (idx != 4'd0) begin
                        raw[idx] <= cmp;
                        if (cmp) begin               // vp is higher: vp down, vn up
                            ap[k] <= 1'b0;
                            if (k != 4'd0) zn[k] <= 1'b1;
                        end else begin               // vn is higher: vn down, vp up
                            an[k] <= 1'b0;
                            if (k != 4'd0) zp[k] <= 1'b1;
                        end
                        idx <= k;
                    end else begin
                        if (!cal_done) begin         // calibration: keep the offset, no result
                            off      <= devs;
                            cal_done <= 1'b1;
                        end else begin
                            data <= corr;
                            sr   <= corr;
                            dout <= corr[9];
                            eoc  <= 1'b1;
                        end
                        comparing <= 1'b0;
                        samp      <= 1'b1;           // close the sampling switches first
                        sampn     <= 1'b1;           // from now on vn follows vinn
                        state     <= RESET;
                    end
                end
                RESET: begin                         // then return all bottom plates to their rest level
                    ap    <= 9'h1ff;
                    an    <= 9'h1ff;
                    zp    <= 8'h00;
                    zn    <= 8'h00;
                    state <= TRACK;
                end
                            default: state <= TRACK;
            endcase
        end
    end
endmodule
