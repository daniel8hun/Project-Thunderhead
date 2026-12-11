"""Builds points.json for Loadout Fixer: for every aircraft without weapon stations (older file format), the weapon
points its loadouts use, read from the game's preset files. The Fixer can't read those on the user's PC, and
needs them to hang a camera on a point the loaded loadout doesn't use (free_point).
usage: make_points.py <extracted gamedata> <game version> <battle.json> <out.json>"""
import os, re, json, sys
G, ver, B, out = sys.argv[1:5]
FM = os.path.join(G, "flightmodels")
air = {}
for k in json.load(open(B))["aircraft"]:
    p = os.path.join(FM, k + ".blk")
    if not os.path.isfile(p):
        continue
    t = open(p, encoding="utf-8", errors="replace").read()
    if "WeaponSlots" in t:
        continue  # newer aircraft list their points in their own file
    pts = set()
    for ref in re.findall(r'blk:t="([^"]+weaponpresets/[^"]+\.blk)"', t, re.I):
        q = os.path.join(G, ref.split("/", 1)[1].lower())
        if os.path.isfile(q):
            # only external stores: a bomb-bay point sits inside the fuselage (A-26C), the camera would too
            for w in open(q, encoding="utf-8", errors="replace").read().split("Weapon{")[1:]:
                m = re.search(r'emitter:t="([^"]+)"', w)
                if m and re.search(r"external:b=(yes|true)", w):
                    pts.add(m.group(1))
    pts = sorted(e for e in pts if not re.search(r"flare|emtr|gun|exhaust", e, re.I))
    if pts:
        air[k] = pts
json.dump({"game_version": ver, "aircraft": air}, open(out, "w"), separators=(",", ":"), sort_keys=True)
print(len(air), "aircraft,", os.path.getsize(out), "bytes")
