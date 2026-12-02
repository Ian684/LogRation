module pack_formal(input logic clk);
    logic rst_n = 0;
    always @(posedge clk) rst_n <= 1;
    (* anyseq *) logic clear, valid, sink_ready, last_record;
    (* anyseq *) logic [63:0] id;
    (* anyseq *) logic [31:0] alerts;
    logic ready, tvalid, tlast, emitted;
    logic [63:0] tdata;
    logic [7:0] tkeep;
    logic past_valid = 0;
    logic [1:0] expected = 0;
    logic [63:0] expected_id;
    logic [31:0] expected_alerts;
    logic expected_last;

    pack dut(.clk(clk), .rst_n(rst_n), .clear(clear), .valid(valid), .ready(ready),
             .event_id(id), .alerts(alerts), .status(16'b0), .last_record(last_record),
             .tdata(tdata), .tkeep(tkeep), .tvalid(tvalid), .tlast(tlast),
             .tready(sink_ready), .event_emitted(emitted));

    always @(posedge clk) begin
        past_valid <= 1;
        if (!rst_n || clear) expected <= 0;
        else begin
            assert(tvalid == (expected != 0));
            if (past_valid && $past(rst_n && !clear) && $past(tvalid && !sink_ready)) begin
                assert(tvalid);
                assert(tdata == $past(tdata));
                assert(tlast == $past(tlast));
                assert(tkeep == $past(tkeep));
            end
            if (valid && ready) begin
                assert(expected == 0);
                expected <= 2;
                expected_id <= id;
                expected_alerts <= alerts;
                expected_last <= last_record;
            end
            if (tvalid) begin
                assert(tkeep == 8'hff);
                assert(tdata == (expected == 2 ? expected_id : {32'b0, expected_alerts}));
                assert(tlast == (expected == 1 && expected_last));
                if (sink_ready) expected <= expected - 1;
            end
            assert(emitted == (expected == 1 && sink_ready));
            cover(emitted && tlast);
            cover(emitted && !tlast);
            if (past_valid) cover(emitted && $past(tvalid && !sink_ready));
        end
    end
endmodule
