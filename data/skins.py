"""Additional Vehicle Customization tab: camos and a radar for your own vehicles.
Radar: any ground radar set of the game on your ground vehicle (written into Ask3lad's copy of the tank file).
Camo: one of the game's own camos on your vehicle (also ones you don't own - checked in game 10 Dec, nothing else running).
The camo is written into Ask3lad's own test drive missions (your "You" unit), so his test drives and every
Map Writer / Air Battle / Ground Battle mission made from them wear it. It's remembered per vehicle.
8 Dec (Dani): an Apply in Ask3lad's app is a clean reset - what it wipes isn't put back, and those picks are
forgotten (check_reset).
10 Dec: the support aircraft's camo is picked here too (support_camo.py - a hidden aircraft in the missions)."""
import hashlib, os, re
import tkinter as tk
from tkinter import ttk

import air_battle

NONE = "(no override - Ask3lad's skin)"
NONE_R = "(no override - the vehicle's own)"
GROUND = "ask3lad_ground_player"
TM = "mw_"  # a camo borrowed from another vehicle
SLOTS = [("Ground", "ask3lad_ground_player"), ("Air", "ask3lad_air_player"), ("Naval", "ask3lad_naval_player")]


def camos(vehicle):
    """The camos of your own vehicle that can work. 10 Dec: DOWNLOADABLE camos are left out - 192 ground ones (e-sport
    patterns, special paint jobs) and nearly every aircraft camo. The game looks those up by the real vehicle's
    file name, so on Ask3lad's copy they showed the default camo, and the hidden-carrier trick of the support
    aircraft can't help: the game always loads the player's own vehicle first (tested twice in game, 10 Dec).
    The list comes from the same index as the support aircraft's (air_camos.json, "#hidden")."""
    all_ = air_battle.DATA.get("skins", {}).get(vehicle.lower(), [])
    try:
        hidden = __import__("support_camo").data().get("#hidden", {}).get(vehicle.lower(), ())
    except Exception:
        hidden = ()
    return [c for c in all_ if c not in hidden]


def borrowed(vehicle):
    """Tank camo patterns of other vehicles that can be put on this one, as picks ("mw_<pattern texture>")."""
    d = air_battle.DATA
    base = d.get("camo_base", {}).get(vehicle.lower())
    return [TM + t for t in d.get("camo_pool", {}) if t + "*" != base] if base else []


def camo_label(vehicle, skin):
    """The camo's in-game name with its internal name, e.g. 'Winter camouflage  [winter]'."""
    if skin.startswith(TM):
        t = skin[len(TM):]
        name = air_battle.DATA.get("camo_pool", {}).get(t) or "plain " + t.replace("_camo_", " ").replace("_", " ")
        return "Borrowed: %s  [%s]" % (name, t)
    n = air_battle.DATA.get("skin_names", {})
    name = n.get(vehicle.lower() + "/" + skin) or n.get(skin) or skin.replace("_", " ").capitalize()
    return "%s  [%s]" % (name, skin)


def about(vehicle, skin):
    if skin.startswith(TM):
        return "A camo pattern from another vehicle, painted onto yours."
    d = air_battle.DATA.get("skin_desc", {})
    return d.get(vehicle.lower() + "/" + skin) or d.get(skin) or ""


def nice(vehicle):
    d = air_battle.DATA
    v = d.get("tanks", {}).get(vehicle) or d.get("aircraft", {}).get(vehicle) or {}
    return v.get("name") or vehicle


def set_skin(text, skin):
    """Put skin:t into the props of every "You" unit of Ask3lad's player classes. Returns the new text."""
    def one(m):
        b = m.group(0)
        if not re.search(r'unit_class:t="ask3lad_\w+_player"', b):
            return b
        b = re.sub(r'\n\s*skin:t="[^"]*"', "", b)
        if not skin:
            return b
        return re.sub(r"(\n([ \t]*)props\{\n)", lambda p: p.group(1) + p.group(2) + '  skin:t="%s"\n' % skin, b, count=1)
    return re.sub(r'(?ms)^  \w+\{\n    name:t="You"\n.*?^  \}\n', one, text)


def you_skin(raw):
    """The skin on the first "You" unit of a mission ('' if none) - a quick look, no parsing of the whole file."""
    i = raw.find('name:t="You"')
    j = raw.find("\n  }", i)
    m = re.search(r'\n\s*skin:t="([^"]*)"', raw[i:j]) if i >= 0 and j > i else None
    return m.group(1) if m else ""


