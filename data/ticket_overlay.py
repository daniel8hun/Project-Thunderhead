"""Ticket bar over the game for Map Writer capture battles - our own, as the game's meter at the top never moves
in this mission and its feed (localhost:8111) has no tickets (both tested 17 Nov). A see-through, click-through
window like the shell icons, shown while a capture battle runs; drag it where you want it.

Exact by design: with the bar on, a battle's tickets come only from held points (ground_battle.py: each held
point drains the other side 1 ticket / 4 s, lost tanks cost none - they still count through the lineups), and the
points are always on the game's map. Enemy losses can't be read (enemies show only while spotted; the kill feed
credits far more kills than there were tanks), which is why lost tanks don't cost tickets with the bar."""
import glob, json, math, os, threading, time, urllib.request
import tkinter as tk
from tkinter import ttk
from ammo_overlay import KEY, game_in_front

FEED = "http://127.0.0.1:8111/"
DEFAULT = dict(on=False, x=760, y=8, size=100, placed=False)
W, H = 440, 36  # at 100 %
BLUE, RED = (47, 107, 255), (255, 59, 47)
BLUE_D, RED_D = (20, 40, 90), (90, 24, 20)  # a used-up block
N, SW, SP, SH, SK, GAP = 10, 13, 3, 12, 4, 52  # blocks a side; block width, space, height, slant; middle gap (at 100 %)
FRAME = 40  # ms between animation frames (25 a second)
hexc = lambda c: "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in c)


def _col(o):
    return o.get("color[]") or [0, 0, 0]


def owner(zone):
    """1 = your team holds it, 2 = the enemy, 0 = nobody / changing hands. The feed's colour is the capture's
    progress (white -> pale -> full); only a full colour counts as held - replaying the 22:47 recording, that put
    the enemy's 0 about 20 s before the battle ended (hint + 10 s wait), holding a fading point until it turned
    white put it 33 s before."""
    r, g, b = _col(zone)[:3]
    return 1 if (r < 60 and b > 200) else 2 if (r > 200 and g < 40 and b < 40) else 0


def shade(zone):
    """The point's colour exactly as the game's map shows it (capture progress included)."""
    r, g, b = (max(0, min(255, int(v))) for v in _col(zone)[:3])
    return "#%02x%02x%02x" % (r, g, b)


class Tally:
    """The battle's tickets from who holds the points on the game's map. feed() once per reading of map_obj.json."""
    def __init__(self, start):
        self.start, self.t = start, None
        self.bleed = {1: 0.0, 2: 0.0}   # tickets each side lost to the other's held points
        self.held = []                  # who holds each point (owner()), in the game's order: A, B, C...
        self.snap, self.same = None, 0  # the last reading and how often it has repeated (a paused game)

    def tickets(self, army):
        return max(0, int(self.start - self.bleed[army] + 0.5))

    def feed(self, t, objs):
        zones = [o for o in objs if o.get("type") == "capture_zone"]  # listed in the game's order: A, B, C
        self.held = [owner(z) for z in zones]
        # 15 Dec (Dani: the bar ran dry early after long pauses): while the game is paused the feed keeps
        # answering, with the very same list every time (his recording: 44 s, 104 s, 43 s runs), but the mission's
        # tickets stand still. So a reading identical to the last two isn't counted; in a running battle something
        # always moves (longest identical run there: 4 s).
        snap = json.dumps(objs, sort_keys=True)
        self.same = self.same + 1 if snap == self.snap else 0
        self.snap = snap
        if self.same >= 2:
            self.t = t
            return
        if self.t is not None:
            dt = min(5.0, max(0.0, t - self.t))  # a gap in the feed (a loading screen) isn't counted
            for w in self.held:
                if w:
                    self.bleed[3 - w] += dt / 4.0
        self.t = t


def battles(wt):
    """(start tickets, capture with the ticket bar?, its points [(x, z)] in A, B, C order) of every battle the Map
    Writer has written (one a map), newest first. 30 Dec: all of them, not only the last written - Dani made Sun
    City, then Normandy, played Sun City, and the bar stayed away (it looked for Normandy's points)."""
    out = []
    files = glob.glob(os.path.join(wt, "UserMissions", "Ask3lad_MapWriter", "*.groundbattle.json"))
    for p in sorted(files, key=os.path.getmtime, reverse=True):
        try:
            with open(p, encoding="utf-8") as f:
                j = json.load(f)
            cfg = j.get("cfg", {})
            out.append((int(cfg.get("tickets", 0)), cfg.get("mode") == 1 and bool(cfg.get("ticket_bar")), j.get("pts") or []))
        except (OSError, ValueError, TypeError, AttributeError):
            pass  # a file being written or a broken one: the others still count
    return out


