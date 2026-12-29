"""Customization > Modules (28 Dec 2026): your tank's real modules - laser rangefinder and fire control, smoke,
artillery, extinguisher, drone, laser warning - on Ask3lad's copy of your vehicle.

Why they were missing (found 28 Dec): a mission unit's
"modification" / applyAllMods lines are only read when the game KNOWS the unit's name. Its list of known units is
built at game start from its own catalogue plus an optional file, config/unittags_ext.blk, in the game folder: every
block in that file is one more known unit. Ask3lad's copy (ask3lad_ground_player) is not in the catalogue, so its
module effects stayed empty - the rangefinder among them, which a tank only gets from a module.

Two things are done, both undone by the switch:
1. our block goes into <game>/config/unittags_ext.blk (other blocks in it are kept). The game reads it at start, so
   it has to be restarted once after the block first appears (or goes).
2. some modules carry their OWN copy of the weapon list (the smoke launcher module does). Once modules apply, such
   a copy replaces the vehicle's list - and with it your weapon, ammo and gun changes (seen 28 Dec: coax swap gone,
   stock belt count, stock fire rate). Ask3lad's app has already put the smoke launchers into the vehicle's own
   list, so a copy that names nothing new is commented out.
   A module's own "sensors" list (the laser warning receiver comes that way and is NOT in the vehicle's own list)
   stays, and is made to agree with the vehicle's list: the Radar page's radar and extra sensors go into it too.
Tested in game 28 Dec (KF41, Leopard 2PL): rangefinder and fire control work, the game draws its own ammo icons.

The module picker (same day, Dani: "play matches without specific modifications"): a mission's "You" unit says
applyAllMods:b=yes, or it lists modules by name (modification:t="...") and everything not listed is off - seen in
game (a test tank with two modules listed: those two on, artillery and drone gone). With a module unticked the
"You" unit of Ask3lad's missions and of the Map Writer's battles gets applyAllMods:b=no and one line for every
module that stays (shells and whatever the list doesn't show always stay). Names, columns and tiers: modules.json,
pictures: module_icons.json (both from dev/generators/make_modules.py). Smoke launchers stay whatever is ticked: Ask3lad's app builds them into the tank."""
import json
import os
import re
import tkinter as tk
from tkinter import ttk

NAME = "ask3lad_ground_player"
EXT = os.path.join("config", "unittags_ext.blk")
BLOCK = ('%s{  // NDX Map Writer: the game gives this tank its modules (Customization > Modules)\n'
         '  type:t="tank"\n  hangar_place:t="tank"\n  tags{\n    tank:b=yes\n  }\n}\n' % NAME)
OURS = re.compile(r"(?ms)^%s\s*\{.*?^\}[ \t]*\n?" % NAME)
WAS = "//NDX-modules-was "
COPY = re.compile(r"\s*commonWeapons\s*\{\s*$")
SENSORS = re.compile(r"\s*sensors\s*\{\s*$")
MARK = "  // NDX-modules"
HERE = os.path.dirname(os.path.abspath(__file__))
_table = []
stock = [False]  # Reset to stock: the copies come back for its own run
restart = [False]  # the name file changed in this run: the game has to be restarted


def on(mw):
    # 29 Dec: OFF unless switched on. A new key: v0.3.0 saved "real_modules" = on for everybody (its default), and
    # with it on the game locks Ask3lad's own ground missions - nobody should get that without choosing it.
    return bool(mw.load_app_settings().get("real_modules_on", False))


def active(wt):
    """Is our block in the game's name file? (the game then draws its own ammo icons)"""
    try:
        with open(os.path.join(wt, EXT), encoding="utf-8", errors="replace") as f:
            return bool(OURS.search(f.read()))
    except OSError:
        return False


def set_ext(wt, yes):
    """Our block into the name file, or out of it; what others wrote there stays. True if the file changed."""
    p = os.path.join(wt, EXT)
    try:
        with open(p, encoding="utf-8", errors="replace", newline="") as f:
            old = f.read()
    except OSError:
        old = None
    rest = OURS.sub("", (old or "").replace("\r\n", "\n"))
    new = (rest + ("" if not rest or rest.endswith("\n") else "\n") + BLOCK) if yes else rest
    if new == (old or "").replace("\r\n", "\n") or (old is None and not yes):
        return False
    if not new.strip():
        os.remove(p)  # nothing but ours was in it
        return True
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    os.replace(tmp, p)
    return True


