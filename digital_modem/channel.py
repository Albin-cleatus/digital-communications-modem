import numpy as np
from .utils import fractional_delay

class Channel:
    def __init__(self, eb_no_db=15.0, cfo_hz=0.0, phase_offset_rad=0.0, 
                 fs=100000.0, timing_delay_samples=0.0, fading_type=None, rng=None):
        if not np.all(np.isfinite([eb_no_db, cfo_hz, phase_offset_rad, fs,
                                  timing_delay_samples])) or fs <= 0:
            raise ValueError("Channel settings must be finite, with a positive sample rate.")
        if fading_type is not None:
            if not isinstance(fading_type, str) or fading_type.lower() not in ("multipath", "rayleigh"):
                raise ValueError("Fading must be None, 'multipath' or 'rayleigh'.")
            fading_type = fading_type.lower()
        self.eb_no_db = eb_no_db
        self.cfo_hz = cfo_hz
        self.phase_offset_rad = phase_offset_rad
        self.fs = fs
        self.timing_delay_samples = timing_delay_samples
        self.fading_type = fading_type
        self.rng = np.random if rng is None else rng

    def add_awgn(self, signal, sps, bits_per_symbol, code_rate=1.0, reference_power=None):
        """Adds AWGN for the specified Eb/N0 and reference sample power."""
        signal = self._samples(signal)
        if (isinstance(sps, (bool, np.bool_)) or not isinstance(sps, (int, np.integer)) or sps <= 0
                or isinstance(bits_per_symbol, (bool, np.bool_))
                or not isinstance(bits_per_symbol, (int, np.integer)) or bits_per_symbol <= 0
                or not np.isfinite(code_rate) or not 0 < code_rate <= 1):
            raise ValueError("AWGN requires positive integer samples/symbol and bits/symbol, and 0 < code rate <= 1.")
        # Calculate SNR from Eb/N0
        # SNR_dB = Eb/N0_dB + 10*log10(bits_per_symbol * code_rate) - 10*log10(sps)
        snr_db = self.eb_no_db + 10 * (np.log10(bits_per_symbol) + np.log10(code_rate) - np.log10(sps))
        with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
            snr_linear = np.power(10.0, snr_db / 10.0)
        if not np.isfinite(snr_linear) or snr_linear <= 0:
            raise ValueError("AWGN signal-to-noise ratio exceeds the representable numerical range.")
        
        # Calculate signal power
        with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
            signal_power = self._reference_power(signal) if reference_power is None else reference_power
            noise_power = signal_power / snr_linear
        if (not np.isfinite(signal_power) or signal_power < 0 or not np.isfinite(noise_power)):
            raise ValueError("AWGN requires finite, nonnegative reference and noise power.")
        if signal_power > 0 and noise_power == 0:
            raise ValueError("AWGN noise power underflows the representable numerical range.")
        
        # Generate complex Gaussian noise
        noise_std = np.sqrt(noise_power) / np.sqrt(2.0)
        noise = noise_std * (self.rng.standard_normal(len(signal)) + 1j * self.rng.standard_normal(len(signal)))
        return signal + noise

    def apply_cfo_and_phase(self, signal):
        """Applies Carrier Frequency Offset and Phase Offset."""
        t = np.arange(len(signal)) / self.fs
        cfo_phase = 2.0 * np.pi * self.cfo_hz * t + self.phase_offset_rad
        return signal * np.exp(1j * cfo_phase)

    def apply_timing_delay(self, signal):
        """Applies fractional delay using sinc interpolation."""
        return fractional_delay(signal, self.timing_delay_samples)

    def apply_fading(self, signal):
        """Applies fixed multipath taps and optional block Rayleigh fading."""
        if self.fading_type is None:
            return signal
            
        # 3-tap multipath channel
        taps = np.array([1.0, 0.4 * np.exp(1j * np.pi/4), 0.2 * np.exp(1j * np.pi/2)])
        taps = taps / np.linalg.norm(taps)
        faded = np.convolve(signal, taps, mode='full')[:len(signal)]
        
        if self.fading_type == 'rayleigh':
            rayleigh_gain = (self.rng.standard_normal() + 1j * self.rng.standard_normal()) / np.sqrt(2)
            faded = faded * rayleigh_gain
        return faded

    def process(self, signal, sps, bits_per_symbol, code_rate=1.0):
        """Applies all channel impairments sequentially."""
        signal = self._samples(signal)
        # Noise is referenced to transmit power. A deep fade must reduce the
        # received Eb/N0 rather than reduce noise by the same factor.
        reference_power = self._reference_power(signal)
        rx = self.apply_fading(signal)
        rx = self.apply_timing_delay(rx)
        rx = self.apply_cfo_and_phase(rx)
        rx = self.add_awgn(rx, sps, bits_per_symbol, code_rate, reference_power=reference_power)
        return rx

    @staticmethod
    def _samples(signal):
        signal = np.asarray(signal)
        if (signal.ndim != 1 or not signal.size or signal.dtype.kind not in "biufc"
                or not np.all(np.isfinite(signal))):
            raise ValueError("Channel requires nonempty, finite, numeric one-dimensional samples.")
        return signal.astype(np.result_type(signal.dtype, np.float64), copy=False)

    @staticmethod
    def _reference_power(signal):
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            magnitude = np.abs(signal)
            scale = np.max(magnitude)
            if scale == 0:
                return 0.0
            rms = scale * np.sqrt(np.mean((magnitude / scale) ** 2))
            power = rms ** 2
        if not np.isfinite(power) or power == 0:
            raise ValueError("Signal reference power exceeds the representable numerical range.")
        return power
