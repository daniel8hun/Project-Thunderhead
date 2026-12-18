"""Support Tuning tab: Ask3lad's air test drive options for the aircraft you call in as ground support.

Done like his app does it, learned from what it writes (21 Nov, every option on for the Su-34): a small flight
model of our own that includes the game's one and overrides a few values ("@override:", as his weapon files do),
and the support aircraft file pointed at it. Our lines end with TUNE; the original fmFile line is kept behind WAS,
so it all comes out cleanly. Written after the loadout editor; an Apply in his app resets it (skins.check_reset).

Phase 1 (21 Nov): Thrust Multiplier (jets), Indestructible Airframe. Owner's scope: Flight without Moon Gravity and
Drag Tuning (not for combat); Weapons, Sensors, Crew and Modules stay to do. The original values come from
data\\fm_tuning.json (dev pack: make_fm_tuning.py).

5 Dec, from Ask3lad's alpha.25 air options (his F-15EX file vs the game's): AoA Unlock (autopilot pitch AoA limits
-90..90, no AoA/G limiter), Thrust Vectoring (his nozzle values, jets whose every engine has a nozzle) and No Bomb Speed
Limit (every machLimit of the aircraft file = 5, the old line kept behind WAS)."""
import json, os, re
import tkinter as tk
from tkinter import ttk
import support_loadout as sl

TUNE = "// NDX-tuning"
WAS = "//NDX-tuning-was "
FM_REF = "fm/ndx_ground_support.blk"
FM_REL = os.path.join("content", "pkg_local", "gameData", "flightModels", "fm", "ndx_ground_support.blk")
DEFAULT = dict(thrust_on=False, thrust=2.0, tough=False, light=False, cannon_on=False, cannon="", cannon_name="",
               radar_on=False, radar_from="", radar_name="", rtune=False, r_range=2.0, r_look=1.0, r_width=1.0,
               r_speed=1.0, r_targets=0, r_km=0, r_angle=0, r_wdeg=0, r_time=0, maws=False, hmd=False, wtune_on=False, wtune={}, gpod_on=False,
               gtune={}, aoa=False, tvc=False, nolimit=False, launch_on=False, launch=700, count_on=False,
               count=99, extras_on=False, extras=[], ammo_on=False, gun_ammo=0, cm_count=0, fuel_on=False, fuel=1.0)
TANK_REL = os.path.join("content", "pkg_local", "gameData", "units", "tankModels", "ask3lad_ground_player.blk")
LAUNCH = re.compile(r"^(\s*)planeStartSpeed:r\s*=\s*([\d.]+)")
COUNT = re.compile(r"^(\s*)count:i\s*=\s*(\d+)")  # (inside supportPlane{} - the tank file has no other count)
# Thrust Vectoring per nozzle (Ask3lad's values): set these, delete the old single-value keys, add the two angle blocks
TVC_SET = (("HasThrustVecMainControlsMode", "b", "yes"), ("AileronsToThrust", "p3", "-0.02, 0, -0.02"),
           ("ElevatorToThrust", "p3", "-0.03, 0, -0.03"), ("ReverseToThrust", "p2", "0, -2"),
           ("AileronsToThrustDeflection0", "p4", "550, -10, 0, 10"), ("AileronsToThrustDeflection1", "p4", "950, -1, 0, 1"),
           ("ElevatorToThrustDeflection0", "p4", "550, 15, 0, -15"), ("ElevatorToThrustDeflection1", "p4", "950, 1, 0, -1"),
           ("RudderToThrustDeflection0", "p4", "550, -10, 0, 10"), ("RudderToThrustDeflection1", "p4", "900, 0, 0, 0"),
           ("RudderToThrust0", "p4", "600, -0.06, 0, 0"), ("RudderToThrust1", "p4", "900, 0, 0, 0"))
# (the 0/1 tables of ReverseToThrust / ElevatorToThrust that a few jets have would fight the single values set here)
TVC_DEL = ("AileronsToThrustDeflection", "ElevatorToThrustDeflection", "RudderToThrustDeflection", "RudderToThrust",
           "ReverseToThrust0", "ReverseToThrust1", "ElevatorToThrust0", "ElevatorToThrust1")
TVC_BLOCKS = (("NozzleAnglesRanges", (("Horizontal", "p2", "-15, 15"), ("Vertical", "p2", "-15, 15"))),
              ("NozzleAnglesAxesWeights", tuple((ax, None, tuple((k, "r", w) for k in ("Ailerons", "Elevator", "Rudder",
                                                 "Vtol", "Reverse"))) for ax, w in (("Horizontal", "0"), ("Vertical", "1")))))
MACH = re.compile(r"^(\s*)machLimit:r\s*=")
# Weightless Loadout: like Ask3lad's ask3lad_light_N.blk - a small file per weapon that includes the game's one with no
# drag (his bombs are also 1 kg: they flew wild and the CCIP was off, so ours keep their mass and the plane's empty
# mass goes down by the loadout's weight instead - 22 Nov); a rocket pod points at the light copy of its rocket. Our file keeps the weapon's own file
# name - the game shows it as the weapon's name in the cockpit (a made-up name showed as "weapons/gameData+Weapons+
# ..." on 21 Nov). The original line stays behind WAS (as the flight model line does), ours ends with TUNE.
LIGHT_DIR = "gameData/Weapons/ndx_tuning/"
BLK = re.compile(r'^(\s*blk:t\s*=\s*)"([^"]+)"(.*)$')
_table, _weapons = {}, {}


def table():
    """{flight model ref (fm/x.blk, lower case): its values} from fm_tuning.json."""
    if not _table:
        here = os.path.dirname(os.path.abspath(__file__))
        for d in (here, os.path.join(here, "data")):
            try:
                with open(os.path.join(d, "fm_tuning.json"), encoding="utf-8") as f:
                    j = json.load(f)
                _table.update(j.get("fm", {}))
                _weapons.update(j.get("weapons", {}))
                break
            except (OSError, ValueError):
                pass
    return _table


def strip(text):
    """The support aircraft file without our lines."""
    out = []
    for line in text.split("\n"):
        if line.rstrip().endswith(TUNE):
            continue
        m = BLK.match(line)
        if m and m.group(2).startswith(LIGHT_DIR):
            # (~ was the separator first: it's the game's escape character in a string - ~n = new line - so the
            # file name came out mangled and the game crashed on the support plane, 21 Nov. Still read back here.)
            line = '%s"%s"%s' % (m.group(1), m.group(2)[len(LIGHT_DIR):].replace("+", "/").replace("~", "/"), m.group(3))
        out.append(line[len(WAS):] if line.startswith(WAS) else line)
    return "\n".join(out)


def light_ref(game):
    return LIGHT_DIR + game.replace("\\", "/").rsplit("/", 1)[-1]


def game_weapon(wt, path):
    """The game's weapon file behind a line's path (the loadout editor's own small files just include one)."""
    if path.startswith(sl.WRAP_DIR + "/"):
        try:
            with open(os.path.join(wt, "content", "pkg_local", *path.split("/")), encoding="utf-8") as f:
                m = re.search(r'include\s+"#/develop/gameBase/([^"]+)"', f.read())
            return m.group(1) if m else None
        except OSError:
            return None
    return path


# ---- Weapons (22 Nov): Weightless, Weapon Tuning and Gun Pod Tuning all go into one small file per
# weapon (gameData/Weapons/ndx_tuning/<the game's file name>), which includes the game's weapon and overrides it.
# Ask3lad's: Gun Pod Tuning = include + shotFreq/reloadTime/bEnablePause, and speed/explosiveMass on the first shell and
# the shell of each belt, ammo = the pod's bullets count in the aircraft file (copied as is); Weapon Tuning = the seeker's
# lockAngleMax/angleMax/rateMax/rangeMax (his is a full copy). Fire and Forget was cut (23 Nov, Dani): adding only the
# AGM-65B/GBU-8 seeker gave dumb bombs no TV view and made rockets wobble; not worth his full flight swap.
_wt = {}


def wtable():
    """{"w": {weapon file: data}} from weapon_tuning.json; "belts" from belts.json."""
    if not _wt:
        here = os.path.dirname(os.path.abspath(__file__))
        for name, key in (("weapon_tuning.json", None), ("belts.json", "guns")):
            for d in (here, os.path.join(here, "data")):
                try:
                    with open(os.path.join(d, name), encoding="utf-8") as f:
                        j = json.load(f)
                    _wt.update(j if key is None else {"belts": j.get(key, {})})
                    break
                except (OSError, ValueError):
                    pass
        for k in ("w", "belts"):
            _wt.setdefault(k, {})
    return _wt


def sub_block(lines, name):
    """The 'name{' ... '}' lines (top level) of a donor's guidance."""
    out, d = [], 0
    for l in lines:
        if not d and l.strip() == name + "{":
            d = 1
            out.append(l)
            continue
        if d:
            out.append(l)
            d += l.endswith("{") - (l.strip() == "}")
            if not d:
                break
    return out


# Weapon Tuning, as Ask3lad's (his R-73 with every tab changed, 22 Nov) - our keys are his: Seeker lock / track / rate /
# lrange (seeker rangeMax, its rangeBands scaled along); Motor thrust (force, kN) / burn (timeFire) / mach (machMax);
# Flight fins (finsLatAccel, added if missing) / wing (wingAreaMult) / range (maxDistance km, rangeMax scaled along) /
# life (timeLife, + guidance workTime when it was the same); Warhead wt (mass, massEnd scaled along) / hx
# (explosiveMass) / prox (proximityFuse radius). His Max G and Fin Angle are greyed out there, so not here either.
# (22 Nov) Infinite Ammo as huge round counts in the aircraft file was a dead end: the game counts every round's
# weight (999 bombs a pylon - the plane couldn't fly). It needs a refill timer in the mission instead.

WT_GROUPS = (
    # 8 Dec: the autopilot's turn limit (its reqAccelMax) is what steers a guided missile, not only the fins - a TOW
    # autopilot on an AIM-120D asked for 10 g of its 35. Greyed out for unguided weapons.
    ("Steering", (("apg", "Autopilot max g", 1, 100, 1),)),
    ("Seeker", (("lock", "Lock angle", 1, 180, 1), ("track", "Track angle", 1, 180, 1), ("rate", "Track rate", 1, 300, 1),
                ("lrange", "Lock range km", 0.5, 500, 0.5))),
    ("Motor", (("thrust", "Thrust kN", 0.1, 1000, 0.1), ("burn", "Burn time s", 0.1, 300, 0.1),
               ("mach", "Top speed Mach", 0.1, 10, 0.1))),
    ("Flight", (("fins", "Fin authority g", 0.5, 100, 0.5), ("wing", "Wing area x", 0.1, 20, 0.1),
                ("range", "Max range km", 0.1, 1000, 0.5), ("life", "Fly time s", 1, 3600, 1))),
    ("Warhead", (("wt", "Weight kg", 0.1, 20000, 1), ("hx", "Explosive kg", 0, 10000, 0.1),
                 ("prox", "Proximity m", 0.5, 100, 0.5))))


def wt_defaults(e):
    """{our key: the weapon's own value} for the values it has (fins None = it has none, can be added to rockets)."""
    s, m, d = e.get("s", {}), e.get("m", {}), {}
    for key, name, mult in (("lock", "lockAngleMax", 1), ("track", "angleMax", 1), ("rate", "rateMax", 1),
                            ("lrange", "rangeMax", 1000)):
        if name in s:
            d[key] = round(s[name] / mult, 2)
    for key, name, mult in (("thrust", "force", 1000), ("burn", "timeFire", 1), ("mach", "machMax", 1),
                            ("fins", "finsLatAccel", 1), ("wing", "wingAreaMult", 1), ("range", "maxDistance", 1000),
                            ("life", "timeLife", 1), ("wt", "mass", 1), ("hx", "explosiveMass", 1), ("prox", "prox", 1)):
        if name in m:
            d[key] = round(m[name] / mult, 3)
    if e["k"] == "rocket" and "force" in m and "fins" not in d:
        d["fins"] = None
    if e.get("ag"):
        d["apg"] = e["ag"]
    return d


