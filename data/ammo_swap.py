"""Any shell in your ground vehicle's main gun (Customization > Ammo, 6 Dec 2026, Dani).

How the game does ammo (checked 6 Dec): every shell type is a game-wide "modification" (char.vromfs
config/modifications.blk - can't be changed) pointing at a block of the same name in the gun's weapon file; the
tank file lists the ones the tank has, and Ask3lad's test-drive mission loads up to 4 of them (bullets0..3 +
bulletsCount0..3 on the "You" unit; "" = the gun's default shell). So a shell from another gun goes in like this:
 - our copy of the main gun (ndx_tankweapons/ndx_ammo_main.blk) = the real gun + that shell's block, copied
   (data/shells.pack); Ask3lad's No Recoil lines come along
 - its name (and its ammo pack) in the tank file's modifications list
 - the slot + count in the mission (his and the Map Writer's)
 - the slot counts must fit the gun (bullets:i of the main gun) - else the last slot got none; "Gun holds" raises it
Tested on a T-90M: M829A3 (120 mm) and 3OF45 (152 mm, impact / radio fuze switch works) fired fine.
A game name can only hold one shell per gun: a shell whose name your gun already has can't come in from another gun.
Our lines end with  // NDX-ammo ; a changed line is kept as //NDX-ammo-was <original>.
Remembered per vehicle in mapwriter_settings.json "tank_ammo": {vehicle: {"slots": [key|None]*4, "n": [int|None]*4,
"cap": int|None}}. Data: data/shells.json + shells.pack from dev/generators/make_shells.py."""
import glob, json, os, re, zlib
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND = "ask3lad_ground_player"
TANK = os.path.join("content", "pkg_local", "gameData", "units", "tankModels", GROUND + ".blk")
ASK_GUN = os.path.join("content", "pkg_local", "gameData", "weapons", "ask3lad", "ask3lad_ground_gun.blk")
WRAP = "gameData/Weapons/ndx_tankweapons/ndx_ammo_main.blk"
MARK, WAS = "  // NDX-ammo", "//NDX-ammo-was "
ORANGE, DIM = "#f59e0b", "#8d9099"
TABS = [("Same calibre", "cal"), ("Tank & artillery guns", "gun"), ("Autocannons & MGs", "belt"), ("Ship guns", "naval")]
_d, _pack = {}, {}


def data():
    if not _d:
        try:
            with open(os.path.join(HERE, "shells.json"), encoding="utf-8") as f:
                _d.update(json.load(f))
        except (OSError, ValueError):
            _d.update(shells={}, guns={})
    return _d


def block_text(h):
    if not _pack:
        with open(os.path.join(HERE, "shells.pack"), "rb") as f:
            _pack.update(json.loads(zlib.decompress(f.read())))
    return _pack[h]


SLOT = re.compile(r"\s*(bullets(?:Count)?\d):")


def strip(text):
    """Our lines out, the originals back. A mission copied by the Map Writer can lose the marker at the end of our
    slot line (6 Dec, Dani: a removed 128 mm shell stayed in a battle) - so the slot line right after a restored one
    goes too."""
    out, drop = [], None
    for line in text.split("\n"):
        if drop and SLOT.match(line) and SLOT.match(line).group(1) == drop:
            drop = None
            continue
        drop = None
        if line.lstrip().startswith(WAS):
            out.append(line.lstrip()[len(WAS):])
            m = SLOT.match(out[-1])
            drop = m.group(1) if m else None
        elif not line.endswith(MARK.strip()):
            out.append(line)
    return "\n".join(out)


def read(p):
    with open(p, encoding="utf-8", errors="replace", newline="") as f:
        raw = f.read()
    return raw, strip(raw.replace("\r\n", "\n"))


def write(mw, p, raw, new):
    new = new.replace("\n", "\r\n") if "\r\n" in raw else new
    if new != raw:
        mw.write_atomic(p, new)
        return True
    return False


def label(key):
    s = data()["shells"].get(key)
    return "%s %s" % (s["n"], s["tl"]) if s else key


