import sys
import time
import numpy as np
from digital_modem.tx import Transmitter
from digital_modem.channel import Channel
from digital_modem.rx import Receiver
from digital_modem.metrics import plot_modem_dashboard

def main():
    print("=" * 70)
    print("       SOFTWARE DIGITAL COMMUNICATIONS MODEM PIPELINE SIMULATOR       ")
    print("=" * 70)

    # 1. Configuration Parameters
    modulation = 'QPSK'
    sps = 8
    eb_no_db = 14.0
    cfo_hz = 150.0  # 150 Hz Carrier Frequency Offset
    phase_offset_rad = 0.5  # ~28 degrees initial phase offset
    enable_fec = True

    payload = (
        b"Signal Processing & Communications Software Simulation Suite 2026. "
        b"Testing end-to-end packet transmission with Barker 13 preamble sync, "
        b"Costas Loop carrier recovery, Gardner timing loop, and Viterbi decoding!"
    )

    print(f"[*] Payload Size: {len(payload)} bytes ({len(payload) * 8} bits)")
    print(f"[*] Configuration: Modulation={modulation}, SPS={sps}, Eb/N0={eb_no_db}dB")
    print(f"[*] Channel Impairments: CFO={cfo_hz}Hz, Phase Offset={phase_offset_rad:.2f} rad, FEC={enable_fec}\n")

    # 2. Instantiate Transmitter
    print("[1] Executing Transmitter Chain...")
    tx = Transmitter(modulation=modulation, sps=sps, enable_fec=enable_fec)
    t0 = time.time()
    tx_signal, tx_symbols, tx_bits = tx.transmit(payload)
    t_tx = time.time() - t0
    print(f"    -> Transmitted Frame Size: {len(tx_bits)} bits, {len(tx_symbols)} symbols, {len(tx_signal)} baseband samples")
    print(f"    -> TX Processing Time: {t_tx*1000:.2f} ms")

    # 3. Instantiate Channel
    print("\n[2] Applying Channel Impairments...")
    channel = Channel(eb_no_db=eb_no_db, cfo_hz=cfo_hz, phase_offset_rad=phase_offset_rad, fs=100000.0)
    bits_per_sym = 2 if modulation == 'QPSK' else (4 if modulation == '16QAM' else 1)
    code_rate = 0.5 if enable_fec else 1.0
    rx_signal = channel.process(tx_signal, sps=sps, bits_per_symbol=bits_per_sym, code_rate=code_rate)
    print("    -> Applied AWGN, Carrier Frequency Offset, and Phase Offset successfully.")

    # 4. Instantiate Receiver
    print("\n[3] Executing Receiver Chain (DSP)...")
    rx = Receiver(modulation=modulation, sps=sps, enable_fec=enable_fec)
    t0 = time.time()
    rx_payload, crc_passed, diag = rx.receive(rx_signal)
    t_rx = time.time() - t0

    print(f"    -> RX Processing Time: {t_rx*1000:.2f} ms")
    print(f"    -> Preamble Detected at Symbol Index: {diag['preamble_start']}")
    print(f"    -> CRC32 Checksum Passed: {crc_passed}")

    # 5. Output Results & Verification
    print("\n" + "=" * 70)
    print("                      TRANSMISSION RESULTS                            ")
    print("=" * 70)
    if rx_payload is not None:
        try:
            decoded_text = rx_payload.decode('utf-8', errors='replace')
            print(f"[+] Recovered Payload Text:\n\"{decoded_text}\"\n")
            if rx_payload == payload:
                print("SUCCESS: Recovered payload is 100% IDENTICAL to original payload!")
            else:
                print("WARNING: Payload recovered with bit errors.")
        except Exception as e:
            print(f"[-] Payload Raw Bytes: {rx_payload}")
    else:
        print("[-] Receiver failed to decode payload.")

    # 6. Generate Plot Dashboard
    print("\n[*] Generating Performance Dashboard Plot...")
    plot_modem_dashboard(payload, rx_payload, diag, save_path="/working_dir/c_66a78f9a3b9f0f86/modem_dashboard.png")

if __name__ == "__main__":
    main()
