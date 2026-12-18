"""Customization > Radar extras (8 Dec 2026, Dani): Radar Tuning for the radar you give your ground vehicle, HUD options
ground radars have, and extra sensors (warning receivers, optical trackers, IRSTs) for the tank and - through
support_tuning - the support aircraft.

Radar Tuning is the Support Tuning tab's (support_tuning.radar_text: ranges, look angles, scan widths and times,
targets), written to gameData/sensors/ndx_ground/<radar> and the tank's sensor lines pointed there. The HUD options are
top-level radar values other ground radars have (sensor_tuning.json "f": overridden where the radar has them, added where
not). Extra sensors are sensor{} entries of their own in the tank's sensors block, every line ending with MARK.
Remembered per vehicle in mapwriter_settings.json "radar_tune": {vehicle: {"on", r_km, r_angle, r_wdeg, r_time,
r_targets, "lz", "lead", "pred", "cam", "extras": [sensor files], "screen", "aa"}}. Put in by skins.apply_radar.

Radar screen and controls (8 Dec, Dani: "the C+R radar view, search and track, that kind of stuff"): 79 SPAAs of the
game have an antiAirComplexMenu{} block in their tank file - the radar control screen (target list, turret view,
vertical view); "screen" adds the fullest one they use. A tank line we change is kept behind WAS and comes back on
strip. "tpv" (radarCanLockTargetFromTPV = yes, lock from third person) was an option until 18 Dec 2026: Dani tested
it on a T-90M, also as an anti-air vehicle - Alt+F from third person never locked. Taken off; an old "tpv" in the
settings is ignored. "aa": see controls()."""
import os, re
import tkinter as tk
from tkinter import ttk

MARK = "  // NDX-sensor"
WAS = "//NDX-sensor-was "
SCREEN = ["antiAirComplexMenu {", "\tisVerticalViewAvailable:b = yes", "\thasTargetList:b = yes", "\thasTurretView:b = yes",
          "\thasVerticalView:b = yes", "\tverticalViewMaxAltitude:r = 12.0", "}"]
AA = (("expClass", "exp_SPAA"), ("type", "typeSPAA"), ("onRadarAs", "sam"))
DIR = "gameData/sensors/ndx_ground/"
FLAGS = [("lz", "Missile launch zone", (("showMissileLaunchZone", "b", "yes"), ("showMissileDgftLaunchZone", "b", "yes"))),
         ("lead", "Missile aim lead", (("showMissileAimLead", "b", "yes"),)),
         ("pred", "Show your missiles in flight", (("launchedMissilesPredictedPositionsMax", "i", "12"),)),
         ("cam", "Camera can turn to the radar target", (("canMoveCamera", "b", "yes"),))]
# 15 Dec (Dani: as the support aircraft's Radar Tuning, which is as Ask3lad's app): real values, 0 = the radar's own.
# The multipliers of before (r_range, r_look, r_width, r_speed) are still read from older settings and turned into
# real values when a vehicle is opened (support_tuning.radar_text takes either).
TUNE = (("r_km", "Detection Range (km)", 0, 1000, 5), ("r_angle", "Look Angle (\u00b0 to each side)", 0, 180, 5),
        ("r_wdeg", "Scan Width (\u00b0 to each side)", 0, 180, 5), ("r_time", "Scan Time (s)", 0, 20, 0.1),
        ("r_targets", "Max Targets", 0, 100, 1))
OLD = ("r_range", "r_look", "r_width", "r_speed")
DEFAULT = dict(on=False, r_range=1.0, r_look=1.0, r_width=1.0, r_speed=1.0, r_targets=0, r_km=0, r_angle=0, r_wdeg=0, r_time=0)


def cfg(mw, v):
    return dict(DEFAULT, **mw.load_app_settings().get("radar_tune", {}).get(v, {}))


