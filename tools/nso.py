"""Decompress an NSO into a flat memory image."""
import struct
import sys

import lz4.block


def load(path):
    d = open(path, "rb").read()
    assert d[:4] == b"NSO0"
    flags = struct.unpack_from("<I", d, 12)[0]
    mem = bytearray()
    segs = []
    for i in range(3):
        fo, mo, sz, _ = struct.unpack_from("<4I", d, 16 + 16 * i)
        cs = struct.unpack_from("<I", d, 0x60 + 4 * i)[0]
        b = d[fo : fo + (cs if flags >> i & 1 else sz)]
        if flags >> i & 1:
            b = lz4.block.decompress(b, uncompressed_size=sz)
        mem.extend(b"\0" * (mo - len(mem)))
        mem.extend(b)
        segs.append((mo, sz))
    return bytes(mem), segs, d[0x40:0x60].hex()


if __name__ == "__main__":
    m, s, bid = load(sys.argv[1])
    open(sys.argv[2], "wb").write(m)
    print([(hex(a), hex(b)) for a, b in s], bid)
