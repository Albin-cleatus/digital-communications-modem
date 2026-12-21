// Streaming rate-1/2 K=7 encoder, bit-exact with digital_modem.tx.
// Pair bit [1] is poly1 (171 octal); bit [0] is poly2 (133 octal).
// One pair per accepted input bit; reset flushes history and pending output.
module conv_encoder_k7(
    input wire clk, rst,
    input wire in_valid, in_bit,
    output wire in_ready,
    output wire out_valid,
    output reg [1:0] out_pair,
    input wire out_ready
);
    reg [5:0] history;
    reg pending;
    wire [6:0] window_bits = {history, in_bit};
    assign in_ready = !rst && (!pending || out_ready);
    assign out_valid = !rst && pending;
    always @(posedge clk) begin
        if (rst) begin
            history <= 0;
            pending <= 0;
            out_pair <= 0;
        end else if (in_ready) begin
            pending <= in_valid;
            if (in_valid) begin
                history <= window_bits[5:0];
                out_pair <= {^(window_bits & 7'b1111001),
                             ^(window_bits & 7'b1011011)};
            end
        end
    end
endmodule
