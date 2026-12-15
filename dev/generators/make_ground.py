"""Adds "tanks" to battle.json for the Map Writer's Ground Battle tab, from extracted game files:
every player tank with nation, battle rating, role (light/medium/heavy/td/spaa), display name and its
default weapon preset (what an AI tank needs in 'weapons:t').
usage: make_ground.py <tankmodels dir> <char config dir> <units.csv> <battle.json>"""
import csv, json, os, re, sys

TM, CHAR, LANG, OUT = sys.argv[1:5]
NATIONS = ["usa", "germany", "ussr", "britain", "japan", "china", "italy", "france", "sweden", "israel"]
ROLES = [("type_spaa", "spaa"), ("type_tank_destroyer", "td"), ("type_heavy_tank", "heavy"),
         ("type_medium_tank", "medium"), ("type_light_tank", "light")]

wpcost = open(os.path.join(CHAR, "wpcost.blk"), encoding="utf-8").read()
tags_txt = open(os.path.join(CHAR, "unittags.blk"), encoding="utf-8").read()
names = {}
with open(LANG, encoding="utf-8") as f:
    for row in csv.reader(f, delimiter=";"):
        if len(row) > 1 and row[0].endswith("_shop"):
            names[row[0][:-5].lower()] = row[1]

def rank(bt):
    """How good a shell type is against tanks (higher = better; None = not for the main gun's AI)."""
    for pre, r in (("apds_fs", 6), ("apds", 5), ("heat_fs", 4), ("apcbc", 3.5), ("aphebc", 3.5), ("aphe", 3.5),
                   ("apbc", 3.5), ("apcr", 3), ("apc", 3.5), ("hesh", 3), ("heat", 3), ("sap", 2.5), ("ap", 2)):
        if bt.startswith(pre):
            return r
    return None  # HE, smoke, ATGMs (an AI fires those unguided), SAMs...


def best_shell(gun_blk, mods):
    """(ammo name for 'bullets0', bullet type) of the main gun's best anti-tank shell; '' = the gun's default.
    The gun file lists every shell of that gun; this tank only has the default and those in its modifications."""
    p = os.path.join(TM, "..", "..", "weapons", "groundmodels_weapons", gun_blk.rsplit("/", 1)[-1].lower())
    if not os.path.isfile(p):
        return "", ""
    t = open(p, encoding="utf-8", errors="replace").read()
    cands = []
    d = re.search(r'(?m)^bullet\{\n.*?bulletType:t="(\w+)"', t, re.S)
    if d:
        cands.append(("", d.group(1)))
    for b in re.finditer(r'(?m)^(\w+)\{\n  bullet\{\n.*?bulletType:t="(\w+)"', t, re.S):
        if b.group(1) in mods:
            cands.append((b.group(1), b.group(2)))
    cands = [(n, bt) for n, bt in cands if rank(bt) is not None]
    if not cands:
        return "", ""
    top = max(rank(bt) for _, bt in cands)
    return [c for c in cands if rank(c[1]) == top][-1]  # the last listed = usually the newest of that kind


def features(t):
    """What a vehicle can do, for the fair match system: main gun calibre (mm), ATGMs, SAMs, a search radar."""
    wd = os.path.join(TM, "..", "..", "weapons", "groundmodels_weapons")
    cw = re.search(r"\ncommonWeapons\{(.*?)\n\}", t, re.S)
    types, cal = set(), 0.0
    weapons = []
    for wb in (cw.group(1) if cw else "").split("Weapon{")[1:]:
        tr, bk = re.search(r'trigger:t="(\w+)"', wb), re.search(r'blk:t="([^"]+)"', wb)
        if tr and bk:
            weapons.append((tr.group(1), bk.group(1)))
    for trig, blk in weapons:
        p = os.path.join(wd, blk.rsplit("/", 1)[-1].lower())
        if "dummy" in blk or not os.path.isfile(p):
            continue
        w = open(p, encoding="utf-8", errors="replace").read()
        types |= set(re.findall(r'bulletType:t="(\w+)"', w))
        c = re.search(r"caliber:r=([\d.]+)", w)
        if trig == "gunner0" and c and not cal:
            cal = round(float(c.group(1)) * 1000)
    return {"cal": cal, "atgm": any(b.startswith("atgm") for b in types),
            "sam": any(b.startswith(("sam", "aam")) for b in types),
            "radar": "radarAntenaSpeed" in t or "\nsensors{" in t,
            # 15 Dec: on wheels (armoured cars, wheeled tank destroyers, trucks) - they can't turn on the spot
            "wheeled": 'trackPhysMat:t="wheel"' in t}


