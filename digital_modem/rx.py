import numpy as np
from .utils import bits_to_bytes, compute_crc32, generate_rrc_filter
from .tx import PREAMBLE_BITS, ConvolutionalEncoder, Transmitter

def parse_payload_bits(decoded_bits):
    """Return (payload, CRC result); reject incomplete length-delimited frames."""
    if len(decoded_bits) < 16 + 32:
        return None, False
    payload_len = int.from_bytes(bits_to_bytes(decoded_bits[:16]), byteorder='big')
    payload_end = 16 + payload_len * 8
    if len(decoded_bits) < payload_end + 32:
        return None, False
    payload = bits_to_bytes(decoded_bits[16:payload_end])
    received_crc = decoded_bits[payload_end:payload_end + 32]
    return payload, bool(np.array_equal(received_crc, compute_crc32(payload)))

class CostasLoop:
    """2nd-Order Costas Loop for Residual Carrier Phase Tracking."""
    def __init__(self, loop_bw=0.005, damping=0.707):
        denom = 1.0 + 2.0 * damping * loop_bw + loop_bw ** 2
        self.alpha = (4.0 * damping * loop_bw) / denom
        self.beta = (4.0 * loop_bw ** 2) / denom
        self.phase = 0.0
        self.freq = 0.0

    def process(self, samples, modulation='QPSK'):
        out = np.zeros(len(samples), dtype=np.complex128)
        phase_history = []
        freq_history = []

        for i in range(len(samples)):
            sample = samples[i] * np.exp(-1j * self.phase)
            out[i] = sample

            if modulation == 'BPSK':
                error = sample.real * sample.imag
            elif modulation == 'QPSK':
                i_sign = np.sign(sample.real) if sample.real != 0 else 1.0
                q_sign = np.sign(sample.imag) if sample.imag != 0 else 1.0
                error = i_sign * sample.imag - q_sign * sample.real
            elif modulation == '16QAM':
                i_dec = np.round(sample.real * np.sqrt(10.0) / 2.0)
                q_dec = np.round(sample.imag * np.sqrt(10.0) / 2.0)
                error = i_dec * sample.imag - q_dec * sample.real
            else:
                error = sample.real * sample.imag

            error = np.clip(error, -2.0, 2.0)

            self.freq += self.beta * error
            self.phase += self.freq + self.alpha * error
            self.phase = (self.phase + np.pi) % (2 * np.pi) - np.pi

            phase_history.append(self.phase)
            freq_history.append(self.freq)

        return out, np.array(phase_history), np.array(freq_history)


class ViterbiDecoder:
    """Hard Decision Viterbi Decoder for Rate 1/2 K=7 Convolutional Code."""
    def __init__(self):
        self.encoder = ConvolutionalEncoder()
        self.num_states = 64
        self.poly1 = self.encoder.poly1
        self.poly2 = self.encoder.poly2

        self.next_state = np.zeros((self.num_states, 2), dtype=int)
        self.outputs = np.zeros((self.num_states, 2, 2), dtype=int)

        for s in range(self.num_states):
            for bit in range(2):
                st = ((s << 1) | bit) & 0b111111
                full_st = ((s << 1) | bit) & 0b1111111
                b1 = bin(full_st & self.poly1).count('1') % 2
                b2 = bin(full_st & self.poly2).count('1') % 2
                self.next_state[s, bit] = st
                self.outputs[s, bit] = [b1, b2]

    def decode(self, rx_bits):
        num_steps = len(rx_bits) // 2
        path_metrics = np.full(self.num_states, np.inf)
        path_metrics[0] = 0.0
        history = np.zeros((num_steps, self.num_states), dtype=int)

        for t in range(num_steps):
            rx_pair = rx_bits[2*t : 2*t + 2]
            new_metrics = np.full(self.num_states, np.inf)

            for s in range(self.num_states):
                if path_metrics[s] == np.inf:
                    continue
                for bit in (0, 1):
                    ns = self.next_state[s, bit]
                    out_pair = self.outputs[s, bit]
                    branch_metric = int(rx_pair[0] != out_pair[0]) + int(rx_pair[1] != out_pair[1])
                    metric = path_metrics[s] + branch_metric

                    if metric < new_metrics[ns]:
                        new_metrics[ns] = metric
                        history[t, ns] = s

            path_metrics = new_metrics

        best_state = np.argmin(path_metrics)
        decoded_bits = []

        for t in range(num_steps - 1, -1, -1):
            prev_state = history[t, best_state]
            bit = 0 if self.next_state[prev_state, 0] == best_state else 1
            decoded_bits.append(bit)
            best_state = prev_state

        return np.array(decoded_bits[::-1], dtype=np.uint8)


