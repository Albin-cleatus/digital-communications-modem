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
  * Additive White Gaussian Noise (AWGN) calibrated to target $E_b/N_0$ (dB).
  * Carrier Frequency Offset (CFO) and static Phase Offset simulation.
  * Fractional sample timing delay, fixed multipath taps and optional block Rayleigh fading models.

* **Receiver DSP Pipeline:**
  * **Matched Filter:** RRC matched filtering to maximize SNR.
  * **Coarse Frequency Offset Estimation:** Preamble frequency search and baseband de-rotation.
  * **Frame Synchronization:** Sample-accurate Barker cross-correlation preamble detection.
  * **Fine Carrier Tracking:** 2nd-Order Costas Loop Phase-Locked Loop (PLL).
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

Use `--eb-no-db` (−100 to 100 dB) to vary channel noise and `--help` to list options. Seeded channel noise and dashboard sweeps are repeatable within the same numerical environment. Processing times vary. Use a separate `--output` path to preserve the checked-in sample dashboard. The dashboard compares a small uncoded simulated frame-bit error-rate sweep (including overhead, with missing expected bits counted as errors) with ideal uncoded QPSK in AWGN. It is an engineering illustration.

## Regression tests

```bash
python -m unittest discover -s tests -v
```

Tests cover bit conversion, RRC normalization, delay alignment, constellation mapping, length-delimited CRC parsing, Hamming-distance Viterbi decoding, seeded channel reproducibility, packet receiver state, and deterministic CLI acceptance and failure reporting. The dashboard is a sample output, not a guarantee of successful reception for every random noise realization. This is a software baseband simulation; no physical RF hardware results are claimed. Clean-channel BPSK and QPSK packet round trips are covered with and without FEC. 16-QAM mapping is implemented, but full receiver recovery in that mode is experimental and is not a release acceptance gate. The receiver synchronization is tuned for the default 8 samples/symbol and default pulse shape.

## Maintenance and licensing

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Security reporting](SECURITY.md) · [MIT license](LICENSE) · [Provenance](NOTICE.md)

Original repository material is licensed under MIT; external dependencies retain their respective terms. The primary maintainer is Albin Cleatus. Report actual defects with reproducible evidence.
