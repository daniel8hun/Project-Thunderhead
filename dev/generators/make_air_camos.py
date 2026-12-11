"""Makes data/air_camos.json: the texture files of every downloadable camo of every aircraft, for the support
aircraft camo picker (support_camo.py). From the game's own index dldata/downloadable_skins.blk.
usage: make_air_camos.py <downloadable_skins.blk> <battle.json> <air_camos.json>
The index is in regional.vromfs.bin - take the newest one (War Thunder\\cache\\binary.<version>\\ if it is there,
else the game folder):  wt-unpack extract -o reg regional.vromfs.bin  ->  reg/dldata/downloadable_skins.blk
Result: {aircraft: {camo: [[texture pattern, lod2 file id, lod0 file id], ...]}}. The game downloads either the small
(lod2) or the full (lod0) file to cache/content/<first 2 characters>/<rest>.ddsx - support_camo.tex_file picks. Entries with "param"
(a shader value, not a texture swap) are left out; a camo that has only those is not listed.
Also "#hidden": {vehicle: [camo, ...]} - every downloadable camo of every vehicle (ground, air, naval). They can't
show on Ask3lad's copy of your own vehicle (the game looks them up by the real vehicle's file name, and loads the
player's vehicle before any carrier), so skins.camos() leaves them out of the Ground / Air / Naval rows."""
import json, re, sys
IDX, BATTLE, OUT = sys.argv[1:4]
battle = json.load(open(BATTLE, encoding="utf-8"))
air, skins = {k.lower() for k in battle["aircraft"]}, battle["skins"]
hidden = {}
out, n = {}, 0
for _, body in re.findall(r'(?ms)^("?[^\s"{][^"{\n]*"?)\{\n(.*?)^\}', open(IDX, encoding="utf-8").read()):
    unit, camo = (re.search(r'^  %s:t="([^"]*)"' % k, body, re.M) for k in ("modelName", "mangledID"))
    if unit and camo and camo.group(1) in skins.get(unit.group(1).lower(), []):
        hidden.setdefault(unit.group(1).lower(), []).append(camo.group(1))
    if not (unit and camo) or unit.group(1).lower() not in air or camo.group(1) not in skins.get(unit.group(1).lower(), []):
        continue
    tex = [[pat] + [m.group(1) for m in (re.search(r'%s:t="([^"]+)"' % k, inner) for k in ("lod2", "lod0")) if m]
           for pat, inner in re.findall(r'(?ms)^  "([^"]+)"\{\n(.*?)^  \}', body) if "param:" not in inner and "lod2:t=" in inner]
    if tex:
        out.setdefault(unit.group(1).lower(), {})[camo.group(1)] = tex
        n += 1
print(len(out), "aircraft,", n, "camos; su_24m:", sorted(out.get("su_24m", {})))
print(len(hidden), "vehicles,", sum(map(len, hidden.values())), "downloadable camos hidden from the own-vehicle rows")
out["#hidden"] = {k: sorted(v) for k, v in hidden.items()}
json.dump(out, open(OUT, "w", encoding="utf-8"), separators=(",", ":"), sort_keys=True)
