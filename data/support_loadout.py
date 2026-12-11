"""Support Aircraft tab: a station-by-station loadout editor for the aircraft you call in as ground support.

The aircraft and its starting loadout are the ones picked in Ask3lad's app (he writes a copy of the aircraft to
ask3lad_ground_support.blk and points its "default" weapon preset at the loadout you chose). Here every station
can be changed - to another of the aircraft's own options, or (Override) to any weapon of any aircraft, e.g.
Kh-59s on an F/A-18. How it's written: an overridden station gets one extra option in the aircraft file (the
weapon on that station's own mounting point), and the default preset points at our own small preset file.
Every line we add ends with MARK, so it comes out again cleanly; an Apply in his app resets it (skins.check_reset).
Only aircraft with weapon stations (the modern "slots" kind) can be edited."""
import json, os, re
import tkinter as tk
from tkinter import ttk
import weapon_help as wh

MARK = "// NDX-support"
WAS = "//NDX-was "  # a line of the aircraft's own we switched off (put back by strip)
LF = "// LoadoutFixer"  # the Loadout Fixer's gear we add for overridden weapons (camera, laser, Kh-59 datalink...)
GEAR = {"laser", "camera", "pod", "apk9", "aim"}  # 9 Dec: + bomb / rocket aiming
SUPPORT_REL = os.path.join("content", "pkg_local", "gameData", "flightModels", "ask3lad_ground_support.blk")
PRESET_REL = os.path.join("content", "pkg_local", "gameData", "flightModels", "weaponPresets", "ndx_support_custom.blk")
PRESET_REF = "gameData/FlightModels/weaponPresets/ndx_support_custom.blk"
EMPTY, NONE_W = "(empty)", "(pick a weapon)"
GUNS = ("additional gun", "cannon", "machine gun")
KINDS = ("bombs", "rockets", "aam", "guided bombs", "atgm", "torpedoes", "fuel tanks", "targetingPod", "boosters") + GUNS
_db = {}
STATS = {}  # weapon_stats.json, filled by database() (entry() reads guidance from it)
BOMB_MISSILES = set()  # names of guided bombs the game fires with the missile key (database() fills it)


TYPES = {"aam": "Air-to-Air Missile", "atgm": "Air-to-Ground Missile", "bombs": "Bomb", "guided bombs": "Guided Bomb",
         "rockets": "Rockets", "torpedoes": "Torpedo", "additional gun": "Gun Pod", "cannon": "Gun Pod",
         "machine gun": "Gun Pod", "fuel tanks": "Fuel Tank", "targetingPod": "Targeting Pod", "boosters": "Booster"}
TYPE_LIST = ["All Types", "Air-to-Air Missile", "Air-to-Ground Missile", "Anti-Ship Missile", "Anti-Radiation Missile", "Bomb", "Guided Bomb", "Rockets", "Torpedo", "Naval Mine",
             "Gun Pod", "Fuel Tank", "Targeting Pod", "Booster", "Nuclear Bomb", "Ground SAM"]
NATION = {"usa": "USA", "germany": "Germany", "ussr": "USSR", "britain": "Great Britain", "japan": "Japan",
          "china": "China", "italy": "Italy", "france": "France", "sweden": "Sweden", "israel": "Israel"}


# ---- the weapon list's extra filters and its sorts (11 Dec, Dani: modular, easy to add to) --------------------------
# To add one, add a line to FILTERS or SORTS - the dropdowns and the list follow by themselves.
def stat(e):
    """Ask3lad's stats (weapon_stats.json) of a list row's weapon; {} for a row without a weapon file."""
    return _db.get("stats", {}).get(e["w"][0][0].lower(), {}) if e.get("w") else {}


GUIDE = {"ir": "Infrared (IR)", "tv": "TV camera", "salh": "Laser (SALH)", "saclos": "Crosshair-guided (SACLOS)",
         "arh": "Active radar (ARH)", "sarh": "Semi-active radar (SARH)", "prh": "Anti-radiation (PRH)",
         "gnss": "GPS / inertial (GNSS)"}
NO_GUIDE = ("Gun Pod", "Fuel Tank", "Targeting Pod", "Booster")  # "Unguided" would mean nothing for these
FEATURES = (("Fire and forget", lambda s: s.get("guidance") in ("ir", "tv", "arh", "prh", "gnss")),
            ("All-aspect", lambda s: s.get("aspect") == "all"), ("IRCCM (flare resistant)", lambda s: s.get("irccm")),
            ("Datalink", lambda s: s.get("datalink")), ("Inertial midcourse", lambda s: s.get("inertial")),
            ("Proximity fuse", lambda s: s.get("proximity")))
MASS, RANGE = (100, 250, 500, 1000, 2000), (5, 10, 20, 50, 100)  # the steps of the mass (kg) and range (km) classes


def guide(e):
    g = stat(e).get("guidance")
    return GUIDE.get(g, str(g).upper()) if g else "" if e["type"] in NO_GUIDE else "Unguided"


def bands(steps, unit):
    """(100, 250), "kg" -> ["Under 100 kg", "100 - 250 kg", "Over 250 kg"]"""
    return (["Under %g %s" % (steps[0], unit)] + ["%g - %g %s" % (a, b, unit) for a, b in zip(steps, steps[1:])]
            + ["Over %g %s" % (steps[-1], unit)])


def band(v, steps, unit):
    """The class a value falls in ("" if there is no value)."""
    return bands(steps, unit)[sum(v >= s for s in steps)] if v else ""


# (the dropdown's "everything" entry, its other entries, row -> the entry it belongs to: a text, a list of texts, or "")
FILTERS = [
    ("All Guidance", list(GUIDE.values()) + ["Unguided"], guide),
    ("All Features", [n for n, _ in FEATURES], lambda e: [n for n, has in FEATURES if has(stat(e))]),
    ("Any Mass", bands(MASS, "kg"), lambda e: band(e["mass"], MASS, "kg")),
    ("Any Launch Range", bands(RANGE, "km"), lambda e: band(stat(e).get("range", 0) / 1000.0, RANGE, "km")),
]
# (label, row -> value to sort on (None: Ask3lad's own order), biggest first?). Rows without the value go last.
SORTS = [
    ("Sort: Default", None, False),
    ("Sort: Name", lambda e: e["name"].lower(), False),
    ("Sort: Mass (light first)", lambda e: e["mass"], False),
    ("Sort: Mass (heavy first)", lambda e: e["mass"], True),
    ("Sort: Nation", lambda e: e.get("nation", ""), False),
    ("Sort: Type", lambda e: e["type"], False),
    ("Sort: Guidance", guide, False),
    ("Sort: Launch range (long first)", lambda e: stat(e).get("range"), True),
    ("Sort: Lock range (long first)", lambda e: stat(e).get("lock"), True),
    ("Sort: Speed (fast first)", lambda e: stat(e).get("mach"), True),
    ("Sort: Max G (high first)", lambda e: stat(e).get("maxG"), True),
    ("Sort: Guidance time (long first)", lambda e: stat(e).get("time"), True),
    ("Sort: Explosive, TNT eq. (big first)", lambda e: (stat(e).get("explosive") or {}).get("tnt"), True),
    ("Sort: Caliber (large first)", lambda e: stat(e).get("caliber"), True),
]


def passes(e, picks):
    """Does the row pass every FILTERS dropdown? picks: what each one shows, in FILTERS order."""
    for (everything, _, of), v in zip(FILTERS, picks):
        got = of(e) if v != everything else v
        if v not in (got if isinstance(got, (list, tuple)) else (got,)):
            return False
    return True


def arrange(items, label):
    """[(key, row)] in the picked order; same value -> by name; rows without the value at the end."""
    of, rev = next((k, r) for n, k, r in SORTS if n == label)
    if not of:
        return items
    items = sorted(items, key=lambda i: i[1]["name"].lower())
    have = [i for i in items if of(i[1])]  # no value: None, "" or 0 (a row with no mass)
    return sorted(have, key=lambda i: of(i[1]), reverse=rev) + [i for i in items if not of(i[1])]


