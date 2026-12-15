"""Usage: make_navmesh.py <War Thunder levels folder or a copy of its avg_*.bin files> <output .pack>

13 Dec 2026: packs each Ground map's navigation mesh - the mesh the game's AI tanks drive on (unitMoveTo
move_type "navmesh") - for the Ground Battle router and preview (ground_battle.nav_polys).

Where it is: levels/<map>.bin is a Dagor "DBLD" file of tagged blocks (from offset 0x120: u32 size incl. the tag,
4-byte tag, data). The navmesh is block "Lnav" (one Detour tile) or "Lnv2" (Detour tiled mesh: a 44-byte header,
then per tile u32 ref + u32 size + tile). Both are u32 (flags | size) + zstd. Each tile is a standard Detour
dtMeshHeader ("VAND", version 7) + vertices + 32-byte dtPoly records (6 verts max). "Lnvs" (Maginot Line: a tile
cache, Detour layers that the game builds the mesh from at load) is NOT read: that map keeps the picture router.

Output: a zip of <map>.nav = a JSON header line + zlib(int32: vertex count, then x, z in decimetres per vertex,
per polygon). Needs the zstandard package (pip install zstandard; Python 3.14 has compression.zstd).
"""
import json, os, re, struct, sys, zipfile, zlib
from array import array


def decompress(blob):
    try:
        from compression import zstd  # Python 3.14+
        return zstd.decompress(blob)
    except ImportError:
        import zstandard
        return zstandard.ZstdDecompressor().decompress(blob, max_output_size=1 << 28)


def blocks(d):
    """[(tag, data offset, data size)] of a DBLD level file."""
    i, out = 0x120, []
    while i + 8 <= len(d):
        sz, tag = struct.unpack_from("<I4s", d, i)
        sz &= 0x3fffffff
        out.append((tag, i + 8, sz - 4))
        i += 4 + sz
    return out


def tile(raw):
    """One Detour tile: (vertices [(x, y, z)], polygons [(vertex indices, type)]) or None if it doesn't parse."""
    magic, ver, _, _, _, _, npoly, nvert = struct.unpack_from("<4s7i", raw, 0)
    if magic != b"VAND" or ver != 7 or not (0 < npoly < 100000 and 0 < nvert < 200000):
        return None
    o = 100
    verts = [struct.unpack_from("<3f", raw, o + 12 * i) for i in range(nvert)]
    o += 12 * nvert
    polys = []
    for _ in range(npoly):
        vs = struct.unpack_from("<6H", raw, o + 4)
        vc, at = struct.unpack_from("<BB", raw, o + 30)
        if not 0 < vc <= 6 or any(v >= nvert for v in vs[:vc]):
            return None
        polys.append((vs[:vc], at >> 6))  # type 0 = ground polygon, 1 = off-mesh link
        o += 32
    return verts, polys


def navmesh(path):
    """Polygons [[(x, z), ...]] of a level's navmesh, or None if it has none we can read."""
    d = open(path, "rb").read()
    raw = None
    for tag, o, s in blocks(d):
        if tag in (b"Lnav", b"Lnv2"):
            raw = decompress(d[o + 4:o + s])
    if raw is None:
        return None
    out = []
    for m in re.finditer(b"VAND", raw):
        t = tile(raw[m.start():])
        if t:
            verts, polys = t
            out += [[(verts[i][0], verts[i][2]) for i in vs] for vs, typ in polys if typ == 0 and len(vs) >= 3]
    return out or None


def main(src, dst):
    files = sorted(f for f in os.listdir(src) if f.startswith("avg_") and f.endswith(".bin"))
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_STORED) as z:
        for f in files:
            polys = navmesh(os.path.join(src, f))
            if not polys:
                print(f[:-4], "- no navmesh we can read")
                continue
            a = array("i")
            for q in polys:
                a.append(len(q))
                for x, zz in q:
                    a.extend((round(x * 10), round(zz * 10)))
            xs, zs = [p[0] for q in polys for p in q], [p[1] for q in polys for p in q]
            hdr = {"v": 1, "polys": len(polys), "box": [min(xs), min(zs), max(xs), max(zs)]}
            z.writestr(f[:-4] + ".nav", json.dumps(hdr).encode() + b"\n" + zlib.compress(a.tobytes(), 9))
            print(f[:-4], len(polys), "polygons")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
