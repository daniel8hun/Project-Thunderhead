"""The hover card of a shell on the Customization > Ammo page (11 Dec 2026, Dani): its numbers from Ask3lad's
database (weapon_stats.json) and the game's own penetration clip.

The clips are the game's video\\shells_animations\\*.ivf (AV1, 800x200) turned into GIFs, 320 px wide, 12 pictures a
second, in data\\shell_anims\\ (dev\\generators\\make_shell_anims.py - needs ffmpeg, so they ship with the tool).
A shell names its clip in the database ("video"). No folder / no clip: the card shows the numbers only.
Use: card = Card(parent); card.watch(tree, find) with find(row id) -> (name, type, stats) or None."""
import base64, io, json, os
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
ANIMS = os.path.join(HERE, "shell_anims")
_stats = None


def stats(mw):
    """Ask3lad's weapon_stats.json ({} if it can't be read)."""
    global _stats
    if _stats is None:
        _stats = {}
        try:
            import ammo_overlay
            with open(os.path.join(ammo_overlay.ask3lad_db(mw), "weapon_stats.json"), encoding="utf-8") as f:
                _stats = json.load(f).get("weapons", {})
        except Exception:
            pass
    return _stats


def shell(mw, gun_file, name):
    """One shell's numbers. gun_file: "groundmodels_weapons/<gun>.blk"; name: its block in that file, "" = the stock shell."""
    g = stats(mw).get("gamedata/weapons/" + gun_file.replace("\\", "/").lower(), {})
    return (g.get("sets", {}).get(name) if name else g.get("stock")) or {}


def facts(s):
    """The card's rows: [(label, value)], only what the shell has."""
    ex = s.get("explosive") or {}
    pen = s.get("kinetic") or []
    ric = s.get("ricochet") or []
    at = lambda m: next(("%g mm" % p for d, p in pen if d == m), "")
    rows = [("Penetration at 10 m" + (" (est.)" if s.get("kineticEst") else ""), at(10)), ("at 500 m", at(500)),
            ("at 1000 m", at(1000)), ("at 2000 m", at(2000)),
            ("Penetration (HEAT / HESH)", "%g mm" % s["jet"] if s.get("jet") else ""),
            ("Muzzle velocity", "%g m/s" % s["speed"] if s.get("speed") else ""),
            ("Shell mass", ("%g kg" % s["mass"] if s["mass"] >= 1 else "%g g" % round(s["mass"] * 1000)) if s.get("mass") else ""),
            ("Caliber", "%g mm" % s["caliber"] if s.get("caliber") else ""),
            ("Explosive", str(ex.get("type", "")).upper().replace("_", "-")),
            ("Explosive mass", ("%g kg" % ex["kg"] if ex["kg"] >= 1 else "%g g" % round(ex["kg"] * 1000)) if ex.get("kg") else ""),
            ("TNT equivalent", ("%g kg" % ex["tnt"] if ex["tnt"] >= 1 else "%g g" % round(ex["tnt"] * 1000)) if ex.get("tnt") else ""),
            ("Fuze delay", "%g m" % s["fuzeDelay"] if s.get("fuzeDelay") else ""),
            ("Fuze sensitivity", "%g mm" % s["fuzeSens"] if s.get("fuzeSens") else ""),
            ("Ricochet starts / certain", "%g° / %g°" % (ric[0][0], ric[-1][0]) if len(ric) > 1 else ""),
            ("Guidance", str(s.get("guidance", "")).upper()),
            ("Launch range", "%g km" % round(s["range"] / 1000.0, 1) if s.get("range") else ""),
            ("Guidance time", "%g s" % s["time"] if s.get("time") else ""),
            ("Max G", "%g G" % s["maxG"] if s.get("maxG") else ""),
            ("Proximity fuse", "%g m" % s["proximity"] if s.get("proximity") else ""),
            ("Belt", "%d kinds of round" % len(s["rounds"]) if s.get("rounds") else "")]
    return [(k, v) for k, v in rows if v]


class Card:
    def __init__(self, parent, wait=350):
        self.parent, self.wait = parent, wait
        self.win = self.key = self.job = self.film = None

    def watch(self, tree, find):
        tree.bind("<Motion>", lambda e: self.over(tree, find, e), add="+")
        for ev in ("<Leave>", "<ButtonPress>", "<MouseWheel>"):
            tree.bind(ev, self.hide, add="+")

    def over(self, tree, find, e):
        row = tree.identify_row(e.y)
        if (str(tree), row) == self.key:
            return
        self.hide()
        if row:
            self.key = (str(tree), row)
            self.job = self.parent.after(self.wait, lambda: self.show(find(row), e.x_root, e.y_root))

    def hide(self, *_):
        for job in (self.job, self.film):
            if job:
                self.parent.after_cancel(job)
        if self.win:
            self.win.destroy()
        self.win = self.key = self.job = self.film = None

    def show(self, info, x, y):
        self.job = None
        if not info:
            return
        from theme import CARD, LINE, FG, DIM, BG
        name, kind, s = info
        w = self.win = tk.Toplevel(self.parent)
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
        except tk.TclError:
            pass
        lab = lambda m, **k: tk.Label(m, **dict(dict(bg=BG, fg=FG, font=("Segoe UI", 9)), **k))
        f = tk.Frame(w, bg=BG, highlightthickness=1, highlightbackground=LINE); f.pack()
        lab(f, text=name, font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=10, pady=(8, 0))
        lab(f, text=kind.upper(), fg=DIM, font=("Segoe UI", 8)).grid(row=1, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 6))
        r = 2
        clip = os.path.join(ANIMS, os.path.splitext(str(s.get("video", "")))[0] + ".gif")
        if s.get("video") and os.path.isfile(clip):
            screen = tk.Label(f, bg="black", bd=0); screen.grid(row=r, column=0, columnspan=3, padx=6, pady=(0, 4))
            r += 1
            try:
                self.play(screen, clip)
            except Exception:  # no Pillow / a broken file: the numbers alone
                screen.destroy()
        rows = facts(s)
        for i, (k, v) in enumerate(rows):
            c = tk.Frame(f, bg=CARD, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=r + i // 3, column=i % 3, sticky="nsew", padx=3, pady=3)
            lab(c, text=v, bg=CARD, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=8, pady=(4, 0))
            lab(c, text=k, bg=CARD, fg=DIM, font=("Segoe UI", 8)).pack(anchor="w", padx=8, pady=(0, 4))
        if not rows:
            lab(f, text="No details in Ask3lad's database.", fg=DIM).grid(row=r, column=0, columnspan=3, padx=10, pady=(0, 8))
        tk.Frame(f, bg=BG, height=4).grid(row=r + 1 + len(rows) // 3, column=0)
        w.update_idletasks()
        w.geometry("+%d+%d" % (max(0, min(x + 18, w.winfo_screenwidth() - w.winfo_reqwidth() - 8)),
                               max(0, min(y + 18, w.winfo_screenheight() - w.winfo_reqheight() - 8))))

    def play(self, screen, path):
        """Loops the GIF on the label; pictures are decoded as they are first shown, then kept."""
        from PIL import Image
        im = Image.open(path)
        count, seen = getattr(im, "n_frames", 1), {}

        def step(i=0):
            if not screen.winfo_exists():
                return
            if i not in seen:
                im.seek(i)
                buf = io.BytesIO()
                im.convert("RGB").save(buf, "PNG", compress_level=1)
                seen[i] = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
            screen.configure(image=seen[i])
            self.film = self.parent.after(83, step, (i + 1) % count)
        step()