out = {}
for m in re.finditer(r"\n([\w\-]+)\{\n  type:t=\"tank\"(.*?)\n\}", tags_txt, re.S):
    uid, body = m.group(1), m.group(2)
    tg = re.search(r"\n  tags\{(.*?)\n  \}", body, re.S)
    tags = set(re.findall(r"(\w+):b=yes", tg.group(1))) if tg else set()
    # skip: test / event units. The SAM systems split over several vehicles (TEL launcher + TADS radar) are kept
    # for matching YOUR vehicle only: an AI launcher can't use the other vehicle's radar ("player_only")
    if re.search(r"killstreak|_test|event|tutorial|dummy", uid.lower()):
        continue
    split = bool(re.search(r"_launcher$|_fcs$", uid.lower()))
    if "canNotGoToBattle" in tags and not split:
        continue
    role = next((r for t, r in ROLES if t in tags), None)
    wc = re.search(r"\n%s\{\n(.*?)\n\}" % re.escape(uid), wpcost, re.S)
    wc = wc.group(1) if wc else ""
    er = re.search(r"economicRankHistorical:i=(\d+)", wc)
    cty = re.search(r'country:t="country_(\w+)"', wc)
    fp = os.path.join(TM, uid.lower() + ".blk")
    if not (role and er and cty and os.path.isfile(fp)):
        continue
    t = open(fp, encoding="utf-8", errors="replace").read()
    wp = re.search(r'\nweapon_presets\{.*?name:t="([^"]+)"', t, re.S)
    if not wp:
        continue
    gun = re.search(r'\ncommonWeapons\{.*?trigger:t="gunner0"\s*\n\s*blk:t="([^"]+)"', t, re.S)
    mods = re.search(r"\nmodifications\{\n(.*?)\n\}", t, re.S)
    mods = set(re.findall(r"(?m)^  (\w+)\{", mods.group(1))) if mods else set()
    shell, shell_type = best_shell(gun.group(1), mods) if gun and role != "spaa" else ("", "")
    nat = cty.group(1)
    op =[c[8:] for c in tags if c.startswith("country_")]
    nation = op[0] if op and op[0] in NATIONS else nat
    raw = names.get(uid.lower(), uid)
    foreign = bool(re.match(r'[^\w\s("☢]', raw))  # leading flag symbol = foreign-operated / captured
    name = re.sub(r'^[^\w("]+', "", raw.replace("\xa0", " ")).strip()
    name = re.sub(r"[␀-➿-]", "", name)
    if not name:  # no shop name: keep it only if it has a real gun (the "football" M551s fire a 50 kg ball)
        if not shell_type:
            continue
        name = uid
    out[uid] = {"name": name, "foreign": foreign, "nation": nation, "br": round(1 + int(er.group(1)) / 3, 1),
                "role": role, "preset": wp.group(1), "shell": shell, "shell_type": shell_type, **features(t)}
    if split:
        out[uid]["player_only"] = True

data = json.load(open(OUT, encoding="utf-8"))
data["tanks"] = out
json.dump(data, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
roles = {}
for v in out.values():
    roles[v["role"]] = roles.get(v["role"], 0) + 1
print(len(out), "tanks", roles, "player-only:", sorted(k for k, v in out.items() if v.get("player_only")))
for k in ["germ_pzkpfw_IV_ausf_H", "ussr_t_34_85_zis_53", "us_m4a3e8_76w_sherman", "ussr_t_90m_2020", "uk_challenger_2"]:
    print(k, out.get(k))
