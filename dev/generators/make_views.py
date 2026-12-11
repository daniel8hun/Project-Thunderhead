"""Builds views.json for Loadout Fixer from extracted game files:
weapon file -> camera view name it needs, and view name -> settings copied from a native carrier."""
import os, re, json, sys
G = sys.argv[1]; ver = sys.argv[2]
weapons, views, donor = {}, {}, {}
texts = {}
for root, _, files in os.walk(os.path.join(G, "weapons")):
    for f in files:
        rel = os.path.relpath(os.path.join(root, f), os.path.dirname(G)).replace("\\", "/").lower()
        texts[rel] = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()


def own_needs(t):
    """What a weapon file itself asks of the aircraft: 'laser' (laser seeker), 'camera' (aimed with a camera),
    plus the named camera view (gunnerOpticsName). Same rules the fixer uses on Ask3lad's text copies."""
    n = set()
    if 'guidanceType:t="laser"' in t:
        n |= {"laser", "camera"}
    if 'designationSourceType:t="camera"' in t:
        n.add("camera")
    m = re.search(r'gunnerOpticsName:t="([^"]+)"', t)
    return n, (m.group(1) if m else None)


needs, done = {}, {}


def resolve(rel, depth=0):
    """Needs of a weapon file, following launchers / racks / containers to the weapon inside."""
    if rel in done:
        return done[rel]
    done[rel] = (set(), None)
    t = texts.get(rel)
    if t is None or depth > 4:
        return done[rel]
    n, view = own_needs(t)
    for inner in re.findall(r'\bblk:t="([^"]+)"', t):
        r = inner.replace("\\", "/").lower()
        r = r[len("gamedata/"):] if r.startswith("gamedata/") else r
        r = "gamedata/" + r if not r.startswith("gamedata/") else r
        n2, v2 = resolve(r, depth + 1)
        n |= n2
        view = view or v2
    done[rel] = (n, view)
    return done[rel]


for rel in texts:
    n, view = resolve(rel)
    if n:
        needs[rel] = sorted(n)
    if view:
        weapons[rel] = view
need = set(weapons.values())
FM = os.path.join(G, "flightmodels")
for f in sorted(os.listdir(FM), key=lambda f: (f.startswith("nt_") or "killstreak" in f, f)):  # player aircraft first
    if not f.endswith(".blk"): continue
    t = open(os.path.join(FM, f), encoding="utf-8", errors="replace").read()
    m = re.search(r"\ngunnerOpticFps\{\n(.*?)\n\}", t, re.S)
    if not m: continue
    for blk in re.finditer(r"\n  (\w+)\{\n(.*?)\n  \}", "\n" + m.group(1), re.S):
        body = blk.group(2)
        n = re.search(r'name:t="([^"]+)"', body)
        if n and n.group(1) in need and n.group(1) not in views:
            rows = []
            for ln in body.split("\n"):
                k = re.match(r'\s*(\w+):(\w+)=(.*)$', ln)
                if k and k.group(1) != "name":
                    rows.append(f"{k.group(1)}:{k.group(2)} = {k.group(3)}")
            views[n.group(1)] = rows
            donor[n.group(1)] = f[:-4]
missing = sorted(need - set(views))
json.dump({"game_version": ver, "weapons": weapons, "needs": needs, "views": views, "donor": donor}, open(sys.argv[3], "w"), indent=0, sort_keys=True)
print(len(weapons), "weapons,", len(views), "views; no native view for:", missing)
print(len(needs), "weapon files need camera/laser")
for k in ["gamedata/weapons/rocketguns/su_kh_38ml.blk", "gamedata/weapons/containers/m272_hellfire_x4.blk",
          "gamedata/weapons/rocketguns/su_kh_59m.blk", "gamedata/weapons/bombguns/su_umpk_3000.blk",
          "gamedata/weapons/rocketguns/us_aim_120d.blk", "gamedata/weapons/rocketguns/su_kh_38mt.blk"]:
    print(" ", k.rsplit("/", 1)[1], needs.get(k), weapons.get(k))
