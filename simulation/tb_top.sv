`timescale 1ns/1ps
`include "abi_defs.svh"

module tb_top;
    logic aclk = 0, aresetn = 0;
    logic [7:0] s_axi_awaddr = 0, s_axi_araddr = 0;
    logic [2:0] s_axi_awprot = 0, s_axi_arprot = 0;
    logic s_axi_awvalid = 0, s_axi_wvalid = 0, s_axi_bready = 1, s_axi_arvalid = 0, s_axi_rready = 1;
    logic [31:0] s_axi_wdata = 0;
    logic [3:0] s_axi_wstrb = 0;
    logic s_axi_awready, s_axi_wready, s_axi_bvalid, s_axi_arready, s_axi_rvalid;
    logic [1:0] s_axi_bresp, s_axi_rresp;
    logic [31:0] s_axi_rdata;
    logic [63:0] s_axis_tdata = 0, m_axis_tdata;
    logic [7:0] s_axis_tkeep = 8'hff, m_axis_tkeep;
    logic s_axis_tvalid = 0, s_axis_tlast = 0, s_axis_tready;
    logic m_axis_tvalid, m_axis_tlast, m_axis_tready = 0;
    logic [31:0] readback;
    logic [31:0] random_state = 32'h3cf013d5;
    bit stagger = 0;
    always #5 aclk = ~aclk;
    logration_top #(.P(32), .G(64), .KMAX(8), .BUILD_ID(64'h123456789abcdef0)) dut (.*);

    task automatic write_reg(input logic [7:0] addr, input logic [31:0] value,
                             input logic [3:0] strobes, input logic [1:0] response);
        @(negedge aclk); s_axi_wdata = value; s_axi_wstrb = strobes; s_axi_wvalid = 1;
        do @(posedge aclk); while (!s_axi_wready);
        @(negedge aclk); s_axi_wvalid = 0;
        repeat (2) @(negedge aclk);
        s_axi_awaddr = addr; s_axi_awvalid = 1;
        do @(posedge aclk); while (!s_axi_awready);
        @(negedge aclk); s_axi_awvalid = 0;
        do @(negedge aclk); while (!s_axi_bvalid);
        if (s_axi_bresp !== response) $fatal(1,"incorrect write response for %h",addr);
    endtask

    task automatic read_reg(input logic [7:0] addr, output logic [31:0] value);
        @(negedge aclk); s_axi_araddr = addr; s_axi_arvalid = 1;
        do @(posedge aclk); while (!s_axi_arready);
        @(negedge aclk); s_axi_arvalid = 0;
        if (!s_axi_rvalid || s_axi_rresp != 0) $fatal(1,"incorrect read response for %h",addr);
        value = s_axi_rdata;
    endtask

    task automatic beat(input logic [63:0] payload, input logic last);
        if (stagger) repeat (gap()) @(negedge aclk);
        @(negedge aclk); s_axis_tdata = payload; s_axis_tlast = last; s_axis_tvalid = 1;
        do @(posedge aclk); while (!s_axis_tready);
        @(negedge aclk); s_axis_tvalid = 0;
    endtask

    function automatic int gap();
        random_state ^= random_state << 13;
        random_state ^= random_state >> 17;
        random_state ^= random_state << 5;
        return int'(random_state[2:0]);
    endfunction

    task automatic event_record(input logic [63:0] id, input logic [63:0] ts, input logic last = 1);
        beat(id, 0);
        beat(ts, 0);
        beat(64'h100000000, 0);
        beat(64'hffffffff, last);
    endtask

    task automatic read_beat(input logic [63:0] expected, input logic last);
        while (!m_axis_tvalid) @(negedge aclk);
        repeat (stagger ? gap() : 4) begin
            @(negedge aclk);
            if (!m_axis_tvalid || m_axis_tdata !== expected || m_axis_tlast !== last ||
                m_axis_tkeep !== 8'hff) $fatal(1,"unstable or incorrect output data %h/%h",m_axis_tdata,expected);
        end
        if (!m_axis_tvalid || m_axis_tdata !== expected || m_axis_tlast !== last ||
            m_axis_tkeep !== 8'hff) $fatal(1,"incorrect output before transfer %h/%h",m_axis_tdata,expected);
        m_axis_tready = 1;
        @(negedge aclk); m_axis_tready = 0;
    endtask

    task automatic check_batch(input int size, input int first);
        int event_id;
        write_reg(`REG_BATCH_EVENTS, 32'(size), 4'hf, 0);
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
        for (int idx = 0; idx < size; idx++) begin
            event_id = first + idx;
            event_record(64'(event_id), 64'(event_id), idx == size - 1);
            read_beat(64'(event_id), 0);
            read_beat(event_id == 1 ? 64'd0 : 64'hffffffff, idx == size - 1);
        end
        $display("AXI batch passed size=%0d first_event=%0d seed=3cf013d5", size, first);
    endtask

    task automatic expect_error(input logic [31:0] expected);
        logic [31:0] observed;
        do read_reg(`REG_STATUS, observed); while ((observed & `STATUS_ERROR) == 0);
        read_reg(`REG_ERROR_CODE, observed);
        if (observed !== expected) $fatal(1,"error code %h, expected %h",observed,expected);
    endtask

    task automatic restart_job;
        logic [31:0] observed;
        write_reg(`REG_CTRL, `CTRL_CLEAR, 4'hf, 0);
        do read_reg(`REG_STATUS, observed); while ((observed & `STATUS_IDLE) == 0);
        write_reg(`REG_CTRL, `CTRL_START_JOB, 4'hf, 0);
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
    endtask

    initial begin
        repeat (3) @(negedge aclk);
        aresetn = 1;
        do read_reg(`REG_STATUS, readback); while ((readback & `STATUS_IDLE) == 0);
        read_reg(`REG_BUILD_ID_LO, readback);
        if (readback !== 32'h9abcdef0) $fatal(1,"build identity mismatch");
        write_reg(`REG_K, 32'h12340002, 4'h1, 0);
        read_reg(`REG_K, readback);
        if (readback !== 2) $fatal(1,"write strobes ignored");
        write_reg(`REG_W_LO, 1000, 4'hf, 0);
        write_reg(`REG_ACTIVE_MASK, 32'hffffffff, 4'hf, 0);
        write_reg(`REG_CTRL, `CTRL_CLEAR | `CTRL_START_JOB, 4'hf, 2);
        read_reg(`REG_STATUS, readback);
        if ((readback & `STATUS_IDLE) == 0) $fatal(1,"combined control write changed state");
        write_reg(`REG_CTRL, `CTRL_START_JOB, 4'hf, 0);
        write_reg(`REG_K, 4, 4'hf, 2);
        write_reg(`REG_BATCH_EVENTS, 1, 4'hf, 0);
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
        event_record(1, 0);
        read_beat(1, 0);
        read_beat(0, 1);
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
        event_record(2, 1000);
        read_beat(2, 0);
        read_beat(64'hffffffff, 1);
        read_reg(`REG_OUT_COUNT_LO, readback);
        if (readback !== 2) $fatal(1,"outputs were dropped or duplicated");
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
        beat(3, 1);
        expect_error(`ERR_BAD_FRAME);
        restart_job();
        event_record(4, 1000);
        read_beat(4, 0);
        read_beat(0, 1);
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
        event_record(5, 999);
        expect_error(`ERR_BAD_TIME);
        restart_job();
        beat(6, 0); beat(0, 0); beat(64'h100000040, 0); beat(1, 1);
        expect_error(`ERR_BAD_GROUP);
        restart_job();
        beat(7, 0); beat(0, 0); beat(64'h100000000, 0); beat(0, 1);
        expect_error(`ERR_BAD_MASK);
        restart_job();
        beat(8, 0); beat(0, 0); beat(64'h200000000, 0);
        expect_error(`ERR_BAD_FRAME);
        if (s_axis_tready) $fatal(1,"input still ready after a malformed beat");
        write_reg(`REG_CTRL, `CTRL_CLEAR, 4'hf, 0);
        do read_reg(`REG_STATUS, readback); while ((readback & `STATUS_IDLE) == 0);
        write_reg(`REG_CTRL, `CTRL_START_JOB, 4'hf, 0);
        stagger = 1;
        check_batch(1, 1);
        check_batch(7, 2);
        check_batch(64, 9);
        check_batch(1024, 73);
        read_reg(`REG_OUT_COUNT_LO, readback);
        if (readback !== 1096) $fatal(1,"batch outputs were dropped or duplicated");
        write_reg(`REG_BATCH_EVENTS, 1, 4'hf, 0);
        write_reg(`REG_CTRL, `CTRL_START_BATCH, 4'hf, 0);
        beat(1111, 0);
        @(negedge aclk); aresetn = 0;
        repeat (3) @(negedge aclk);
        aresetn = 1;
        do read_reg(`REG_STATUS, readback); while ((readback & `STATUS_IDLE) == 0);
        if (m_axis_tvalid || s_axis_tready) $fatal(1,"partial record survived reset");
        write_reg(`REG_K, 0, 4'hf, 0);
        write_reg(`REG_ACTIVE_MASK, 1, 4'hf, 0);
        write_reg(`REG_CTRL, `CTRL_START_JOB, 4'hf, 0);
        expect_error(`ERR_BAD_CONFIG);
        $display("LOGRATION_TOP_PASS");
        $finish;
    end
    initial begin
        #2000000;
        $fatal(1,"top test timed out");
    end
endmodule