# Guidance (8 Dec, Dani: "turn a Kh-59M IR guided, or SACLOS, or wire guided like a TOW"): guidanceType and the
# whole guidance{} block (seeker + autopilot) come from a real missile of that kind (weapon_tuning.json "guides" /
# "donors", make_weapon_tuning.py), the old block taken out with "@delete:guidance" {} - the game's own merge files
# do it this way (config/settings.ps5.patch). Only for weapons that are guided already: adding a seeker to dumb bombs
# and rockets was cut on 23 Nov (no TV view, wobbling rockets).
def guide_names():
    return list(wtable().get("guides", {}))


def donor_of(e, v, plane=True):
    """(donor file, donor data) for v["guide"] (v["donor"] = a donor picked by hand), or (None, None)."""
    t = wtable()
    d = t.get("guides", {}).get(v.get("guide") or "")
    if not d or not e.get("gd"):
        return None, None
    src = v.get("donor") if v.get("donor") in d.values() else None
    if not src:
        p, a = ("p", "t") if plane else ("t", "p"), "a" if e.get("aam") else "g"
        src = next((d[k] for k in (p[0] + a, p[1] + a, p[0] + "ag"[a == "a"], p[1] + "ag"[a == "a"]) if k in d), None)
    return (src, t["donors"][src]) if src in t.get("donors", {}) else (None, None)


def donor_name(mw, src):
    """A donor's name: Ask3lad's catalogue for aircraft weapons, the Weapons page's for ground launchers."""
    if src.startswith("groundmodels_weapons/"):
        try:
            import tank_weapons
            return tank_weapons.nice(src.split("/")[-1])
        except Exception:
            pass
    return weapon_name(mw, "gamedata/weapons/" + src)


def guided_entry(e, v, plane=True):
    """The weapon's data as it is after the guidance swap (its seeker values are the donor's)."""
    src, dn = donor_of(e, v, plane)
    if not dn:
        return e
    dw = wtable()["w"].get("gamedata/weapons/" + src, {})  # the donor's own data: beam rider / active seeker
    e = dict(e, g=dn["t"], ag=autopilot_g(dn), br=dw.get("br"), act=dw.get("act"))
    e.pop("agp", None)  # its autopilot is the donor's now (donor_lines sets it)
    for k in ("sk", "s", "wk", "ap", "cs"):
        e.pop(k, None)
        if k in dn and k != "wk":  # its workTime is set by donor_lines
            e[k] = dn[k]
    return e


def autopilot_g(dn):
    """The borrowed autopilot's turn limit (the largest reqAccelMax in its guidance), or None."""
    g = [float(x) for x in re.findall(r"reqAccelMax:r=([\d.]+)", "\n".join(dn["lines"]))]
    return max(g) if g else None


def donor_lines(e, v, dn):
    """The borrowed guidance{} block, made to fit: guided for the missile's whole flight (an AIM-9M guidance stops
    after 20 s - on a Kh-59M that flies 600 s it went dumb half way), and your Autopilot max g (every reqAccelMax
    scaled along)."""
    life = float(v.get("life") or e.get("m", {}).get("timeLife") or 0)
    ag, apg = autopilot_g(dn), v.get("apg")
    out = []
    for l in dn["lines"]:
        m = re.match(r"^(  workTime:r=)([\d.]+)$", l)
        if m and life > float(m.group(2)):
            l = m.group(1) + num(life)
        m = re.match(r"^(\s*reqAccelMax:r=)([\d.]+)$", l)
        if m and ag and apg:
            l = m.group(1) + num(float(m.group(2)) * float(apg) / ag)
        out.append(l)
    return out


def recommend(e, v, plane=True):
    """Short tips for a guidance swap (shown in yellow above the boxes): the values that limit how well it hits."""
    src, dn = donor_of(e, v, plane)
    if not dn:
        return []
    d = wt_defaults(guided_entry(e, v, plane))
    cur = lambda k: float(v[k]) if v.get(k) not in (None, "") else d.get(k)
    ag, fins, mach, air = cur("apg"), cur("fins"), cur("mach"), e.get("aam")
    out = []
    want = max(fins or 0, 30 if air else 0)
    if ag and want and ag < want * 0.8:
        out.append("Autopilot max g \u2192 %d: the borrowed guidance only steers %g g, %s" % (
            want, ag, "this missile's fins can do %g g" % fins if fins and fins >= want else "too little to turn with aircraft"))
    if fins is not None and fins < 20 and air:
        out.append("Fin authority g \u2192 30+: its fins turn %g g, too little for aircraft" % fins)
    lr, rng = cur("lrange"), cur("range")
    if lr and rng and lr < rng * 0.5:
        out.append("Lock range km \u2192 up to %g: the borrowed seeker sees %g km, the missile flies %g km" % (rng, lr, rng))
    if dn["t"] == "saclos" and mach and mach >= 2:
        out.append("Top speed Mach \u2192 about 1.5 if it overshoots your aim: command guidance was made for slow missiles")
    name = v.get("guide") or ""
    if name.startswith("Laser homing"):
        out.append("It needs the target lit by a laser designator (yours or a friend's)")
    elif name.startswith("Radar, semi") and plane:  # on a vehicle: needs() says it, checked against its radar
        out.append("It needs your radar locked on the target all the way to the hit")
    elif name.startswith("GPS"):
        out.append("It flies to the point locked at launch: best against targets that don't move")
    return out


# 18 Dec (Dani's tests on a T-90M): what a radar-guided missile needs on a TANK besides a radar
AA_TIP = (". On a tank also tick 'Count as an anti-air vehicle' on the Radar tab; the missile fires with the main "
          "gun's key once the radar has the target")


def needs(e, v, radars, others, plane=False):
    """What the launcher must have for this missile's guidance (after a swap): tips naming the fix. radars: the radar
    files the vehicle will have, others: its other sensor files (lower-case names)."""
    if plane or not e:
        return []
    e = guided_entry(e, v, plane)
    st_ = sensor_table()["radars"]
    out = []
    has = lambda word: any(word in x for x in others)
    if e.get("g") == "radar":
        if not radars:
            out.append("Radar-guided: give your vehicle a radar to lock with (Radar tab)" + AA_TIP)
        elif not e.get("act") and not any(st_.get(r, {}).get("il") for r in radars):
            out.append("Semi-active: it homes on a target your radar lights up, and none of the ground radars you can pick "
                       "here has an illuminator - it may not guide (check in game). 'Radar, active' guidance avoids this")
    elif e.get("g") == "laser" and not has("laserdesignator"):
        out.append("Laser homing: it homes on a laser spot - add the Laser designator (Radar tab > Extra sensors; "
                   "tanks such as the Al-Khalid-I carry one) or it has nothing to home on")
    if e.get("br") and not has("laserbeamriding"):
        out.append("Beam riding: add the Beam-riding sensor (Radar tab > Extra sensors) - without it the missile flies blind")
    return out


def wt_lines(e, v, plane=True):
    src, dn = donor_of(e, v, plane)
    pre = ['"@override:guidanceType":t = "%s"' % dn["t"], '"@delete:guidance" {}'] + donor_lines(e, v, dn) if dn else []
    if not dn and v.get("apg") and e.get("ag") and e.get("agp"):  # its own autopilot, every reqAccelMax scaled along
        k = float(v["apg"]) / e["ag"]
        for path, x in e["agp"]:
            inner = ['"@override:reqAccelMax":r = %s' % num(x * k)]
            for name in reversed(["guidance"] + [p for p in path.split("/") if p]):
                inner = ['"@override:%s" {' % name] + ["  " + l for l in inner] + ["}"]
            pre += inner
    return pre + _wt_lines(guided_entry(e, v, plane), v)


def _wt_lines(e, v):
    s, m, d = e.get("s", {}), e.get("m", {}), wt_defaults(e)
    o = lambda name, x: '"@override:%s":r = %s' % (name, num(x))
    top, guid, seek, prox = [], [], [], []

    def new(key):  # the value set for it, or None if it's the weapon's own
        x = v.get(key)
        if x in (None, "") or key not in d:
            return None
        x = float(x)
        return None if d[key] is not None and abs(x - d[key]) < 1e-6 else x
    for key, name in (("lock", "lockAngleMax"), ("track", "angleMax"), ("rate", "rateMax")):
        x = new(key)
        if x is not None:
            seek.append(o(name, x))
    x = new("lrange")
    if x is not None:
        k = x * 1000 / s["rangeMax"]
        seek.append(o("rangeMax", x * 1000))
        seek += [o(b, s[b] * k) for b in sorted(s) if b.startswith("rangeBand") and s[b]]
    for key, name, mult in (("thrust", "force", 1000), ("burn", "timeFire", 1), ("mach", "machMax", 1),
                            ("wing", "wingAreaMult", 1), ("hx", "explosiveMass", 1)):
        x = new(key)
        if x is not None:
            top.append(o(name, x * mult))
    x = new("fins")
    if x is not None:
        top.append(o("finsLatAccel", x) if "finsLatAccel" in m else "finsLatAccel:r = %s" % num(x))
    x = new("range")
    if x is not None:
        top.append(o("maxDistance", x * 1000))
        if "rangeMax" in m:
            top.append(o("rangeMax", m["rangeMax"] * x * 1000 / m["maxDistance"]))
    x = new("life")
    if x is not None:
        top.append(o("timeLife", x))
        if e.get("wk") is not None and abs(e["wk"] - m["timeLife"]) < 1e-6:
            guid.append(o("workTime", x))
    x = new("wt")
    if x is not None:
        top.append(o("mass", x))
        if "massEnd" in m:
            top.append(o("massEnd", m["massEnd"] * x / m["mass"]))
    x = new("prox")
    if x is not None:
        prox.append(o("radius", x))
    out = top
    if guid or seek:
        out += ['"@override:guidance" {'] + ["  " + l for l in guid] + \
            (['  "@override:%s" {' % e["sk"]] + ["    " + l for l in seek] + ["  }"] if seek else []) + ["}"]
    if prox:
        out += ['"@override:proximityFuse" {'] + ["  " + l for l in prox] + ["}"]
    return out


def gun_key(mw, game):
    """The stats key of a pod's gun (some aircraft point at a copy in another folder: then the game's own file)."""
    g = game.lower()
    alt = "gamedata/weapons/" + g.rsplit("/", 1)[-1]
    st = gun_stats(mw)
    return g if g in st else alt if st.get(alt, {}).get("kind") == "gun" else g


def gun_defaults(mw, game):
    """{rate rpm, speed m/s, expl g} of a gun from Ask3lad's stats (its stock shell)."""
    x = gun_stats(mw).get(gun_key(mw, game), {})
    r = (shells(x.get("stock", {})) or [{}])[0]
    return dict(rate=float(x.get("fireRate") or 0), speed=float(r.get("speed") or 0),
                expl=round(float(r.get("explosive", {}).get("kg") or 0) * 1000, 1))