def apply_skins(wt, mw, drop=()):
    """Write the remembered camo of each of your vehicles into Ask3lad's missions and (10 Dec) into the battles and
    Map Writer missions you already built, so a new pick needs no rebuild. Returns files changed."""
    picks = mw.load_app_settings().get("skins", {})
    if not (picks or drop):
        return 0
    want = {cls: picks.get(mw.player_vehicle(wt, cls)) for _, cls in SLOTS}
    changed = 0
    files = []
    for sub in ("Ask3lad", getattr(mw, "OUT_FOLDER", "Ask3lad_MapWriter")):
        folder = os.path.join(wt, "UserMissions", sub)
        files += [os.path.join(folder, fn) for fn in (os.listdir(folder) if os.path.isdir(folder) else [])]
    for p in sorted(files, key=os.path.getmtime):  # oldest first: his last-written mission stays the newest
        fn = os.path.basename(p)
        if not fn.endswith(".blk"):
            continue
        try:
            with open(p, encoding="utf-8", errors="replace", newline="") as fh:
                raw = fh.read()
        except OSError:
            continue
        m = re.search(r'unit_class:t="(ask3lad_\w+_player)"', raw)
        skin = want.get(m.group(1)) if m else None
        has = you_skin(raw)  # 10 Dec: what "You" wears, not "is the name anywhere in the file"
        if not skin and has and has in drop:
            skin = None  # pick cleared in the tab: take our camo line out again
        elif not skin or has == skin:
            continue
        crlf = "\r\n" in raw
        new = set_skin(raw.replace("\r\n", "\n"), skin)
        if new.count("{") != new.count("}") or (skin and 'skin:t="%s"' % skin not in new):
            continue
        new = new.replace("\n", "\r\n") if crlf else new
        mode = os.stat(p).st_mode
        try:
            os.chmod(p, mode | 0o200)  # his files may be read-only
            mw.write_atomic(p, new)
            changed += 1
        except OSError:
            pass
        finally:
            try:
                os.chmod(p, mode)
            except OSError:
                pass
    return changed


def radar_sets():
    return {r["name"]: r["sensors"] for r in air_battle.DATA.get("radars", [])}


ORIG = "//MW-orig "  # the vehicle's own radar entries, kept as comments so "no override" can put them back


def _split_radar(text):
    """-> (text without its sensors block and our radar lines, its other sensors, the vehicle's own radars)."""
    files = set(air_battle.DATA.get("radar_files", []))
    saved = [l[len(ORIG):] for l in text.split("\n") if l.startswith(ORIG)]
    ours_in = "// Map Writer radar:" in text
    keep, own = [], []
    m = re.search(r"(?ms)^sensors\s*\{\n(.*?)^\}\n?", text)
    if m:
        for e in re.findall(r"(?ms)^[ \t]+sensor\s*\{\n.*?^[ \t]+\}\n", m.group(1)):
            b = re.search(r'blk:t\s*=\s*"[^"]*?([^"/]+)\.blk"', e)
            (own if b and b.group(1).lower() in files else keep).append(e)
        text = text[:m.start()] + text[m.end():]
    if ours_in:  # the radars in the file are ours: the vehicle's own are the saved comment lines
        own = ["".join(l + "\n" for l in saved)] if saved else []
    text = re.sub(r"(?m)^(// Map Writer radar:|%s).*\n" % re.escape(ORIG), "", text).rstrip() + "\n"
    return text, keep, own


# 8 Dec: the vehicle's whole sensors block is kept behind SAVED in the place it was, and our block goes there too, so
# taking the override out gives back the file exactly as it was (before, the block was rebuilt at the file's end and
# a switch back and forth lost blank lines). Files written the old way (ORIG lines) still come out with the old code.
SAVED = "//MW-sens "
NO_BLOCK = "//MW-sens-none"


def set_radar(text, name, sensors):
    """Replace the radars in a tank file's sensors block (other sensors, like laser warning, stay)."""
    text = clear_radar(text)
    m = re.search(r"(?ms)^sensors\s*\{\n.*?^\}\n?", text)
    block = m.group(0) if m else ""
    keep = _split_radar(block)[1] if block else []
    if block and not block.endswith("\n"):
        block += "\n"
    saved = "".join(SAVED + l + "\n" for l in block.split("\n")[:-1]) if block else NO_BLOCK + "\n"
    ours = "".join("\tsensor {\n" + "".join("\t\t%s\n" % l for l in s) + "\t}\n" for s in sensors)
    new = "// Map Writer radar: %s\n%ssensors {\n%s%s}\n" % (name, saved, "".join(keep), ours)
    if m:
        return text[:m.start()] + new + text[m.start() + len(m.group(0)):]
    return text + ("" if text.endswith("\n") or not text else "\n") + new


