`timescale 1ns/1ps
module unpack (
    input logic clk, rst_n, clear, enable,
    input logic [63:0] tdata,
    input logic [7:0] tkeep,
    input logic tvalid, tlast,
    output logic tready,
    input logic expect_last_event,
    output logic valid,
    input logic ready,
    output logic fault,
    output logic [63:0] event_id, timestamp,
    output logic [31:0] group_id,
    output logic match_bit,
    output logic [31:0] retain
);
    logic [1:0] beat;
    assign tready = enable && !valid && !fault;
    always_ff @(posedge clk) begin
        if (!rst_n || clear) begin
            beat <= 0;
            valid <= 0;
            fault <= 0;
        end else begin
            if (valid && ready) valid <= 0;
            if (tvalid && tready) begin
                if (tkeep != 8'hff || tlast != ((beat == 3) && expect_last_event)
                    || (beat == 2 && tdata[63:33] != 0)
                    || (beat == 3 && tdata[63:32] != 0)) begin
                    fault <= 1;
                end else begin
                    beat <= beat + 2'(1);
                    case (beat)
                        0: event_id <= tdata;
                        1: timestamp <= tdata;
                        2: begin group_id <= tdata[31:0]; match_bit <= tdata[32]; end
                        3: begin retain <= tdata[31:0]; valid <= 1; end
                    endcase
                end
            end
        end
    end
endmodule
