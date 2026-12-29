"""Unpacks the small sound a phone sends on a weak signal (IMA ADPCM, 4 bits a sample) into a normal WAV."""

import array
import struct
import sys

STEPS = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209,
         230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749,
         3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623,
         27086, 29794, 32767]
MOVE = [-1, -1, -1, -1, 2, 4, 6, 8]


def wav(body: bytes) -> bytes:
    """The body is SAFE, then the rate as two bytes, then two samples in every byte, low half first."""
    rate = struct.unpack("<H", body[4:6])[0]
    if rate not in (8000, 16000):
        raise ValueError("unknown rate")
    out, value, index = array.array("h"), 0, 0
    for byte in body[6:]:
        for code in (byte & 15, byte >> 4):
            step = STEPS[index]
            change = step >> 3
            if code & 4:
                change += step
            if code & 2:
                change += step >> 1
            if code & 1:
                change += step >> 2
            value = max(-32768, min(32767, value - change if code & 8 else value + change))
            index = max(0, min(88, index + MOVE[code & 7]))
            out.append(value)
    if sys.byteorder == "big":
        out.byteswap()
    data = out.tobytes()
    return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(data)) + data
