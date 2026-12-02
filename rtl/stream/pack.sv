`timescale 1ns/1ps
module pack (
    input logic clk, rst_n, clear,
    input logic valid,
    output logic ready,
    input logic [63:0] event_id,
    input logic [31:0] alerts,
    input logic [15:0] status,
    input logic last_record,
    output logic [63:0] tdata,
    output logic [7:0] tkeep,
    output logic tvalid, tlast,
    input logic tready,
    output logic event_emitted
);
    logic busy, second, last_q;
    logic [63:0] id_q, result_q;
    assign ready = !busy;
    assign tdata = second ? result_q : id_q;
    assign tkeep = 8'hff;
    assign tvalid = busy;
    assign tlast = second && last_q && busy;
    assign event_emitted = tvalid && tready && second;
    always_ff @(posedge clk) begin
        if (!rst_n || clear) begin
            busy <= 0;
            second <= 0;
        end else if (ready && valid) begin
            busy <= 1;
            second <= 0;
            id_q <= event_id;
            result_q <= {16'b0,status,alerts};
            last_q <= last_record;
        end else if (tvalid && tready) begin
            if (second) busy <= 0;
            else second <= 1;
        end
    end
endmodule
