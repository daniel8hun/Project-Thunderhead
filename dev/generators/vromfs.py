import struct, zstandard
K1 = struct.pack("<4I", 0xAA55AA55, 0xF00FF00F, 0xAA55AA55, 0x12481248)
K2 = struct.pack("<4I", 0x12481248, 0xAA55AA55, 0xF00FF00F, 0xAA55AA55)
def xor(b, k): return bytes(x ^ y for x, y in zip(b, k))
def vromfs_names(path):
    raw = open(path, "rb").read()
    magic, plat, size, packed = struct.unpack_from("<4sIII", raw)
    off = 16 + (8 if magic == b"VRFx" else 0)
    psize = packed & 0x3FFFFFF
    body = bytearray(raw[off:off + psize])
    if len(body) >= 16: body[:16] = xor(body[:16], K1)
    end = len(body) & ~3
    if end >= 32: body[end-16:end] = xor(body[end-16:end], K2)
    data = zstandard.ZstdDecompressor().decompressobj().decompress(bytes(body))
    names_off, count = struct.unpack_from("<II", data, 0)
    out = []
    for i in range(count):
        p = struct.unpack_from("<I", data, names_off + 8 * i)[0] if False else struct.unpack_from("<Q", data, names_off + 8*i)[0]
        e = data.index(b"\0", p)
        out.append(data[p:e].decode("utf-8", "replace"))
    return magic, plat, size, psize, len(raw), out
if __name__ == "__main__":
    import sys
    m, pl, s, ps, fl, names = vromfs_names(sys.argv[1])
    print(m, s, ps, fl, len(names)); print(names[:3]); print([n for n in names if "laserdesignatorsensor" in n.lower() or "su_apk_9" in n.lower() or n.lower().endswith("dummy_weapon.blk")])
