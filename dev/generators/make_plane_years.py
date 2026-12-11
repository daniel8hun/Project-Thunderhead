"""Usage: make_plane_years.py <plane_years_curated.txt> <plane_wiki_years.json> <battle.json> <out plane_years.json>

One year per AI aircraft for Ground Battle's Historical matching (30 Nov 2026), like make_tank_years.py.
- plane_years_curated.txt (this folder): "id year  # name" per line - the source of truth, edit it to fix a year.
- plane_wiki_years.json: what the War Thunder wiki's pages say ({id: {kind s/d/f, year, first, proto}}), pulled
  with the same script in a wiki tab as the tanks (see the handoff). Only used for aircraft a game update added:
  their wiki s / d year is taken and they're printed, so they can be checked and added to the curated list.
Helicopters and the nuclear 'nt_' copies are left out (the AI never gets them in Ground Battle).
Out: {"planes": {id: year}}."""
import json, sys

CUR, WIKI, BATTLE, OUT = sys.argv[1:5]
cur = {}
for line in open(CUR, encoding="utf-8"):
    line = line.split("#")[0].split()
    if len(line) == 2:
        cur[line[0]] = int(line[1])
wiki = json.load(open(WIKI))
planes = json.load(open(BATTLE))["aircraft"]
out, new = {}, []
for i, v in sorted(planes.items()):
    if i.startswith("nt_") or v.get("role") == "heli":
        continue
    if i in cur:
        out[i] = cur[i]
        continue
    w = wiki.get(i) or {}
    y = w.get("year") if w.get("kind") in ("s", "d") else None
    new.append("%s (%s, BR %.1f): %s" % (i, v["name"], v["br"], y or "NO YEAR - left out of Historical"))
    if y:
        out[i] = y
json.dump({"planes": out}, open(OUT, "w"), separators=(",", ":"))
print("%d aircraft with a year (%d from the curated list) -> %s" % (len(out), sum(1 for i in out if i in cur), OUT))
for n in new:
    print("  NEW - check and add to the curated list:", n)
