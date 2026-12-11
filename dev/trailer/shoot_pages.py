"""Screenshot every page of the tool (Xvfb): runs the real gui(), selects a map, then visits each sidebar page."""
import os, subprocess, sys
APP, OUT, WT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, APP); sys.path.insert(0, os.path.join(APP, "data"))
os.chdir(APP)
import map_writer as mw
mw.WT_GUESSES = [WT]
import tkinter as tk


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def mainloop(self, n=0):
    self.geometry("1600x900+0+0")
    ws = list(walk(self))
    nav = next((w for w in ws if hasattr(w, "pages") and hasattr(w, "select")), None)

    def pick_map():
        lbs = [w for w in walk(self) if isinstance(w, tk.Listbox)]; print("listboxes", len([w for w in walk(self) if isinstance(w, tk.Listbox)]), len(lbs))
        if lbs:
            lb = lbs[0]; items = lb.get(0, "end")
            i = next((k for k, s in enumerate(items) if "Alaska" in s or "alaska" in s), 0)
            lb.focus_set(); lb.selection_clear(0, "end"); lb.selection_set(i); lb.see(i); self.update(); lb.event_generate("<<ListboxSelect>>", when="tail"); print("picked", items[i], lb.curselection())
        self.after(9000, place)

    def place():
        cvs = [w for w in walk(self) if isinstance(w, tk.Canvas) and w.winfo_height() > 300]
        if cvs:
            cv = cvs[0]
            cv.event_generate("<Button-1>", x=cv.winfo_width() // 2 + 40, y=cv.winfo_height() // 2 + 20)
        self.after(4000, lambda: shoot(0))

    def shoot(k):
        pages = nav.pages if nav else []
        if k < len(pages):
            nav.select(pages[k]["frame"]); self.update()
            self.after(1500, lambda: (subprocess.run(["import", "-window", "root",
                                       os.path.join(OUT, "%02d_%s.png" % (k, pages[k]["name"].replace(" ", "_")))]),
                                       shoot(k + 1)))
        else:
            self.destroy()

    def show_first():
        self.deiconify(); self.lift()
        if nav:
            nav.select(nav.pages[0]["frame"])
        self.update()
        print("viewable", [w.winfo_viewable() for w in walk(self) if isinstance(w, tk.Listbox)])
        self.after(2000, pick_map)

    self.after(3000, show_first)
    orig(self)


orig = tk.Tk.mainloop
tk.Tk.mainloop = mainloop
tk.Misc.mainloop = mainloop
mw.gui()
