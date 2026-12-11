"""Adds "nukes" to battle.json: every nuclear bomb in the game files (Ask3lad's database only has the ones modern
aircraft carry on stations), for the Support Aircraft tab's override list.
usage: make_nukes.py <gamedata dir> <lang dir> <battle.json>"""
import csv, glob, json, os, re, sys
GD, LANG, OUT = sys.argv[1:4]
loc = {}
for f in glob.glob(os.path.join(LANG, "*.csv")):
    with open(f, encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.reader(fh, delimiter=";"):
            if len(row) > 1 and row[1]:
                loc.setdefault(row[0].lower(), row[1].strip())
NAT = {"us": "usa", "su": "ussr", "fr": "france", "cn": "china", "uk": "britain", "germ": "germany"}
out = []
for f in sorted(glob.glob(os.path.join(GD, "weapons", "bombguns", "*.blk"))):
    t = open(f, encoding="utf-8", errors="replace").read()
    if not re.search(r"nuclear_bomb", t, re.I):
        continue
    stem = os.path.basename(f)[:-4]
    base = re.sub(r"_(30kt|5kt|nt|ang45)(_nt)?$", "", stem)
    short = (loc.get("weapons/%s/short" % stem) or loc.get("weapons/%s/short" % base) or stem).replace("☢", "")
    var = re.search(r"_(30kt|5kt)", stem)
    m = re.search(r"mass:r=([\d.]+)", t)
    out.append({"blk": "gameData/Weapons/BombGuns/%s.blk" % stem, "name": short + (" (%s)" % var.group(1) if var else ""),
                "mass": float(m.group(1)) if m else 0, "nation": NAT.get(stem.split("_")[0], "")})
data = json.load(open(OUT, encoding="utf-8"))
data["nukes"] = out
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
print(len(out), [n["name"] for n in out])