def main_gun(wt, lines):
    """(first Weapon's (w0, w1), gun file stem, Ask3lad's No Recoil lines) - the gun the game really uses."""
    import tank_weapons as tw
    ws = tw.slots(lines)[1]
    if not ws:
        return None, None, []
    stem, extra = ws[0][4][:-4], []
    ask = os.path.join(wt, ASK_GUN)
    if any("ask3lad/ask3lad_ground_gun.blk" in l for l in lines[-6:]) and os.path.isfile(ask):
        with open(ask, encoding="utf-8", errors="replace") as f:
            al = f.read().replace("\r\n", "\n").split("\n")
        m = re.search(r'([^/"]+)\.blk"', al[0]) if al and al[0].startswith("include") else None
        if m:
            stem, extra = m.group(1), al[1:]
    return ws[0][:2], stem.lower(), extra


def mission_files(wt):
    """Ask3lad's missions + the Map Writer's (6 Dec: battles built earlier kept a removed shell)."""
    return [p for d in ("Ask3lad", "Ask3lad_MapWriter") for p in glob.glob(os.path.join(wt, "UserMissions", d, "*.blk"))]


def you_block(lines):
    """(first, last) line of the "You" unit using Ask3lad's tank, or None."""
    for i, l in enumerate(lines):
        if l.strip() == 'name:t="You"':
            a = i - 1
            b = next((k for k in range(i, len(lines)) if lines[k].startswith("  }")), None)
            if b and any('unit_class:t="%s"' % GROUND in lines[k] for k in range(a, b)):
                return a, b
    return None


def set_slots(text, cfg, mark=True):
    """The "You" tank's ammo slots in a mission text (our slots / counts; None = leave his)."""
    lines = text.split("\n")
    yb = you_block(lines)
    if not yb:
        return text
    for k in range(yb[0], yb[1]):
        m = re.match(r'(\s*)bullets(Count)?(\d):(\w)=', lines[k])
        if not m:
            continue
        i = int(m.group(3))
        v = (cfg.get("n") or [None] * 4)[i] if m.group(2) else (cfg.get("slots") or [None] * 4)[i]
        if i > 3 or v is None:
            continue
        if not m.group(2):
            v = '"%s"' % data()["shells"].get(v, {}).get("mod", v) if v else '""'
        new = "%sbullets%s%d:%s=%s" % (m.group(1), m.group(2) or "", i, m.group(4), v)
        if new.strip() != lines[k].strip():
            lines[k] = (WAS + lines[k] + "\n" + new + MARK) if mark else new
    return "\n".join(lines)


def mission_slots(wt):
    """His loadout in ask3lad_testdrive.blk: ([4 names], [4 counts]) without our changes."""
    p = os.path.join(wt, "UserMissions", "Ask3lad", "ask3lad_testdrive.blk")
    names, counts = [""] * 4, [0] * 4
    if os.path.isfile(p):
        lines = read(p)[1].split("\n")
        yb = you_block(lines)
        for k in range(*yb) if yb else ():
            m = re.match(r'\s*bullets(Count)?(\d):\w=("?)([^"]*)\3', lines[k])
            if m and int(m.group(2)) < 4:
                if m.group(1):
                    counts[int(m.group(2))] = int(m.group(4) or 0)
                else:
                    names[int(m.group(2))] = m.group(4)
    return names, counts


def slot_mods(wt, cfg):
    """The game names of the 4 slots' shells, in slot order (yours, else his)."""
    names = mission_slots(wt)[0]
    out = []
    for i, k in enumerate((cfg.get("slots") or [None] * 4)[:4]):
        k = names[i] if k is None else k
        out.append(data()["shells"].get(k, {}).get("mod", k))
    return out


def slot_order(lines, order):
    """The game lists shells in the order of the tank's modifications list, not the mission's slots (6 Dec: the
    T-90M's ATGM, listed before its 3BM60, came first) - so the slots' shells go to the end of the list, in slot
    order (the originals kept as //NDX-ammo-was lines)."""
    tw = __import__("tank_weapons")
    mods = tw.blocks(lines, 0, len(lines), "modifications")
    if not mods:
        return lines
    moved = []
    for name in [n for i, n in enumerate(order) if n and n not in order[:i]]:
        a, b = tw.blocks(lines, 0, len(lines), "modifications")[0]
        bl = tw.blocks(lines, a + 1, b, re.escape(name))
        if not bl:
            continue
        x, y = bl[0]
        block = [l[:-len(MARK)] if l.endswith(MARK) else l for l in lines[x:y + 1]]
        lines[x:y + 1] = [WAS + l for l in lines[x:y + 1] if not l.endswith(MARK)]
        moved += [l + MARK for l in block]
    a, b = tw.blocks(lines, 0, len(lines), "modifications")[0]
    lines[b:b] = moved
    return lines


