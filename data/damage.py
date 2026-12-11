"""Damage tab for the Ask3lad Map Writer: damage parts of your own vehicle with a key press in game.

Each of the game's "Radio message 1-8" controls (unused offline) can be set to damage one part of your
aircraft / helicopter (light, heavy, destroyed, on fire, exploding) or to repair everything. The part list
comes from your aircraft's own damage model in Ask3lad's player file, so it always matches what you fly.
The triggers go into your Map Writer Air missions and air battles; the setup is kept per aircraft.
"""
import os, re

BUTTONS = 8
MODES = [("Light damage (30%)", "light"), ("Heavy damage (70%)", "heavy"), ("Destroy (100%)", "destroy"),
         ("Set on fire", "fire"), ("Explode", "explode")]
POWER = {"light": 0.3, "heavy": 0.7, "destroy": 1.0, "fire": 0.5, "explode": 1.0}
REPAIR = "__repair__"
SKIP = re.compile(r"^(armor|cover|ircm|electronic_block|bomb|rocket|antenna)\d*", re.I)  # not worth a button
NAMES = [(r"^engine(\d+)$", "Engine {0}"), (r"^fuel_tank_?(.*)$", "Fuel tank {0}"), (r"^fuel(\d+)$", "Fuel tank {0}"), (r"^tank(\d+)$", "Fuel tank {0}"),
         (r"^cockpit_co[u]?ntrol(\d*)$", "Cockpit controls {0}"),
         (r"^pilot$", "Pilot"), (r"^gunner(\d*)$", "Gunner {0}"), (r"^fuse$", "Fuselage"), (r"^tail$", "Tail"),
         (r"^fin$", "Fin"), (r"^gear_c$", "Gear (nose/centre)"), (r"^gear_l$", "Gear (left)"),
         (r"^gear_r$", "Gear (right)"), (r"^transmission(\d+)$", "Transmission {0}"), (r"^oil(\d+)$", "Oil cooler {0}"),
         (r"^water(\d+)$", "Radiator {0}"), (r"^propeller_shaft(\d+)$", "Rotor / propeller shaft {0}"),
         (r"^tailcontrol$", "Tail controls"), (r"^wingcontrol$", "Wing / main rotor controls"),
         (r"^cannon(\d+)$", "Cannon {0}"), (r"^mgun(\d+)$", "Machine gun {0}"), (r"^radar$", "Radar"),
         (r"^optic_block(\d+)$", "Optics block {0}"), (r"^apu(\d+)$", "APU {0}")]


SECTION = {"": "root", "1": "middle", "2": "tip"}


def part_label(part):
    p = re.sub(r"_dm$", "", part)
    m = re.match(r"^(wing|spar|flap|aileron|wingcontrol)(\d?)_(l|r)$", p)
    if m:  # wings come in sections: wing_l = left root, wing1_l = left middle, wing2_l = left tip
        what, i, s = m.groups()
        side = "Left" if s == "l" else "Right"
        if what in ("wing", "spar"):
            return "%s wing%s (%s)" % (side, " spar" if what == "spar" else "", SECTION.get(i, i))
        return "%s %s%s" % (side, {"wingcontrol": "wing controls"}.get(what, what), " " + i if i else "")
    simple = {"fuse": "Fuselage (front)", "fuse1": "Fuselage (rear)", "stab1": "Horizontal tail (left)",
              "stab2": "Horizontal tail (right)", "elevator0": "Elevator (left)", "elevator1": "Elevator (right)"}
    if p in simple:
        return simple[p]
    for pat, fmt in NAMES:
        m = re.match(pat, p)
        if m:
            arg = m.group(1).replace("_", " ").strip() if m.groups() else ""
            arg = {"l": "left", "r": "right"}.get(arg, arg)
            return fmt.format(arg).strip()
    p = re.sub(r"(^|_)l(\d|_|$)", r"\1left\2", p)
    p = re.sub(r"(^|_)r(\d|_|$)", r"\1right\2", p)
    p = re.sub(r"([a-z])(\d)", r"\1 \2", p)
    return p.replace("_", " ").strip().capitalize()


