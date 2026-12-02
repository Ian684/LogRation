`timescale 1ns/1ps
module registers (
    input logic clk, rst_n,
    input logic [7:0] awaddr, araddr,
    input logic awvalid, wvalid, bready, arvalid, rready,
    input logic [31:0] wdata,
    input logic [3:0] wstrb,
    output logic awready, wready, bvalid, arready, rvalid,
    output logic [1:0] bresp, rresp,
    output logic [31:0] rdata,
    output logic write_request,
    output logic [7:0] write_address,
    output logic [31:0] write_data,
    output logic [3:0] write_strobes,
    input logic write_allowed,
    output logic [7:0] read_address,
    input logic read_allowed,
    input logic [31:0] read_value
);
    logic aw_pending, w_pending;
    assign awready = !aw_pending && !bvalid;
    assign wready = !w_pending && !bvalid;
    assign arready = !rvalid;
    assign write_request = aw_pending && w_pending && !bvalid;
    assign read_address = araddr;
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            aw_pending <= 0;
            w_pending <= 0;
            bvalid <= 0;
            rvalid <= 0;
        end else begin
            if (awready && awvalid) begin
                write_address <= awaddr;
                aw_pending <= 1;
            end
            if (wready && wvalid) begin
                write_data <= wdata;
                write_strobes <= wstrb;
                w_pending <= 1;
            end
            if (bvalid && bready) bvalid <= 0;
            if (write_request) begin
                bresp <= write_allowed ? 2'b00 : 2'b10;
                bvalid <= 1;
                aw_pending <= 0;
                w_pending <= 0;
            end
            if (rvalid && rready) rvalid <= 0;
            if (arvalid && arready) begin
                rdata <= read_value;
                rresp <= read_allowed ? 2'b00 : 2'b10;
                rvalid <= 1;
            end
        end
    end
endmodule
