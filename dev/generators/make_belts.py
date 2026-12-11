"""Usage: make_belts.py <extracted gamedata (weapons)> <game version> <out belts.json>

The named ammo belts of every gun file, for the Loadout Fixer's 'belts' part: {"version", "guns": {"gamedata/weapons/
x.blk": [belt names]}}. A belt = a top-level block of the gun file that holds bullet blocks (M60_air_targets,
M60_stealth...); the loose top-level bullet blocks are the default belt and have no name.
"""
import json, os, re, sys

G, VER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
guns = {}
for dp, _, fs in os.walk(os.path.join(G, "weapons")):
    for f in fs:
        if not f.endswith(".blk"):
            continue
        p = os.path.join(dp, f)
        names, depth, cur, has = [], 0, None, False
        for line in open(p, encoding="utf-8", errors="ignore"):
            s = line.strip()
            if s.endswith("{"):
                depth += 1
                if depth == 1:
                    cur, has = s[:-1].strip(), False
                elif depth == 2 and s[:-1].strip() == "bullet":
                    has = True
            elif s == "}":
                if depth == 1 and has and cur != "bullet":
                    names.append(cur)
                depth -= 1
        if names:
            key = ("gamedata/" + os.path.relpath(p, G).replace(os.sep, "/")).lower()
            guns[key] = sorted(set(names))
json.dump({"version": VER, "guns": guns}, open(OUT, "w"), separators=(",", ":"))
print("%d guns with named belts -> %s" % (len(guns), OUT))
