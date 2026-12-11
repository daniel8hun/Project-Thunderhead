"""Adds tank camo transmog data to battle.json (run after make_skin_names.py):
"camo_base": {tank: its base paint texture}, "camo_pool": {pattern texture: in-game name} - every camo pattern
of every tank; also fills in tank camo names the name list missed (from each skin's nameLocId).
usage: make_camo_pool.py <gamedata dir> <lang dir> <battle.json>"""
import csv, glob, json, os, re, sys
GD, LANG, OUT = sys.argv[1:4]
loc = {}
for f in glob.glob(os.path.join(LANG, "*.csv")):
    with open(f, encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.reader(fh, delimiter=";"):
            if len(row) > 1 and row[1]:
                loc.setdefault(row[0].lower(), row[1].replace("​", "").strip())
data = json.load(open(OUT, encoding="utf-8"))
names, desc = data["skin_names"], data["skin_desc"]
base, pool, added = {}, {}, 0
get = lambda k, t: (re.search(r'^\s*%s:t="([^"]*)"' % k, t, re.M) or [None, None])[1]
for f in sorted(glob.glob(os.path.join(GD, "units", "tankmodels", "*.blk"))):
    unit = os.path.basename(f)[:-4]
    t = open(f, encoding="utf-8", errors="replace").read()
    us = re.search(r"^user_skin\{\n(.*?)^\}", t, re.M | re.S)
    froms = re.findall(r'from:t="([^"]+)"', us.group(1)) if us else []
    if not froms:  # no user-skin block: the base paint is what its camos replace
        froms = sorted(set(re.findall(r'^skin\{\n(?:.*\n)*?\s*from:t="([^"]+)"', t, re.M)))
    for body in re.findall(r"^skin\{\n(.*?)^\}", t, re.M | re.S):
        name, lid, did = get("name", body), get("nameLocId", body), get("descLocId", body)
        key = unit + "/" + name
        if lid and lid.lower() in loc and key not in names and name not in names:
            names[key] = loc[lid.lower()]
            added += 1
            if did and loc.get(did.lower(), names[key]) != names[key]:
                desc[key] = loc[did.lower()]
        rt = re.findall(r'from:t="([^"]+)"\s*to:t="([^"]+)"', body)
        if len(froms) == 1 and len(rt) == 1 and rt[0][0] == froms[0] and rt[0][1].endswith("*"):
            pool.setdefault(rt[0][1][:-1], names.get(key) or names.get(name) or loc.get((lid or "").lower()) or "")
    if len(froms) == 1 and froms[0].endswith("*") and unit in data["skins"]:
        base[unit] = froms[0]
        pool.setdefault(froms[0][:-1], "")
data["camo_base"], data["camo_pool"] = base, pool
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
print(len(base), "tanks,", len(pool), "patterns,", sum(1 for v in pool.values() if not v), "unnamed,", added, "names added")
print(base.get("ussr_zsu_57_2"), pool.get("ger_camo_carc"), [k for k, v in pool.items() if not v][:15])