# 11 Dec (Dani: mislabelled entries, organise the list, only usable ones): sensor_tuning.json "extras" is
# {group: [[file, game name, {"air": [vehicles], "tank": [vehicles]}]]} - only sensors the game itself fits to a vehicle.
# Listed = the game can use the file (complete like the sensors it does fit - make_sensor_tuning.py). PROVEN for a tab
# when a vehicle of that kind carries it (aircraft for Support Tuning, tanks for Customization); the others are marked.
NAMES = {"fr_antares_lws": "Antares", "it_aw_249_lws": "AW249 laser warner", "it_ralm-101": "RALM-101",
         "su_tshu_1_11": "TShU-1-11", "laserdesignatorsensor": "Laser designator",
         "laserbeamridingsensor": "Beam-riding guidance", "us_chaparral_track": "Chaparral tracker",
         "cn_type_930_4": "Type 930-4",  # the game file calls it SPO-10 (the J-7D's), a copy-paste name
         "an_aps_54a": "AN/APS-54A", "su_spo-15l": "SPO-15L", "su_spo-15le": "SPO-15LE",  # unused files, copied names
         "fr_leclerc_auto_target_tracker": "Auto tracker, tank gun sight (Leclerc type)",
         "su_bmp_auto_target_tracker": "Auto tracker, gun sight (BMP type)"}
HEAD = "\u2500\u2500 %s \u2500\u2500"


def _name(f, name):
    stem = f.rsplit("/", 1)[-1][:-4].lower()
    if stem in NAMES:
        return NAMES[stem]
    if name == "Auto tracker":  # 8 files share this name: say which kind
        kind = "IR" if stem.startswith("ir_") else "TV" if stem.startswith("tv_") else "optical"
        where = ", targeting pod" if "_tgp" in stem else ", turns 360\u00b0" if "_360" in stem else ""
        return "Auto tracker (%s%s)" % (kind, where)
    return name or stem


def extra_list(tank=True):
    """[(label, sensor file or None for a group heading)] of the sensors you can add, by group, sorted by name."""
    import support_tuning
    out, seen = [], set()
    for grp, items in support_tuning.sensor_table().get("extras", {}).items():
        rows = []
        for it in items:
            if len(it) < 3:  # an old data file: no vehicle lists, nothing verified
                continue
            f, name, u = it
            mine, other = (u.get("tank", []), u.get("air", [])) if tank else (u.get("air", []), u.get("tank", []))
            who = [x for x in (mine or other) if x != "#"] or (["test / event copies"] if mine or other else [])
            label = "   %s" % _name(f, name) + ("  \u00b7  %s%s" % (", ".join(who[:2]), " +%d" % (len(who) - 2)
                                                                     if len(who) > 2 else "") if who else "")
            if not mine:
                label += ("  [aircraft sensor - a test on a tank]" if tank else "  [tank sensor - a test on aircraft]") \
                    if other else "  [complete, but no vehicle in the game has it - a test]"
            if label in seen:
                label += "  (%s)" % f.rsplit("/", 1)[-1][:-4]
            seen.add(label)
            rows.append((label, f))
        if rows:
            out.append((HEAD % grp, None))
            out += sorted(rows, key=lambda r: r[0].lower())
    return out


def is_test(f):
    """True if no tank in the game carries this sensor (on a tank it's a test)."""
    import support_tuning
    for items in support_tuning.sensor_table().get("extras", {}).values():
        for it in items:
            if it[0] == f and len(it) > 2:
                return not it[2].get("tank")
    return True


def vehicle_sensors(wt, mw, pick=None):
    """(radar files, other sensor files) your ground vehicle has after Apply: its own or the picked radar set, its
    other sensors and your extra ones - lower-case gamedata/sensors/... paths. pick None = the saved radar."""
    import skins
    v = mw.player_vehicle(wt, skins.GROUND)
    p = os.path.join(wt, "content", "pkg_local", "gameData", "units", "tankModels", skins.GROUND + ".blk")
    try:
        with open(p, encoding="utf-8", errors="replace") as fh:
            text = strip(fh.read().replace("\r\n", "\n"))
    except OSError:
        return [], set()
    text, keep, own = skins._split_radar(skins.clear_radar(text))
    name = mw.load_app_settings().get("radars", {}).get(v) if pick is None else pick
    sets = skins.radar_sets()
    blk = lambda ents: [m.lower().replace("\\", "/") for e in ents for m in re.findall(r'blk:t\s*=\s*"([^"]+)"', e)]
    if name in sets:
        radars = blk(["\n".join(x) for x in sets[name]])
    else:
        radars = blk([l.replace(skins.ORIG, "") for l in own])
    radars = ["gamedata/sensors/" + r.rsplit("/", 1)[-1] for r in radars]
    others = set(r.rsplit("/", 1)[-1] for r in blk(keep)) | set(x.lower().rsplit("/", 1)[-1] for x in cfg(mw, v).get("extras", []))
    return radars, others


