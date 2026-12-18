"""The hover card of a shell on the Customization > Ammo page (11 Dec 2026, Dani): its numbers from Ask3lad's
database (weapon_stats.json) and the game's own penetration clip.

The clips are the game's video\\shells_animations\\*.ivf (AV1, 800x200) turned into GIFs, 320 px wide, 12 pictures a
second, in data\\shell_anims\\ (dev\\generators\\make_shell_anims.py - needs ffmpeg, so they ship with the tool).
A shell names its clip in the database ("video"). No folder / no clip: the card shows the numbers only.
Use: card = Card(parent); card.watch(tree, find) with find(row id) -> (name, type, stats[, role()]) or None."""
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


# 17 Dec (Dani: the game's own shell card says what a shell is for - show the same). The words are the game's
# (lang\\menu.csv, weaponry/ammoRole/...), the rule is its gui\\scripts\\weaponry\\ammoRoleTooltip.nut, the ranks are
# data\\ammo_role.json (dev\\generators\\make_ammo_role.py). One difference: the game only counts shells you have
# researched for "Recommended" / "inferior to" - here every shell of the gun counts.
BADGE = {"antiTank": "Anti-tank", "recommended": "Recommended", "special": "Special", "guided": "Guided",
         "antiInfantry": "Anti-infantry", "antiAir": "Anti-air", "practice": "Practice"}
DETAIL = {"best": "most effective anti-tank shell available",
          "specialPen": "higher penetration, weaker post-penetration effect",
          "specialHeat": "penetration does not drop with range, weaker post-penetration effect",
          "specialSap": "stronger post-penetration effect, lower penetration",
          "specialHesh": "against solid armor and lightly armored targets",
          "guided": "for long-range targets, including hovering helicopters",
          "unguidedRocket": "against lightly armored targets and infantry",
          "antiInfantry": "against infantry, unarmored and open-top vehicles",
          "antiAirFuse": "against air targets and infantry in trenches", "antiAirMissile": "against air targets",
          "smoke": "for laying smoke screens", "multipurposeVt": "against helicopters and lightly armored targets",
          "obstacle": "against lightly armored vehicles and fortifications",
          "practice": "for gunnery training, not for combat"}
BADGE_COLORS = {"recommended": ("#C89441", "#1B2126"), "special": ("#3D5567", "#DCEAF5"), "plain": ("#424C56", "#E6EBF0")}
_roles = None


def roles():
    global _roles
    if _roles is None:
        try:
            with open(os.path.join(HERE, "ammo_role.json"), encoding="utf-8") as f:
                _roles = json.load(f)
        except Exception:
            _roles = {"roles": {}, "types": {}}
    return _roles


def type_name(bt):
    """("AP", "Armor-piercing shell") for a bullet type, or None."""
    return roles()["types"].get(bt)


