`timescale 1ns/1ps
module state_bank #(
    parameter integer G = 64,
    parameter integer KMAX = 8,
    parameter integer GW = (G < 2) ? 1 : $clog2(G),
    parameter integer KW = (KMAX < 2) ? 1 : $clog2(KMAX)
) (
    input logic clk,
    input logic enable,
    input logic [GW-1:0] group_id,
    input logic [KW-1:0] read_slot,
    input logic [KW-1:0] write_slot,
    input logic [63:0] timestamp,
    output logic [63:0] previous
);
    logic [63:0] storage [0:G*KMAX-1];
    always_ff @(posedge clk) begin
        if (enable) begin
            previous <= storage[int'(group_id)*KMAX+int'(read_slot)];
            storage[int'(group_id)*KMAX+int'(write_slot)] <= timestamp;
        end
    end
endmodule
