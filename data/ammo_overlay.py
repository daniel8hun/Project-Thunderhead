"""Shell icons overlay: Ask3lad's copied tank has no shell pictures in the game's ammo bar (the game has no
ammo data under that made-up name). This draws them over the game, into the empty boxes: a small see-through,
click-through window that is only shown while you sit in Ask3lad's tank (the game's localhost:8111 feed).

Which shell is in which box comes from Ask3lad's mission (bullets0..3 of your "You" tank, box 1 = his top row),
the pictures and rules from the game itself (data\\shell_icons.json + data\\shell_icons\\, 27 Nov 2026). The game must run in "fullscreen window" (borderless) mode."""
import base64, io, json, os, re, threading, time, urllib.request
import tkinter as tk
from tkinter import ttk

KEY = "#010203"          # this colour is see-through
BOX, PITCH, TOP = 66, 70, 4  # one ammo box, box to box, at 1080p with the compact (75 %) HUD - scaled by "size"
PLAYER = "ask3lad_ground_player"
DEFAULT = dict(on=False, x=787, y=1000, size=100, gap=100, icon=100, dx=0, dy=0, column=False, marks=True)
# The fine-tuning number boxes (11 Dec, Dani: more freedom): (label, settings key, lowest, highest). A new line here
# is a new box; draw() decides what the number does.
TUNE = [("Spacing %:", "gap", 20, 500), ("Picture %:", "icon", 30, 300), ("Picture right:", "dx", -200, 200),
        ("Picture down:", "dy", -200, 200)]
# The game's marks behind a shell picture (config/gui.blk bullets_features_icons; "" = none) - see make_shell_marks.py
PLATE = ("armor_vsmall", "armor_small", "armor_middle", "armor_big", "")
BLAST = ("damage_small", "damage", "explosion_small", "explosion_middle", "explosion_big", "")


def ask3lad_db(mw):
    """Ask3lad's database folder: the folder picked with "Find Ask3lad's App..." (settings), else an "Ask3lad..."
    folder next to the Map Writer's folder, or one level further up (a zip unpacked into a folder of its own).
    16 Dec 2026 (his database 3.15 for game 2.63): his app's own "Check Now" update does not touch that folder -
    it puts each database into %APPDATA%\\ask3lad.testdrive3\\databases\\<version>. The newest of all of them
    (by its manifest's dbVersion) is the one his app uses, so it is the one read here."""
    s = mw.load_app_settings().get("ask3lad_dir")
    near, up = [], os.path.dirname(mw.HERE)
    for d in (up, os.path.dirname(up)):
        try:
            near += [os.path.join(d, n) for n in sorted(os.listdir(d), reverse=True) if n.lower().startswith("ask3lad")]
        except OSError:
            pass
    found = next((os.path.join(d, "database") for d in ([s] if s else []) + near
                  if os.path.isfile(os.path.join(d, "database", "ground.json"))), None)
    if not found:
        return None  # his app isn't here: nothing of ours should run on a database alone
    own = os.path.join(os.environ.get("APPDATA", ""), "ask3lad.testdrive3", "databases")
    try:
        dbs = [found] + [os.path.join(own, n) for n in os.listdir(own)]
    except OSError:
        dbs = [found]

    def version(d):
        try:
            with open(os.path.join(d, "manifest.json"), encoding="utf-8") as f:
                return tuple(int(x) for x in str(json.load(f).get("dbVersion", "0")).split("."))
        except (OSError, ValueError):
            return (0,)
    return max((d for d in dbs if os.path.isfile(os.path.join(d, "ground.json"))), key=version)


def pick_ask3lad(mw):
    """Let the user point at Ask3lad's app folder; saved as "ask3lad_dir" in the settings. True if it has his database."""
    from tkinter import filedialog, messagebox
    d = filedialog.askdirectory(title="Pick the Ask3lad Test Drive 3.0 folder (the one with the database folder)")
    if not d:
        return False
    d = os.path.normpath(d)
    if os.path.basename(d).lower() == "database":
        d = os.path.dirname(d)
    if not os.path.isfile(os.path.join(d, "database", "ground.json")):
        messagebox.showwarning("Ask3lad's app", "That folder has no database\\ground.json.\n"
                               "Pick the folder Ask3lad Test Drive 3.0 is installed in.")
        return False
    mw.save_app_settings(ask3lad_dir=d)
    try:  # the hover card keeps what it read; read again with the new folder
        import shell_card
        shell_card._stats = None
    except ImportError:
        pass
    return True