def clear_radar(text):
    """Take our radar out again and put the vehicle's own back."""
    if "// Map Writer radar:" not in text:
        return text
    m = re.search(r"(?ms)^// Map Writer radar:[^\n]*\n((?:%s[^\n]*\n|%s\n)+)sensors\s*\{\n.*?^\}\n" % (
        re.escape(SAVED), re.escape(NO_BLOCK)), text)
    if m:
        saved = m.group(1)
        old = "" if saved.startswith(NO_BLOCK) else "".join(l[len(SAVED):] + "\n" for l in saved.split("\n")[:-1])
        return text[:m.start()] + old + text[m.end():]
    text, keep, own = _split_radar(text)  # written the old way
    body = "".join(keep) + "".join(own)
    return text + ("\nsensors {\n%s}\n" % body if body else "")


def _patch_tank(wt, mw, change):
    """Run change(text, vehicle) on Ask3lad's copy of your tank file. Returns True if the file changed."""
    p = os.path.join(wt, "content", "pkg_local", "gameData", "units", "tankModels", GROUND + ".blk")
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8", errors="replace", newline="") as fh:
        raw = fh.read()
    text = raw.replace("\r\n", "\n")
    new = change(text, mw.player_vehicle(wt, GROUND))
    if new == text or new.count("{") != new.count("}"):
        return False
    mw.write_atomic(p, new.replace("\n", "\r\n") if "\r\n" in raw else new)
    return True


def apply_radar(wt, mw):
    """Put the remembered radar on your ground vehicle (Ask3lad's copy of it); none picked: the vehicle's own."""
    import radar_extras  # 8 Dec: Radar Tuning / HUD options of the picked radar, extra sensors

    def change(text, v):
        name = mw.load_app_settings().get("radars", {}).get(v)
        sensors = radar_sets().get(name)
        text = radar_extras.strip(text)
        text = set_radar(text, name, radar_extras.tuned(wt, mw, v, sensors)) if sensors else clear_radar(text)
        c = radar_extras.cfg(mw, v)
        return radar_extras.controls(radar_extras.add(text, c.get("extras", [])), c)
    return _patch_tank(wt, mw, change)


def apply_borrowed(wt, mw):
    """A borrowed camo isn't on your tank's own camo list: add it there (Ask3lad's copy of the tank file)."""
    def change(text, v):
        pick = mw.load_app_settings().get("skins", {}).get(v) or ""
        base = air_battle.DATA.get("camo_base", {}).get(v.lower())
        mark = "// Map Writer camo: %s\n" % pick
        if pick.startswith(TM) and base and mark in text:
            return text
        text = re.sub(r"(?ms)^// Map Writer camo:.*?^\}\n", "", text)
        if not pick.startswith(TM) or not base:
            return text
        return text.rstrip() + "\n\n" + mark + ('skin {\n\tname:t = "%s"\n\treplace_tex {\n\t\tfrom:t = "%s"\n'
                                                 '\t\tto:t = "%s*"\n\t}\n}\n' % (pick, base, pick[len(TM):]))
    return _patch_tank(wt, mw, change)


ERRORS = []  # what went wrong in the last apply_all, one line per feature (8 Dec: shown in the status bar)
NOTES = {}  # the last apply_all's notes per feature (Weapons: what went in, what was skipped)


def apply_all(wt, mw, drop=()):
    """Camos and radar, as remembered (our Apply buttons, and Map Writer missions). drop: camos just cleared.
    A feature that fails doesn't stop the others; its error goes into ERRORS."""
    del ERRORS[:]
    NOTES.clear()
    n = apply_skins(wt, mw, drop)

    def weapons():
        changed, NOTES["Weapons"] = __import__("tank_weapons").apply(wt, mw)
        return changed
    r = False
    steps = [("Radar", lambda: apply_radar(wt, mw)), ("Borrowed camo", lambda: apply_borrowed(wt, mw)),
             # any weapon on your ground vehicle - its own lines, after the radar
             ("Weapons", weapons),
             # any shell in the main gun - after the weapons, it copies the main gun they leave
             ("Ammo", lambda: __import__("ammo_swap").apply(wt, mw)),
             # 19 Dec: the crew's language - one line of its own
             ("Crew voice", lambda: __import__("crew_voice").apply(wt, mw)),
             # 28 Dec: the vehicle's real modules (laser rangefinder...) - after the weapons, it compares their lists
             ("Modules", lambda: __import__("real_modules").apply(wt, mw)),
             # takes the old Tuning page's lines off (the page itself is gone, Ask3lad's app does it)
             ("Tank tuning", lambda: __import__("tank_tuning").apply(wt, mw)),
             ("Support Aircraft", lambda: __import__("support_loadout").apply(wt, mw)),
             # its flight options - after the loadout, which rewrites the file
             ("Support Tuning", lambda: __import__("support_tuning").apply(wt, mw)),
             # 10 Dec: a game camo on the support aircraft - last, the other two rewrite its file
             ("Support camo", lambda: __import__("support_camo").apply(wt, mw))]
    for name, fn in steps:
        try:
            r = fn() or r
        except Exception as e:
            ERRORS.append("%s: %s" % (name, e))
    return n, r


