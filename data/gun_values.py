"""Gun values on the Customization > Weapons page (19 Dec 2026, Dani: "edit a weapon's attributes - reload speed,
fire rate, whatever - for main guns, coax guns").

A gun file starts with the gun's own numbers (shotFreq, reloadTime ...). The stock ones come from data/shell_edit.pack
("_guns", dev/generators/make_shell_edit.py); yours are kept per vehicle in the settings, "tank_guns":
{vehicle: {gun file: {field id: value}}}, and written by the Ammo step (ammo_swap.patch_tank) as "@override:" lines in
our copy of that gun - the way Ask3lad's own Quick Reload does it. Ours come after his, so ours count.
A cannon that loads one shell at a time has no magazine: its "shots per minute" IS its reload."""
import tkinter as tk
from tkinter import ttk

# id, label, the gun file's keys (the 2nd follows the 1st), shown x, whole number?, lowest, highest
FIELDS = [("rate", "Shots per minute", ("shotFreq",), 60, False, 0.1, 12000),
          ("reload", "Magazine reload time (s)", ("reloadTime",), 1, False, 0.05, 600),
          ("mag", "Rounds per magazine", ("bulletsCartridge",), 1, True, 1, 100000),
          ("spread", "Spread (degrees)", ("maxDeltaAngle", "maxDeltaAngleVertical"), 1, False, 0, 10),
          ("trace", "Tracer every (shots)", ("traceFreq",), 1, True, 1, 100),
          # not in the gun file: the weapon's "bullets" line in the tank file (the tank's own other weapons only -
          # the main gun's is on the Ammo page, an added weapon's is the Ammo box above)
          ("rounds", "Total rounds", (), 1, True, 1, 100000)]
KEYS = {k for f in FIELDS for k in f[2]}
ORANGE, DIM = "#ffa94d", "#8a8f98"


def table():
    import shell_edit
    return shell_edit.pack().get("_guns", {})


def stock(stem):
    """{field id: the stock value as shown} of a gun file (no .blk, lower case) - only what the gun has."""
    g, out = table().get(stem or "", {}), {}
    for fid, _, keys, scale, whole, _, _ in FIELDS:
        if not keys:
            continue
        try:
            v = float(g[keys[0]][1]) * scale
        except (KeyError, ValueError):
            continue
        if v > 0 or fid == "spread":
            out[fid] = int(round(v)) if whole else round(v, 4)
    return out


def fmt(x):
    return ("%.6f" % x).rstrip("0").rstrip(".")


def lines(stem, edits):
    """Your values for a gun as lines for our copy of its file."""
    g, st, out = table().get(stem or "", {}), stock(stem), []
    for fid, _, keys, scale, whole, lo, hi in FIELDS:
        new = (edits or {}).get(fid)
        if new is None or fid not in st or new == st[fid] or not lo <= new <= hi:
            continue
        for k in keys:
            if k not in g:
                continue
            typ, old = g[k][0], float(g[k][1])
            # the 2nd key (vertical spread) keeps its share of the 1st
            val = new / scale if k == keys[0] else old * new / st[fid] if st[fid] else new / scale
            out.append('"@override:%s":%s=%s' % (k, typ, "%d" % round(val) if typ == "i" else fmt(val)))
    return out


def box(parent, wrap=440):
    """The Gun values box. Returns (frame, load(stem, name, values, why, rounds, side), flush): values is the dict
    your changes of that gun go into (emptied keys are dropped); why: the note when this weapon has none; rounds: the
    weapon's stock total rounds (None = not ours to set here); side: not the main gun (the magazine note below);
    flush() takes in what is still being typed."""
    fr = ttk.LabelFrame(parent, text="Gun values (select a weapon above)", padding=6)
    grid = ttk.Frame(fr); grid.pack(anchor="w", fill="x")
    note = tk.StringVar()
    ttk.Label(fr, textvariable=note, foreground=DIM, wraplength=wrap, justify="left").pack(anchor="w", pady=(3, 0))
    cur = dict(stem=None, values=None, go=[])

    def load(stem, name="", values=None, why="", rounds=None, side=False):
        for w in grid.winfo_children():
            w.destroy()
        st = stock(stem) if values is not None else {}
        if stem and values is not None and rounds:
            st["rounds"] = rounds
        cur.update(stem=stem, values=values, go=[])
        fr.configure(text="Gun values - %s" % name if st else "Gun values (select a weapon above)")
        if not st:
            note.set(why or "Select one of your tank's weapons above.")
            return
        mine = values.setdefault(stem, {})

        def commit(fid, var, w, whole, lo, hi):
            try:
                val = float(var.get().strip().replace(",", "."))
                val = int(round(val)) if whole else round(val, 4)
            except ValueError:
                val = None
            if val is None or not lo <= val <= hi:  # not usable: back to what the box held
                val = mine.get(fid, st[fid])
            if val == st[fid]:
                mine.pop(fid, None)
            else:
                mine[fid] = val
            var.set("%g" % val)
            try:
                w.configure(foreground=ORANGE if fid in mine else "")
            except tk.TclError:
                pass  # the box is already gone

        k = 0
        for fid, label, _, _, whole, lo, hi in FIELDS:
            if fid not in st:
                continue
            r, c = divmod(k, 3)
            k += 1
            ttk.Label(grid, text=label).grid(row=r, column=c * 2, sticky="w", padx=(0 if c == 0 else 14, 4), pady=1)
            var = tk.StringVar(value="%g" % mine.get(fid, st[fid]))
            w = ttk.Entry(grid, textvariable=var, width=7)
            w.grid(row=r, column=c * 2 + 1, sticky="w", pady=1)
            w.configure(foreground=ORANGE if fid in mine else "")
            go = lambda e=None, a=(fid, var, w, whole, lo, hi): commit(*a)
            w.bind("<Return>", go); w.bind("<FocusOut>", go)
            cur["go"].append(go)

        def reset():
            mine.clear()
            load(stem, name, values, why, rounds, side)
        ttk.Button(grid, text="Stock values", command=reset).grid(row=(k + 2) // 3, column=0, columnspan=2, sticky="w",
                                                                  pady=(4, 0))
        note.set("Orange = changed. Every gun of this kind on your tank gets them. A fire rate set here wins over "
                 "Ask3lad's Quick Reload." + ("" if "reload" in st else
                                              " One shell at a time: shots per minute is the reload (12 = 5 s).")
                 # 20 Dec, seen in game (Dani): 16 missiles -> 1 + 15 magazines, 10 -> 1 + 9, whatever its total says
                 + ("\nMagazines: beside the main gun, the game gives this gun as many magazines as your main gun has "
                    "rounds in its first ammo slot (Ammo page) - its total rounds only have to be enough to fill them. "
                    "A shell from another gun in the main gun can leave it without ammo."
                    if side and 1 < st.get("mag", 1) <= 50 else ""))  # belts (250+ a belt): not checked

    def flush():
        for go in list(cur["go"]):
            go()
        v = cur["values"]
        if v is not None:
            for s in [s for s, e in v.items() if not e]:
                del v[s]

    load(None)
    return fr, load, flush