def my_parts(wt):
    """(vehicle id, [(part, label)]) from Ask3lad's air player file (its DamageParts section)."""
    p = os.path.join(wt, "content", "pkg_local", "gameData", "flightModels", "ask3lad_air_player.blk")
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return None, []
    m = re.match(r"// Ask3lad Test Drive 3\.0 player:\s*(\S+)", text)
    vid = m.group(1) if m else None
    i = text.find("\nDamageParts {")
    if i < 0:
        return vid, []
    seg = text[i:text.find("\n}\n", i)]
    parts = sorted(set(re.findall(r"\n\t\t(\w+_dm) \{", seg)), key=lambda s: (bool(SKIP.match(s)), part_label(s)))
    return vid, [(s, part_label(s)) for s in parts if not SKIP.match(s)]


def _trigger(n, actions):
    return f'''  MW_Damage_{n}{{
    is_enabled:b=yes
    comments:t="Map Writer damage button: Radio message {n}"
    props{{
      actionsType:t="PERFORM_ONE_BY_ONE"
      conditionsType:t="ALL"
      enableAfterComplete:b=yes
    }}
    events{{
      periodicEvent{{
        time:r=0.01
      }}
    }}
    conditions{{
      playerShortcutPressed{{
        control:t="ID_VOICE_MESSAGE_{n}"
      }}
    }}
    actions{{
{actions}      wait{{
        time:r=0.5
      }}
    }}
    else_actions{{}}
  }}
'''


def _hint(text):
    return (f'      playHint{{\n        hintType:t="standard"\n        name:t="{text}"\n        action:t="show"\n'
            f'        shouldFadeOut:b=yes\n        isOverFade:b=no\n        time:r=3\n        priority:i=0\n'
            f'        target_marking:i=0\n        object_var_name:t=""\n        object_var_comp_op:t="equal"\n'
            f'        object_var_value:i=0\n        shouldBlink:b=no\n      }}\n')


def triggers(slots, labels):
    """Mission text for the configured buttons (slots: list of {"part", "mode"} or None)."""
    out, used = [], []
    for n, s in enumerate(slots[:BUTTONS], 1):
        if not s or not s.get("part"):
            continue
        used.append(n)
        if s["part"] == REPAIR:
            act = ('      unitRestore{\n        ressurectIfDead:b=no\n        fullRestore:b=yes\n'
                   '        target_marking:i=0\n        target:t="You"\n      }\n') + _hint("Repaired")
        else:
            mode = s.get("mode", "destroy")
            extra = {"fire": "        setOnFire:b=yes\n", "explode": "        doExplosion:b=yes\n"}.get(mode, "")
            hit = (f'      unitDamage{{\n        power:r={POWER[mode]}\n        useEffect:b=no\n        countEffects:i=1\n'
                   f'        delay:p2=0, 0\n        offset:p3=0, 0, 0\n        radiusOffset:p2=0, 0\n'
                   f'        target:t="You"\n        partName:t="{s["part"]}"\n{extra}      }}\n')
            # destroy / explode: a few hits in a row, since some parts (wings) only break off after several
            repeat = 4 if mode in ("destroy", "explode") else 1
            act = ("      wait{\n        time:r=0.15\n      }\n").join([hit] * repeat) \
                + _hint("%s: %s" % (labels.get(s["part"], s["part"]), dict((v, k) for k, v in MODES)[mode]))
        out.append(_trigger(n, act))
    if not out:
        return ""
    enable = "".join(f'      playerControls{{\n        setStatus:t="enable"\n        control:t="ID_VOICE_MESSAGE_{n}"\n      }}\n'
                     for n in used)
    out.insert(0, f'''  MW_Damage_Keys{{
    is_enabled:b=yes
    comments:t="Map Writer: make sure the damage buttons work"
    props{{
      actionsType:t="PERFORM_ONE_BY_ONE"
      conditionsType:t="ALL"
      enableAfterComplete:b=no
    }}
    events{{
      initMission{{}}
    }}
    conditions{{}}
    actions{{
{enable}    }}
    else_actions{{}}
  }}
''')
    return "".join(out)


def apply(text, wt, settings):
    """Put the current aircraft's damage buttons into a mission (Air missions and air battles)."""
    vid, parts = my_parts(wt)
    slots = settings.get("damage", {}).get(vid or "", [])
    if not any(slots):
        return text
    trig = triggers(slots, dict(parts))
    i = text.find("\ntriggers{\n")
    j = text.find("\n  is_enabled:b=yes\n", i) if i >= 0 else -1
    if not trig or j < 0:
        return text
    j += len("\n  is_enabled:b=yes\n")
    return text[:j] + trig + text[j:]


