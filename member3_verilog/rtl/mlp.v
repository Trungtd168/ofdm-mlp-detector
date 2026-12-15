`timescale 1ns/1ps
module rom_bank #(parameter FILE_NAME="w0.mem", WIDTH=16, AW=15)(
    input clk, input [AW-1:0] addr, output reg signed [WIDTH-1:0] q);
    (* rom_style="block" *) reg [WIDTH-1:0] mem [0:(1<<AW)-1];
    initial $readmemh(FILE_NAME, mem);
    always @(posedge clk) q <= mem[addr];
endmodule

module detector(
    input clk, rst, in_valid, input signed [15:0] sample,
    output ready, output reg out_valid, output reg [0:127] bits,
    output [0:111] data_bits, output debug_valid, output signed [47:0] debug_acc);
    localparam LOAD=0, SEED=1, ISSUE=2, DRAIN=3, COMMIT=4;
    reg [2:0] state, pipe;
    reg [1:0] layer;
    reg [9:0] idx, neuron;
    reg [19:0] wa;
    reg [10:0] ba, base;
    reg [4:0] bank;
    reg signed [47:0] acc;
    reg signed [31:0] product;
    reg signed [15:0] weight, xq, xdelay;
    wire signed [31:0] bias;
    wire signed [15:0] wq [0:17];
    wire [9:0] last_input = layer==0 ? 127 : layer==1 ? 599 : layer==2 ? 303 : 119;
    wire [9:0] last_output = layer==0 ? 599 : layer==1 ? 303 : layer==2 ? 959 : 127;

    function signed [15:0] activate;
        input signed [47:0] a;
        input shift16;
        reg signed [47:0] rounded;
        begin
            rounded = shift16 ? (a >>> 16) : (a >>> 15);
            if (shift16 ? a[15] : a[14]) rounded = rounded + 1;
            activate = rounded < 0 ? 0 : rounded > 32767 ? 32767 : rounded[15:0];
        end
    endfunction

    rom_bank #("w0.mem") w0(clk, wa[14:0], wq[0]);
    rom_bank #("w1.mem") w1(clk, wa[14:0], wq[1]);
    rom_bank #("w2.mem") w2(clk, wa[14:0], wq[2]);
    rom_bank #("w3.mem") w3(clk, wa[14:0], wq[3]);
    rom_bank #("w4.mem") w4(clk, wa[14:0], wq[4]);
    rom_bank #("w5.mem") w5(clk, wa[14:0], wq[5]);
    rom_bank #("w6.mem") w6(clk, wa[14:0], wq[6]);
    rom_bank #("w7.mem") w7(clk, wa[14:0], wq[7]);
    rom_bank #("w8.mem") w8(clk, wa[14:0], wq[8]);
    rom_bank #("w9.mem") w9(clk, wa[14:0], wq[9]);
    rom_bank #("w10.mem") w10(clk, wa[14:0], wq[10]);
    rom_bank #("w11.mem") w11(clk, wa[14:0], wq[11]);
    rom_bank #("w12.mem") w12(clk, wa[14:0], wq[12]);
    rom_bank #("w13.mem") w13(clk, wa[14:0], wq[13]);
    rom_bank #("w14.mem") w14(clk, wa[14:0], wq[14]);
    rom_bank #("w15.mem") w15(clk, wa[14:0], wq[15]);
    rom_bank #("w16.mem") w16(clk, wa[14:0], wq[16]);
    rom_bank #("w17.mem") w17(clk, wa[14:0], wq[17]);
    rom_bank #("b0.mem",32,11) b0(clk, ba, bias);
    assign ready = state==LOAD && !rst;
    assign debug_valid = state==COMMIT;
    assign debug_acc = acc;
    // Skip the first QPSK pair of each branch.
    genvar k;
    generate for (k=0;k<8;k=k+1) begin : extract
        assign data_bits[14*k +: 14] = bits[16*k+2 +: 14];
    end endgenerate

    // Alternate activation buffers between the two halves of RAM.
    reg signed [15:0] ram [0:2047];
    wire [10:0] dst = state==LOAD ? {1'b0,idx} : {~layer[0],neuron};
    wire [10:0] src = base + idx;
    wire we = ready ? in_valid : (!rst && state==COMMIT && layer!=3);
    always @(posedge clk) begin
        if (we) ram[dst] <= state==LOAD ? sample : activate(acc,layer==1);
        xq <= ram[src];
        bank <= wa[19:15];
        weight <= wq[bank];
        xdelay <= xq;
        product <= weight*xdelay;
    end

    always @(posedge clk) begin
        out_valid <= 0;
        if (rst) begin
            state <= LOAD;
            idx <= 0;
            layer <= 0;
            neuron <= 0;
            wa <= 0;
            ba <= 0;
            base <= 0;
            pipe <= 0;
            acc <= 0;
            bits <= 0;
        end else begin
            // Valid follows synchronous ROM, bank selection and multiply.
            pipe <= {pipe[1:0],state==ISSUE};
            if (pipe[2]) acc <= acc + product;
            case (state)
                LOAD: if (in_valid) begin
                    if (idx==127) begin
                        idx <= 0;
                        state <= SEED;
                    end else idx <= idx+1;
                end
                SEED: begin
                    acc <= bias;
                    state <= ISSUE;
                end
                ISSUE: begin
                    wa <= wa+1;
                    if (idx==last_input) begin
                        idx <= 0;
                        state <= DRAIN;
                        if (ba<1991) ba <= ba+1;
                    end else idx <= idx+1;
                end
                DRAIN: if (pipe==3'b100) state <= COMMIT;
                COMMIT: begin
                    if (layer==3) bits[neuron[6:0]] <= ~acc[47];
                    state <= SEED;
                    if (neuron==last_output) begin
                        neuron <= 0;
                        layer <= layer+1;
                        base <= layer[0] ? 0 : 1024;
                        if (layer==3) begin
                            state <= LOAD;
                            wa <= 0;
                            ba <= 0;
                            out_valid <= 1;
                        end
                    end else begin
                        neuron <= neuron+1;
                        if (layer==3 && neuron[3:0]==15) base <= base+120;
                    end
                end
            endcase
        end
    end
endmodule

module mlp(input clk, rst, in_valid, input signed [15:0] sample,
           output ready, out_valid, output [0:111] data_bits);
    detector core(clk,rst,in_valid,sample,ready,out_valid,,data_bits,,);
endmodule
