# Basys 3 validation target: convolutional FEC encoder

Status: RTL/simulation/technology-mapping checks, not completed physical board trial. This is a **single digital transmitter stage** implementing the existing software modem's rate-1/2 K=7 encoder (171 and 133 octal polynomials), not a complete modem on FPGA, a Viterbi decoder, RF transceiver, or on-air demonstration.

## Interface and vectors

`rtl/conv_encoder_k7.v` accepts one binary bit on `in_valid && in_ready` at each rising edge, and outputs one corresponding pair on `out_valid && out_ready`. Pair bit 1 is the software's first encoded bit (171 octal); pair bit 0 is the second (133 octal). State advances only on an accepted bit. Output remains stable under backpressure. Assert synchronous active-high reset between independent frames to clear history and pending output. The producer supplies the existing modem's eight tail zeros when needed; the RTL does not insert framing, CRC, preamble or tail bits.

`python3 scripts/gen_fec_vectors.py --check` reproduces a 1,024-step trace using direct tap-list GF(2) convolution independent of the RTL and cross-checks every pair against `digital_modem.tx.ConvolutionalEncoder`. Every possible seven-bit state/input window appears, including initial impulse, random bits and eight zero tail bits. The golden three-bit word holds input at bit 2 and pair at bits 1:0. The first word must be 7, ensuring an all-zero/unloaded ROM cannot silently pass.

The streaming RTL test exercises source gaps, sink stalls, overlap, reset while output pending, exact pair order, and no extra output. The board BIST test exercises power-on, button rerun, corruption, timeout, recovery, a zeroed ROM, and sticky status. These are simulations; Yosys Artix-7 mapping is an estimate, not Vivado fit or timing closure.

## Reproduce

From repository root (Python deps and open-source HDL tools as in CI):

```sh
python -m pip install -r requirements.txt
make -f Makefile.fpga check
vivado -mode batch -source fpga/basys3/build.tcl
```

Target: Digilent Basys 3 XC7A35T-1CPG236C, its 100 MHz oscillator. Use Vivado with Artix-7 device support. Pin assignments are from [Digilent's Basys 3 master XDC](https://github.com/Digilent/Basys3/blob/master/Resources/XDC/Basys3_Master.xdc). No external connections or RF hardware required. Check the board marking, device and pin mapping, obtain laboratory permission, and review `build/basys3/{utilization,timing,drc}.rpt`. Check 10 ns setup/hold slack, exceptions (only human-facing I/O and asynchronous button), no unresolved critical warnings, and the ROM initialization report. The script refuses a missing/malformed ROM, stale bitstream, absent timing paths or negative slack; successful implementation is still pending a real Vivado run.

Set JP1 to JTAG, connect the PROG USB cable and power the board. Program volatile configuration only:

```sh
vivado -mode batch -source fpga/basys3/program.tcl
```

The test starts at configuration; press then release centre button to rerun. LD15 PASS, LD14 running, LD11 heartbeat, LD10 timeout, LD9 FAIL, LD8 all 1,024 pairs retired, LD7–0 modulo-256 progress. For acceptance LD15 and LD8 are on, LD11 blinks, every other LED is off. Ten button-reset trials and a power-cycle/reprogram trial must repeat success. The BIST is intentionally serialized and is not a throughput or Fmax benchmark.

## Hardware evidence — NOT YET EXECUTED

| Field | Actual result |
|---|---|
| Date/operator, board marking and JTAG ID | Pending |
| Repository commit and Vivado version | Pending |
| Bitstream SHA256 and reports | Pending |
| Routed LUT/FF/BRAM/DSP utilization | Pending |
| Setup/hold WNS at requested 100 MHz | Pending |
| Reviewed timing exceptions / DRC | Pending |
| All 1,024 comparisons and LED acceptance | Pending |
| Ten reset reruns, power-cycle and reprogram | Pending |
| Photos / video | Pending |

Record failures as well as passes; no physical verification claim until this record has actual observed evidence. The remaining receiver, pulse shaping, channel model, and RF interface are not ported. Future FPGA modules should be independently fixed-point specified and checked before integration; analog RF requires suitable converters/radio front-end equipment.
