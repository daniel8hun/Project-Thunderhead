"""Adds "skins" to battle.json: every built-in camo of every vehicle, from char config/skins.blk.
usage: make_skins.py <skins.blk> <battle.json>"""
import json, re, sys
SK, OUT = sys.argv[1:3]
skins = {}
for u, s in re.findall(r'^"([^"/]+)/([^"]+)"\{', open(SK, encoding="utf-8").read(), re.M):
    skins.setdefault(u.lower(), set()).add(s)
data = json.load(open(OUT, encoding="utf-8"))
data["skins"] = {u: sorted(v) for u, v in skins.items()}
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
print(len(skins), "vehicles", sum(map(len, skins.values())), "skins", data["skins"].get("ussr_t_54_1951"))
