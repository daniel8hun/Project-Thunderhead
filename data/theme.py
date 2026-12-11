"""The Map Writer's dark look (the Support Aircraft tab's colours) for every tab. apply(root) once, right after the
main window is made: ttk widgets get it through their styles, plain tk widgets through the option database."""
import tkinter as tk
from tkinter import ttk

BG, CARD, LINE, FG, DIM, BLUE, ORANGE = "#17181b", "#232428", "#34363c", "#e8e8ea", "#8d9099", "#2f8cff", "#f59e0b"
HOVER, SEL = "#2c2e33", "#2a3b55"
# main action buttons get the blue accent (by their text)
ACCENT = {"Create mission", "Create ground battle", "Create air battle", "Apply", "Apply now",
          "Save and update my missions"}


def _taskbar_icon(root):
    """2 Dec (beta): our icon on the taskbar too, not Tk's feather - own taskbar identity + every icon size,
    set after map_writer's iconbitmap so nothing overrides it."""
    import os, sys
    ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ProjectThunderhead.Beta")
        except Exception:
            pass
    if not os.path.isfile(ico):
        return

    def put():
        try:
            from PIL import Image, ImageTk
            src = Image.open(ico).convert("RGBA")
            root._th_icons = [ImageTk.PhotoImage(src.resize((n, n), Image.LANCZOS), master=root) for n in (256, 48, 32, 16)]
            root.iconphoto(True, *root._th_icons)
        except Exception:
            pass
    root.after_idle(put)