class Receiver:
    def __init__(self, modulation='QPSK', sps=8, rrc_alpha=0.35, rrc_taps=101, enable_fec=True, fs=100000.0):
        self.modulation = modulation.upper()
        if self.modulation not in ("BPSK", "QPSK", "16QAM"):
            raise ValueError(f"Unsupported modulation: {self.modulation}")
        self.sps = sps
        self.rrc_alpha = rrc_alpha
        self.rrc_taps = rrc_taps
        self.enable_fec = enable_fec
        self.fs = fs
        self.rrc_filter = generate_rrc_filter(self.rrc_alpha, self.sps, self.rrc_taps)
        self.costas_loop = CostasLoop(loop_bw=0.005)
        self.viterbi_decoder = ViterbiDecoder() if enable_fec else None
        self.tx_helper = Transmitter(modulation=self.modulation, sps=self.sps, enable_fec=self.enable_fec)

    def match_filter(self, signal):
        return np.convolve(signal, self.rrc_filter, mode='same')

    def estimate_coarse_cfo(self, signal):
        """Coarse CFO estimation via preamble frequency search."""
        preamble_syms = self.tx_helper.map_symbols(PREAMBLE_BITS)
        t = np.arange(len(signal)) / self.fs
        
        freq_grid = np.arange(-500, 500, 5) # Search grid in Hz
        best_corr = 0
        best_cfo = 0.0
        
        for f in freq_grid:
            derotated = signal * np.exp(-1j * 2 * np.pi * f * t)
            downsampled = derotated[::self.sps]
            c = np.abs(np.correlate(downsampled, preamble_syms, mode='full'))
            max_c = np.max(c)
            if max_c > best_corr:
                best_corr = max_c
                best_cfo = f

        return best_cfo

    def demap_symbols(self, symbols):
        bits = []
        if self.modulation == 'BPSK':
            for s in symbols:
                bits.append(0 if s.real >= 0 else 1)
        elif self.modulation == 'QPSK':
            for s in symbols:
                bits.append(0 if s.real >= 0 else 1)
                bits.append(0 if s.imag >= 0 else 1)
        elif self.modulation == '16QAM':
            norm_s = symbols * np.sqrt(10.0)
            for s in norm_s:
                i_val = s.real
                if i_val < -2.0:
                    i_bits = (0, 0)
                elif i_val < 0.0:
                    i_bits = (0, 1)
                elif i_val < 2.0:
                    i_bits = (1, 1)
                else:
                    i_bits = (1, 0)
                
                q_val = s.imag
                if q_val < -2.0:
                    q_bits = (0, 0)
                elif q_val < 0.0:
                    q_bits = (0, 1)
                elif q_val < 2.0:
                    q_bits = (1, 1)
                else:
                    q_bits = (1, 0)

                bits.extend([i_bits[0], i_bits[1], q_bits[0], q_bits[1]])

        return np.array(bits, dtype=np.uint8)

    def receive(self, rx_signal):
        rx_signal = np.asarray(rx_signal)
        if rx_signal.ndim != 1 or not rx_signal.size or not np.all(np.isfinite(rx_signal)):
            raise ValueError("Receive requires a nonempty finite one-dimensional sample sequence.")
        preamble_syms = self.tx_helper.map_symbols(PREAMBLE_BITS)
        group_delay = (self.rrc_taps - 1) // 2
        minimum_samples = group_delay + (len(preamble_syms) - 1) * self.sps + 1
        if rx_signal.size < minimum_samples:
            raise ValueError("Sample sequence is too short for a complete preamble.")
        if not np.any(rx_signal):
            raise ValueError("Receive requires a nonzero sample sequence.")
        # Each receive call processes a separate packet.
        self.costas_loop.phase = 0.0
        self.costas_loop.freq = 0.0

        # Step 1: Matched Filtering
        mf_signal = self.match_filter(rx_signal)

        # Step 2: Coarse CFO Estimation & Correction
        coarse_cfo = self.estimate_coarse_cfo(mf_signal)
        t = np.arange(len(mf_signal)) / self.fs
        coarse_corrected = mf_signal * np.exp(-1j * 2 * np.pi * coarse_cfo * t)

        # Step 3: Preamble Cross Correlation to find optimal sample index and initial phase
        num_p_syms = len(preamble_syms)

        best_sample = 0
        best_corr = 0
        best_phase = 0.0

        search_radius = self.sps + 2
        for sample_idx in range(max(0, group_delay - search_radius), group_delay + search_radius):
            syms_test = coarse_corrected[sample_idx::self.sps][:num_p_syms]
            if len(syms_test) != num_p_syms:
                continue
            corr_val = np.sum(syms_test * np.conj(preamble_syms))
            if np.abs(corr_val) > best_corr:
                best_corr = np.abs(corr_val)
                best_sample = sample_idx
                best_phase = np.angle(corr_val)

        if best_corr == 0:
            raise ValueError("No complete preamble could be correlated in the expected sample window.")

        # Step 4: De-rotate initial phase & Costas Loop fine carrier tracking
        derotated = coarse_corrected * np.exp(-1j * best_phase)
        synced_signal, phase_hist, freq_hist = self.costas_loop.process(derotated, self.modulation)

        # Step 5: Downsample and extract payload
        symbols = synced_signal[best_sample :: self.sps]
        payload_syms = symbols[num_p_syms:]

        # Step 6: Demap & Viterbi Decode
        rx_bits = self.demap_symbols(payload_syms)
        if self.enable_fec:
            decoded_bits = self.viterbi_decoder.decode(rx_bits)
        else:
            decoded_bits = rx_bits

        # Step 7: Parse the complete length-delimited packet and validate CRC.
        rx_payload_bytes, crc_passed = parse_payload_bits(decoded_bits)

        diagnostics = {
            "mf_signal": mf_signal,
            "synced_signal": synced_signal,
            "symbols": symbols,
            "phase_hist": phase_hist,
            "freq_hist": freq_hist,
            "preamble_start": best_sample,
            "samples_per_symbol": self.sps,
            "coarse_cfo": coarse_cfo,
            "crc_passed": crc_passed
        }

        return rx_payload_bytes, crc_passed, diagnostics