def role(vehicle, gun, name, bt, shown):
    """What the game's card says about one of a gun's own shells on this vehicle: {"badge", "detail", "kind"
    (recommended / special / plain)} or None. name: the shell's block in the gun file, "" = the stock shell;
    bt: its bullet type; shown: {block name ("" = stock): display name} of the gun's shells."""
    g = roles()["roles"].get(vehicle, {}).get((gun or "").lower())
    bt = bt or ""
    if g is None or not bt:
        return None
    low = {k.lower(): v for k, v in shown.items()}

    def value(n):
        if n:
            return g.get(n.lower())
        v = next((x for k, x in g.items() if k.endswith("_default")), None)
        # no stock entry: the stock shell is one of the listed ones too (same name) - its rank
        return v or next((g[k] for k in g if low.get(k) == shown.get("")), None)
    mine = value(name)
    if mine is None:  # the game's getOtherRoleView
        st = bt.startswith
        fuse = st("he_frag") and any(t in bt for t in ("dist_fuse", "radio_fuse", "_vt"))
        r = ("smoke" if st("smoke") else "multipurposeVt" if st("heat_mp_vt") else "obstacle" if st("he_or") else
             "practice" if st(("practice", "tp_", "tphv")) else "antiAirMissile" if st(("aam", "sam")) else
             "antiAirFuse" if fuse or st(("ahead", "atgm_vt", "he_tf")) else
             "antiInfantry" if st(("he_", "rocket", "shrapnel")) else None)
        if r is None:
            return None
        special = r in ("smoke", "multipurposeVt", "obstacle")
        badge = "antiAir" if r in ("antiAirMissile", "antiAirFuse") else "special" if special else r
        return {"badge": BADGE[badge], "detail": DETAIL[r], "kind": "special" if special else "plain"}
    ranked = [(value(n)[0], n) for n in shown if value(n) is not None]
    best_rank, best = min(ranked)
    rec = mine[0] == best_rank
    special, guided = not rec and bool(mine[1] & 1), bt.startswith("atgm")
    detail = (DETAIL["best"] if rec else DETAIL["guided"] if guided else DETAIL["unguidedRocket"] if bt.startswith("rocket")
              else DETAIL["specialHeat" if bt.startswith("heat") else "specialHesh" if bt.startswith("hesh") else
                          "specialSap" if bt.startswith(("sap", "ac_shell", "common", "special_common")) else "specialPen"]
              if special else "inferior to %s" % shown[best] if mine[0] > best_rank else "")
    return {"badge": BADGE["recommended" if rec else "special" if special else "guided" if guided else "antiTank"],
            "detail": detail, "kind": "recommended" if rec else "special" if special else "plain"}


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
        name, kind, s = info[:3]
        what = info[3] if len(info) > 3 else None  # the game's role line (role()), for a gun's own shells
        w = self.win = tk.Toplevel(self.parent)
        w.overrideredirect(True)
        try:
            w.attributes("-topmost", True)
        except tk.TclError:
            pass
        lab = lambda m, **k: tk.Label(m, **dict(dict(bg=BG, fg=FG, font=("Segoe UI", 9)), **k))
        f = tk.Frame(w, bg=BG, highlightthickness=1, highlightbackground=LINE); f.pack()
        lab(f, text=name, font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=10, pady=(8, 0))
        tn = type_name(s.get("type", ""))
        lab(f, text="%s - %s" % tuple(tn) if tn else kind.upper(), fg=DIM, font=("Segoe UI", 9 if tn else 8)).grid(
            row=1, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 2 if what else 6))
        r = 2
        if what:
            line = tk.Frame(f, bg=BG); line.grid(row=r, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 6))
            bg_, fg_ = BADGE_COLORS[what["kind"]]
            if what["kind"] == "recommended":
                lab(line, text="\u2605", fg=bg_, font=("Segoe UI", 10)).pack(side="left", padx=(0, 3))
            lab(line, text=" %s " % what["badge"], bg=bg_, fg=fg_, font=("Segoe UI", 9, "bold")).pack(side="left")
            lab(line, text=what["detail"], fg=DIM, wraplength=260, justify="left").pack(side="left", padx=(6, 0))
            r += 1
        clip = os.path.join(ANIMS, os.path.splitext(str(s.get("video", "")))[0] + ".gif")
        if s.get("video") and os.path.isfile(clip):
            screen = tk.Label(f, bg="black", bd=0); screen.grid(row=r, column=0, columnspan=3, padx=6, pady=(0, 4))
            r += 1
            try:
                self.play(screen, clip)
            except Exception:  # no Pillow / a broken file: the numbers alone
                screen.destroy()
        # 17 Dec (Dani: "more official"): laid out as the game's own card - the big numbers, the plain lines, the
        # ricochet strip, the penetration table (0 degrees only: that is what Ask3lad's database has)
        mass = lambda kg: "%g kg" % kg if kg >= 1 else "%g g" % round(kg * 1000)
        ex, pen, ric = s.get("explosive") or {}, s.get("kinetic") or [], s.get("ricochet") or []
        at100 = next((p for d, p in pen if d == 100), None)
        # 18 Dec (Dani's 3OF26): an explosive shell's penetration is its blast - the same at every range. The game
        # shows it as one "High-explosive" figure, not as a table by distance.
        flat = len(pen) > 1 and len({p for _, p in pen}) == 1
        big = [("%g m/s" % s["speed"], "Muzzle Velocity") if s.get("speed") else None,
               ("%g mm" % s["jet"], "Penetration") if s.get("jet") else
               ("%g mm" % at100, "Penetration") if at100 and flat else
               ("%g mm" % at100, "Penetration | 100 m" + (" (est.)" if s.get("kineticEst") else "")) if at100 else None,
               (mass(ex["tnt"]), "TNT equivalent") if ex.get("tnt") else (mass(ex["kg"]), "Explosive mass") if ex.get("kg") else None]
        big = [x for x in big if x]
        if big:
            row = tk.Frame(f, bg=BG); row.grid(row=r, column=0, columnspan=3, sticky="ew", padx=6, pady=(0, 4))
            for i, (v, k) in enumerate(big):
                c = tk.Frame(row, bg=CARD, highlightthickness=1, highlightbackground=LINE)
                c.grid(row=0, column=i, sticky="nsew", padx=1)
                row.columnconfigure(i, weight=1, uniform="big")
                lab(c, text=v, bg=CARD, font=("Segoe UI", 11)).pack(padx=8, pady=(5, 0))
                lab(c, text=k, bg=CARD, fg=DIM, font=("Segoe UI", 8)).pack(padx=8, pady=(0, 5))
            r += 1
        lines = [("%g mm" % s["caliber"], "Caliber") if s.get("caliber") else None,
                 (mass(s["mass"]), "Projectile Mass") if s.get("mass") else None,
                 (str(ex.get("type", "")).upper().replace("_", "-"), "Explosive type") if ex.get("type") else None,
                 (mass(ex["kg"]), "Explosive mass") if ex.get("kg") and ex.get("tnt") else None,
                 ("%g m" % s["fuzeDelay"], "Fuze Delay") if s.get("fuzeDelay") else None,
                 ("%g mm" % s["fuzeSens"], "Fuze Sensitivity") if s.get("fuzeSens") else None,
                 (str(s["guidance"]).upper(), "Guidance") if s.get("guidance") else None,
                 ("%g km" % round(s["range"] / 1000.0, 1), "Launch range") if s.get("range") else None,
                 ("%g s" % s["time"], "Guidance time") if s.get("time") else None,
                 ("%g G" % s["maxG"], "Max G") if s.get("maxG") else None,
                 ("%g m" % s["proximity"], "Proximity fuse") if s.get("proximity") else None,
                 ("%d kinds of round" % len(s["rounds"]), "Belt") if s.get("rounds") else None]
        for v, k in [x for x in lines if x]:
            row = tk.Frame(f, bg=BG); row.grid(row=r, column=0, columnspan=3, sticky="w", padx=10)
            lab(row, text=v, font=("Segoe UI", 9, "bold")).pack(side="left")
            lab(row, text=" - " + k, fg=DIM).pack(side="left")
            r += 1

        def band(title, cells):  # a titled strip of equal cells
            nonlocal r
            lab(f, text=title, bg=CARD, fg=DIM, anchor="w").grid(row=r, column=0, columnspan=3, sticky="ew", padx=6, pady=(6, 0), ipadx=4, ipady=1)
            row = tk.Frame(f, bg=BG); row.grid(row=r + 1, column=0, columnspan=3, sticky="ew", padx=6)
            for i, (top, bottom) in enumerate(cells):
                row.columnconfigure(i, weight=1, uniform="cell")
                if top:
                    lab(row, text=top, fg=DIM, font=("Segoe UI", 8)).grid(row=0, column=i, pady=(2, 0))
                lab(row, text=bottom, font=("Segoe UI", 9, "bold")).grid(row=1, column=i, pady=(0, 2))
            r += 2
        if len(ric) > 1:
            band("Angle of attack with a chance of ricochet", [("", "%g\u00b0 - %g%%" % (a_, p_)) for a_, p_ in ric[:3]])
        if flat:
            band("Armor penetration", [("", "%g mm - High-explosive" % pen[0][1])])
        elif pen:
            band("Armor penetration at 0\u00b0" + (" (estimated)" if s.get("kineticEst") else ""),
                 [("%g m" % d, "%g mm" % p) for d, p in pen[:6]])
        if not (big or pen or [x for x in lines if x]):
            lab(f, text="No details in Ask3lad's database.", fg=DIM).grid(row=r, column=0, columnspan=3, padx=10, pady=(0, 8))
            r += 1
        tk.Frame(f, bg=BG, height=6).grid(row=r, column=0)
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
