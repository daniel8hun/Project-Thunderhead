"""The Map Writer's shared UI kit (24 Nov, phase 1 of the UI rework - see Handoff notes "UI REWORK").

Nav: the left sidebar that holds every page. It takes pages like the old tab row did (nav.add(frame, text=...)), so
tab code didn't have to change; where each page sits and what it's called in the sidebar is the PAGES list below.
New pages: add a line to PAGES (and EXTRA if the sidebar should build it) - no EXE rebuild needed.
Helpers for building pages the same way everywhere: header, card, hint, two_columns, table, scroll_page,
error_page. Colours come from theme.py."""
import tkinter as tk
from tkinter import ttk
from theme import BG, CARD, LINE, FG, DIM, BLUE, ORANGE, HOVER, SEL

SIDE = "#121316"  # the sidebar, a shade darker than the pages
# (group, title the tab code adds it with, its name in the sidebar) - in sidebar order
PAGES = [("MISSIONS", "Map Writer", "Map Writer"),
         ("MISSIONS", "Air Battle", "Air Battle"),
         ("MISSIONS", "Ground Battle", "Ground Battle"),
         ("YOUR VEHICLE", "Additional Vehicle Customization", "Customization"),
         ("YOUR VEHICLE", "Damage", "Damage"),
         ("YOUR VEHICLE", "Loadout Fixer", "Loadout Fixer"),
         ("SUPPORT PLANE", "Support Aircraft", "Loadout"),
         ("SUPPORT PLANE", "Support Tuning", "Tuning")]
# pages the sidebar builds itself: (module in data\, title) - module.build_tab(frame, wt, mw)
EXTRA = [("support_loadout", "Support Aircraft"), ("support_tuning", "Support Tuning")]


