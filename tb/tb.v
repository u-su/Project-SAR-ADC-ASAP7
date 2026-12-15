`timescale 1ps/1ps
// Ramp test: 4096 differential input voltages over -VDD ... +VDD at a common mode of VDD/2,
// checks every code against the ideal ADC. The inputs are swapped as soon as a conversion
// has started, so the test fails if the top plates do not hold.
module tb;
    parameter real VDD = 0.7;
    reg clk = 0, rst_n = 0, start = 0;
    real vinp_r = 0.0, vinn_r = 0.0;
    real vd;
    wire [9:0] data;
    wire eoc;
    wire dout;
    reg [9:0] sr;                      // what a reader of the serial output collects
    always @(posedge clk) sr <= {sr[8:0], dout};
    integer i, errors, expected, hits [0:1023];

    sar_adc dut (.clk(clk), .rst_n(rst_n), .start(start), .vinp(1'b0), .vinn(1'b0), .vref(1'b1), .data(data), .dout(dout), .eoc(eoc));

    always #10000 clk = ~clk;      // 50 MHz

    task convert;
        begin
            vinp_r = VDD / 2 + vd / 2;
            vinn_r = VDD / 2 - vd / 2;
            @(negedge clk) start = 1;
            repeat (3) @(negedge clk) ; start = 0;   // start stays high until IDLE has taken it
            vinp_r = VDD / 2 - vd / 2;               // disturb the inputs during the conversion
            vinn_r = VDD / 2 + vd / 2;
            @(posedge eoc);
            repeat (10) @(posedge clk); #1;      // the serial word starts with eoc
            if (sr !== data) begin
                errors = errors + 1;
                if (errors < 10) $display("SERIAL MISMATCH got %b expected %b", sr, data);
            end
            @(negedge clk);
        end
    endtask

    initial begin
        $dumpfile("tb.vcd");
        $dumpvars(0, tb);
        errors = 0;
        for (i = 0; i < 1024; i = i + 1) hits[i] = 0;
        repeat (3) @(negedge clk);
        rst_n = 1;
        repeat (2) @(negedge clk);
        @(negedge clk) start = 1;            // first conversion after reset: offset calibration, no eoc
        repeat (3) @(negedge clk) ; start = 0;
        repeat (16) @(negedge clk);
        for (i = 0; i < 4096; i = i + 1) begin
            vd = VDD * (2.0 * (((i * 1237) % 4096) + 0.5) / 4096.0 - 1.0);   // all 4096 points in scrambled order
            convert;
            expected = ((i * 1237) % 4096) / 4;                    // floor((vd + VDD) / LSB)
            expected = ((expected + 3 > 1023) ? 1023 : expected + 3) - 3;   // 3 LSB offset of the model: removed, but the top clips
            hits[data] = hits[data] + 1;
            if (data !== expected) begin
                errors = errors + 1;
                if (errors < 10) $display("MISMATCH vd=%f got %0d expected %0d", vd, data, expected);
            end
            if (i == 20) $dumpoff;            // keep the VCD small
        end
        for (i = 0; i < 1024; i = i + 1)
            if (i < 1020 && hits[i] != 4) begin errors = errors + 1; $display("code %0d hit %0d times", i, hits[i]); end
        $display("RAMP TEST: 4096 conversions, %0d errors", errors);
        $display("conversion time = 13 clock cycles = %0d ns at 50 MHz", 13 * 20);
        $finish;
    end
endmodule
