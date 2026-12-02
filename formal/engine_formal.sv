// Fixed K=2, two groups and two policy lanes. A selected match only needs
// the previous selected timestamp to decide whether it reaches K.
module engine_formal(input logic clk);
    logic rst_n = 0;
    always @(posedge clk) rst_n <= 1;

    (* anyseq *) logic clear, valid, group_id, match_bit, retain_candidate;
    (* anyseq *) logic [7:0] timestamp;
    (* anyseq *) logic [63:0] event_id;
    logic ready, out_valid;
    logic [63:0] out_id;
    logic [1:0] alerts;
    wire [1:0] retain = {retain_candidate, 1'b1};
    wire accepted = ready && valid;

    policy_engine #(.P(2), .G(2), .KMAX(2)) dut(
        .clk(clk), .rst_n(rst_n), .clear(clear), .ready(ready), .valid(valid),
        .event_id(event_id), .timestamp({56'b0, timestamp}), .group_id(group_id),
        .match_bit(match_bit), .retain(retain), .k(2'd2), .window_ms(64'd7),
        .out_valid(out_valid), .out_id(out_id), .alerts(alerts));

    logic [1:0] seen [0:1];
    logic [7:0] previous [0:1][0:1];
    logic [7:0] last_input;
    logic [63:0] expected_id;
    logic [1:0] expected_alerts;
    logic due, expected_valid, boundary;
    logic [1:0] group_hits [0:1];
    logic seen_alert = 0, cleared_after_alert = 0;

    always @(posedge clk) begin
        if (clear) assert(!ready);
        if (!rst_n || clear) begin
            if (rst_n && clear && seen_alert) cleared_after_alert <= 1;
            seen[0] <= 0;
            seen[1] <= 0;
            group_hits[0] <= 0;
            group_hits[1] <= 0;
            last_input <= 0;
            due <= 0;
            expected_valid <= 0;
        end else begin
            assert(out_valid == expected_valid);
            if (out_valid) begin
                assert(out_id == expected_id);
                assert(alerts == expected_alerts);
                if (alerts[0]) seen_alert <= 1;
                cover(alerts == 2'b11 && boundary);
                cover(alerts == 2'b01);
                cover(alerts == 2'b00 && cleared_after_alert);
                cover(alerts[0] && group_hits[0] == 3 && group_hits[1] == 3);
            end
            due <= accepted;
            expected_valid <= due;
            if (accepted) begin
                assume(timestamp >= last_input);
                assert(!due);
                last_input <= timestamp;
                expected_id <= event_id;
                if (match_bit && group_hits[group_id] != 3)
                    group_hits[group_id] <= group_hits[group_id] + 2'd1;
                boundary <= seen[0][group_id] && timestamp - previous[0][group_id] == 8'd7;
                for (integer lane = 0; lane < 2; lane = lane + 1) begin
                    expected_alerts[lane] <= match_bit && retain[lane] && seen[lane][group_id] &&
                                             timestamp - previous[lane][group_id] <= 8'd7;
                    if (match_bit && retain[lane]) begin
                        seen[lane][group_id] <= 1'b1;
                        previous[lane][group_id] <= timestamp;
                    end
                end
            end
        end
    end
endmodule