REFRESH = []  # the pages to reload when check_reset forgets picks
PICK_NAMES = {"radars": "radar", "radar_tune": "radar options and extra sensors", "tank_weapons": "weapons",
              "tank_ammo": "ammo", "skins": "camo", "crew_voice": "crew voice", "tank_guns": "gun values",
              "modules_off": "modules taken off"}
TANK_KEYS = ("radars", "radar_tune", "tank_weapons", "tank_ammo", "skins", "crew_voice", "tank_guns", "modules_off")  # the picks kept per ground vehicle
SUPPORT_KEYS = ("support_loadout", "support_tuning", "support_camo")  # ... and per support aircraft
RESET = {"tank": ("units", "tankModels", GROUND + ".blk"), "support": ("flightModels", "ask3lad_ground_support.blk")}


def check_reset(wt, mw):
    """8 Dec (Dani): Ask3lad's Apply is a clean reset. If his app rewrote your tank or support aircraft file (it isn't
    what we wrote last, map_writer.write_atomic keeps that) or took a camo out of his missions, forget those
    Customization picks. Returns the message ('' if nothing happened)."""
    if not hasattr(mw, "OURS"):  # an older EXE doesn't keep what it wrote: can't tell his Apply from ours
        return ""
    s = mw.load_app_settings()
    ours, hit = dict(s.get("ours", {})), set()
    for k, rel in RESET.items():
        try:
            with open(os.path.join(wt, "content", "pkg_local", "gameData", *rel), "rb") as f:
                h = hashlib.md5(f.read()).hexdigest()
        except OSError:
            continue
        if ours.get(k) != h:
            if k in ours:  # the first time we only remember it
                hit.add(k)
            ours[k] = h
    gone, keys = [], TANK_KEYS
    if "tank" in hit:
        v = mw.player_vehicle(wt, GROUND)
        if any(v in s.get(x, {}) for x in keys):
            # 18 Dec (Dani: "it should still forget, but warn clearly" - a lost radar pick cost a test): say WHAT
            what = [PICK_NAMES[x] for x in keys if v in s.get(x, {})]
            gone.append("%s (%s)" % (nice(v), ", ".join(what)))
            for x in keys:
                s.get(x, {}).pop(v, None)
        try:  # 17 Dec: his missions' ammo slots are his again (the originals we kept are the old vehicle's)
            __import__("ammo_swap").his_apply(wt, mw)
            __import__("real_modules").his_apply(wt, mw)  # 28 Dec: and what he made of applyAllMods
        except Exception:
            pass
    if "support" in hit:
        r = __import__("support_loadout").read_support(wt)
        if r and any(r[3] in s.get(x, {}) for x in SUPPORT_KEYS):
            gone.append(nice(r[3]) + " (support aircraft)")
            for x in SUPPORT_KEYS:
                s.get(x, {}).pop(r[3], None)
    folder = os.path.join(wt, "UserMissions", "Ask3lad")  # camos of your other vehicles: gone from his missions
    for _, cls in SLOTS:
        v = mw.player_vehicle(wt, cls)
        pick = s.get("skins", {}).get(v)
        for fn in (os.listdir(folder) if pick and os.path.isdir(folder) else []):
            try:
                raw = open(os.path.join(folder, fn), encoding="utf-8", errors="replace").read() if fn.endswith(".blk") else ""
            except OSError:
                continue
            if 'unit_class:t="%s"' % cls in raw and 'skin:t="%s"' % pick not in raw:
                s["skins"].pop(v, None)
                gone.append(nice(v) + " (camo)")
                break
    if ours == s.get("ours") and not gone:
        return ""
    s["ours"] = ours
    mw.save_app_settings(**s)
    if "tank" in hit:
        # 28 Dec (Dani: after his Apply a battle built before had the old vehicle's shell and module list -
        # "Cannot find modification block", empty ammo): what is left of our settings goes on right away, as if
        # Apply had been pressed - the Map Writer's battles get his loadout and his modules switch again
        try:
            apply_all(wt, mw)
        except Exception:
            pass
    if not gone:
        return ""
    for f in REFRESH:
        try:
            f()
        except Exception:
            pass
    return ("Ask3lad's Apply reset %s to stock - the picks for it are cleared here. Pick them again in "
            "Customization and press Apply to put them back." % ", ".join(gone))


OUR_MARKS = r"Map Writer|//MW-|NDX-"  # every line we add to Ask3lad's files carries one of these


