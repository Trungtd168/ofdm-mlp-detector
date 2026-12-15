`timescale 1ns/1ps
module test #(parameter count=1);
    reg clk=0, rst=1, iv=0;
    reg signed [15:0] sample=0;
    wire ready, ov, dv;
    wire [0:127] bits;
    wire [0:111] data_bits;
    wire signed [47:0] acc;
    reg [14:0] ra=0;
    wire [15:0] rq;
    reg [15:0] inputs [0:2047];
    reg [0:127] expected [0:15];
    reg [0:111] payload [0:15];
    reg [47:0] trace [0:1991];
    integer symbol, j, cycles, n, s;
    always #5 clk=~clk;
    detector dut(clk,rst,iv,sample,ready,ov,bits,data_bits,dv,acc);
    rom_bank probe(clk,ra,rq);
    task tick;
        begin @(posedge clk); #1; end
    endtask
    task check;
        input ok;
        input [8*48-1:0] label;
        begin
            if (ok !== 1'b1) begin
                $display("FAIL %s symbol=%d cycles=%d neuron=%d acc=%h",label,symbol,cycles,n,acc);
                $finish;
            end
        end
    endtask
    initial begin
        $readmemh("../../member2_fixed_point/vectors/vectors_input.hex",inputs);
        $readmemb("../../member2_fixed_point/vectors/vectors_expected_128.txt",expected);
        $readmemb("../../member2_fixed_point/vectors/vectors_expected.txt",payload);
        $readmemh("trace.hex",trace);
        check(count==1 || count==16,"count");
        tick;
        check(rq==16'hf6cf && !ready && !ov,"reset and ROM");
        ra=1; #1;
        check(rq==16'hf6cf,"synchronous read");
        tick;
        check(rq==16'hed26,"second word");
        for (s=15;s<=16;s=s+1) begin
            check(dut.activate((48'sd1<<(s-1))-1,s==16)==0,"below half");
            check(dut.activate(48'sd1<<(s-1),s==16)==1,"round up");
            check(dut.activate(-48'sd1<<s,s==16)==0,"ReLU");
            check(dut.activate(48'sd32768<<s,s==16)==32767,"saturation");
        end
        for (j=0;j<2;j=j+1) begin
            rst=0; iv=1; sample=16'h8000;
            repeat(5+140*j) tick;
            if (j) check(!ready,"busy");
            rst=1; tick;
            check(!ov && !dv,"abort");
        end
        rst=0; #1;
        for (symbol=0;symbol<count;symbol=symbol+1) begin
            for (j=0;j<128;j=j+1) begin
                if (symbol==0 && j==57) begin iv=0; tick; end
                check(ready,"input ready");
                sample=inputs[128*symbol+j];
                check(^sample !== 1'bx,"input");
                iv=1; tick;
                check(!ov,"premature output");
            end
            iv=0; cycles=0; n=0;
            while (ov!==1'b1) begin
                check(!ready && !ov && cycles<580000,"handshake or timeout");
                tick;
                cycles=cycles+1;
                check(dv===0 || dv===1,"debug valid");
                if (dv) begin
                    check(^acc !== 1'bx,"unknown accumulator");
                    if (symbol==0) check(acc==trace[n],"accumulator mismatch");
                    n=n+1;
                end
            end
            check(bits==expected[symbol],"128 bits");
            check(data_bits==payload[symbol],"112 bits");
            check(n==1992 && cycles==576360 && ready,"latency");
            $display("symbol=%0d cycles=%0d matched 128/128 and 112/112",symbol,cycles);
        end
        tick;
        check(!ov,"output pulse");
        $display("PASS symbols=%0d samples=%0d data=%0d",count,count*128,count*112);
        $finish;
    end
endmodule