def _blks(lines):
    """The weapon files named in these lines (our -was lines count: they hold what the vehicle had)."""
    return {m.group(1).lower() for x in lines for m in [re.search(r'blk:t\s*=\s*"[^"]*?([^"/]+)"', x)] if m}


def _find(lines, rx):
    """The blocks whose first line matches rx, at top level or inside a module: [(first, last, in a module?)]."""
    blocks, depth, mods, start = [], 0, False, None
    for i, x in enumerate(lines):
        code = x.split("//")[0]
        if depth == 0 and re.match(r"modifications\s*\{\s*$", code):
            mods = True
        if start is None and rx.match(code) and (depth == 0 or (mods and depth > 1)):
            start = (i, depth)
        depth += code.count("{") - code.count("}")
        if start and depth <= start[1]:
            blocks.append((start[0], i, mods))
            start = None
        if depth == 0:
            mods = False
    return blocks


def _entries(lines, a, b):
    """The "sensor { ... }" entries of the sensors block in lines a..b: [(first, last, its file's name)]."""
    out, start, depth = [], None, 0
    for i in range(a + 1, b):
        code = lines[i].split("//")[0]
        if start is None and re.match(r"\s*sensor\s*\{", code):
            start, depth = i, 0
        if start is not None:
            depth += code.count("{") - code.count("}")
            if depth <= 0:
                out.append((start, i, next(iter(_blks(lines[start:i + 1])), "")))
                start = None
    return out


def set_copies(text, yes):
    """The tank file with modules applying (yes), or back as it was:
    - a module's own copy of the WEAPON list is commented out; a copy that names a weapon the vehicle's own list
      doesn't have is left alone - that module really adds something;
    - a module's own SENSOR list (the laser warning receiver comes that way) stays, and is made to agree with the
      vehicle's list as the Radar page left it: what that page put in goes in here too, the radars it took out go
      out here too. (28 Dec, Dani: Pantsir radar picked, T-90M - the radar screen but no radar: the LWS/LR
      module's list had replaced the vehicle's.)"""
    lines = [x[len(WAS):] if x.startswith(WAS) else x for x in text.split("\n") if not x.endswith(MARK.strip())]
    if not yes:
        return "\n".join(lines)
    blocks = _find(lines, COPY)
    own = set().union(*[_blks(lines[a:b + 1]) for a, b, m in blocks if not m] or [set()])
    for a, b, m in blocks:
        if m and _blks(lines[a:b + 1]) <= own:
            lines[a:b + 1] = [WAS + x for x in lines[a:b + 1]]
    sens = _find(lines, SENSORS)
    base = next(((a, b) for a, b, m in sens if not m), None)
    if base:
        import skins
        mine = [(lines[f:t + 1], n) for f, t, n in _entries(lines, *base)]
        gone = _blks(x for x in lines if x.startswith(skins.SAVED)) - {n for _, n in mine}
        for a, b, m in reversed([x for x in sens if x[2]]):
            have = _entries(lines, a, b)
            add = [x + MARK for body, n in mine if n not in {h[2] for h in have} for x in body]
            lines[b:b] = add
            for f, t, n in reversed(have):
                if n in gone:
                    lines[f:t + 1] = [WAS + x for x in lines[f:t + 1]]
    return "\n".join(lines)


def table():
    if not _table:
        try:
            with open(os.path.join(HERE, "modules.json"), encoding="utf-8") as f:
                _table.append(json.load(f))
        except (OSError, ValueError):
            _table.append({"mods": {}, "tiers": {}})
    return _table[0]


def in_file(wt):
    """The names of the module blocks in the tank file, in its order (shells included)."""
    import ammo_swap
    try:
        with open(os.path.join(wt, ammo_swap.TANK), encoding="utf-8", errors="replace") as f:
            lines = f.read().split("\n")
    except OSError:
        return []
    out, depth, mods = [], 0, False
    for x in lines:
        code = x.split("//")[0]
        m = re.match(r"\s*([\w\-]+)\s*\{\s*$", code)
        if depth == 0 and m and m.group(1) == "modifications":
            mods = True
        elif mods and depth == 1 and m and m.group(1) not in out:
            out.append(m.group(1))
        depth += code.count("{") - code.count("}")
        if depth == 0:
            mods = False
    return out


