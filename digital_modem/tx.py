import numpy as np
from .utils import bytes_to_bits, compute_crc32, generate_rrc_filter

# Preamble: Barker 13 sequence padded to 16 bits for constellation boundary alignment
PREAMBLE_BITS = np.array([1, 1, 1, 1, 1, 0, 0, 1, 1, 0, 1, 0, 1, 0, 0, 0], dtype=np.uint8)

class ConvolutionalEncoder:
    """Standard NASA Rate 1/2, Constraint Length K=7 Convolutional Encoder."""
    def __init__(self):
        self.poly1 = 0b1111001
        self.poly2 = 0b1011011
        
    def encode(self, bits):
        state = 0
        encoded_bits = []
        for bit in bits:
            state = ((state << 1) | bit) & 0b1111111
            b1 = bin(state & self.poly1).count('1') % 2
            b2 = bin(state & self.poly2).count('1') % 2
            encoded_bits.extend([b1, b2])
        return np.array(encoded_bits, dtype=np.uint8)

class Transmitter:
    def __init__(self, modulation='QPSK', sps=8, rrc_alpha=0.35, rrc_taps=101, enable_fec=True):
        self.modulation = modulation.upper()
        self.sps = sps
        self.rrc_alpha = rrc_alpha
        self.rrc_taps = rrc_taps
        self.enable_fec = enable_fec
        self.rrc_filter = generate_rrc_filter(self.rrc_alpha, self.sps, self.rrc_taps)
        self.encoder = ConvolutionalEncoder() if enable_fec else None

    def map_symbols(self, bits):
        """Maps bits to complex constellation symbols."""
        if self.modulation == 'BPSK':
            symbols = 1.0 - 2.0 * bits
            return symbols.astype(np.complex128)
            
        elif self.modulation == 'QPSK':
            if len(bits) % 2 != 0:
                bits = np.pad(bits, (0, 1), 'constant')
            i_bits = bits[0::2]
            q_bits = bits[1::2]
            i_sym = (1.0 - 2.0 * i_bits) / np.sqrt(2.0)
            q_sym = (1.0 - 2.0 * q_bits) / np.sqrt(2.0)
            return i_sym + 1j * q_sym
            
        elif self.modulation == '16QAM':
            if len(bits) % 4 != 0:
                bits = np.pad(bits, (0, 4 - (len(bits) % 4)), 'constant')
            
            mapping = {
                (0,0): -3.0, (0,1): -1.0,
                (1,1):  1.0, (1,0):  3.0
            }
            symbols = []
            for k in range(0, len(bits), 4):
                i_val = mapping[(bits[k], bits[k+1])]
                q_val = mapping[(bits[k+2], bits[k+3])]
                symbols.append((i_val + 1j * q_val) / np.sqrt(10.0))
            return np.array(symbols, dtype=np.complex128)
        else:
            raise ValueError(f"Unsupported modulation: {self.modulation}")

    def build_frame(self, payload_bytes):
        """Assembles packet: Preamble + Header (Length) + Payload + CRC32 + Tail Bits."""
        payload_bits = bytes_to_bits(payload_bytes)
        crc_bits = compute_crc32(payload_bytes)
        
        length_bytes = len(payload_bytes).to_bytes(2, byteorder='big')
        length_bits = bytes_to_bits(length_bytes)
        
        # Add 8 flush tail bits for Viterbi trellis termination
        tail_bits = np.zeros(8, dtype=np.uint8)
        
        data_block = np.concatenate([length_bits, payload_bits, crc_bits, tail_bits])
        
        if self.enable_fec:
            encoded_data = self.encoder.encode(data_block)
        else:
            encoded_data = data_block
            
        frame_bits = np.concatenate([PREAMBLE_BITS, encoded_data])
        return frame_bits

    def transmit(self, payload_bytes):
        """Full TX pipeline: Frame generation -> Symbol Mapping -> Pulse Shaping."""
        frame_bits = self.build_frame(payload_bytes)
        symbols = self.map_symbols(frame_bits)
        
        upsampled = np.zeros(len(symbols) * self.sps, dtype=np.complex128)
        upsampled[::self.sps] = symbols
        
        tx_signal = np.convolve(upsampled, self.rrc_filter, mode='full')
        return tx_signal, symbols, frame_bits
