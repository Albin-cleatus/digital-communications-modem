// Digilent Basys 3 XC7A35T-1CPG236C, 100 MHz.
module basys3_fec_top(
    input wire clk, btnC,
    output wire [15:0] led
);
    (* ASYNC_REG = "TRUE" *) reg [1:0] reset_sync = 2'b00;
    always @(posedge clk or posedge btnC)
        if (btnC) reset_sync <= 2'b00;
        else reset_sync <= {reset_sync[0], 1'b1};
    wire rst = !reset_sync[1];
    wire done, fail, timeout, running;
    wire [10:0] count;
    reg [26:0] beat = 0;
    always @(posedge clk) beat <= beat + 1'b1;
    fec_bist test(clk, rst, done, fail, timeout, count, running);
    assign led = {done && !fail, running, 2'b00, beat[26], timeout, fail, count[10], count[7:0]};
endmodule
