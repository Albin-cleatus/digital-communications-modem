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
        for mode in ("BPSK", "QPSK", "16QAM"):
            for fec in (False, True):
                with self.subTest(modulation=mode, fec=fec):
                    samples, _, _ = Transmitter(modulation=mode, enable_fec=fec).transmit(payload)
                    received, crc, _ = Receiver(modulation=mode, enable_fec=fec).receive(samples)
                    self.assertTrue(crc)
                    self.assertEqual(received, payload)

    def test_packet_acquisition_with_known_cfo_and_gain(self):
        from digital_modem.rx import Receiver
        payload = b"engineering modem verification"
        for mode in ("BPSK", "QPSK", "16QAM"):
            for sps in (4, 8, 12):
                for cfo in (-450, 0, 150, 450):
                    for fec in (False, True):
                        with self.subTest(mode=mode, sps=sps, cfo=cfo, fec=fec):
                            tx = Transmitter(modulation=mode, sps=sps, enable_fec=fec)
                            samples, _, _ = tx.transmit(payload)
                            channel = Channel(cfo_hz=cfo, phase_offset_rad=0.5)
                            samples = channel.apply_cfo_and_phase(0.25 * samples)
                            received, crc, diag = Receiver(modulation=mode, sps=sps, enable_fec=fec).receive(samples)
                            self.assertEqual((received, crc), (payload, True))
                            self.assertLessEqual(abs(diag["coarse_cfo"] - cfo), 10)
                            self.assertEqual(diag["preamble_start"], 50)

    def test_fading_does_not_reduce_reference_noise_power(self):
        from unittest.mock import patch
        samples = np.ones(1000, dtype=complex)
        ordinary = Channel(rng=np.random.default_rng(42)).process(samples, 8, 2)
        faded_channel = Channel(rng=np.random.default_rng(42))
        with patch.object(faded_channel, "apply_fading", return_value=0.1 * samples):
            faded = faded_channel.process(samples, 8, 2)
        np.testing.assert_allclose(ordinary - samples, faded - 0.1 * samples)

    def test_channel_rejects_invalid_configuration(self):
        for settings in ({"fading_type": "rayleig"}, {"fading_type": 1}, {"fs": 0},
                         {"cfo_hz": np.inf}, {"phase_offset_rad": np.nan},
                         {"timing_delay_samples": np.inf}, {"eb_no_db": np.nan}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                Channel(**settings)
        signal = np.ones(30)
        np.testing.assert_array_equal(Channel(fading_type="MULTIPATH").apply_fading(signal),
                                      Channel(fading_type="multipath").apply_fading(signal))

    def test_awgn_rejects_invalid_power_or_link_parameters(self):
        channel = Channel()
        x = np.ones(16)
        for sps, bits, rate in ((0, 2, 1), (8, False, 1), (8, 2, 0), (8, 2, 1.1),
                                (8, 2, np.nan), (8, 1.5, 1)):
            with self.subTest(sps=sps, bits=bits, rate=rate), self.assertRaises(ValueError):
                channel.process(x, sps, bits, rate)
        for power in (-1, np.inf, np.nan):
            with self.subTest(power=power), self.assertRaises(ValueError):
                channel.add_awgn(x, 8, 2, reference_power=power)
        for setting in (-1e10, 1e10):
            with self.subTest(eb_no_db=setting), self.assertRaises(ValueError):
                Channel(eb_no_db=setting).process(x, 8, 2)
        for samples in ([], np.ones((2, 2)), [1, np.nan], ["bad"], [1e308, 1e308]):
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                channel.process(samples, 8, 2)
        np.testing.assert_array_equal(channel.process(np.zeros(16), 8, 2), np.zeros(16))

    def test_awgn_rejects_underflow_without_rejecting_true_zero(self):
        signal = np.full(32, 1e-300)
        channel = Channel(eb_no_db=0)
        for operation in (channel.process, channel.add_awgn):
            with self.assertRaisesRegex(ValueError, "reference power exceeds"):
                operation(signal, 1, 1)
        with self.assertRaisesRegex(ValueError, "noise power underflows"):
            Channel(eb_no_db=3000).add_awgn(np.ones(32), 1, 1, reference_power=1e-300)
        samples = np.full(2048, 1e153)
        self.assertTrue(np.all(np.isfinite(Channel(eb_no_db=0, rng=np.random.default_rng(42)).process(samples, 1, 1))))
        np.testing.assert_array_equal(channel.process(np.zeros(32), 1, 1), np.zeros(32))

    def test_packet_acquisition_with_fractional_timing_offsets(self):
        from digital_modem.rx import Receiver
        payload = bytes(range(32))
        for mode in ("BPSK", "QPSK", "16QAM"):
            for sps in (4, 8, 12):
                for delay in (-sps, -0.75, 0.75, sps):
                    with self.subTest(mode=mode, sps=sps, delay=delay):
                        tx = Transmitter(modulation=mode, sps=sps, enable_fec=False)
                        samples, _, _ = tx.transmit(payload)
                        channel = Channel(cfo_hz=350, phase_offset_rad=0.5,
                                          timing_delay_samples=delay)
                        samples = channel.apply_cfo_and_phase(channel.apply_timing_delay(samples))
                        received, crc, diag = Receiver(modulation=mode, sps=sps, enable_fec=False).receive(samples)
                        self.assertEqual((received, crc), (payload, True))
                        self.assertLessEqual(abs(diag["coarse_cfo"] - 350), 10)
                        estimated_delay = diag["preamble_start"] + diag["preamble_fractional_offset"] - 50
                        self.assertAlmostEqual(estimated_delay, delay)

    def test_16qam_theoretical_ber_reference(self):
        from digital_modem.metrics import theoretical_ber_16qam
        # Gray nearest-neighbor approximation at 10 dB: (3/8) erfc(2).
        self.assertAlmostEqual(theoretical_ber_16qam(10), 0.00175415, places=8)

    def test_seeded_channel(self):
        samples = np.ones(128, dtype=np.complex128)
        first = Channel(fading_type="rayleigh", rng=np.random.default_rng(42)).process(samples, 8, 2)
        second = Channel(fading_type="rayleigh", rng=np.random.default_rng(42)).process(samples, 8, 2)
        different = Channel(fading_type="rayleigh", rng=np.random.default_rng(43)).process(samples, 8, 2)
        np.testing.assert_array_equal(first, second)
        self.assertFalse(np.array_equal(first, different))

    def test_packet_receiver_state_and_validation(self):
        from digital_modem.rx import Receiver
        payload = b"repeat packet"
        tx = Transmitter(enable_fec=False)
        rx = Receiver(enable_fec=False)
        samples, _, _ = tx.transmit(payload)
        first = rx.receive(samples)
        repeated = rx.receive(samples)
        self.assertEqual(first[:2], (payload, True))
        self.assertEqual(repeated[:2], first[:2])
        np.testing.assert_array_equal(repeated[2]["phase_hist"], first[2]["phase_hist"])
        for invalid in (np.array([]), np.zeros(100), np.array([np.nan]), np.ones((2, 2)), np.ones(1)):
            with self.assertRaises(ValueError):
                rx.receive(invalid)

    def test_cli_default_packet(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from main import main

        output = StringIO()
        with redirect_stdout(output):
            result = main(["--seed", "42", "--no-dashboard"])
        self.assertEqual(result, 0, output.getvalue())
        self.assertIn("Payload bit-exact match: True", output.getvalue())
        self.assertIn("CRC32 checksum passed: True", output.getvalue())

    def test_cli_fails_when_crc_fails(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from main import main

        with patch("main.Receiver.receive", return_value=(None, False, {"preamble_start": 50})):
            with redirect_stdout(StringIO()) as output:
                result = main(["--no-dashboard"])
        self.assertEqual(result, 1)
        self.assertIn("FAILURE", output.getvalue())

    def test_frame_ber_penalizes_missing_bits(self):
        from unittest.mock import patch
        from digital_modem.metrics import run_ber_simulation

        frame_bits = np.array([0, 0, 1, 1], dtype=np.uint8)
        frame_symbols = np.array([1 + 1j, -1 - 1j]) / np.sqrt(2)
        transmission = (np.ones(16), frame_symbols, frame_bits)
        with patch("digital_modem.metrics.Transmitter.transmit", return_value=transmission):
            with patch("digital_modem.metrics.Receiver.receive", return_value=(None, False, {"symbols": np.array([1 - 1j])})):
                # One incorrect bit and two missing bits.
                np.testing.assert_array_equal(run_ber_simulation(eb_no_range=[10], num_trials=1), [0.75])
            with patch("digital_modem.metrics.Receiver.receive", return_value=(None, False, {"symbols": np.array([])})):
                np.testing.assert_array_equal(run_ber_simulation(eb_no_range=[10], num_trials=1), [1.0])
                ber, errors, total = run_ber_simulation(eb_no_range=[10], num_trials=1, return_counts=True)
                np.testing.assert_array_equal(ber, [1.0])
                np.testing.assert_array_equal(errors, [4])
                np.testing.assert_array_equal(total, [4])
        with self.assertRaises(ValueError):
            run_ber_simulation(num_trials=0)

    def test_cli_dashboard_output(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import matplotlib.pyplot as plt
        from main import main

        with TemporaryDirectory() as directory:
            path = Path(directory) / "custom-dashboard.png"
            with redirect_stdout(StringIO()):
                result = main(["--seed", "42", "--output", str(path)])
            self.assertEqual(result, 0)
            with path.open("rb") as output:
                self.assertEqual(output.read(8), b"\x89PNG\r\n\x1a\n")
            self.assertEqual(plt.get_fignums(), [])

    def test_cli_rejects_out_of_range_channel_settings(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from main import main

        for setting in ("1e308", "-1e308", "nan", "inf"):
            with self.subTest(eb_no_db=setting), redirect_stderr(StringIO()) as error:
                with self.assertRaises(SystemExit) as raised:
                    main(["--eb-no-db=" + setting, "--no-dashboard"])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("--eb-no-db must be between -100 and 100", error.getvalue())

    def test_real_seeded_ber_sweep(self):
        from digital_modem.metrics import run_ber_simulation

        first = run_ber_simulation(eb_no_range=[6], num_trials=1, rng=np.random.default_rng(42))
        second = run_ber_simulation(eb_no_range=[6], num_trials=1, rng=np.random.default_rng(42))
        self.assertEqual(first.shape, (1,))
        self.assertTrue(np.all(np.isfinite(first)))
        self.assertTrue(np.all((first >= 0) & (first <= 1)))
        np.testing.assert_array_equal(first, second)

    def test_ber_sweep_normalizes_modulation_case(self):
        from digital_modem.metrics import run_ber_simulation

        for mode in ("QPSK", "16QAM"):
            with self.subTest(modulation=mode):
                uppercase = run_ber_simulation(mode, [-2, 2, 6], 1, np.random.default_rng(42))
                lowercase = run_ber_simulation(mode.lower(), [-2, 2, 6], 1, np.random.default_rng(42))
                np.testing.assert_array_equal(uppercase, lowercase)