def loaded(wt, cfg):
    """Rounds in all 4 slots: yours, else his - the gun is made to hold at least that many."""
    counts = mission_slots(wt)[1]
    return sum(n if n is not None else counts[i] for i, n in enumerate((cfg.get("n") or [None] * 4)[:4]))


def cfg_for(wt, mw):
    v = mw.player_vehicle(wt, GROUND)
    return v, mw.load_app_settings().get("tank_ammo", {}).get(v) if v != GROUND else None


def patch_tank(wt, text, cfg, write_file, need=0, order=()):
    """Tank text (without our lines) + your shells -> new text."""
    lines = text.split("\n")
    wb, stem, extra = main_gun(wt, lines)
    if not wb:
        return text
    if stem not in data()["guns"]:
        return text  # not one of the game's ground guns (e.g. an aircraft gun swapped in): nothing we can do
    own = data()["guns"][stem]["own"]
    sh = data()["shells"]
    picks = [sh[k] for k in (cfg.get("slots") or []) if k and k in sh]
    foreign = [s for s in picks if s["mod"] not in own]
    cap = max(int(cfg.get("cap") or 0), need)  # 6 Dec: over the gun's capacity the last slot got no rounds
    for k in range(wb[0], wb[1] + 1):
        m = re.match(r"(\s*)bullets:i\s*=\s*(\d+)", lines[k])
        if m:
            if cap > int(m.group(2)):
                lines[k] = WAS + lines[k] + "\n" + "%sbullets:i = %d%s" % (m.group(1), cap, MARK)
            break
    mods = __import__("tank_weapons").blocks(lines, 0, len(lines), "modifications")
    if mods:
        a, b = mods[0]
        have = {l.split("{")[0].strip() for l in lines[a + 1:b] if l.startswith("\t") and not l.startswith("\t\t")}
        add = []
        for s in picks:
            for n in (s["req"], s["mod"]):
                if n and n not in have:
                    have.add(n)
                    add += ["\t%s {%s" % (n, MARK), "\t}%s" % MARK]
        lines[b:b] = add
        lines = slot_order(lines, order)
    if foreign:
        no_recoil = any("recoilMultiplier" in l for l in extra)
        out = ['include "#/develop/gameBase/gameData/Weapons/groundModels_weapons/%s.blk"' % stem] + extra
        done = set()
        for s in foreign:
            if s["mod"] in done:
                continue
            done.add(s["mod"])
            body = block_text(s["h"])
            if no_recoil:
                body = re.sub(r"(?m)^(\s*)recoilMultiplier:r=.*$", r"\1recoilMultiplier:r=0.0", body)
                if "recoilMultiplier" not in body:
                    body = body.replace("  bullet{", "  bullet{\n    recoilMultiplier:r=0.0")
            out += ["", "%s{" % s["mod"], body, "}"]
        write_file(os.path.join(wt, "content", "pkg_local", *WRAP.split("/")), "\r\n".join(out) + "\r\n")
        while lines and lines[-1] == "":
            lines.pop()
        lines += ['"@override:commonWeapons" { "@override:Weapon[1]" { "@override:blk":t = "%s"}}%s' % (WRAP, MARK), ""]
    return "\n".join(lines)


def apply(wt, mw):
    """Your shells on Ask3lad's tank file + his missions (none: both go back to his). Returns True if changed."""
    v, cfg = cfg_for(wt, mw)
    cfg = cfg or {}
    r = False
    p = os.path.join(wt, TANK)
    if os.path.isfile(p):
        raw, text = read(p)
        r = write(mw, p, raw, patch_tank(wt, text, cfg, mw.write_atomic, loaded(wt, cfg), slot_mods(wt, cfg))
                  if cfg else text)
    for m in mission_files(wt):
        raw, text = read(m)
        r = write(mw, m, raw, set_slots(text, cfg) if cfg else text) or r
    return r


