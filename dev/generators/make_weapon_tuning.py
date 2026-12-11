"""Usage: make_weapon_tuning.py <unpacked gamedata dir> <game version> <out weapon_tuning.json>

Missile and bomb data for the Support Tuning tab's Weapon Tuning (Map Writer data\\weapon_tuning.json):
  "w": {weapon file (gamedata/weapons/..., lower case): {
        "k": "rocket" | "bomb", "g": guidanceType ("" = unguided), "gd": has a guidance block,
        "sk": seeker block name, "s": {lockAngleMax, angleMax, rateMax, rangeMax} of that seeker,
        "cs": the seeker already takes a crosshair lock, "ap": has a guidanceAutopilot, "r": the weapon's own rangeMax (m),
        "aam": air to air (bulletType aam), "cl": cluster bomb,
        "m": {force, timeFire, machMax, finsLatAccel, wingAreaMult, maxDistance, rangeMax, timeLife, mass, massEnd,
              explosiveMass, prox (proximity fuse radius)} - the ones it has, "wk": guidance workTime,
        "p": (ground launchers only) the block paths to each of its rocket{} blocks, e.g. [["bullet", "rocket"],
              ["127mm_us_tow", "bullet", "rocket"]] - Weapon Tuning overrides every one}}
  "guides": {guidance name: {"pa"/"pg"/"ta"/"tg" (plane / tank launching, at air / ground targets): donor file}}
  "donors": {donor file: {"t": guidanceType, "lines": its guidance{} block, + "sk", "s", "wk", "ap", "cs" as above}}
  + guided weapons: "ag" its autopilot's turn limit (largest reqAccelMax), "agp" [[path in guidance{}, value]] of
    each reqAccelMax (paths with a repeated block name left out: an override can't pick the 2nd), "br" beam rider,
    "act" active radar seeker (a radar seeker without it is semi-active: it needs the target lit by a radar)
8 Dec 2026: ground launchers and the Guidance option (Weapon Tuning on the vehicle Weapons page + Support Tuning).
"""
import json, os, re, sys

SEEK = ("lockAngleMax", "angleMax", "rateMax", "rangeMax") + tuple("rangeBand%d" % i for i in range(10))
MAIN = ("force", "timeFire", "machMax", "finsLatAccel", "wingAreaMult", "maxDistance", "rangeMax", "timeLife", "mass",
        "massEnd", "explosiveMass")


def block(text, name, indent):
    """The lines inside the first 'name{' at this indent (without the braces), or None."""
    m = re.search(r"(?m)^%s%s\{\n" % (" " * indent, name), text)
    if not m:
        return None
    out = []
    for line in text[m.end():].split("\n"):
        if line == " " * indent + "}":
            return out
        out.append(line[indent:])
    return out


# Guidance swaps (8 Dec, Dani: "turn a Kh-59M IR guided, or SACLOS, or wire guided like a TOW"): the game keeps a
# missile's guidance in one guidance{} block (seeker + autopilot) plus guidanceType, so a swap borrows both from a real
# missile of that kind. Donor per launcher (p plane / t tank) and target (a air / g ground); a missing pair falls back.
GUIDES = [
    ("TV (camera lock)", {"pg": "rocketguns/us_agm_65a.blk"}),
    ("IR (heat seeking)", {"pa": "rocketguns/us_aim9m_sidewinder.blk", "pg": "rocketguns/us_agm_65d.blk",
                           "ta": "groundmodels_weapons/127mm_aim_9x_user_cannon.blk",
                           "tg": "groundmodels_weapons/110mm_mells_rocket_launchr_user_cannon.blk"}),
    ("Laser homing", {"pg": "rocketguns/us_hellfire_agm_114_k.blk"}),
    ("Laser beam riding", {"pg": "rocketguns/su_9m120m_laser_guided.blk", "tg": "rocketguns/su_9m133_kornet.blk"}),
    ("SACLOS radio command", {"pg": "rocketguns/su_9m114.blk"}),
    ("SACLOS wire (TOW)", {"pg": "rocketguns/us_127mm_tow2.blk"}),
    ("Radar, active", {"pa": "rocketguns/us_aim_120c_5.blk", "pg": "rocketguns/us_agm_84d.blk",
                       "ta": "groundmodels_weapons/178mm_sl_amraam_user_cannon.blk"}),
    ("Radar, semi-active", {"pa": "rocketguns/us_aim7m_sparrow.blk"}),
    ("GPS / INS", {"pg": "rocketguns/su_grom_1.blk"}),
]


def rocket_blocks(text):
    """[(path, body)] of every rocket{} block: body in the same layout as block(t, "rocket", 0) gives."""
    out, stack = [], []
    lines = text.split("\n")
    for i, l in enumerate(lines):
        m = re.match(r"^( *)([\w.\-]+)\{\s*$", l)
        if m:
            stack.append((m.group(2), len(m.group(1)), i))
            if m.group(2) == "rocket":
                ind, body = len(m.group(1)), []
                for x in lines[i + 1:]:
                    if x == " " * ind + "}":
                        break
                    body.append(x[ind:])
                out.append(([n for n, _, _ in stack], "\n".join(body)))
        elif l.strip() == "}" and stack:
            stack.pop()
    return out


