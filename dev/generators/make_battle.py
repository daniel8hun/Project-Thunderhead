"""Builds battle.json for the Map Writer's Air Battle tab from extracted game files:
every player aircraft/helicopter with nation, battle rating, role, theaters, display name and the
weapon presets an AI can be given (best all-missile, best IR-only, guns-only)."""
import csv, json, os, re, sys

G, CHAR, LANG, VER, OUT = sys.argv[1:6]
FM = os.path.join(G, "flightmodels")
WEAP = os.path.join(G, "weapons")
NATIONS = ["usa", "germany", "ussr", "britain", "japan", "china", "italy", "france", "sweden", "israel"]

wpcost = open(os.path.join(CHAR, "wpcost.blk"), encoding="utf-8").read()
tags_txt = open(os.path.join(CHAR, "unittags.blk"), encoding="utf-8").read()
names = {}
with open(LANG, encoding="utf-8") as f:
    for row in csv.reader(f, delimiter=";"):
        if len(row) > 1 and row[0].endswith("_shop"):
            names[row[0][:-5].lower()] = row[1]

seeker_cache = {}


def seeker(blk):
    """'ir', 'radar', 'other' or None (not a guided air-to-air missile file)."""
    p = os.path.join(G, blk.replace("gameData/", "").replace("Weapons/", "weapons/").lower())
    if p in seeker_cache:
        return seeker_cache[p]
    s = None
    if os.path.isfile(p):
        t = open(p, encoding="utf-8", errors="replace").read()
        g = re.search(r'guidanceType:t="(\w+)"', t)
        if g:  # the game's own label: radar, optical (= IR for air-to-air), ir, beamRiding, saclos...
            s = {"radar": "radar", "optical": "ir", "ir": "ir"}.get(g.group(1), "other")
        else:  # a launcher/container: look at the missile inside
            for inner in re.findall(r'blk:t="([^"]+)"', t):
                s = seeker(inner)
                if s:
                    break
    seeker_cache[p] = s
    return s


def weapons_in(text):
    """(trigger, blk) of every Weapon{} in a piece of text (the two need not be next to each other)."""
    out = []
    for part in text.split("Weapon{")[1:]:
        trg = re.search(r'trigger:t="([^"]+)"', part)
        blk = re.search(r'\bblk:t="([^"]+)"', part)
        if trg and blk:
            out.append((trg.group(1), blk.group(1)))
    return out


def unit_block(text, uid):
    m = re.search(r"\n%s\{\n(.*?)\n\}" % re.escape(uid), text, re.S)
    return m.group(1) if m else ""


