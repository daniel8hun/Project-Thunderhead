"""Usage: make_obstacles.py <objects folder: <map>.csv from level_tools\\objdump> <model_sizes.tsv> <out .pack>

13 Dec 2026: what stands on each Ground map - buildings, walls, trees - from the level's placed objects and
their models' sizes (dev\\tools\\level_tools). One grid per map, aligned with the Ground Battle route grid (the
map's sharpest picture's box, 1024 cells a side on 4 km maps, 512 on 2 km ones: 4 m cells):
  cls: 0 nothing, 1 tree / tall bush, 2 low (a wall, fence, sandbags: 1-2.5 m) or a rock / cliff,
       3 building / tall solid (2.5 m+)
  top: the tallest object's height above its base in the cell, metres (0-255)
<map>.obs = a JSON header line + zlib(cls bytes + top bytes), rows from the box's north edge (like the picture).
Run with map_writer.py importable (the boxes come from its maps.json).
"""
import csv, json, math, os, re, sys, zipfile, zlib

TREE_WORDS = ("tree", "palm", "bush", "oak", "pine", "birch", "spruce", "fir_", "poplar", "populus", "willow",
              "maple", "cypress", "cupressus", "eucalyptus", "bamboo", "sakura", "alder", "tilia", "fagus", "picea",
              "olive", "mangrove", "fraxinus", "quercus", "vachellia", "parkinsonia", "haloxylon", "betula")
LOW, MIN_H = 2.5, 1.0  # metres: lower than LOW = a low object; lower than MIN_H = ignored (kerbs, flowerpots)


SKIP_WORDS = ("bridge", "pier", "dock", "ramp", "road_", "sleeper", "crosstie", "pavement", "decal", "puddle")  # driven on / over


# rocks and cliffs: their box is far bigger than the rock (a tank drives round, or onto, the foot of a cliff), so they
# count as rough ground and cover (2), never as a building (13 Dec: Karelia's bases lost their ground to cliff boxes)
NATURAL = re.compile(r"(^|_)rocks?(_|$)|cliff|boulder|mountain|granite|sandstone|limestone|quartzite|stone_(big|huge)")


def kind(name, h):
    if any(w in name for w in SKIP_WORDS):
        return 0
    if NATURAL.search(name) and "fort" not in name and "wall" not in name:
        return 2
    if any(w in name for w in TREE_WORDS):
        return 1 if h >= 2.0 else 0
    return 3 if h >= LOW else 2


def main(objs, sizes_tsv, out):
    sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."),
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data")]
    import map_writer as mw
    from PIL import Image, ImageDraw
    size = {}
    for line in open(sizes_tsv, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        size[p[0]] = [float(v) for v in p[2:8]]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for f in sorted(os.listdir(objs)):
            dst = f[:-4]
            views = sorted(mw.MAPS.get(dst, {}).get("views", []), key=lambda v: v["box"][2] - v["box"][0])
            if not views:
                continue
            box = views[0]["box"]
            S = 1024 if box[2] - box[0] > 3000 else 512  # = ground_battle's route grid
            sx, sz = S / (box[2] - box[0]), S / (box[3] - box[1])
            items = []
            for r in csv.DictReader(open(os.path.join(objs, f), encoding="utf-8")):
                b = size.get(r["name"])
                if not b:
                    continue
                x, zz = float(r["x"]), float(r["z"])
                if not (box[0] - 60 < x < box[2] + 60 and box[1] - 60 < zz < box[3] + 60):
                    continue
                sy = float(r["sy"])
                h = b[4] * sy
                ax, az = (float(r["ax"]), float(r["az"])), (float(r["zx"]), float(r["zz"]))
                la, lz = math.hypot(*ax), math.hypot(*az)  # the axes carry the scale
                w, d = (b[3] - b[0]) * la, (b[5] - b[2]) * lz
                if h < MIN_H or (max(w, d) < 2.5 and w * d < 4.0):  # lamps, posts, flowerpots
                    continue
                k = kind(r["name"], h)
                if not k:
                    continue
                pts = [((x + ax[0] * u + az[0] * v - box[0]) * sx, (box[3] - (zz + ax[1] * u + az[1] * v)) * sz)
                       for u, v in ((b[0], b[2]), (b[3], b[2]), (b[3], b[5]), (b[0], b[5]))]
                items.append((k, min(255, int(round(h))), pts))
            cls, top = Image.new("L", (S, S), 0), Image.new("L", (S, S), 0)
            dc, dt = ImageDraw.Draw(cls), ImageDraw.Draw(top)
            for k, h, pts in sorted(items, key=lambda t: t[0]):  # trees, then low, then buildings: the solid wins
                dc.polygon(pts, fill=k, outline=k)
            for k, h, pts in sorted(items, key=lambda t: t[1]):  # lowest first: the tallest wins
                dt.polygon(pts, fill=h, outline=h)
            hdr = {"v": 1, "S": S, "box": box, "objects": len(items)}
            z.writestr(dst + ".obs", json.dumps(hdr).encode() + b"\n" + zlib.compress(cls.tobytes() + top.tobytes(), 9))
            print(dst, len(items), "objects")


if __name__ == "__main__":
    main(*sys.argv[1:4])