def gpod_lines(mw, game, v):
    d, out, shell = gun_defaults(mw, game), [], []
    rpm = float(v.get("rate") or 0)
    if rpm > 0 and abs(rpm - d["rate"]) >= 0.5:
        out += ["//Fire Rate: %d rounds per minute" % rpm, '"@override:shotFreq":r=%s' % num(round(rpm / 60, 3)),
                "reloadTime:r=%s" % num(round(60 / rpm, 3)), '"@override:reloadTime":r=%s' % num(round(60 / rpm, 3)),
                "bEnablePause:b=no", '"@override:bEnablePause":b=no']
    sp = float(v.get("speed") or 0)
    if sp > 0 and abs(sp - d["speed"]) >= 0.5:
        shell.append('"@override:speed":r=%s' % num(sp))
    ex = v.get("expl")
    if ex is not None and abs(float(ex) - d["expl"]) >= 0.05:
        kg = num(round(float(ex) / 1000, 5))
        shell += ["explosiveMass:r=%s" % kg, '"@override:explosiveMass":r=%s' % kg]
    if shell:
        out.append("//Shells")
        out += ['"@override:bullet" { %s }' % l for l in shell]
        for belt in wtable()["belts"].get(gun_key(mw, game), []):
            out += ['"@override:%s" { "@override:bullet" { %s }}' % (belt, l) for l in shell]
    return out


def weapon_text(game, kind, top, inner):
    return ("// NDX Map Writer: Support Tuning tab - the game's weapon with these changes\n"
            'include "#/develop/gameBase/%s"\n' % game + "".join(l + "\n" for l in top) +
            ('"@override:%s" {\n%s}\n' % (kind, "".join("  " + l + "\n" for l in inner)) if inner else ""))


def pylon_weapons(wt, text):
    """[(line index, game weapon file, its stack)] of the weapons on the aircraft's stations (not its own guns)."""
    lines = text.split("\n")
    st_ = stacks(lines)
    own = set(own_guns(lines, st_))
    out = []
    for i, l in enumerate(lines):
        m = BLK.match(l)
        if m and i not in own and st_[i][:1] == ("WeaponSlots",) and st_[i][-1:] == ("Weapon",) \
                and not l.rstrip().endswith(TUNE):
            game = game_weapon(wt, m.group(2))
            if game:
                out.append((i, game, st_[i]))
    return out, lines, st_


def weapon_pass(wt, mw, text, st):
    """Point the station weapons at our small files for Weightless / Weapon and Gun Pod Tuning."""
    table()
    data = wtable()["w"]
    files = {}

    def wrap(game):  # -> our file for this weapon, or None if nothing changes it
        g = game.lower()
        k = _weapons.get(g)
        ref = light_ref(game)
        if k and k[0] == "container":
            inner = wrap(k[1])
            top = ['"@override:blk":t = "%s"' % inner] if inner else []
            if not top:
                return None
            files[ref] = weapon_text(game, "", top, [])
            return ref
        e = data.get(g)
        kind = e["k"] if e else k[0] if k else None
        top, inner = [], []
        if st.get("light") and k and k[0] in ("rocket", "bomb", "payload"):
            inner.append('"@override:dragCx":r = 0')
        if st.get("wtune_on") and e and g in st.get("wtune", {}):
            inner += wt_lines(e, st["wtune"][g])
        if st.get("gpod_on") and g in st.get("gtune", {}) and gun_stats(mw).get(gun_key(mw, g), {}).get("kind") == "gun":
            top += gpod_lines(mw, game, st["gtune"][g])
        if not top and not inner:
            return None
        files[ref] = weapon_text(game, kind, top, inner)
        return ref
    found, lines, st_ = pylon_weapons(wt, text)
    swap = {}

    def count(i, n):  # the rounds of the weapon on line i: the bullets line of the same Weapon block
        a, s = i, st_[i]
        while a > 0 and st_[a - 1] == s:
            a -= 1
        for j in range(a, len(lines)):
            if st_[j] != s:
                break
            m = re.match(r"^(\s*bullets:i\s*=\s*)(\d+)(.*)$", lines[j])
            if m and int(m.group(2)) != int(n):
                swap[j] = "%s%d%s  %s" % (m.group(1), int(n), m.group(3).rstrip(), TUNE)
    for i, game, s in found:
        ref = wrap(game)
        if ref:
            m = BLK.match(lines[i])
            swap[i] = '%s"%s"%s  %s' % (m.group(1), ref, m.group(3).rstrip(), TUNE)
        g = game.lower()
        ammo = st.get("gtune", {}).get(g, {}).get("ammo") if st.get("gpod_on") else None
        if ammo:
            count(i, ammo)
    for ref, t in files.items():
        p = os.path.join(wt, "content", "pkg_local", *ref.split("/"))
        if not os.path.isfile(p) or open(p, encoding="utf-8").read() != t:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            mw.write_atomic(p, t)
    out = []
    for i, l in enumerate(lines):
        out += [WAS + l, swap[i]] if i in swap else [l]
    return "\n".join(out)


def ammo_blocks(text):
    """9 Dec (Dani): the bullets lines of the aircraft's own guns and of its countermeasure launchers (flares/chaff),
    [(line, stock count)] each, in file order. Gun pods on pylons have their own ammo in Gun Pod Tuning."""
    lines = text.split("\n")
    st_ = stacks(lines)

    def bullets(i):  # the bullets line of the Weapon block that line i is in
        a, s = i, st_[i]
        while a > 0 and st_[a - 1] == s:
            a -= 1
        for j in range(a, len(lines)):
            if st_[j] != s:
                break
            m = re.match(r"^\s*bullets:i\s*=\s*(\d+)", lines[j])
            if m:
                return j, int(m.group(1))
        return None
    guns = [b for b in (bullets(i) for i in own_guns(lines, st_)) if b]
    cms = [b for b in (bullets(i) for i, l in enumerate(lines) if st_[i][-1:] == ("Weapon",) and
                       re.match(r'\s*trigger:t\s*=\s*"countermeasures"', l)) if b]
    return list(dict.fromkeys(guns)), list(dict.fromkeys(cms))


def ammo_pass(text, st):
    """Gun rounds and flares/chaff: the first gun / launcher gets the number set, the others the same share of their
    own stock (the Su-24M has launchers of 12 and of 48: 24 doubles both). Old lines kept behind WAS."""
    guns, cms = ammo_blocks(text)
    swap = {}
    for blocks, want in ((guns, st.get("gun_ammo")), (cms, st.get("cm_count"))):
        if not blocks or not want or not blocks[0][1]:
            continue
        k = int(want) / blocks[0][1]
        for j, n in blocks:
            new = max(1, int(round(n * k)))
            if new != n:
                swap[j] = new
    if not swap:
        return text
    lines, out = text.split("\n"), []
    for i, l in enumerate(lines):
        if i in swap:
            m = re.match(r"^(\s*bullets:i\s*=\s*)(\d+)(.*)$", l)
            out += [WAS + l, "%s%d%s  %s" % (m.group(1), swap[i], m.group(3).split("//")[0].rstrip(), TUNE)]
        else:
            out.append(l)
    return "\n".join(out)


def fm_of(text):
    """(the fmFile line, its flight model ref) of the aircraft file, or (None, None)."""
    m = re.search(r'(?m)^fmFile:t\s*=\s*"([^"]+)".*$', text)
    return (m.group(0), m.group(1)) if m else (None, None)


def thrust_kgf(e):
    """(per engine, all engines) max thrust with afterburner, kgf - as Ask3lad's slider shows it."""
    per = 0.0
    for path, vals in e.get("thrust", {}).items():
        boost = e.get("boost", {}).get(path.rsplit("/", 1)[0], 1.0)
        per = max(per, vals.get("ThrustMax0", 0.0) * boost)
    return per, per * max(1, e.get("engines", 1))


def num(v):
    """A number as the game's files write it (no 1e+06)."""
    return ("%.6f" % v).rstrip("0").rstrip(".")


def nest(path, inner):
    """'@override:' blocks down a block path around inner (lines), one value per line like the game's files."""
    for name in reversed([p for p in path.split("/") if p]):
        inner = ['"@override:%s" {' % name] + ["  " + l for l in inner] + ["}"]
    return "\n".join(inner)


def hidden(e, load):
    """kg of the loadout Weightless takes off the empty mass (a quarter of it stays at least)."""
    em = (e or {}).get("EmptyMass") or 0
    return min(load or 0, em * 0.75)


def flight_model(ref, e, st, load=0):
    """Our flight model text for these settings, or None if nothing is on. load: the loadout's kg (Weightless)."""
    parts, mass = [], []
    if st.get("light") and hidden(e, load):
        mass.append('"@override:EmptyMass":r = %s' % num(e["EmptyMass"] - hidden(e, load)))
    if st.get("thrust_on") and e.get("jet") and e.get("thrust"):
        k = float(st.get("thrust", 1.0))
        for path, vals in e["thrust"].items():
            parts.append(nest(path, ['"@override:%s":r = %s' % (n, num(v * k)) for n, v in sorted(vals.items())]))
    # propellers: not possible for the support plane (22 Nov) - Ask3lad's is a mission trigger (unitSetProperties
    # You plane{thrust_mult}) that can't reach it; ExtThrustBaseMult x6 and the engines' power x6 (Main Power +
    # Compressor PowerN/AtCeilingN) in its flight model both did nothing noticeable on the P-51H (Dani)
    if st.get("tough"):  # Ask3lad's values: 10x the G the wings take, no speed limits, gear and flaps don't break
        for path, s in e.get("strength", {}).items():
            inner = []
            if "CritOverload" in s:
                inner.append('"@override:CritOverload":p2 = %s, %s' % tuple(num(v * 10) for v in s["CritOverload"][:2]))
            if "VNE" in s:
                inner.append('"@override:VNE":r = 5000')
            if "MNE" in s:
                inner.append('"@override:MNE":r = 10')
            if inner:
                parts.append(nest(path, inner))
        if "CockpitOpenedDoorBreakSpeed" in e:
            parts.append('"@override:CockpitOpenedDoorBreakSpeed":r = 5000')
        if "GearDestructionIndSpeed" in e:
            mass.append('"@override:GearDestructionIndSpeed":r = 5000')
        for k in ("FlapsDestructionIndSpeedP0", "FlapsDestructionIndSpeedP1"):
            if k in e:
                mass.append('"@override:%s":p2 = %s, 5000' % (k, num(e[k][0])))
    if st.get("fuel_on") and e.get("fuel"):  # 15 Dec (Dani): fuel amount - every tank's size, scaled
        k = float(st.get("fuel", 1.0))
        mass += ['"@override:%s":r = %s' % (n, num(x * k)) for n, x in sorted(e["fuel"].items())]
        if e.get("tanks"):  # the separate tanks are what the game fills (MaxFuelMass0 alone did nothing, Dani 15 Dec)
            mass += ['"@override:Parts" {'] + ['  "@override:%s":r = %s' % (n, num(x * k))
                                               for n, x in sorted(e["tanks"].items())] + ["}"]
    if mass:
        parts.append(nest("Mass", mass))
    if st.get("aoa"):  # Ask3lad: AoA limits -90..90 and no AoA/G limiter (the autopilot that keeps you in the envelope)
        for path, ks in e.get("aoa", {}).items():
            parts.append(nest(path, (['"@override:AoaLimits":p2 = -90, 90'] if "AoaLimits" in ks else []) +
                              (['"@override:UseAoAGLimits":b = no'] if "UseAoAGLimits" in ks else [])))
    if st.get("tvc") and e.get("tvc"):
        parts.append(nest("AvailableControls", ['"@override:hasThrustVectoringMode":b = yes' if e.get("tvc_mode")
                                                else "hasThrustVectoringMode:b = yes"]))
        for path, has in sorted(e["tvc"].items()):  # a nozzle that vectors already (Su-30SM, F-22...) stays Gaijin's
            if "HasThrustVecMainControlsMode" not in has:
                parts.append(nest(path, tvc_lines(has)))
    if not parts:
        return None
    return ("// NDX Map Writer: support aircraft flight model (Support Tuning tab) - the game's own, with these changes\n"
            'include "#/develop/gameBase/gameData/flightModels/%s"\n%s\n' % (ref, "\n".join(parts)))