class TicketBar:
    def __init__(self, root, wt, mw):
        self.root, self.wt, self.mw = root, wt, mw
        self.cfg = dict(DEFAULT, **mw.load_app_settings().get("ticket_overlay", {}))
        self.win, self.placing, self.status = None, False, ""
        self.tally, self.zones, self.live, self.tried = None, [], False, 0.0
        self.shown = {1: 1.0, 2: 1.0}  # what the bar shows (0-1); eases towards the real tickets every frame
        self.showing, self.size = False, None
        threading.Thread(target=self.feed, daemon=True).start()
        root.after(500, self.tick)
        root.after(FRAME, self.frame)

    def save(self):
        self.mw.save_app_settings(ticket_overlay=self.cfg)

    def get(self, what):
        with urllib.request.urlopen(FEED + what, timeout=1.5) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def feed(self):
        """Reads the game's map twice a second while a capture battle runs; a new battle starts a new count."""
        quiet = 99
        while True:
            live = False
            if self.cfg["on"]:
                try:
                    objs = self.get("map_obj.json")
                    zones = [o for o in objs if o.get("type") == "capture_zone"]
                    if zones and any(o.get("type") == "ground_model" for o in objs):
                        if (self.tally is None and time.time() - self.tried > 5) or quiet > 20:  # 10 s+ gap: a new battle
                            self.tried = time.time()
                            mi = self.get("map_info.json")
                            mine = [b for b in battles(self.wt.get()) if self.ours(b[2], zones, mi)][:1]  # the one being played
                            self.tally = Tally(mine[0][0]) if mine and mine[0][1] and mine[0][0] > 0 else None
                        if self.tally:
                            self.tally.feed(time.time(), objs)
                            self.zones = [shade(o) for o in zones]
                            live = True
                except Exception:
                    pass
            quiet = 0 if live else quiet + 1
            self.live = live
            time.sleep(0.5)

    def ours(self, pts, zones, mi):
        """Is this that Map Writer battle (not another one, or a test drive with capture points of its own)? Its
        points sit where the battle put them (within 40 m) - the game's map (mi = map_info.json) gives them as
        fractions of the map's square."""
        if not pts or len(pts) != len(zones):
            return False
        lo, hi = mi["map_min"], mi["map_max"]
        sx, sz = hi[0] - lo[0], hi[1] - lo[1]
        return all(abs((x - lo[0]) / sx - z["x"]) * sx <= 40 and abs((hi[1] - y) / sz - z["y"]) * sz <= 40
                   for (x, y), z in zip(pts, zones))

    def make(self):
        w = self.win = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.configure(bg=KEY)
        try:
            w.attributes("-topmost", True)
            w.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        self.cv = tk.Canvas(w, bg=KEY, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", lambda e: setattr(self, "grab", (e.x, e.y)))
        self.cv.bind("<B1-Motion>", self.drag)
        self.through = None

    def drag(self, e):
        if self.placing:
            self.cfg["x"] += e.x - self.grab[0]
            self.cfg["y"] += e.y - self.grab[1]
            self.win.geometry("+%d+%d" % (self.cfg["x"], self.cfg["y"]))

    def draw(self):
        """Design A2 + A4 (18 Nov): slanted blocks from the middle out, the one being used up shrinks smoothly; a side
        that is losing tickets right now (the other holds a point) pulses its last block; the points in the middle
        as slanted tags in the game's colours and order."""
        k = self.cfg["size"] / 100.0
        w, h = round(W * k), round(H * k)
        c = self.cv
        c.delete("all")
        t = self.tally
        if self.placing:
            c.create_rectangle(1, 1, w - 1, h - 1, outline="#ffd400", width=2, fill="#3a3200")
        mid, cy = w / 2.0, h / 2.0
        sw, sp, sh, sk, gap = SW * k, SP * k, SH * k, SK * k, GAP * k
        poly = lambda a, b, y0, y1, fill, **kw: c.create_polygon(a + sk, y0, b + sk, y0, b - sk, y1, a - sk, y1,
                                                                  fill=fill, **kw)
        glow = 0.5 + 0.5 * math.sin(time.time() * 2 * math.pi / 1.2)  # one pulse every 1.2 s
        held = t.held if t else []
        for side, army, col, dim in ((-1, 1, BLUE, BLUE_D), (1, 2, RED, RED_D)):
            full = N * self.shown[army]
            draining = (3 - army) in held
            for b in range(N):
                x0 = mid + side * (gap + b * (sw + sp))
                a_, b_ = min(x0, x0 + side * sw), max(x0, x0 + side * sw)
                f = max(0.0, min(1.0, full - b))  # how much of this block is left
                if f < 1:
                    poly(a_, b_, cy - sh / 2, cy + sh / 2, hexc(dim))
                if f > 0:
                    fc = col
                    if draining and b == min(N - 1, int(full - 1e-9)):  # the block being used up
                        fc = [v + (255 - v) * 0.6 * glow for v in col]
                    xa, xb = (b_ - sw * f, b_) if side < 0 else (a_, a_ + sw * f)  # shrinks towards the middle
                    poly(xa, xb, cy - sh / 2, cy + sh / 2, hexc(fc))
        zs = self.zones or ["#3a3f47"] * 3  # the points in the game's order (A, B, C - not left to right), as on its map
        r = 11 * k
        for i, col in enumerate(zs[:5]):
            x = mid + (i - (len(zs[:5]) - 1) / 2.0) * (2 * r + 6 * k)
            light = sum(int(col[j:j + 2], 16) for j in (1, 3, 5)) > 500  # a pale point: dark letter
            poly(x - r, x + r, cy - r, cy + r, col, outline="#000000")
            c.create_text(x, cy, text="ABCDE"[i], fill="#000000" if light else "#ffffff",
                          font=("Segoe UI", max(6, round(10 * k)), "bold"))

    def frame(self):
        """Animation: ease the shown tickets towards the real ones and redraw, while the bar is on screen."""
        try:
            if self.showing and self.win:
                t = self.tally
                for army in (1, 2):
                    goal = t.tickets(army) / float(max(1, t.start)) if t else 1.0
                    self.shown[army] += (goal - self.shown[army]) * 0.15
                self.draw()
        except Exception as e:
            self.status = "Ticket bar problem: %s" % e
        self.root.after(FRAME, self.frame)

    def tick(self):
        try:
            show = self.placing or (self.cfg["on"] and self.live and game_in_front())
            if show and not self.win:
                self.make()
            if self.win:
                if show:
                    k = self.cfg["size"] / 100.0
                    size = (round(W * k), round(H * k), self.cfg["x"], self.cfg["y"])
                    if size != self.size:
                        self.size = size
                        self.win.geometry("%dx%d+%d+%d" % size)
                    self.win.deiconify()
                    self.win.lift()
                    self.win.attributes("-topmost", True)
                    if self.through != (not self.placing):
                        self.through = not self.placing
                        from ammo_overlay import Overlay
                        Overlay.click_through(self, self.through)
                else:
                    self.win.withdraw()
            self.showing = bool(show and self.win)
            if self.placing:
                self.status = "Placing: drag the bar where you want it (at %d, %d)." % (self.cfg["x"], self.cfg["y"])
        except Exception as e:
            self.status = "Ticket bar problem: %s" % e
        self.root.after(500, self.tick)

    def place(self, yes):
        self.placing = yes
        if yes and not self.cfg.get("placed"):
            self.cfg["x"] = self.root.winfo_screenwidth() // 2 - W // 2
        if not yes:
            self.status = ""
            self.cfg["placed"] = True
            self.save()


def controls(parent, wt, mw, on, note=None):
    """'Place it' and size for the bar, in a frame of the Ground Battle tab; 'on' = its checkbox (a BooleanVar,
    also the battle's points-only rule). note: a StringVar for the status line - then it's built for a settings row
    (ui.row: no checkbox text, the status is the row's help); without it the status is a grey label at the end.
    Returns (frame, bar)."""
    tb = TicketBar(parent.winfo_toplevel(), wt, mw)
    tb.cfg["on"] = on.get()
    row = note is not None
    if row:
        import ui
        sty = {k: {"style": ui.on_card(k)} for k in ("frame", "check", "label", "button")}
    else:
        sty = {"frame": {}, "check": {}, "label": {}, "button": {}}
    f = ttk.Frame(parent, **sty["frame"])
    size = tk.IntVar(value=tb.cfg["size"])

    def set_on(*_):
        tb.cfg["on"] = on.get()
        if not on.get() and tb.placing:
            toggle_place()
        tb.save()

    def toggle_place():
        tb.place(not tb.placing)
        btn.configure(text="Done" if tb.placing else "Place it")

    def set_size(*_):
        try:
            tb.cfg["size"] = max(50, min(200, int(size.get())))
        except (tk.TclError, ValueError):
            return
        if not tb.placing:
            tb.save()

    on.trace_add("write", set_on)
    ttk.Checkbutton(f, text="" if row else "Ticket bar over the game", variable=on, **sty["check"]).pack(side="left")
    btn = ttk.Button(f, text="Place it", command=toggle_place, **sty["button"]); btn.pack(side="left", padx=(8, 0))
    ttk.Label(f, text="Size %:", **sty["label"]).pack(side="left", padx=(8, 2))
    ttk.Spinbox(f, from_=50, to=200, increment=5, width=5, textvariable=size, command=set_size).pack(side="left")
    size.trace_add("write", set_size)
    if not row:
        note = tk.StringVar()
        ttk.Label(f, textvariable=note, foreground="#8d9099").pack(side="left", padx=8)

    def show_status():
        note.set(tb.status or ("With it on, only held points cost tickets (exact on the bar)" if row else
                               "with it on, only held points cost tickets (exact on the bar)"))
        f.after(700, show_status)
    show_status()
    return f, tb
