"""Adds "skin_names" / "skin_desc" to battle.json: the in-game name and description of each camo.
Keys are "unit/skin" (that vehicle's own) or just "skin" (shared camos). Run after make_skins.py.
usage: make_skin_names.py <lang dir> <battle.json>"""
import csv, glob, json, os, sys
LANG, OUT = sys.argv[1:3]
loc = {}
for f in glob.glob(os.path.join(LANG, "*.csv")):
    with open(f, encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.reader(fh, delimiter=";"):
            if len(row) > 1 and row[1]:
                loc.setdefault(row[0].lower(), row[1].replace("​", "").strip())
data = json.load(open(OUT, encoding="utf-8"))
names, desc, miss, total = {}, {}, 0, 0
for unit, skins in data["skins"].items():
    for s in skins:
        total += 1
        for key, out in ((unit + "/" + s, unit + "/" + s), ("skin/" + s, s)):
            if key.lower() in loc:
                names[out] = loc[key.lower()]
                d = loc.get(key.lower() + "/desc")
                if d and d != names[out]:
                    desc[out] = d
                break
        else:
            miss += 1
data["skin_names"], data["skin_desc"] = names, desc
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
print(total, "camos,", miss, "without a name;", len(names), "names", len(desc), "descriptions")
for k in ("ussr_t_54_1951/winter", "winter", "ussr_camo_forest_black", "bf-109f-4/winter_camo"):
    print(k, "=", names.get(k), "|", desc.get(k))
