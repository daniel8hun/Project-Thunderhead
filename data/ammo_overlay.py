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
COUNT = (0.64, 0.74)      # the game writes the shell count right of / under this part of a box (cut(), "corner")
READ = (0.0, 0.66)        # ... and this part of a box is read off the screen for the count's own pixels
LIT = 60                  # a count's pixel is at least this bright: white 200+, GREY while reloading 75 - 128 (measured
                          # in Dani's clip, 20 Dec - at 120 the grey count stayed under the picture), the box itself 15 - 35
PLAYER = "ask3lad_ground_player"
DEFAULT = dict(on=False, x=787, y=1000, size=100, gap=100, icon=100, dx=0, dy=0, column=False, marks=True, auto=False)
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
    """Per ammo box: None = empty, else (picture files, belt?, width/height of one picture, mark files, wide count?).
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
    def box(s, name, gun):  # (picture files, belt?, a picture's width / height, mark files)
        files = [os.path.join(HERE, "shell_icons", n + ".png") for n in s[:-1]]
        ratio = d["ratio"].get(s[0], d["ratio"].get("default", 0.2)) if s[-1] else None
        num = 0 if s[-1] else (mine.get(name) or mk.get("mods", {}).get(name, 0)) if name else \
            (mine.get("@" + gun) or mk.get("stock", {}).get(gun, 0))  # belts have no marks
        if not num and not name and not s[-1]:
            # 20 Dec (Dani's IT-1: the 3M7 without its plate): the game keeps the marks with the shell's
            # modification, and Ask3lad's stock slot names none - so the marks of the gun's shell that IS the stock one
            # (the one with the stock shell's numbers first, else one with its picture)
            import shell_edit
            same = [k for k, v in d["weapons"].get(gun, {}).items() if k and v == s]
            same.sort(key=lambda k: shell_edit.own(gun, k) != shell_edit.own(gun, ""))
            for k in same:
                for m in [k] + [m for m, b in d["mods"].items() if b == k]:
                    num = num or mine.get(m) or mk.get("mods", {}).get(m, 0)
        marks = [os.path.join(HERE, "shell_icons", "mark_%s.png" % n) for n in
                 (BLAST[num // 10 - 1:num // 10][:1] + PLATE[num % 10 - 1:num % 10][:1]) if n] if num else []
        # last: a wide count ("250", "5/15") - the whole strip under the picture stays free, not just its corner
        return files, s[-1], ratio, [f for f in marks if os.path.isfile(f)], bool(s[-1])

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
        out.append(box(s, name, next((w for w in order if key in d["weapons"][w]), "")))
    # 20 Dec (Dani: his added 20 mm showed an empty box): another cannon on the tank has an ammo box of its own in
    # the game, after the main gun's loaded ones - it gets its stock ammo's picture, or the ammo picked for it on the
    # Ammo page. (Machine guns have no box; a launcher's box the game draws itself.)
    try:
        belts = (mw.load_app_settings().get("tank_ammo", {}).get(mw.player_vehicle(wt, PLAYER), {}) or {}).get("belt", {})
    except Exception:
        belts = {}
    at = max([i + 1 for i, b in enumerate(out) if b] or [0])
    for w in order[1:]:
        if w.endswith("_user_cannon") and "launcher" not in w and at:
            s = d["weapons"][w].get(belts.get(w, "")) or d["weapons"][w].get("")
            if s:
                out[at:at + 1] = [box(s, belts.get(w, "") if belts.get(w, "") in d["weapons"][w] else "", w)[:4] + (True,)]
                at += 1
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


def art(box, size, with_marks=True, fit=1.0):
    """An ammo box's picture, size x size: the game's way (gui/weaponry/bullets.tpl) - the box is one square; blast
    and plate fill it, the shell is drawn over them as big as fits, in the middle.
    20 Dec (Dani: "scales are off. It should be fully filled"): the square is no longer cut down to what is drawn
    in it and squeezed above the shell count - that made a big plate look small.
    fit under 1: the shell alone is drawn that much smaller, from the top - for a box whose count is so wide that
    it reaches under the shell (Dani: "the missile has barely any part of it nicked, but the aphe has half of it
    cut"); blast and plate stay full size."""
    from PIL import Image
    files, belt, ratio, marks = box[:4]
    im = belt_strip(files, ratio) if belt else Image.open(files[0]).convert("RGBA")
    side = 300
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    for f in (marks if with_marks else []):
        sq.alpha_composite(Image.open(f).convert("RGBA").resize((side, side), Image.LANCZOS))
    k = min(side / im.width, side / im.height)
    top = (side - round(im.height * k)) // 2  # where the full-size shell starts: the smaller one starts there too
    k *= fit
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    sq.alpha_composite(im, ((side - im.width) // 2, top if fit < 1 else (side - im.height) // 2))
    return sq.resize((size, size), Image.LANCZOS)


def cut(im, hole, wide=False):
    """The picture with the game's shell count showing through (the game writes it into the box's lower right, our
    window lies over it). hole: (mask, x, y) = the rectangle around the count as read off the screen
    (Overlay.read_counts), placed in the picture (20 Dec, Dani: "a hole around the numbers, but precise");
    "corner": the screen can't be read - the corner (a belt or another cannon's wide count: the strip) stays free;
    None: nothing to cut."""
    from PIL import Image, ImageChops
    if not hole:
        return im
    im = im.copy()
    size = im.width
    if hole == "corner":
        im.paste((0, 0, 0, 0), (0 if wide else round(size * COUNT[0]), round(size * COUNT[1]), size, size))
        return im
    mask, x, y = hole
    full = Image.new("L", im.size, 0)
    full.paste(mask, (x, y))
    im.putalpha(ImageChops.subtract(im.getchannel("A"), full))
    return im


def picture(im):
    """A picture as a Tk image for the see-through window: soft edges blended onto dark (no colour fringe)."""
    from PIL import Image
    dark = Image.new("RGBA", im.size, (22, 24, 27, 255))
    flat = Image.alpha_composite(dark, im).convert("RGB")
    key = Image.new("RGB", im.size, tuple(int(KEY[i:i + 2], 16) for i in (1, 3, 5)))
    key.paste(flat, mask=im.getchannel("A").point(lambda a: 255 if a > 60 else 0))
    buf = io.BytesIO()
    key.save(buf, "PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def is_game(exe, cls, title):
    """The active window's program file, window class and title: is it the game? 26 Dec (Dani: the icons lay over
    a chat about War Thunder): the title alone also fits a browser tab, a chat or a folder named after the game, so
    the program decides when it can be read (the game is aces.exe); the title only when nothing else is known."""
    exe = re.split(r"[\\/]", exe or "")[-1].lower()
    if exe:
        return exe.startswith("aces")
    return cls == "DagorWClass" or (not cls and (title or "").lower().startswith("war thunder"))


def game_in_front():
    """Is War Thunder the active window? (True when that can't be told.)"""
    try:
        import ctypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        u.GetForegroundWindow.restype = k.OpenProcess.restype = ctypes.c_void_p
        u.GetWindowTextW.argtypes = u.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.c_void_p]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = u.GetForegroundWindow()
        title, cls, exe = (ctypes.create_unicode_buffer(600) for _ in range(3))
        u.GetWindowTextW(h, title, 600)
        u.GetClassNameW(h, cls, 600)
        pid, n = ctypes.c_ulong(0), ctypes.c_ulong(600)
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        hp = k.OpenProcess(0x1000, False, pid.value)  # 0x1000: may only ask what program it is
        if hp:
            k.QueryFullProcessImageNameW(hp, 0, exe, ctypes.byref(n))
            k.CloseHandle(hp)
        return is_game(exe.value, cls.value, title.value)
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
        # 20 Dec: "Follow the game's ammo bar" - where the bar was found (x, y, size %), see seek()
        self.auto, self.last, self.band, self.lost, self.grab_screen = None, None, None, 0, None
        self.seek_error = ""
        # 20 Dec: the shell counts' own pixels, so only the digits are cut out of a picture - see read_counts()
        self.reading, self.geo, self.masks, self.mask_ver, self.arts = False, None, {}, 0, {}
        self.cst, self.count_key, self.draw_ver, self.draw_time = {}, None, -1, 0.0
        self.seeking, self.screen = False, (root.winfo_screenwidth(), root.winfo_screenheight())
        threading.Thread(target=self.watch, daemon=True).start()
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

    def watch(self):
        """Its own thread: reading the screen 5 times a second must not make the Map Writer's window stutter."""
        while True:
            if self.seeking:
                try:
                    self.seek()
                    self.seek_error = ""
                except Exception as e:  # shown on the page: without the screen there is nothing to follow
                    self.lost += 1
                    self.seek_error = "Can't read the screen to follow the ammo bar: %s" % e
            if self.reading:
                try:
                    self.read_counts()
                except Exception:
                    self.masks = None  # no screen: the corner stays free instead
            time.sleep(0.1)

    def read_counts(self):
        """The game writes each box's shell count into its lower right, and our pictures lie over it. draw() leaves
        a small rectangle of the picture open around the count, so the game's own digits show - and this keeps
        that rectangle exactly around them.
        A screen grab DOES contain our own window (20 Dec, Dani's clips), so only what is seen THROUGH the open
        rectangle is trusted. It never closes over the digits (a first version cut out the digits themselves and
        had to open and close on every shot: Dani, "it still seems to be flickering when I fire"):
        - first the box's whole lower right (READ) is open; the bright pixels in it are the count;
        - then the rectangle is their outline + 4 px left, 2 px elsewhere. A new count is read through it as it is;
          the rectangle only moves when the count no longer sits in it with a little room, or has 3 px too much;
        - digits touching its left edge may go on under the picture (9 -> 10): it opens 12 px further for a look.
        A read counts only once the window shows what it is compared with (draw_ver, and a moment for the screen).
        More than half of the first rectangle bright, or no count in it: the box's corner stays free (None)."""
        from PIL import Image, ImageChops
        g = self.geo
        if not g or not g["idx"]:
            return
        key = (g["box"], g["pitch"], g["column"], tuple(g["idx"]))
        if key != self.count_key:  # other boxes or another size: start again (a move alone keeps the rectangles)
            self.count_key, self.cst, self.masks = key, {}, {}
        elif self.draw_ver != self.mask_ver or time.time() - self.draw_time < 0.15:
            return
        box, rx, ry = g["box"], max(2, round(g["box"] * READ[0])), round(g["box"] * READ[1])  # (2: inside the frame line)
        size = (box - rx - 1, box - ry - 1)
        at = lambda i: (g["x"] + (0 if g["column"] else i * g["pitch"]), g["y"] + (i * g["pitch"] if g["column"] else 0))
        spots = {i: (at(i)[0] + rx, at(i)[1] + ry) for i in g["idx"]}
        x0, y0 = min(p[0] for p in spots.values()), min(p[1] for p in spots.values())
        x1, y1 = max(p[0] for p in spots.values()) + size[0], max(p[1] for p in spots.values()) + size[1]
        if self.grab_screen:
            img = self.grab_screen((x0, y0, x1, y1))
        else:
            from PIL import ImageGrab
            img = ImageGrab.grab(bbox=(x0, y0, x1, y1))
        img, new = img.convert("L"), dict(self.masks)

        def mask(rect):
            m = Image.new("L", size, 0 if rect else 255)
            if rect:
                m.paste(255, rect)
            return m
        for i, (x, y) in spots.items():
            if i not in self.cst:  # nothing known yet: open the whole lower right and look through it next time
                self.cst[i], new[i] = dict(rect=None), (mask(None).tobytes(), size, None)
                continue
            old = self.cst[i]["rect"]
            if old == "none":
                continue
            lit = img.crop((x - x0, y - y0, x - x0 + size[0], y - y0 + size[1])).point(lambda v: 255 if v >= LIT else 0)
            seen = ImageChops.darker(lit, mask(old))  # the count: bright, seen through the open part
            b = seen.getbbox()
            if old is None and (not b or seen.histogram()[255] > 0.5 * size[0] * size[1]):
                self.cst[i], new[i] = dict(rect="none"), None
                continue
            if not b:
                continue  # no count just now (the bar is hidden): the rectangle stays
            want = [b[0] - 4, b[1] - 2, b[2] + 2, b[3] + 2]
            if old and b[0] <= old[0] + 1:
                want[0] = b[0] - 12
            want = [max(0, want[0]), max(0, want[1]), min(size[0], want[2]), min(size[1], want[3])]
            if old:  # hold still while the count sits inside with a little room (digits differ by a pixel or two)
                room = [b[0] - old[0], b[1] - old[1], old[2] - b[2], old[3] - b[3]]
                want = [old[k] if (2 if k == 0 else 1) <= room[k] <= (4 if k == 0 else 2) + 3 else want[k] for k in range(4)]
            if tuple(want) != old:
                self.cst[i], new[i] = dict(rect=tuple(want)), (mask(tuple(want)).tobytes(), size, tuple(want))
        if new != self.masks:
            self.masks = new
            self.mask_ver += 1

    def seek(self):
        """Following the game's ammo bar: look at the lower middle of the screen, find the row of key tabs and put
        the boxes under it. Once found, only the lines around it are read (a full look every time is slow); a new
        place counts at once when only the row shifted sideways, else when seen twice. Lost for a while: hidden."""
        import ammo_bar
        sw, sh = self.screen
        left, top, right = int(sw * 0.2), int(sh * 0.74), int(sw * 0.8)
        y0, y1 = (max(top, self.band[0] - 10), min(sh, self.band[1] + 14)) if self.band and self.lost < 3 else (top, sh)
        if self.grab_screen:
            img = self.grab_screen((left, y0, right, y1))
        else:
            from PIL import ImageGrab
            img = ImageGrab.grab(bbox=(left, y0, right, y1))  # (our own see-through window is not in it)
        got = ammo_bar.find(img.convert("L"), sw / 2.0 - left)
        if not got:
            self.lost += 1
            return
        self.lost = 0
        self.band = (y0 + got[1], y0 + got[1] + got[5])
        new = ammo_bar.boxes(got, left, y0)
        if new == self.auto or new == self.last or (self.auto and new[1:] == self.auto[1:]):
            self.auto = new
        self.last = new

    def draw(self):
        c = self.cfg
        if c["auto"] and self.auto and not self.placing:  # the found place and size instead of yours
            c = dict(c, x=self.auto[0], y=self.auto[1], size=self.auto[2], gap=100, column=False)
        k = c["size"] / 100.0
        box, pitch = round(BOX * k), round(PITCH * k * c["gap"] / 100.0)
        # 20 Dec: the picture fills the whole box, inside its frame line (was: the part above the count)
        high = round((BOX - 4) * k * c["icon"] / 100.0)
        pad = max(abs(c["dx"]), abs(c["dy"])) + max(0, high - box) + 4  # room for a moved or bigger picture
        self.pad = pad  # the window starts this far up-left of the first box (see drag / place)
        try:
            icons = loadout(self.wt.get(), self.mw)
            self.status = "" if icons else "Can't read your tank's shells (Ask3lad's mission or your tank not found)."
        except Exception as e:
            icons, self.status = [], "Can't read your tank's shells: %s" % e
        from PIL import Image
        drawn, masks, ver = [], self.masks, self.mask_ver
        off = box // 2 - high // 2  # a picture's corner inside its box (before "Picture right / down")
        long, short = pitch * (max(4, len(icons)) - 1) + box + 2 * pad, box + 2 * pad
        self.win.geometry("%dx%d+%d+%d" % (((short, long) if c["column"] else (long, short)) + (c["x"] - pad, c["y"] - pad)))
        self.cv.delete("all")
        self.imgs = []
        for i in range(max(4, len(icons))):
            x, y = (pad, pad + i * pitch) if c["column"] else (pad + i * pitch, pad)
            if self.placing:  # filled: see-through pixels can't be grabbed with the mouse
                self.cv.create_rectangle(x + 1, y + 1, x + box - 1, y + box - 1, outline="#ffd400", width=3, fill="#6b5900")
                self.cv.create_text(x + box - 8, y + box - 9, text=str(i + 1), fill="#ffd400", font=("Segoe UI", 9, "bold"))
            if i < len(icons) and icons[i] and all(os.path.isfile(f) for f in icons[i][0]):
                try:
                    m = masks.get(i) if masks is not None else None
                    # the count's rectangle reaches under the shell (the box's middle): the shell ends above it
                    rx, ry = max(2, round(box * READ[0])), round(box * READ[1])
                    under = m and m[2] and m[2][0] + rx < box * 0.6
                    fit = max(0.5, min(1.0, (m[2][1] + ry - off - c["dy"] - 1) / float(high))) if under else 1.0
                    key = (tuple(icons[i][0]), icons[i][1], tuple(icons[i][3]), high, c["marks"], round(fit, 2))
                    if key not in self.arts:
                        if len(self.arts) > 40:
                            self.arts.clear()
                        self.arts[key] = art(icons[i], high, c["marks"], fit)
                    hole = "corner" if masks is None or (i in masks and m is None) else None if not m else (
                        Image.frombytes("L", m[1], m[0]), max(2, round(box * READ[0])) - off - c["dx"], round(box * READ[1]) - off - c["dy"])
                    img = picture(cut(self.arts[key], hole, icons[i][4]))
                except Exception:
                    continue
                self.imgs.append(img)
                drawn.append(i)
                self.cv.create_image(x + off + c["dx"], y + off + c["dy"], image=img, anchor="nw")
        self.geo = dict(x=c["x"], y=c["y"], box=box, pitch=pitch, column=c["column"], idx=drawn)
        self.draw_ver, self.draw_time = ver, time.time()  # what the window shows from now on (read_counts)

    def tick(self):
        try:
            self.n = getattr(self, "n", 0) + 1
            if self.n % 20 == 1:  # 28 Dec: with Customization > Modules on the game draws its own icons
                self.native = __import__("real_modules").active(self.wt.get())
            show = self.cfg["on"] and not self.native and (self.placing or (self.in_tank and game_in_front()))
            off = "Off: the game draws its own ammo icons while Customization > Modules is on."
            if self.cfg["on"] and self.native:
                self.status = off
            elif self.status == off:
                self.status = ""
            auto = show and self.cfg["auto"] and not self.placing
            self.seeking = bool(auto)
            if auto:
                # never found yet: your own place; found before and gone now (map, scoreboard): no icons
                show = not (self.auto and self.lost >= 6)
                self.status = self.seek_error or ("" if self.auto else "Looking for the game's ammo bar - until it is "
                                                  "found the icons sit where you placed them.")
            else:
                self.auto, self.last, self.band, self.lost = None, None, None, 0
                if self.status.startswith(("Looking for", "Can't read the screen")):
                    self.status = ""
            self.reading = bool(show and not self.placing)
            if show and not self.win:
                self.make()
            if self.win:
                import ammo_swap
                path = ammo_swap.his_mission(self.wt.get())
                now = (os.path.getmtime(path) if os.path.isfile(path) else 0, self.placing, sorted(self.cfg.items()),
                       self.auto if auto else None, self.mask_ver)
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
        self.root.after(100 if self.cfg["on"] else 400, self.tick)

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
    # 20 Dec: finds the bar on the screen and keeps the icons on it (it shifts when a box comes or goes)
    f_auto = ui.row(parent, "Follow the game's ammo bar", "Finds the boxes on the screen by itself: place, size, and "
                    "it moves along when the bar shifts (sniper view). Off: the place and size you set below")
    auto = tk.BooleanVar(value=bool(ov.cfg["auto"]))

    def set_auto():
        ov.cfg["auto"] = auto.get()
        ov.status = ""
        ov.save()
    ttk.Checkbutton(f_auto, variable=auto, command=set_auto, style=ui.on_card("check")).pack(side="left")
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
