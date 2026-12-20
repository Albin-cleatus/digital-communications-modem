import numpy as np
import zlib

def bytes_to_bits(data_bytes):
    """Converts a bytes object into a numpy array of 0s and 1s."""
    return np.unpackbits(np.frombuffer(data_bytes, dtype=np.uint8))

def bits_to_bytes(bits):
    """Converts a numpy array of 0s and 1s back to bytes."""
    # Pad to multiple of 8 if necessary
    remainder = len(bits) % 8
    if remainder != 0:
        bits = np.pad(bits, (0, 8 - remainder), 'constant')
    return np.packbits(bits).tobytes()

def compute_crc32(data_bytes):
    """Computes CRC32 checksum as a 32-bit array of 0s and 1s."""
    crc_val = zlib.crc32(data_bytes) & 0xffffffff
    crc_bytes = crc_val.to_bytes(4, byteorder='big')
    return bytes_to_bits(crc_bytes)


def fractional_delay(samples, delay):
    """Delay a finite sequence using a centered windowed-sinc interpolator.

    Positive delays move samples right; the output retains the input length,
    with zero extension at both edges. A negative delay advances the sequence.
    """
    if delay == 0:
        return samples
    integer_delay = int(np.floor(delay))
    fraction = delay - integer_delay
    half = 15
    n = np.arange(-half, half + 1)
    h = np.sinc(n - fraction) * np.hamming(2 * half + 1)
    h /= np.sum(h)
    samples = np.asarray(samples)
    if samples.size == 0:
        return samples.copy()
    delayed = np.convolve(samples, h, mode='full')[half:half + len(samples)]
    result = np.zeros_like(delayed)
    if 0 <= integer_delay < len(samples):
        result[integer_delay:] = delayed[:len(samples) - integer_delay]
    elif -len(samples) < integer_delay < 0:
        result[:integer_delay] = delayed[-integer_delay:]
    return result


def generate_rrc_filter(alpha, sps, num_taps):
    """
    Generates Root-Raised Cosine (RRC) impulse response.
    alpha: Roll-off factor (0 < alpha <= 1)
    sps: Samples per symbol
    num_taps: Length of filter (should be odd)
    """
    if (not 0 <= alpha <= 1 or not isinstance(sps, (int, np.integer)) or sps <= 0
            or not isinstance(num_taps, (int, np.integer)) or num_taps < 1 or num_taps % 2 == 0):
        raise ValueError("Require 0 <= alpha <= 1, positive sps and odd positive taps.")
    t = np.arange(-(num_taps // 2), num_taps // 2 + 1) / float(sps)
    h = np.zeros(num_taps)
    
    for i in range(num_taps):
        ti = t[i]
        if ti == 0.0:
            h[i] = 1.0 - alpha + (4 * alpha / np.pi)
        elif alpha != 0 and np.isclose(abs(ti), 1.0 / (4 * alpha)):
            h[i] = (alpha / np.sqrt(2)) * (
                (1 + 2 / np.pi) * np.sin(np.pi / (4 * alpha)) +
                (1 - 2 / np.pi) * np.cos(np.pi / (4 * alpha))
            )
        else:
            numerator = np.sin(np.pi * ti * (1 - alpha)) + 4 * alpha * ti * np.cos(np.pi * ti * (1 + alpha))
            denominator = np.pi * ti * (1 - (4 * alpha * ti) ** 2)
            h[i] = numerator / denominator
            
    # Normalize energy
    return h / np.sqrt(np.sum(h ** 2))