def entry(kind, body):
    gt = re.search(r'(?m)^  guidanceType:t="(\w*)"', body)
    gd = block(body, "guidance", 2)
    e = dict(k=kind, g=gt.group(1) if gt else "", gd=gd is not None,
             aam=bool(re.search(r'(?m)^  bulletType:t="aam"', body)),
             cl=bool(re.search(r'bulletType:t="[^"]*cluster|clusterMunition\{', body)))
    r = re.search(r"(?m)^  rangeMax:r=([\d.]+)", body)
    if r:
        e["r"] = float(r.group(1))
    # Ask3lad's Motor / Flight / Warhead tabs (his R-73 copy, 22 Nov): force, timeFire, machMax; finsLatAccel,
    # wingAreaMult, maxDistance (+ rangeMax), timeLife (+ guidance workTime); mass (+ massEnd), explosiveMass,
    # proximityFuse radius
    e["m"] = {k: float(m.group(1)) for k in MAIN for m in [re.search(r"(?m)^  %s:r=([-\d.]+)$" % k, body)] if m}
    px = block(body, "proximityFuse", 2)
    m = re.search(r"(?m)^  radius:r=([\d.]+)$", "\n".join(px or []))
    if m:
        e["m"]["prox"] = float(m.group(1))
    if gd:
        gtext = "\n".join(gd)
        e["ap"] = bool(re.search(r"(?m)^  guidanceAutopilot\{", gtext))
        m = re.search(r"(?m)^  workTime:r=([\d.]+)$", gtext)
        if m:
            e["wk"] = float(m.group(1))
        agp, stack = [], []
        for l in gd:
            st_ = l.strip()
            if st_.endswith("{"):
                stack.append(st_[:-1])
            elif st_ == "}":
                stack = stack[:-1]
            else:
                m = re.match(r"reqAccelMax:r=([\d.]+)$", st_)
                if m:
                    agp.append(["/".join(stack), float(m.group(1))])
        if agp:
            e["ag"] = max(x for _, x in agp)
            e["agp"] = [a for a in agp if len(set(a[0].split("/"))) == len(a[0].split("/")) and
                        sum(1 for b in agp if b[0] == a[0]) == 1]
        if re.search(r"(?m)^\s*beamRider:b=yes", gtext):
            e["br"] = True
        if re.search(r"(?m)^\s*active:b=yes", "\n".join(block(gtext, "radarSeeker", 2) or [])):
            e["act"] = True
        sk = re.search(r"(?m)^  (\w+Seeker)\{", gtext)
        if sk:
            s = block(gtext, sk.group(1), 2) or []
            e["sk"] = sk.group(1)
            e["s"] = {k: float(m.group(1)) for k in SEEK for m in [re.search(r"^  %s:r=([-\d.]+)$" % k, "\n".join(s), re.M)] if m}
            e["cs"] = any('designationSourceType:t="crosshair"' in l for l in s)
    return e, gd


def main():
    g, version, dst = sys.argv[1:4]
    wd = os.path.join(g, "weapons")
    w = {}
    for sub in ("rocketguns", "bombguns"):
        for fn in sorted(os.listdir(os.path.join(wd, sub))):
            if not fn.endswith(".blk"):
                continue
            t = open(os.path.join(wd, sub, fn), encoding="utf-8", errors="replace").read()
            kind = "rocket" if re.search(r"(?m)^rocket\{", t) else "bomb" if re.search(r"(?m)^bomb\{", t) else None
            if not kind:
                continue
            w["gamedata/weapons/%s/%s" % (sub, fn.lower())] = entry(kind, "\n".join(block(t, kind, 0) or []))[0]
    sub = "groundmodels_weapons"  # 8 Dec: ground launchers, for Weapon Tuning on the vehicle Weapons page
    for fn in sorted(os.listdir(os.path.join(wd, sub))):
        if not fn.endswith(".blk"):
            continue
        rb = rocket_blocks(open(os.path.join(wd, sub, fn), encoding="utf-8", errors="replace").read())
        if rb:
            e = entry("rocket", rb[0][1])[0]
            e["p"] = [p for p, _ in rb]
            e["aam"] = e["aam"] or bool(re.search(r"(?m)^ *isAam:b=yes", rb[0][1]))  # ground SAMs say it this way
            w["gamedata/weapons/%s/%s" % (sub, fn.lower())] = e
    guides, donors = {}, {}
    for name, d in GUIDES:
        guides[name] = d
        for src in d.values():
            rb = rocket_blocks(open(os.path.join(wd, *src.split("/")), encoding="utf-8").read())
            e, gd = entry("rocket", rb[0][1])
            assert e["g"] and gd, src
            donors[src] = dict({k: e[k] for k in ("sk", "s", "wk", "ap", "cs") if k in e}, t=e["g"],
                               lines=["guidance{"] + gd + ["}"])
    json.dump(dict(game_version=version, w=w, guides=guides, donors=donors), open(dst, "w", encoding="utf-8"),
              separators=(",", ":"))
    print(len(w), "weapons,", len(donors), "donors,", os.path.getsize(dst), "bytes")


if __name__ == "__main__":
    main()