HERE = os.path.dirname(os.path.abspath(__file__))
WREF = re.compile(r'groundmodels_weapons/([^"/]+)\.blk"', re.I)
_icons = {}


def icon_data():
    """data\\shell_icons.json: the game's own picture rules per shell (dev\\generators\\make_shell_icons.py)."""
    if not _icons:
        with open(os.path.join(HERE, "shell_icons.json"), encoding="utf-8") as f:
            _icons.update(json.load(f))
    return _icons


def loadout(wt, mw):
    """Per ammo box (4): None = empty, else (picture files, belt?, width/height of one picture, mark files).
    [] if unknown. Marks (11 Dec): the game's blast and armour-plate pictures for that shell on that tank.
    27 Nov: pictures and rules come from the game files (was Ask3lad's database: SAMs/ATGMs showed as rockets,
    autocannon belts as one shell, proximity HE as plain HE)."""
    import ammo_swap
    path = ammo_swap.his_mission(wt)  # the mission his app wrote last (19 Dec: also a Workshop or imported one)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    yb = ammo_swap.you_block(lines)
    if not yb:
        return []
    you = "\n".join(lines[yb[0]:yb[1]])
    names = dict(re.findall(r'bullets(\d):t="([^"]*)"', you))
    counts = dict(re.findall(r"bulletsCount(\d):i=(\d+)", you))
    d = icon_data()
    # weapon files: Ask3lad's copy of your tank first (his Weapon Override lands there), then the real tank's
    own = os.path.join(wt, "content", "pkg_local", "gameData", "units", "tankModels", PLAYER + ".blk")
    try:
        with open(own, encoding="utf-8", errors="replace") as f:
            order = [w.lower() for w in WREF.findall(f.read())]
    except OSError:
        order = []
    tank = mw.player_vehicle(wt, PLAYER).lower()
    order += d["vehicles"].get(tank, [])
    mk = d.get("marks", {})
    mine = mk.get("veh", {}).get(tank, {})
    order = [w for i, w in enumerate(order) if w in d["weapons"] and w not in order[:i]]
    if not order:
        return []
    out = []
    for i in "0123":
        name = names.get(i, "")
        key = d["mods"].get(name, name)  # no name = the tank's stock shell
        s = None if int(counts.get(i, 0)) <= 0 else next(
            (d["weapons"][w][key] for w in order if key in d["weapons"][w]), None)
        if not s and key and int(counts.get(i, 0)) > 0:  # a shell from another gun (Ammo page, 6 Dec)
            s = next((v[key] for v in d["weapons"].values() if key in v), None)
            if not s:
                try:
                    import ammo_swap
                    bt = ammo_swap.icon(key)
                except Exception:
                    bt = None
                s = [bt, False] if bt and os.path.isfile(os.path.join(HERE, "shell_icons", bt + ".png")) else None
        if not s:
            out.append(None)
            continue
        files = [os.path.join(HERE, "shell_icons", n + ".png") for n in s[:-1]]
        ratio = d["ratio"].get(s[0], d["ratio"].get("default", 0.2)) if s[-1] else None
        gun = next((w for w in order if key in d["weapons"][w]), "")
        num = 0 if s[-1] else (mine.get(name) or mk.get("mods", {}).get(name, 0)) if name else \
            (mine.get("@" + gun) or mk.get("stock", {}).get(gun, 0))  # belts have no marks
        marks = [os.path.join(HERE, "shell_icons", "mark_%s.png" % n) for n in
                 (BLAST[num // 10 - 1:num // 10][:1] + PLATE[num % 10 - 1:num % 10][:1]) if n] if num else []
        out.append((files, s[-1], ratio, [f for f in marks if os.path.isfile(f)]))
    return out


def belt_strip(files, ratio):
    """Several bullets side by side, spaced the way the game's ammo box does it (bulletsvisual.nut)."""
    from PIL import Image
    n = len(files)
    count = n * max(1, int(min(4, int(1.0 / ratio)) // n))
    size = 400
    w = round(size * ratio)
    space = size - w * count
    sep = space / (count + 1) if space > 0 else (space if count == 1 else space / (count - 1))
    x = sep if space > 0 else 0.0
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pics = [Image.open(f).convert("RGBA").resize((w, size), Image.LANCZOS) for f in files]
    for k in range(count):
        im.alpha_composite(pics[k % n], (round(x), 0))
        x += w + sep
    return im


def picture(box, height, with_marks=True):
    """An ammo box's picture as a Tk image: scaled to this height, soft edges blended onto dark (no colour fringe).
    With marks: the game's way (gui/weaponry/bullets.tpl) - blast and plate fill the square, the shell is drawn
    over them, as big as fits, in the middle."""
    from PIL import Image
    files, belt, ratio, marks = box
    im = belt_strip(files, ratio) if belt else Image.open(files[0]).convert("RGBA")
    if marks and with_marks:
        side = 300
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        for f in marks:
            sq.alpha_composite(Image.open(f).convert("RGBA").resize((side, side), Image.LANCZOS))
        k = min(side / im.width, side / im.height)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        sq.alpha_composite(im, ((side - im.width) // 2, (side - im.height) // 2))
        im = sq
    im = im.crop(im.getbbox() or (0, 0) + im.size)
    w = max(1, round(im.width * height / im.height))
    im = im.resize((w, height), Image.LANCZOS)
    dark = Image.new("RGBA", im.size, (22, 24, 27, 255))
    flat = Image.alpha_composite(dark, im).convert("RGB")
    key = Image.new("RGB", im.size, tuple(int(KEY[i:i + 2], 16) for i in (1, 3, 5)))
    key.paste(flat, mask=im.getchannel("A").point(lambda a: 255 if a > 60 else 0))
    buf = io.BytesIO()
    key.save(buf, "PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def game_in_front():
    """Is War Thunder the active window? (True when that can't be told.)"""
    try:
        import ctypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        buf = ctypes.create_unicode_buffer(200)
        u.GetWindowTextW(u.GetForegroundWindow(), buf, 200)
        return "war thunder" in buf.value.lower()
    except Exception:
        return True


class Overlay:
    def __init__(self, root, wt, mw):
        self.root, self.wt, self.mw = root, wt, mw
        self.cfg = dict(DEFAULT, **mw.load_app_settings().get("overlay", {}))
        self.win = None
        self.placing = False
        self.in_tank = False   # set by the feed thread
        self.status = ""
        self.seen = None       # (mission file time, size): redraw when Ask3lad's loadout changes
        self.imgs = []
        self.pad = 0
        threading.Thread(target=self.feed, daemon=True).start()
        root.after(500, self.tick)

    def save(self):
        self.mw.save_app_settings(overlay=self.cfg)

    def feed(self):
        """Are you sitting in Ask3lad's tank right now? (The game answers on localhost:8111 while it runs.)"""
        while True:
            ok = False
            if self.cfg["on"]:
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8111/indicators", timeout=1.5) as r:
                        d = json.loads(r.read().decode("utf-8", "replace"))
                    ok = bool(d.get("valid")) and str(d.get("type", "")).endswith(PLAYER)
                except Exception:
                    ok = False
            self.in_tank = ok
            time.sleep(1.0)

    def make(self):
        w = self.win = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.configure(bg=KEY)
        try:
            w.attributes("-topmost", True)
            w.attributes("-transparentcolor", KEY)  # Windows only
        except tk.TclError:
            pass
        self.cv = tk.Canvas(w, bg=KEY, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", lambda e: setattr(self, "grab", (e.x, e.y)))
        self.cv.bind("<B1-Motion>", self.drag)
        self.through = None  # what the window is set to; applied once it is on screen (see tick)

    def click_through(self, yes):
        """Mouse clicks go through to the game (not while placing)."""
        try:
            import ctypes
            u = ctypes.windll.user32
            u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
            u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
            h = int(self.win.wm_frame(), 16)  # the window's outer frame
            style = u.GetWindowLongW(h, -20)
            flags = 0x20 | 0x08000000  # transparent to the mouse, never takes the focus
            u.SetWindowLongW(h, -20, (style | flags) if yes else style & ~flags)
        except Exception:
            pass

    def drag(self, e):
        if self.placing:
            self.cfg["x"] += e.x - self.grab[0]
            self.cfg["y"] += e.y - self.grab[1]
            self.win.geometry("+%d+%d" % (self.cfg["x"] - self.pad, self.cfg["y"] - self.pad))

    def draw(self):
        c = self.cfg
        k = c["size"] / 100.0
        box, pitch = round(BOX * k), round(PITCH * k * c["gap"] / 100.0)
        high = round((BOX - 22) * k * c["icon"] / 100.0)  # the box's lower strip stays free: the shell count
        pad = max(abs(c["dx"]), abs(c["dy"])) + max(0, high - box) + 4  # room for a moved or bigger picture
        self.pad = pad  # the window starts this far up-left of the first box (see drag / place)
        long, short = pitch * 3 + box + 2 * pad, box + 2 * pad
        self.win.geometry("%dx%d+%d+%d" % (((short, long) if c["column"] else (long, short)) + (c["x"] - pad, c["y"] - pad)))
        self.cv.delete("all")
        self.imgs = []
        try:
            icons = loadout(self.wt.get(), self.mw)
            self.status = "" if icons else "Can't read your tank's shells (Ask3lad's mission or your tank not found)."
        except Exception as e:
            icons, self.status = [], "Can't read your tank's shells: %s" % e
        for i in range(4):
            x, y = (pad, pad + i * pitch) if c["column"] else (pad + i * pitch, pad)
            if self.placing:  # filled: see-through pixels can't be grabbed with the mouse
                self.cv.create_rectangle(x + 1, y + 1, x + box - 1, y + box - 1, outline="#ffd400", width=3, fill="#6b5900")
                self.cv.create_text(x + box - 8, y + box - 9, text=str(i + 1), fill="#ffd400", font=("Segoe UI", 9, "bold"))
            if i < len(icons) and icons[i] and all(os.path.isfile(f) for f in icons[i][0]):
                try:
                    img = picture(icons[i], high, c["marks"])
                except Exception:
                    continue
                self.imgs.append(img)
                self.cv.create_image(x + box // 2 + c["dx"], y + round(TOP * k) + c["dy"], image=img, anchor="n")

    def tick(self):
        try:
            show = self.cfg["on"] and (self.placing or (self.in_tank and game_in_front()))
            if show and not self.win:
                self.make()
            if self.win:
                import ammo_swap
                path = ammo_swap.his_mission(self.wt.get())
                now = (os.path.getmtime(path) if os.path.isfile(path) else 0, self.placing, sorted(self.cfg.items()))
                if show and now != self.seen:
                    self.seen = now
                    self.draw()
                if show:
                    self.win.deiconify()
                    self.win.lift()
                    self.win.attributes("-topmost", True)
                    if self.through != (not self.placing):
                        self.through = not self.placing
                        self.click_through(self.through)
                    if self.placing:
                        self.status = "Placing: boxes at %d, %d on a %d x %d screen - drag them onto the ammo boxes." % (
                            self.cfg["x"], self.cfg["y"], self.win.winfo_screenwidth(), self.win.winfo_screenheight())
                else:
                    self.win.withdraw()
        except Exception as e:
            self.status = "Overlay problem: %s" % e
        self.root.after(400, self.tick)

    def place(self, yes):
        self.placing = yes
        self.seen = None
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if yes and (not self.cfg.get("placed") or not (0 <= self.cfg["x"] <= sw - 100 and 0 <= self.cfg["y"] <= sh - 40)):
            self.cfg["x"], self.cfg["y"] = sw // 2 - 140, sh // 2  # first time (or off the screen): mid-screen
        if not yes:
            self.status = ""
            self.cfg["placed"] = True
            self.save()


def build_section(parent, wt, mw):
    """The overlay's controls (in the Additional Vehicle Customization tab)."""
    ov = Overlay(parent.winfo_toplevel(), wt, mw)
    import ui  # 26 Nov: the page style - two settings rows
    ui.hint(parent, "Ask3lad's tank shows empty ammo boxes in game. This draws the shell pictures over them while you "
            "sit in it (keep the Map Writer open; the game must run in 'fullscreen window' mode). First time: press "
            "'Place it' and move the yellow boxes onto the game's ammo boxes with the Left / Top numbers (Alt+Tab to "
            "the Map Writer; arrow keys in a number box move it 1 pixel) or by dragging, then press 'Done'."
            ).pack(anchor="w", pady=(0, 6))
    ui.section(parent, "Shell icons in the game (ground)", first=True)
    f_on = ui.row(parent, "Show shell icons over the game", "Keep the Map Writer open while you play")
    f = ui.row(parent, "Position and size", "'Place it', move the yellow boxes onto the game's ammo boxes, then 'Done'")
    on = tk.BooleanVar(value=ov.cfg["on"])
    size = tk.IntVar(value=ov.cfg["size"])
    info = tk.StringVar()

    def set_on():
        ov.cfg["on"] = on.get()
        if not on.get() and ov.placing:
            toggle_place()
        ov.save()

    def toggle_place():
        ov.place(not ov.placing)
        btn.configure(text="Done" if ov.placing else "Place it")
        if ov.placing and not on.get():
            on.set(True); ov.cfg["on"] = True

    def set_size(*_):
        try:
            ov.cfg["size"] = max(50, min(200, int(size.get())))
        except (tk.TclError, ValueError):
            return
        if not ov.placing:
            ov.save()

    xv, yv = tk.IntVar(value=ov.cfg["x"]), tk.IntVar(value=ov.cfg["y"])

    def set_pos(*_):  # by numbers: the game keeps the mouse, so dragging over it is awkward
        try:
            x, y = int(xv.get()), int(yv.get())
        except (tk.TclError, ValueError):
            return
        if (x, y) != (ov.cfg["x"], ov.cfg["y"]):
            ov.cfg["x"], ov.cfg["y"] = x, y
            ov.cfg["placed"] = True
            ov.save()

    def follow():  # a drag (or the first placing) moves the numbers along
        if xv.get() != ov.cfg["x"] or yv.get() != ov.cfg["y"]:
            xv.set(ov.cfg["x"]); yv.set(ov.cfg["y"])
        parent.after(500, follow)

    ttk.Checkbutton(f_on, variable=on, command=set_on, style=ui.on_card("check")).pack(side="left")
    btn = ttk.Button(f, text="Place it", command=toggle_place, style=ui.on_card("button")); btn.pack(side="left")
    ttk.Label(f, text="Size %:", style=ui.on_card()).pack(side="left", padx=(12, 2))
    ttk.Spinbox(f, from_=50, to=200, increment=1, width=5, textvariable=size, command=set_size).pack(side="left")
    size.trace_add("write", set_size)
    for lab, var in (("Left:", xv), ("Top:", yv)):  # below 0: a second screen to the left / above
        ttk.Label(f, text=lab, style=ui.on_card()).pack(side="left", padx=(12, 2))
        ttk.Spinbox(f, from_=-9999, to=9999, increment=1, width=6, textvariable=var, command=set_pos).pack(side="left")
        var.trace_add("write", set_pos)
    # fine tuning (11 Dec): one number box per TUNE line, two tick boxes, and back to the standard look
    f2 = ui.row(parent, "Fine tuning", "Spacing between the boxes, the picture's size and place inside its box")
    tune = {}

    def number(label, key, lo, hi):
        v = tune[key] = tk.IntVar(value=ov.cfg[key])

        def put(*_):
            try:
                n = max(lo, min(hi, int(v.get())))
            except (tk.TclError, ValueError):
                return
            if n != ov.cfg[key]:
                ov.cfg[key] = n
                ov.save()
        ttk.Label(f2, text=label, style=ui.on_card()).pack(side="left", padx=(0, 2))
        ttk.Spinbox(f2, from_=lo, to=hi, increment=1, width=5, textvariable=v, command=put).pack(side="left", padx=(0, 12))
        v.trace_add("write", put)
    for line in TUNE:
        number(*line)
    f3 = ui.row(parent, "Look", "Marks: the armour plate and blast the game draws behind each shell")
    ticks = {k: tk.BooleanVar(value=bool(ov.cfg[k])) for k in ("marks", "column")}

    def tick(k):
        ov.cfg[k] = ticks[k].get()
        ov.save()
    for k, text in (("marks", "Game-style marks"), ("column", "Boxes in a column")):
        ttk.Checkbutton(f3, text=text, variable=ticks[k], command=lambda k=k: tick(k), style=ui.on_card("check")).pack(side="left", padx=(0, 14))

    def standard():  # everything but on / off and the position
        for k in ("size", "gap", "icon", "dx", "dy", "column", "marks"):
            ov.cfg[k] = DEFAULT[k]
            (tune.get(k) or ticks.get(k) or size).set(DEFAULT[k])
        ov.save()
    ttk.Button(f3, text="Standard look", command=standard, style=ui.on_card("button")).pack(side="left")
    parent.after(500, follow)
    ttk.Label(parent, textvariable=info, foreground="#ff6b6b", wraplength=900, justify="left").pack(anchor="w", pady=(6, 0))

    def show_status():
        info.set(ov.status)
        parent.after(700, show_status)
    show_status()
    return ov
