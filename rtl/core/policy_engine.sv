`timescale 1ns/1ps
module policy_engine #(
    parameter integer P = 32,
    parameter integer G = 64,
    parameter integer KMAX = 8,
    parameter integer GW = (G < 2) ? 1 : $clog2(G),
    parameter integer CW = $clog2(KMAX+1)
) (
    input logic clk,
    input logic rst_n,
    input logic clear,
    output logic ready,
    input logic valid,
    input logic [63:0] event_id,
    input logic [63:0] timestamp,
    input logic [GW-1:0] group_id,
    input logic match_bit,
    input logic [P-1:0] retain,
    input logic [CW-1:0] k,
    input logic [63:0] window_ms,
    output logic out_valid,
    output logic [63:0] out_id,
    output logic [P-1:0] alerts
);
    logic [P-1:0] in_ready, done;
    assign ready = &in_ready;
    assign out_valid = &done;
    always_ff @(posedge clk) begin
        if (rst_n && valid && ready) out_id <= event_id;
    end
    for (genvar i = 0; i < P; i++) begin : lanes
        event_count_lane #(.G(G), .KMAX(KMAX)) lane (
            .clk(clk), .rst_n(rst_n), .clear(clear), .ready(in_ready[i]),
            .valid(valid && ready), .selected(match_bit && retain[i]), .group_id(group_id),
            .timestamp(timestamp), .k(k), .window_ms(window_ms),
            .out_valid(done[i]), .alert(alerts[i])
        );
    end
endmodule