def tvc_lines(has):
    """One nozzle's Thrust Vectoring lines; has = the keys and angle blocks it has already (fm_tuning.json)."""
    out = ['"@delete:%s":%s' % (k, "p4 = 0, 0, 0, 0" if k in ("ElevatorToThrust0", "ElevatorToThrust1") else "p3 = 0, 0, 0")
           for k in TVC_DEL if k in has]  # (each with its own type, as the game's files have it)
    for k, t, val in TVC_SET:
        out.append(('"@override:%s":%s = %s' if k in has else '%s:%s = %s') % (k, t, val))

    def block(name, body, over):
        inner = []
        for k, t, val in body:
            inner += block(k, val, over) if t is None else [('"@override:%s":%s = %s' if over else "%s:%s = %s") % (k, t, val)]
        return [('"@override:%s" {' if over else "%s {") % name] + ["  " + l for l in inner] + ["}"]
    for name, body in TVC_BLOCKS:
        out += block(name, body, name in has)
    return out


# ---- Sensors and Cannon Override (22 Nov), as Ask3lad's app writes them (his all-options Su-34, 21 Nov):
# Radar Override = the radar sensor's blk swapped for another aircraft's radar; Radar Tuning = a radar file of ours
# (his is a full copy: ours includes the game's one and overrides the values - data\\sensor_tuning.json); Missile
# Warning = the MiG-35's MLWS sensor + a counterMeasures block with the US CIRCM; Head Mounted Display = his helmet
# lines; Cannon Override = the aircraft's own guns' blk swapped for a tank's or aircraft's gun.
RADAR_DIR = "gameData/sensors/ndx_tuning/"
MLWS = "gameData/sensors/su_mig_35_mlws.blk"
DIRCM = "gameData/counterMeasures/circm_b_kit.blk"  # 27 Nov: us_dircm.blk is gone in 2.61 (the AH-64E uses this)
HMD_TOP = ["hasHelmetDesignator:b = yes", "hasHmdGunControl:b = yes", "hmdJhmcsGen1:b = yes"] + \
    ["helmetDesignatorZone%d:p3 = %d, -35, 65" % (i, a) for i, a in enumerate((-70, -35, 0, 35, 70))]
HMD_COCKPIT = ["hmdScreenBlockRad:r = 0.06", "hmdEnabledByDefault:b = yes"]
# scan patterns that only lock or track: their width stays (Ask3lad widened only the search/TWS ones)
LOCKISH = ("lock", "track", "acm", "cas", "boresight", "vertical", "hmd", "designat")
_sens = {}


def sensor_table():
    """{"radars": {radar file: {name, t}}, "planes": {aircraft: radar file}} from sensor_tuning.json."""
    if not _sens:
        here = os.path.dirname(os.path.abspath(__file__))
        for d in (here, os.path.join(here, "data")):
            try:
                with open(os.path.join(d, "sensor_tuning.json"), encoding="utf-8") as f:
                    _sens.update(json.load(f))
                break
            except (OSError, ValueError):
                pass
        _sens.setdefault("radars", {})
        _sens.setdefault("planes", {})
    return _sens


def stacks(lines):
    """The names of the blocks around each line (a block's own '{' line is outside it, its '}' inside)."""
    st, out = [], []
    for l in lines:
        s = l.split("//")[0].strip()
        out.append(tuple(st))
        if s.endswith("{"):
            st.append(s[:-1].strip().strip('"'))
        elif s == "}" and st:
            st.pop()
    return out


def block_end(lines, i):
    """The index of the '}' closing the block opened on line i."""
    d = 0
    for j in range(i, len(lines)):
        s = lines[j].split("//")[0].strip()
        d += s.endswith("{") - (s == "}")
        if d == 0:
            return j
    return len(lines) - 1


def own_radar(lines, st):
    """The line index of the aircraft's radar sensor blk (the one on radar_dm first), or None."""
    radars, best = sensor_table()["radars"], None
    for i, l in enumerate(lines):
        if st[i] != ("sensors", "sensor"):
            continue
        m = BLK.match(l)
        if m and m.group(2).lower() in radars:
            a = i
            while a > 0 and not lines[a].split("//")[0].strip().endswith("{"):
                a -= 1
            dm = any("radar_dm" in x for x in lines[a:block_end(lines, a) + 1])
            if best is None or (0 if dm else 1, i) < best:
                best = (0 if dm else 1, i)
    return best[1] if best else None


def radar_range(rd):
    """(longest range in km, widest azimuth in degrees) of a radar's data."""
    r = [float(v) for _, k, _, v in rd["t"] if k == "range"]
    a = [abs(float(x)) for _, k, _, v in rd["t"] if k == "azimuthLimits" for x in v.split(",")]
    return (max(r) / 1000 if r else 0), (max(a) if a else 0)


def radar_stock(rd):
    """(range km, look angle deg, widest search scan deg, longest search scan time s) of a radar as the game has it."""
    km, az = radar_range(rd)
    radar = [abs(float(x)) for path, k, _, v in rd["t"] if k == "azimuthLimits" and "irst" not in path.lower()
             for x in v.split(",")]  # the radar's own look angle (an IRST in the same file often looks wider)
    srch = lambda key: [float(v) for path, k, _, v in rd["t"] if k == key and
                        not any(w in path.rsplit("/", 1)[-1].lower() for w in LOCKISH)]
    return km, (max(radar) if radar else az), max(srch("width") or [0]), max(srch("period") or [0])


def radar_text(game, rd, st):
    """Our radar file: the game's one with ranges, look angles, scan widths and times and targets changed.
    15 Dec (Dani: "as in Ask3lad's app"): real values - r_km (detection range), r_angle (look angle), r_wdeg (scan
    width), r_time (scan time), each 0 = not set. Like his radar tuning copy (compared with the game's RBE2): the
    longest range / widest look / widest search scan / longest search scan becomes the value and everything else
    of that kind is scaled by the same factor; his scan time scales every scan time, lock scans too.
    Without them (older settings, the ground radar page) the multipliers r_range / r_look / r_width / r_speed."""
    R, L, W, S = (float(st[k]) for k in ("r_range", "r_look", "r_width", "r_speed"))
    km, az, sw, sp = radar_stock(rd)
    real = lambda key, base: float(st.get(key) or 0) / base if st.get(key) and base else None
    if any(st.get(k) for k in ("r_km", "r_angle", "r_wdeg", "r_time")):  # real values: one left at 0 = the radar's own
        R, L, W, T = (real(k, b) or 1.0 for k, b in (("r_km", km), ("r_angle", az), ("r_wdeg", sw), ("r_time", sp)))
    else:
        T = None
    n = int(st.get("r_targets") or 0)
    # a scan pattern's new look limit: a real-value scan width stops there (in game 15 Dec: width 100 with the
    # look angle left at 70 swept 200 degrees, out of the scope - "width" is to each side, the game shows twice it)
    look = {path: min(180, max(abs(float(x)) for x in v.split(",")) * L) for path, k, _, v in rd["t"] if k == "azimuthLimits"}
    tree, has_n = {}, False
    for path, k, t, v in rd["t"]:
        vals = [float(x) for x in v.split(",")]
        search = not any(w in path.rsplit("/", 1)[-1].lower() for w in LOCKISH)
        if k == "weaponTargetsMax":
            has_n = True
            if not n:
                continue
            vals = [n]
        elif k in ("azimuthLimits", "elevationLimits"):
            cap = 180 if k[0] == "a" else 90
            vals = [max(-cap, min(cap, x * L)) for x in vals]
        elif k == "width":
            if not search:
                continue
            vals = [min(look.get(path, 360) if st.get("r_wdeg") else 360, x * W) for x in vals]
        elif k == "period":
            vals = [x * T for x in vals] if T else [x * (W if search else 1) / S for x in vals]
        else:  # ranges
            if st.get("r_km") and path.lower().startswith("transivers/") and "irst" in path.lower():
                continue  # (his copy leaves the IRST's own range alone)
            vals = [x * R for x in vals]
        node = tree
        for p in [p for p in path.split("/") if p]:
            node = node.setdefault(p, {})
        node.setdefault("", []).append('"@override:%s":%s = %s' % (k, t, ", ".join(
            str(int(x)) if t == "i" else num(x) for x in vals)))

    def emit(node, ind):
        out = [ind + l for l in node.get("", [])]
        for name, sub in node.items():
            if name:
                out += [ind + '"@override:%s" {' % name] + emit(sub, ind + "  ") + [ind + "}"]
        return out
    body = emit(tree, "") + (["weaponTargetsMax:i = %d" % n] if n and not has_n else [])
    return ("// NDX Map Writer: Radar Tuning (Support Tuning tab) - the game's radar with these changes\n"
            'include "#/develop/gameBase/%s"\n%s\n' % (game, "\n".join(body)))


def own_guns(lines, st):
    """The blk line indexes of the aircraft's own guns (its common weapon slots; gun pods on pylons stay)."""
    common = set()
    for i, l in enumerate(lines):
        m = re.match(r"\s*slot:i\s*=\s*(\d+)", l)
        if m and st[i] == ("commonWeapons", "Weapon"):
            common.add(int(m.group(1)))
    out, slot, trig = [], None, None
    for i, l in enumerate(lines):
        s = st[i]
        if l.split("//")[0].strip().endswith("{"):
            trig = None
        if s == ("WeaponSlots", "WeaponSlot"):
            m = re.match(r"\s*index:i\s*=\s*(\d+)", l)
            if m:
                slot = int(m.group(1))
        if not s or s[-1] != "Weapon":
            continue
        m = re.match(r'\s*trigger:t\s*=\s*"([^"]+)"', l)
        if m:
            trig = m.group(1)
        m = BLK.match(l)
        if m and trig and ("cannon" in trig or "machine gun" in trig) and \
                (s[0] == "commonWeapons" or (s[0] == "WeaponSlots" and slot in common)):
            out.append(i)
    return out