def dress(wt, text, mw):
    """A mission the Map Writer is building: your shells in the "You" tank's slots."""
    cfg = cfg_for(wt, mw)[1]
    if not cfg:
        return text
    full = dict(cfg)
    names, counts = mission_slots(wt)  # his loadout for the slots you left alone
    full["slots"] = [s if s is not None else names[i] for i, s in enumerate((cfg.get("slots") or [None] * 4))]
    full["n"] = [n if n is not None else counts[i] for i, n in enumerate((cfg.get("n") or [None] * 4))]
    return set_slots(strip(text), full)  # marked, so a later Apply can take it back out


PICS = [("apds_fs", "apdsfs_tank"), ("apds", "apds_tank"), ("apcbc", "apcbc_tank"), ("aphebc", "aphebc_tank"),
        ("aphe", "aphe_tank"), ("apcr", "apcr_tank"), ("apbc", "apbc_tank"), ("apc", "apc_tank"), ("ap", "ap_tank"),
        ("sap", "sap_tank"), ("heat_fs", "heat_fs_tank"), ("heat", "heat_tank"), ("hesh", "hesh_tank"),
        ("he_frag_dist", "he_frag_dist_fuse_ship"), ("he_frag_radio", "he_frag_proxi_fuze_ship"), ("he", "he_frag_tank"),
        ("atgm", "atgm"), ("sam", "sam"), ("smoke", "smoke_tank"), ("shrapnel", "shrapnel_tank"),
        ("practice", "practice_tank"), ("rocket", "rocket_tank")]


def icon(name):
    """Overlay fallback for a shell the game's icon data doesn't know (ships' shells): a picture by its type."""
    s = next((x for x in data()["shells"].values() if x["mod"] == name), None)
    bt = (s or {}).get("bt", "").lower()
    return next((pic for k, pic in PICS if bt.startswith(k)), None) if bt else None


def native(lines, stem):
    """Your tank's own shells: [(slot name, shell, type)] - the default one ("") + the ones its file lists."""
    g = data()["guns"].get(stem or "", {})
    mods = __import__("tank_weapons").blocks(lines, 0, len(lines), "modifications")
    have = set()
    if mods:
        a, b = mods[0]
        have = {l.split("{")[0].strip() for l in lines[a + 1:b] if l.startswith("\t") and not l.startswith("\t\t")}
    out = [("", (g.get("def") or ["default shell", ""])[0], (g.get("def") or ["", ""])[1])] if g else []
    return out + [(m, v[0], v[1]) for m, v in g.get("own", {}).items() if m in have]