def entry(o, nation="", flag=""):
    """One list row for a pylon option of Ask3lad's database. w: [(blk, count, trigger, rounds for a gun)]."""
    # for a gun Ask3lad's "count" is its rounds: one gun with that many bullets
    w = [(x["blk"], 1, "additional gun", int(x.get("count", 1))) if str(x.get("trigger", "")).startswith("gunner") else
         (x["blk"], 1, x["trigger"], int(x.get("count", 1))) if x.get("trigger") in GUNS else
         (x["blk"], int(x.get("count", 1)), x.get("trigger", ""), 0) for x in o.get("weapons") or []]
    t = TYPES.get(w[0][2], w[0][2].capitalize()) if w else ""
    if t == "Air-to-Ground Missile" and ("/bombguns/" in w[0][0].lower() or
                                         re.sub(r"\s*\u00d7.*$", "", o["name"]) in BOMB_MISSILES):
        # 28 Nov (Dani): the game files these as bombs fired with the missile key - AGM-130 (its motor rarely
        # fires), AASM Hammer, PGM-500 / 2000, also on racks (AASM 250 x2): guided bombs. Label only.
        t = "Guided Bomb"
    if t == "Air-to-Ground Missile":  # radar homing = anti-ship (Kh-35, Harpoon...), passive = anti-radar
        t = {"arh": "Anti-Ship Missile", "prh": "Anti-Radiation Missile"}.get(STATS.get(w[0][0].lower(), {}).get("guidance"), t)
    if t == "Bomb" and "/mines/" in w[0][0].lower():  # 28 Nov: naval mines (Mk 13 Mod 0) aren't bombs
        t = "Naval Mine"
    if t == "Bomb" and ("\u2622" in o["name"] or any("nuke" in x[0].lower() or "nuclear" in x[0].lower() for x in w)):
        t = "Nuclear Bomb"
    return dict(name=o["name"].replace("\u2622", "").strip(), icon=o.get("icon") or "", mass=o.get("mass") or 0, w=w,
                type=t, nation=NATION.get(nation, nation.capitalize()), flag=flag or nation, origin=nation)


def database(mw):
    """Ask3lad's database: {id: aircraft}, the weapon catalogue {label: row}, weapon stats, the icons folder."""
    if not _db:
        import ammo_overlay
        d = ammo_overlay.ask3lad_db(mw)
        if not d:
            raise RuntimeError("Ask3lad's app folder wasn't found next to this program's folder - "
                               "use Find Ask3lad's App... to pick it")
        with open(os.path.join(d, "air.json"), encoding="utf-8") as f:
            veh = {v["id"]: v for v in json.load(f)["vehicles"]}
        try:
            with open(os.path.join(d, "weapon_stats.json"), encoding="utf-8") as f:
                stats = json.load(f).get("weapons", {})
        except (OSError, ValueError):
            stats = {}
        STATS.update(stats)
        cat = {}
        try:  # helicopters' station weapons too (Vikhr, 2A42 pods...): the override list = Ask3lad's
            with open(os.path.join(d, "heli.json"), encoding="utf-8") as f:
                heli = json.load(f)["vehicles"]
        except (OSError, ValueError):
            heli = []
        for v in heli:  # a support helicopter is looked up here too (Ask3lad's app offers them for ground support)
            veh.setdefault(v["id"], v)
        for v in list(veh.values()) + heli:  # guided bombs filed under the missile key (see entry())
            for p in v.get("pylons", []):
                for o in p.get("options", []):
                    w0 = (o.get("weapons") or [{}])[0]
                    if w0.get("trigger") == "atgm" and "/bombguns/" in w0.get("blk", "").lower():
                        BOMB_MISSILES.add(o["name"])
        for v in list(veh.values()) + heli:
            for p in v.get("pylons", []) if v.get("loadoutKind") == "slots" else []:
                for o in [] if p.get("fixed") else p.get("options", []):
                    e = entry(o, v.get("nation", ""), v.get("flag", ""))
                    w = e["w"]
                    if not w or any(t not in KINDS or "dummy" in b for b, _, t, _ in w):
                        continue
                    cat.setdefault("%s  [%s]" % (o["name"], w[0][0].rsplit("/", 1)[-1][:-4]), e)
        try:  # ground SAM launchers (Ask3lad's "Ground SAM"): a ground vehicle's missile gun, fired as an AAM
            with open(os.path.join(d, "ground.json"), encoding="utf-8") as f:
                ground = json.load(f)["vehicles"]
        except (OSError, ValueError):
            ground = []
        for v in ground:
            sams = [a for a in v.get("ammo", []) if a.get("type") == "SAM"]
            for w in v.get("weapons", []):
                blk = w.get("blk", "")
                stem = blk.rsplit("/", 1)[-1].lower()
                mine = [a for a in sams if a["id"].split("_")[0] == stem.split("_")[0]] or \
                    (sams if len(v.get("weapons", [])) == 1 else [])
                if not mine:
                    continue
                n = max(list((v.get("ammoLimits") or {}).values()) + [4])
                e = dict(name=" / ".join(dict.fromkeys(a["name"] for a in mine)), icon=mine[0].get("icon", ""),
                         mass=(stats.get(blk.lower()) or {}).get("mass", 0), w=[(blk, 1, "aam", n)], type="Ground SAM",
                         nation=NATION.get(v.get("nation", ""), v.get("nation", "").capitalize()),
                         flag=v.get("flag") or v.get("nation", ""), origin=v.get("nation", ""))
                cat.setdefault("%s  [%s]" % (e["name"], stem[:-4]), e)
        have = {b.lower() for e in cat.values() for b, _, _, _ in e["w"]}
        try:  # nuclear bombs of older aircraft: not in Ask3lad's station data (from the game files, see make_nukes.py)
            import air_battle
            nukes = air_battle.DATA.get("nukes", [])
        except Exception:
            nukes = []
        for n in nukes:
            if n["blk"].lower() not in have:
                cat["%s  [%s]" % (n["name"], n["blk"].rsplit("/", 1)[-1][:-4])] = dict(
                    name=n["name"], icon="bombs_heavy_middle_nuke", mass=n["mass"], w=[(n["blk"], 1, "bombs", 0)],
                    type="Nuclear Bomb", nation=NATION.get(n["nation"], n["nation"].capitalize()), flag=n["nation"], origin=n["nation"])
        _db.update(veh=veh, cat=dict(sorted(cat.items(), key=lambda kv: kv[0].lower())), stats=stats,
                   icons=os.path.join(d, "icons"))
    return _db["veh"], _db["cat"]


def read_support(wt, raw=False):
    """-> (path, text with \\n line ends, uses CRLF, aircraft id) or None if Ask3lad wrote no support aircraft.
    Without the Support Tuning tab's changes (its own flight model, light weapon copies), so the loadout and the
    Loadout Fixer gear see the aircraft's real files; raw=True: as it is on disk (for that tab itself)."""
    p = os.path.join(wt, SUPPORT_REL)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace", newline="") as f:
        raw_text = f.read()
    m = re.match(r"// Ask3lad Test Drive 3\.0 ground support aircraft: (\S+)", raw_text)
    if not m:
        return None
    text = raw_text.replace("\r\n", "\n")
    if not raw:
        try:
            import support_tuning
            text = support_tuning.strip(text)
        except ImportError:
            pass
    return p, text, "\r\n" in raw_text, m.group(1)


def strip(text):
    """The aircraft file without our changes."""
    out = []
    for line in text.split("\n"):
        if line.rstrip().endswith(MARK) or LF in line:
            continue
        if line.startswith(WAS):
            line = line[len(WAS):]
        m = re.match(r'^(\s*blk:t = )"[^"]*"\s*%s was: (.*)$' % re.escape(MARK), line)
        out.append('%s"%s"' % (m.group(1), m.group(2)) if m else line)
    return "\n".join(out)


def stations(text):
    """{station number: (end of its block in text, [its option names], {option: [emitters]}, {option: ShowNodes text})}."""
    out = {}
    m = re.search(r"(?m)^WeaponSlots \{\n", text)
    if not m:
        return out
    for s in re.finditer(r"(?ms)^\tWeaponSlot \{\n(.*?)^\t\}\n", text[m.end():]):
        idx = re.search(r"index:i = (\d+)", s.group(1))
        if not idx:
            continue
        names, emit, show = [], {}, {}
        for p in re.finditer(r"(?ms)^\t\tWeaponPreset \{\n(.*?)^\t\t\}\n", s.group(1)):
            n = re.search(r'name:t = "([^"]+)"', p.group(1))
            if not n:
                continue
            names.append(n.group(1))
            emit[n.group(1)] = list(dict.fromkeys(re.findall(r'emitter:t = "([^"]+)"', p.group(1))))
            sn = re.search(r"(?ms)^\t\t\tShowNodes \{\n.*?^\t\t\t\}\n", p.group(1))
            show[n.group(1)] = sn.group(0) if sn else ""
        out[int(idx.group(1))] = (m.end() + s.end() - len("\t}\n"), names, emit, show)
    return out


