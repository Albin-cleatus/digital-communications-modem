`timescale 1ns/1ps
module basys3_fec_tb;
    reg clk=0, btnC=0;
    always #5 clk=~clk;
    wire [15:0] led;
    basys3_fec_top dut(clk, btnC, led);
    integer i;
    reg [2:0] first_word;
    task automatic restart;
        begin
            @(negedge clk); btnC=1;
            repeat(3) @(posedge clk);
            #1;
            if (led[15:14]!==2'b00 || led[10:0]!==11'b0) $fatal(1,"reset LEDs");
            @(negedge clk); btnC=0;
        end
    endtask
    task automatic await_done;
        integer n;
        begin
            repeat(4) @(posedge clk);
            n=0;
            while (led[14]===1'b1 && n<9000) begin @(posedge clk); #1; n=n+1; end
            #1;
        end
    endtask
    task automatic expect_pass;
        if (led[15:14]!==2'b10 || led[10:0]!==11'h100) $fatal(1,"expected PASS, got %h",led);
    endtask
    task automatic expect_failure(input [10:0] expected);
        if (led[15:14]!==2'b00 || led[10:0]!==expected) $fatal(1,"expected FAIL, got %h",led);
    endtask
    initial begin
        await_done(); expect_pass();
        repeat(8) begin @(posedge clk); #1; expect_pass(); end
        restart(); await_done(); expect_pass();
        restart(); first_word=dut.test.rom[0]; dut.test.rom[0][0]=~dut.test.rom[0][0];
        await_done(); expect_failure(11'h200);
        restart(); dut.test.rom[0]=first_word;
        await_done(); expect_pass();
        restart(); force dut.test.out_ready=1'b0;
        await_done(); expect_failure(11'h600);
        restart(); release dut.test.out_ready;
        await_done(); expect_pass();
        restart(); for(i=0;i<1024;i=i+1) dut.test.rom[i]=0;
        await_done(); expect_failure(11'h200);
        repeat(8) begin @(posedge clk); #1; expect_failure(11'h200); end
        $display("PASS Basys 3 FEC BIST: power-on, rerun, mismatch, watchdog, recovery, empty ROM");
        $finish;
    end
    initial begin #500000; $fatal(1,"board test timeout"); end
endmodule
