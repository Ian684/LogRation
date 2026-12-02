`timescale 1ns/1ps
`include "abi_defs.svh"

module logration_top #(
    parameter integer P = 32, G = 64, KMAX = 8,
    parameter logic [63:0] BUILD_ID = 64'h0
) (
    input logic aclk, aresetn,
    input logic [7:0] s_axi_awaddr, s_axi_araddr,
    input logic [2:0] s_axi_awprot, s_axi_arprot,
    input logic s_axi_awvalid, s_axi_wvalid, s_axi_bready, s_axi_arvalid, s_axi_rready,
    input logic [31:0] s_axi_wdata,
    input logic [3:0] s_axi_wstrb,
    output logic s_axi_awready, s_axi_wready, s_axi_bvalid, s_axi_arready, s_axi_rvalid,
    output logic [1:0] s_axi_bresp, s_axi_rresp,
    output logic [31:0] s_axi_rdata,
    input logic [63:0] s_axis_tdata,
    input logic [7:0] s_axis_tkeep,
    input logic s_axis_tvalid, s_axis_tlast,
    output logic s_axis_tready,
    output logic [63:0] m_axis_tdata,
    output logic [7:0] m_axis_tkeep,
    output logic m_axis_tvalid, m_axis_tlast,
    input logic m_axis_tready
);
    localparam integer GW = (G < 2) ? 1 : $clog2(G);
    localparam integer CW = $clog2(KMAX+1);
    localparam logic [31:0] MASK = 32'hffff_ffff >> (32-P);
    typedef enum logic [2:0] {IDLE, CLEARING, JOB_READY, BATCH, FAILED} lifecycle;
    lifecycle state;
    logic wr, wr_allowed, rd_allowed;
    logic [7:0] wa, ra;
    logic [31:0] wd, rv, written, wmask;
    logic [3:0] strobe;
    logic [31:0] config_k, active_mask, batch_events, remaining, error_code;
    logic [63:0] window_ms, in_count, out_count, cycles, last_time;
    logic [63:0] parser_stalls, core_stalls, output_stalls, processed_count;
    logic seen_time, done, in_flight, clear, abort_job, done_evt;
    logic rec_valid, rec_fault, rec_match, engine_ready, engine_valid, pack_ready;
    logic [63:0] rec_id, rec_time, result_id;
    logic [31:0] rec_group, rec_retain, rec_error, control, status_word;
    logic [P-1:0] result_alerts;
    logic dispatch, rec_accept;

    registers csr (
        .clk(aclk), .rst_n(aresetn), .awaddr(s_axi_awaddr), .araddr(s_axi_araddr),
        .awvalid(s_axi_awvalid), .wvalid(s_axi_wvalid), .bready(s_axi_bready),
        .arvalid(s_axi_arvalid), .rready(s_axi_rready), .wdata(s_axi_wdata), .wstrb(s_axi_wstrb),
        .awready(s_axi_awready), .wready(s_axi_wready), .bvalid(s_axi_bvalid),
        .arready(s_axi_arready), .rvalid(s_axi_rvalid), .bresp(s_axi_bresp),
        .rresp(s_axi_rresp), .rdata(s_axi_rdata), .write_request(wr),
        .write_address(wa), .write_data(wd), .write_strobes(strobe), .write_allowed(wr_allowed),
        .read_address(ra), .read_allowed(rd_allowed), .read_value(rv)
    );
    assign wmask = {{8{strobe[3]}},{8{strobe[2]}},{8{strobe[1]}},{8{strobe[0]}}};
    assign written = wd & wmask;
    assign control = (wr && wa == `REG_CTRL) ? written : 0;
    // Clear and abort are always accepted as standalone commands.
    assign clear = control == `CTRL_CLEAR;
    assign abort_job = control == `CTRL_ABORT;
    assign status_word =
        (state == IDLE ? `STATUS_IDLE : 0) |
        (state == CLEARING || state == BATCH ? `STATUS_BUSY : 0) |
        (state == FAILED ? `STATUS_ERROR : 0) | (done ? `STATUS_DONE : 0) |
        (state == JOB_READY ? `STATUS_JOB_READY : 0);
    always_comb begin
        wr_allowed = 1;
        case (wa)
            `REG_CTRL:
                wr_allowed = written == 0 || written == `CTRL_CLEAR || written == `CTRL_ABORT ||
                    (written == `CTRL_START_JOB && state == IDLE && engine_ready) ||
                    (written == `CTRL_START_BATCH && state == JOB_READY);
            `REG_W_LO, `REG_W_HI, `REG_K, `REG_ACTIVE_MASK:
                wr_allowed = state == IDLE;
            `REG_BATCH_EVENTS: wr_allowed = state == IDLE || state == JOB_READY;
            default: wr_allowed = 0;
        endcase
        rd_allowed = 1;
        rv = 0;
        case (ra)
            `REG_STATUS: rv = status_word;
            `REG_ABI_VERSION: rv = `ABI_VERSION;
            `REG_BUILD_ID_LO: rv = BUILD_ID[31:0];
            `REG_BUILD_ID_HI: rv = BUILD_ID[63:32];
            `REG_PARAM_P: rv = P;
            `REG_PARAM_G: rv = G;
            `REG_PARAM_KMAX: rv = KMAX;
            `REG_W_LO: rv = window_ms[31:0];
            `REG_W_HI: rv = window_ms[63:32];
            `REG_K: rv = config_k;
            `REG_ACTIVE_MASK: rv = active_mask;
            `REG_BATCH_EVENTS: rv = batch_events;
            `REG_ERROR_CODE: rv = error_code;
            `REG_IN_COUNT_LO: rv = in_count[31:0];
            `REG_IN_COUNT_HI: rv = in_count[63:32];
            `REG_OUT_COUNT_LO: rv = out_count[31:0];
            `REG_OUT_COUNT_HI: rv = out_count[63:32];
            `REG_CYCLES_LO: rv = cycles[31:0];
            `REG_CYCLES_HI: rv = cycles[63:32];
            default: rd_allowed = 0;
        endcase
    end

    assign rec_error = rec_group >= G ? `ERR_BAD_GROUP :
                       (!rec_retain[0] || (rec_retain & ~active_mask) != 0) ? `ERR_BAD_MASK :
                       (seen_time && rec_time < last_time) ? `ERR_BAD_TIME : `ERR_OK;
    assign rec_accept = state == BATCH && !in_flight && engine_ready && pack_ready;
    assign dispatch = rec_valid && rec_accept && rec_error == 0;
    unpack input_record (
        .clk(aclk), .rst_n(aresetn), .clear(clear || abort_job),
        .enable(state == BATCH && !in_flight), .tdata(s_axis_tdata),
        .tkeep(s_axis_tkeep), .tvalid(s_axis_tvalid), .tlast(s_axis_tlast),
        .tready(s_axis_tready), .expect_last_event(remaining == 1),
        .valid(rec_valid), .ready(rec_accept), .fault(rec_fault),
        .event_id(rec_id), .timestamp(rec_time), .group_id(rec_group), .match_bit(rec_match), .retain(rec_retain)
    );
    policy_engine #(.P(P), .G(G), .KMAX(KMAX)) engine (
        .clk(aclk), .rst_n(aresetn), .clear(clear), .ready(engine_ready), .valid(dispatch),
        .event_id(rec_id), .timestamp(rec_time), .group_id(rec_group[GW-1:0]), .match_bit(rec_match),
        .retain(rec_retain[P-1:0]), .k(config_k[CW-1:0]), .window_ms(window_ms),
        .out_valid(engine_valid), .out_id(result_id), .alerts(result_alerts)
    );
    pack output_record (
        .clk(aclk), .rst_n(aresetn), .clear(clear || abort_job),
        .valid(engine_valid && state == BATCH), .ready(pack_ready), .event_id(result_id),
        .alerts(32'(result_alerts)), .status(16'b0), .last_record(remaining == 1),
        .tdata(m_axis_tdata), .tkeep(m_axis_tkeep), .tvalid(m_axis_tvalid),
        .tlast(m_axis_tlast), .tready(m_axis_tready), .event_emitted(done_evt)
    );

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            state <= CLEARING;
            window_ms <= 0;
            config_k <= 0;
            active_mask <= 0;
            batch_events <= 0;
            remaining <= 0;
            in_count <= 0;
            out_count <= 0;
            processed_count <= 0;
            cycles <= 0;
            parser_stalls <= 0;
            core_stalls <= 0;
            output_stalls <= 0;
            seen_time <= 0;
            error_code <= 0;
            in_flight <= 0;
            done <= 0;
        end else if (clear) begin
            state <= CLEARING;
            remaining <= 0;
            in_count <= 0;
            out_count <= 0;
            processed_count <= 0;
            cycles <= 0;
            parser_stalls <= 0;
            core_stalls <= 0;
            output_stalls <= 0;
            seen_time <= 0;
            error_code <= 0;
            in_flight <= 0;
            done <= 0;
        end else if (abort_job) begin
            state <= FAILED;
            error_code <= `ERR_INTERNAL_ERROR;
            done <= 0;
        end else begin
            if (wr && wr_allowed) begin
                case (wa)
                    `REG_W_LO: window_ms[31:0] <= (window_ms[31:0] & ~wmask) | written;
                    `REG_W_HI: window_ms[63:32] <= (window_ms[63:32] & ~wmask) | written;
                    `REG_K: config_k <= (config_k & ~wmask) | written;
                    `REG_ACTIVE_MASK: active_mask <= (active_mask & ~wmask) | written;
                    `REG_BATCH_EVENTS: batch_events <= (batch_events & ~wmask) | written;
                    default: ;
                endcase
            end
            case (state)
                CLEARING: if (engine_ready) state <= IDLE;
                IDLE: if (wr_allowed && control == `CTRL_START_JOB) begin
                    if (config_k == 0 || config_k > KMAX || !active_mask[0] || (active_mask & ~MASK) != 0) begin
                        error_code <= `ERR_BAD_CONFIG;
                        state <= FAILED;
                    end else state <= JOB_READY;
                end
                JOB_READY: if (wr_allowed && control == `CTRL_START_BATCH) begin
                    done <= 0;
                    if (batch_events == 0) begin
                        state <= FAILED;
                        error_code <= `ERR_BAD_CONFIG;
                    end else begin
                        state <= BATCH;
                        remaining <= batch_events;
                    end
                end
                BATCH: begin
                    cycles <= cycles + 1;
                    if (s_axis_tvalid && !s_axis_tready) parser_stalls <= parser_stalls + 1;
                    if (rec_valid && !rec_accept) core_stalls <= core_stalls + 1;
                    if (m_axis_tvalid && !m_axis_tready) output_stalls <= output_stalls + 1;
                    if (engine_valid) processed_count <= processed_count + 1;
                    if (rec_fault || (rec_valid && rec_accept && rec_error != 0)) begin
                        state <= FAILED;
                        error_code <= rec_fault ? `ERR_BAD_FRAME : rec_error;
                    end
                    if (dispatch) begin
                        in_count <= in_count + 1;
                        last_time <= rec_time;
                        seen_time <= 1;
                        in_flight <= 1;
                    end
                    if (done_evt) begin
                        out_count <= out_count + 1;
                        remaining <= remaining - 1;
                        in_flight <= 0;
                        if (remaining == 1) begin
                            state <= JOB_READY;
                            done <= 1;
                        end
                    end
                end
                FAILED: ;
                default: state <= FAILED;
            endcase
        end
    end
endmodule
