"""The modules of every ground vehicle, for Customization > Modules (28 Dec 2026): name, column and tier.
In: the unpacked game folder (char/config/modifications.blk, wpcost.blk, lang/lang/units_modifications.csv,
aces/gamedata/units/tankmodels). Out: {"mods": {id: [English name, column, usual tier]}, "tiers": {vehicle id:
{id: tier}}} - a vehicle is only listed where its tier differs. Column: 0 mobility, 1 protection, 2 firepower.
Shells and ammo packs are left out (data/shells.json knows them); so are modules no ground vehicle has.
With a third argument - the folder of the game's unpacked "gameuiskin" pictures - the modules' pictures go into
module_icons.json next to the table: {id: a 40 x 40 PNG as base64} (needs Pillow with AVIF)."""
import csv, glob, json, os, re, sys
from collections import Counter

SRC, OUT = sys.argv[1:3]
SKIN = sys.argv[3] if len(sys.argv) > 3 else None
COL = {"mobility": 0, "protection": 1, "firepower": 2}


def blocks(path, depth):
    """{name: its lines} of the blocks at this nesting depth."""
    out, d, cur = {}, 0, None
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r'\s*"?([\w\-]+)"?\s*\{\s*$', line)
        if m and d == depth:
            cur = out.setdefault(m.group(1), [])
        elif cur is not None and d > depth:
            cur.append(line.strip())
        d += line.count("{") - line.count("}")
        if d <= depth:
            cur = None
    return out


def value(lines, key, default=None):
    return next((x.split("=", 1)[1].strip().strip('"') for x in lines if x.startswith(key + ":")), default)


names = {}
for row in csv.reader(open(os.path.join(SRC, "lang/lang/units_modifications.csv"), encoding="utf-8", errors="replace"), delimiter=";"):
    if len(row) > 1 and row[0].startswith("modification/") and row[0].count("/") == 1:
        names[row[0].split("/")[1]] = re.sub(r"[\u200b\u00ad]", "", row[1]).strip()
shells = {s["mod"] for s in json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "data", "shells.json"),
                                            encoding="utf-8"))["shells"].values()}
glob_mods = blocks(os.path.join(SRC, "char/config/modifications.blk"), 1)
used, per = Counter(), {}
wp = open(os.path.join(SRC, "char/config/wpcost.blk"), encoding="utf-8", errors="replace").read().split("\n")
tanks = {os.path.basename(p)[:-4] for p in glob.glob(os.path.join(SRC, "aces/gamedata/units/tankmodels/*.blk"))}
unit = mod = None
d = 0
for line in wp:
    m = re.match(r'\s*"?([\w\-]+)"?\s*\{\s*$', line)
    if m and d == 0:
        unit = m.group(1).lower() if m.group(1).lower() in tanks else None
    elif m and d == 2 and unit:
        mod = m.group(1)
        used[mod] += 1
    elif d == 3 and unit and mod and line.strip().startswith("tier:i"):
        per.setdefault(unit, {})[mod] = int(line.split("=")[1])
    d += line.count("{") - line.count("}")
mods = {}
for k in used:
    g = glob_mods.get(k)
    if g is None or k in shells or k.endswith("_ammo_pack") or value(g, "modClass") not in COL or k not in names:
        continue
    tiers = Counter(t[k] for t in per.values() if k in t)
    mods[k] = [names[k], COL[value(g, "modClass")], tiers.most_common(1)[0][0] if tiers else int(value(g, "tier", "1"))]
tiers = {u: {k: t for k, t in v.items() if k in mods and t != mods[k][2]} for u, v in per.items()}
json.dump({"mods": mods, "tiers": {u: v for u, v in sorted(tiers.items()) if v}}, open(OUT, "w", encoding="utf-8"),
          separators=(",", ":"), sort_keys=True)
print(len(mods), "modules,", sum(1 for v in tiers.values() if v), "vehicles with a tier of their own")
if SKIN:
    import base64, io
    from PIL import Image
    have, pics = {f.lower(): os.path.join(SKIN, f) for f in os.listdir(SKIN)}, {}
    for k in mods:
        pic = re.search(r'#([^"#]+)$', value(glob_mods[k], "image", ""))
        src = have.get(pic.group(1).lower(), "") if pic else ""
        if src:
            buf = io.BytesIO()
            Image.open(src).convert("RGBA").resize((40, 40), Image.LANCZOS).save(buf, "PNG", optimize=True)
            pics[k] = base64.b64encode(buf.getvalue()).decode("ascii")
    json.dump(pics, open(os.path.join(os.path.dirname(os.path.abspath(OUT)), "module_icons.json"), "w"),
              separators=(",", ":"), sort_keys=True)
    print(len(pics), "pictures")
