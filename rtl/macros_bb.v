// Black boxes of the macros for synthesis
(* blackbox *)
module cdac9s (
    inout  wire       TOP,
    input  wire [8:0] A,
    input  wire [8:1] Z,
    input  wire       BD
);
endmodule

(* blackbox *)
module cdac9sm (
    inout  wire       TOP,
    input  wire [8:0] A,
    input  wire [8:1] Z,
    input  wire       BD
);
endmodule

(* blackbox *)
module drv_n (inout wire D, input wire G, inout wire S);
endmodule

(* blackbox *)
module drv_p (inout wire D, input wire G, inout wire S, inout wire B);
endmodule

(* blackbox *)
module sh_swn (inout wire D, input wire G, inout wire S);
endmodule

(* blackbox *)
module sh_swp (inout wire D, input wire G, inout wire S, inout wire B);
endmodule
