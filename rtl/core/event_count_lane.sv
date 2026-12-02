`timescale 1ns/1ps
module event_count_lane #(
    parameter integer G = 64,
    parameter integer KMAX = 8,
    parameter integer GW = (G < 2) ? 1 : $clog2(G),
    parameter integer KW = (KMAX < 2) ? 1 : $clog2(KMAX),
    parameter integer CW = $clog2(KMAX+1)
) (
    input logic clk,
    input logic rst_n,
    input logic clear,
    output logic ready,
    input logic valid,
    input logic selected,
    input logic [GW-1:0] group_id,
    input logic [63:0] timestamp,
    input logic [CW-1:0] k,
    input logic [63:0] window_ms,
    output logic out_valid,
    output logic alert
);
    logic [CW-1:0] count [0:G-1];
    logic [KW-1:0] head [0:G-1];
    logic [GW-1:0] clear_group;
    logic clearing;
    logic pending;
    logic selected_q, full_q, bypass_q;
    logic [63:0] timestamp_q, window_q, oldest;
    logic [KW-1:0] next_slot;
    logic update;

    assign ready = !clear && !clearing && !pending;
    assign update = ready && valid && selected;
    assign next_slot = (CW'(head[group_id]) + CW'(1) == k)
                       ? KW'(0) : head[group_id] + KW'(1);

    state_bank #(.G(G), .KMAX(KMAX)) bank (
        .clk(clk), .enable(update), .group_id(group_id), .read_slot(next_slot),
        .write_slot(head[group_id]), .timestamp(timestamp), .previous(oldest)
    );

`ifdef FORMAL
    // Job configuration is fixed by the engine harness until clear.
    for (genvar group = 0; group < G; group++) begin : state_bounds
        always @(posedge clk) begin
            if (rst_n && !clearing && !clear) begin
                assert(count[group] <= k);
                assert(CW'(head[group]) < k);
            end
        end
    end
`endif

    always_ff @(posedge clk) begin
        if (!rst_n || clear) begin
            clearing <= 1'b1;
            clear_group <= '0;
            pending <= 1'b0;
            out_valid <= 1'b0;
            alert <= 1'b0;
        end else begin
            out_valid <= 1'b0;
            if (clearing) begin
                count[clear_group] <= '0;
                head[clear_group] <= '0;
                if (clear_group == GW'(G-1)) clearing <= 1'b0;
                else clear_group <= clear_group + GW'(1);
            end else if (valid && ready) begin
                pending <= 1'b1;
                selected_q <= selected;
                timestamp_q <= timestamp;
                window_q <= window_ms;
                if (selected) begin
                    head[group_id] <= next_slot;
                    if (count[group_id] < k) count[group_id] <= count[group_id] + CW'(1);
                    full_q <= count[group_id] >= k - CW'(1);
                    bypass_q <= k == CW'(1);
                end
            end else if (pending) begin
                pending <= 1'b0;
                out_valid <= 1'b1;
                alert <= selected_q && full_q &&
                         (bypass_q || (timestamp_q >= oldest && timestamp_q-oldest <= window_q));
            end
        end
    end
endmodule