def tune_lines(wt, mw, text, st):
    """The aircraft file with the sensor, helmet and cannon options put in (our lines end with TUNE)."""
    lines = text.split("\n")
    st_ = stacks(lines)
    swap, after, end = {}, {}, []  # line -> its new blk; line -> lines to put after it; lines for the file's end
    tag = lambda ls, ind="": [ind + l + "  " + TUNE for l in ls]

    def sensor_block(blk, ind):
        return tag(["sensor {", '  blk:t = "%s"' % blk, "}"], ind)
    sens = next((i for i, s in enumerate(st_) if not s and re.match(r"\s*sensors\s*\{", lines[i])), None)
    own = own_radar(lines, st_)
    radars = sensor_table()["radars"]
    new_radar = None
    game = sensor_table()["planes"].get(st.get("radar_from") or "") if st.get("radar_on") else None
    game = game or (BLK.match(lines[own]).group(2) if own is not None else None)
    if st.get("rtune") and game and game.lower() in radars:
        ref = RADAR_DIR + game.rsplit("/", 1)[-1]
        p = os.path.join(wt, "content", "pkg_local", *ref.split("/"))
        t = radar_text(game, radars[game.lower()], st)
        if not os.path.isfile(p) or open(p, encoding="utf-8").read() != t:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            mw.write_atomic(p, t)
        new_radar = ref
    elif st.get("radar_on") and game:
        new_radar = game
    if new_radar and own is not None:
        swap[own] = new_radar
    add = ([new_radar] if new_radar and own is None else []) + ([MLWS] if st.get("maws") else []) + \
        [x for x in (st.get("extras") or []) if st.get("extras_on")]  # Extra Sensors (8 Dec, radar_extras.py)
    if add and sens is not None:  # after the last sensor, so the sensorsMode indexes still point at the same ones
        e = block_end(lines, sens)
        last = max([i for i in range(sens + 1, e) if st_[i] == ("sensors", "sensor") and lines[i].strip() == "}"] or [sens])
        after.setdefault(last, []).extend(x for b in add for x in sensor_block(b, "\t"))
    elif add:
        end += tag(["sensors {"]) + [x for b in add for x in sensor_block(b, "\t")] + tag(["}"])
    if st.get("maws"):
        cm = next((i for i, s in enumerate(st_) if not s and re.match(r"\s*counterMeasures\s*\{", lines[i])), None)
        if cm is not None:
            after.setdefault(cm, []).extend(tag(["counterMeasure {", '  blk:t = "%s"' % DIRCM, "}"], "\t"))
        else:
            end += tag(["counterMeasures {", "\tcounterMeasure {", '\t\tblk:t = "%s"' % DIRCM, "\t}", "}"])
    if st.get("hmd") and not re.search(r"(?m)^\s*hasHelmetDesignator:b\s*=\s*(yes|true)", text):
        end += tag(HMD_TOP)
        ck = next((i for i, s in enumerate(st_) if not s and re.match(r"\s*cockpit\s*\{", lines[i])), None)
        if ck is not None:
            after.setdefault(ck, []).extend(tag(HMD_COCKPIT, "\t"))
    if st.get("cannon_on") and st.get("cannon"):
        for i in own_guns(lines, st_):
            swap[i] = st["cannon"]
    out = []
    for i, l in enumerate(lines):
        if i in swap:
            m = BLK.match(l)
            out += [WAS + l, '%s"%s"%s  %s' % (m.group(1), swap[i], m.group(3).rstrip(), TUNE)]
        else:
            out.append(l)
        out += after.get(i, [])
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out + end) + ("\n" if text.endswith("\n") else "")


def gun_stats(mw):
    """Ask3lad's weapon_stats.json weapons {lower case file: stats} (calibre, fire rate, shells)."""
    if "stats" not in _sens:
        import ammo_overlay
        try:
            with open(os.path.join(ammo_overlay.ask3lad_db(mw), "weapon_stats.json"), encoding="utf-8") as f:
                _sens["stats"] = json.load(f).get("weapons", {})
        except (OSError, ValueError, TypeError):
            _sens["stats"] = {}
    return _sens["stats"]


def shells(x):
    """The shells of a stats entry's stock or set: one shell, or a belt's rounds."""
    return (x.get("rounds") or [x]) if isinstance(x, dict) else []


def gun_name(blk, stats):
    """'105 mm cannon  Type 83' from the gun file name and its calibre."""
    stem = blk.rsplit("/", 1)[-1][:-4]
    cal = next((r.get("caliber") for r in shells(stats.get("stock", {})) if r.get("caliber")), None)
    if cal is None:
        cal = next((r.get("caliber") for st in stats.get("sets", {}).values() for r in shells(st) if r.get("caliber")), None)
    name = re.sub(r"(?i)^(cannon|gun)|_?user|_?(cannon|machinegun)$|^\d+(_\d+)?mm_?", "", stem)
    name = re.sub(r"(?i)_?user|_?(cannon|machinegun)$", "", name).replace("_", " ").strip()
    kind = "machine gun" if "machinegun" in stem.lower() or (cal and cal < 15) else "cannon"
    return ("%s mm %s  %s" % (num(round(cal, 1)), kind, name) if cal else "%s  %s" % (kind, name)).strip()


def shell_type(r):
    t = r.get("type", "").lower().replace("_tank", "")
    for a, b in (("apds_fs", "apfsds"), ("heat_fs", "heatfs"), ("he_frag", "he-frag"), ("_", " ")):
        t = t.replace(a, b)
    return t.upper().strip()


def gun_info(mw, blk):
    """One line on what the gun fires: rate, the stock shell, the other shells it has."""
    x = gun_stats(mw).get(blk.lower())
    if not x:
        return ""
    st = shells(x.get("stock", {}))
    out = ["%s rounds/min" % format(int(x["fireRate"]), ",")] if x.get("fireRate") else []
    if st:
        r = st[0]
        bits = [shell_type(r) or "?"]
        if r.get("mass"):
            bits.append("%s kg" % num(r["mass"]) if r["mass"] >= 1 else "%s g" % num(round(r["mass"] * 1000, 1)))
        if r.get("speed"):
            bits.append("%s m/s" % format(int(r["speed"]), ","))
        if r.get("explosive", {}).get("tnt"):
            bits.append("%s kg TNT" % num(round(r["explosive"]["tnt"], 2)))
        out.append(("Fires: " if len(st) == 1 else "Fires a belt, first round: ") + ", ".join(bits))
    other = sorted({shell_type(r) for v in x.get("sets", {}).values() for r in shells(v)} - {""})
    if other:
        out.append("other shells it can load: " + ", ".join(other))
    return "  -  ".join(out)


def donor_guns(mw):
    """{label: gun file} - every tank's and aircraft's guns in Ask3lad's database, for Cannon Override."""
    if "guns" not in _sens:
        import ammo_overlay
        guns, stats = {}, gun_stats(mw)
        try:
            with open(os.path.join(ammo_overlay.ask3lad_db(mw), "ground.json"), encoding="utf-8") as f:
                ground = json.load(f)["vehicles"]
        except (OSError, ValueError, TypeError):
            ground = []
        try:
            veh = sl.database(mw)[0]
        except Exception:
            veh = {}
        for v, ok in [(v, lambda b: b.lower().endswith(("cannon.blk", "machinegun.blk"))) for v in ground] + \
                     [(v, lambda b: b.count("/") == 2 and b.split("/")[2].lower().startswith(("cannon", "gun")))
                      for v in veh.values()]:
            what = (v.get("class") or "aircraft").replace("_", " ")
            for w in v.get("weapons", []):
                b = w.get("blk", "")
                if ok(b) and "dummy" not in b.lower():
                    guns.setdefault("%s (%s)  -  %s" % (v.get("name", v["id"]), what, gun_name(b, stats.get(b.lower(), {}))), b)
        _sens["guns"] = dict(sorted(guns.items(), key=lambda kv: kv[0].lower()))
    return _sens["guns"]


def gun_label(mw, blk, old=""):
    """The list name for a saved gun (the saved name if it's still in the list)."""
    g = donor_guns(mw)
    return old if g.get(old) == blk else next((k for k, b in g.items() if b == blk), old)


def weapon_names(mw):
    """{weapon file: its name in Ask3lad's catalogue} (e.g. Kh-29TD), for the lists."""
    if "names" not in _wt:
        names = {}
        try:
            for e in sl.database(mw)[1].values():
                if len(e.get("w", [])) == 1:
                    names.setdefault(e["w"][0][0].lower(), re.sub(r"^\d+\s*[xX]\s*", "", e.get("name", "")))
        except Exception:
            pass
        _wt["names"] = names
    return _wt["names"]


def weapon_name(mw, game):
    n = weapon_names(mw).get(game.lower())
    if not n:
        n = re.sub(r"^(su|us|uk|fr|de|it|jp|cn|il|sw|ger|ru)_", "", game.rsplit("/", 1)[-1][:-4], flags=re.I)
        n = n.replace("_", " ").upper()
    return n


def carried(wt, mw, text, air):
    """{game weapon file: count} on the stations of the loadout picked in Ask3lad's app (all stations' options if
    it can't tell)."""
    try:
        veh = sl.database(mw)[0].get(air, {})
    except Exception:
        veh = {}
    pick = sl.ask3lad_loadout(text, veh)[0]
    found, lines, st_ = pylon_weapons(wt, text)
    where, slot, preset = {}, None, None
    for i, l in enumerate(lines):
        s = st_[i]
        m = re.match(r"\s*index:i\s*=\s*(\d+)", l)
        if m and s == ("WeaponSlots", "WeaponSlot"):
            slot = int(m.group(1))
        m = re.match(r'\s*name:t\s*=\s*"([^"]+)"', l)
        if m and s == ("WeaponSlots", "WeaponSlot", "WeaponPreset"):
            preset = m.group(1)
        where[i] = (slot, preset)
    table()
    out = {}
    for i, game, _ in found:
        sl_, pr = where[i]
        k = _weapons.get(game.lower())
        game = k[1] if k and k[0] == "container" else game  # a rack or rocket pod: what it carries
        if not pick or pick.get(sl_) == pr:
            out[game] = out.get(game, 0) + 1
    return out


def settings(mw, air):
    return dict(DEFAULT, **mw.load_app_settings().get("support_tuning", {}).get(air, {}))


def swap_donors(mw, air):
    """8 Dec: the donor weapon ("gamedata/weapons/...") of every guidance swap on this aircraft - the Loadout Fixer
    gear gives the aircraft what the new guidance needs (laser homing: a laser designator; TV: the camera)."""
    st, data = settings(mw, air), wtable().get("w", {})
    if not st.get("wtune_on"):
        return []
    return ["gamedata/weapons/" + src for src in (donor_of(data[g], v)[0] for g, v in st.get("wtune", {}).items()
                                                   if g in data) if src]


def apply(wt, mw):
    """Write the remembered tuning of the current support aircraft (or take ours out). True if a file changed."""
    r = sl.read_support(wt, raw=True)
    if not r:
        return False
    path, text, crlf, air = r
    base = strip(text)
    line, ref = fm_of(base)
    e = table().get((ref or "").lower())
    st = settings(mw, air)
    load = 0
    if st.get("light") and e:
        try:
            load = sl.loadout_mass(mw, base, air) or 0
        except Exception:
            pass
    fm = flight_model(ref, e, st, load) if e else None
    new = base
    if fm:
        p = os.path.join(wt, FM_REL)
        old = open(p, encoding="utf-8").read() if os.path.isfile(p) else None
        if fm != old:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            mw.write_atomic(p, fm)
        new = base.replace(line, '%s%s\nfmFile:t = "%s"  %s' % (WAS, line, FM_REF, TUNE), 1)
    if any(st.get(k) for k in ("radar_on", "rtune", "maws", "hmd", "cannon_on", "extras_on")):
        new = tune_lines(wt, mw, new, st)
    if any(st.get(k) for k in ("light", "wtune_on", "gpod_on")):
        new = weapon_pass(wt, mw, new, st)
    if st.get("ammo_on"):  # 9 Dec: gun rounds and flares/chaff
        new = ammo_pass(new, st)
    if st.get("nolimit"):  # No Bomb Speed Limit: drop bombs and pods at any speed (Ask3lad: machLimit 5 on every entry)
        out = []
        for l in new.split("\n"):
            m = MACH.match(l)
            out += [WAS + l, "%smachLimit:r = 5  %s" % (m.group(1), TUNE)] if m else [l]
        new = "\n".join(out)
    tank = launch_speed(wt, mw, st)
    if new == text:
        return tank
    mw.write_atomic(path, new.replace("\n", "\r\n") if crlf else new)
    return True


