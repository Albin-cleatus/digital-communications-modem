import unittest
import numpy as np
from digital_modem.channel import Channel
from digital_modem.utils import bytes_to_bits, bits_to_bytes, generate_rrc_filter
from digital_modem.tx import Transmitter


class ModemTests(unittest.TestCase):
    def test_bit_roundtrip(self):
        self.assertEqual(bits_to_bytes(bytes_to_bits(b"modem")), b"modem")

    def test_rrc(self):
        h = generate_rrc_filter(0.35, 8, 101)
        self.assertAlmostEqual(float(np.sum(h*h)), 1)
        np.testing.assert_allclose(h, h[::-1])
        with self.assertRaises(ValueError):
            generate_rrc_filter(0.35, 8, 100)

    def test_integer_delay(self):
        x = np.zeros(64)
        x[20] = 1
        for delay in (3, -3):
            y = Channel(timing_delay_samples=delay).apply_timing_delay(x)
            self.assertEqual(int(np.argmax(abs(y))), 20 + delay)
            self.assertEqual(len(y), len(x))

    def test_fractional_delay(self):
        x = np.zeros(64)
        x[20] = 1
        y = Channel(timing_delay_samples=0.25).apply_timing_delay(x)
        self.assertEqual(int(np.argmax(abs(y))), 20)
        self.assertEqual(len(y), len(x))

    def test_constellation(self):
        for mode in ("BPSK", "QPSK", "16QAM"):
            symbols = Transmitter(modulation=mode).map_symbols(np.array([0,1,1,0], dtype=np.uint8))
            self.assertTrue(np.all(np.isfinite(symbols)))

    def test_dashboard_default_output_path(self):
        from inspect import signature
        from digital_modem.metrics import plot_modem_dashboard

        default = signature(plot_modem_dashboard).parameters["save_path"].default
        self.assertEqual(default, "modem_dashboard.png")

    def test_length_delimited_crc(self):
        from digital_modem.rx import parse_payload_bits
        from digital_modem.utils import compute_crc32
        payload = b"test"
        valid = np.concatenate([bytes_to_bits(len(payload).to_bytes(2, "big")), bytes_to_bits(payload), compute_crc32(payload)])
        self.assertEqual(parse_payload_bits(valid), (payload, True))
        corrupt = valid.copy()
        corrupt[-1] ^= 1
        self.assertEqual(parse_payload_bits(corrupt), (payload, False))
        # A CRC for a shorter payload must never make a truncated frame valid.
        truncated = np.concatenate([bytes_to_bits((10).to_bytes(2, "big")), bytes_to_bits(payload), compute_crc32(payload)])
        self.assertEqual(parse_payload_bits(truncated), (None, False))
        self.assertEqual(parse_payload_bits(valid[:15]), (None, False))

    def test_viterbi_uses_hamming_distance(self):
        from itertools import product
        from digital_modem.rx import ViterbiDecoder
        from digital_modem.tx import ConvolutionalEncoder
        encoder = ConvolutionalEncoder()
        decoder = ViterbiDecoder()
        received = np.array([0, 0, 0, 0, 1, 1, 0, 0], dtype=np.uint8)
        decoded = decoder.decode(received)
        actual = np.count_nonzero(encoder.encode(decoded) != received)
        optimum = min(np.count_nonzero(encoder.encode(np.array(bits, dtype=np.uint8)) != received) for bits in product((0, 1), repeat=4))
        self.assertEqual(actual, optimum)

    def test_clean_channel_packet_roundtrip(self):
        from digital_modem.rx import Receiver
        payload = b"hello modem"
        for mode in ("BPSK", "QPSK"):
            for fec in (False, True):
                with self.subTest(modulation=mode, fec=fec):
                    samples, _, _ = Transmitter(modulation=mode, enable_fec=fec).transmit(payload)
                    received, crc, _ = Receiver(modulation=mode, enable_fec=fec).receive(samples)
                    self.assertTrue(crc)
                    self.assertEqual(received, payload)
