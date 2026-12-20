"""Any weapon on your ground vehicle (Additional Vehicle Customization tab, 24 Nov).

Edits Ask3lad's copy of your tank file (content/pkg_local/gameData/units/tankModels/ask3lad_ground_player.blk):
a slot's weapon swapped for another (its mount, fire key and crew stay), or an extra weapon mounted on the main gun
(aims with it, fires from its barrel). Our lines end with  // NDX-weapons ; a changed line is kept as
//NDX-weapons-was <original>, so taking the changes off gives the file back exactly.
Remembered per vehicle in mapwriter_settings.json "tank_weapons": {vehicle: [{"w": weapon file, "slot": trigger or
"add"}]}; put back after each Apply in Ask3lad's app (skins.apply_all).

Mount rules - learned in game on an M4A2 76W (Spike LR + coaxial .50, 24 Nov) and checked against how every real
vehicle in the game mounts its weapons:
 - a "cannon-type" weapon file (cannon yes: autocannons, the M2 .50, launchers) outside the main gun needs
   isBulletBelt yes in its slot - else it fires the loaded round and then reloads from the ammo racks (empty for it)
 - missiles / rockets: salvoAmount 100 + changeBulletTypeForSet yes (every real launcher has both) and a crew member
 - a launcher loading several at once (bulletsCartridge > 1, one per tube) gets our copy loading one at a time:
   we fire from a single point, so the 2nd never left and it never reloaded
Data: data/ground_weapons.json from dev/generators/make_ground_weapons.py.

5 Dec (Dani): AIRCRAFT weapons too (keys "air:<file>", no bombs) - tested by hand on a T-90M:
 - aircraft guns fire from a slot or added on the main gun; a tank plays their sound only through ground sound keys
   pointing at the aircraft's own sound (its file's gunSound alone = silent), so they go in through a small wrapper
 - aircraft missiles / rockets need the ground launcher format (the game's own Stinger launcher) CARRYING the
   rocket{} block (from data/air_rockets.pack) - an include of the aircraft file inside bullet{} loaded empty
 - only one added missile / rocket launcher works: with two (Sidewinder + Maverick) R found no homing missile
 - added cannons fire WITH the main gun (primary group): on the secondary key the T-90M's turret locked and nothing
   fired (a ground 2A42 too) - the red-hot 30 mm of 1 Dec was also firing with the main gun
 - radar-guided missiles need a radar lock: the Radar tab's Radar Override gives the tank one"""
import glob, json, os, re, zlib
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND = "ask3lad_ground_player"
TANK = os.path.join("content", "pkg_local", "gameData", "units", "tankModels", GROUND + ".blk")
MARK, WAS = "  // NDX-weapons", "//NDX-weapons-was "
WRAP_DIR = "gameData/Weapons/ndx_tankweapons/"
GAME_DIR = "gameData/Weapons/groundModels_weapons/"
COUNT = {"missile": 4, "rocket": 8}  # ammo for a launcher (an MG / cannon keeps the slot's count, or 500 added)
KIND = {"mg": "machine gun", "cannon": "cannon", "missile": "missile", "rocket": "rockets", "smoke": "smoke"}
_w, _tpl, _rk = {}, {}, {}
PACK = os.path.join(HERE, "air_rockets.pack")
AIR_GUN_AMMO = 1000  # an added / swapped-in aircraft gun's ammo unless you set it (the slot's 300 went in 10 s)


def weapons():
    if not _w:
        try:
            with open(os.path.join(HERE, "ground_weapons.json"), encoding="utf-8") as f:
                d = json.load(f)
            _w.update(d["w"])
            _tpl.update(d.get("tpl") or {})
        except (OSError, ValueError):
            pass
    return _w


def strip(text):
    """Our lines out, changed lines back (the Test pack's leftovers too, so they never double up)."""
    out = []
    for line in text.split("\n"):
        core = line.rstrip("\r")
        was = next((w for w in (WAS, "//NDX-test-was ") if core.lstrip().startswith(w)), None)
        if was:
            out.append(core.lstrip()[len(was):] + ("\r" if line.endswith("\r") else ""))
        elif not core.endswith((MARK.strip(), "// NDX-test")):
            out.append(line)
    return "\n".join(out)


def mount_rules(e):
    """[(key, line)] a weapon needs in a slot that isn't its own vehicle's."""
    out = []
    if not e["belt"] and (e["cannon"] or e["k"] != "mg"):
        out.append(("isBulletBelt", "isBulletBelt:b = yes"))
    if e["k"] in ("missile", "rocket", "cannon"):
        out.append(("salvoAmount", "salvoAmount:r = 100"))
    if e["k"] in ("missile", "rocket"):
        out.append(("changeBulletTypeForSet", "changeBulletTypeForSet:b = yes"))
    return out


def air_rocket(fn):
    """An aircraft missile's / rocket's rocket{} block (air_rockets.pack), or None."""
    if not _rk:
        try:
            with open(PACK, "rb") as f:
                _rk.update(json.loads(zlib.decompress(f.read()).decode("utf-8")))
        except (OSError, ValueError, zlib.error):
            return None
    return _rk.get(fn)


