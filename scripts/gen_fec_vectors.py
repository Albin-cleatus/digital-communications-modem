"""Independent tap-list oracle cross-checked against the software modem."""
import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from digital_modem.tx import ConvolutionalEncoder

VECTOR_PATH = ROOT / "fpga/vectors/fec1024.mem"


def vectors():
    # Impulse, explicit enumeration of every seven-bit window (state+input),
    # reproducible random stream, then the same eight flush bits as the modem.
    bits = [1, 0, 0, 0, 0, 0, 0]
    for window in range(128):
        bits.extend(int(bit) for bit in f"{window:07b}")
    rng = random.Random(42)
    bits.extend(rng.randrange(2) for _ in range(1016 - len(bits)))
    bits.extend([0] * 8)
    history = [0] * 7
    seen = set()
    encoded = []
    words = []
    for bit in bits:
        history = [bit] + history[:6]
        seen.add(tuple(history))
        # List-based direct GF(2) convolution, not the RTL's shift register.
        b1 = sum(history[i] for i in (0, 3, 4, 5, 6)) % 2
        b2 = sum(history[i] for i in (0, 1, 3, 4, 6)) % 2
        encoded.extend([b1, b2])
        words.append((bit << 2) | (b1 << 1) | b2)
    if len(seen) != 128 or len(bits) != 1024 or words[0] != 7:
        raise AssertionError("Incomplete FEC vectors or wrong first sentinel")
    software = ConvolutionalEncoder().encode(np.array(bits, dtype=np.uint8))
    np.testing.assert_array_equal(software, encoded)
    return "".join(f"{word:x}\n" for word in words).encode("ascii")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data = vectors()
    if args.check:
        if VECTOR_PATH.read_bytes() != data:
            raise SystemExit("FEC vector drift")
    else:
        VECTOR_PATH.parent.mkdir(parents=True, exist_ok=True)
        VECTOR_PATH.write_bytes(data)
    print("PASS 1024 FEC pairs, all 128 transition windows; independent oracle == software encoder")


if __name__ == "__main__":
    main()
