"""Adds "radars" (every ground radar set, named after its vehicle) and "radar_files" to battle.json.
usage: make_radars.py <gamedata dir> <battle.json>"""
import glob, json, os, re, sys
GD, OUT = sys.argv[1:3]
data = json.load(open(OUT, encoding="utf-8"))
tanks = data["tanks"]
kind, rng = {}, {}
for f in glob.glob(os.path.join(GD, "sensors", "*.blk")):
    t = open(f, encoding="utf-8", errors="replace").read()
    m = re.search(r'^type:t="(\w+)"', t, re.M)
    b = os.path.basename(f)[:-4].lower()
    kind[b] = m.group(1) if m else ""
    rng[b] = max([float(x) for x in re.findall(r"\brange:r=([\d.]+)", t)] or [0])
sets = {}
for f in sorted(glob.glob(os.path.join(GD, "units", "tankmodels", "*.blk"))):
    unit = os.path.basename(f)[:-4]
    m = re.search(r"^sensors\{\n(.*?)^\}", open(f, encoding="utf-8", errors="replace").read(), re.M | re.S)
    if not m or unit not in tanks:
        continue
    ent = []
    for body in re.findall(r"^  sensor\{\n(.*?)^  \}", m.group(1), re.M | re.S):
        kv = re.findall(r"^\s*(\w+):(\w+)=(.*)$", body, re.M)
        blk = next((v.strip('"') for k, _, v in kv if k == "blk"), "")
        b = os.path.basename(blk)[:-4].lower()
        if kind.get(b) != "radar" or ("human", "b", "no") in kv:
            continue
        keep = ["blk:t = \"gameData/sensors/%s.blk\"" % b]
        for k, t, v in kv:
            if k in ("blk", "dmPart", "ai"):
                continue
            if k in ("turretIndex", "designationTurretIndex"):
                v = "0"
            keep.append("%s:%s = %s" % (k, t, {"yes": "true", "no": "false"}.get(v, v)))
        ent.append((b, keep))
    if ent:
        sets.setdefault(tuple(b for b, _ in ent), []).append((unit, [k for _, k in ent]))
out = []
for key, users in sets.items():
    users.sort(key=lambda u: (tanks[u[0]].get("foreign", False), tanks[u[0]]["name"]))
    names = []
    for u, _ in users:
        n = tanks[u]["name"]
        if n not in names:
            names.append(n)
    label = names[0] + (" (+%d more)" % (len(names) - 1) if len(names) > 1 else "")
    if "auto_target_tracker" in key[0]:
        label = "Optical auto-tracker, %s type" % ("tank" if "leclerc" in key[0] else "IFV")
    out.append({"name": "%s - %d km%s" % (label, round(max(rng[b] for b in key) / 1000), ", search + track" if len(key) > 1 else ""),
                "sensors": users[0][1]})
out.sort(key=lambda r: r["name"].lower())
data["radars"] = out
data["radar_files"] = sorted(b for b, k in kind.items() if k == "radar")
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
print(len(out), "radar sets;", sorted({l.split(":")[0] for r in out for s in r["sensors"] for l in s}))
for r in out:
    if "Tor" in r["name"] or "ZSU-23" in r["name"]:
        print(r)
