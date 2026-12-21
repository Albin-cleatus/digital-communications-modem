# Software Digital Communications Modem

[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![Python checks](https://github.com/Albin-cleatus/digital-communications-modem/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Albin-cleatus/digital-communications-modem/actions/workflows/ci.yml)

An end-to-end software simulation of a digital wireless communication link written in Python. This project simulates a complete transmitter, wireless channel impairments (AWGN, Carrier Frequency Offset, Phase Offset, Timing Delay, Multipath Fading), and receiver digital signal processing (DSP) algorithms.

![Modem Performance Dashboard](modem_dashboard.png)

## Key Features

* **Transmitter Pipeline:**
  * Custom packet framing (`Barker 13` preamble alignment, 16-bit payload length header, payload, `CRC32`, and Viterbi trellis tail bits).
  * **Forward Error Correction (FEC):** Rate $1/2$, Constraint Length $K=7$ NASA Convolutional Encoder.
  * **Symbol Mapping:** BPSK, QPSK, and 16-QAM constellation mapping with Gray coding.
  * **Pulse Shaping:** Root-Raised Cosine (RRC) filter ($\alpha=0.35$).

* **Channel Engine:**
  * Additive White Gaussian Noise (AWGN) calibrated to nominal transmit $E_b/N_0$ (dB). Fading lowers received signal energy without lowering receiver noise power.
  * Carrier Frequency Offset (CFO) and static Phase Offset simulation.
  * Fractional sample timing delay, fixed multipath taps and optional block Rayleigh fading models.

* **Receiver DSP Pipeline:**
  * **Matched Filter:** RRC matched filtering to maximize SNR.
  * **Coarse Acquisition:** Joint preamble timing (quarter-sample grid, windowed-sinc interpolation), frequency search (−500 to +500 Hz in 5 Hz steps) and complex gain estimation in the expected frame-start window.
  * **Fine Carrier Tracking:** Second-order decision-directed carrier loop updated at symbol sampling instants.
  * **Viterbi Decoder:** Hard-decision Viterbi decoder for convolutional code recovery.
  * **Data Validation:** Automatic CRC32 checksum verification.

---

## Directory Structure

```
digital_modem/
├── __init__.py      # Package initialization
├── utils.py         # Bit/byte conversion, CRC32, RRC filter generator
├── tx.py            # Framing, Convolutional Encoder, Symbol Mapping, RRC Pulse Shaping
├── channel.py       # AWGN, CFO, Phase Offset, Timing Delay, Fading models
├── rx.py            # Matched Filter, CFO Estimator, Costas Loop, Viterbi Decoder
└── metrics.py       # BER Monte Carlo simulation & Dashboard plotter
main.py              # End-to-end execution demonstration script
README.md            # Documentation
```

---

## Usage Instructions

### Prerequisites
Python 3.11 and 3.12 are exercised by CI. Install the required packages:
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

For Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

### Running the End-to-End Simulation
Execute the default QPSK/FEC modem pipeline and generate diagnostic plots:
```bash
python main.py --seed 42 --output modem_dashboard.png
```

---

## Reproducible packet demonstration

The default seed is 42. The default experiment uses $E_b/N_0 = 14.0\text{ dB}$, CFO = $150.0\text{ Hz}$ and phase offset = $0.50\text{ rad}$. The CLI reports the CRC32 result and byte-for-byte payload comparison and exits with code 0 only when both pass. Other noise realizations or lower signal quality can fail packet recovery.

For a quick verification without plotting or a BER sweep:

```bash
python main.py --seed 42 --no-dashboard
```

Use `--eb-no-db` (−100 to 100 dB) to vary channel noise and `--help` to list options. Seeded channel noise and dashboard sweeps are repeatable within the same numerical environment. Processing times vary. Use a separate `--output` path to preserve the checked-in sample dashboard. The dashboard compares a small uncoded simulated frame-bit error-rate sweep (including overhead, with missing expected bits counted as errors) with ideal uncoded QPSK in AWGN. A zero-observed-error point is shown as an open downward triangle at the one-error-in-N-bit reference level. It is an engineering illustration; reliable low BER estimates require substantially more independent frames and a confidence analysis.

## Regression tests

```bash
python -m unittest discover -s tests -v
```

Tests cover bit conversion, RRC normalization, delay alignment, constellation mapping, length-delimited CRC parsing, Hamming-distance Viterbi decoding, seeded channel reproducibility, packet receiver state, and deterministic CLI acceptance and failure reporting. Clean-channel packet recovery is verified for BPSK, QPSK and 16-QAM at 4, 8 and 12 samples/symbol, with and without FEC, with carrier offsets of −450, 0, 150 and 450 Hz and a complex gain of amplitude 0.25 and phase 0.5 radians. Another 36 deterministic uncoded cases use CFO 350 Hz, phase 0.5 radians and timing offsets of ±0.75 sample or ±1 symbol on a byte ramp payload. They check exact packet recovery, estimated timing and CFO within 10 Hz. Quarter-sample acquisition corrected two 16-QAM failures previously observed at four samples/symbol with the ±0.75-sample offsets. The receiver uses a finite, expected packet-start window and estimates a fixed timing offset; it does not perform blind burst detection or continuous sample-clock recovery. The short preamble limits frequency and gain estimation accuracy in noise, particularly for 16-QAM. Multipath equalization, robust noisy 16-QAM acquisition and RF hardware verification remain untested engineering work.

## FPGA validation (bounded transmitter stage)

The optional Basys 3 target implements the software modem's K=7 convolutional encoder as streaming Verilog and compares 1,024 bit pairs against an independent reference trace. It is not an FPGA port of the complete modem. See [FPGA validation and hardware bring-up](docs/fpga-validation.md) and run `make -f Makefile.fpga check` for the software/RTL cross-check, simulation and Artix-7 mapping. Vivado implementation, timing closure and physical board results remain pending.

## Maintenance and licensing

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Security reporting](SECURITY.md) · [MIT license](LICENSE) · [Provenance](NOTICE.md)

Original repository material is licensed under MIT; external dependencies retain their respective terms. The primary maintainer is Albin Cleatus. Report actual defects with reproducible evidence.