def needed(text, n, option):
    """7 Dec (Dani): what an option of station n carries that the aircraft itself is wired to - a KEY pod: one of
    the aircraft's own sensors works through it (externalSensorIndex; the F-16CM's AN/ASQ-213 and its ESM - a
    Kh-59M there left the sensor without its pod: 'Sensors damaged' notices). '' = nothing, it can be replaced.
    Optional pods the game lets you leave off (a Sniper targeting pod) aren't key: the Loadout Fixer gives a
    weapon the camera / designator it needs."""
    slot = re.search(r"(?ms)^\tWeaponSlot \{\n\t\tindex:i = %d\n.*?^\t\}\n" % n, text)
    pre = slot and re.search(r'(?ms)^\t\tWeaponPreset \{\n(?:(?!^\t\t\}).)*?name:t = "%s"\n.*?^\t\t\}\n' % re.escape(option),
                             slot.group(0))
    if not pre:
        return ""
    body = "\n".join(ln.split("//")[0] for ln in pre.group(0).split("\n"))
    ext = re.findall(r"externalSensorIndex:i = (\d+)", body)
    if not ext:
        return ""
    def nice(s_):  # a sensor file's name as the game shows it
        try:
            import weapon_help
            return (weapon_help.des()["sensors"].get(s_.lower()) or {}).get("n", s_)
        except Exception:
            return s_
    top_ = re.findall(r'gamedata/sensors/([^"/]+?)\.blk', (re.search(r"(?ms)^sensors \{\n.*?^\}\n", text) or [""])[0], re.I)
    names = [nice(top_[int(i)]) for i in ext if int(i) < len(top_)]
    return "the aircraft's %s sensor works through it" % (" / ".join(names) or "own")


def base_for(text, st, n, own):
    """The station option an overriding weapon takes the place of: your pick there, or another of its options if
    that one carries something the aircraft needs (needed()). None: every option does - nothing can go there."""
    names = st.get(n, (0, []))[1]
    for o in ([own] if own in names else []) + names:
        if not needed(text, n, o):
            return o
    return None


def ask3lad_loadout(text, veh):
    """What Ask3lad's app picked: {station: option}, from the first preset of the aircraft file. His database names
    a preset by its NAME; the file it points at can be called something else (F7F-3: preset "f7f3_early_default",
    file f7f3_default.blk - that showed as "?" until 11 Dec), so the name is tried first, then the file's name."""
    m = re.search(r'(?ms)^weapon_presets \{\n\tpreset \{\n\t\tname:t = "([^"]*)"\n\t\tblk:t = "([^"]+)"', strip(text))
    for want in ((m.group(1).lower(), m.group(2).rsplit("/", 1)[-1][:-4].lower()) if m else ()):
        for p in veh.get("presets", []):
            if p["id"].lower() == want:
                return {int(k): v for k, v in (p.get("slots") or {}).items()}, p.get("label", want)
    return {}, "?"


def loadout_mass(mw, text, air):
    """kg on the support aircraft's stations - the options picked in Ask3lad's app, or the Support Aircraft tab's
    changes (as its 'loadout N kg' line counts it). None if the aircraft has no stations (fixed loadouts)."""
    veh, cat = database(mw)
    v = veh.get(air) or {}
    st = stations(strip(text))
    if v.get("loadoutKind") != "slots" or not st:
        return None
    picked = ask3lad_loadout(text, v)[0]
    saved = mw.load_app_settings().get("support_loadout", {}).get(air, {})
    total = 0.0
    for p in v.get("pylons", []):
        n = p["index"]
        if n not in st:
            continue
        s = saved.get(str(n)) or {"own": picked.get(n, "")}
        if s.get("ovr") and s.get("weapon") in cat:
            total += cat[s["weapon"]]["mass"] or 0
        else:
            total += next((o.get("mass") or 0 for o in p.get("options", []) if o["id"] == s.get("own")), 0)
    return total


WRAP_DIR = "gameData/Weapons/ndx_support"


def retune(wt, mw):
    """The Support Tuning tab's changes back on (writing the loadout drops them; Weightless follows its weight)."""
    try:
        import support_tuning
        support_tuning.apply(wt, mw)
    except Exception:
        pass


def wrap(blk):
    """Our own small weapon file that includes the game's one - the way Ask3lad's own override and the Loadout
    Fixer point at weapons (a mod file pointing straight at a game weapon left the pylons empty, 15 Nov)."""
    return "%s/%s" % (WRAP_DIR, blk.replace("\\", "/").rsplit("/", 1)[-1])


def wrap_text(blk):
    rel = blk.replace("\\", "/")
    rel = "gamedata/" + rel.split("/", 1)[1] if rel.lower().startswith("gamedata/") else rel
    return '// NDX Map Writer: support aircraft weapon\ninclude "#/develop/gameBase/%s"\n' % rel