def shown(wt, vehicle):
    """The modules the page offers for this vehicle: [(id, name, column 0-2, tier 1-4)]."""
    t = table()
    own = t["tiers"].get((vehicle or "").lower(), {})
    return [(k, t["mods"][k][0], t["mods"][k][1], max(1, min(4, own.get(k, t["mods"][k][2]))))
            for k in in_file(wt) if k in t["mods"]]


def off(mw, vehicle):
    return list(mw.load_app_settings().get("modules_off", {}).get(vehicle) or [])


def strip_list(text):
    """A mission text: our module lines out, the original applyAllMods line back."""
    out, skip = [], False
    for x in text.split("\n"):
        if skip:
            skip = False
        elif x.startswith(WAS):
            out.append(x[len(WAS):])
            skip = True  # the line we wrote in its place
        elif not x.endswith(MARK.strip()):
            out.append(x)
    return "\n".join(out)


def his_apply(wt, mw):
    """Ask3lad's app has just applied a vehicle (skins.check_reset): it rewrites applyAllMods in place, so the line
    after our -was line is HIS now ('Research modules' on or off) - our -was line and module lines go, his stays."""
    import ammo_swap, glob
    for p in glob.glob(os.path.join(wt, "UserMissions", "Ask3lad", "*.blk")):
        with open(p, encoding="utf-8", errors="replace", newline="") as f:
            raw = f.read()
        keep = [x for x in raw.replace("\r\n", "\n").split("\n") if not x.startswith(WAS) and not x.endswith(MARK.strip())]
        ammo_swap.write(mw, p, raw, "\n".join(keep))


def set_list(text, keep):
    """The "You" tank of a mission: only these modules (keep = None: as the mission says). A unit that already says
    applyAllMods:b=no is left alone - that is 'Research modules' off in Ask3lad's app, a stock vehicle."""
    import ammo_swap
    lines = strip_list(text).split("\n")
    yb = ammo_swap.you_block(lines) if keep is not None else None
    for k in range(*yb) if yb else ():
        m = re.match(r"(\s*)applyAllMods:b\s*=\s*yes\s*$", lines[k])
        if m:
            lines[k] = "\n".join([WAS + lines[k], m.group(1) + "applyAllMods:b=no"] +
                                 ['%smodification:t="%s"%s' % (m.group(1), x, MARK) for x in keep])
            break
    return "\n".join(lines)


def _switch(lines):
    """(line number, "yes" / "no") of applyAllMods in the "You" tank, or None."""
    import ammo_swap
    yb = ammo_swap.you_block(lines)
    for k in range(*yb) if yb else ():
        m = re.match(r"\s*applyAllMods:b\s*=\s*(yes|no)\s*$", lines[k])
        if m:
            return k, m.group(1)
    return None


def his_switch(wt):
    """'Research modules' as the mission Ask3lad's app wrote last has it: "yes" / "no", None if it can't be read."""
    import ammo_swap
    try:
        with open(ammo_swap.his_mission(wt), encoding="utf-8", errors="replace") as f:
            found = _switch(strip_list(f.read().replace("\r\n", "\n")).split("\n"))
    except OSError:
        return None
    return found[1] if found else None


def follow(text, his):
    """A mission text without our lines: its "You" tank gets his switch."""
    lines = text.split("\n")
    found = _switch(lines)
    if found and found[1] != his:
        lines[found[0]] = re.sub(r"(yes|no)(\s*)$", his + r"\2", lines[found[0]])
    return "\n".join(lines)


PARKED = "ndx_parked{"  # a top-level block of ours in a battle's file: the game reads nothing from it
REC = "  import_record{  // NDX-player"
PART = ".player"


def _unpark(lines):
    """A battle's lines with the "You" tank back in units{} and without our import."""
    if PARKED in lines:
        a = lines.index(PARKED)
        b = lines.index("}", a)
        blk = lines[a + 1:b]
        del lines[a:b + (2 if lines[b + 1:b + 2] == [""] else 1)]
        if "units{" in lines:
            u = lines.index("units{")
            lines[u + 1:u + 1] = blk + [""]
    if REC in lines:
        a = lines.index(REC)
        del lines[a:lines.index("  }", a) + 1]
        if lines[a - 1:a + 1] == ["imports{", "}"]:
            lines[a - 1:a + 1] = ["imports{}"]
    return lines


