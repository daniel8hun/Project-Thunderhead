"""Usage: make_sensor_tuning.py <unpacked gamedata dir> <game version> <out sensor_tuning.json>

Radar data for the Support Tuning tab (Map Writer data\\sensor_tuning.json):
  "radars": {radar file (gamedata/sensors/x.blk, lower case): {"name", "t": [[block path, key, type, value]]}}
     - the values Radar Tuning scales: ranges, scan limits, scan widths and times, targets. The tab writes a small
       radar file that includes the game's one and overrides these (block names repeated in a block are left out:
       an override can't pick the 2nd one).
  "planes": {aircraft (flight model file name): its radar file} - the radars Radar Override offers.
Learned from Ask3lad's radar tuning copy (21 Nov, Captor-E): ranges x range, az/el limits x look (180/90 at most),
scan widths x width, scan times x width / speed, weaponTargetsMax = targets.
8 Dec 2026 (Customization > Radar for ground vehicles): each radar's "f" = the HUD flags it already has (FLAGS), so the
tab overrides them or adds them; "extras" = {group: [[sensor file, name]]} - sensors you can add to a tank or the support
aircraft (warning receivers, optical trackers, IRSTs).
11 Dec 2026 (Dani: some were mislabelled, organise the list, only offer usable ones): "extras" is now
{group: [[sensor file, label, {"air": [vehicles], "tank": [vehicles]}]]}. Groups come from the file's own type and, for
type "radar", from what its transceivers see: optical / IR only (band -1 or none) = tracker, IR band 1 only = IRST.
A radar file that also has a radar band (e.g. N010 + OLS-UE, MG-10) is a whole radar, not an extra sensor - those
stay with Radar Override. VERIFIED = the file parses (balanced braces, no include) and at least one vehicle in the
game carries it; files nobody uses (leftovers) are left out. The vehicle lists say which kind (aircraft / tank) is
proven: the tabs show the matching ones as verified and the others as a test.
11 Dec, later (Dani: "something might be unused, but it doesn't mean it's broken"): the check is now whether the game
can use the file, not whether a vehicle uses it - balanced braces, no include, a type, and every key that ALL carried
sensors of that type have (their common core: receivers / bands / ranges, or a radar's fsms + transivers + scan
patterns). Files that pass but no vehicle carries are listed too; the tabs mark them."""
import json, os, re, sys

SCAN = {"azimuthLimits", "elevationLimits", "width", "period"}
FLAGS = ("showMissileLaunchZone", "showMissileDgftLaunchZone", "showMissileAimLead", "launchedMissilesPredictedPositionsMax",
         "canMoveCamera")
GROUPS = ("Radar warning (RWR)", "Missile approach warning (MAWS)", "Laser warning (LWS)", "IRST (infrared search)",
          "Optical / IR tracker", "Laser designator", "Laser beam-riding guidance")


def extra_group(fn, t):
    """The Extra Sensors group of a sensor file, or None (a radar, a missile seeker, something unknown)."""
    kind = re.search(r'^type:t\s*=\s*"(\w+)"', t, re.M)
    kind = kind.group(1) if kind else ""
    if kind in ("rwr", "mlws", "lws"):
        return GROUPS[("rwr", "mlws", "lws").index(kind)]
    if kind == "lds":
        return GROUPS[5] if "designator" in fn else GROUPS[6] if "beamriding" in fn else None
    if kind != "radar":
        return None
    vis = set(re.findall(r'visibilityType:t\s*=\s*"(\w+)"', t))
    bands = set(re.findall(r"band:i\s*=\s*(-?\d+)", t))
    if not vis or not vis <= {"infraRed", "optic"}:
        return None  # a radar, or an anti-radiation seeker (radarIntercept)
    if bands <= {"-1"}:
        return GROUPS[4]
    if bands == {"1"}:
        return GROUPS[3]
    return None  # radar + IRST / radar + optical combos: a whole radar


def keys(t):
    """The block / key paths of a blk file (numbered names like range1 count as one), for the structure check."""
    st, out = [], set()
    for line in t.splitlines():
        s = line.split("//")[0].strip()
        if not s:
            continue
        if s.endswith("{"):
            st.append(re.sub(r"\d+$", "#", s[:-1].strip().strip('"')))
            out.add("/".join(st) + "{")
        elif s == "}":
            if st:
                st.pop()
        else:
            m = re.match(r'"?(\w+?)\d*"?\s*:\s*\w+', s)
            if m:
                out.add("/".join(st) + "/" + m.group(1))
    return out


def users(g, names):
    """{sensor file (lower case): {"air": [...], "tank": [...]}} - who carries it, by display name where there is one."""
    out = {}
    for sub, kind in (("flightmodels", "air"), ("units/tankmodels", "tank")):
        d = os.path.join(g, *sub.split("/"))
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".blk"):
                continue
            t = open(os.path.join(d, fn), encoding="utf-8", errors="replace").read()
            for b in set(re.findall(r'blk:t\s*=\s*"([^"]+)"', t)):
                key = b.lower().replace("\\", "/").rsplit("/", 1)[-1]
                u = out.setdefault(key, {"air": [], "tank": []})[kind]
                n = names.get(fn[:-4].lower())
                if n and n not in u:  # test / event / AI-only copies have no display name: not counted as names
                    u.append(n)
                elif not n and "#" not in u:
                    u.append("#")  # carried, but only by vehicles without a display name
    return out


