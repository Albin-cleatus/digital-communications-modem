// One transaction at a time; compare both output bits with an independently
// generated golden ROM. A sticky watchdog and first impulse sentinel fail closed.
module fec_bist #(
    parameter ROM_FILE = "fpga/vectors/fec1024.mem"
)(
    input wire clk, rst,
    output reg done, fail, timeout,
    output reg [10:0] count,
    output wire running
);
    reg [2:0] rom [0:1023];
    initial $readmemh(ROM_FILE, rom);
    reg [2:0] word;
    reg [1:0] phase;
    localparam FETCH = 0, SEND = 1, WAIT_OUT = 2, DRAIN = 3;
    reg [2:0] drain;
    reg [13:0] cycles;
    wire in_ready, out_valid;
    wire [1:0] out_pair;
    wire in_valid = !rst && !done && phase == SEND;
    wire out_ready = !rst && !done && phase == WAIT_OUT && cycles[1:0] != 2'b11;
    assign running = !rst && !done;
    conv_encoder_k7 dut(clk, rst, in_valid, word[2], in_ready, out_valid, out_pair, out_ready);

    always @(posedge clk) if (!rst && !done && phase == FETCH)
        word <= rom[count[9:0]];

    always @(posedge clk) begin
        if (rst) begin
            done <= 0; fail <= 0; timeout <= 0; count <= 0;
            phase <= FETCH; cycles <= 0; drain <= 0;
        end else if (!done) begin
            cycles <= cycles + 1'b1;
            if (cycles == 14'd8191) begin
                done <= 1; fail <= 1; timeout <= 1;
            end else case (phase)
                FETCH: phase <= SEND;
                SEND: if (in_ready) phase <= WAIT_OUT;
                WAIT_OUT: if (out_valid && out_ready) begin
                    if ((out_pair == word[1:0] && (count != 0 || word == 3'b111)) !== 1'b1) begin
                        done <= 1; fail <= 1;
                    end else begin
                        count <= count + 1'b1;
                        if (count == 11'd1023) phase <= DRAIN;
                        else phase <= FETCH;
                    end
                end
                DRAIN: begin
                    if (out_valid !== 1'b0) begin
                        done <= 1; fail <= 1;
                    end else if (drain == 3) done <= 1;
                    else drain <= drain + 1'b1;
                end
                default: begin done <= 1; fail <= 1; end
            endcase
        end
    end
endmodule