def launch_speed(wt, mw, st):
    """Launch Speed and Support Plane Count (5 Dec): both are set in YOUR tank's file, supportPlane{planeStartSpeed (km/h
    - Ask3lad's app writes it per aircraft: Mi-28NM 100, F-15EX 500), count (his "lives")}. The game has no start height
    or air spawn for it (tested: spawnOffset / startAltitude do nothing; playerSwapWithUnit is blocked in user
    missions). cooldown:r works there too but 1 s looped the recharge forever - left out."""
    p = os.path.join(wt, TANK_REL)
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8", errors="replace", newline="") as fh:
        raw = fh.read()
    text = raw.replace("\r\n", "\n")
    out = [l[len(WAS):] if l.startswith(WAS) else l for l in text.split("\n") if not l.rstrip().endswith(TUNE)]
    try:
        a, b = next(i for i, l in enumerate(out) if re.match(r"supportPlane\s*\{", l)), None
        b = next(i for i in range(a, len(out)) if out[i].startswith("}"))
    except StopIteration:
        return False
    for on, rx, key, fmt in (("launch_on", LAUNCH, "launch", "%splaneStartSpeed:r = %d  %s"),
                             ("count_on", COUNT, "count", "%scount:i = %d  %s")):
        if st.get(on):
            for i in range(a, b):
                m = rx.match(out[i])
                if m:
                    out[i:i + 1] = [WAS + out[i], fmt % (m.group(1), int(st.get(key)), TUNE)]
                    b += 1
                    break
    new = "\n".join(out)
    if new == text:
        return False
    mw.write_atomic(p, new.replace("\n", "\r\n") if "\r\n" in raw else new)
    return True


def ask3lad_launch(wt, rx=LAUNCH):
    """What Ask3lad's app wrote in the support plane block: start speed (km/h) or, rx=COUNT, plane count. None: none."""
    try:
        with open(os.path.join(wt, TANK_REL), encoding="utf-8", errors="replace") as fh:
            inside = False
            for l in fh:
                l = l[len(WAS):] if l.startswith(WAS) else l
                inside = inside or bool(re.match(r"supportPlane\s*\{", l))
                if inside and l.startswith("}"):
                    break
                m = rx.match(l)
                if inside and m and not l.rstrip().endswith(TUNE):
                    return float(m.group(2))
    except OSError:
        pass
    return None