def values(text):
    st, seen, out = [], [{}], []
    for line in text.splitlines():
        s = line.split("//")[0].strip()
        if not s:
            continue
        if s.endswith("{"):
            n = s[:-1].strip().strip('"')
            c = seen[-1].get(n, 0)
            seen[-1][n] = c + 1
            st.append(n if c == 0 else n + "[%d]" % c)
            seen.append({})
            continue
        if s == "}":
            if st:
                st.pop()
                seen.pop()
            continue
        m = re.match(r'"?(\w+)"?\s*:\s*(\w+)\s*=\s*(.*)$', s)
        if not m:
            continue
        k, t, v = m.group(1), m.group(2), m.group(3).strip()
        path = "/".join(st)
        if "[" in path:
            continue
        top = st[0] if st else ""
        if (not st and k == "weaponTargetsMax") or \
                (top == "transivers" and len(st) == 2 and k in ("range", "rangeMax")) or \
                (top == "signals" and st[-1] == "distance" and k == "maxValue") or \
                (top.startswith("scopeRange") and re.fullmatch(r"range\d+", k)) or \
                (top == "scanPatterns" and len(st) == 2 and k in SCAN):
            out.append([path, k, t, v])
    return out


def main():
    g, version, dst = sys.argv[1:4]
    battle = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(dst), "battle.json")
    b = json.load(open(battle, encoding="utf-8"))
    names = {k.lower(): v["name"] for part in ("aircraft", "tanks") for k, v in b.get(part, {}).items() if v.get("name")}
    radars = {}
    sd = os.path.join(g, "sensors")
    for fn in sorted(os.path.relpath(os.path.join(d, f), sd).replace("\\", "/") for d, _, fs in os.walk(sd)
                     for f in fs if f.endswith(".blk")):
        t = open(os.path.join(sd, fn), encoding="utf-8", errors="replace").read()
        if not re.search(r'^type:t\s*=\s*"radar"', t, re.M):
            continue
        name = re.search(r'^name:t\s*=\s*"([^"]*)"', t, re.M)
        radars["gamedata/sensors/" + fn.lower()] = dict(name=name.group(1) if name else fn.rsplit("/", 1)[-1][:-4], t=values(t))
        f = {k: m.group(1) for k in FLAGS for m in [re.search(r"^%s:\w+\s*=\s*(\S+)" % k, t, re.M)] if m}
        if f:
            radars["gamedata/sensors/" + fn.lower()]["f"] = f
        # 8 Dec: can it light up a target for semi-active missiles / does it have a track-while-scan mode
        if re.search(r"^illuminationTransmitter\s*\{", t, re.M):
            radars["gamedata/sensors/" + fn.lower()]["il"] = True
        if re.search(r"^\s+tws\w*\s*\{", t, re.M | re.I):
            radars["gamedata/sensors/" + fn.lower()]["tws"] = True
    extras, used, dropped, cand = {grp: [] for grp in GROUPS}, users(g, names), [], []
    for fn in sorted(f for f in os.listdir(sd) if f.endswith(".blk") and os.path.isfile(os.path.join(sd, f))):
        t = open(os.path.join(sd, fn), encoding="utf-8", errors="replace").read()
        grp = extra_group(fn.lower(), t)
        if grp:
            u = used.get(fn.lower(), {"air": [], "tank": []})
            cand.append((fn, t, grp, u, re.search(r'^type:t\s*=\s*"(\w+)"', t, re.M).group(1)))
    core = {}  # type -> the keys every CARRIED sensor of that type has
    for fn, t, grp, u, kind in cand:
        if u["air"] or u["tank"]:
            core[kind] = keys(t) if kind not in core else core[kind] & keys(t)
    for fn, t, grp, u, kind in cand:
        ok = t.count("{") == t.count("}") and not re.search(r"^include\s", t, re.M) and kind in core \
            and not core[kind] - keys(t)
        if not ok:
            dropped.append(fn)
            continue
        name = re.search(r'^name:t\s*=\s*"([^"]*)"', t, re.M)
        extras[grp].append(["gameData/sensors/" + fn, name.group(1) if name else "", u])
    print("extra sensors:", {k: len(v) for k, v in extras.items()}, "| not carried by any vehicle:",
          [f for items in extras.values() for f, _, u in items if not (u["air"] or u["tank"])].__len__(),
          "| left out (incomplete / broken):", dropped)
    planes = {}
    fmd = os.path.join(g, "flightmodels")
    for fn in sorted(os.listdir(fmd)):
        if not fn.endswith(".blk"):
            continue
        t = open(os.path.join(fmd, fn), encoding="utf-8", errors="replace").read()
        m = re.search(r"^sensors\s*\{\n(.*?)^\}", t, re.M | re.S)
        if not m:
            continue
        found = []
        for body in re.findall(r"sensor\s*\{([^{}]*)\}", m.group(1)):
            b = re.search(r'blk:t\s*=\s*"([^"]+)"', body)
            if b and b.group(1).lower() in radars:
                found.append((0 if "radar_dm" in body else 1, b.group(1).lower()))
        if found:
            planes[fn[:-4]] = min(found)[1]
    json.dump(dict(game_version=version, radars=radars, planes=planes, extras=extras), open(dst, "w", encoding="utf-8"),
              separators=(",", ":"))
    print(len(radars), "radars,", len(planes), "planes with a radar,", os.path.getsize(dst), "bytes")


if __name__ == "__main__":
    main()
