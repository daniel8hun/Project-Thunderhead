"""Usage: make_shell_icons.py <extracted gamedata (weapons + units/tankmodels)> <config/gui.blk as text (aces)>
                             <config/modifications.blk as text (char)> <extracted atlases (gameuiskin/)>
                             <game version> <out shell_icons.json> <out icon folder>

The game's own shell pictures for the in-game ammo boxes (Customization > Shell icons overlay). Same rules as the
game's HUD (gui.vromfs scripts/weaponry/bulletsvisual.nut + bulletsinfo.nut, read 27 Nov 2026):
- a bullet set = the loose bullet/rocket blocks of a weapon file (stock, key "") or a named top-level block of them;
- picture per bullet = config/gui.blk bullet_icons[bulletType (before any '@')]; a bullet's guiCustomIcon (another
  bullet type) is looked up instead; unknown types -> default_shell (15 mm and up) / default_ball;
- a mission's bullets0..3 name a modification; modifications.blk effects bulletMod / additiveBulletMod name the
  weapon file's block (76mm_AP_1942 -> 76mm_ussr_AP_1942) - "mods" holds the ones that differ;
- a belt (several bullets drawn side by side) = a gun file (bullet blocks) with isBulletBelt not 'no' or
  bulletsCartridge > 1, and no useSingleIconForBullet; otherwise only the first bullet's picture is drawn.
Writes {"version", "ratio": {picture: width/height}, "weapons": {file: {set: [pictures, belt?]}},
"mods": {modification: block}, "vehicles": {tank (lower case): [weapon files in order]}} and the pictures as PNG (from the game's .avif atlas files).
"""
import json, os, re, sys

G, GUI, MODS, ATL, VER, OUT, ICONS = sys.argv[1:8]


def parse(path):
    """A text BLK as nested nodes: {"n": name, "p": {param: value}, "c": [child nodes]}."""
    root = {"n": "", "p": {}, "c": []}
    stack = [root]
    for line in open(path, encoding="utf-8", errors="ignore"):
        s = line.strip()
        if s.endswith("{}"):
            stack[-1]["c"].append({"n": s[:-2].strip(), "p": {}, "c": []})
        elif s.endswith("{"):
            node = {"n": s[:-1].strip(), "p": {}, "c": []}
            stack[-1]["c"].append(node)
            stack.append(node)
        elif s == "}":
            if len(stack) > 1:
                stack.pop()
        else:
            m = re.match(r'([\w.]+):(\w+)=(.*)$', s)
            if m and m.group(1) not in stack[-1]["p"]:
                v = m.group(3).strip()
                stack[-1]["p"][m.group(1)] = v[1:-1] if v.startswith('"') else v
    return root


def table(text, name):
    m = re.search(r"(?m)^%s\{\n(.*?)\n\}" % name, text, re.S)
    return {k: a or b for k, a, b in re.findall(r'^\s*(\w+):\w=(?:"([^"]*)"|(\S+))', m.group(1), re.M)}


gui = open(GUI, encoding="utf-8", errors="ignore").read()
ICON = table(gui, "bullet_icons")
RATIO = {k: float(v) for k, v in table(gui, "bullet_icon_aspect_ratio").items()}
yes = lambda v: str(v).lower() in ("yes", "true", "1")


def bullet_set(blocks, belt):
    """[pictures..., belt] for a list of bullet / rocket blocks, or None."""
    pics = []
    for b in blocks:
        inner = next((c for c in b["c"] if c["n"] == "rocket"), None)
        par = inner["p"] if inner and b["n"] == "bullet" else b["p"]
        if not pics and "caliber" not in par:
            continue
        btype = b["p"].get("bulletType") or b["n"]
        caliber = float(par.get("caliber", 0) or 0) * 1000
        key = (par.get("guiCustomIcon") or btype).split("@")[0]  # guiCustomIcon names a bullet type too
        pic = ICON.get(key) or ICON["default_shell" if caliber >= 15 else "default_ball"]
        pics.append(pic)
    return pics + [belt] if pics else None


weapons = {}
wdir = os.path.join(G, "weapons", "groundmodels_weapons")
for f in sorted(os.listdir(wdir)):
    if not f.endswith(".blk"):
        continue
    w = parse(os.path.join(wdir, f))
    p = w["p"]
    belt = (not yes(p.get("useSingleIconForBullet", "no"))) and \
        (p.get("isBulletBelt", "yes").lower() not in ("no", "false") or int(p.get("bulletsCartridge", 0) or 0) > 1)
    sets = {}

    def add(key, node):
        kids = [c for c in node["c"] if c["n"] == "bullet"]
        gun = bool(kids)
        kids = kids or [c for c in node["c"] if c["n"] == "rocket"]
        s = bullet_set(kids, belt and gun)
        if s:
            sets[key] = s

    add("", w)
    for c in w["c"]:
        if c["n"] not in ("bullet", "rocket") and any(k["n"] in ("bullet", "rocket") for k in c["c"]):
            add(c["n"], c)
    if sets:
        weapons[f[:-4].lower()] = sets

WREF = re.compile(r'groundmodels_weapons/([^"/]+)\.blk"', re.I)
vehicles = {}
tdir = os.path.join(G, "units", "tankmodels")
for f in sorted(os.listdir(tdir)):
    if not f.endswith(".blk"):
        continue
    text = open(os.path.join(tdir, f), encoding="utf-8", errors="ignore").read()
    order = []
    for m in WREF.finditer(text):
        n = m.group(1).lower()
        if n in weapons and n not in order:
            order.append(n)
    pre = re.search(r'weapon_presets\{\s*preset\{.*?blk:t="[^"]*/([^"/]+\.blk)"', text, re.S | re.I)
    if pre:
        pf = os.path.join(tdir, "weaponpresets", pre.group(1).lower())
        if os.path.isfile(pf):
            for m in WREF.finditer(open(pf, encoding="utf-8", errors="ignore").read()):
                n = m.group(1).lower()
                if n in weapons and n not in order:
                    order.append(n)
    if order:
        vehicles[f[:-4].lower()] = order

mods = {}
for node in next((c for c in parse(MODS)["c"] if c["n"] == "modifications"), {"c": []})["c"]:
    eff = next((c for c in node["c"] if c["n"] == "effects"), None)
    to = eff and (eff["p"].get("bulletMod") or eff["p"].get("additiveBulletMod"))
    if to and to != node["n"]:
        mods[node["n"]] = to

from PIL import Image
os.makedirs(ICONS, exist_ok=True)
used = sorted({p for sets in weapons.values() for s in sets.values() for p in s[:-1]})
missing = []
for name in used:
    src = os.path.join(ATL, "gameuiskin", name + ".avif")
    if os.path.isfile(src):
        Image.open(src).convert("RGBA").save(os.path.join(ICONS, name + ".png"), optimize=True)
    else:
        missing.append(name)
json.dump({"version": VER, "ratio": RATIO, "weapons": weapons, "mods": mods, "vehicles": vehicles},
          open(OUT, "w"), separators=(",", ":"))
print("%d weapon files, %d tanks, %d pictures (missing: %s) -> %s" % (
    len(weapons), len(vehicles), len(used) - len(missing), ", ".join(missing) or "none", OUT))
