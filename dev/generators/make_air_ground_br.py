"""Adds "gbr" to the aircraft in battle.json: the battle rating the game uses for an aircraft in ground battles
(wpcost.blk, economicRankTankHistorical). Aircraft without one keep only "br" (the game then uses the air one).
usage: make_air_ground_br.py <char config dir> <battle.json>"""
import json, os, re, sys

CHAR, OUT = sys.argv[1:3]
wpcost = open(os.path.join(CHAR, "wpcost.blk"), encoding="utf-8").read()
rank = {m.group(1).lower(): int(r.group(1))
        for m in re.finditer(r'^"?([\w\-]+)"?\s*\{(.*?)^\}', wpcost, re.S | re.M)
        for r in [re.search(r'economicRankTankHistorical"?:i=(\d+)', m.group(2))] if r}
data = json.load(open(OUT, encoding="utf-8"))
n = 0
for k, v in data["aircraft"].items():
    v.pop("gbr", None)
    if k.lower() in rank:
        v["gbr"] = round(1 + rank[k.lower()] / 3, 1)
        n += 1
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
print("ground-battle BR for %d of %d aircraft" % (n, len(data["aircraft"])))