def apply(root):
    if isinstance(root, tk.Tk):
        _taskbar_icon(root)
    s = ttk.Style(root)
    try:
        s.theme_use("clam")  # the one built-in theme whose colours can all be changed
    except tk.TclError:
        pass
    s.configure(".", background=BG, foreground=FG, fieldbackground=CARD, bordercolor=LINE, lightcolor=CARD,
                darkcolor=CARD, troughcolor=BG, selectbackground=SEL, selectforeground=FG, insertcolor=FG,
                arrowcolor=FG, focuscolor=BLUE)
    s.map(".", background=[("disabled", BG)], foreground=[("disabled", "#5c5f66")])
    s.configure("TButton", background=CARD, padding=(12, 5), relief="flat", focusthickness=0, focuscolor=CARD,
                lightcolor=CARD, darkcolor=CARD)
    s.map("TButton", background=[("pressed", SEL), ("active", HOVER)], lightcolor=[("active", HOVER)],
          darkcolor=[("active", HOVER)])
    s.configure("Accent.TButton", background=BLUE, foreground="white", bordercolor=BLUE, lightcolor=BLUE,
                darkcolor=BLUE, font=("Segoe UI", 9, "bold"))
    s.map("Accent.TButton", background=[("pressed", "#2563c9"), ("active", "#4a9cff")],
          bordercolor=[("active", "#4a9cff")], lightcolor=[("active", "#4a9cff")], darkcolor=[("active", "#4a9cff")])
    for w in ("TCheckbutton", "TRadiobutton"):
        s.configure(w, background=BG, indicatorbackground=CARD, indicatorforeground=FG, upperbordercolor=LINE,
                    lowerbordercolor=LINE, focusthickness=0, focuscolor=BG, indicatormargin=(0, 0, 6, 0))
        s.map(w, background=[("active", BG)], indicatorbackground=[("selected", BLUE), ("pressed", SEL)])
    for w in ("TEntry", "TCombobox", "TSpinbox"):
        s.configure(w, fieldbackground=CARD, foreground=FG, background=CARD, arrowcolor=DIM, padding=(6, 4),
                    bordercolor=LINE, lightcolor=CARD, darkcolor=CARD)
        s.map(w, fieldbackground=[("readonly", CARD), ("disabled", BG)], foreground=[("disabled", "#5c5f66")],
              selectbackground=[("readonly", CARD)], selectforeground=[("readonly", FG)],
              bordercolor=[("focus", BLUE), ("active", "#4a4d55")], lightcolor=[("focus", CARD)],
              background=[("active", HOVER)], arrowcolor=[("active", FG)])
    s.configure("TNotebook", background=BG, bordercolor=LINE, lightcolor=BG, darkcolor=BG, tabmargins=(6, 6, 6, 0))
    # tabs: flat; the open one has a blue line on top
    s.configure("TNotebook.Tab", background=CARD, foreground=DIM, padding=(14, 6), bordercolor=LINE, lightcolor=CARD,
                focuscolor=CARD)
    s.map("TNotebook.Tab", background=[("selected", BG), ("active", HOVER)], foreground=[("selected", FG), ("active", FG)],
          lightcolor=[("selected", BLUE), ("active", HOVER)], expand=[("selected", (1, 1, 1, 0))])
    s.configure("TLabelframe", background=BG, bordercolor=LINE, lightcolor=BG, darkcolor=BG, padding=(8, 4))
    s.configure("TLabelframe.Label", background=BG, foreground=ORANGE, font=("Segoe UI", 9, "bold"))
    s.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, bordercolor=LINE, rowheight=24)
    s.configure("Treeview.Heading", background=CARD, foreground=DIM, relief="flat", padding=(6, 5),
                font=("Segoe UI", 8, "bold"))
    s.map("Treeview.Heading", background=[("active", CARD)], foreground=[("active", FG)])
    s.map("Treeview", background=[("selected", SEL)], foreground=[("selected", "#6db3ff")])
    # slim scrollbars: just a thumb, no arrows
    for o in ("Vertical", "Horizontal"):
        s.layout("%s.TScrollbar" % o, [("%s.Scrollbar.trough" % o, {"sticky": "ns" if o == "Vertical" else "ew", "children": [
            ("%s.Scrollbar.thumb" % o, {"expand": "1", "sticky": "nswe"})]})])
        s.configure("%s.TScrollbar" % o, background=LINE, troughcolor=BG, bordercolor=BG, lightcolor=LINE,
                    darkcolor=LINE, arrowsize=10, gripcount=0)
        s.map("%s.TScrollbar" % o, background=[("active", "#4a4d55")])
    s.configure("TProgressbar", background=BLUE, troughcolor=CARD)
    s.configure("TSeparator", background=LINE)
    # plain tk widgets (Listbox, Text, tk.Spinbox, a Combobox's drop-down list...)
    for k, v in (("*Background", BG), ("*Foreground", FG), ("*selectBackground", SEL), ("*selectForeground", FG),
                 ("*insertBackground", FG), ("*highlightBackground", BG), ("*highlightColor", LINE),
                 ("*activeBackground", HOVER), ("*activeForeground", FG), ("*troughColor", BG),
                 ("*Listbox.background", CARD), ("*Text.background", CARD), ("*Entry.background", CARD),
                 ("*Spinbox.background", CARD), ("*Spinbox.buttonBackground", CARD), ("*Button.background", CARD),
                 ("*Checkbutton.selectColor", CARD), ("*Radiobutton.selectColor", CARD),
                 ("*TCombobox*Listbox.background", CARD), ("*TCombobox*Listbox.foreground", FG),
                 ("*TCombobox*Listbox.selectBackground", SEL),
                 # flat lists and text boxes with a thin border
                 ("*Listbox.relief", "flat"), ("*Listbox.borderWidth", 0), ("*Listbox.highlightThickness", 1),
                 ("*Listbox.highlightBackground", LINE), ("*Listbox.activeStyle", "none"),
                 ("*Text.relief", "flat"), ("*Text.borderWidth", 0), ("*Text.highlightThickness", 1),
                 ("*Text.highlightBackground", LINE), ("*Text.padX", 6), ("*Text.padY", 4),
                 ("*TCombobox*Listbox.highlightThickness", 0)):
        root.option_add(k, v)
    _big_checks(root, s)
    ttk.Button.__init__ = _accent_button
    root.configure(bg=BG)
    try:  # dark Windows title bar (Windows 10 2004+ / 11)
        import ctypes
        root.update_idletasks()
        h = ctypes.windll.user32.GetParent(root.winfo_id())
        v = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(h, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0:
                break
    except Exception:
        pass



CHECK = {}  # 5 Dec (Dani): bigger, clearer tick boxes - the images, also for the plain tk ones (support_loadout)


def _box(root, on, border, fill):
    """An 18 px tick box (on: blue with a white tick) in a 24 px wide image, the rest see-through as a gap."""
    img = tk.PhotoImage(master=root, width=24, height=18)
    img.put(border, to=(0, 0, 18, 18))
    img.put(fill, to=(2, 2, 16, 16))
    if on:
        for x0, y0, x1, y1 in ((4, 9, 7, 12), (7, 12, 14, 5)):  # the tick: two strokes, 2 px thick
            n = max(abs(x1 - x0), abs(y1 - y0))
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i // n, y0 + (y1 - y0) * i // n
                img.put("white", to=(x, y, x + 2, y + 2))
    return img


def _big_checks(root, s):
    off, on = _box(root, False, "#8d9099", BG), _box(root, True, BLUE, BLUE)
    hover, hover_on = _box(root, False, "#c4c7cf", BG), _box(root, True, "#4a9cff", "#4a9cff")
    dis, dis_on = _box(root, False, "#44464d", BG), _box(root, True, "#33425a", "#33425a")
    CHECK.update(off=off, on=on, keep=(hover, hover_on, dis, dis_on))  # (kept: Tk drops images nobody holds)
    try:
        s.element_create("Big.Checkbutton.indicator", "image", off, ("disabled", "selected", dis_on), ("disabled", dis),
                         ("active", "selected", hover_on), ("active", hover), ("selected", on), sticky="")
    except tk.TclError:  # already made (a second window)
        pass
    s.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Big.Checkbutton.indicator", {"side": "left", "sticky": ""}),
        ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [("Checkbutton.label", {"sticky": "nswe"})]})]})])


_button_init = ttk.Button.__init__


def _accent_button(self, master=None, **kw):
    """Main action buttons (ACCENT) get the blue accent, in every tab, as they're made."""
    if kw.get("text") in ACCENT and "style" not in kw:
        kw["style"] = "Accent.TButton"
    _button_init(self, master, **kw)
