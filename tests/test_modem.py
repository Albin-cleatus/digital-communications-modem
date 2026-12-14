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