out = {}
for m in re.finditer(r"\n([\w\-]+)\{\n  type:t=\"(aircraft|helicopter)\"(.*?)\n\}", tags_txt, re.S):
    uid, typ, body = m.group(1), m.group(2), m.group(3)
    tg = re.search(r"\n  tags\{(.*?)\n  \}", body, re.S)
    tags = set(re.findall(r"(\w+):b=yes", tg.group(1))) if tg else set()
    if "canNotGoToBattle" in tags or "type_drone" in tags or re.search(r"killstreak|ucav|uav_|_test|event", uid):
        continue
    wc = unit_block(wpcost, uid)
    er = re.search(r"economicRankHistorical:i=(\d+)", wc)
    cty = re.search(r'country:t="country_(\w+)"', wc)
    fm = os.path.join(FM, uid.lower() + ".blk")
    if not (er and cty and os.path.isfile(fm)):
        continue
    nat = cty.group(1)
    op = [c[8:] for c in tags if c.startswith("country_")]
    nation = op[0] if op and op[0] in NATIONS else nat
    if nation not in NATIONS:
        nation = nat
    if typ == "helicopter":
        role = "heli"
    elif "type_jet_fighter" in tags or "type_interceptor" in tags or "type_aa_fighter" in tags:
        role = "jet" if "type_jet_fighter" in tags else "fighter"
    elif "type_fighter" in tags:
        role = "fighter"
    elif "type_assault" in tags or "type_strike_aircraft" in tags:
        role = "strike"
    else:
        role = "bomber"
    ft = open(fm, encoding="utf-8", errors="replace").read()
    fmf = re.search(r'fmFile:t="([^"]+)"', ft)
    fmp = os.path.join(FM, *(fmf.group(1).lower().replace("gamedata/flightmodels/", "").split("/") if fmf else ["fm", uid.lower() + ".blk"]))
    eng = open(fmp, encoding="utf-8", errors="replace").read() if os.path.isfile(fmp) else ""
    # jet = the flight model's engine type (attack jets like the A-10 have no "jet" tag)
    kinds = set(re.findall(r'Type:t="(Jet|Rocket|Inline|Radial|TurboProp|Rotary)"', eng))
    jet = bool(kinds & {"Jet", "Rocket"}) if kinds else ("type_jet_fighter" in tags or "type_jet_bomber" in tags)
    t = open(fm, encoding="utf-8", errors="replace").read()
    # slot presets: (slot index, preset name) -> [(trigger, blk)]
    slots = {}
    ws = re.search(r"\nWeaponSlots\{\n(.*?)\n\}", t, re.S)
    if ws:
        for s in re.finditer(r"\n  WeaponSlot\{\n(.*?)\n  \}", ws.group(1), re.S):
            idx = re.search(r"index:i=(\d+)", s.group(1))
            for p in re.finditer(r"\n    WeaponPreset\{\n(.*?)\n    \}", s.group(1), re.S):
                nm = re.search(r'name:t="([^"]+)"', p.group(1))
                if idx and nm:
                    slots[(int(idx.group(1)), nm.group(1))] = weapons_in(p.group(1))
    presets, cas, cas_g = {}, [], []
    wp = re.search(r"\nweapon_presets\{\n(.*?)\n\}", t, re.S)
    for p in re.finditer(r'name:t="([^"]+)"\s*\n\s*blk:t="([^"]+)"', wp.group(1) if wp else ""):
        pf = os.path.join(FM, "weaponpresets", p.group(2).rsplit("/", 1)[-1].lower())
        if not os.path.isfile(pf):
            continue
        pt = open(pf, encoding="utf-8", errors="replace").read()
        weapons = weapons_in(pt)
        for s, n in re.findall(r'slot:i=(\d+)\s*\n\s*preset:t="([^"]+)"', pt):
            weapons += slots.get((int(s), n), [])
        aam = [seeker(b) for trg, b in weapons if trg == "aam"]
        bombs = sum(1 for trg, _ in weapons if trg in ("bombs", "rockets", "agm", "atgm", "torpedoes", "guided bombs"))
        presets[p.group(1)] = (len(aam), sum(1 for a in aam if a == "radar"), all(a == "ir" for a in aam), bombs)
        # ground attack: bombs, rockets, air-to-ground missiles, guided bombs (an AI may fire guided ones blind)
        if any(trg in ("bombs", "rockets", "atgm", "guided bombs") for trg, _ in weapons) and \
                not any(trg == "torpedoes" for trg, _ in weapons):
            cas.append(p.group(1))
            if any(trg in ("atgm", "guided bombs") for trg, _ in weapons):
                cas_g.append(p.group(1))
    if not presets:
        continue
    # best presets: most missiles (radar first), fewest bombs; IR-only; guns = no missiles, fewest bombs
    def pick(cands, key):
        return max(cands, key=key) if cands else None
    p_all = pick([k for k, v in presets.items() if v[0]], lambda k: (presets[k][0] + presets[k][1], -presets[k][3]))
    p_ir = pick([k for k, v in presets.items() if v[0] and v[2]], lambda k: (presets[k][0], -presets[k][3]))
    p_bomb = pick([k for k, v in presets.items() if v[3]], lambda k: (presets[k][3], -presets[k][0]))
    p_gun = pick([k for k, v in presets.items() if not v[0]], lambda k: (-presets[k][3], k.endswith("default")))
    theaters = sorted(tags & {"western_front", "eastern_front", "pacific", "mediterranean", "far_eastern_front",
                               "korean_front", "britain", "berlin", "stalingrad", "midway", "guadalcanal", "malta",
                               "sicily", "bulge", "ruhr", "korsun", "honolulu", "wake_island", "khalkin_gol"})
    raw = names.get(uid.lower(), uid)
    # the game prefixes foreign-operated / captured aircraft with a flag symbol: note it, show the plain name
    # a leading symbol is the game's flag marker for foreign-operated / captured aircraft (☢ = nuclear-capable)
    foreign = bool(re.match(r'[^\w\s("\u2622]', raw))
    name = re.sub(r'^[^\w("]+', "", raw.replace("\xa0", " ")).strip()
    name = re.sub(r"[\u2400-\u27bf\uf000-\uf8ff]", "", name)
    out[uid] = {"name": name, "foreign": foreign, "nation": nation, "br": round(1 + int(er.group(1)) / 3, 1),
                "role": role, "jet": jet, "theaters": theaters,
                "presets": {"all": p_all or p_gun, "ir": p_ir or p_gun, "guns": p_gun or p_all,
                            "bombs": p_bomb or p_gun or p_all},
                # every ground-attack loadout (strategic bombers too); the Map Writer only uses the unguided ones
                "cas": sorted(cas),
                "cas_guided": sorted(cas_g)}

# 11 Dec: aircraft files with no fmFile line - the game then loads fm/<unit class>.blk, so an AI wrapper of one (air_battle
# .no_avionics) must name the flight model itself. EVERY aircraft file, not only the ones in "aircraft": a Map Writer
# mission also wraps the aircraft Ask3lad's app placed (Ju 52, C-47, Li-2 ... are not in the list above).
fm_default = sorted(f[:-4].lower() for f in os.listdir(FM) if f.endswith(".blk") and os.path.isfile(os.path.join(FM, f))
                    and not re.search(r'fmFile:t\s*=\s*"', open(os.path.join(FM, f), encoding="utf-8", errors="replace").read()))
json.dump({"game_version": VER, "aircraft": out, "fm_default": fm_default}, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
roles = {}
for v in out.values():
    roles[v["role"]] = roles.get(v["role"], 0) + 1
print(len(out), "units", roles)
for k in ["f_15c_msip2", "bf-109f-4", "mh_60l_dap", "ef_2000_typhoon_aesa", "mig_29_9_12", "spitfire_mk9c"]:
    print(k, out.get(k))