def build_tab(parent, wt, mw):
    BG, CARD, FG, DIM = sl.BG, sl.CARD, sl.FG, sl.DIM
    parent.configure(style="NDX.TFrame")
    lab = lambda m, **k: tk.Label(m, bg=k.pop("bg", BG), fg=k.pop("fg", FG), **k)
    S = {"air": None, "e": None, "loading": False}
    # 26 Nov: the page style (ui.py) - title line, numbered tabs, every option its own card (name + help left, its
    # checkbox right, its slider / list / editor inside the card below)
    import ui
    head = ui.page_title(parent, "Support Tuning")
    ui.hint(parent, "Ask3lad's air test drive options, for the aircraft you call in as ground support (picked in his "
            "app). They go into its files, so every ground test drive and Map Writer battle uses them. Note: an Apply in "
            "Ask3lad's app wipes these changes - the aircraft goes back to stock and its picks here are cleared.").pack(anchor="w", padx=12, pady=(0, 6))
    status = tk.StringVar()
    lab(parent, textvariable=status, fg=sl.OK, anchor="w").pack(side="bottom", fill="x", padx=12, pady=(4, 10))
    book = ttk.Notebook(parent)
    book.pack(fill="both", expand=True, padx=12, pady=(4, 0))
    pages, bodies = {}, {}
    for i, name in enumerate(("Flight", "Weapons", "Sensors"), 1):  # each page scrolls if it's taller than the window
        outer = tk.Frame(book, bg=BG)
        book.add(outer, text="  %d  %s  " % (i, name))
        cv = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        f = tk.Frame(cv, bg=BG, padx=10, pady=8)
        win = cv.create_window(0, 0, window=f, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        f.bind("<Configure>", lambda e, cv=cv, sb=sb: (cv.configure(scrollregion=cv.bbox("all")),
               sb.pack(side="right", fill="y") if cv.bbox("all")[3] > cv.winfo_height() else sb.pack_forget()))
        cv.bind("<Configure>", lambda e, cv=cv, w=win: cv.itemconfigure(w, width=e.width))
        cv.bind("<Enter>", lambda e, cv=cv: cv.bind_all("<MouseWheel>", lambda ev: cv.yview_scroll(-ev.delta // 120, "units")
                                                         if cv.bbox("all")[3] > cv.winfo_height() else None))
        cv.bind("<Leave>", lambda e, cv=cv: cv.unbind_all("<MouseWheel>"))
        pages[name] = bodies[name] = f
    v = {k: tk.BooleanVar() for k in ("thrust_on", "light", "tough", "cannon_on", "radar_on", "rtune", "maws", "hmd",
                                       "wtune_on", "gpod_on", "aoa", "tvc", "nolimit", "launch_on", "extras_on",
                                       "count_on", "ammo_on", "fuel_on")}
    num_v = {k: tk.DoubleVar(value=DEFAULT[k]) for k in ("thrust", "r_range", "r_look", "r_width", "r_speed", "fuel", "r_km", "r_angle", "r_wdeg", "r_time")}
    num_v["r_targets"] = tk.IntVar(value=0)
    num_v["launch"] = tk.IntVar(value=DEFAULT["launch"])
    num_v["count"] = tk.IntVar(value=DEFAULT["count"])
    num_v["gun_ammo"] = tk.IntVar(value=0)
    num_v["cm_count"] = tk.IntVar(value=0)
    names = {k: tk.StringVar() for k in ("cannon_name", "radar_name")}
    note = {k: tk.StringVar() for k in ("thrust", "light", "cannon", "radar", "wtune", "gpod", "aoa", "tvc", "nolimit", "launch", "count", "ammo", "fuel")}

    def row(page, title, key, text):
        blk = tk.Frame(bodies[page], bg=CARD, pady=6)  # this option's card
        blk.pack(fill="x", pady=(0, 2))
        pages[page] = blk  # what's added next (slider, list, editor, note) goes into this card
        hd = tk.Frame(blk, bg=CARD); hd.pack(fill="x", padx=(12, 14))
        ttk.Checkbutton(hd, variable=v[key], command=lambda: save(), style=ui.on_card("check")).pack(side="right")
        lab(hd, text=title, bg=CARD, font=("Segoe UI", 10), anchor="w").pack(side="left")
        lab(blk, text=text, fg=DIM, bg=CARD, justify="left", wraplength=820, anchor="w",
            font=("Segoe UI", 8)).pack(fill="x", padx=12, pady=(0, 2))

    def spin(m, key, lo, hi, step, text, width=5):
        lab(m, text=text, bg=CARD, fg=DIM).pack(side="left", padx=(0, 4))
        sp = ttk.Spinbox(m, from_=lo, to=hi, increment=step, width=width, textvariable=num_v[key], command=lambda: save())
        sp.pack(side="left", padx=(0, 14))
        sp.bind("<FocusOut>", lambda *_: save())
        sp.bind("<Return>", lambda *_: save())

    def search(page, key, choices):  # a box you type in to narrow the list, then pick
        cb = ttk.Combobox(pages[page], textvariable=names[key], width=70, height=20)
        cb.pack(anchor="w", padx=38, pady=(4, 0))

        def narrow(e):
            if e.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
                return
            words = names[key].get().lower().split()
            cb["values"] = [c for c in choices() if all(w in c.lower() for w in words)][:400]
        cb.bind("<KeyRelease>", narrow)
        cb.bind("<<ComboboxSelected>>", lambda *_: save())
        cb.bind("<Button-1>", lambda *_: cb.configure(values=cb["values"] or list(choices())[:400]))
        return cb

    def note_line(page, key):
        lab(pages[page], textvariable=note[key], bg=CARD, anchor="w", justify="left", wraplength=680).pack(fill="x", padx=38, pady=(2, 0))

    # Flight
    row("Flight", "Launch Speed", "launch_on", "Why this is here: the game can only launch a support aircraft from your "
        "vehicle, like a recon drone - there's no way to start it in the air or higher up (tested: the tank file has no "
        "such setting, and switching you into a plane is blocked in user missions). A faster launch at least gets a "
        "heavy jet flying straight away instead of crawling off your tank. Set in your tank's file, km/h.")
    lf = tk.Frame(pages["Flight"], bg=CARD)
    lf.pack(fill="x", padx=38, pady=(4, 0))
    spin(lf, "launch", 50, 1500, 50, "Start speed (km/h)")
    note_line("Flight", "launch")
    row("Flight", "Support Plane Count", "count_on", "How many times you can call the support aircraft in per life "
        "(Ask3lad's app calls it lives). Set in your tank's file. The wait between launches stays the game's own: it "
        "can be changed there too, but a short one made the recharge loop forever (tested), so it's left alone.")
    cf = tk.Frame(pages["Flight"], bg=CARD)
    cf.pack(fill="x", padx=38, pady=(4, 0))
    spin(cf, "count", 1, 99, 1, "Planes")
    note_line("Flight", "count")
    row("Flight", "Thrust Multiplier", "thrust_on", "Multiplies the thrust of every engine.")
    sf = tk.Frame(pages["Flight"], bg=CARD)
    sf.pack(fill="x", padx=38, pady=(4, 0))
    sc = ttk.Scale(sf, from_=0.5, to=6.0, variable=num_v["thrust"],
                   command=lambda *_: (num_v["thrust"].set(round(num_v["thrust"].get(), 1)), show()))
    sc.pack(side="left", fill="x", expand=True)
    sc.bind("<ButtonRelease-1>", lambda *_: save())
    sp = ttk.Spinbox(sf, from_=0.5, to=6.0, increment=0.1, width=5, textvariable=num_v["thrust"], command=lambda: save())
    sp.pack(side="left", padx=(8, 0))
    sp.bind("<FocusOut>", lambda *_: save())
    note_line("Flight", "thrust")
    tipv = {k: tk.StringVar() for k in ("thrust", "aoa")}  # 8 Dec: what to tick with it, in yellow
    lab(pages["Flight"], textvariable=tipv["thrust"], bg=CARD, fg="#e8c547", anchor="w", justify="left",
        wraplength=680, font=("Segoe UI", 8)).pack(fill="x", padx=38)
    row("Flight", "Fuel Load", "fuel_on", "Multiplies the size of every fuel tank, and with it the fuel the aircraft "
        "is launched with: below 1 for a short, light sortie, above 1 to stay up longer (the fuel's weight changes too).")
    ff = tk.Frame(pages["Flight"], bg=CARD)
    ff.pack(fill="x", padx=38, pady=(4, 0))
    spin(ff, "fuel", 0.1, 5.0, 0.1, "Fuel x")
    note_line("Flight", "fuel")
    row("Flight", "Weightless Loadout", "light", "Your plane flies as if it carries nothing: it gets lighter by the weight "
        "of its loadout, and bombs, rockets, missiles, drop tanks and pods have no drag. Weapons keep their real mass, so "
        "they fall and fly true. Once you've dropped them the plane is lighter than stock.")
    note_line("Flight", "light")
    row("Flight", "Indestructible Airframe", "tough", "Wings and parts don't break from G or overspeed. Handling may get "
        "strange past the plane's real limits.")
    row("Flight", "AoA Unlock", "aoa", "Takes away the limiter that keeps the nose within the plane's angle of attack and G "
        "limits, so you can pull as hard as you like (it can stall and spin).")
    note_line("Flight", "aoa")
    lab(pages["Flight"], textvariable=tipv["aoa"], bg=CARD, fg="#e8c547", anchor="w", justify="left",
        wraplength=680, font=("Segoe UI", 8)).pack(fill="x", padx=38)
    row("Flight", "Thrust Vectoring", "tvc", "The engine nozzles turn with your stick (up to 15 deg), as on the Su-30SM "
        "or F-22, for tighter turns at low speed. Jets only.")
    note_line("Flight", "tvc")
    # Weapons
    row("Weapons", "Cannon Override", "cannon_on", "Your aircraft's own guns fire a gun from any tank or aircraft. Guns on "
        "pylons stay as they are. Type a vehicle or gun name to narrow the list.")
    search("Weapons", "cannon_name", lambda: donor_guns(mw))
    note_line("Weapons", "cannon")
    S["wtune"], S["gtune"] = {}, {}

    def editor(key, groups, choices, defaults, guide=False):  # one weapon at a time: pick it, its values below,
        pick = tk.StringVar()                                    # Reset = stock; guide: + the Guidance row (8 Dec)
        top = tk.Frame(pages["Weapons"], bg=CARD)
        top.pack(fill="x", padx=38, pady=(4, 0))
        cb = ttk.Combobox(top, textvariable=pick, state="readonly", width=40)
        cb.pack(side="left")
        fields = [f for _, fs in groups for f in fs]
        gv, dv = tk.StringVar(), tk.StringVar()
        if guide:
            gf = tk.Frame(pages["Weapons"], bg=CARD)
            gf.pack(fill="x", padx=38, pady=(4, 0))
            lab(gf, text="Guidance", bg=CARD, width=8, anchor="w").pack(side="left")
            g_cb = ttk.Combobox(gf, textvariable=gv, state="readonly", width=24, values=["Stock"] + guide_names())
            g_cb.pack(side="left", padx=(0, 10))
            lab(gf, text="borrowed from", bg=CARD, fg=DIM).pack(side="left", padx=(0, 4))
            d_cb = ttk.Combobox(gf, textvariable=dv, state="readonly", width=30)
            d_cb.pack(side="left")
            donors = {}

            def guide_ui():  # the donor list of the guidance picked; greyed out for unguided weapons
                g = game()
                e = wtable()["w"].get((g or "").lower(), {})
                mine = S[key].get((g or "").lower(), {})
                donors.clear()
                donors["Auto (best match)"] = ""
                for src in wtable().get("guides", {}).get(mine.get("guide"), {}).values():
                    donors.setdefault(donor_name(mw, src), src)
                d_cb["values"] = list(donors)
                gv.set(mine.get("guide") or "Stock")
                dv.set(next((n for n, x in donors.items() if x == mine.get("donor")), "Auto (best match)"))
                g_cb.configure(state="readonly" if e.get("gd") else "disabled")
                d_cb.configure(state="readonly" if e.get("gd") and mine.get("guide") else "disabled")
                r = recommend(e, mine) if e else []
                tips.set("Recommended:\n" + "\n".join("\u2022 " + x for x in r) if r else "")

            def guide_set(*_):
                g = game()
                if not g:
                    return
                mine = dict(S[key].get(g.lower(), {}))
                old = (mine.get("guide"), mine.get("donor"))
                mine.pop("guide", None)
                if gv.get() != "Stock":
                    mine["guide"] = gv.get()
                src = donors.get(dv.get(), "") if old[0] == mine.get("guide") else ""
                mine.pop("donor", None)
                if src:
                    mine["donor"] = src
                if (mine.get("guide"), mine.get("donor")) != old:  # a new seeker: its own lock values, not the old ones
                    for k in ("lock", "track", "rate", "lrange", "apg"):
                        mine.pop(k, None)
                if mine:
                    S[key][g.lower()] = mine
                else:
                    S[key].pop(g.lower(), None)
                load()
                save()
            g_cb.bind("<<ComboboxSelected>>", guide_set)
            d_cb.bind("<<ComboboxSelected>>", guide_set)
            tips = tk.StringVar()  # 8 Dec: what to raise for a better hit, in yellow above the boxes
            lab(pages["Weapons"], textvariable=tips, bg=CARD, fg="#e8c547", justify="left", anchor="w",
                wraplength=760, font=("Segoe UI", 8)).pack(fill="x", padx=38)
        fv = {k: tk.StringVar() for k, *_ in fields}
        boxes, shown = {}, {}
        busy = [False]

        def game():
            return choices().get(pick.get())

        def load(*_):
            g = game()
            if not g:
                return
            d, mine = defaults(g), S[key].get(g.lower(), {})
            busy[0] = True
            for k, *_ in fields:  # a value this weapon doesn't have (e.g. no lock range): greyed out
                shown[k] = "%g" % d[k] if d.get(k) is not None else ""
                fv[k].set("%g" % mine[k] if k in mine else shown[k])
                boxes[k].configure(state="normal" if k in d else "disabled")
            busy[0] = False
            if guide:
                guide_ui()

        def changed(*_):
            g = game()
            if busy[0] or not g:
                return
            try:
                mine = {k: float(fv[k].get()) for k, *_ in fields  # only what was changed from the weapon's own
                        if k in defaults(g) and fv[k].get().strip() not in ("", shown.get(k))}
            except (tk.TclError, ValueError):
                return
            mine.update({k: x for k, x in S[key].get(g.lower(), {}).items() if k in ("guide", "donor")})
            if mine:
                S[key][g.lower()] = mine
            else:
                S[key].pop(g.lower(), None)
            save()

        def reset():
            g = game()
            if g:
                S[key].pop(g.lower(), None)
                load()
                save()
        for title, fs in groups:
          rowf = tk.Frame(pages["Weapons"], bg=CARD)
          rowf.pack(fill="x", padx=38, pady=(4, 0))
          if title:
            lab(rowf, text=title, bg=CARD, width=8, anchor="w").pack(side="left")
          for k, text, lo, hi, step in fs:
            lab(rowf, text=text, bg=CARD, fg=DIM).pack(side="left", padx=(0, 4))
            sp = ttk.Spinbox(rowf, from_=lo, to=hi, increment=step, width=6, textvariable=fv[k], command=changed,
                             format="%.0f" if step >= 1 else "%.1f")
            sp.pack(side="left", padx=(0, 10))
            sp.bind("<FocusOut>", changed)
            sp.bind("<Return>", changed)
            boxes[k] = sp
        ttk.Button(top, text="Reset to stock", command=reset, style=ui.on_card("button")).pack(side="left", padx=(8, 0))
        cb.bind("<<ComboboxSelected>>", load)

        def fill():
            cb["values"] = list(choices())
            if pick.get() not in choices():
                pick.set(next(iter(choices()), ""))
            load()
        return fill

    def guided():
        out = {}
        for g, n in S.get("carried", {}).items():
            e = wtable()["w"].get(g.lower())
            if e and wt_defaults(e):
                out["%s  x%d" % (weapon_name(mw, g), n)] = g
        return out

    def pods():
        return {"%s  x%d" % (weapon_name(mw, g), n): g for g, n in S.get("carried", {}).items()
                if gun_stats(mw).get(gun_key(mw, g), {}).get("kind") == "gun"}

    def wt_defaults_of(g):  # after a guidance swap: the borrowed seeker's values
        return wt_defaults(guided_entry(wtable()["w"][g.lower()], S["wtune"].get(g.lower(), {})))

    def gp_defaults(g):
        d = gun_defaults(mw, g)
        d["ammo"] = S.get("ammo", {}).get(g, 0)
        return d
    row("Weapons", "Weapon Tuning", "wtune_on", "Change the seeker, motor, flight and warhead of any missile, rocket or "
        "bomb you carry. Each weapon type gets its own copy, so your other aircraft stay stock. Greyed out: the weapon "
        "doesn't have that value. Guidance swaps a guided weapon's whole guidance (seeker and autopilot) for a real "
        "missile's of that kind - e.g. an IR Kh-59M. Its seeker values then start from that missile's.")
    S["fill_wt"] = editor("wtune", WT_GROUPS, guided, wt_defaults_of, guide=True)
    note_line("Weapons", "wtune")
    row("Weapons", "Gun Pod Tuning", "gpod_on", "Change the fire rate, shell speed, explosive and ammo of the gun pods you "
        "carry. Your built-in guns stay as they are.")
    S["fill_gp"] = editor("gtune", (("", (("rate", "Fire rate rpm", 60, 12000, 10), ("speed", "Shell m/s", 100, 3000, 10),
                                    ("expl", "Explosive g", 0, 5000, 0.1), ("ammo", "Ammo", 1, 50000, 50))),),
                          pods, gp_defaults)
    note_line("Weapons", "gpod")
    row("Weapons", "Gun Ammo and Countermeasures", "ammo_on", "How many rounds your aircraft's own gun carries and "
        "how many flares/chaff it has. The boxes start at the stock numbers. If it has several launchers (or guns), the "
        "first gets your number and the others the same share of their own stock. Gun pods: Gun Pod Tuning above.")
    af = tk.Frame(pages["Weapons"], bg=CARD)
    af.pack(fill="x", padx=38, pady=(4, 0))
    spin(af, "gun_ammo", 1, 50000, 50, "Gun rounds", width=7)
    spin(af, "cm_count", 1, 9999, 6, "Flares/chaff", width=6)
    note_line("Weapons", "ammo")
    row("Weapons", "No Bomb Speed Limit", "nolimit", "Drop bombs and launch from pylons at any speed - stock, most of them "
        "won't release above about Mach 1 to 1.5.")
    note_line("Weapons", "nolimit")
    # Sensors
    row("Sensors", "Radar Override", "radar_on", "Fit the radar of any other aircraft, e.g. an AESA radar on an older jet. "
        "Your cockpit screens stay your own, so some radar modes may look wrong.")
    search("Sensors", "radar_name", lambda: radar_choices())
    row("Sensors", "Radar Tuning", "rtune", "Set your radar's reach, how far off the nose it can look, how wide and how fast it scans, "
        "and track more targets. Works with Radar Override.")
    rf = tk.Frame(pages["Sensors"], bg=CARD)
    rf.pack(fill="x", padx=38, pady=(4, 0))
    spin(rf, "r_km", 1, 1000, 5, "Detection Range (km)", width=6)
    spin(rf, "r_angle", 1, 180, 5, "Look Angle (\u00b0 to each side)")
    rf = tk.Frame(pages["Sensors"], bg=CARD)
    rf.pack(fill="x", padx=38, pady=(4, 0))
    spin(rf, "r_wdeg", 1, 180, 5, "Scan Width (\u00b0 to each side)")
    spin(rf, "r_time", 0.04, 20, 0.1, "Scan Time (s)", width=6)
    spin(rf, "r_targets", 0, 100, 1, "Max Targets (0 = own)", width=4)
    note_line("Sensors", "radar")
    row("Sensors", "Missile Warning and IR Jammer", "maws", "Adds a missile approach warner (the MiG-35's) and a jammer "
        "that throws off heat seekers (the AH-64E's CIRCM).")
    row("Sensors", "Head Mounted Display", "hmd", "Look at a target to lock it with your missiles, even on aircraft that "
        "never had one.")
    row("Sensors", "Extra Sensors", "extras_on", "Add sensors the aircraft never had: a radar, missile or laser warning "
        "receiver, an IRST, an optical / IR tracker or laser gear. Every listed sensor is a complete game file; the "
        "aircraft that carry it are named, and ones no aircraft carries are marked as a test.")
    S["extras"] = []
    import radar_extras
    ex_box = tk.Frame(pages["Sensors"], bg=CARD)
    ex_box.pack(fill="x", padx=38, pady=(0, 4))
    S["show_extras"] = radar_extras.extras_box(ex_box, lambda: list(S["extras"]),
                                               lambda x: (S.__setitem__("extras", x), save()), tank=False)

    def radar_choices():
        if "radar_choices" not in _sens:
            try:
                veh = sl.database(mw)[0]
            except Exception:
                veh = {}
            t = sensor_table()
            _sens["radar_choices"] = dict(sorted(
                (("%s  -  %s" % (veh.get(a, {}).get("name", a), t["radars"][r]["name"]), a) for a, r in t["planes"].items()
                 if r in t["radars"]), key=lambda kv: kv[0].lower()))
        return _sens["radar_choices"]

    def show():
        c = S.get("carried", {})
        if S["air"]:
            note["wtune"].set("" if guided() else "No missiles, rockets or bombs in the loadout picked in Ask3lad's app.")
            note["gpod"].set("" if pods() else "No gun pods in the loadout picked in Ask3lad's app.")
        e = S["e"]
        ld = S.get("load")
        a3 = ask3lad_launch(wt.get()) if S["air"] else None
        note["launch"].set("" if not S["air"] else "Ask3lad's app launches it at %d km/h." % a3 if a3 is not None
                           else "No support plane launch found in your tank's file.")
        n3 = ask3lad_launch(wt.get(), COUNT) if S["air"] else None
        note["count"].set("" if not S["air"] else "Ask3lad's app gives you %d." % n3 if n3 is not None
                          else "No support plane count found in your tank's file.")
        note["aoa"].set("" if not S["air"] or not e else "" if e.get("aoa") else
                        "This aircraft has no angle of attack limiter to take away.")
        try:
            thr = float(num_v["thrust"].get())
        except (tk.TclError, ValueError):
            thr = 1.0
        tough = v["tough"].get()
        tipv["thrust"].set("Recommended: tick Indestructible Airframe - at x%g thrust it can pass its speed limit and "
                           "tear its wings off." % thr if v["thrust_on"].get() and thr >= 2 and not tough else "")
        tipv["aoa"].set("Recommended: tick Indestructible Airframe - without the limiter you can pull more G than the "
                        "wings take." if v["aoa"].get() and not tough else "")
        note["tvc"].set("" if not S["air"] or not e else "Not possible: not a jet, or an engine without a nozzle block."
                        if not e.get("tvc") else "This aircraft vectors its thrust already - kept as the game has it."
                        if all("HasThrustVecMainControlsMode" in h for h in e["tvc"].values()) else "")
        note["nolimit"].set("" if not S["air"] else "This aircraft's weapons have no speed limit." if not S.get("mach")
                            else "%d weapon entr%s in its loadouts" % (S["mach"], "y" if S["mach"] == 1 else "ies"))
        note["light"].set("" if not S["air"] or not e else
                          "This aircraft has fixed loadouts (no weapon stations): Weightless can't change it." if ld is None else
                          "No loadout weight found (pick a loadout in Ask3lad's app)." if not ld else
                          "Loadout %s kg - all of it taken off" % format(int(ld), ",") if hidden(e, ld) >= ld else
                          "Loadout %s kg - %s kg taken off (the plane keeps at least a quarter of its empty mass)"
                          % (format(int(ld), ","), format(int(hidden(e, ld)), ",")))
        if not e or not e.get("jet") or not e.get("thrust"):
            note["thrust"].set("Propeller aircraft: not possible for the support plane - jets only." if e else "")
        else:
            per, tot = thrust_kgf(e)
            k = num_v["thrust"].get() if v["thrust_on"].get() else 1.0
            note["thrust"].set("%d engine%s  -  %s kgf from %s kgf" % (e.get("engines", 1), "s" if e.get("engines", 1) > 1
                               else "", format(int(tot * k), ","), format(int(tot), ",")))
        tanks = sum((e or {}).get("fuel", {}).values())
        note["fuel"].set("" if not e else "No fuel tank found in this aircraft's flight model." if not tanks else
                         "%s kg from %s kg" % (format(int(tanks * (num_v["fuel"].get() if v["fuel_on"].get() else 1.0)), ","),
                                               format(int(tanks), ",")))
        g = (S.get("guns") or 0)
        info = gun_info(mw, donor_guns(mw).get(names["cannon_name"].get(), ""))
        note["cannon"].set(("Your aircraft's own guns: %d - each gets this one." % g + ("\n" + info if info else "")) if g else
                           "This aircraft has no guns of its own to replace." if S["air"] else "")
        t = sensor_table()
        r = t["planes"].get(radar_choices().get(names["radar_name"].get(), "")) if v["radar_on"].get() else None
        r = r or S.get("radar")
        rd = t["radars"].get((r or "").lower())
        if not rd:
            note["radar"].set("This aircraft has no radar - pick one with Radar Override." if S["air"] else "")
            return
        km, az, sw, sp = radar_stock(rd)
        try:
            # a box at 0 = not set: it shows the radar's own value - or, for settings from before 15 Dec (all four
            # at 0, in multipliers), what those gave. (Dani's Look Angle was saved as 0 once: a 0 never stays.)
            m = {k: float(num_v[k].get()) for k in ("r_range", "r_look", "r_width", "r_speed")}
            old = v["rtune"].get() and not any(float(num_v[k].get()) for k in ("r_km", "r_angle", "r_wdeg", "r_time"))
            was, S["loading"] = S["loading"], True
            for k, own, mult in (("r_km", round(km), m["r_range"]), ("r_angle", round(az), m["r_look"]),
                                 ("r_wdeg", round(sw, 1), m["r_width"]), ("r_time", round(sp, 2), m["r_width"] / m["r_speed"])):
                if not float(num_v[k].get()):
                    num_v[k].set(round(max(0.04, own * mult), 2) if old else own)
            S["loading"] = was
        except (tk.TclError, ValueError, ZeroDivisionError):
            pass
        note["radar"].set("%s as the game has it: %d km, look angle %d\u00b0, scan width %g\u00b0 in %g s. Look angle and scan "
                          "width count to each side of the nose (the game's radar screen shows twice the width); "
                          "the scan never goes past the look angle." % (rd["name"], km, az, sw, sp))

    def save(*_):
        if not S["air"] or S["loading"]:
            return
        try:
            vals = {k: max(lo, min(hi, round(float(num_v[k].get()), 2))) for k, lo, hi in (
                ("thrust", 0.5, 6), ("r_range", 0.5, 10), ("r_look", 1, 2), ("r_width", 1, 4), ("r_speed", 0.5, 4),
                ("fuel", 0.1, 5), ("r_km", 0, 1000), ("r_angle", 0, 180), ("r_wdeg", 0, 180), ("r_time", 0, 20))}
            vals["launch"] = max(50, min(1500, int(float(num_v["launch"].get()))))
            vals["count"] = max(1, min(99, int(float(num_v["count"].get()))))
            vals["r_targets"] = max(0, min(100, int(num_v["r_targets"].get())))
            vals["gun_ammo"] = max(0, min(50000, int(float(num_v["gun_ammo"].get()))))
            vals["cm_count"] = max(0, min(9999, int(float(num_v["cm_count"].get()))))
        except (tk.TclError, ValueError):
            return
        cannon, radar = donor_guns(mw).get(names["cannon_name"].get(), ""), radar_choices().get(names["radar_name"].get(), "")
        st = mw.load_app_settings().get("support_tuning", {})
        st[S["air"]] = dict({k: x.get() for k, x in v.items()}, **vals, cannon=cannon, radar_from=radar,
                            wtune=dict(S["wtune"]), gtune=dict(S["gtune"]), extras=list(S["extras"]),
                            cannon_name=names["cannon_name"].get() if cannon else "",
                            radar_name=names["radar_name"].get() if radar else "")
        mw.save_app_settings(support_tuning=st)
        show()
        try:
            changed = apply(wt.get(), mw)
            on = [n for n, k in (("launch %d km/h" % vals["launch"], "launch_on"), ("%d planes" % vals["count"], "count_on"), ("thrust x%g" % vals["thrust"], "thrust_on"), ("fuel x%g" % vals["fuel"], "fuel_on"), ("weightless", "light"),
                                 ("indestructible", "tough"), ("cannon", "cannon_on"), ("radar override", "radar_on"),
                                 ("radar tuning", "rtune"), ("missile warning", "maws"), ("helmet sight", "hmd"),
                                 ("weapon tuning", "wtune_on"), ("gun pods", "gpod_on"), ("AoA unlock", "aoa"),
                                 ("thrust vectoring", "tvc"), ("no bomb speed limit", "nolimit"),
                                 ("extra sensors", "extras_on"), ("gun ammo / flares", "ammo_on"))
                  if v[k].get()]
            miss = [n for n, k, x in (("pick a gun", "cannon_on", cannon), ("pick a radar", "radar_on", radar)) if v[k].get() and not x]
            status.set(("\u2713 Written: " + ", ".join(on) if on else ("\u2713 Back to the game's own files." if changed
                        else "\u2713 Nothing on - the support aircraft is stock.")) +
                       ("   (%s)" % ", ".join(miss) if miss else ""))
        except Exception as e:
            status.set("\u2717 Couldn't write it: %s" % e)

    def refresh(*_):
        r = sl.read_support(wt.get())
        S["air"] = r[3] if r else None
        if not r:
            head.set("No support aircraft - pick one in Ask3lad's app (ground test drive) and press Apply there")
            S["e"] = None
            return
        import air_battle
        name = air_battle.DATA.get("aircraft", {}).get(S["air"], {}).get("name", S["air"])
        text = strip(r[1])
        _, ref = fm_of(text)
        S["e"] = table().get((ref or "").lower())
        lines = text.split("\n")
        st_ = stacks(lines)
        i = own_radar(lines, st_)
        S["radar"] = BLK.match(lines[i]).group(2) if i is not None else None
        S["guns"] = len(own_guns(lines, st_))
        S["mach"] = sum(1 for l in lines if MACH.match(l))
        S["gun_stock"], S["cm_stock"] = ammo_blocks(text)  # 9 Dec: [(line, stock rounds)] of own guns / launchers
        S["carried"] = carried(wt.get(), mw, text, S["air"])
        try:
            S["load"] = sl.loadout_mass(mw, text, S["air"])
        except Exception:
            S["load"] = 0
        found, _, fst = pylon_weapons(wt.get(), text)
        S["ammo"] = {}
        for i, g, s in found:  # each pod's stock rounds (its Weapon block's bullets line)
            for j in range(i, min(i + 30, len(lines))):
                m = re.match(r"\s*bullets:i\s*=\s*(\d+)", lines[j])
                if fst[j] != s:
                    break
                if m:
                    S["ammo"].setdefault(g, int(m.group(1)))
        head.set("Support aircraft: %s%s" % (name, "" if S["e"] else "  (its flight model isn't in the Map Writer's data)"))
        st = settings(mw, S["air"])
        S["loading"] = True
        for k in v:
            v[k].set(bool(st[k]))
        for k in num_v:
            num_v[k].set(st[k])
        for k, blocks in (("gun_ammo", S["gun_stock"]), ("cm_count", S["cm_stock"])):  # nothing set yet: the stock
            if not st[k] and blocks:
                num_v[k].set(blocks[0][1])
        stock = lambda b: " / ".join("%d" % n for n in sorted({n for _, n in b})) if b else "none"
        note["ammo"].set("Stock: gun rounds %s; flares/chaff per launcher %s." % (stock(S["gun_stock"]), stock(S["cm_stock"])))
        for k in names:
            names[k].set(st[k])
        S["wtune"], S["gtune"] = dict(st.get("wtune") or {}), dict(st.get("gtune") or {})
        S["extras"] = list(st.get("extras") or [])
        S["show_extras"]()
        S["fill_wt"]()
        S["fill_gp"]()
        try:
            apply(wt.get(), mw)
        except Exception:
            pass
        if st["cannon"]:
            names["cannon_name"].set(gun_label(mw, st["cannon"], st["cannon_name"]))
        S["loading"] = False
        show()

    parent.bind("<Map>", lambda e: refresh() if e.widget is parent else None)  # the aircraft may have changed in his app
    refresh()
    return refresh
