"""Adds (or replaces) one map in data/mapdata1.pack: its entry in maps.json, its height data, its pictures.  (16 Dec 2026)

    make_mapdata.py <data dir> <map> <kind> "<label>" <level .blk> <full picture .rgba> <heights .png>[:n]
                    [--tank <tank picture .rgba>] [--wide <wide heights .png>] [--areas <areas .json>] [--fit-like <map>]

For a map a game update added (Spectre 35: avg_rheinland_snow, air_northern_islands). Where the inputs come from:
- level .blk   aces.vromfs.bin: levels/<map>.blk. mapCoord0/1 = the full map's corners, tankMapCoord0/1 = the tank
               picture's box (Ground maps), water_level.
- label        lang.vromfs.bin, any csv: "location/<map>".
- pictures     the game's own map pictures <map>_map and <map>_tankmap, in content\\base\\res\\locations_maps.dxp.bin:
               tools\\level_tools texdump (writes <name>.rgba + <name>.size).
- heights      wt-unpack level levels\\<map>.bin --heightmap h.png   (writes h.png + h.json; Ground: 2 m cells)
               ":n" averages n x n cells into one: Ground ":2" (4 m, like the other maps); a big Air map so that
               512 cells span it (--terrain hm2, 64 m cells: ":8").
               --wide: the whole map coarsely, for Ground maps:  ... --terrain landmesh --cell 128 --heightmap w.png
- areas        a list like areas.json's entries (battle areas, capture points, spawns) read from the map's missions
               in mis.vromfs.bin by hand; without it the map has none (its own capture points are then not offered).
- fit-like     copy another map's pre-computed mission fit (fit.json: sorts the map list) - a sister map's.
The heights are stored like the others: 0.25 m steps, 16-bit, each row delta coded (wrapping), zlib packed.
"""
import io, json, os, re, sys, zipfile, zlib
from array import array


def heights(png, n, name, src):
    import numpy as np
    from PIL import Image
    j = json.load(open(os.path.splitext(png)[0] + ".json"))
    a = np.array(Image.open(png)).astype(np.float64)
    h = j["height_min"] + (j["height_max"] - j["height_min"]) * a / 65535.0
    side = min(h.shape) // n
    h = h[:side * n, :side * n].reshape(side, n, side, n).mean(axis=(1, 3))
    q = np.rint(h * 4).astype(np.int64)
    d = q.copy()
    d[:, 1:] = q[:, 1:] - q[:, :-1]  # per row: the first height, then steps
    raw = array("h", (((int(v) + 32768) & 0xFFFF) - 32768 for v in d.flatten()))
    hdr = {"name": name, "size": side, "cell": j["cell_size"] * n, "ox": j["origin_x"], "oz": j["origin_z"], "src": src,
           "hmin": round(float(h.min()), 1), "hmax": round(float(h.max()), 1), "cover": 1.0}
    return json.dumps(hdr).encode() + b"\n" + zlib.compress(raw.tobytes(), 9)


def picture(rgba):
    from PIL import Image
    w, h = map(int, open(os.path.splitext(rgba)[0] + ".size").read().split())
    img = Image.frombytes("RGBA", (w, h), open(rgba, "rb").read()).convert("RGB")
    if w > 1024:
        img = img.resize((1024, 1024), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def main(a):
    data, name, kind, label, blk, full, hm = a[:7]
    opt = dict(zip(a[7::2], a[8::2]))
    t = open(blk, encoding="utf-8", errors="replace").read()
    p2 = lambda k: [float(v) for v in re.search(r"(?m)^%s:p2=([-\d.]+), *([-\d.]+)" % k, t).groups()]
    c0, c1 = p2("mapCoord0"), p2("mapCoord1")
    views = []
    new = {}
    if "--tank" in opt:
        t0, t1 = p2("tankMapCoord0"), p2("tankMapCoord1")
        views.append({"name": "Tank area", "img": name + "__tank.jpg", "box": t0 + t1})
        new[name + "__tank.jpg"] = picture(opt["--tank"])
    views.append({"name": "Full map", "img": name + "__full.jpg", "box": c0 + c1})
    new[name + "__full.jpg"] = picture(full)
    png, _, n = hm.partition(":")
    new[name + ".hm"] = heights(png, int(n or 1), name, "HM2")
    if "--wide" in opt:
        new[name + ".wide.hm"] = heights(opt["--wide"], 1, name, "landmesh ray tracer + HM2")
    pack = os.path.join(data, "mapdata1.pack")
    old = zipfile.ZipFile(pack)
    maps, areas, fit = (json.loads(old.read(f)) for f in ("maps.json", "areas.json", "fit.json"))
    maps[name] = {"label": label, "water": float(re.search(r"(?m)^water_level:r=([-\d.]+)", t).group(1)),
                  "corners": [c0, c1], "kind": kind, "views": views}
    if "--areas" in opt:
        areas[name] = json.load(open(opt["--areas"]))
    if "--fit-like" in opt:
        for part in ("fit", "unsuitable"):
            for k, v in list(fit[part].items()):
                if k.endswith("|" + opt["--fit-like"]):
                    fit[part][k.split("|")[0] + "|" + name] = v
    new["maps.json"] = json.dumps(maps, indent=1).encode()
    new["areas.json"] = json.dumps(areas).encode()
    new["fit.json"] = json.dumps(fit).encode()
    tmp = pack + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for i in old.infolist():
            if i.filename not in new:
                z.writestr(i, old.read(i.filename))
        for f, b in new.items():
            z.writestr(f, b)
    old.close()
    os.replace(tmp, pack)
    print(name, "->", pack, {f: len(b) for f, b in new.items() if not f.endswith(".json")})


if __name__ == "__main__":
    main(sys.argv[1:])
