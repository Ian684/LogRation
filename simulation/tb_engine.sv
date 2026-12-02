`timescale 1ns/1ps
`ifndef PROFILE_P
`define PROFILE_P 32
`endif
`ifndef PROFILE_G
`define PROFILE_G 64
`endif
`ifndef PROFILE_K
`define PROFILE_K 8
`endif

module tb_engine;
    localparam integer P = `PROFILE_P, G = `PROFILE_G, KMAX = `PROFILE_K;
    localparam integer GW = $clog2(G), CW = $clog2(KMAX+1);
    logic clk = 0, rst_n = 0, clear = 0, valid = 0;
    logic ready, selected, out_valid;
    logic [P-1:0] retain, alerts;
    logic [GW-1:0] group_id;
    logic [CW-1:0] k;
    logic [63:0] id, ts, w, result_id;
    integer fd, n, row, match_input, group_input, k_input, status;
    logic [31:0] mask_input, expected;
    integer total = 0, jobs = 0;
    always #5 clk = ~clk;

    policy_engine #(.P(P), .G(G), .KMAX(KMAX)) dut (
        .clk(clk), .rst_n(rst_n), .clear(clear), .ready(ready), .valid(valid),
        .event_id(id), .timestamp(ts), .group_id(group_id), .match_bit(selected),
        .retain(retain), .k(k), .window_ms(w), .out_valid(out_valid),
        .out_id(result_id), .alerts(alerts)
    );
    initial begin
        if ($test$plusargs("trace")) begin
            $dumpfile("failure.vcd");
            $dumpvars(0, tb_engine);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        fd = $fopen("vectors.txt", "r");
        if (fd == 0) $fatal(1, "could not open vectors");
        status = $fscanf(fd, "%d %d %h\n", n, k_input, w);
        while (status == 3) begin
            @(negedge clk); clear = 1;
            @(negedge clk); clear = 0;
            k = CW'(k_input);
            while (!ready) @(negedge clk);
            for (row = 0; row < n; row = row+1) begin
                status = $fscanf(fd, "%h %h %d %d %h %h\n", id, ts, group_input,
                                 match_input, mask_input, expected);
                if (status != 6) $fatal(1, "invalid vector row %d", total);
                group_id = GW'(group_input);
                selected = match_input != 0;
                retain = P'(mask_input);
                valid = 1;
                @(negedge clk); valid = 0;
                while (!out_valid) @(negedge clk);
                if (alerts !== P'(expected) || result_id !== id) begin
                    if ($test$plusargs("trace")) $dumpflush;
                    $fatal(1, "mismatch row %d: id %h/%h mask %h/%h", total, result_id, id, alerts, expected);
                end
                total = total+1;
            end
            jobs = jobs+1;
            status = $fscanf(fd, "%d %d %h\n", n, k_input, w);
        end
        if (jobs == 0 || total == 0) $fatal(1, "no vectors ran");
        $display("LOGRATION_ENGINE_PASS P=%0d G=%0d KMAX=%0d jobs=%0d events=%0d", P, G, KMAX, jobs, total);
        $finish;
    end
    initial begin
        #20000000;
        $fatal(1, "engine simulation timed out");
    end
endmodule