def radar_file(wt, mw, game, c):
    """Our tuned copy of a radar (written if it changed) -> its path for blk:t, or None if nothing changes it."""
    import support_tuning as stn
    rd = stn.sensor_table()["radars"].get(game.lower())
    flags = [x for k, _, xs in FLAGS if c.get(k) for x in xs]
    if not rd or not (c.get("on") or flags):
        return None
    st = c if c.get("on") else DEFAULT
    text = stn.radar_text(game, rd, st).replace("(Support Tuning tab)", "(Customization > Radar)")
    have = rd.get("f", {})
    text += "".join(('"@override:%s":%s = %s\n' if k in have else "%s:%s = %s\n") % (k, t, x) for k, t, x in flags)
    ref = DIR + game.rsplit("/", 1)[-1]
    p = os.path.join(wt, "content", "pkg_local", *ref.split("/"))
    if not os.path.isfile(p) or open(p, encoding="utf-8").read() != text:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        mw.write_atomic(p, text)
    return ref


def tuned(wt, mw, v, sensors):
    """A radar set's sensor entries (lists of lines) with the blk lines pointed at our tuned copies."""
    c = cfg(mw, v)
    out = []
    for s in sensors:
        new = []
        for l in s:
            m = re.match(r'blk:t\s*=\s*"([^"]+)"', l)
            ref = radar_file(wt, mw, m.group(1), c) if m else None
            new.append('blk:t = "%s"' % ref if ref else l)
        out.append(new)
    return out


def strip(text):
    """The tank file without our extra sensors and screen / control lines (changed lines back as they were)."""
    return "".join(l[len(WAS):] if l.startswith(WAS) else l for l in text.splitlines(True)
                   if not l.rstrip().endswith(MARK.strip()))


def controls(text, c):
    """Radar control screen and the anti-air vehicle lines into the tank file (top level)."""
    if c.get("screen") and not re.search(r"(?m)^antiAirComplexMenu\s*\{", text):
        text = text + ("" if text.endswith("\n") else "\n") + "".join(l + MARK + "\n" for l in SCREEN)
    if c.get("aa"):
        # 18 Dec (Dani): on a T-90M the control screen never opened and radar-guided missiles would not launch - on
        # the real SPYDER the same AIM-120 fired. What an anti-air vehicle says of itself at the top of its file,
        # and a tank does not. PROVEN in game with all three lines together (C+R opens, AIM-120s launch and track,
        # SPYDER / HQ11 / Pantsir SM-SV sets); which one the game checks is not known.
        lines = text.split("\n")
        for key, val in AA:
            i = next((i for i, l in enumerate(lines) if re.match(r"%s:t\s*=" % key, l)), None)
            new = '%s:t = "%s"%s' % (key, val, MARK)
            if i is None:
                lines.append(new)
            elif '"%s"' % val not in lines[i]:
                lines[i] = WAS + lines[i] + "\n" + new
        text = "\n".join(lines)
    return text


def add(text, files):
    """Our extra sensors into the tank's sensors block (a block of our own if it has none)."""
    if not files:
        return text
    ent = "".join("\tsensor {%s\n\t\tblk:t = \"%s\"%s\n\t}%s\n" % (MARK, f, MARK, MARK) for f in files)
    m = re.search(r"(?ms)^sensors\s*\{\n.*?^\}", text)
    if m:
        return text[:m.end() - 1] + ent + text[m.end() - 1:]
    return text + ("" if text.endswith("\n") else "\n") + "sensors {%s\n%s}%s\n" % (MARK, ent, MARK)


def extras_box(parent, get, put, bg=None, tank=True):
    """Pick a sensor and Add; the added ones in a list with Remove. get() -> [files], put([files])."""
    items = extra_list(tank)
    names = {f: n.strip() for n, f in items if f}
    f = ttk.Frame(parent)
    f.pack(anchor="w", fill="x", pady=(4, 0))
    pick = ttk.Combobox(f, state="readonly", width=52, values=[n for n, _ in items], height=20)
    pick.pack(side="left")
    lb = tk.Listbox(parent, height=4, width=64, activestyle="none")
    lb.pack(anchor="w", pady=(4, 0))

    def show():
        lb.delete(0, "end")
        for x in get():
            lb.insert("end", names.get(x, x.rsplit("/", 1)[-1] + "  - no longer offered (not a usable sensor), please remove"))

    def do_add():
        x = dict(items).get(pick.get())
        if x and x not in get():
            put(get() + [x])
            show()

    def do_remove():
        sel = lb.curselection()
        if sel:
            cur = get()
            put(cur[:sel[0]] + cur[sel[0] + 1:])
            show()
    ttk.Button(f, text="Add", command=do_add).pack(side="left", padx=(6, 0))
    ttk.Button(f, text="Remove selected", command=do_remove).pack(side="left", padx=(6, 0))
    return show