def reset_vehicle(wt, mw):
    """10 Dec (Dani): one button that takes everything of ours off your ground vehicle and its support aircraft -
    camo, radar and its tuning, weapons, ammo, support loadout / tuning / camo - and forgets those picks.
    -> (text, level) like apply_report, checked in the two files themselves."""
    s = mw.load_app_settings()
    v = mw.player_vehicle(wt, GROUND)
    r = __import__("support_loadout").read_support(wt, raw=True)
    air = r[3] if r else None
    drop = {s.get("skins", {}).get(v)} - {None}
    for keys, name in ((TANK_KEYS, v), (SUPPORT_KEYS, air)):
        for k in keys:
            if isinstance(s.get(k), dict):
                s[k].pop(name, None)
    mw.save_app_settings(**s)
    cv = __import__("crew_voice")
    cv.fix_on[0] = False  # 20 Dec: stock means stock - the crew's "loaded" fix comes back with your next Apply
    rm = __import__("real_modules")
    rm.stock[0] = True  # 28 Dec: and the modules' own weapon lists (the name file is not the vehicle's: it stays)
    try:
        apply_all(wt, mw, drop)
    finally:
        cv.fix_on[0], rm.stock[0] = True, False
    left = []
    for label, rel in (("tank", RESET["tank"]), ("support aircraft", RESET["support"])):
        try:
            with open(os.path.join(wt, "content", "pkg_local", "gameData", *rel), encoding="utf-8", errors="replace") as fh:
                n = len(re.findall(OUR_MARKS, fh.read()))
        except OSError:
            continue
        if n:
            left.append("%d line(s) of ours still in the %s file" % (n, label))
    for f in REFRESH:
        try:
            f()
        except Exception:
            pass
    what = nice(v) + (" and its support aircraft (%s)" % nice(air) if air else "")
    if left or ERRORS:
        return "\u26a0 Reset of %s not complete: %s%s" % (what, "; ".join(left), errors_text()), "error" if ERRORS else "warn"
    return "\u2713 Reset done: %s - back to what Ask3lad's app wrote, picks cleared, checked in the files." % what, "ok"


