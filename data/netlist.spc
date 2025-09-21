* Sample Hierarchical Transistor-Level Netlist
* Top level without .subckt definition and no .ends
* Technology: Generic 45nm

* =================================================================
* Library Cells - Subckt Definitions
* =================================================================

* Inverter
.subckt INV in out vdd gnd
mp0 out in vdd vdd pmos w=0.5u l=45n
mn0 out in gnd gnd nmos w=0.25u l=45n
.ends

* 2-input NAND
.subckt NAND2 a b out vdd gnd
mp0 out a vdd vdd pmos w=0.5u l=45n
mp1 out b vdd vdd pmos w=0.5u l=45n
mn0 out a n1 gnd nmos w=0.5u l=45n
mn1 n1 b gnd gnd nmos w=0.25u l=45n
.ends

* 2-input NOR
.subckt NOR2 a b out vdd gnd
mp0 n1 a vdd vdd pmos w=1.0u l=45n
mp1 out b n1 vdd pmos w=1.0u l=45n
mn0 out a gnd gnd nmos w=0.25u l=45n
mn1 out b gnd gnd nmos w=0.25u l=45n
.ends

* Buffer
.subckt BUF in out vdd gnd
X0 in n1 vdd gnd INV
X1 n1 out vdd gnd INV
.ends

* 2-to-1 Multiplexer
.subckt MUX2 a b sel out vdd gnd
X0 sel sel_bar vdd gnd INV
mp0 n1 sel a vdd pmos w=0.5u l=45n
mp1 n1 sel_bar b vdd pmos w=0.5u l=45n
mn0 n1 sel_bar a gnd nmos w=0.25u l=45n
mn1 n1 sel b gnd nmos w=0.25u l=45n
X1 n1 out vdd gnd BUF
.ends

* D-Latch
.subckt DLATCH d clk q q_bar vdd gnd
X0 clk clk_bar vdd gnd INV
mp0 n1 clk_bar d vdd pmos w=0.5u l=45n
mp1 n1 clk q vdd pmos w=0.5u l=45n
mn0 n1 clk d gnd nmos w=0.25u l=45n
mn1 n1 clk_bar q gnd nmos w=0.25u l=45n
X1 n1 q vdd gnd INV
X2 q q_bar vdd gnd INV
.ends

* XOR Gate
.subckt XOR2 a b out vdd gnd
X0 a b n1 vdd gnd NAND2
X1 a n1 n2 vdd gnd NAND2
X2 b n1 n3 vdd gnd NAND2
X3 n2 n3 out vdd gnd NAND2
.ends

* Half Adder
.subckt HALF_ADDER a b sum carry vdd gnd
X0 a b sum vdd gnd XOR2
X1 a b n1 vdd gnd NAND2
X2 n1 carry vdd gnd INV
.ends

* Full Adder
.subckt FULL_ADDER a b cin sum cout vdd gnd
X0 a b s1 c1 vdd gnd HALF_ADDER
X1 s1 cin sum c2 vdd gnd HALF_ADDER
X2 c1 c2 cout vdd gnd NOR2
X3 cout n1 vdd gnd INV
.ends

* 4-bit Register
.subckt REG4 d0 d1 d2 d3 clk q0 q1 q2 q3 vdd gnd
X0 d0 clk q0 qb0 vdd gnd DLATCH
X1 d1 clk q1 qb1 vdd gnd DLATCH
X2 d2 clk q2 qb2 vdd gnd DLATCH
X3 d3 clk q3 qb3 vdd gnd DLATCH
.ends

* =================================================================
* TOP LEVEL - No .subckt definition, No .ends
* Direct instance and transistor declarations
* =================================================================

* Power connections
.connect vint vdd_supply
.connect vss ground

* Global signals
.global vint vss clk rst_n

* Input buffers
X_IN_BUF0 in0_pad in0_int vint vss BUF
X_IN_BUF1 in1_pad in1_int vint vss BUF
X_IN_BUF2 in2_pad in2_int vint vss BUF
X_IN_BUF3 in3_pad in3_int vint vss BUF

* Input registers
X_REG_IN0 in0_int in1_int in2_int in3_int clk r0 r1 r2 r3 vint vss REG4

* Processing logic - direct transistors at top level
* Custom logic gate
mp_top0 internal_n1 r0 vint vint pmos w=1u l=45n
mp_top1 internal_n1 r1 vint vint pmos w=1u l=45n
mn_top0 internal_n1 r0 internal_n2 vss nmos w=0.5u l=45n
mn_top1 internal_n2 r1 vss vss nmos w=0.5u l=45n

* More processing blocks
X_LOGIC0 r0 r2 internal_n1 logic_out0 vint vss MUX2
X_LOGIC1 r1 r3 internal_n1 logic_out1 vint vss MUX2

* Arithmetic units
X_ADD0 logic_out0 logic_out1 carry_in sum0 carry0 vint vss FULL_ADDER
X_ADD1 r2 r3 carry0 sum1 carry_out vint vss FULL_ADDER

* Output processing
X_OUT_MUX0 sum0 logic_out0 sel0 out_int0 vint vss MUX2
X_OUT_MUX1 sum1 logic_out1 sel1 out_int1 vint vss MUX2

* Output registers
X_REG_OUT out_int0 out_int1 sum0 sum1 clk q0 q1 q2 q3 vint vss REG4

* Output buffers
X_OUT_BUF0 q0 out0_pad vint vss BUF
X_OUT_BUF1 q1 out1_pad vint vss BUF
X_OUT_BUF2 q2 out2_pad vint vss BUF
X_OUT_BUF3 q3 out3_pad vint vss BUF

* Additional top-level transistors for control logic
mp_ctrl0 ctrl_sig0 clk vint vint pmos w=0.8u l=45n
mn_ctrl0 ctrl_sig0 clk ctrl_sig1 vss nmos w=0.4u l=45n
mp_ctrl1 ctrl_sig1 rst_n vint vint pmos w=0.8u l=45n
mn_ctrl1 ctrl_sig1 rst_n vss vss nmos w=0.4u l=45n

* Decoupling capacitors (optional)
* C_decap0 vint vss cap=1p
* C_decap1 vint vss cap=1p

* End of netlist - no .ends statement