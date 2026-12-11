"""Usage: make_ground_weapons.py <unpacked gamedata dir> <game version> <Ask3lad ground.json> <out ground_weapons.json> [units_weaponry.csv] [battle.json]

Every ground weapon file (gamedata/weapons/groundmodels_weapons) for "any weapon on any tank":
  {"game_version", "w": {file name (lower case): {
      "k": kind - "mg" | "cannon" | "missile" | "rocket" | "smoke",
      "cal": calibre in mm, "cannon": the file's cannon flag, "belt": the file says isBulletBelt yes,
      "cart": bulletsCartridge (how many it loads at once), "reload": reloadTime (s),
      "g": guidanceType of a missile, "on": [up to 4 vehicles that carry it] (from Ask3lad's ground.json),
      "n": its English in-game name (lang/units_weaponry.csv "weapons/<file>", if given)}}}
The mounting rules that use this (learned 24 Nov in game, see Handoff notes) are in the test pack's mount_rules().

5 Dec: AIRCRAFT weapons too (no bombs), keyed "air:<file>", "src": "air", "on" = aircraft (battle.json names):
  - guns (gamedata/weapons/*.blk with a gunSound{}): "snd" = [its sound's outside, cockpit] - a tank plays it only
    through ground sound keys pointing at aircraft/weapon (tested: GAU-8 on a T-90M), so the app writes a wrapper;
  - missiles / rockets (gamedata/weapons/rocketguns/*.blk, one per different rocket{}): "b" = bullet name, "mass",
    "aam" (air-to-air), "mesh"; their rocket{} blocks go to air_rockets.pack (zlib'd JSON {file: text}) next to the
    output - a ground launcher must CARRY the rocket{} (an include inside bullet{} loads as an empty launcher, tested);
  - "tpl": the ground launcher the app wraps them in - the game's own Stinger launcher (header + bullet keys)."""
import json, os, re, sys


def top(t, k):
    m = re.search(r"(?m)^%s:\w+=(.*)$" % k, t)
    return m.group(1).strip().strip('"') if m else None


def kind(fn, t):
    if "smoke" in fn:
        return "smoke"
    if re.search(r"(?m)^\s*rocket\{", t):
        return "missile" if re.search(r'guidanceType:t="\w+"', t) else "rocket"
    if top(t, "cannon") == "no" or "machinegun" in fn:
        return "mg"
    return "cannon"


def main():
    g, version, ground, dst = sys.argv[1:5]
    names = {}
    if len(sys.argv) > 5:  # the game's language file: "weapons/<file>";"<English>";...
        import csv
        for row in csv.reader(open(sys.argv[5], encoding="utf-8-sig"), delimiter=";"):
            if len(row) > 1 and row[0].startswith("weapons/") and "/" not in row[0][8:]:
                names[row[0][8:].lower()] = row[1]
    on = {}
    for v in json.load(open(ground, encoding="utf-8"))["vehicles"]:
        for w in v.get("weapons", []):
            on.setdefault(w["blk"].replace("\\", "/").rsplit("/", 1)[-1].lower(), []).append(v.get("name") or v["id"])
    wd = os.path.join(g, "weapons", "groundmodels_weapons")
    out = {}
    for fn in sorted(os.listdir(wd)):
        if not fn.endswith(".blk"):
            continue
        t = open(os.path.join(wd, fn), encoding="utf-8", errors="replace").read()
        cal = re.search(r"(?m)^\s*caliber:r=([\d.]+)", t)
        ref = re.search(r'(?m)^blk:t="[^"]*?([^"/]+\.blk)"', t) if top(t, "container") == "yes" else None
        if ref and os.path.isfile(os.path.join(wd, ref.group(1).lower())):
            # 8 Dec: a container holds another weapon (the Pantsir SM-SV's TKB-1055 = its 95Ya6M missiles) - it took
            # 'cannon' and could be swapped into a machine gun slot. Kind, calibre and guidance are the inner weapon's.
            t = t + "\n" + open(os.path.join(wd, ref.group(1).lower()), encoding="utf-8", errors="replace").read()
            cal = re.search(r"(?m)^\s*caliber:r=([\d.]+)", t)
        e = dict(k=kind(fn, t), cal=round(float(cal.group(1)) * 1000, 1) if cal else None,
                 cannon=top(t, "cannon") == "yes", belt=top(t, "isBulletBelt") == "yes",
                 cart=int(top(t, "bulletsCartridge") or 0), reload=float(top(t, "reloadTime") or 0))
        gt = re.search(r'guidanceType:t="(\w+)"', t)
        if gt:
            e["g"] = gt.group(1)
        if names.get(fn.lower()[:-4]):
            e["n"] = names[fn.lower()[:-4]]
        if fn.lower() in on:
            e["on"] = sorted(set(on[fn.lower()]))[:4]
        out[fn.lower()] = e
    tpl = air(g, names, sys.argv[6] if len(sys.argv) > 6 else None, out, os.path.join(os.path.dirname(dst) or ".", "air_rockets.pack"))
    json.dump(dict(game_version=version, w=out, tpl=tpl), open(dst, "w", encoding="utf-8"), separators=(",", ":"))
    print(len(out), "weapons,", sum("on" in e for e in out.values()), "carried by a vehicle,", os.path.getsize(dst), "bytes")