def shape(text, path, yes):
    """A Map Writer battle as it goes to disk (29 Dec). The game's mission list locks a user mission whose player
    unit - the first unit in the file's units{} with the player wing's name - is a known vehicle the player doesn't
    own, and the name file makes Ask3lad's tank a known vehicle: every battle showed "Purchase
    ask3lad_ground_player". The list only reads the mission file itself, so with Real modules on the "You" tank is
    loaded through an import instead (<mission>.player, next to it; tested in game: no lock, tank and modules
    there). A copy stays in this file, parked in a top-level block the game doesn't read: everything that edits
    the tank (ammo slots, module picks, camo) finds it there as before, and part() writes the small file from it."""
    import ammo_swap
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = _unpark(text.replace("\r\n", "\n").split("\n"))
    yb = ammo_swap.you_block(lines) if yes else None
    imp = next((k for k, x in enumerate(lines) if x in ("imports{}", "imports{")), None)
    if yb and imp is not None and "units{" in lines and lines.index("units{") < yb[0]:
        blk = lines[yb[0]:yb[1] + 1]
        del lines[yb[0]:yb[1] + (2 if lines[yb[1] + 1:yb[1] + 2] == [""] else 1)]
        u = lines.index("units{")
        lines[u:u] = [PARKED] + blk + ["}", ""]
        rec = [REC, '    file:t="UserMissions/%s/%s"' % (os.path.basename(os.path.dirname(path)),
                                                       os.path.basename(path)[:-4] + PART),
               "    importAreas:b=no", "    importUnits:b=yes", "    importTriggers:b=no",
               "    importMissionObjectives:b=no", "    importWayPoints:b=no", "    showAreas:b=yes",
               "    showUnits:b=yes", "    showTriggers:b=yes", "    showMissionObjectives:b=yes",
               "    showWayPoints:b=yes", "    excludes{", "    }", "  }"]
        lines[imp:imp + 1] = ["imports{"] + rec + (["}"] if lines[imp] == "imports{}" else [])
    return nl.join(lines)


def part(path, text):
    """The small file the game imports the "You" tank from: written from the parked copy, gone without one."""
    lines = text.replace("\r\n", "\n").split("\n")
    p = path[:-4] + PART
    if PARKED in lines:
        a = lines.index(PARKED)
        new = "\r\n".join(['selected_tag:t=""', 'bin_dump_file:t=""', "", "mission_settings{", "}", "", "imports{}",
                            "triggers{}", "mission_objectives{}", "variables{}", "dialogs{}", "airfields{}",
                            "effects{}", "units{"] + lines[a + 1:lines.index("}", a)] +
                           ["}", "areas{}", "objLayers{}", "wayPoints{}", ""])
        old = None
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace", newline="") as f:
                old = f.read()
        if new != old:
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            os.replace(tmp, p)
    elif os.path.isfile(p):
        os.remove(p)


def kept(wt, mw, vehicle):
    """The modules that stay, or None when nothing is unticked (or the switch is off)."""
    out = set(off(mw, vehicle)) & {k for k, _, _, _ in shown(wt, vehicle)}
    return [k for k in in_file(wt) if k not in out] if out and on(mw) and not stock[0] else None


def dress(wt, text, mw):
    """A mission the Map Writer is building."""
    import skins
    return set_list(text, kept(wt, mw, mw.player_vehicle(wt, skins.GROUND)))


def apply(wt, mw):
    """The switch and the picks as they are set: the name file, the tank file, the missions' "You" tank.
    Returns True if a file of the vehicle changed."""
    import ammo_swap, skins
    if not os.path.isdir(os.path.join(wt, "content")):  # not a game folder: nothing to write into
        return False
    yes = on(mw)
    restart[0] = set_ext(wt, yes) or restart[0]
    r = skins._patch_tank(wt, mw, lambda text, v: set_copies(text, yes and not stock[0]))
    keep = kept(wt, mw, mw.player_vehicle(wt, skins.GROUND))
    his = his_switch(wt)
    for p in ammo_swap.mission_files(wt):
        with open(p, encoding="utf-8", errors="replace", newline="") as f:
            raw = f.read()
        text = strip_list(raw.replace("\r\n", "\n"))
        if his and os.path.basename(os.path.dirname(p)) == "Ask3lad_MapWriter":
            text = follow(text, his)  # a battle built earlier: 'Research modules' as it is set in his app now
        new = set_list(text, keep)
        if os.path.basename(os.path.dirname(p)) == "Ask3lad_MapWriter":
            new = shape(new, p, yes)  # the switch may have changed: tank parked + imported, or back in one file
            r = ammo_swap.write(mw, p, raw, new) or r
            part(p, new)
        else:
            r = ammo_swap.write(mw, p, raw, new) or r
    folder = os.path.join(wt, "UserMissions", "Ask3lad_MapWriter")
    for fn in os.listdir(folder) if os.path.isdir(folder) else ():  # a deleted battle's small file
        if fn.endswith(PART) and not os.path.isfile(os.path.join(folder, fn[:-len(PART)] + ".blk")):
            os.remove(os.path.join(folder, fn))
    return r