def apply_report(wt, mw, n, r):
    """(text, level) after an Apply on this page: what is in your tank file now, checked in the file itself.
    level: "ok" (everything checked), "warn" (something you set isn't there / was skipped), "error" (a feature failed)."""
    import radar_extras, tank_weapons
    s = mw.load_app_settings()
    v = mw.player_vehicle(wt, GROUND)
    p = os.path.join(wt, "content", "pkg_local", "gameData", "units", "tankModels", GROUND + ".blk")
    if v == GROUND or not os.path.isfile(p):
        msg = "Applied - camos on %d mission file(s). No ground vehicle yet: Apply a ground test drive in Ask3lad's " \
              "app, then 'Reload vehicles'." % n
        return (msg + errors_text(), "error" if ERRORS else "warn")
    with open(p, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    ok, bad = [], []
    failed = {e.split(":")[0] for e in ERRORS}  # a feature that failed is reported by its error, not checked
    part = {"Radar": "Radar", "Extra sensors": "Radar", "Radar screen": "Radar", "3rd-person lock": "Radar",
            "Weapons": "Weapons", "Ammo": "Ammo"}

    def check(label, there, fine, missing):
        if part.get(label) not in failed:
            (ok if there else bad).append("%s: %s" % (label, fine if there else missing))
    camo = s.get("skins", {}).get(v)
    ok.append("Camo: %s" % ("%s on %d mission(s)" % (camo.split("/")[-1], n) if camo else "own"))
    pick = s.get("radars", {}).get(v)
    rc = radar_extras.cfg(mw, v)
    if pick:
        tuned = rc.get("on") or any(rc.get(k) for k, _, _ in radar_extras.FLAGS)
        check("Radar", "// Map Writer radar: %s\n" % pick in text and (not tuned or radar_extras.DIR in text),
              pick.split(" - ")[0] + (", tuned" if tuned else ""), "%s is NOT in the tank file" % pick.split(" - ")[0])
    elif rc.get("on"):
        bad.append("Radar Tuning: needs a radar picked above (nothing to tune)")
    ex = rc.get("extras", [])
    if ex:
        got = sum(1 for l in text.split("\n") if "blk:t" in l and l.rstrip().endswith(radar_extras.MARK.strip()))
        check("Extra sensors", got == len(ex), "%d added" % got, "%d of %d in the tank file" % (got, len(ex)))
    if rc.get("screen"):
        check("Radar screen", re.search(r"(?m)^antiAirComplexMenu\s*\{", text), "on", "NOT in the tank file")
    if rc.get("aa"):  # 18 Dec ("tpv", the third person lock, is gone: it never worked)
        check("Anti-air vehicle", re.search(r'(?m)^expClass:t\s*=\s*"exp_SPAA"', text), "on", "NOT in the tank file")
    ch = s.get("tank_weapons", {}).get(v, [])
    if ch:
        notes = NOTES.get("Weapons", [])
        skipped = [x for x in notes if "skipped" in x or "can't" in x]
        done = len(ch) - len(skipped)
        if done:
            check("Weapons", tank_weapons.MARK.strip() in text, "%d change(s) in" % done, "NOT in the tank file")
        bad += ["Weapon skipped - %s" % re.sub(r"\s*\(skipped\)$", "", x) for x in skipped]
    am = s.get("tank_ammo", {}).get(v)
    if am and (any(x is not None for x in (am.get("slots") or []) + (am.get("n") or [])) or am.get("cap")):
        check("Ammo", "// NDX-ammo" in text, "your shells in", "NOT in the tank file")
    if s.get("tank_guns", {}).get(v):  # 19 Dec: the guns' own numbers (Weapons page), written by the Ammo step
        check("Gun values", "// NDX-ammo" in text, "yours in", "NOT in the tank file")
    cv = __import__("crew_voice")  # 19 Dec: the crew's language
    lang = cv.language(mw, v)
    if lang and "Crew voice" not in failed:
        there = 'specialSpeechLanguage:t = "%s"%s' % (lang, cv.MARK) in text
        (ok if there else bad).append("Crew voice: %s" % (cv.NAME[lang] if there else "NOT in the tank file"))
    rm = __import__("real_modules")  # 28 Dec: the vehicle's real modules
    if "Modules" not in failed:
        if rm.on(mw) != rm.active(wt):
            bad.append("Modules: the game's name file is NOT as set")
        elif rm.restart[0]:
            bad.append("Modules switched %s - restart War Thunder once for it to count" % ("on" if rm.on(mw) else "off"))
        elif rm.on(mw):
            n_off = len(rm.in_file(wt)) - len(rm.kept(wt, mw, v) or rm.in_file(wt))
            ok.append("Modules: on" + (", %d taken off" % n_off if n_off else ""))
    try:  # 10 Dec: the support aircraft's camo, checked in its own file
        sc = __import__("support_camo").state(wt, mw)
        if sc and "Support camo" not in failed:
            (bad if sc.startswith("!") else ok).append(sc.lstrip("! ").capitalize())
    except Exception:
        pass
    head = "\u2713 Applied to your %s - checked in the tank file, all there." % nice(v)
    if bad or ERRORS:
        head = "\u26a0 Applied to your %s, but:" % nice(v)
    lines = [head, "   ".join(ok)] + (["   ".join(bad)] if bad else []) + (["Problem - " + "; ".join(ERRORS)] if ERRORS else [])
    return "\n".join(lines), "error" if ERRORS else "warn" if bad else "ok"


def errors_text():
    """One line for a status bar, or "" when everything went through."""
    return ("  Problem - " + "; ".join(ERRORS)) if ERRORS else ""


def dress(wt, text, mw):
    """For a mission the Map Writer is building: make sure the tank file has your radar / borrowed camo,
    and put your camo on the "You" unit. A fresh Apply in Ask3lad's app wins: check_reset first."""
    check_reset(wt, mw)
    apply_all(wt, mw)
    picks = mw.load_app_settings().get("skins", {})
    for _, cls in SLOTS:
        skin = picks.get(mw.player_vehicle(wt, cls)) if 'unit_class:t="%s"' % cls in text else None
        if skin:
            new = set_skin(text, skin)
            if new.count("{") == new.count("}"):
                text = new
    try:  # your shells in the "You" tank's ammo slots (Ammo page)
        import ammo_swap
        text = ammo_swap.dress(wt, text, mw)
    except Exception:
        pass
    try:  # 28 Dec: only the modules you left ticked (Modules page)
        new = __import__("real_modules").dress(wt, text, mw)
        if new.count("{") == new.count("}"):
            text = new
    except Exception:
        pass
    try:  # the hidden aircraft that carries the support aircraft's camo (10 Dec)
        import support_camo
        new = support_camo.dress(text, *support_camo.pick(wt, mw))
        if new.count("{") == new.count("}"):
            text = new
    except Exception:
        pass
    return text


def build_tab(parent, wt, mw):
    # 24 Nov: sub-tabs (Camo / Radar / Weapons / Ammo (6 Dec) / Shell icons; a Tuning page lived here briefly on 26 Nov) instead of one long page; Apply stays at the bottom
    outer = parent
    import ui  # 26 Nov: the page style - title line, tabs of settings rows, Apply in the bottom bar
    ui.page_title(outer, "Customization", "your own vehicles")
    ui.hint(outer, "Extras for your own vehicles. They go into Ask3lad's files, so his test drives and every Map Writer "
            "mission use them. Note: an Apply in Ask3lad's app wipes these changes - your vehicle goes back to stock and its picks here are cleared.").pack(anchor="w", padx=12, pady=(0, 6))
    bar = ui.bottom_bar(outer)
    left, _ = ui.body(outer)
    pages = ui.steps(left, ["Camo", "Radar", "Weapons", "Ammo", "Crew voice", "Modules", "Shell icons"], numbered=False)
    info = tk.StringVar()

    p = pages["Camo"]
    ui.hint(p, "One of the game's own camos, by its in-game name (internal name in brackets) - also ones you don't own. "
            "Apply also puts it on the battles you already built. Ground vehicles can "
            "also borrow any other tank's camo pattern ('Borrowed: ...' at the end of the list). 'No override' takes it "
            "out again. Camos the game downloads on demand (most aircraft camos, e-sport patterns) can't show on your own "
            "vehicle and are not listed. Support aircraft: any of its game camos - Apply puts a hidden aircraft "
            "that carries the camo into Ask3lad's and your Map Writer missions.").pack(anchor="w", pady=(0, 6))
    ui.section(p, "Camo", first=True)
    rows = []
    for label, cls in SLOTS:
        name = tk.StringVar()
        cb = ttk.Combobox(ui.row(p, label, var=name), state="readonly", width=48); cb.pack()
        rows.append((cls, name, cb))
    sname = tk.StringVar()  # 10 Dec: the support aircraft of your ground vehicle (support_camo.py)
    scb = ttk.Combobox(ui.row(p, "Support aircraft", var=sname), state="readonly", width=48); scb.pack()
    scb.vehicle, scb.ids = None, {}
    desc = tk.StringVar()
    ttk.Label(p, textvariable=desc, justify="left", wraplength=900, foreground="#8d9099").pack(anchor="w", pady=(6, 0))

    def show(cb):
        skin = cb.ids.get(cb.get())
        desc.set(about(cb.vehicle, skin) if skin else "")
    for cb in [r[2] for r in rows] + [scb]:
        cb.bind("<<ComboboxSelected>>", lambda e, cb=cb: show(cb))

    p = pages["Radar"]
    ui.hint(p, "Give your ground vehicle any ground radar in the game, even if it has none. Gun lead uses your own "
            "gun's ballistics, so any radar works with any calibre. The number is the radar's detection range; "
            "'search + track' sets keep scanning while locked.").pack(anchor="w", pady=(0, 6))
    ui.section(p, "Radar (ground vehicle)", first=True)
    rname = tk.StringVar()
    rcb = ttk.Combobox(ui.row(p, "Ground", var=rname), state="readonly", width=48); rcb.pack()
    ttk.Label(p, justify="left", foreground="#8d9099", text=(
        "'No override' puts the vehicle's own radar back. Battles built earlier keep theirs until rebuilt.")
              ).pack(anchor="w", pady=(6, 0))
    rsec = None
    try:  # Radar Tuning, HUD options, extra sensors (radar_extras.py, 8 Dec)
        import radar_extras
        rsec = radar_extras.build_section(p, mw, pick=lambda: rcb.get(), none=NONE_R)
        rcb.bind("<<ComboboxSelected>>", rsec[2])
    except Exception as e:
        ttk.Label(p, text="Radar options couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w")
    wsec = None
    try:  # Weapons: any weapon on your ground vehicle (tank_weapons.py)
        import tank_weapons
        wsec = tank_weapons.build_section(pages["Weapons"], wt, mw)
    except Exception as e:
        ttk.Label(pages["Weapons"], text="Weapons page couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w", padx=12)

    asec = None
    try:  # Ammo: any shell in the main gun (ammo_swap.py, 6 Dec)
        import ammo_swap
        asec = ammo_swap.build_section(pages["Ammo"], wt, mw)
    except Exception as e:
        ttk.Label(pages["Ammo"], text="Ammo page couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w", padx=12)

    vsec = None
    try:  # Crew voice: the language your crew speaks (crew_voice.py, 19 Dec)
        import crew_voice
        vsec = crew_voice.build_section(pages["Crew voice"], wt, mw)
    except Exception as e:
        ttk.Label(pages["Crew voice"], text="Crew voice page couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w", padx=12)
    msec = None
    try:  # Modules: the vehicle's real modules (real_modules.py, 28 Dec)
        import real_modules
        msec = real_modules.build_section(pages["Modules"], wt, mw)
        real_modules.flag_tab(pages[None], pages["Modules"], mw)
    except Exception as e:
        ttk.Label(pages["Modules"], text="Modules page couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w", padx=12)

    def refresh():
        s = mw.load_app_settings()
        for cls, name, cb in rows:
            v = mw.player_vehicle(wt.get(), cls)
            found = v != cls
            name.set(nice(v) if found else "(not set in Ask3lad's app)")
            cb.vehicle = v if found else None
            own = sorted(camo_label(v, c) for c in camos(v)) if found else []
            more = sorted(camo_label(v, c) for c in borrowed(v)) if found and cls == GROUND else []
            cb.ids = {camo_label(v, c): c for c in (camos(v) + borrowed(v) if found else [])}
            cb["values"] = [NONE] + own + more
            pick = s.get("skins", {}).get(v) if found else None
            cb.set(camo_label(v, pick) if pick in cb.ids.values() else NONE)
            if cls == GROUND:
                rname.set(name.get())
                rcb.vehicle = cb.vehicle
                rcb["values"] = [NONE_R] + sorted(radar_sets(), key=str.lower) if found else [NONE_R]
                pick = s.get("radars", {}).get(v)
                rcb.set(pick if found and pick in radar_sets() else NONE_R)
                if rsec:
                    rsec[0](cb.vehicle)
        try:
            import support_camo
            air, pick = support_camo.pick(wt.get(), mw)
        except Exception:
            air, pick = None, None
        scb.vehicle = air
        sname.set(nice(air) if air else "(not set in Ask3lad's app)")
        scb.ids = {camo_label(air, c): c for c in support_camo.camos(air)} if air else {}
        scb["values"] = [NONE_R] + sorted(scb.ids)
        scb.set(camo_label(air, pick) if pick else NONE_R)
        if wsec:
            wsec[0]()
        if asec:
            asec[0]()
        if vsec:
            vsec[0]()
        if msec:
            msec[0]()

    def apply():
        s = mw.load_app_settings()
        picks, radars = s.get("skins", {}), s.get("radars", {})
        before = set(picks.values())
        for cb, store, none in [(cb, picks, NONE) for _, _, cb in rows] + [(rcb, radars, NONE_R)]:
            if cb.vehicle:
                if cb.get() == none:
                    store.pop(cb.vehicle, None)
                else:
                    store[cb.vehicle] = getattr(cb, "ids", {}).get(cb.get(), cb.get())
        sup = s.get("support_camo", {})
        if scb.vehicle:
            sup.pop(scb.vehicle, None)
            if scb.get() in scb.ids:
                sup[scb.vehicle] = scb.ids[scb.get()]
        mw.save_app_settings(skins=picks, radars=radars, support_camo=sup)
        if rsec:
            rsec[1]()
        if wsec:
            wsec[1]()
        if asec:
            asec[1]()
        if vsec:
            vsec[1]()
        if msec:
            msec[1]()
        try:
            n, r = apply_all(wt.get(), mw, before - set(picks.values()))
            text, level = apply_report(wt.get(), mw, n, r)
        except Exception as e:
            text, level = "\u2717 Couldn't apply: %s" % e, "error"
        info.set(text)
        info_lbl.configure(foreground={"ok": "#5fd38d", "warn": "#f0a030", "error": "#ff6b6b"}[level])
        if asec:  # 15 Dec (Dani): the Ammo page's weapon list follows a weapon change without "Reload vehicles"
            asec[0]()
        if msec:
            msec[0]()

    ttk.Button(bar, text="Apply", command=apply).pack(side="left", anchor="n")
    ttk.Button(bar, text="Reload vehicles", command=refresh).pack(side="left", padx=6, anchor="n")

    def reset():  # 10 Dec: everything of ours off the ground vehicle and its support aircraft
        from tkinter import messagebox
        if not messagebox.askyesno("Reset to stock", "Take every Customization change off your ground vehicle and its support "
                                   "aircraft?\n\nCamo, radar and radar tuning, weapons, gun values, ammo, crew voice, support loadout, support tuning "
                                   "and support camo are removed and their picks cleared. Air and naval camos stay."):
            return
        try:
            text, level = reset_vehicle(wt.get(), mw)
        except Exception as e:
            text, level = "\u2717 Couldn't reset: %s" % e, "error"
        info.set(text)
        info_lbl.configure(foreground={"ok": "#5fd38d", "warn": "#f0a030", "error": "#ff6b6b"}[level])
    ttk.Button(bar, text="Reset to stock\u2026", command=reset).pack(side="left", anchor="n")
    info_lbl = ttk.Label(bar, textvariable=info, wraplength=760, justify="left")
    info_lbl.pack(side="left", padx=8)
    if not hasattr(outer.master, "load_extras"):  # the old tab row (EXE from before 24 Nov); the sidebar builds these
        for mod, title in (("support_loadout", "Support Aircraft"), ("support_tuning", "Support Tuning")):
            try:
                m = __import__(mod)
                tab = ttk.Frame(outer.master)
                outer.master.add(tab, text="  %s  " % title)
                m.build_tab(tab, wt, mw)
            except Exception as e:
                ttk.Label(bar, text="%s tab couldn't start: %s" % (title, e), foreground="#ff6b6b").pack(side="left", padx=12)
    try:  # shell pictures drawn over the game's empty ammo boxes
        import ammo_overlay
        ammo_overlay.build_section(pages["Shell icons"], wt, mw)
    except Exception as e:
        ttk.Label(pages["Shell icons"], text="Shell icons overlay couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w", padx=12)
    refresh()
    REFRESH.append(refresh)
    return refresh
