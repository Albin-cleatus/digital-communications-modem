import numpy as np

class Channel:
    def __init__(self, eb_no_db=15.0, cfo_hz=0.0, phase_offset_rad=0.0, 
                 fs=100000.0, timing_delay_samples=0.0, fading_type=None, rng=None):
        self.eb_no_db = eb_no_db
        self.cfo_hz = cfo_hz
        self.phase_offset_rad = phase_offset_rad
        self.fs = fs
        self.timing_delay_samples = timing_delay_samples
        self.fading_type = fading_type
        self.rng = np.random if rng is None else rng

    def add_awgn(self, signal, sps, bits_per_symbol, code_rate=1.0, reference_power=None):
        """Adds AWGN for the specified Eb/N0 and reference sample power."""
        # Calculate SNR from Eb/N0
        # SNR_dB = Eb/N0_dB + 10*log10(bits_per_symbol * code_rate) - 10*log10(sps)
        snr_db = self.eb_no_db + 10 * np.log10(bits_per_symbol * code_rate) - 10 * np.log10(sps)
        snr_linear = 10.0 ** (snr_db / 10.0)
        
        # Calculate signal power
        signal_power = np.mean(np.abs(signal) ** 2) if reference_power is None else reference_power
        noise_power = signal_power / snr_linear
        
        # Generate complex Gaussian noise
        noise_std = np.sqrt(noise_power / 2.0)
        noise = noise_std * (self.rng.standard_normal(len(signal)) + 1j * self.rng.standard_normal(len(signal)))
        return signal + noise

    def apply_cfo_and_phase(self, signal):
        """Applies Carrier Frequency Offset and Phase Offset."""
        t = np.arange(len(signal)) / self.fs
        cfo_phase = 2.0 * np.pi * self.cfo_hz * t + self.phase_offset_rad
        return signal * np.exp(1j * cfo_phase)

    def apply_timing_delay(self, signal):
        """Applies fractional delay using sinc interpolation."""
        if self.timing_delay_samples == 0.0:
            return signal
            
        int_delay = int(np.floor(self.timing_delay_samples))
        frac_delay = self.timing_delay_samples - int_delay
        
        # Center the interpolation kernel and compensate its group delay.
        half = 15
        n = np.arange(-half, half + 1)
        h = np.sinc(n - frac_delay) * np.hamming(2 * half + 1)
        h /= np.sum(h)
        signal = np.asarray(signal)
        if signal.size == 0:
            return signal.copy()
        delayed = np.convolve(signal, h, mode='full')[half:half + len(signal)]
        result = np.zeros_like(delayed)
        if 0 <= int_delay < len(signal):
            result[int_delay:] = delayed[:len(signal) - int_delay]
        elif -len(signal) < int_delay < 0:
            result[:int_delay] = delayed[-int_delay:]
        return result

    def apply_fading(self, signal):
        """Applies fixed multipath taps and optional block Rayleigh fading."""
        if self.fading_type is None:
            return signal
            
        # 3-tap multipath channel
        taps = np.array([1.0, 0.4 * np.exp(1j * np.pi/4), 0.2 * np.exp(1j * np.pi/2)])
        taps = taps / np.linalg.norm(taps)
        faded = np.convolve(signal, taps, mode='full')[:len(signal)]
        
        if self.fading_type.lower() == 'rayleigh':
            rayleigh_gain = (self.rng.standard_normal() + 1j * self.rng.standard_normal()) / np.sqrt(2)
            faded = faded * rayleigh_gain
        return faded

    def process(self, signal, sps, bits_per_symbol, code_rate=1.0):
        """Applies all channel impairments sequentially."""
        # Noise is referenced to transmit power. A deep fade must reduce the
        # received Eb/N0 rather than reduce noise by the same factor.
        reference_power = np.mean(np.abs(signal) ** 2)
        rx = self.apply_fading(signal)
        rx = self.apply_timing_delay(rx)
        rx = self.apply_cfo_and_phase(rx)
        rx = self.add_awgn(rx, sps, bits_per_symbol, code_rate, reference_power=reference_power)
        return rx
