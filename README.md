# Software Digital Communications Modem

An end-to-end software simulation suite of a digital wireless communication link written in Python. This project simulates a complete transmitter, wireless channel impairments (AWGN, Carrier Frequency Offset, Phase Offset, Timing Delay, Multipath Fading), and receiver digital signal processing (DSP) algorithms.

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
  * Fractional sample timing delay and multipath Rayleigh fading models.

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
Ensure Python 3.10+ and the required packages are installed:
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Running the End-to-End Simulation
To execute the modem pipeline and generate performance diagnostic plots:
```bash
python3 main.py
```

---

## Technical Performance

Previously reported demonstration under channel impairments ($E_b/N_0 = 14.0\text{ dB}$, CFO = $150.0\text{ Hz}$, Phase Offset = $0.50\text{ rad}$):
* **Payload Recovery:** $100\%$ bit-exact match.
* **CRC32 Checksum:** Validated (`True`).

## Regression tests

```bash
python -m unittest discover -s tests -v
```

Tests cover bit conversion, RRC normalization, delay alignment and constellation mapping. The dashboard is a sample output, not a guarantee of successful reception for every random noise realization. This is a software baseband simulation; no physical RF hardware results are claimed.