def flag_tab(nb, page, mw):
    """A red dot on the Modules tab: it flashes until the page has been opened once, then stays (29 Dec)."""
    def dot(col):
        im = tk.PhotoImage(width=12, height=12)
        for x in range(12):
            for y in range(12):
                if (x - 5.5) ** 2 + (y - 5.5) ** 2 <= 30:
                    im.put(col, (x, y))
        return im
    pics = [dot("#ff3b3b"), dot("#5a2020")]
    nb._modules_dots = pics  # Tk drops a picture nobody holds
    seen = [bool(mw.load_app_settings().get("modules_seen"))]
    nb.tab(page, image=pics[0], compound="right")

    def flash(k=0):
        if not seen[0] and nb.winfo_exists():
            nb.tab(page, image=pics[k % 2])
            nb.after(450, flash, k + 1)

    def opened(_=None):
        if not seen[0] and nb.select() == str(page):
            seen[0] = True
            mw.save_app_settings(modules_seen=True)
            nb.tab(page, image=pics[0])
    nb.bind("<<NotebookTabChanged>>", opened, add="+")
    flash()


def build_section(page, wt, mw):
    """The page. -> (refresh, save)."""
    import ui
    ui.hint(page, "Gives Ask3lad's copy of your vehicle the modules of the real one: laser rangefinder and fire "
            "control (the gun lays itself on the measured range), smoke launchers, artillery, extinguisher, drone, "
            "laser warning - whatever the vehicle has in the game. 'Research modules' in Ask3lad's app then really "
            "decides between the fully upgraded and the stock vehicle.").pack(anchor="w", pady=(0, 6))
    # 29 Dec (Dani: "hard to miss"): what switching it on costs, in a red box at the top
    box = tk.Frame(page, bg=ui.BG, highlightbackground="#ff3b3b", highlightcolor="#ff3b3b", highlightthickness=2)
    box.pack(fill="x", pady=(0, 10))
    tk.Label(box, text="\u26a0  WHILE REAL MODULES IS ON", bg=ui.BG, fg="#ff4d4d", anchor="w",
             font=("Segoe UI", 12, "bold")).pack(fill="x", padx=10, pady=(8, 2))
    tk.Label(box, bg=ui.BG, fg=ui.FG, anchor="w", justify="left", wraplength=880, font=("Segoe UI", 10), text=(
        "\u2022  Map Writer battles: your vehicle has its real modules.\n"
        "\u2022  Ask3lad's own test drive ground missions: LOCKED by the game (\"Purchase ask3lad_ground_player\").\n"
        "To unlock them: switch it off, Apply, restart War Thunder.")
             ).pack(fill="x", padx=10, pady=(0, 8))
    ui.section(page, "Real modules (ground vehicle)", first=True)
    var, state = tk.BooleanVar(), tk.StringVar()
    f = ui.row(page, "Real modules", "Off by default. On: see the red box.")
    ttk.Checkbutton(f, variable=var, style=ui.on_card("check"), command=lambda: draw()).pack(side="left")
    ttk.Label(page, textvariable=state, justify="left", wraplength=900, foreground="#f0a030").pack(anchor="w", pady=(6, 0))
    ttk.Label(page, justify="left", wraplength=900, foreground="#8d9099", text=(
        "How: the game only gives modules to vehicles it knows by name. Apply adds the name of Ask3lad's copy to a "
        "small file the game reads when it starts (config\\unittags_ext.blk in the game folder), so after switching "
        "this on or off: Apply, then restart War Thunder once. The game then draws its own ammo icons and the Shell "
        "icons overlay stays out of the way. None of the game's own files is changed; off takes our entry out again."
        )).pack(anchor="w", pady=(6, 0))

    ui.section(page, "Modules of your vehicle")
    name = tk.StringVar()
    ttk.Label(page, textvariable=name, justify="left", wraplength=900).pack(anchor="w")
    grid = tk.Frame(page, bg=ui.BG)
    grid.pack(anchor="w", pady=(6, 0))
    ttk.Label(page, justify="left", wraplength=900, foreground="#8d9099", text=(
        "Click a module to take it off your vehicle (or put it back), then Apply. Off means the stock part, as in "
        "the game before you research it: no laser rangefinder, the slower stock turret drive, no add-on armour. "
        "Shells are not listed, they always stay. Smoke launchers stay too: Ask3lad's app builds them into the "
        "vehicle. With 'Research modules' off in Ask3lad's app the vehicle is stock whatever is ticked here.")
              ).pack(anchor="w", pady=(6, 0))
    picks = {"vehicle": None, "off": set()}
    pics = {}  # the modules' pictures, kept: Tk drops a picture nobody holds
    try:
        with open(os.path.join(HERE, "module_icons.json"), encoding="utf-8") as fh:
            icons = json.load(fh)
    except (OSError, ValueError):
        icons = {}
    ON, OFF = (ui.SEL, ui.FG), (ui.CARD, ui.DIM)

    def draw():
        for w in grid.winfo_children():
            w.destroy()
        mods = shown(wt.get(), picks["vehicle"]) if picks["vehicle"] else []
        if not mods:
            return
        for c, head in enumerate(("Mobility", "Protection", "Firepower")):
            tk.Label(grid, text=head, bg=ui.LINE, fg=ui.FG, anchor="w", padx=8, font=("Segoe UI", 9)
                     ).grid(row=0, column=c + 1, sticky="ew", padx=(0, 2), pady=(0, 2))
        for tier in range(1, 5):
            tk.Label(grid, text=("I", "II", "III", "IV")[tier - 1], bg=ui.BG, fg=ui.DIM, width=3,
                     font=("Segoe UI", 9, "bold")).grid(row=tier, column=0, sticky="ns")
            for c in range(3):
                cell = tk.Frame(grid, bg=ui.BG)
                cell.grid(row=tier, column=c + 1, sticky="nsew", padx=(0, 2), pady=(0, 2))
                for k, label, col, t in mods:
                    if (col, t) != (c, tier):
                        continue
                    yes = var.get() and k not in picks["off"]
                    bg, fg = ON if yes else OFF
                    if k not in pics:
                        pics[k] = tk.PhotoImage(data=icons[k]) if k in icons else None
                    b = tk.Frame(cell, bg=bg, width=148, height=46, cursor="hand2")
                    b.pack(side="left", padx=2, pady=2)
                    b.pack_propagate(False)
                    parts = [b, tk.Label(b, image=pics[k] or "", bg=bg), tk.Label(
                        b, text="\u2611" if yes else "\u2610", bg=bg, fg=fg, font=("Segoe UI", 10)), tk.Label(
                        b, text=label, bg=bg, fg=fg, anchor="w", justify="left", wraplength=82, font=("Segoe UI", 8))]
                    parts[1].pack(side="left")
                    parts[2].pack(side="right", anchor="s")  # the tick has its own strip (it used to sit on long names)
                    parts[3].pack(side="left", fill="both", expand=True)
                    for w in parts:
                        w.bind("<Button-1>", lambda e, k=k: flip(k))
                tk.Frame(cell, bg=ui.BG, width=4, height=40).pack(side="left")  # an empty cell keeps its height

    def flip(k):
        if var.get():
            picks["off"] ^= {k}
            draw()

    def refresh():
        import skins
        var.set(on(mw))
        v = mw.player_vehicle(wt.get(), skins.GROUND)
        picks["vehicle"] = v if v != skins.GROUND else None
        picks["off"] = set(off(mw, v)) if picks["vehicle"] else set()
        name.set(skins.nice(v) if picks["vehicle"] else "(not set in Ask3lad's app)")
        draw()
        there = active(wt.get())
        state.set("" if there == var.get() and not restart[0] else
                  "Restart War Thunder once - the game reads the name file only when it starts." if there == var.get() else
                  "Press Apply, then restart War Thunder once.")

    def save():
        s = mw.load_app_settings().get("modules_off", {})
        if picks["vehicle"]:
            s.pop(picks["vehicle"], None)
            if picks["off"]:
                s[picks["vehicle"]] = sorted(picks["off"])
        mw.save_app_settings(real_modules_on=bool(var.get()), modules_off=s)
    return refresh, save
