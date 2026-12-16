"""Usage: make_tank_years.py <tank_years_curated.txt> <wiki_years.json> <battle.json> <out tank_years.json>

One service year per tank for Ground Battle's Historical matching (27 Nov 2026).
- tank_years_curated.txt (this folder): "id year  # name" per line - the source of truth, edit it to fix a year.
  A vehicle with no known service year (16 Dec 2026: T-80BV-RM, MR-VP) gets the year its equipment belongs to,
  written "id year~": Historical matching uses it like any year, the battle's label says "based on its equipment".
- wiki_years.json: what the War Thunder wiki's pages say (kind s = service year, d = development / production,
  f = some year), pulled with a script in a wiki tab (see the handoff). Used for tanks a game update added that
  aren't in the curated list yet: their wiki s / d year is taken and they're printed, so they can be checked
  and added to the curated list.
Out: {"tanks": {id: year}, "by_equipment": [ids whose year is their equipment's]}."""
import json, sys

CUR, WIKI, BATTLE, OUT = sys.argv[1:5]
cur, tech = {}, []
for line in open(CUR, encoding="utf-8"):
    line = line.split("#")[0].split()
    if len(line) == 2:
        cur[line[0]] = int(line[1].rstrip("~"))
        if line[1].endswith("~"):
            tech.append(line[0])
wiki = json.load(open(WIKI))
tanks = json.load(open(BATTLE))["tanks"]
out, new = {}, []
for i, v in sorted(tanks.items()):
    if i in cur:
        out[i] = cur[i]
        continue
    w = wiki.get(i) or {}
    y = w.get("year") if w.get("kind") in ("s", "d") else None
    new.append("%s (%s, BR %.1f): %s" % (i, v["name"], v["br"], y or "NO YEAR - left out of Historical"))
    if y:
        out[i] = y
json.dump({"tanks": out, "by_equipment": sorted(i for i in tech if i in out)}, open(OUT, "w"), separators=(",", ":"))
print("%d tanks with a year (%d from the curated list) -> %s" % (len(out), sum(1 for i in out if i in cur), OUT))
for n in new:
    print("  NEW - check and add to the curated list:", n)