# ---------------------------------------------------------------- schematic top-down view
# Not the real 3D model (that's in the game's model archives): parts at their usual places, nose up,
# coordinates 0..1. Shapes: ("rect"|"oval"|"line", x0, y0, x1, y1).
WING_X = {"": (0.33, 0.45), "1": (0.19, 0.33), "2": (0.05, 0.19)}


def _mirror(shapes, s):
    return shapes if s == "l" else [(k, 1 - x1, y0, 1 - x0, y1) if k != "line" else (k, 1 - x0, y0, 1 - x1, y1)
                                    for k, x0, y0, x1, y1 in shapes]


def _dot(x, y, r=0.035):
    return ("oval", x - r, y - r, x + r, y + r)


def engine_spots(kind, n, jet):
    if kind == "heli":
        return [(0.46, 0.31), (0.54, 0.31), (0.5, 0.27)][:max(n, 1)]
    if n <= 1:
        return [(0.5, 0.74)] if jet else [(0.5, 0.1)]
    if n == 2:
        return [(0.47, 0.76), (0.53, 0.76)] if jet else [(0.3, 0.42), (0.7, 0.42)]
    if n == 3:
        return [(0.25, 0.42), (0.5, 0.1), (0.75, 0.42)]
    xs = [0.12 + i * (0.25 / max(n // 2 - 1, 1)) for i in range(n // 2)]
    return [(x, 0.42) for x in xs] + [(1 - x, 0.42) for x in reversed(xs)]


def outline(kind):
    if kind == "heli":
        return [("oval", 0.4, 0.12, 0.6, 0.55), ("rect", 0.485, 0.55, 0.515, 0.9), ("oval", 0.17, 0.02, 0.83, 0.68),
                ("oval", 0.535, 0.85, 0.605, 0.92), ("rect", 0.29, 0.4, 0.4, 0.43), ("rect", 0.6, 0.4, 0.71, 0.43)]
    return [("rect", 0.45, 0.08, 0.55, 0.88), ("rect", 0.05, 0.38, 0.45, 0.5), ("rect", 0.55, 0.38, 0.95, 0.5),
            ("rect", 0.36, 0.85, 0.64, 0.91), ("line", 0.5, 0.8, 0.5, 0.96)]


def where(part, kind, n_eng, jet):
    """Shapes to highlight for a part."""
    p = re.sub(r"_dm$", "", part)
    eng = engine_spots(kind, n_eng, jet)
    m = re.match(r"^(engine|oil|water)(\d+)$", p)
    if m:
        x, y = eng[(int(m.group(2)) - 1) % len(eng)]
        return [_dot(x, y, 0.04 if m.group(1) == "engine" else 0.025)]
    m = re.match(r"^(\w+?)(\d?)_(l|r)$", p)
    if m:
        what, i, s = m.groups()
        if what == "gear":
            return _mirror([_dot(0.42 if kind == "heli" else 0.38, 0.47, 0.025)], s)
        if kind == "heli":
            return _mirror([("rect", 0.29, 0.4, 0.4, 0.43)], s)
        x0, x1 = WING_X.get(i, WING_X[""])
        if what == "wing":
            return _mirror([("rect", x0, 0.38, x1, 0.5)], s)
        if what == "spar":
            return _mirror([("line", x0, 0.43, x1, 0.43)], s)
        if what == "aileron":
            return _mirror([("rect", 0.05, 0.47, 0.19, 0.5)], s)
        if what == "flap":
            fx0, fx1 = WING_X["1" if i == "2" else ""]
            return _mirror([("rect", fx0, 0.47, fx1, 0.5)], s)
        return _mirror([("line", 0.08, 0.41, 0.45, 0.41)], s)  # wing controls etc.
    m = re.match(r"^tank(\d+)$", p) or re.match(r"^fuel_?tank_?.*?(\d*)$", p)
    if m:
        spots = [(0.5, 0.45), (0.46, 0.48), (0.54, 0.48)] if kind == "heli" else \
            [(0.5, 0.35), (0.3, 0.44), (0.7, 0.44), (0.5, 0.58), (0.2, 0.44), (0.8, 0.44)]
        x, y = spots[(int(m.group(1) or 1) - 1) % len(spots)]
        return [_dot(x, y, 0.03)]
    heli = {"propeller_shaft1": [("oval", 0.17, 0.02, 0.83, 0.68), _dot(0.5, 0.35, 0.03)],
            "propeller_shaft2": [("oval", 0.535, 0.85, 0.605, 0.92)], "tail": [("rect", 0.485, 0.55, 0.515, 0.9)],
            "transmission1": [_dot(0.5, 0.37, 0.035)], "fin": [("line", 0.5, 0.86, 0.5, 0.96)],
            "elevator": [("rect", 0.44, 0.79, 0.56, 0.81)], "fuse": [("oval", 0.4, 0.12, 0.6, 0.55)],
            "pilot": [_dot(0.5, 0.2, 0.025)], "gunner1": [_dot(0.5, 0.15, 0.025)],
            "tailcontrol": [("line", 0.5, 0.55, 0.5, 0.9)], "wingcontrol": [_dot(0.5, 0.35, 0.03)],
            "gear_c": [_dot(0.5, 0.17, 0.02)], "apu1": [_dot(0.5, 0.5, 0.025)]}
    plane = {"fuse": [("rect", 0.45, 0.08, 0.55, 0.45)], "fuse1": [("rect", 0.45, 0.45, 0.55, 0.88)],
             "tail": [("rect", 0.46, 0.78, 0.54, 0.92)], "pilot": [_dot(0.5, 0.22, 0.025)],
             "gear_c": [_dot(0.5, 0.17, 0.02)], "radar": [_dot(0.5, 0.06, 0.025)],
             "stab1": [("rect", 0.36, 0.85, 0.48, 0.91)], "stab2": [("rect", 0.52, 0.85, 0.64, 0.91)],
             "elevator0": [("rect", 0.36, 0.89, 0.48, 0.91)], "elevator1": [("rect", 0.52, 0.89, 0.64, 0.91)],
             "elevator": [("rect", 0.36, 0.89, 0.64, 0.91)], "tailcontrol": [("line", 0.5, 0.55, 0.5, 0.88)],
             "wingcontrol": [("line", 0.1, 0.41, 0.9, 0.41)], "apu1": [_dot(0.5, 0.7, 0.025)],
             "transmission1": [_dot(0.5, 0.4, 0.03)]}
    table = heli if kind == "heli" else plane
    if p in table:
        return table[p]
    if re.match(r"^(fin|rudder)\d*$", p):
        return [("line", 0.5, 0.8, 0.5, 0.96)]
    if re.match(r"^(gunner)\d*$", p):
        return [_dot(0.5, 0.15 if kind == "heli" else 0.62, 0.025)]
    if re.match(r"^(cockpit_co[u]?ntrol|optic_block)\d*$", p):
        return [_dot(0.5, 0.2 if kind == "heli" else 0.22, 0.03)]
    if re.match(r"^(cannon|mgun)\d*$", p):
        return [_dot(0.5, 0.12, 0.025)]
    return []


def draw(canvas, part, label, kind, n_eng, jet):
    canvas.delete("all")
    w, h = int(canvas["width"]), int(canvas["height"]) - 30
    sc = lambda x0, y0, x1, y1: (x0 * w, y0 * h + 6, x1 * w, y1 * h + 6)

    def shape(k, *c, **kw):
        x0, y0, x1, y1 = sc(*c)
        if k == "line":
            canvas.create_line(x0, y0, x1, y1, width=kw.get("width", 3), fill=kw.get("outline", "#888"))
        else:
            (canvas.create_oval if k == "oval" else canvas.create_rectangle)(x0, y0, x1, y1, **kw)
    for k, *c in outline(kind):
        kw = {"dash": (4, 3)} if kind == "heli" and c == [0.17, 0.02, 0.83, 0.68] else {}  # main rotor disc
        shape(k, *c, outline="#888", width=2, **kw)
    hl = where(part, kind, n_eng, jet) if part else []
    for k, *c in hl:
        shape(k, *c, outline="#d22", fill="#f55", width=5)
    canvas.create_text(w / 2, h + 18, text=(label if hl else (label + "  (not on the sketch)") if part else
                       "Pick a part to see where it is"), fill="#e8e8ea")


# ---------------------------------------------------------------- tab
def build_tab(parent, wt, mw, resync):
    """resync(): rebuild the Map Writer missions so the new buttons are in them."""
    import tkinter as tk
    from tkinter import ttk

    import ui  # the page style (26 Nov): title line, settings rows, side panel, bottom bar
    rows = []
    head = ui.page_title(parent, "Damage")
    ui.hint(parent, "In game, press the key bound to \"Radio message N\" (Controls, search \"Radio message\"; "
            "e.g. bind Numpad 1-8). Works in your Map Writer Air missions and air battles. The setup is kept per "
            "aircraft.").pack(anchor="w", padx=12, pady=(0, 6))
    bar = ui.bottom_bar(parent)
    left, side = ui.body(parent, 290)
    ui.section(left, "Your keys", first=True)
    for n in range(1, BUTTONS + 1):
        slot = ui.row(left, "Radio message %d" % n)
        part = ttk.Combobox(slot, state="readonly", width=40)
        part.pack(side="left", padx=(0, 6))
        mode = ttk.Combobox(slot, state="readonly", width=22, values=[a for a, _ in MODES])
        mode.current(2)
        mode.pack(side="left")
        rows.append((part, mode))
    ui.section(side, "Where it is", first=True)
    canvas = tk.Canvas(side, width=260, height=330, bg="#232428", highlightthickness=1, highlightbackground="#34363c")
    canvas.pack(anchor="w")
    status = tk.StringVar()
    state = {"vid": None, "parts": [], "kind": "plane", "eng": 1, "jet": False}

    def show(pc):
        """Sketch of the aircraft with the part picked in this row highlighted."""
        i = pc.current()
        part = state["parts"][i - 2] if i >= 2 else None
        draw(canvas, part[0] if part else None, part[1] if part else "", state["kind"], state["eng"], state["jet"])
    for pc, _ in rows:
        pc.bind("<<ComboboxSelected>>", lambda e, pc=pc: show(pc))
        pc.bind("<FocusIn>", lambda e, pc=pc: show(pc))

    def load():
        vid, parts = my_parts(wt.get())
        try:
            import air_battle
            info = air_battle.DATA["aircraft"].get(vid, {})
        except Exception:
            info = {}
        name = info.get("name", vid)
        state.update(vid=vid, parts=parts, kind="heli" if info.get("role") == "heli" or
                     any(p.startswith("propeller_shaft2") for p, _ in parts) and any(p.startswith("transmission") for p, _ in parts)
                     else "plane", eng=max(1, sum(1 for p, _ in parts if re.match(r"engine\d+_dm$", p))),
                     jet=bool(info.get("jet")))
        head.set("Your aircraft: %s (%d parts)" % (name, len(parts)) if vid else
                 "No Ask3lad aircraft yet - Apply an aircraft or helicopter in Ask3lad's app first.")
        names = ["(nothing)", "Repair everything"] + ["%s  [%s]" % (lbl, p) for p, lbl in parts]
        saved = mw.load_app_settings().get("damage", {}).get(vid or "", [])
        for i, (pc, mc) in enumerate(rows):
            pc.configure(values=names)
            s = saved[i] if i < len(saved) else None
            if s and s.get("part") == REPAIR:
                pc.current(1)
            elif s and s.get("part") in [p for p, _ in parts]:
                pc.current(2 + [p for p, _ in parts].index(s["part"]))
                mc.current([m for _, m in MODES].index(s.get("mode", "destroy")))
            else:
                pc.current(0)
        draw(canvas, None, "", state["kind"], state["eng"], state["jet"])

    def save():
        if not state["vid"]:
            status.set("No aircraft to set up yet."); return
        slots = []
        for pc, mc in rows:
            i = pc.current()
            if i <= 0:
                slots.append(None)
            elif i == 1:
                slots.append({"part": REPAIR})
            else:
                slots.append({"part": state["parts"][i - 2][0], "mode": MODES[max(mc.current(), 0)][1]})
        allv = mw.load_app_settings().get("damage", {})
        allv[state["vid"]] = slots
        mw.save_app_settings(damage=allv)
        n = resync()
        status.set("Saved for %s. %s Air battles get it the next time you create one." % (
            state["vid"], "Updated %d Map Writer mission(s)." % n if n else "Your Map Writer Air missions get it when created."))

    ttk.Button(bar, text="Save and update my missions", command=save).pack(side="left")
    ttk.Button(bar, text="Reload my aircraft's parts", command=load).pack(side="left", padx=6)
    ttk.Label(bar, textvariable=status, wraplength=700, justify="left").pack(side="left", padx=8)
    load()
    def refresh(_e=None):  # Ask3lad's app switched aircraft: show the new one's parts
        try:
            if my_parts(wt.get())[0] != state["vid"]:
                load()
        except Exception:
            pass
    parent.bind("<Visibility>", refresh)