def block(lines, start):
    """The lines of the block that opens at lines[start] (to its closing brace)."""
    d = 0
    for i in range(start, len(lines)):
        d += lines[i].count("{") - lines[i].count("}")
        if d == 0:
            return lines[start:i + 1]
    return lines[start:]


def air(g, names, battle, out, pack):
    """Aircraft guns, missiles and rockets into out; rocket{} blocks into pack; returns the launcher template."""
    import hashlib, zlib
    w = os.path.join(g, "weapons")
    plane = {}
    if battle:
        plane = {k.lower(): v["name"] for k, v in json.load(open(battle, encoding="utf-8"))["aircraft"].items()}
    fm, used = os.path.join(g, "flightmodels"), {}
    preset_of = {}  # weaponPresets file -> the weapon files / presets it names
    pdir = os.path.join(fm, "weaponpresets")
    for fn in os.listdir(pdir):
        t = open(os.path.join(pdir, fn), encoding="utf-8", errors="replace").read().lower()
        preset_of[fn.lower()] = set(re.findall(r'blk:t="gamedata/weapons/(?:rocketguns/)?([\w.-]+)\.blk"', t)) | set(
            re.findall(r'preset:t="([\w.-]+)"', t))
    for fn in os.listdir(fm):
        if not fn.endswith(".blk") or fn[:-4].lower() not in plane:
            continue
        t = open(os.path.join(fm, fn), encoding="utf-8", errors="replace").read().lower()
        refs = set(re.findall(r'blk:t="gamedata/weapons/(?:rocketguns/)?([\w.-]+)\.blk"', t))  # (new style: in WeaponSlots)
        for p in re.findall(r'weaponpresets/([\w.-]+\.blk)', t):
            refs |= preset_of.get(p, set())
        for r in refs:
            used.setdefault(r, set()).add(plane[fn[:-4].lower()])
    on = lambda stem: sorted(used.get(stem.lower(), ()))[:4]
    for fn in sorted(os.listdir(w)):  # guns
        if not fn.endswith(".blk"):
            continue
        t = open(os.path.join(w, fn), encoding="utf-8", errors="replace").read()
        snd = re.search(r'(?ms)^gunSound\{(.*?)^\}', t)
        if not snd or not on(fn[:-4]):
            continue
        so, sc = (re.search(r'%s:t="([^"]+)"' % k, snd.group(1)) for k in ("outside", "cockpit"))
        cal = re.search(r"(?m)^\s*caliber:r=([\d.]+)", t)
        c = round(float(cal.group(1)) * 1000, 1) if cal else None
        e = dict(k="mg" if top(t, "cannon") == "no" or (c or 0) < 15 else "cannon", cal=c,
                 cannon=top(t, "cannon") == "yes", belt=top(t, "isBulletBelt") == "yes", cart=0, reload=0.0, src="air",
                 snd=[so.group(1) if so else "", sc.group(1) if sc else ""], on=on(fn[:-4]))
        if names.get(fn.lower()[:-4]):
            e["n"] = names[fn.lower()[:-4]]
        if so:
            same = next((k for k, v in out.items() if v.get("src") == "air" and v.get("n") and v.get("n") == e.get("n")
                         and v.get("snd") == e["snd"]), None)
            if same:  # the same gun in another file (turret / wing versions): one row, all its aircraft
                out[same]["on"] = sorted(set(out[same]["on"]) | set(e["on"]))[:4]
            else:
                out["air:" + fn.lower()] = e
    blocks, seen = {}, {}
    rd = os.path.join(w, "rocketguns")
    for fn in sorted(os.listdir(rd), key=lambda f: (len(f), f)):  # shortest name first: the plain version wins
        if not fn.endswith(".blk") or not on(fn[:-4]):
            continue
        L = open(os.path.join(rd, fn), encoding="utf-8", errors="replace").read().split("\n")
        if "rocket{" not in L:
            continue
        rk = block(L, L.index("rocket{"))
        text = "\n".join(rk)
        h = hashlib.md5(text.encode()).hexdigest()
        if h in seen:  # same missile, another name (_default, _left ...): its aircraft go to the first
            out[seen[h]]["on"] = sorted(set(out[seen[h]]["on"]) | set(on(fn[:-4])))[:4]
            continue
        t = "\n".join(rk)
        bn, ms = re.search(r'bulletName:t="([^"]+)"', t), re.search(r"(?m)^  mass:r=([\d.]+)", t)
        if not bn or not ms or "countermeasure" in fn:  # flares / chaff and odd ones: not a weapon for a tank
            continue
        gt, cal, mesh = re.search(r'guidanceType:t="(\w+)"', t), re.search(r"(?m)^  caliber:r=([\d.]+)", t), \
            re.search(r'(?m)^mesh:t="([^"]+)"', "\n".join(L))
        e = dict(k="missile" if gt else "rocket", cal=round(float(cal.group(1)) * 1000, 1) if cal else None, cannon=True,
                 belt=False, cart=1, reload=0.0, src="air", b=bn.group(1), mass=float(ms.group(1)),
                 aam="air_to_air" in (re.search(r'iconType:t="([^"]+)"', t) or [""])[0],
                 mesh=mesh.group(1) if mesh else "", on=on(fn[:-4]))
        if gt:
            e["g"] = gt.group(1)
        if names.get(fn.lower()[:-4]):
            e["n"] = names[fn.lower()[:-4]]
        seen[h] = "air:" + fn.lower()
        out[seen[h]] = e
        blocks[fn.lower()] = text
    with open(pack, "wb") as f:
        f.write(zlib.compress(json.dumps(blocks, separators=(",", ":")).encode("utf-8"), 9))
    st = open(os.path.join(w, "groundmodels_weapons", "70mm_fim_92e_stinger_launcher_user_cannon.blk"),
              encoding="utf-8").read().split("\n")
    b0 = st.index("bullet{")
    r0 = next(i for i in range(b0, len(st)) if st[i] == "  rocket{")
    print(sum(1 for e in out.values() if e.get("src") == "air"), "aircraft weapons,", len(blocks), "rocket blocks ->",
          pack, os.path.getsize(pack), "bytes")
    return dict(head=[l for l in st[:b0] if not l.startswith(("animChar", "reloadAnimParam", "mesh:"))],
                bullet=[l for l in st[b0 + 1:r0] if not re.match(r"  (mass|bulletName|caliber):", l)])


if __name__ == "__main__":
    main()
