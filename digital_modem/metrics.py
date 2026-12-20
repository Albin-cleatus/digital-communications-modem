import numpy as np
import matplotlib.pyplot as plt
from scipy.special import erfc
from .tx import Transmitter
from .rx import Receiver
from .channel import Channel

def theoretical_ber_qpsk(eb_no_db):
    """Calculates theoretical BER for QPSK in AWGN."""
    eb_no_linear = 10.0 ** (eb_no_db / 10.0)
    return 0.5 * erfc(np.sqrt(eb_no_linear))

def theoretical_ber_16qam(eb_no_db):
    """Nearest-neighbor approximation of Gray-coded 16-QAM BER in AWGN."""
    eb_no_linear = 10.0 ** (eb_no_db / 10.0)
    return (3.0 / 8.0) * erfc(np.sqrt((2.0 / 5.0) * eb_no_linear))

def run_ber_simulation(modulation='QPSK', eb_no_range=np.arange(0, 12, 2), num_trials=3, rng=None, return_counts=False):
    """Runs Monte Carlo simulation for empirical BER vs Eb/N0."""
    if num_trials <= 0:
        raise ValueError("num_trials must be positive.")
    modulation = modulation.upper()
    empirical_ber = []
    error_counts = []
    bit_counts = []
    
    payload = b"Hello Digital Communications Modem Benchmark Test Payload 2026!"
    bits_per_symbol = 2 if modulation == 'QPSK' else (4 if modulation == '16QAM' else 1)
    
    for eb_no in eb_no_range:
        total_bit_errors = 0
        total_bits = 0
        
        for _ in range(num_trials):
            tx = Transmitter(modulation=modulation, enable_fec=False)
            channel = Channel(eb_no_db=eb_no, cfo_hz=0.0, phase_offset_rad=0.0, rng=rng)
            rx = Receiver(modulation=modulation, enable_fec=False)
            
            tx_signal, tx_symbols, tx_bits = tx.transmit(payload)
            rx_signal = channel.process(tx_signal, tx.sps, bits_per_symbol)
            
            rx_bytes, crc_ok, diag = rx.receive(rx_signal)
            
            # Compare only expected frame bits; every missing bit is an error.
            rx_syms = diag["symbols"][:len(tx_symbols)]
            rx_bits = rx.demap_symbols(rx_syms)[:len(tx_bits)]
            received_count = len(rx_bits)
            total_bit_errors += np.count_nonzero(rx_bits != tx_bits[:received_count])
            total_bit_errors += len(tx_bits) - received_count
            total_bits += len(tx_bits)
        ber = total_bit_errors / total_bits
        empirical_ber.append(ber)
        error_counts.append(total_bit_errors)
        bit_counts.append(total_bits)
        
    if return_counts:
        return np.array(empirical_ber), np.array(error_counts), np.array(bit_counts)
    return np.array(empirical_ber)

def plot_modem_dashboard(payload_sent, payload_rcvd, diag, save_path="modem_dashboard.png", rng=None):
    """Generates comprehensive diagnostic dashboard plot."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Software Digital Communications Modem Performance Dashboard", fontsize=16, fontweight='bold')

    # Plot 1: Received vs Synced Constellation
    ax1 = axes[0, 0]
    sps = diag.get("samples_per_symbol", 8)
    timing_aligned = diag.get("timing_aligned_signal", diag["mf_signal"])
    raw_syms = timing_aligned[diag["preamble_start"]::sps]
    synced_syms = diag["symbols"]
    ax1.scatter(raw_syms.real, raw_syms.imag, alpha=0.3, color='red', label='Before Carrier Sync', s=15)
    ax1.scatter(synced_syms.real, synced_syms.imag, alpha=0.7, color='blue', label='After Sync (Recovered)', s=15)
    ax1.set_title("Constellation Diagram (IQ Plot)")
    ax1.set_xlabel("In-Phase (I)")
    ax1.set_ylabel("Quadrature (Q)")
    ax1.grid(True)
    ax1.legend()

    # Plot 2: Costas Loop PLL Convergence
    ax2 = axes[0, 1]
    ax2.plot(diag["phase_hist"], label='Phase Estimate (rad)', color='purple')
    ax2.plot(diag["freq_hist"], label='Frequency Estimate (rad/sample)', color='green')
    ax2.set_title("Costas Loop Carrier Frequency & Phase Lock")
    ax2.set_xlabel("Samples")
    ax2.set_ylabel("Phase / Frequency Lock")
    ax2.grid(True)
    ax2.legend()

    # Plot 3: Eye Diagram
    ax3 = axes[1, 0]
    mf_signal = timing_aligned[diag["preamble_start"]:]
    num_traces = min(100, len(mf_signal) // (2 * sps))
    for i in range(num_traces):
        trace = mf_signal[i * 2 * sps : (i + 1) * 2 * sps].real
        ax3.plot(trace, color='blue', alpha=0.15)
    ax3.set_title("Eye Diagram (Matched Filter Real Output)")
    ax3.set_xlabel("Sample Instant (2 Symbols)")
    ax3.set_ylabel("Amplitude")
    ax3.grid(True)

    # Plot 4: BER vs Eb/N0 Curve
    ax4 = axes[1, 1]
    eb_no_range = np.arange(0, 12, 2)
    emp_ber, errors, bit_counts = run_ber_simulation('QPSK', eb_no_range, num_trials=3, rng=rng, return_counts=True)
    theo_ber = theoretical_ber_qpsk(eb_no_range)
    
    ax4.semilogy(eb_no_range, theo_ber, 'k--', label='Theoretical QPSK (AWGN)', linewidth=2)
    ax4.semilogy(eb_no_range, np.where(errors > 0, emp_ber, np.nan), 'ro-', label='Empirical frame BER (3 trials)', linewidth=2)
    zero = errors == 0
    if np.any(zero):
        ax4.semilogy(eb_no_range[zero], 1 / bit_counts[zero], 'rv', fillstyle='none',
                     label='Zero errors (1/N reference)')
    ax4.set_title("Bit Error Rate (BER) vs. Eb/N0")
    ax4.set_xlabel("Eb/N0 (dB)")
    ax4.set_ylabel("Bit Error Rate (BER)")
    ax4.grid(True, which='both')
    ax4.legend()

    plt.tight_layout()
    plt.savefig(save_path, dpi=300)
    plt.close()
    print(f"Dashboard saved successfully to {save_path}")