def build_section(parent, wt, mw):
    """The Ammo page: your slots + your tank's own shells (left), shells from other guns (right). Returns (refresh, save).
    6 Dec (Dani): own shells only on the left, finder tabs by kind of gun, names the way the game shows them."""
    ttk.Label(parent, justify="left", wraplength=1000, foreground=DIM, text=(
        "Ask3lad's test drive loads 4 ammo slots. Select a slot, then pick one of your tank's own shells (left) or "
        "any real shell from another gun (right) and put it in. If you load more than the gun holds, it's made to hold "
        "them all. A shell keeps its own power and fuzes, and the sight adapts to it. Gun-launched missiles fire with the "
        "main gun key. Press Apply at the bottom when done.")
              ).pack(anchor="w", padx=12, pady=(8, 4))
    cols = ttk.Frame(parent); cols.pack(fill="both", expand=True, padx=12, pady=4)
    cols.columnconfigure(0, weight=2, uniform="c"); cols.columnconfigure(1, weight=3, uniform="c")
    cols.rowconfigure(0, weight=1)

    def tree(master, spec, height):
        t = ttk.Treeview(master, columns=[c for c, _, _ in spec], show="headings", height=height, selectmode="browse")
        for c, w, txt in spec:
            t.heading(c, text=txt, anchor="w"); t.column(c, width=w, anchor="w", stretch=c in ("shell", "gun", "on"))
        t.tag_configure("new", foreground=ORANGE); t.tag_configure("dim", foreground=DIM)
        return t

    left = ttk.LabelFrame(cols, text="Your tank", padding=8); left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    ttk.Label(left, text="Ammo slots", font=("Segoe UI", 9, "bold")).pack(anchor="w")
    mine = tree(left, (("slot", 40, "Slot"), ("shell", 150, "Shell"), ("type", 110, "Type"), ("n", 60, "Rounds")), 4)
    mine.pack(fill="x", pady=(2, 4))
    f = ttk.Frame(left); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Rounds:").pack(side="left")
    n_var = tk.IntVar(value=10)
    n_box = ttk.Spinbox(f, from_=0, to=500, textvariable=n_var, width=5, command=lambda: set_n())
    n_box.pack(side="left", padx=4)
    n_box.bind("<Return>", lambda e: set_n()); n_box.bind("<FocusOut>", lambda e: set_n())
    ttk.Button(f, text="Empty", command=lambda: empty()).pack(side="left", padx=(10, 0))
    ttk.Button(f, text="Back to Ask3lad's", command=lambda: undo()).pack(side="left", padx=6)
    ttk.Button(f, text="Undo all", command=lambda: clear()).pack(side="left")
    f = ttk.Frame(left); f.pack(anchor="w", fill="x", pady=(6, 0))
    ttk.Label(f, text="Gun holds:").pack(side="left")
    cap_var = tk.IntVar(value=40)
    cap_box = ttk.Spinbox(f, from_=1, to=500, textvariable=cap_var, width=5, command=lambda: set_cap())
    cap_box.pack(side="left", padx=4)
    cap_box.bind("<Return>", lambda e: set_cap()); cap_box.bind("<FocusOut>", lambda e: set_cap())
    total = tk.StringVar()
    ttk.Label(f, textvariable=total).pack(side="left", padx=8)
    ttk.Label(left, text="Your tank's own shells", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12, 0))
    owns = tree(left, (("shell", 150, "Shell"), ("type", 150, "Type")), 6)
    owns.pack(fill="both", expand=True, pady=(2, 4))
    ttk.Button(left, text="Put in the selected slot", command=lambda: put(owns)).pack(anchor="w")
    tip = tk.StringVar()
    ttk.Label(left, textvariable=tip, foreground=DIM, wraplength=420, justify="left").pack(anchor="w", pady=(6, 0))
    atip = tk.StringVar()  # 8 Dec: a shell that won't work as loaded, in yellow
    ttk.Label(left, textvariable=atip, foreground="#e8c547", wraplength=420, justify="left").pack(anchor="w")

    right = ttk.LabelFrame(cols, text="Shells from other guns", padding=8); right.grid(row=0, column=1, sticky="nsew")
    nb = ttk.Notebook(right)
    for t, _ in TABS:
        nb.add(ttk.Frame(nb, height=1), text=t)
    nb.pack(anchor="w", fill="x", pady=(0, 4))
    f = ttk.Frame(right); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Find:").pack(side="left")
    q = tk.StringVar()
    ttk.Entry(f, textvariable=q, width=24).pack(side="left", padx=6)
    count = tk.StringVar()
    ttk.Label(f, textvariable=count, foreground=DIM).pack(side="left", padx=8)
    res = tree(right, (("shell", 150, "Shell"), ("type", 110, "Type"), ("cal", 45, "mm"), ("gun", 170, "Gun"),
                       ("on", 170, "Used by")), 16)
    res.pack(fill="both", expand=True, pady=(4, 4))
    ttk.Button(right, text="Put in the selected slot", command=lambda: put(res)).pack(anchor="w")
    why = tk.StringVar()
    ttk.Label(right, textvariable=why, foreground=DIM, wraplength=620, justify="left").pack(anchor="w", pady=(4, 0))

    st = dict(vehicle=None, stem=None, cal=0, own={}, native=[], his=([""] * 4, [0] * 4), cap0=40, cfg=None, note="")

    # 11 Dec (Dani): hover a shell in any of the three lists -> its numbers + the game's penetration clip
    import shell_card
    card = shell_card.Card(parent)

    def of_name(name):  # a shell by its game name -> (name, type, stats)
        nat = next((x for x in st["native"] if x[0] == name), None)
        if nat and st["stem"]:
            return nat[1], nat[2], shell_card.shell(mw, "groundmodels_weapons/%s.blk" % st["stem"], name)
        sh = data()["shells"].get(name)
        return (sh["n"], sh["tl"], shell_card.shell(mw, sh["src"], sh["mod"])) if sh else None

    def of_slot(i):
        s = ((st["cfg"] or {}).get("slots") or [None] * 4)[int(i)]
        return None if slot_view(int(i))[0] == "- empty -" else of_name(s if s is not None else st["his"][0][int(i)])
    card.watch(mine, of_slot); card.watch(owns, lambda r: of_name("" if r == "__default__" else r)); card.watch(res, of_name)

    def cfg():
        if st["cfg"] is None:
            st["cfg"] = {"slots": [None] * 4, "n": [None] * 4, "cap": None}
        return st["cfg"]

    def slot_view(i):
        """(shell, type, rounds, changed by you?)"""
        c = st["cfg"] or {}
        s, n = (c.get("slots") or [None] * 4)[i], (c.get("n") or [None] * 4)[i]
        name = s if s is not None else st["his"][0][i]
        rounds = n if n is not None else st["his"][1][i]
        new = s is not None or n is not None
        if rounds == 0 and (name == "" or s is None):
            return "- empty -", "", 0, new
        nat = next((x for x in st["native"] if x[0] == name), None)
        if nat:
            return nat[1], nat[2], rounds, new
        sh = data()["shells"].get(name)
        return (sh["n"], sh["tl"], rounds, new) if sh else (name, "", rounds, new)

    def show(keep=None):
        mine.delete(*mine.get_children())
        tot = 0
        for i in range(4):
            n, t, r, new = slot_view(i)
            tot += r
            mine.insert("", "end", iid=str(i), values=(i + 1, n, t, r), tags=("new",) if new else ())
        mine.selection_set(keep or (mine.selection() or ("0",))[0])
        cap = (st["cfg"] or {}).get("cap") or st["cap0"]
        total.set("loaded %d of %d" % (tot, cap) + ("  - the gun will be made to hold %d" % tot if tot > cap else ""))
        tip.set(st["note"] or "Orange = your changes.")
        warn = []
        try:
            import radar_extras
            others = radar_extras.vehicle_sensors(wt.get(), mw)[1]
        except Exception:
            others = None
        for i in range(4):  # a beam-riding missile from another gun needs the sensor your tank may not have
            k = ((st["cfg"] or {}).get("slots") or [None] * 4)[i]
            sh = data()["shells"].get(k or "")
            if sh and others is not None and not any("laserbeamriding" in x for x in others) and \
                    re.search(r"beamRider:b=yes", block_text(sh["h"])):
                warn.append("Slot %d: %s rides a laser beam - add the Beam-riding sensor (Radar tab > Extra sensors), "
                            "or it flies blind." % (i + 1, sh["n"]))
        atip.set("\n".join("\u26a0 " + x for x in warn))

    def sel_slot():
        s = mine.selection()
        return int(s[0]) if s else None

    def on_mine(*_):
        i = sel_slot()
        if i is not None:
            n_var.set(slot_view(i)[2])
    mine.bind("<<TreeviewSelect>>", on_mine)

    def search(*_):
        words, tab = q.get().lower().split(), TABS[nb.index("current")][1] if nb.tabs() else "cal"
        res.delete(*res.get_children())
        rows = {}
        for k, s in data()["shells"].items():
            if s["mod"] in st["own"]:  # your gun has a shell under that name: it can't come in (and yours are left)
                continue
            if tab == "cal" and (s["cat"] == "naval" or s["cal"] != st["cal"]):
                continue
            if tab != "cal" and s["cat"] != tab:
                continue
            if not all(w in (s["n"] + " " + s["tl"] + " " + s["gun"] + " " + " ".join(s["on"])).lower() for w in words):
                continue
            r = rows.setdefault((s["cal"], s["n"], s["tl"]), [k, [], []])  # the same shell from several guns: one row
            if s["gun"] not in r[1]:
                r[1].append(s["gun"])
            r[2] += [v for v in s["on"] if v not in r[2]]
        hits = sorted(rows.items())
        for (cal, n, t), (k, guns, on) in hits[:1500]:
            res.insert("", "end", iid=k, values=(n, t, cal or "", guns[0] + (" +%d" % (len(guns) - 1) if len(guns) > 1 else ""),
                                                 ", ".join(on[:3]) + (" +%d" % (len(on) - 3) if len(on) > 3 else "")))
        count.set("%d shells" % len(hits) if len(hits) <= 1500 else "%d shells (first 1500)" % len(hits))
        why.set("")
    q.trace_add("write", search)
    nb.bind("<<NotebookTabChanged>>", search)

    def put(src):
        i, sel = sel_slot(), src.selection()
        if i is None or not sel or not st["vehicle"]:
            return
        k = "" if sel[0] == "__default__" else sel[0]
        c = cfg()
        s = data()["shells"].get(k) if src is res else None
        if s:
            clash = [j for j in range(4) if j != i and (c["slots"][j] or "") in data()["shells"]
                     and data()["shells"][c["slots"][j]]["mod"] == s["mod"] and c["slots"][j] != k]
            if clash:
                why.set("Slot %d has another shell under the same game name - only one of them fits the gun." % (clash[0] + 1))
                return
        c["slots"][i] = k
        if slot_view(i)[2] == 0:
            c["n"][i] = 10
        why.set("")
        show(str(i))

    def set_n():
        i = sel_slot()
        try:
            n = int(n_var.get())
        except (tk.TclError, ValueError):
            return
        if i is not None and st["vehicle"] and 0 <= n <= 500 and n != slot_view(i)[2]:
            cfg()["n"][i] = n
            show(str(i))

    def empty():
        i = sel_slot()
        if i is not None and st["vehicle"]:
            cfg()["slots"][i], cfg()["n"][i] = "", 0
            show(str(i))

    def set_cap():
        try:
            n = int(cap_var.get())
        except (tk.TclError, ValueError):
            return
        if st["vehicle"] and 1 <= n <= 500:
            cfg()["cap"] = None if n == st["cap0"] else n
            show()

    def undo():
        i = sel_slot()
        if i is not None and st["cfg"]:
            st["cfg"]["slots"][i] = st["cfg"]["n"][i] = None
            show(str(i))

    def clear():
        st["cfg"] = None
        cap_var.set(st["cap0"])
        show()

    def refresh():
        w = wt.get()
        v = mw.player_vehicle(w, GROUND)
        p = os.path.join(w, TANK)
        found = v != GROUND and os.path.isfile(p)
        st.update(vehicle=v if found else None, stem=None, own={}, native=[], cal=0, note="")
        owns.delete(*owns.get_children())
        if found:
            import tank_weapons as tw
            lines = read(p)[1].split("\n")
            wb, stem, _ = main_gun(w, lines)
            g = data()["guns"].get(stem or "")
            st.update(stem=stem, own=(g or {}).get("own", {}), native=native(lines, stem))
            st["cap0"] = int(tw.value(lines, wb[0], wb[1], "bullets") or 0) if wb else 0
            st["cal"] = next((s["cal"] for s in data()["shells"].values() if s["src"].endswith("/%s.blk" % stem)), 0)
            st["his"] = mission_slots(w)
            try:
                import skins
                name = skins.nice(v)
            except Exception:
                name = v
            left.configure(text="Your tank: %s - %s" % (name, tw.nice(stem + ".blk")))
            for m, n, t in st["native"]:
                owns.insert("", "end", iid=m or "__default__", values=(n, t))
            if not g:
                st["note"] = "Your main gun isn't one of the game's own ground guns, so shells can't be swapped in."
        else:
            left.configure(text="Your tank")
            st["note"] = "Not set yet - Apply a ground test drive in Ask3lad's app, then 'Reload vehicles'."
        if not data()["shells"]:
            st["note"] = "shells.json is missing from the data folder."
        c = mw.load_app_settings().get("tank_ammo", {}).get(v) if found else None
        st["cfg"] = json.loads(json.dumps(c)) if c else None
        cap_var.set((c or {}).get("cap") or st["cap0"])
        show("0")
        search()

    def save():
        if not st["vehicle"]:
            return
        ta = mw.load_app_settings().get("tank_ammo", {})
        c = st["cfg"]
        if c and (any(x is not None for x in c["slots"] + c["n"]) or c.get("cap")):
            ta[st["vehicle"]] = c
        else:
            ta.pop(st["vehicle"], None)
        mw.save_app_settings(tank_ammo=ta)

    return refresh, save
