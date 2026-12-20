import argparse
import time

import numpy as np

from digital_modem.channel import Channel
from digital_modem.metrics import plot_modem_dashboard
from digital_modem.rx import Receiver
from digital_modem.tx import Transmitter


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the QPSK modem and report packet recovery.")
    parser.add_argument("--seed", type=int, default=42, help="Nonnegative random seed (default: 42).")
    parser.add_argument("--eb-no-db", type=float, default=14.0, help="Channel Eb/N0 in dB, from -100 to 100 (default: 14).")
    parser.add_argument("--output", default="modem_dashboard.png", help="Output path for the dashboard PNG.")
    parser.add_argument("--no-dashboard", action="store_true", help="Skip the dashboard and Monte Carlo sweep.")
    args = parser.parse_args(argv)
    if args.seed < 0:
        parser.error("--seed must be nonnegative")
    if not -100 <= args.eb_no_db <= 100:
        parser.error("--eb-no-db must be between -100 and 100")

    modulation = "QPSK"
    sps = 8
    cfo_hz = 150.0
    phase_offset_rad = 0.5
    rng = np.random.default_rng(args.seed)

    payload = (
        b"Signal Processing & Communications Software Simulation Suite 2026. "
        b"Testing end-to-end packet transmission with Barker 13 preamble sync, "
        b"Costas Loop carrier recovery and Viterbi decoding!"
    )

    print("=" * 70)
    print("       SOFTWARE DIGITAL COMMUNICATIONS MODEM PIPELINE SIMULATOR")
    print("=" * 70)
    print(f"Payload: {len(payload)} bytes")
    print(f"Modulation={modulation}, SPS={sps}, Eb/N0={args.eb_no_db} dB, seed={args.seed}")
    print(f"CFO={cfo_hz} Hz, phase offset={phase_offset_rad:.2f} rad, FEC=True")

    tx = Transmitter(modulation=modulation, sps=sps, enable_fec=True)
    started = time.perf_counter()
    tx_signal, tx_symbols, tx_bits = tx.transmit(payload)
    print(f"TX frame: {len(tx_bits)} bits, {len(tx_symbols)} symbols, {len(tx_signal)} samples")
    print(f"TX processing time: {(time.perf_counter() - started) * 1000:.2f} ms")

    channel = Channel(
        eb_no_db=args.eb_no_db, cfo_hz=cfo_hz, phase_offset_rad=phase_offset_rad,
        fs=100000.0, rng=rng,
    )
    rx_signal = channel.process(tx_signal, sps=sps, bits_per_symbol=2, code_rate=0.5)

    rx = Receiver(modulation=modulation, sps=sps, enable_fec=True)
    started = time.perf_counter()
    rx_payload, crc_passed, diag = rx.receive(rx_signal)
    print(f"RX processing time: {(time.perf_counter() - started) * 1000:.2f} ms")
    preamble_time = diag['preamble_start'] + diag.get('preamble_fractional_offset', 0.0)
    print(f"Preamble sample index: {preamble_time:.2f}")
    print(f"CRC32 checksum passed: {crc_passed}")
    payload_matches = rx_payload == payload
    print(f"Payload bit-exact match: {payload_matches}")
    if rx_payload is not None:
        print(f"Recovered payload: {rx_payload.decode('utf-8', errors='replace')}")

    success = bool(crc_passed and payload_matches)
    if success:
        print("SUCCESS: Recovered payload is identical and CRC32 passed.")
    else:
        print("FAILURE: The receiver did not recover a valid matching packet.")

    if not args.no_dashboard:
        plot_modem_dashboard(payload, rx_payload, diag, save_path=args.output, rng=rng)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