def air_wrapper(fn, e):
    """Our ground version of an aircraft weapon (text), or None if its data is missing."""
    name = fn[4:]
    if e["k"] in ("mg", "cannon"):
        out, inside = e.get("snd") or ["", ""]
        return ("// NDX Map Writer: the aircraft gun %s on a ground vehicle, with its own sound\n"
                'include "#/develop/gameBase/gameData/Weapons/%s"\n' % (name, name)
                + ('sound_path:t="sounds/guns"\nsound_pathStudio:t="aircraft/weapon"\nsound:t="%s"\nsound_inside:t="%s"\n'
                   'soundLoop:b=yes\n' % (out, inside or out) if out else ""))
    rk = air_rocket(name)
    if not rk or not _tpl:
        return None
    # 18 Dec (Dani: an AIM-120D on a T-90M with a radar that held its lock would not launch - "radar lock required").
    # Every ground launcher of the game with an active radar seeker has permanentlyActivated in its guidance (NASAMS,
    # SLAMRAAM, CAMM, SPYDER, Type 03 ...); the aircraft files have not - in an aircraft the pilot wakes the seeker.
    if re.search(r"semiActive:b\s*=\s*no", rk) and "permanentlyActivated" not in rk:
        rk = re.sub(r"(?m)^(\s*)guidance\s*\{\s*$", lambda m: m.group(0) + "\n%s  permanentlyActivated:b=yes" % m.group(1), rk, count=1)
    bullet = []
    for l in _tpl["bullet"]:
        if not e.get("aam"):  # ground attack: an ATGM to the game, not a SAM
            if l.strip() == "isAam:b=yes":
                continue
            l = l.replace('bulletType:t="sam_tank"', 'bulletType:t="atgm_tank"')
        bullet.append(l)
    return "\n".join(["// NDX Map Writer: the aircraft %s %s in the ground launcher format (the game's Stinger launcher)"
                      % (KIND[e["k"]], name)] + _tpl["head"] + (['mesh:t="%s"' % e["mesh"]] if e.get("mesh") else [])
                     + ["bullet{", "  mass:r=%s" % e["mass"], '  bulletName:t="%s"' % e["b"],
                        "  caliber:r=%s" % ((e.get("cal") or 0) / 1000.0)] + bullet
                     + ["  " + l for l in rk.split("\n")] + ["}", ""])


def tuning(fn, e):
    """(Weapon Tuning data, rocket{} block paths) of an added missile / rocket, or (None, None) - weapon_tuning.json,
    the same data as Support Tuning's Weapon Tuning (8 Dec)."""
    if e.get("k") not in ("missile", "rocket"):
        return None, None
    import support_tuning
    w = support_tuning.wtable()["w"]
    if e.get("src") == "air":
        return w.get("gamedata/weapons/rocketguns/" + fn[4:].lower()), [["bullet", "rocket"]]  # our ground version
    t = w.get("gamedata/weapons/groundmodels_weapons/" + fn.lower())
    return (t, t["p"]) if t and t.get("p") else (None, None)


def tune_text(fn, e, tune):
    """The override lines of your Weapon Tuning / Guidance for an added missile, every rocket{} block of it."""
    t, paths = tuning(fn, e) if tune else (None, None)
    if not t:
        return ""
    import support_tuning
    lines = support_tuning.wt_lines(t, tune, plane=False)
    return "".join(support_tuning.nest("/".join(p), lines) + "\n" for p in paths) if lines else ""