def build_section(p, mw, pick=lambda: None, none=""):
    """Under the Radar picker: Radar Tuning, HUD options, Extra sensors. Returns (load(vehicle), save(), warn()).
    pick(): the radar set picked above right now (none = no override)."""
    import ui
    st = {"v": None, "c": dict(DEFAULT)}
    tips = tk.StringVar()  # 8 Dec: what won't work as set, in yellow, before Apply
    ttk.Label(p, textvariable=tips, foreground="#e8c547", wraplength=900, justify="left").pack(anchor="w", pady=(4, 0))
    ui.section(p, "Radar Tuning (the radar picked above)")
    on = tk.BooleanVar()
    ttk.Checkbutton(p, text="Tune it", variable=on).pack(anchor="w")
    f = ttk.Frame(p)
    f.pack(anchor="w", pady=(4, 0))
    nv = {}
    for n_, (k, text, lo, hi, step) in enumerate(TUNE):
        if n_ == 3:  # two rows: the labels are long
            f = ttk.Frame(p)
            f.pack(anchor="w", pady=(4, 0))
        ttk.Label(f, text=text, foreground="#8d9099").pack(side="left", padx=(0, 3))
        nv[k] = tk.StringVar()
        ttk.Spinbox(f, from_=lo, to=hi, increment=step, width=6, textvariable=nv[k]).pack(side="left", padx=(0, 10))
    own = tk.StringVar()
    ttk.Label(p, textvariable=own, wraplength=900, justify="left").pack(anchor="w", pady=(2, 0))
    ttk.Label(p, foreground="#8d9099", wraplength=900, justify="left", text=(
        "0 = the radar's own value. Detection Range: its longest range (lock ranges follow). Look Angle: how far off "
        "its centre it can look. Scan Width: the search sweep, never past the look angle (the radar screen shows "
        "twice this). Scan Time: seconds per search sweep (lock scans speed up with it). Max Targets: how many it "
        "can guide missiles at. Search + track sets get the same values on both radars.")).pack(anchor="w", pady=(2, 0))

    def stock():
        """(km, look angle, scan width, scan time) of the picked set's first radar as the game has it, or None."""
        import skins, support_tuning as stn
        name = pick()
        if not name or name == none:
            return None
        rd = stn.sensor_table()["radars"]
        for s_ in skins.radar_sets().get(name, []):
            for l in s_:
                for m in re.findall(r'blk:t\s*=\s*"([^"]+)"', l):
                    r_ = rd.get("gamedata/sensors/" + m.lower().rsplit("/", 1)[-1])
                    if r_ and stn.radar_stock(r_)[0]:
                        return stn.radar_stock(r_)
        return None
    ui.section(p, "Radar HUD options (as other ground radars have them)")
    fv = {k: tk.BooleanVar() for k, _, _ in FLAGS}
    for k, text, _ in FLAGS:
        ttk.Checkbutton(p, text=text, variable=fv[k]).pack(anchor="w")
    ui.section(p, "Radar screen and controls")
    sv = {"screen": tk.BooleanVar(), "aa": tk.BooleanVar()}
    ttk.Checkbutton(p, text="Radar control screen (target list, turret view, vertical view) - as modern SPAAs have it",
                    variable=sv["screen"]).pack(anchor="w")
    ttk.Checkbutton(p, text="Count as an anti-air vehicle - a tank needs this for the control screen and to fire "
                    "radar-guided missiles (they fire with the main gun's key)", variable=sv["aa"]).pack(anchor="w")
    ttk.Label(p, foreground="#8d9099", wraplength=900, justify="left", text=(
        "The control screen opens with the game's anti-air complex menu key (or the radar icon on the action bar). "
        "Vehicles that already have one keep their own.")).pack(anchor="w")
    ui.section(p, "Extra sensors")
    ttk.Label(p, foreground="#8d9099", wraplength=900, justify="left", text=(
        "Added next to your vehicle's own sensors (they work with or without a radar override). Warning receivers "
        "show threats; an optical tracker can lock and follow a target with the gun sight; an IRST finds aircraft "
        "by heat. Every listed sensor is a complete game file; the vehicles that carry it are named, and ones no tank "
        "carries are marked as a test.")).pack(anchor="w")
    show = extras_box(p, lambda: list(st["c"].get("extras", [])), lambda x: (st["c"].__setitem__("extras", x), warn()))

    def warn(*_):
        import skins, support_tuning
        out, name = [], pick()
        tuned = on.get() or any(x.get() for x in fv.values())
        if tuned and (not name or name == none):
            out.append("Radar Tuning and the HUD options change the radar picked above - pick one (your vehicle's own "
                       "radar isn't changed).")
        if sv["screen"].get() and name and name != none:
            rd = support_tuning.sensor_table()["radars"]
            files = ["gamedata/sensors/" + m.lower().rsplit("/", 1)[-1] for s_ in skins.radar_sets().get(name, [])
                     for l in s_ for m in re.findall(r'blk:t\s*=\s*"([^"]+)"', l)]
            if files and not any(rd.get(f, {}).get("tws") for f in files):
                out.append("Radar screen: this radar has no track-while-scan mode, so the screen's target speed vectors "
                           "and target types stay empty (the game's dev blog says they need it).")
        tests = [f for f in st["c"].get("extras", []) if is_test(f)]
        if tests:
            out.append("%d extra sensor(s) that no tank in the game carries (radar / missile warning receivers and the "
                       "like): they may do nothing on a tank. Check them in game." % len(tests))
        tips.set("\n".join("\u26a0 " + x for x in out))
        try:
            sk = stock()
        except Exception:
            sk = None
        own.set("This radar as the game has it: %d km, look angle %d\u00b0, scan width %g\u00b0 in %g s." % sk if sk else "")
    for var in [on] + list(fv.values()) + list(sv.values()):
        var.trace_add("write", warn)

    def load(v):
        st["v"], st["c"] = v, cfg(mw, v) if v else dict(DEFAULT)
        on.set(bool(st["c"].get("on")))
        c = st["c"]
        if c.get("on") and not any(c.get(k) for k, *_ in TUNE[:4]) and any(c.get(k, 1.0) != 1.0 for k in OLD):
            try:  # settings from before 15 Dec: show (and from the next Apply, save) what the multipliers gave
                sk = stock()
            except Exception:
                sk = None
            if sk:
                c.update(r_km=round(sk[0] * c["r_range"]), r_angle=round(min(180, sk[1] * c["r_look"])),
                         r_wdeg=round(min(180, sk[2] * c["r_width"]), 1),
                         r_time=round(max(0.04, sk[3] * c["r_width"] / c["r_speed"]), 2))
        for k, *_ in TUNE:
            nv[k].set("%g" % st["c"][k])
        for k in fv:
            fv[k].set(bool(st["c"].get(k)))
        for k in sv:
            sv[k].set(bool(st["c"].get(k)))
        show()
        warn()

    def save():
        v = st["v"]
        if not v:
            return
        c = dict(st["c"], on=on.get(), **{k: x.get() for k, x in list(fv.items()) + list(sv.items())})
        c.pop("tpv", None)  # the third person lock option of before 18 Dec
        for k, _, lo, hi, _ in TUNE:
            try:
                c[k] = max(lo, min(hi, float(nv[k].get())))
            except ValueError:
                pass
        c["r_targets"] = int(c["r_targets"])
        if any(c.get(k) for k, *_ in TUNE[:4]):  # real values set: the old multipliers have had their day
            c.update({k: 1.0 for k in OLD})
        rt = mw.load_app_settings().get("radar_tune", {})
        keep = {k: x for k, x in c.items() if x and (k not in DEFAULT or x != DEFAULT[k] or k == "on")}
        if c["on"] or c.get("extras") or any(c.get(k) for k in list(fv) + list(sv)):
            rt[v] = keep
        else:
            rt.pop(v, None)
        mw.save_app_settings(radar_tune=rt)
    return load, save, warn