class Nav(ttk.Frame):
    """Sidebar + page area. add(frame, text) like a ttk.Notebook; frames are made with this as their master."""

    def __init__(self, master):
        super().__init__(master)
        self.side = tk.Frame(self, bg=SIDE, width=190)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        self.body = ttk.Frame(self)
        self.body.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.pages, self.current, self.mw = [], None, None
        try:  # 15 Dec: the program's log and the new-version check start with the window (no EXE rebuild needed)
            import applog, update_check
            applog.start(self.winfo_toplevel())
            update_check.start(self.winfo_toplevel())
        except Exception:
            pass

    def add(self, frame, text=""):
        title = text.strip()
        spot = next(((i, g, n) for i, (g, t, n) in enumerate(PAGES) if t == title), (len(PAGES), "OTHER", title))
        self.pages.append(dict(frame=frame, title=title, order=spot[0], group=spot[1], name=spot[2]))
        self.pages.sort(key=lambda p: p["order"])
        self._draw()
        if self.current is None:
            self.select(frame)

    def _draw(self):
        for w in self.side.winfo_children():
            w.destroy()
        tk.Label(self.side, text="NDX Map Writer", bg=SIDE, fg=FG, font=("Segoe UI", 11, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(14, 6))
        group = None
        for p in self.pages:
            if p["group"] != group:
                group = p["group"]
                tk.Label(self.side, text=group, bg=SIDE, fg=DIM, font=("Segoe UI", 8, "bold"),
                         anchor="w").pack(fill="x", padx=14, pady=(12, 2))
            row = tk.Frame(self.side, bg=SIDE, cursor="hand2")
            row.pack(fill="x")
            bar = tk.Frame(row, width=3, bg=SIDE)
            bar.pack(side="left", fill="y")
            lab = tk.Label(row, text=p["name"], bg=SIDE, fg=DIM, font=("Segoe UI", 10), anchor="w", padx=12, pady=5)
            lab.pack(side="left", fill="x", expand=True)
            p["widgets"] = (row, bar, lab)
            for w in (row, lab):
                w.bind("<Button-1>", lambda e, f=p["frame"]: self.select(f))
                w.bind("<Enter>", lambda e, p=p: self._paint(p, hover=True))
                w.bind("<Leave>", lambda e, p=p: self._paint(p))
            self._paint(p)

    def _paint(self, p, hover=False):
        if "widgets" not in p:
            return
        row, bar, lab = p["widgets"]
        on = p["frame"] is self.current
        bg = SEL if on else HOVER if hover else SIDE
        for w in (row, lab):
            w.configure(bg=bg)
        bar.configure(bg=BLUE if on else bg)
        lab.configure(fg=FG if on or hover else DIM)

    def select(self, frame):
        """Show this page (a frame or its sidebar name / title)."""
        if isinstance(frame, str):
            frame = next((p["frame"] for p in self.pages if frame in (p["name"], p["title"])), None)
            if frame is None:
                return
        if self.current is not None:
            self.current.pack_forget()
        self.current = frame
        frame.pack(in_=self.body, fill="both", expand=True)
        for p in self.pages:
            self._paint(p)
        if self.mw:
            name = next((p["title"] for p in self.pages if p["frame"] is frame), "")
            self.mw.save_app_settings(last_page=name)

    def load_extras(self, wt, mw):
        """Build the EXTRA pages, then open the page you had open last time."""
        import importlib
        for module, title in EXTRA:
            if any(p["title"] == title for p in self.pages):
                continue
            frame = ttk.Frame(self)
            self.add(frame, text=title)
            try:
                importlib.import_module(module).build_tab(frame, wt, mw)
            except Exception as e:
                error_page(frame, title, e, "Keep %s.py in the Map Writer's data folder." % module)
        last = mw.load_app_settings().get("last_page")
        if last:
            self.select(last)
        self.mw = mw


# ---------------------------------------------------------------- page building helpers (for the tab rework)
def header(parent, title, text=""):
    """A page's title and one or two lines on what it does."""
    tk.Label(parent, text=title, bg=BG, fg=FG, font=("Segoe UI", 14, "bold"), anchor="w").pack(fill="x", padx=12, pady=(10, 0))
    if text:
        hint(parent, text).pack(fill="x", padx=12, pady=(2, 6))


def hint(parent, text, wrap=1000):
    """Grey explanation text (pack / grid it yourself)."""
    return ttk.Label(parent, text=text, foreground=DIM, wraplength=wrap, justify="left")


def card(parent, title, **pack):
    """A titled box (orange title, thin border). Packed with fill x unless pack options are given."""
    box = ttk.LabelFrame(parent, text=" %s " % title, padding=8)
    box.pack(**(pack or dict(fill="x", padx=12, pady=6)))
    return box


def two_columns(parent, left=1, right=1):
    """(left, right) frames side by side that share the width (left:right)."""
    cols = ttk.Frame(parent)
    cols.pack(fill="both", expand=True, padx=12, pady=4)
    cols.columnconfigure(0, weight=left, uniform="c"); cols.columnconfigure(1, weight=right, uniform="c")
    cols.rowconfigure(0, weight=1)
    a, b = ttk.Frame(cols), ttk.Frame(cols)
    a.grid(row=0, column=0, sticky="nsew", padx=(0, 6)); b.grid(row=0, column=1, sticky="nsew")
    return a, b


def table(parent, columns, height=10):
    """A Treeview with headings: columns = [(key, heading, width, stretch)]."""
    t = ttk.Treeview(parent, columns=[c[0] for c in columns], show="headings", height=height, selectmode="browse")
    for key, head, width, stretch in columns:
        t.heading(key, text=head, anchor="w")
        t.column(key, width=width, anchor="w", stretch=stretch)
    t.tag_configure("new", foreground=ORANGE)
    return t


def scroll_page(parent):
    """A frame inside parent that scrolls when it's taller than the window (wheel works over it)."""
    cv = tk.Canvas(parent, bg=BG, highlightthickness=0)
    sb = ttk.Scrollbar(parent, orient="vertical", command=cv.yview)
    inner = ttk.Frame(cv)
    win = cv.create_window(0, 0, window=inner, anchor="nw")
    cv.configure(yscrollcommand=sb.set)
    cv.pack(side="left", fill="both", expand=True)
    inner.bind("<Configure>", lambda e: (cv.configure(scrollregion=cv.bbox("all")),
               sb.pack(side="right", fill="y", before=cv) if cv.bbox("all")[3] > cv.winfo_height() else sb.pack_forget()))
    cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))

    def wheel(ev):
        if not isinstance(ev.widget, (tk.Listbox, ttk.Treeview)) and cv.bbox("all")[3] > cv.winfo_height():
            cv.yview_scroll(-ev.delta // 120, "units")
    cv.bind("<Enter>", lambda e: cv.bind_all("<MouseWheel>", wheel))
    cv.bind("<Leave>", lambda e: cv.unbind_all("<MouseWheel>"))
    return inner


# ---------------------------------------------------------------- the page style (26 Nov, Dani's pick: "B + C")
# A page = title line, then the body: step tabs (only when it has several groups) holding settings lists - one
# option per row, its name + grey help on the left, its control on the right - with the preview / picture in a
# side panel and the main buttons in a bottom bar, both always visible.
#   title = ui.page_title(page, "Damage")            -> StringVar for the grey text after the title
#   bar = ui.bottom_bar(page); left, side = ui.body(page)
#   tabs = ui.steps(left, ["Teams", "Battle"])       -> {name: frame}   (or put sections straight in left)
#   ui.section(frame, "Who fights"); slot = ui.row(frame, "Preset", "Used when matching is off")
#   ttk.Combobox(slot, ...).pack(side="left")        - controls go in slot; ui.on_card(...) styles for labels etc.
_styled = []


def _card_styles():
    if not _styled:
        s = ttk.Style()
        s.configure("Card.TFrame", background=CARD)
        s.configure("Card.TLabel", background=CARD, foreground=FG)
        s.configure("CardDim.TLabel", background=CARD, foreground=DIM)
        s.configure("Card.TCheckbutton", background=CARD)
        s.map("Card.TCheckbutton", background=[("active", CARD)])
        s.configure("Card.TRadiobutton", background=CARD)
        s.map("Card.TRadiobutton", background=[("active", CARD)])
        s.configure("Card.TButton", background=HOVER, lightcolor=HOVER, darkcolor=HOVER, bordercolor=LINE)
        s.map("Card.TButton", background=[("pressed", SEL), ("active", "#3a3d44")],
              lightcolor=[("active", "#3a3d44")], darkcolor=[("active", "#3a3d44")])
        _styled.append(1)


def on_card(kind="label"):
    """The style for a label / dim label / checkbutton / radiobutton / button inside a row: style=ui.on_card("check")."""
    _card_styles()
    return {"label": "Card.TLabel", "dim": "CardDim.TLabel", "check": "Card.TCheckbutton",
            "radio": "Card.TRadiobutton", "frame": "Card.TFrame", "button": "Card.TButton"}[kind]


def page_title(parent, title, text="", tools=False):
    """'Title   grey text' at the top of a page. Returns the StringVar of the grey text; tools=True: (var, frame on
    the right end of the title line for a few page-wide controls)."""
    var = tk.StringVar(value=text)
    f = tk.Frame(parent, bg=BG); f.pack(fill="x", padx=12, pady=(10, 4))
    tk.Label(f, text=title, bg=BG, fg=FG, font=("Segoe UI", 14, "bold")).pack(side="left")
    tk.Label(f, textvariable=var, bg=BG, fg=DIM, font=("Segoe UI", 10)).pack(side="left", padx=(12, 0), pady=(4, 0))
    if tools:
        t = ttk.Frame(f); t.pack(side="right")
        return var, t
    return var


def bottom_bar(parent):
    """The always-visible bar at the bottom (main button first). Make it BEFORE the body so it keeps its place."""
    bar = ttk.Frame(parent); bar.pack(side="bottom", fill="x", padx=12, pady=(6, 10))
    return bar


def body(parent, side_width=0):
    """(left, side): the page's main area and a side panel on its right (side_width 0 = no side panel)."""
    f = ttk.Frame(parent); f.pack(fill="both", expand=True, padx=12)
    side = None
    if side_width:
        side = ttk.Frame(f, width=side_width); side.pack(side="right", fill="y", padx=(12, 0))
    left = ttk.Frame(f); left.pack(side="left", fill="both", expand=True)
    return left, side


def steps(parent, names, numbered=True):
    """Step tabs ('1  Teams', '2  Battle', ...; numbered=False for tabs that aren't steps). Returns {name: frame};
    frames come padded."""
    nb = ttk.Notebook(parent); nb.pack(fill="both", expand=True)
    out = {}
    for i, n in enumerate(names, 1):
        out[n] = ttk.Frame(nb, padding=(10, 8))
        nb.add(out[n], text=("  %d  %s  " % (i, n)) if numbered else "  %s  " % n)
    out[None] = nb
    return out


def section(parent, text, first=False):
    """An orange group name over a few rows."""
    tk.Label(parent, text=text.upper(), bg=BG, fg=ORANGE, font=("Segoe UI", 9, "bold"),
             anchor="w").pack(fill="x", pady=(2 if first else 10, 3))


def row(parent, title, help_="", var=None):
    """One option: name (+ grey help) left, returns the frame on the right that holds its control(s).
    var: a StringVar for the help text instead of fixed text."""
    _card_styles()
    f = tk.Frame(parent, bg=CARD); f.pack(fill="x", pady=1)
    inner = tk.Frame(f, bg=CARD); inner.pack(fill="x", padx=12, pady=6)
    slot = ttk.Frame(inner, style="Card.TFrame"); slot.pack(side="right")  # first: the control keeps its room
    txt = tk.Frame(inner, bg=CARD); txt.pack(side="left", fill="x", expand=True)
    tk.Label(txt, text=title, bg=CARD, fg=FG, font=("Segoe UI", 10), anchor="w").pack(fill="x")
    if help_ or var is not None:
        tk.Label(txt, text=help_, textvariable=var, bg=CARD, fg=DIM, font=("Segoe UI", 8), anchor="w",
                 justify="left").pack(fill="x")
    return slot


def error_page(parent, title, error, advice=""):
    """What a page shows when it couldn't start."""
    box = card(parent, "%s couldn't start" % title)
    ttk.Label(box, text=str(error), foreground="#ff6b6b", wraplength=900, justify="left").pack(anchor="w")
    if advice:
        hint(box, advice).pack(anchor="w", pady=(4, 0))


def busy_run(widget, canvases, work, text="Creating the battle..."):
    """Run work() in a background thread and return what it returns (or raise what it raised), with a turning
    circle and 'text' on the canvases meanwhile. 15 Dec (Dani): on his Windows PC the first version's circle stood
    still and the window froze until the build was done - every frame and every window event had to win Python
    back from the busy build thread. So nothing here needs Python while it waits: the circle is turned by a small
    Tcl timer of its own, and wait_variable keeps the window alive inside Tk; Python only looks every 150 ms
    whether the work is done."""
    import threading
    job = {}

    def run():
        try:
            job["res"] = work()
        except BaseException as ex:  # handed to the caller below
            job["err"] = ex
    widget.tk.eval("""proc ndx_spin {c k} {
        if {![winfo exists $c] || [llength [$c find withtag busyarc]] == 0} return
        $c itemconfigure busyarc -start [expr {-30 * $k}]
        after 80 [list ndx_spin $c [expr {($k + 1) % 12}]]
    }""")
    for c in canvases:
        try:
            c.delete("busy")
            x, y = c.winfo_width() / 2, c.winfo_height() / 2
            c.create_oval(x - 24, y - 24, x + 24, y + 24, fill="#10141a", outline="", tags="busy")
            c.create_arc(x - 16, y - 16, x + 16, y + 16, start=0, extent=270, style="arc", outline="#4da6ff", width=4,
                         tags=("busy", "busyarc"))
            c.create_text(x, y + 38, text=text, fill="#ffffff", font=("Segoe UI", 9, "bold"), tags="busy")
            c.tk.call("ndx_spin", str(c), 0)
        except tk.TclError:
            pass  # a pop-out window that was just closed
    done = tk.BooleanVar(widget, False)

    def poll():
        if job:
            done.set(True)
        else:
            widget.after(150, poll)
    threading.Thread(target=run, daemon=True).start()
    poll()
    widget.wait_variable(done)  # (ends with a TclError if the program is closed meanwhile)
    for c in canvases:
        try:
            c.delete("busy")
        except tk.TclError:
            pass
    if "err" in job:
        raise job["err"]
    return job["res"]