def build(text, state, cat):
    """-> (the aircraft file with this loadout, our preset file). state: {station: {"own", "ovr", "weapon"}}."""
    text = strip(text)
    st = stations(text)
    preset, adds, swaps = [], [], []
    for n in sorted(st):
        s = state.get(str(n)) or {}
        end, names, emit, show = st[n]
        own = s.get("own") if s.get("own") in names else ""
        if str(n) not in state and names:
            # a fixed station the tab doesn't show (the gun, slot 0): our preset file replaces the whole loadout, so
            # it must be listed or it isn't loaded - and the Loadout Fixer's camera turret sits on it
            own = names[0]
        w = cat.get(s.get("weapon")) if s.get("ovr") else None
        base = base_for(text, st, n, own) if w else None
        if w and base is None:
            w = None  # a pod the aircraft needs (needed()) - the tab says so; never swapped out
        if w:
            # hang it where a real weapon of this station hangs, not on a special 'emtr_' point (flare dispensers,
            # exhaust...): those face odd ways - the MiG-23ML's 'ltc' one faces straight down, so a Kh-59 hung nose-down.
            # (gun muzzles - 'flareN' - face forward and are fine)
            ok = lambda es: [e for e in es if not e.lower().startswith("emtr")]
            ems = ok(emit.get(base, [])) or next((ok(emit[nm]) for nm in names if ok(emit[nm])), None) \
                or emit.get(base) or [e for nm in names for e in emit[nm]]
            if not ems:
                continue  # a station without a mounting point: can't hang anything there
            # like Ask3lad's own override: the station's own option keeps its name (the game only uses option names
            # it knows - a new "ndx_s1" option left the pylons empty, 15 Nov); only its weapons are swapped
            rows, k = [], 0
            for blk, count, trig, rounds in w:
                for _ in range(count):
                    rows += ["\t\t\tWeapon {", '\t\t\t\ttrigger:t = "%s"' % trig, '\t\t\t\tblk:t = "%s"' % wrap(blk),
                             '\t\t\t\temitter:t = "%s"' % ems[k % len(ems)], "\t\t\t\texternal:b = true"] + \
                        (['\t\t\t\tbullets:i = %d' % (rounds // count)] if rounds else
                         # a single missile / bomb needs its one round spelt out, as the game's own presets do
                         (["\t\t\t\tbullets:i = 1"] if "/containers/" not in blk.lower() else []) +
                         ["\t\t\t\tseparate:b = true"]) + ["\t\t\t}"]
                    k += 1
            swaps.append((n, base, "".join("%s  %s\n" % (r, MARK) for r in rows)))
            own = base
        if own:
            preset.append('Weapon {\n\tslot:i = %d\n\tpreset:t = "%s"\n}\n' % (n, own))
    for n, base, block in swaps:
        slot = re.search(r"(?ms)^\tWeaponSlot \{\n\t\tindex:i = %d\n.*?^\t\}\n" % n, text)
        pre = slot and re.search(r'(?ms)^\t\tWeaponPreset \{\n(?:(?!^\t\t\}).)*?name:t = "%s"\n.*?^\t\t\}\n' % re.escape(base),
                                 text[slot.start():slot.end()])
        if not pre:
            continue
        a_, b_ = slot.start() + pre.start(), slot.start() + pre.end()
        body = text[a_:b_]
        # switch off its own Weapon blocks (any indent), keep the rest (name, ShowNodes...)
        lines, out_, inw = body.split("\n"), [], 0
        for ln in lines:
            st_ = ln.strip()
            if inw or st_ == "Weapon {":
                inw += st_.count("{") - st_.count("}")
                out_.append(WAS + ln)
                continue
            out_.append(ln)
        body = "\n".join(out_)
        cut = body.rstrip("\n").rfind("\n") + 1  # before the preset's closing brace
        text = text[:a_] + body[:cut] + block + body[cut:] + text[b_:]
    m = re.search(r'(?ms)^weapon_presets \{\n\tpreset \{\n\t\tname:t = "[^"]*"\n(\t\tblk:t = )"([^"]+)"', text)
    if not m:
        raise RuntimeError("the aircraft file has no default weapon preset")
    text = text[:m.start(1)] + '%s"%s"  %s was: %s' % (m.group(1), PRESET_REF, MARK, m.group(2)) + text[m.end():]
    return text, "".join(preset)


def gear(wt, text, preset, extra=()):
    """The Loadout Fixer's parts for the weapons now on the support aircraft: a TV/IR weapon only locks on a target
    when the aircraft has a camera view for it, laser ones need a designator, the Kh-59 its APK-9 datalink.
    extra: donors of Support Tuning guidance swaps (their gear too, 8 Dec). -> (text, report lines)."""
    import loadout_fixer as lf
    fm = re.search(r'(?m)^fmFile:t = "([^"]+)"', text)
    new, report, _ = lf.plan(wt, text, GEAR, fm.group(1) if fm else None, lf.loaded_presets(preset), extra)
    new = "\n".join(ln for ln in new.split("\n") if not ln.startswith(LF + " applied"))  # no timestamp: same text, no rewrite
    if lf.strip(new) != text or new.count("{") != new.count("}"):
        raise RuntimeError("Loadout Fixer gear: internal check failed - left out")
    return new, [r for r in report if "views.json was made" not in r]  # (it can't see the game version here)


LAST_GEAR = []  # what gear() said on the last apply, for the tab


def apply(wt, mw):
    """Write the remembered loadout of the current support aircraft (or take ours out if there's none).
    Returns True if a file changed."""
    r = read_support(wt)
    if not r:
        return False
    path, text, crlf, air = r
    state = mw.load_app_settings().get("support_loadout", {}).get(air)
    try:  # 8 Dec: a weapon whose guidance Support Tuning swapped needs its donor's gear (laser designator...)
        extra = __import__("support_tuning").swap_donors(mw, air)
    except Exception:
        extra = []
    if state:
        cat = {k: e["w"] for k, e in database(mw)[1].items()}
        new, preset = build(text, state, cat)
        if any(s_.get("ovr") for s_ in state.values()) or extra:
            try:
                new, LAST_GEAR[:] = gear(wt, new, preset, extra)
            except Exception as e:  # never lose the loadout over the extras
                LAST_GEAR[:] = ["! Loadout Fixer gear not added: %s" % e]
        for s_ in state.values():  # the small weapon files the loadout points at
            for blk, _, _, _ in (cat.get(s_.get("weapon")) or []) if s_.get("ovr") else []:
                wp = os.path.join(wt, "content", "pkg_local", *wrap(blk).split("/"))
                if not os.path.isfile(wp) or open(wp, encoding="utf-8").read() != wrap_text(blk):
                    os.makedirs(os.path.dirname(wp), exist_ok=True)
                    mw.write_atomic(wp, wrap_text(blk))
        pp = os.path.join(wt, PRESET_REL)
        old = open(pp, encoding="utf-8").read() if os.path.isfile(pp) else None
        if preset != old:
            os.makedirs(os.path.dirname(pp), exist_ok=True)
            mw.write_atomic(pp, preset)
    else:
        new = strip(text)
        if extra:  # no loadout of ours, but a swapped guidance: just the gear
            try:
                new, LAST_GEAR[:] = gear(wt, new, None, extra)
            except Exception as e:
                LAST_GEAR[:] = ["! Loadout Fixer gear not added: %s" % e]
    if new == text or new.count("{") != new.count("}"):
        return False
    mw.write_atomic(path, new.replace("\n", "\r\n") if crlf else new)
    return True


# dark, like Ask3lad's editor: the game's weapon pictures are light-coloured and made for a dark background
from theme import BG, CARD, LINE, FG, DIM, BLUE, ORANGE, HOVER, SEL  # the Map Writer's colours (26 Nov: one palette)
TIP, FAINT, OK, BAD = "#0e0f11", "#5c5f66", "#4ade80", "#ff6b6b"
W = 70  # one station card in the strip, with its gap
_img = {}


def rrect(c, x1, y1, x2, y2, r=8, **k):
    """A rounded rectangle on a canvas."""
    p = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r,
         x1, y1 + r, x1, y1]
    return c.create_polygon(p, smooth=True, **k)
FLAGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flags")


def flag(name):
    """A small flag (data\\flags, made from Ask3lad's country pictures), None if there's none."""
    if ("flag", name) not in _img:
        p = os.path.join(FLAGS, (name or "") + ".png")
        try:
            _img[("flag", name)] = tk.PhotoImage(file=p) if os.path.isfile(p) else None
        except tk.TclError:
            _img[("flag", name)] = None
    return _img[("flag", name)]


def icon(name, h):
    """A weapon picture from Ask3lad's icons folder, h pixels high (None if there's none)."""
    if (name, h) not in _img:
        img = None
        try:
            import base64, io
            from PIL import Image
            im = Image.open(os.path.join(_db["icons"], name + ".png")).convert("RGBA")
            im = im.crop(im.getbbox() or (0, 0) + im.size)
            im.thumbnail((h * 2, h), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            img = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
        except Exception:
            pass
        _img[(name, h)] = img
    return _img[(name, h)]


def facts(e):
    """The hover card's rows for a weapon: [(label, value)]."""
    s = _db.get("stats", {}).get(e["w"][0][0].lower(), {}) if e.get("w") else {}
    km = lambda m: "%g km" % round(m / 1000.0, 1)
    ex = s.get("explosive") or {}
    rows = [("Guidance", str(s.get("guidance", "")).upper()), ("Aspect", str(s.get("aspect", "")).capitalize()),
            ("IRCCM", "Yes" if s.get("irccm") else ""), ("Lock range", km(s["lock"]) if s.get("lock") else ""),
            ("Lock rear", km(s["lockRear"]) if s.get("lockRear") else ""),
            ("Lock all aspect", km(s["lockAll"]) if s.get("lockAll") else ""),
            ("Max speed", "Mach %g" % s["mach"] if s.get("mach") else ""),
            ("Launch range", km(s["range"]) if s.get("range") else ""), ("Max G", "%g G" % s["maxG"] if s.get("maxG") else ""),
            ("Guidance time", "%g s" % s["time"] if s.get("time") else ""),
            ("Proximity fuse", "%g m" % s["proximity"] if s.get("proximity") else ""),
            ("Datalink", "Yes" if s.get("datalink") else ""), ("Midcourse", "Inertial" if s.get("inertial") else ""),
            ("Seeker bands", str(s.get("bands", ""))), ("Mass (each)", "%g kg" % s["mass"] if s.get("mass") else ""),
            ("Caliber", "%g mm" % s["caliber"] if s.get("caliber") else ""),
            ("Explosive", str(ex.get("type", "")).upper().replace("_", "-")),
            ("Explosive mass", "%g kg" % ex["kg"] if ex.get("kg") else ""), ("TNT equivalent", "%g kg" % ex["tnt"] if ex.get("tnt") else ""),
            ("On the pylon", "x%d" % s["count"] if s.get("count") else ""), ("Loaded mass", "%g kg" % e["mass"] if e.get("mass") else "")]
    return [(k, v) for k, v in rows if v]


def build_tab(parent, wt, mw):
    st_ = ttk.Style()
    parent.configure(style="NDX.TFrame")
    st_.configure("NDX.TFrame", background=BG)
    st_.configure("NDX.Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=30, borderwidth=0,
                  font=("Segoe UI", 9))
    st_.layout("NDX.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no outer border
    st_.configure("NDX.Treeview.Heading", background=CARD, foreground=DIM, relief="flat", borderwidth=0,
                  padding=(6, 6), font=("Segoe UI", 8, "bold"))
    st_.map("NDX.Treeview.Heading", background=[("active", CARD)], foreground=[("active", FG)])
    st_.map("NDX.Treeview", background=[("selected", SEL)], foreground=[("selected", "#6db3ff")])
    # slim scrollbar: just a thumb, no arrows
    st_.layout("NDX.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    st_.configure("NDX.Vertical.TScrollbar", background=LINE, troughcolor=CARD, bordercolor=CARD, lightcolor=LINE,
                  darkcolor=LINE, arrowsize=10, gripcount=0)
    st_.map("NDX.Vertical.TScrollbar", background=[("active", "#4a4d55")])
    lab = lambda m, **k: tk.Label(m, bg=k.pop("bg", BG), fg=k.pop("fg", FG), **k)

    def btn(m, t, c, primary=False):
        base, hov = (BLUE, "#4a9cff") if primary else (CARD, HOVER)
        b = tk.Button(m, text=t, command=c, bg=base, fg="white" if primary else FG, activebackground=hov,
                      activeforeground="white" if primary else FG, relief="flat", bd=0, padx=14, pady=5, cursor="hand2",
                      font=("Segoe UI", 9, "bold" if primary else "normal"), highlightthickness=0 if primary else 1,
                      highlightbackground=LINE)
        b.bind("<Enter>", lambda e: b.configure(bg=hov)); b.bind("<Leave>", lambda e: b.configure(bg=base))
        return b
    import theme  # 5 Dec: the same big tick boxes as the rest of the app (plain tk: image + selectimage)
    big = dict(image=theme.CHECK["off"], selectimage=theme.CHECK["on"], indicatoron=False, compound="left",
               relief="flat", offrelief="flat", overrelief="flat") if theme.CHECK else {}
    chk = lambda m, t, v, c, col=FG: tk.Checkbutton(m, text=t, variable=v, command=c, bg=m["bg"], fg=col,
                                                    selectcolor=m["bg"] if big else CARD, activebackground=m["bg"],
                                                    activeforeground=col, bd=0, highlightthickness=0, cursor="hand2",
                                                    font=("Segoe UI", 9), **big)
    S = {"air": None, "veh": None, "st": {}, "state": {}, "sel": None, "rows": {}, "picked": {}, "label": "", "hover": None,
         "order": [], "loaded": False}
    head, info, load, st_name = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar()
    ovr, all_on, find, kind, preset = tk.BooleanVar(), tk.BooleanVar(), tk.StringVar(), tk.StringVar(value="All Types"), tk.StringVar()
    nat, sort = tk.StringVar(value="All Nations"), tk.StringVar(value=SORTS[0][0])
    more = [tk.StringVar(value=f[0]) for f in FILTERS]

    top = tk.Frame(parent, bg=BG); top.pack(fill="x", padx=12, pady=(10, 0))
    titles = tk.Frame(top, bg=BG); titles.pack(side="left")
    lab(titles, textvariable=head, font=("Segoe UI", 14, "bold")).pack(anchor="w")

    def find_app():
        import ammo_overlay
        if ammo_overlay.pick_ask3lad(mw):
            finder.pack_forget(); refresh()
    finder = btn(titles, "Find Ask3lad's App...", find_app)  # shown only while his database can't be found (refresh())
    lab(titles, textvariable=load, fg=DIM, font=("Segoe UI", 9)).pack(anchor="w")
    lab(titles, text="Note: an Apply in Ask3lad's app wipes these changes - the aircraft goes back to stock and its "
        "loadout here is cleared.", fg=DIM, font=("Segoe UI", 9)).pack(anchor="w")
    btn(top, "Clear All Stations", lambda: clear(None)).pack(side="right")
    pre = ttk.Combobox(top, state="readonly", width=28, textvariable=preset); pre.pack(side="right", padx=8)
    lab(top, text="Preset", fg=DIM, font=("Segoe UI", 9)).pack(side="right")
    bay = tk.Canvas(parent, bg=BG, height=124, highlightthickness=0, cursor="hand2"); bay.pack(fill="x", padx=12, pady=(10, 4))
    box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE); box.pack(fill="x", padx=12, pady=(4, 8))
    accent = tk.Frame(box, bg=BLUE, width=3); accent.pack(side="left", fill="y")
    lab(box, textvariable=st_name, bg=CARD, font=("Segoe UI", 10, "bold"), width=11, anchor="w").pack(side="left", padx=(10, 0), pady=8)
    ovr_cb = chk(box, "Weapon Override  (any weapon of any aircraft)", ovr, lambda: set_ovr(), ORANGE); ovr_cb.pack(side="left", padx=8)
    chk(box, "Override on every station", all_on, lambda: set_all(), DIM).pack(side="right", padx=10)
    bar = tk.Frame(parent, bg=BG); bar.pack(fill="x", padx=12, pady=(0, 8))
    # search field: placeholder text and a clear (x) button inside; focus lights the border up
    sf = tk.Frame(bar, bg=CARD, highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE)
    sf.pack(side="left")
    ent = tk.Entry(sf, textvariable=find, bg=CARD, fg=FG, insertbackground=FG, relief="flat", bd=0, width=30,
                   highlightthickness=0, font=("Segoe UI", 9)); ent.pack(side="left", padx=(8, 0), ipady=6)
    hint = lab(sf, text="Search weapons…", bg=CARD, fg=FAINT, font=("Segoe UI", 9), cursor="xterm")
    x_btn = lab(sf, text="✕", bg=CARD, fg=DIM, font=("Segoe UI", 8), cursor="hand2", width=2)
    x_btn.pack(side="left", padx=(0, 4))
    hint.bind("<Button-1>", lambda e: ent.focus_set()); x_btn.bind("<Button-1>", lambda e: (find.set(""), ent.focus_set()))
    ent.bind("<FocusIn>", lambda e: sf.configure(highlightbackground=BLUE))
    ent.bind("<FocusOut>", lambda e: sf.configure(highlightbackground=LINE))

    def search_look(*_):
        if find.get():
            hint.place_forget(); x_btn.configure(fg=DIM)
        else:
            hint.place(x=8, rely=0.5, anchor="w"); x_btn.configure(fg=CARD)
    search_look()
    kinds = ttk.Combobox(bar, state="readonly", width=20, textvariable=kind, values=TYPE_LIST, height=len(TYPE_LIST))
    kinds.pack(side="left", padx=(10, 4), ipady=2)
    nats = ttk.Combobox(bar, state="readonly", width=13, textvariable=nat, values=["All Nations"] + sorted(NATION.values()),
                        height=len(NATION) + 1)
    nats.pack(side="left", padx=4, ipady=2)
    sorts = ttk.Combobox(bar, state="readonly", width=32, textvariable=sort, values=[s[0] for s in SORTS], height=len(SORTS))
    sorts.pack(side="left", padx=(4, 10), ipady=2)
    btn(bar, "Clear Station", lambda: clear(S["sel"])).pack(side="right")
    bar2 = tk.Frame(parent, bg=BG); bar2.pack(fill="x", padx=12, pady=(0, 8))  # one dropdown per FILTERS line
    lab(bar2, text="Filters", fg=DIM, font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
    boxes = [ttk.Combobox(bar2, state="readonly", width=max(len(x) for x in [f[0]] + f[1]) + 1, textvariable=v,
                          values=[f[0]] + f[1], height=len(f[1]) + 1) for f, v in zip(FILTERS, more)]
    for c_ in boxes:
        c_.pack(side="left", padx=4, ipady=2)

    def no_filters():
        kind.set("All Types"); nat.set("All Nations")
        for f, v in zip(FILTERS, more):
            v.set(f[0])
        fill()
    btn(bar2, "Clear Filters", no_filters).pack(side="left", padx=(10, 0))
    body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True, padx=12)
    # details panel: what the picked weapon is and how to use it ("?" badges explain the terms)
    side = tk.Frame(body, bg=CARD, width=330, highlightthickness=1, highlightbackground=LINE)
    side.pack(side="right", fill="y", padx=(10, 0)); side.pack_propagate(False)
    pc = tk.Canvas(side, bg=CARD, highlightthickness=0)
    psb = ttk.Scrollbar(side, command=pc.yview, style="NDX.Vertical.TScrollbar")
    pc.configure(yscrollcommand=psb.set); psb.pack(side="right", fill="y", padx=2, pady=4)
    pc.pack(side="left", fill="both", expand=True)
    inner = tk.Frame(pc, bg=CARD); pc.create_window(0, 0, window=inner, anchor="nw", width=310)
    inner.bind("<Configure>", lambda e: pc.configure(scrollregion=pc.bbox("all")))
    wheel = lambda ev: pc.yview_scroll(-1 if ev.delta > 0 else 1, "units")
    pc.bind("<MouseWheel>", wheel); inner.bind("<MouseWheel>", wheel)
    mid = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=LINE); mid.pack(side="left", fill="both", expand=True)
    tree = ttk.Treeview(mid, style="NDX.Treeview", columns=("type", "flags", "nation", "mass"), height=8, selectmode="browse")
    tree.heading("#0", text="  WEAPON", anchor="w"); tree.heading("type", text="TYPE", anchor="w"); tree.heading("mass", text="MASS  ", anchor="e")
    tree.heading("nation", text="CARRIED BY", anchor="w")
    tree.column("#0", width=310); tree.column("type", width=160); tree.column("flags", width=70, stretch=False); tree.column("nation", width=110); tree.column("mass", width=80, anchor="e")
    sb = ttk.Scrollbar(mid, command=tree.yview, style="NDX.Vertical.TScrollbar")
    tree.configure(yscrollcommand=lambda a, b: (sb.set(a, b), tree.after_idle(draw_flags)))
    tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2); sb.pack(side="left", fill="y", padx=2, pady=4)
    bot = tk.Frame(parent, bg=BG); bot.pack(fill="x", padx=12, pady=(6, 10))
    msg = lab(bot, textvariable=info, fg=DIM, font=("Segoe UI", 9)); msg.pack(side="right")

    def status(text, ok=True):  # ok: True green, False red, None grey
        info.set(text); msg.configure(fg={True: OK, False: BAD}.get(ok, DIM))

    tip = {"win": None, "key": None}

    def show_tip(e, x, y, key):
        if tip["key"] == key:
            return
        hide_tip()
        if not e:
            return
        tip["key"] = key
        w = tip["win"] = tk.Toplevel(parent)
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
        except tk.TclError:
            pass
        f = tk.Frame(w, bg=TIP, highlightthickness=1, highlightbackground=LINE); f.pack()
        lab(f, text=e["name"], bg=TIP, font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=(8, 0))
        lab(f, text=e["type"].upper(), bg=TIP, fg=DIM, font=("Segoe UI", 8)).grid(row=1, column=0, columnspan=4, sticky="w", padx=10, pady=(0, 6))
        rows_ = facts(e)
        for i, (k, v) in enumerate(rows_):
            c = tk.Frame(f, bg=CARD, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=2 + i // 3, column=i % 3, sticky="nsew", padx=3, pady=3)
            lab(c, text=v, bg=CARD, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=8, pady=(4, 0))
            lab(c, text=k, bg=CARD, fg=DIM, font=("Segoe UI", 8)).pack(anchor="w", padx=8, pady=(0, 4))
        if not rows_:
            lab(f, text="No details in Ask3lad's database.", bg=TIP, fg=DIM).grid(row=2, column=0, padx=10, pady=(0, 8))
        lab(f, text="Click it: how to use it is in the panel on the right.", bg=TIP, fg=FAINT, font=("Segoe UI", 8)).grid(
            row=3 + len(rows_) // 3, column=0, columnspan=4, sticky="w", padx=10, pady=(2, 8))
        w.update_idletasks()
        w.geometry("+%d+%d" % (min(x + 18, w.winfo_screenwidth() - w.winfo_reqwidth() - 8),
                               min(y + 18, w.winfo_screenheight() - w.winfo_reqheight() - 8)))

    def hide_tip(*_):
        if tip["win"]:
            tip["win"].destroy()
        tip.update(win=None, key=None)

    def own_rows(n):  # the station's own options: {option id: row}
        p = next((p for p in S["veh"].get("pylons", []) if p["index"] == n), {})
        return {o["id"]: entry(o, S["veh"].get("nation", ""), S["veh"].get("flag", "")) for o in p.get("options", [])
                if o["id"] in S["st"][n][1]}

    def now(n):  # what the station carries: (row or None, overridden?)
        s = S["state"].get(str(n), {})
        if s.get("ovr") and s.get("weapon") in S["cat"]:
            return S["cat"][s["weapon"]], True
        return own_rows(n).get(s.get("own")), False

    def draw():
        bay.delete("all")
        total = 0
        for i, n in enumerate(S["order"]):
            e, o = now(n)
            total += e["mass"] if e else 0
            x, sel = i * W, n == S["sel"]
            col = BLUE if sel else ORANGE if o else "#4a4d55" if n == S["hover"] else LINE
            rrect(bay, x + 2, 2, x + W - 6, 120, fill="#1e2836" if sel else HOVER if n == S["hover"] else CARD,
                  outline=col, width=2 if sel or o else 1)
            bay.create_text(x + 10, 13, text="%02d" % n, fill=BLUE if sel else DIM, anchor="w", font=("Consolas", 8, "bold"))
            if o:
                bay.create_text(x + W - 12, 13, text="OVR", fill=ORANGE, anchor="e", font=("Segoe UI", 6, "bold"))
            im = icon(e["icon"], 40) if e else None
            if im:
                bay.create_image(x + W // 2 - 2, 50, image=im)
            elif not e:
                bay.create_text(x + W // 2 - 2, 50, text="+", fill=LINE, font=("Segoe UI", 18))
            bay.create_text(x + W // 2 - 2, 97, text=e["name"] if e else "Empty", fill=FG if e else FAINT, width=W - 14,
                            justify="center", font=("Segoe UI", 7, "bold" if e else "normal"))
            if e and e["mass"]:
                bay.create_text(x + W // 2 - 2, 113, text="%d kg" % e["mass"], fill=DIM, font=("Segoe UI", 6))
            if n in S.get("locked", ()):  # a key pod: red outline + cross, the pod shows through
                rrect(bay, x + 2, 2, x + W - 6, 120, fill="", outline=BAD, width=2)
                bay.create_line(x + 12, 20, x + W - 16, 82, fill=BAD, width=2)  # over the pod, its name stays readable
                bay.create_line(x + W - 16, 20, x + 12, 82, fill=BAD, width=2)
        load.set("%s   ·   loadout %d kg%s" % (S["label"], total, "  (weight limits are not checked)" if total else ""))
        all_on.set(bool(S["order"]) and all(S["state"].get(str(n), {}).get("ovr_on") for n in S["order"]
                                            if n not in S.get("locked", ())))

    S["flags"], S["flag_lbls"] = {}, []

    def fill():
        tree.delete(*tree.get_children())
        S["rows"], S["flags"] = {}, {}
        n = S["sel"]
        if n is None:
            return
        s = S["state"].setdefault(str(n), {})
        st_name.set("Station %02d" % n)
        if n in S.get("locked", ()):  # a key pod: no override here at all (7 Dec, Dani)
            s["ovr_on"] = s["ovr"] = False
        ovr.set(bool(s.get("ovr_on")))
        ovr_cb.configure(state="disabled" if n in S.get("locked", ()) else "normal")
        if n in S.get("locked", ()):
            o_ = S["st"][n][1][0]
            status("Station %02d: no Weapon Override - %s." % (n, needed(S["text"], n, o_)), None)
        accent.configure(bg=ORANGE if s.get("ovr_on") else BLUE)
        src = S["cat"] if s.get("ovr_on") else own_rows(n)
        t, k, na, picks = find.get().lower().strip(), kind.get(), nat.get(), [v.get() for v in more]
        chosen = s.get("weapon") if s.get("ovr_on") else s.get("own")
        items = [(key, e) for key, e in src.items()
                 if not ((t and t not in e["name"].lower() and t not in key.lower()) or (k != "All Types" and e["type"] != k)
                         or (na != "All Nations" and e.get("nation") and e["nation"] != na)) and passes(e, picks)]
        items = arrange(items, sort.get())
        twice = {n for n in (e["name"] for _, e in items) if sum(1 for _, x in items if x["name"] == n) > 1} \
            if len(items) < 400 else set()
        for key, e in items:
            im = icon(e["icon"], 22)
            # same name twice (e.g. B61 in 3 yields): show the game's file name too
            iid = tree.insert("", "end", text="  " + (key if e["name"] in twice else e["name"]), values=(e["type"], "", e.get("nation", ""), "%d kg" % e["mass"]),
                              **({"image": im} if im else {}))
            S["rows"][iid] = key
            # tech tree nation's flag, then the operator's when it's another country (China / Pakistan)
            o, op = e.get("origin", ""), e.get("flag", "")
            same = op.startswith(o or "-") or (o == "ussr" and op.startswith("russia"))
            S["flags"][iid] = ([op] if same else [o, op]) if op else [o]  # same country: its era's flag only
            if key == chosen:
                tree.selection_set(iid); tree.see(iid)
        tree.after_idle(draw_flags)
        sel = tree.selection()
        show_info(row_entry(sel[0]) if sel else None)

    def draw_flags(*_):
        """Flags in their own column: little labels laid over the visible rows (a list row can hold
        only one picture, and that's the weapon's)."""
        for w in S["flag_lbls"]:
            w.place_forget()
        i = 0
        sel = tree.selection()
        for iid in tree.get_children():
            box = tree.bbox(iid, "flags")
            if not box:
                continue
            for k, name in enumerate(S["flags"].get(iid, [])):
                img = flag(name)
                if not img:
                    continue
                if i == len(S["flag_lbls"]):
                    S["flag_lbls"].append(tk.Label(tree, bd=0, bg=CARD))
                lb = S["flag_lbls"][i]
                lb.configure(image=img, bg=SEL if iid in sel else CARD)
                lb.place(x=box[0] + 3 + k * 33 + (30 - img.width()) // 2, y=box[1] + (box[3] - img.height()) // 2)
                lb.bind("<Button-1>", lambda ev, x=iid: click(x) or tree.selection_set(x))
                i += 1

    def select(n):  # the search text stays: the same search on the next station
        S["sel"] = n
        draw(); fill()

    def click(iid):
        """Clicking the weapon the station already carries moves on to the next station (like Ask3lad's
        selector): click once to pick, again to go on. True if it moved."""
        if iid not in S["rows"] or iid not in tree.selection():
            return False
        i = S["order"].index(S["sel"]) if S["sel"] in S["order"] else -1
        if 0 <= i < len(S["order"]) - 1:
            tree.after_idle(lambda: select(S["order"][i + 1]))
        return True

    def warn_locked(n):
        from tkinter import messagebox
        o_ = S["st"][n][1][0]
        label_ = (own_rows(n).get(o_) or {}).get("name", o_)
        messagebox.showwarning("Station %02d" % n, "Station %02d carries the %s - %s.\n\nPutting another weapon here "
                               "would take it off, and the systems that use it stop working (in game: 'Sensors "
                               "damaged' / 'Avionics damaged' notices). So the Map Writer keeps it - pick another "
                               "station for this weapon." % (n, label_, needed(S["text"], n, o_)))

    def pick(*_):
        n, sel = S["sel"], tree.selection()
        if n is None or not sel or sel[0] not in S["rows"]:
            return
        s = S["state"].setdefault(str(n), {})
        if s.get("ovr_on") and n in S.get("locked", ()):
            warn_locked(n)
            tree.selection_remove(sel)
            return
        if s.get("ovr_on"):
            s.update(weapon=S["rows"][sel[0]], ovr=True)
        else:
            s.update(own=S["rows"][sel[0]], ovr=False)
        draw()

    def set_ovr():
        if S["sel"] in S.get("locked", ()):
            ovr.set(False)
            warn_locked(S["sel"])
            return
        if S["sel"] is not None:
            s = S["state"].setdefault(str(S["sel"]), {})
            s["ovr_on"] = ovr.get()
            s["ovr"] = bool(ovr.get() and s.get("weapon") in S["cat"])
            draw(); fill()

    def set_all():
        for n in S["order"]:
            if n in S.get("locked", ()):  # 'Override on every station' leaves key pods alone
                continue
            s = S["state"].setdefault(str(n), {})
            s["ovr_on"] = all_on.get()
            s["ovr"] = bool(all_on.get() and s.get("weapon") in S["cat"])
        draw(); fill()

    def clear(n):
        for m in S["order"] if n is None else [n]:
            S["state"].setdefault(str(m), {}).update(own="", weapon="", ovr=False)
        draw(); fill()

    def use_preset(*_):
        p = next((p for p in S["veh"].get("presets", []) if p.get("label") == preset.get()), None)
        if p:
            for n in S["order"]:
                S["state"].setdefault(str(n), {}).update(own=p.get("slots", {}).get(str(n), ""), ovr=False, ovr_on=False)
            draw(); fill()

    def refresh(reset=False):
        hide_tip()
        S.update(air=None, sel=None, order=[], state={}, loaded=True, info=None)
        bay.delete("all"); tree.delete(*tree.get_children()); load.set(""); st_name.set("")
        if not _db:
            head.set("Loading Ask3lad's database\u2026"); parent.update_idletasks()
        r = read_support(wt.get())
        if not r:
            head.set("No support aircraft: pick one in Ask3lad's app (ground support) and Apply.")
            return
        try:
            veh, cat = database(mw)
        except Exception as e:
            head.set("Can't read Ask3lad's database: %s" % e)
            finder.pack(anchor="w", pady=(4, 0))
            return
        finder.pack_forget()  # found after all (e.g. Reload after moving his folder)
        air, text = r[3], r[1]
        v = veh.get(air)
        st = stations(strip(text))
        if not v or v.get("loadoutKind") != "slots" or not st:
            head.set("%s has no weapon stations to edit (an older aircraft with fixed loadouts)." % (v or {}).get("name", air))
            return
        picked, label = ask3lad_loadout(text, v)
        saved = {} if reset else mw.load_app_settings().get("support_loadout", {}).get(air, {})
        fixed = {p["index"] for p in v.get("pylons", []) if p.get("fixed")}
        S.update(air=air, veh=v, st=st, cat=cat, order=[n for n in sorted(st) if n not in fixed], text=strip(text),
                 label="Ask3lad's loadout: %s%s" % (label, "   \u00b7   your saved changes are shown" if saved else ""))
        kept = []
        S["locked"] = {n for n in S["order"] if base_for(S["text"], st, n, None) is None}  # key pods (needed())
        for n in S["order"]:
            s = dict(saved.get(str(n)) or {"own": picked.get(n, ""), "ovr": False, "weapon": ""})
            if s.get("ovr") and n in S["locked"]:  # saved before 7 Dec: a key pod replaced
                s.update(ovr=False, weapon="")
                kept.append("%02d" % n)
            s["ovr_on"] = bool(s.get("ovr"))
            S["state"][str(n)] = s
        head.set(v["name"])
        pre["values"] = [p.get("label", p["id"]) for p in v.get("presets", [])]
        preset.set("")
        select(S["order"][0] if S["order"] else None)
        if kept:
            status("Station %s: the pod stays - the aircraft's systems need it (the weapon you put there is off)." % ", ".join(kept), False)

    def save():
        if not S["air"]:
            return
        allp = mw.load_app_settings().get("support_loadout", {})
        allp[S["air"]] = {k: {"own": s.get("own", ""), "ovr": bool(s.get("ovr")), "weapon": s.get("weapon", "")}
                          for k, s in S["state"].items()}
        mw.save_app_settings(support_loadout=allp)
        try:
            done = apply(wt.get(), mw)
            retune(wt.get(), mw)
            status("\u2713  Done: the support aircraft carries this loadout." if done else
                   "\u2713  Already in place: the support aircraft's file has this loadout.", True)
        except Exception as e:
            status("Couldn't apply: %s" % e, False)

    def reset():
        allp = mw.load_app_settings().get("support_loadout", {})
        if allp.pop(S["air"], None) is not None:
            mw.save_app_settings(support_loadout=allp)
        try:
            apply(wt.get(), mw)
            retune(wt.get(), mw)
            status("\u2713  Back to Ask3lad's loadout.")
        except Exception as e:
            status("Couldn't reset: %s" % e, False)
        refresh(True)

    def over_strip(ev):
        i = int(bay.canvasx(ev.x)) // W
        n = S["order"][i] if 0 <= i < len(S["order"]) else None
        if n != S["hover"]:
            S["hover"] = n; draw()
        show_tip(now(n)[0] if n is not None else None, ev.x_root, ev.y_root, ("s", n))

    plane_cache = {}

    def planes():
        """[(label, aircraft name, designation caps)] for the support plane and the air test drive plane
        picked in Ask3lad's app (re-read when the file changes)."""
        out = []
        for label, rel, head_ in (("Support aircraft", SUPPORT_REL, "ground support aircraft"),
                                  ("Air test drive", os.path.join("content", "pkg_local", "gameData", "flightModels",
                                                                  "ask3lad_air_player.blk"), "player")):
            p = os.path.join(wt.get(), rel)
            try:  # time + size: a read in the middle of Ask3lad's rewrite (7 Dec: an F-16 with no radar) is redone
                st_ = os.stat(p)
                mt = (st_.st_mtime_ns, st_.st_size)
            except OSError:
                continue
            if plane_cache.get(p, (None,))[0] != mt:
                with open(p, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                m = re.match(r"// Ask3lad Test Drive [\d.]+ %s: (\S+)" % head_, text)
                a = m.group(1) if m else ""
                plane_cache[p] = (mt, (_db.get("veh", {}).get(a) or {}).get("name", a or "?"), wh.plane_caps(text))
            out.append((label,) + plane_cache[p][1:])
        return out

    def row_entry(iid):  # the list row's weapon
        src = S["cat"] if S["sel"] is not None and S["state"].get(str(S["sel"]), {}).get("ovr_on") else (own_rows(S["sel"]) if S["sel"] is not None else {})
        return src.get(S["rows"].get(iid))

    def over_tree(ev):
        iid = tree.identify_row(ev.y)
        show_tip(row_entry(iid), ev.x_root, ev.y_root, ("t", S["rows"].get(iid)))

    pop = {"win": None}

    def explain(anchor, text):
        """The "?" explanation: fades and slides in beside the badge."""
        unexplain()
        w = pop["win"] = tk.Toplevel(parent)
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True); w.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        f = tk.Frame(w, bg=TIP, highlightthickness=1, highlightbackground=BLUE); f.pack()
        lab(f, text=text, bg=TIP, wraplength=270, justify="left", font=("Segoe UI", 9)).pack(padx=12, pady=9)
        w.update_idletasks()
        x = side.winfo_rootx() - w.winfo_reqwidth() - 8  # beside the panel, over the list
        if x < 8:
            x = anchor.winfo_rootx() + 24
        y = max(8, min(anchor.winfo_rooty() - 8, w.winfo_screenheight() - w.winfo_reqheight() - 8))

        def step(i):
            if pop["win"] is not w:
                return
            try:
                w.attributes("-alpha", 0.97 * i / 6)
            except tk.TclError:
                pass
            w.geometry("+%d+%d" % (x + 6 - i, y))
            if i < 6:
                w.after(15, step, i + 1)
        step(0)

    def unexplain(*_):
        if pop["win"]:
            pop["win"].destroy()
        pop["win"] = None

    def qmark(m, text):
        c = tk.Canvas(m, width=16, height=16, bg=m["bg"], highlightthickness=0, cursor="question_arrow")
        o = c.create_oval(1, 1, 15, 15, outline=FAINT)
        q = c.create_text(8, 8, text="?", fill=DIM, font=("Segoe UI", 7, "bold"))

        def on(_):
            c.itemconfigure(o, fill=BLUE, outline=BLUE); c.itemconfigure(q, fill="white"); explain(c, text)

        def off(_):
            c.itemconfigure(o, fill="", outline=FAINT); c.itemconfigure(q, fill=DIM); unexplain()
        c.bind("<Enter>", on); c.bind("<Leave>", off)
        return c

    def show_info(e):
        key = (e["name"], e["type"], e["w"][0][0] if e.get("w") else "") if e else None
        if S.get("info") == key and inner.winfo_children():
            return
        S["info"] = key
        unexplain()
        for ch in inner.winfo_children():
            ch.destroy()
        if not e:
            lab(inner, text="Pick a weapon in the list to see what it is and how to use it.", bg=CARD, fg=DIM,
                wraplength=270, justify="left").pack(anchor="w", padx=14, pady=14)
            return
        st = _db.get("stats", {}).get(e["w"][0][0].lower(), {}) if e.get("w") else {}
        lab(inner, text=e["name"], bg=CARD, font=("Segoe UI", 12, "bold"), wraplength=280, justify="left").pack(
            anchor="w", padx=14, pady=(14, 8))

        def chip(text, why, fg, bg):
            r = tk.Frame(inner, bg=CARD); r.pack(anchor="w", padx=14, pady=2)
            tk.Label(r, text=text, bg=bg, fg=fg, font=("Segoe UI", 8, "bold"), padx=8, pady=3).pack(side="left")
            if why:
                qmark(r, why).pack(side="left", padx=6)
        chip(e["type"].upper(), wh.TYPE.get(e["type"]), ORANGE, "#2e2617")
        g = wh.GUIDANCE.get(st.get("guidance"))
        if g:
            chip("%s  \u00b7  %s" % g[:2], g[2], "#6db3ff", SEL)

        def section(t, why=None):
            r = tk.Frame(inner, bg=CARD); r.pack(anchor="w", padx=14, pady=(16, 6))
            lab(r, text=t, bg=CARD, fg=DIM, font=("Segoe UI", 8, "bold")).pack(side="left")
            if why:
                qmark(r, why).pack(side="left", padx=6)
        planes_ = planes()
        if planes_ and e.get("w"):
            section("ON YOUR PLANES", wh.ON_PLANES)
            for label, name, caps in planes_:
                ok, why = wh.on_plane(caps, e["w"][0][0], st)
                r = tk.Frame(inner, bg=CARD); r.pack(fill="x", padx=14, pady=3)
                lab(r, text={True: "\u2713", False: "\u2715", None: "\u2022"}[ok], bg=CARD,
                    fg={True: OK, False: BAD, None: DIM}[ok], font=("Segoe UI", 11, "bold"), width=2).pack(side="left", anchor="n")
                t_ = tk.Frame(r, bg=CARD); t_.pack(side="left", fill="x")
                lab(t_, text="%s  \u00b7  %s" % (label, name), bg=CARD, fg=DIM, font=("Segoe UI", 8)).pack(anchor="w")
                lab(t_, text=why, bg=CARD, wraplength=255, justify="left", font=("Segoe UI", 9)).pack(anchor="w")
        section("HOW TO USE")
        steps = wh.how_to(e["type"], st)
        if e["type"] == "Guided Bomb" and e.get("w") and e["w"][0][2] == "atgm":  # AGM-130, AASM, PGM (28 Nov)
            steps.append("Release it with the air-to-ground missile key - the game launches it like a missile.")
        for i, t in enumerate(steps, 1):
            r = tk.Frame(inner, bg=CARD); r.pack(fill="x", padx=14, pady=3)
            c = tk.Canvas(r, width=18, height=18, bg=CARD, highlightthickness=0); c.pack(side="left", anchor="n")
            c.create_oval(1, 1, 17, 17, fill=SEL, outline=""); c.create_text(9, 9, text=str(i), fill="#6db3ff", font=("Segoe UI", 7, "bold"))
            lab(r, text=t, bg=CARD, wraplength=250, justify="left", font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        rows_ = [(k, v) for k, v in facts(e) if k != "Guidance"]
        if rows_:
            section("DETAILS")
            g_ = tk.Frame(inner, bg=CARD); g_.pack(fill="x", padx=11, pady=(0, 14))
            g_.columnconfigure(0, weight=1, uniform="t"); g_.columnconfigure(1, weight=1, uniform="t")
            for i, (k, v) in enumerate(rows_):
                c = tk.Frame(g_, bg=BG, highlightthickness=1, highlightbackground=LINE)
                c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=3, pady=3)
                lab(c, text=v, bg=BG, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=8, pady=(5, 0))
                lab(c, text=k, bg=BG, fg=DIM, font=("Segoe UI", 8)).pack(anchor="w", padx=8, pady=(0, 5))
                if wh.FACT.get(k):
                    qmark(c, wh.FACT[k]).place(relx=1, x=-5, y=5, anchor="ne")
        todo = list(inner.winfo_children())
        while todo:  # scroll the panel with the wheel anywhere over it
            w = todo.pop(); todo += w.winfo_children()
            w.bind("<MouseWheel>", wheel, add="+")
        pc.yview_moveto(0)

    def leave_strip(*_):
        hide_tip()
        if S["hover"] is not None:
            S["hover"] = None; draw()

    bay.bind("<Button-1>", lambda ev: S["hover"] is not None and select(S["hover"]))
    bay.bind("<Motion>", over_strip); bay.bind("<Leave>", leave_strip)
    tree.bind("<Button-1>", lambda ev: tree.identify_region(ev.x, ev.y) in ("tree", "cell") and click(tree.identify_row(ev.y)))
    tree.bind("<Motion>", over_tree); tree.bind("<Leave>", hide_tip)
    tree.bind("<Configure>", lambda e: tree.after_idle(draw_flags))
    tree.bind("<<TreeviewSelect>>", lambda e: (pick(), tree.after_idle(draw_flags),
                                               show_info(row_entry(tree.selection()[0]) if tree.selection() else None)))
    find.trace_add("write", lambda *_: (search_look(), fill()))
    for c_ in [kinds, nats, sorts] + boxes:
        c_.bind("<<ComboboxSelected>>", lambda e: fill())
    pre.bind("<<ComboboxSelected>>", use_preset)
    btn(bot, "Apply loadout", save, True).pack(side="left")
    btn(bot, "Back to Ask3lad's loadout", reset).pack(side="left", padx=8)
    btn(bot, "Reload", refresh).pack(side="left")
    # Ask3lad's database takes a second to read: only when the tab is first opened, not at the tool's start
    head.set("Loading\u2026")
    parent.bind("<Map>", lambda e: S["loaded"] or (S.update(loaded=True), parent.after(20, refresh)))
    __import__("skins").REFRESH.append(lambda: S["loaded"] and refresh())  # 8 Dec: picks cleared by Ask3lad's Apply
    return refresh
