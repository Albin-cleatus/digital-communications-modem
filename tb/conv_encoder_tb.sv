`timescale 1ns/1ps
module conv_encoder_tb;
    reg clk=0, rst=1, in_valid=0, in_bit=0, out_ready=0;
    always #5 clk=~clk;
    wire in_ready, out_valid;
    wire [1:0] out_pair;
    conv_encoder_k7 dut(clk,rst,in_valid,in_bit,in_ready,out_valid,out_pair,out_ready);
    reg [2:0] words[0:1023];
    integer sent, received, cycles, stalled, simultaneous, idle;
    reg previous_stall;
    reg [1:0] previous_pair;
    reg [31:0] prng;
    initial begin
        $readmemh("fpga/vectors/fec1024.mem",words);
        repeat(3) @(negedge clk);
        rst=0;
        // Fill one pending pair, then assert reset while the consumer is blocked.
        in_valid=1; in_bit=1; out_ready=0;
        @(negedge clk);
        if (out_valid!==1'b1 || out_pair!==2'b11) $fatal(1,"missing pending pair");
        rst=1;
        #1;
        if (in_ready!==1'b0 || out_valid!==1'b0) $fatal(1,"reset handshake masking");
        @(negedge clk);
        rst=0; in_valid=0;
        if (out_valid!==1'b0) $fatal(1,"reset did not flush pending pair");

        sent=0; received=0; cycles=0; stalled=0; simultaneous=0; idle=0;
        previous_stall=0; prng=32'h7c3a5af1;
        while (received<1024 && cycles<10000) begin
            @(negedge clk);
            prng={prng[30:0],prng[31]^prng[21]^prng[1]^prng[0]};
            out_ready=prng[2] || prng[4];
            // Preserve a blocked source's valid and data; introduce gaps otherwise.
            if (!in_valid) begin
                in_valid=sent<1024 && (prng[0] || prng[3]);
                if (sent<1024) in_bit=words[sent][2];
            end
            @(posedge clk);
            if (previous_stall && (out_valid!==1'b1 || out_pair!==previous_pair))
                $fatal(1,"output changed under stall");
            if (out_valid && out_ready) begin
                if (out_pair!==words[received][1:0]) $fatal(1,"pair mismatch %0d",received);
                received=received+1;
            end
            if (in_valid && in_ready) begin
                sent=sent+1;
                // Release after the clock edge to avoid racing DUT.
            end
            if (in_valid && in_ready && out_valid && out_ready) simultaneous=simultaneous+1;
            if (!in_valid) idle=idle+1;
            previous_stall=out_valid&&!out_ready;
            previous_pair=out_pair;
            if (previous_stall) stalled=stalled+1;
            cycles=cycles+1;
            if (in_valid && in_ready) begin
                #1; in_valid=0;
            end
        end
        if (sent!=1024 || received!=1024 || stalled==0 || idle==0 || simultaneous==0)
            $fatal(1,"completion or coverage failure: sent=%0d received=%0d stalled=%0d idle=%0d overlap=%0d",sent,received,stalled,idle,simultaneous);
        @(negedge clk); in_valid=0; out_ready=1;
        repeat(4) begin @(posedge clk); #1; if (out_valid!==1'b0) $fatal(1,"extra pair"); end
        $display("PASS FEC stream 1024 pairs, stalls=%0d gaps=%0d simultaneous=%0d",stalled,idle,simultaneous);
        $finish;
    end
    initial begin #200000; $fatal(1,"test timeout"); end
endmodule
