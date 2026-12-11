"""Usage: make_shell_marks.py <config/wpcost.blk as text (char)> <extracted atlases (gameuiskin/)> <shell_icons.json> <icon folder>

Adds the game's armour-plate and blast marks to data/shell_icons.json (run after make_shell_icons.py) and writes the
mark pictures (mark_<name>.png). The game's rule (gui.vromfs scripts/weaponry/bulletsinfo.nut getBulletSetIconParam +
bulletsvisual.nut + gui/weaponry/bullets.tpl, read 11 Dec 2026):
- a shell's number = its modification's bulletsIconParam in wpcost.blk (per vehicle); the stock shell uses the
  vehicle's bulletsIconParams{<weapon file>}. Belts have none.
- blast = number // 10 - 1, plate = number % 10 - 1, as indexes into config/gui.blk bullets_features_icons (below;
  the last of each is "nothing"). Both are drawn full size BEHIND the shell picture, blast first.
Writes "marks": {"mods": {modification: number}, "stock": {weapon file: number} (the most common value),
"veh": {vehicle: {modification or "@" + weapon file: number}} (only where a vehicle differs)}.
"""
import collections, json, os, re, sys

WP, ATL, OUT, ICONS = sys.argv[1:5]
PICS = ("armor_vsmall", "armor_small", "armor_middle", "armor_big", "damage_small", "damage", "explosion_small",
        "explosion_middle", "explosion_big")  # same lists as ammo_overlay.PLATE / BLAST
d = json.load(open(OUT, encoding="utf-8"))
per, path = {}, []
for line in open(WP, encoding="utf-8", errors="ignore"):
    s = line.strip()
    if s.endswith("{}"):
        continue
    if s.endswith("{"):
        path.append(s[:-1].strip().strip('"'))
    elif s == "}":
        if path:
            path.pop()
    elif len(path) >= 3 and path[-2] == "modifications":
        m = re.match(r"bulletsIconParam:i=(\d+)", s)
        if m:
            per.setdefault(path[0].lower(), {})[path[-1]] = int(m.group(1))
    elif len(path) >= 2 and path[-1] == "bulletsIconParams":
        m = re.match(r'"?([\w.\-]+)"?:i=(\d+)', s)
        if m:
            per.setdefault(path[0].lower(), {})["@" + m.group(1).lower()] = int(m.group(2))
count = collections.defaultdict(collections.Counter)
for v in per.values():
    for k, p in v.items():
        count[k][p] += 1
usual = {k: c.most_common(1)[0][0] for k, c in count.items()}
d["marks"] = {"mods": {k: p for k, p in sorted(usual.items()) if not k.startswith("@")},
              "stock": {k[1:]: p for k, p in sorted(usual.items()) if k.startswith("@")},
              "veh": {u: x for u, x in ((u, {k: p for k, p in sorted(per.get(u, {}).items()) if usual[k] != p})
                                        for u in sorted(d["vehicles"])) if x}}
from PIL import Image
for n in PICS:
    Image.open(os.path.join(ATL, "gameuiskin", n + ".avif")).convert("RGBA").save(os.path.join(ICONS, "mark_%s.png" % n), optimize=True)
json.dump(d, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
print("marks: %d modifications, %d stock weapons, %d vehicles that differ" % tuple(len(d["marks"][k]) for k in ("mods", "stock", "veh")))