def weapon_ref(wt, fn, e, write, tune=None):
    """The weapon file a slot points at: the game's, or our copy that loads one at a time (or an aircraft weapon's
    ground version); tune: your Weapon Tuning of it (8 Dec), as overrides at the end of our copy."""
    extra = tune_text(fn, e, tune)
    # 20 Dec: in our copies of a launcher, a missile type the crew has no "loaded" line for gets one (crew_voice.FIX)
    said = "".join(x + "\n" for x in __import__("crew_voice").fix_lines(
        "", __import__("shell_edit").own(fn[:-4].lower(), ""))) if e.get("src") != "air" else ""
    if e.get("src") == "air":
        text = air_wrapper(fn, e)
        text = text + extra if text and extra else text
        dst = os.path.join(wt, "content", "pkg_local", *(WRAP_DIR + "ndx_air_" + fn[4:]).split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write(dst, text or "")
        return WRAP_DIR + "ndx_air_" + fn[4:]
    if e["k"] in ("missile", "rocket") and e["cart"] > 1:
        dst = os.path.join(wt, "content", "pkg_local", *(WRAP_DIR + fn).split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write(dst, "// NDX Map Writer: the game's %s, loading one at a time (it fires from one point)\n"
                   'include "#/develop/gameBase/%s%s"\n"@override:bulletsCartridge":i = 1\n' % (fn, GAME_DIR, fn) + extra + said)
        return WRAP_DIR + fn
    if extra:
        dst = os.path.join(wt, "content", "pkg_local", *(WRAP_DIR + "ndx_tuned_" + fn).split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write(dst, "// NDX Map Writer: the game's %s with your Weapon Tuning\n"
                   'include "#/develop/gameBase/%s%s"\n' % (fn, GAME_DIR, fn) + extra + said)
        return WRAP_DIR + "ndx_tuned_" + fn
    return GAME_DIR + fn


def blocks(lines, start, end, name):
    """(first, last) line index of each 'name {' block directly inside lines[start:end]."""
    out, depth, i0 = [], 0, None
    for i in range(start, end):
        s = lines[i].split("//")[0].strip()
        if depth == 0 and re.match(r"%s\s*\{$" % name, s):
            i0 = i
        depth += s.count("{") - s.count("}")
        if depth == 0 and i0 is not None:
            out.append((i0, i))
            i0 = None
    return out


def value(lines, a, b, key):
    for i in range(a, b + 1):
        m = re.match(r'\s*%s:\w+\s*=\s*"?([^"]*)"?\s*$' % key, lines[i].split("//")[0])
        if m:
            return m.group(1).strip()
    return None


def slots(lines):
    """(commonWeapons (first, last) or None, [(w0, w1, trigger, group, weapon file name)])."""
    cw = blocks(lines, 0, len(lines), "commonWeapons")
    if not cw:
        return None, []
    a, b = cw[0]
    out, seen = [], {}
    for w0, w1 in blocks(lines, a + 1, b, "Weapon"):
        blk = value(lines, w0, w1, "blk") or ""
        trig = value(lines, w0, w1, "trigger") or ""
        # 11 Dec: some tanks have two guns on one trigger (us_t34: two "gunner1" MGs) - the second one is
        # "gunner1#2" here, so each gun is its own slot (the list's ids must be unique: "Item gunner1 already exists")
        seen[trig] = seen.get(trig, 0) + 1
        out.append((w0, w1, trig if seen[trig] == 1 else "%s#%d" % (trig, seen[trig]),
                    value(lines, w0, w1, "triggerGroup") or "primary", blk.replace("\\", "/").rsplit("/", 1)[-1].lower()))
    return (a, b), out


def fires_missiles(fn):
    """Can this gun file fire guided missiles (a launcher, or a gun with gun-launched ATGMs / SAMs)?"""
    e = weapons().get(fn)
    if e and e["k"] == "missile":
        return True
    try:
        import ammo_overlay
        sets = ammo_overlay.icon_data()["weapons"].get(fn[:-4] if fn.endswith(".blk") else fn, {})
    except (OSError, ValueError, KeyError, ImportError):
        return False
    return any(p.startswith(("atgm", "sam")) for s in sets.values() for p in s[:-1])


def launcher_keys(ws, changes):
    """({index of a change: fire key (trigger group)}, {indexes with no key of their own}) for the launchers among
    the changes. 17 Dec: missiles and rockets fire on the main, ATGM ("special") or secondary key - never on the
    coaxial / MG key - and two different launchers sit on two different keys (what every vehicle in 2.63 does:
    cn_vn_20, cn_qn506, us_sl_amraam_launcher). So a launcher takes the first of the ATGM / secondary keys no
    weapon of the tank is on. In game (Dani, EMBT): TOW in the coaxial slot on the ATGM key works; a Spike on the
    secondary key fires and tracks, together with the main gun's shot unless that key is bound on its own."""
    taken = {s[3] for s in ws if s[3] in ("special", "secondary")}
    keys, shared = {}, set()
    for i, c in enumerate(changes):
        e = weapons().get(c.get("w", ""))
        if not e or e["k"] not in ("missile", "rocket"):
            continue
        if e.get("g") == "radar":
            # 18 Dec (Dani: AIM-120s on the ATGM key - "Radar lock is required" / "No self-homing missiles", whatever
            # the radar): every radar-guided launcher of the game (21 vehicles, active and semi-active) is on the
            # MAIN fire key, none on the ATGM / secondary key - that key's weapon lock is for heat / TV seekers.
            keys[i] = "primary"
            continue
        if c.get("slot") != "add":
            slot = next((s for s in ws if s[2] == c.get("slot")), None)
            if slot is None or not swappable(slot, e):
                continue
            if slot[3] in ("special", "secondary"):  # a launcher's own slot keeps its key
                keys[i] = slot[3]
                continue
        g = next((x for x in ("special", "secondary") if x not in taken), None)
        if g is None:
            shared.add(i)
        keys[i] = g or "special"
        taken.add(keys[i])
    return keys, shared


def patch(text, wt, changes, write):
    """text (already without our lines) with the changes [{"w", "slot"}] -> (new text, notes)."""
    lines = text.split("\n")
    cw, ws = slots(lines)
    if not cw:
        return text, ["no weapon list in the tank file"]
    a, b = cw
    nums = [int(s[2][6:]) for s in ws if re.fullmatch(r"gunner\d+", s[2])]
    main = next((s for s in ws if s[2] == "gunner0"), None)
    notes, added = [], []
    keys, shared = launcher_keys(ws, changes)
    launcher = lambda fn: weapons().get(fn, {}).get("k") in ("missile", "rocket")
    guided = sum(1 for s in ws if weapons().get(s[4], {}).get("k") == "missile"
                 and not any(c.get("slot") == s[2] for c in changes))

    def key_of(ci):
        if ci in shared:  # a third launcher: no key of its own left
            notes.append("Both launcher keys (ATGM, secondary) are taken - the next launcher shares the ATGM key and "
                         "may not fire or guide (take one off)")
        return keys.get(ci, "special")
    for ci, c in enumerate(changes):
        fn, where = c.get("w", ""), c.get("slot", "")
        e = weapons().get(fn)
        if not e:
            notes.append("%s: not in the weapon list (skipped)" % fn)
            continue
        if e.get("src") == "air" and e["k"] in ("missile", "rocket") and not (air_rocket(fn[4:]) and _tpl):
            notes.append("%s: its data is missing (air_rockets.pack) - skipped" % nice(fn))
            continue
        if where == "add":
            if main is None:
                notes.append("%s: no main gun to mount it on (skipped)" % fn)
                continue
            w0, w1 = main[0], main[1]
            lim = blocks(lines, w0 + 1, w1, "limits")
            limits = [l.strip() for l in lines[lim[0][0] + 1:lim[0][1]]] if lim else ["yaw:p2 = -180, 180", "pitch:p2 = -10, 20"]
            crew, flash = value(lines, w0, w1, "gunnerDm"), value(lines, w0, w1, "flash")
            emitter = value(lines, w0, w1, "emitter") or "bone_gun_barrel"
            if e["k"] != "missile" and fires_missiles(main[4]):
                # 30 Nov (Dani): a cannon / MG / rockets fired from the barrel of a gun that fires guided missiles
                # hit its own missile in flight (it rides the same line) - fire from the coaxial gun's port instead.
                # 1 Dec: no coaxial (Wiesel 1A2 TOW) -> the main mount's gun bone, not another MG (its own mount sat
                # lower and turned on its own, so the shells went low)
                coax = next((s for s in ws if s[3] == "coaxial"), None)
                emitter = (coax and value(lines, coax[0], coax[1], "emitter")) or value(lines, w0, w1, "gun") or "bone_gun"
            nums.append(max(nums or [0]) + 1)
            # 5 Dec: added cannons fire with the main gun - the secondary key locked the T-90M's turret (see top)
            group = key_of(ci) if e["k"] in ("missile", "rocket") else "machinegun" if e["k"] == "mg" else "primary"
            guided += e["k"] == "missile"
            blk_ = (["Weapon {", '\ttrigger:t = "gunner%d"' % nums[-1], '\ttriggerGroup:t = "%s"' % group,
                     '\tblk:t = "%s"' % weapon_ref(wt, fn, e, write, c.get("tune")),
                     '\temitter:t = "%s"' % emitter]
                    + (['\tflash:t = "%s"' % flash] if flash else [])
                    + ["\tuseEmitter:b = yes", "\tskipAxisEmitterCheck:b = yes", "\tcreateGunEffects:b = yes"]
                    + ["\t" + l for _, l in mount_rules(e)]
                    + ["\trecoilMultiplier:r = 0.1", "\tdefaultYaw:r = 0", "\tdefaultPitch:r = 0", "\tspeedYaw:r = 25",
                       "\tspeedPitch:r = 25", "\tbullets:i = %d" % ammo(c, e), "\tturret {",
                       '\t\thead:t = "%s"' % (value(lines, w0, w1, "head") or "bone_turret"),
                       '\t\tgun:t = "%s"' % (value(lines, w0, w1, "gun") or "bone_gun")]
                    + (['\t\tgunnerDm:t = "%s"' % crew] if crew else []) + ["\t}", "\tlimits {"]
                    + ["\t\t" + l for l in limits] + ["\t}", "}"])
            added.append("\n".join("\t" + l + MARK for l in blk_))
            notes.append("%s added on the main gun (%s key)" % (nice(fn), group) + (
                " - radar-guided: tick 'Count as an anti-air vehicle' on the Radar tab, lock the target with the radar, "
                "then fire with the main gun's key"
                if group == "primary" and e.get("g") == "radar" else ""))
            continue
        slot = next((s for s in ws if s[2] == where), None)
        if slot is None or not swappable(slot, e):
            notes.append("%s: can't go into the %s slot (skipped)" % (nice(fn), where))
            continue
        w0, w1 = slot[0], slot[1]
        moved = ""
        if launcher(fn) and not any(WAS in l for l in lines[w0:w1 + 1]):
            guided += e["k"] == "missile"
            g = keys.get(ci)
            if g and g != slot[3] and (slot[3] not in ("primary", "special", "secondary") or g == "primary"):
                g = key_of(ci)  # off the coaxial / MG key (a radar missile: onto the main fire key)
                for i in range(w0, w1 + 1):
                    m = re.match(r"(\s*)triggerGroup:t\s*=", lines[i])
                    if m:
                        lines[i] = WAS + lines[i] + "\n" + '%striggerGroup:t = "%s"%s' % (m.group(1), g, MARK)
                        moved = " - fires on the %s key" % KEYS[g] + (
                            " (radar-guided: tick 'Count as an anti-air vehicle' on the Radar tab, lock the target "
                            "with the radar, then fire)" if g == "primary" else "")
                        break
            if not c.get("n") and not launcher(slot[4]):  # an MG's thousands of rounds are no missile count
                c = dict(c, n=COUNT[e["k"]])
        for i in range(w0, w1 + 1):
            m = re.match(r'(\s*)blk:t\s*=\s*"([^"]+)"', lines[i])
            if m:
                ind = m.group(1)
                new = ['%sblk:t = "%s"%s' % (ind, weapon_ref(wt, fn, e, write, c.get("tune")), MARK)]
                new += ["%s%s%s" % (ind, l, MARK) for k, l in mount_rules(e) if value(lines, w0, w1, k) is None]
                lines[i] = WAS + lines[i] + "\n" + "\n".join(new)
                break
        else:
            continue  # already swapped by an earlier change
        if c.get("n"):  # your ammo count for the slot (else it keeps its own)
            for i in range(w0, w1 + 1):
                m = re.match(r"(\s*)bullets:i\s*=", lines[i])
                if m:
                    lines[i] = WAS + lines[i] + "\n" + "%sbullets:i = %d%s" % (m.group(1), int(c["n"]), MARK)
                    break
        notes.append("%s slot: %s -> %s%s" % (slot[3], nice(slot[4]), nice(fn), moved))
    if guided > 1:  # how many missiles the tank guides at once (cn_vn_20 with its two kinds: 2)
        for i in range(a + 1, b):
            m = re.match(r"(\t| {2})remotelyGuidedWeaponsMax:i\s*=\s*(\d+)", lines[i])
            if m:
                if int(m.group(2)) < guided:
                    lines[i] = WAS + lines[i] + "\n" + "%sremotelyGuidedWeaponsMax:i = %d%s" % (m.group(1), guided, MARK)
                break
        else:
            lines[a] += "\n\tremotelyGuidedWeaponsMax:i = %d%s" % (guided, MARK)
    if added:
        lines[b] = "\n".join(added) + "\n" + lines[b]
    new = "\n".join(lines)
    if new.count("{") != new.count("}"):
        return text, ["internal check failed - tank file left as it was"]
    return new, notes


def apply(wt, mw):
    """Your remembered weapon changes on Ask3lad's copy of your tank (none: the file goes back to his).
    Returns (changed, notes)."""
    p = os.path.join(wt, TANK)
    if not os.path.isfile(p):
        return False, []
    with open(p, encoding="utf-8", errors="replace", newline="") as f:
        raw = f.read()
    text = strip(raw.replace("\r\n", "\n"))
    changes = mw.load_app_settings().get("tank_weapons", {}).get(mw.player_vehicle(wt, GROUND), [])
    new, notes = patch(text, wt, changes, mw.write_atomic) if changes else (text, [])
    new = new.replace("\n", "\r\n") if "\r\n" in raw else new
    if new == raw:
        return False, notes
    mw.write_atomic(p, new)
    return True, notes


def ammo(c, e):
    """Ammo for an added weapon: yours, else 4 missiles / 8 rockets / 500 rounds (aircraft guns 1000)."""
    return int(c.get("n") or COUNT.get(e["k"], AIR_GUN_AMMO if e.get("src") == "air" else 500))


def swappable(slot, e):
    """The main gun itself and smoke launchers stay. 17 Dec: launchers too (on the coaxial / MG KEY they never worked,
    24 Nov - patch() moves such a slot to the ATGM or secondary key)."""
    return e["k"] in ("mg", "cannon", "missile", "rocket") and slot[2] != "gunner0" and slot[3] not in ("primary", "smoke")


def nice(fn):
    """Its in-game name, or '110mm_spike_kf_41_rocket_launchr_user_cannon.blk' -> '110mm spike kf 41 rocket launchr'."""
    e = weapons().get(fn.lower() if fn.endswith(".blk") else fn.lower() + ".blk")
    if e and e.get("n"):
        return e["n"]
    fn = fn[4:] if fn.startswith("air:") else fn
    return re.sub(r"_(user_)?(cannon|machinegun)$", "", fn[:-4] if fn.endswith(".blk") else fn).replace("_", " ")


GROUPS = {"primary": "Main gun", "coaxial": "Coaxial", "machinegun": "Machine gun", "special": "ATGM",
          "secondary": "Secondary", "smoke": "Smoke"}
KEYS = {"primary": "main", "coaxial": "coax", "machinegun": "MG", "special": "ATGM", "secondary": "2nd gun",
        "smoke": "smoke"}  # the fire key a slot uses (Key column)


def added_key(e):
    """The fire key of a weapon added on the main gun (its trigger group in patch())."""
    return "ATGM" if e["k"] in ("missile", "rocket") else "MG" if e["k"] == "mg" else "main"
FILTERS = [("All weapons", None), ("Missiles", "missile"), ("Rockets", "rocket"), ("Cannons", "cannon"),
           ("Machine guns", "mg")]
ORANGE, DIM = "#f59e0b", "#8d9099"


GUIDE = {"saclos": "SACLOS", "optical": "fire & forget", "radar": "radar", "sns": "GPS", "ir": "IR", "laser": "laser"}
SOURCES = [("Ground vehicles", "ground"), ("Aircraft", "air")]  # the finder's tabs (5 Dec, Dani)


def kind_text(e):
    g = ", ".join(x for x in (GUIDE.get(e["g"], e["g"]) if e.get("g") else "",
                              "air-to-air" if e.get("aam") else "") if x)
    return KIND[e["k"]] + (" (%s)" % g if g else "")


def build_section(parent, wt, mw):
    """The Weapons page: your tank (left) and the weapon finder (right). Returns (refresh, save)."""
    ttk.Label(parent, justify="left", wraplength=1000, foreground=DIM, text=(
        "Your own modernisation package: any weapon of any ground vehicle or aircraft (no bombs) on yours. Added "
        "weapons aim with the main gun and fire from its barrel (missiles and rockets: ATGM key, about 10 s reload "
        "each, two launchers at most; cannons: fire together with the main gun; machine guns: machine gun key). "
        "Any of them can also replace one of your tank's own weapons: cannons and machine guns keep that mount's key, "
        "a launcher keeps the mount and fires on the ATGM or secondary key (experimental). Press Apply at the bottom "
        "when done.")).pack(anchor="w", padx=12, pady=(8, 4))
    cols = ttk.Frame(parent); cols.pack(fill="both", expand=True, padx=12, pady=4)
    cols.columnconfigure(0, weight=1, uniform="c"); cols.columnconfigure(1, weight=1, uniform="c")
    cols.rowconfigure(0, weight=1)

    # ---- left: your tank
    left = ttk.LabelFrame(cols, text="Your tank", padding=8); left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    # a tree: weapons added on the main gun hang under it (Dani, 24 Nov); the slot name is the tree column
    mine = ttk.Treeview(left, columns=("weapon", "key", "ammo"), show="tree headings", height=6, selectmode="browse")
    mine.heading("#0", text="Slot", anchor="w"); mine.column("#0", width=170, anchor="w", stretch=False)
    for c, w, txt in (("weapon", 205, "Weapon"), ("key", 72, "Key"), ("ammo", 50, "Ammo")):
        mine.heading(c, text=txt, anchor="w"); mine.column(c, width=w, anchor="w", stretch=c == "weapon")
    mine.tag_configure("new", foreground=ORANGE)
    mine.pack(fill="both", expand=True, pady=(0, 4))
    f = ttk.Frame(left); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Ammo:").pack(side="left")
    n_var = tk.IntVar(value=4)
    n_box = ttk.Spinbox(f, from_=1, to=5000, textvariable=n_var, width=6, command=lambda: set_ammo())
    n_box.pack(side="left", padx=4)
    n_box.bind("<Return>", lambda e: set_ammo()); n_box.bind("<FocusOut>", lambda e: set_ammo())
    ttk.Button(f, text="Undo this change", command=lambda: remove()).pack(side="left", padx=(12, 0))
    ttk.Button(f, text="Undo all", command=lambda: clear()).pack(side="left", padx=6)
    tip = tk.StringVar()
    ttk.Label(left, textvariable=tip, foreground=DIM, wraplength=440, justify="left").pack(anchor="w", pady=(4, 0))

    # ---- Weapon Tuning of the selected added missile / rocket (8 Dec, Dani) - Support Tuning's, same data and lines
    import support_tuning as stn
    import radar_extras
    tf = ttk.LabelFrame(left, text="Weapon Tuning (select an added missile)", padding=6)
    tf.pack(anchor="w", fill="x", pady=(6, 0))
    gv, dv = tk.StringVar(), tk.StringVar()
    f = ttk.Frame(tf); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Guidance", width=9).pack(side="left")
    g_cb = ttk.Combobox(f, textvariable=gv, state="readonly", width=22, values=["Stock"] + stn.guide_names())
    g_cb.pack(side="left")
    ttk.Label(f, text="from", foreground=DIM).pack(side="left", padx=(8, 4))
    d_cb = ttk.Combobox(f, textvariable=dv, state="readonly", width=26)
    d_cb.pack(side="left")
    tips = tk.StringVar()  # what to raise for a better hit after a guidance swap, in yellow (8 Dec)
    ttk.Label(tf, textvariable=tips, foreground="#e8c547", wraplength=640, justify="left").pack(anchor="w")
    fields = [x for _, fs in stn.WT_GROUPS for x in fs]
    fv, boxes = {k: tk.StringVar() for k, *_ in fields}, {}
    for title, fs in stn.WT_GROUPS:
        f = ttk.Frame(tf); f.pack(anchor="w", fill="x", pady=(3, 0))
        ttk.Label(f, text=title, width=9).pack(side="left")
        for k, text, lo, hi, step in fs:
            ttk.Label(f, text=text, foreground=DIM).pack(side="left", padx=(0, 3))
            sp = ttk.Spinbox(f, from_=lo, to=hi, increment=step, width=6, textvariable=fv[k],
                             format="%.0f" if step >= 1 else "%.1f", command=lambda: tune_set())
            sp.pack(side="left", padx=(0, 8))
            sp.bind("<FocusOut>", lambda *_: tune_set()); sp.bind("<Return>", lambda *_: tune_set())
            boxes[k] = sp
    ttk.Button(tf, text="Reset to stock", command=lambda: tune_reset()).pack(anchor="w", pady=(4, 0))
    tnote = tk.StringVar()
    ttk.Label(tf, textvariable=tnote, foreground=DIM, wraplength=440, justify="left").pack(anchor="w")
    tst = dict(c=None, shown={}, busy=False, donors={})

    # ---- Gun values of the selected weapon (19 Dec, Dani): fire rate, magazine, spread - see gun_values.py
    import gun_values
    gf, g_load, g_flush = gun_values.box(left, wrap=660)
    gf.pack(anchor="w", fill="x", pady=(6, 0), before=tf)  # above Weapon Tuning: it is for every row
    gst = {"v": {}}

    def gun_load():
        g_flush()  # what was being typed for the weapon selected before
        iid, c = row_change()
        s = next((x for x in st["slots"] if x[2] == iid), None)
        fn = c["w"] if c else s[4] if s else ""
        e = weapons().get(fn, {}) if c else {}
        ok = bool(fn) and e.get("src") != "air" and e.get("k") not in ("missile", "rocket")
        n = st["ammo"].get(iid, "") if s and not c and s is not st["slots"][0] else ""
        g_load(fn[:-4].lower() if ok else None, nice(fn) if fn else "", gst["v"],
               "" if not fn else "An added launcher or aircraft weapon is set in Weapon Tuning above." if not ok
               else "No values we can change on this one.", int(n) if n.isdigit() and int(n) > 0 else None,
               side=bool(st["slots"]) and s is not st["slots"][0])

    # ---- right: the weapon finder
    right = ttk.LabelFrame(cols, text="Weapon finder", padding=8); right.grid(row=0, column=1, sticky="nsew")
    src_nb = ttk.Notebook(right)  # tabs: whose weapons (Ground vehicles / Aircraft)
    for label, _ in SOURCES:
        src_nb.add(ttk.Frame(src_nb, height=1), text=label)
    src_nb.pack(anchor="w", fill="x", pady=(0, 4))
    f = ttk.Frame(right); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Find:").pack(side="left")
    q = tk.StringVar()
    ttk.Entry(f, textvariable=q, width=22).pack(side="left", padx=6)
    kind_cb = ttk.Combobox(f, state="readonly", width=14, values=[k for k, _ in FILTERS]); kind_cb.current(0)
    kind_cb.pack(side="left")
    count = tk.StringVar()
    ttk.Label(f, textvariable=count, foreground=DIM).pack(side="left", padx=8)
    res = ttk.Treeview(right, columns=("name", "type", "cal", "on"), show="headings", height=13, selectmode="browse")
    for c, w, txt in (("name", 185, "Weapon"), ("type", 135, "Type"), ("cal", 40, "mm"), ("on", 130, "Carried by")):
        res.heading(c, text=txt, anchor="w"); res.column(c, width=w, anchor="w", stretch=c in ("name", "on"))
    res.pack(fill="both", expand=True, pady=(4, 4))
    f = ttk.Frame(right); f.pack(anchor="w")
    add_b = ttk.Button(f, text="Add on the main gun", command=lambda: add("add")); add_b.pack(side="left")
    swap_b = ttk.Button(f, text="Swap into the selected slot", command=lambda: add("swap")); swap_b.pack(side="left", padx=6)
    why = tk.StringVar()
    ttk.Label(right, textvariable=why, foreground=DIM, wraplength=560, justify="left").pack(anchor="w", pady=(4, 0))
    fwarn = tk.StringVar()  # 8 Dec: what this weapon needs / how it fires, in yellow
    ttk.Label(right, textvariable=fwarn, foreground="#e8c547", wraplength=560, justify="left").pack(anchor="w")

    st = dict(vehicle=None, slots=[], ammo={}, changes=[], note="")

    def search(*_):
        words, kind = q.get().lower().split(), dict(FILTERS)[kind_cb.get()]
        src = SOURCES[src_nb.index("current")][1] if src_nb.tabs() else "ground"
        res.delete(*res.get_children())
        hits = [(fn, e) for fn, e in weapons().items() if e["k"] != "smoke" and e.get("on")
                and e.get("src", "ground") == src and (kind is None or e["k"] == kind)
                and all(w in (fn + " " + e.get("n", "") + " " + " ".join(e["on"])).lower() for w in words)]
        hits.sort(key=lambda x: (x[1].get("cal") or 0, nice(x[0])))
        for fn, e in hits[:400]:
            res.insert("", "end", iid=fn, values=(nice(fn), kind_text(e), "%g" % e["cal"] if e.get("cal") else "",
                                                  ", ".join(e["on"])))
        count.set("%d found" % len(hits) if len(hits) <= 400 else "%d found (first 400)" % len(hits))
        buttons()
    q.trace_add("write", search)
    kind_cb.bind("<<ComboboxSelected>>", search)
    src_nb.bind("<<NotebookTabChanged>>", search)

    def picked():
        sel = res.selection()
        return (sel[0], weapons()[sel[0]]) if sel else (None, None)

    def row_change():
        """The change behind the selected row of your tank, or None."""
        sel = mine.selection()
        if not sel:
            return None, None
        iid = sel[0]
        if iid.startswith("add"):
            return iid, st["changes"][int(iid[3:])]
        return iid, next((c for c in st["changes"] if c["slot"] == iid), None)

    def buttons(*_):
        fn, e = picked()
        sel = mine.selection()
        slot = next((s for s in st["slots"] if sel and s[2] == sel[0]), None)
        add_b.state(["!disabled"] if fn and st["vehicle"] else ["disabled"])
        ok = bool(fn and slot and swappable(slot, e))
        swap_b.state(["!disabled"] if ok else ["disabled"])
        why.set("" if not fn else "Pick one of your tank's slots on the "
                "left to swap it in." if not slot else "The main gun and smoke launchers can't be swapped - pick a "
                "coaxial or machine gun slot." if not ok else "")
        fwarn.set("\n".join("\u26a0 " + x for x in finder_tips(fn, e)) if fn else "")

    def finder_tips(fn, e):
        out = []
        t, _ = tuning(fn, e)
        if t:
            radars, others = radar_extras.vehicle_sensors(wt.get(), mw)
            out += stn.needs(t, {}, radars, others)
        if e.get("src") == "air" and e["k"] in ("mg", "cannon"):
            out.append("Aircraft gun: in a slot it takes that slot's key and mount, and starts with 1000 rounds (a tank "
                       "belt would be gone in seconds)")
        if e["k"] == "cannon":
            out.append("If added on the main gun, a cannon fires together with it (main gun key)")
        main = next((x for x in st["slots"] if x[2] == "gunner0"), None)
        if e["k"] != "missile" and main and fires_missiles(main[4]):
            out.append("Your main gun fires guided missiles, so this fires from the coaxial gun's port instead "
                       "(from the barrel it would hit its own missile)")
        return out
    res.bind("<<TreeviewSelect>>", buttons)

    def show(keep=None):
        mine.delete(*mine.get_children())
        by_slot = {c["slot"]: c for c in st["changes"] if c["slot"] != "add"}
        keys = launcher_keys(st["slots"], st["changes"])[0]  # 17 Dec: the key a launcher really gets

        def added(parent):  # weapons added on the main gun: nested under it
            for i, c in enumerate(st["changes"]):
                if c["slot"] == "add":
                    e = weapons().get(c["w"], {"k": "cannon"})
                    mine.insert(parent, "end", iid="add%d" % i, text="Added", tags=("new",),
                                values=(nice(c["w"]), KEYS[keys[i]] if i in keys else added_key(e), ammo(c, e)))
        for s in st["slots"]:
            c = by_slot.get(s[2])
            label, key = GROUPS.get(s[3], s[3].title()), KEYS.get(s[3], s[3])
            if sum(1 for x in st["slots"] if x[3] == s[3]) > 1:  # 17 Dec (Dani, M1A2 SEP v2: two "Machine gun", two
                label += " - " + " ".join(nice(s[4]).split()[:2])  # "Coaxial" rows): say which - the mount's own calibre
            if c:
                ci, e = st["changes"].index(c), weapons().get(c["w"], {})
                own = weapons().get(s[4], {}).get("k") in ("missile", "rocket")
                n = c.get("n") or (COUNT[e["k"]] if ci in keys and not own else st["ammo"].get(s[2], ""))
                mine.insert("", "end", iid=s[2], text=label, tags=("new",), open=True, values=(
                    "%s  (was %s)" % (nice(c["w"]), nice(s[4])), KEYS[keys[ci]] if ci in keys else key, n))
            else:
                mine.insert("", "end", iid=s[2], text=label, open=True, values=(nice(s[4]), key, st["ammo"].get(s[2], "")))
            if s[2] == "gunner0":
                added(s[2])
        if not any(s[2] == "gunner0" for s in st["slots"]):
            added("")
        if keep and mine.exists(keep):
            mine.selection_set(keep)
        tip.set(st["note"] or ("Orange = your changes. Select one to set its ammo or undo it." + (
            " The 2nd gun key fires together with the main gun unless it has its own key in the game's controls."
            if "secondary" in keys.values() else "") if st["changes"] else
                "Pick a weapon on the right and add it on the main gun, or select a coaxial / machine gun slot here "
                "and swap one in."))
        on_mine()

    def tune_load():
        """The tuning boxes for the selected change: its weapon's values (yours where set), greyed out when it has none."""
        iid, c = row_change()
        e = weapons().get(c["w"], {}) if c else {}
        t, _ = tuning(c["w"], e) if c else (None, None)
        tst["c"] = c if t else None
        mine = (c or {}).get("tune", {})
        te = stn.guided_entry(t, mine, plane=False) if t else {}
        d = stn.wt_defaults(te) if t else {}
        tst["busy"] = True
        for k, *_ in fields:
            tst["shown"][k] = "%g" % d[k] if d.get(k) is not None else ""
            fv[k].set("%g" % mine[k] if k in mine else tst["shown"][k])
            boxes[k].state(["!disabled"] if k in d else ["disabled"])
        tst["donors"] = {"Auto (best match)": ""}
        for src in stn.wtable().get("guides", {}).get(mine.get("guide"), {}).values():
            tst["donors"].setdefault(stn.donor_name(mw, src), src)
        d_cb["values"] = list(tst["donors"])
        gv.set(mine.get("guide") or "Stock")
        dv.set(next((n for n, x in tst["donors"].items() if x == mine.get("donor")), "Auto (best match)"))
        g_cb.state(["!disabled"] if t and t.get("gd") else ["disabled"])
        d_cb.state(["!disabled"] if t and t.get("gd") and mine.get("guide") else ["disabled"])
        tst["busy"] = False
        r = (stn.needs(t, mine, *radar_extras.vehicle_sensors(wt.get(), mw)) + stn.recommend(t, mine, plane=False)) if t else []
        tips.set("Recommended:\n" + "\n".join("\u2022 " + x for x in r) if r else "")
        tnote.set("" if t else "Added missiles and rockets only." if not c or e.get("k") not in ("missile", "rocket")
                  else "This one can't be tuned (a launcher holding another weapon).")
        if t and not t.get("gd"):
            tnote.set("Unguided: Guidance can't be added (a seeker on a dumb rocket made it wobble, 23 Nov).")
        elif t and mine.get("guide"):
            src, dn = stn.donor_of(t, mine, plane=False)
            need = {"radar": " It needs a radar lock: give your tank a radar (Radar tab).",
                    "laser": " A laser seeker needs the target lit by a designator."}.get(dn["t"] if dn else "", "")
            tnote.set("Guidance from %s.%s Check it in game: borrowed guidance is tuned for its own missile."
                      % (stn.donor_name(mw, src), need) if src else "")

    def tune_set(*_):
        c = tst["c"]
        if tst["busy"] or not c:
            return
        t, _ = tuning(c["w"], weapons()[c["w"]])
        old = dict(c.get("tune", {}))
        mine = {k: x for k, x in old.items() if k in ("guide", "donor")}
        new_g = None if gv.get() == "Stock" else gv.get()
        src = tst["donors"].get(dv.get(), "") if new_g == old.get("guide") else ""
        mine.pop("guide", None); mine.pop("donor", None)
        if new_g:
            mine["guide"] = new_g
        if src:
            mine["donor"] = src
        swapped = (mine.get("guide"), mine.get("donor")) != (old.get("guide"), old.get("donor"))
        d = stn.wt_defaults(stn.guided_entry(t, mine, plane=False))
        try:
            for k, *_ in fields:
                x = fv[k].get().strip()
                if k in d and x not in ("", tst["shown"].get(k)) and not (swapped and k in ("lock", "track", "rate", "lrange", "apg")):
                    mine[k] = float(x)
        except ValueError:
            return
        if mine:
            c["tune"] = mine
        else:
            c.pop("tune", None)
        tune_load()

    def tune_reset():
        if tst["c"]:
            tst["c"].pop("tune", None)
            tune_load()
    g_cb.bind("<<ComboboxSelected>>", tune_set)
    d_cb.bind("<<ComboboxSelected>>", tune_set)

    def on_mine(*_):
        iid, c = row_change()
        tune_load()
        gun_load()
        n_box.state(["!disabled"] if c else ["disabled"])
        if c:
            e = weapons().get(c["w"], {"k": "cannon"})
            n_var.set(c.get("n") or (ammo(c, e) if c["slot"] == "add" else st["ammo"].get(c["slot"], 500)))
        buttons()
    mine.bind("<<TreeviewSelect>>", on_mine)

    def add(how):
        fn, e = picked()
        if not fn or not st["vehicle"]:
            return
        if how == "add":
            old = []
            if e["k"] in ("missile", "rocket"):  # 5 Dec: two on one key -> R found no homing missile. 17 Dec: two
                old = [c for c in st["changes"] if c["slot"] == "add"  # keys (ATGM, secondary), so two launchers
                       and weapons().get(c["w"], {}).get("k") in ("missile", "rocket")]
                old = old[:-1] if len(old) >= 2 else []
                st["changes"] = [c for c in st["changes"] if c not in old]
            st["changes"].append({"w": fn, "slot": "add"})
            show("add%d" % (len(st["changes"]) - 1))
            if e["k"] in ("missile", "rocket") and old:
                tip.set("%s replaced %s - two added launchers at most (ATGM key + secondary key)." % (nice(fn), nice(old[0]["w"])))
        else:
            slot = mine.selection()[0]
            new = {"w": fn, "slot": slot}
            if e.get("src") == "air":  # an aircraft gun empties a tank's MG belt in seconds
                new["n"] = AIR_GUN_AMMO
            st["changes"] = [c for c in st["changes"] if c["slot"] != slot] + [new]
            show(slot)

    def set_ammo():
        iid, c = row_change()
        try:
            n = int(n_var.get())
        except (tk.TclError, ValueError):
            return
        if c and 1 <= n <= 5000 and c.get("n") != n:
            c["n"] = n
            show(iid)

    def remove():
        iid, c = row_change()
        if c:
            st["changes"].remove(c)
            show()

    def clear():
        st["changes"] = []
        show()

    def refresh():
        v = mw.player_vehicle(wt.get(), GROUND)
        p = os.path.join(wt.get(), TANK)
        found = v != GROUND and os.path.isfile(p)
        st["vehicle"] = v if found else None
        st["slots"], st["ammo"] = [], {}
        if found:
            with open(p, encoding="utf-8", errors="replace") as fh:
                # the Ammo step's lines out as well: its changed "bullets" lines must not show as the stock numbers
                lines = __import__("ammo_swap").strip(strip(fh.read())).split("\n")
            st["slots"] = slots(lines)[1]
            st["ammo"] = {s[2]: value(lines, s[0], s[1], "bullets") or "" for s in st["slots"]}
        try:
            import skins
            name = skins.nice(v)
        except Exception:
            name = v
        left.configure(text="Your tank: %s" % name if found else "Your tank")
        st["note"] = ("" if found else "Not set yet - Apply a ground test drive in Ask3lad's app, then 'Reload vehicles'.")
        if not weapons():
            st["note"] = "ground_weapons.json is missing from the data folder."
        st["changes"] = [dict(c) for c in mw.load_app_settings().get("tank_weapons", {}).get(v, [])] if found else []
        g_load(None)  # nothing typed for the vehicle before may land on this one
        gst["v"] = {k: dict(x) for k, x in mw.load_app_settings().get("tank_guns", {}).get(v, {}).items()} if found else {}
        names = {s[2]: s for s in st["slots"]}  # drop what can't work any more (e.g. a missile in a gun slot)
        st["changes"] = [c for c in st["changes"] if c.get("w") in weapons() and (
            c["slot"] == "add" or (c["slot"] in names and swappable(names[c["slot"]], weapons()[c["w"]])))]
        show()
        search()

    def save():
        if not st["vehicle"]:
            return
        tw = mw.load_app_settings().get("tank_weapons", {})
        if st["changes"]:
            tw[st["vehicle"]] = st["changes"]
        else:
            tw.pop(st["vehicle"], None)
        g_flush()
        on = {x[4][:-4] for x in st["slots"]} | {c["w"][:-4].lower() for c in st["changes"]}
        gst["v"] = {k: x for k, x in gst["v"].items() if k in on}  # a weapon no longer on the tank: its values go
        tg = mw.load_app_settings().get("tank_guns", {})
        if gst["v"]:
            tg[st["vehicle"]] = gst["v"]
        else:
            tg.pop(st["vehicle"], None)
        mw.save_app_settings(tank_weapons=tw, tank_guns=tg)

    return refresh, save
