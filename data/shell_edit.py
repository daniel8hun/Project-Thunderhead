"""Custom shell values for the Customization > Ammo page (15 Dec 2026, Dani).

A shell is one or more bullet{} blocks in a gun file (a belt has several). This module reads the values worth changing
out of such a block, and writes the changed ones back in two ways:
 - a shell copied in from another gun: straight into its copied text (text_apply)
 - one of your gun's own shells: as "@override:" lines in our gun wrapper, the way Ask3lad's own gun tuning does it
   (override_lines; a belt's bullets by number, bullet[1], bullet[2]...)
Your gun's own shells come from data/shell_edit.pack (dev/generators/make_shell_edit.py): {gun: {shell name ("" = the
stock shell): [bullet {path: [type, value]}]}, "_types": [explosive names]}.
A change is kept as {field id: value}. Numbers are applied as new / stock to every bullet of the shell that has the
value, so a belt keeps its mix; with one bullet that is simply the new value.
Penetration is one of four things, whichever the shell has (PEN below): the HEAT / HESH jet, the game's table (some
long rods), the long rod's working length (Lanz-Odermatt: the game works the millimetres out from length, diameter,
density and speed) or the de Marre factor (the millimetres come from speed, mass and calibre). For the last two the
stock millimetres are the "hint" the page gives us (Ask3lad's database, the number the hover card shows), else our own
de Marre figure (within a few % for AP / APHE kinds; wrong for APCR / APDS, so not used there), else the field is
"x of stock". The stock figure a change was made against is kept with it ("pen0"), so a database update can't shift
it. Explosive shells (HE, smoke) have no penetration field: theirs comes from the filler.
Your penetration is taken at the shell's stock speed, mass and size - changing those as well adds on top.
ADDED FILLER (15 Dec, Dani: "explosive filler on an APFSDS shell?"): {"add_filler": true} gives a shell without one
the four lines a real APHE shell has (ADD_FILLER: explosive type and mass, fuze delay, fuze sensitivity) as NEW lines
(no "@override:" on them); its Filler / Explosive / Fuze delay fields then work like any other. Whether the game
acts on them for every kind of shell is not known yet (in-game test pending)."""
import json, os, re, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
_pack = {}
KEY = re.compile(r'^\s*"?(?:@override:)?([\w.]+)"?:(\w+)\s*=\s*(.*?)\s*$')
OPEN = re.compile(r"^\s*(\w+)\s*\{\s*$")
# id, label, paths (a missile's are under rocket/), shown x, text?
FIELDS = [("pen", "Penetration (mm)", (), 1, False),
          ("speed", "Velocity (m/s)", ("speed",), 1, False),
          ("mass", "Mass (kg)", ("mass",), 1, False),
          ("cal", "Calibre (mm)", ("caliber",), 1000, False),
          ("core", "Core diameter (mm)", ("damageCaliber",), 1000, False),
          ("filler", "Filler (kg)", ("explosiveMass",), 1, False),
          ("extype", "Explosive", ("explosiveType",), 1, True),
          ("fuze", "Fuze delay (m)", ("fuseDelayDist",), 1, False),
          ("prox", "Proximity fuze (m)", ("proximityFuse/radius",), 1, False),
          ("drag", "Drag (Cx)", ("Cx",), 1, False),
          ("range", "Range (m)", ("maxDistance", "rangeMax"), 1, False),
          ("thrust", "Thrust (N)", ("force",), 1, False),
          ("burn", "Burn time (s)", ("timeFire",), 1, False),
          ("life", "Flight time (s)", ("timeLife",), 1, False),
          ("smoke_r", "Smoke radius (m)", ("smokeShellRad",), 1, False),
          ("smoke_t", "Smoke time (s)", ("smokeTime",), 1, False),
          ("tracer", "Tracer", ("visual/tracer",), 1, True)]
ROCKET_ONLY, SHELL_ONLY = ("thrust", "burn", "life"), ("speed", "mass", "core", "drag", "smoke_r", "smoke_t")
KEEP = {p for f in FIELDS for p in f[2]} | {"bulletType", "cumulativeDamage/armorPower", "damage/kinetic/demarrePenetrationK",
                                            "damage/kinetic/demarreSpeedPow", "damage/kinetic/demarreMassPow",
                                            "damage/kinetic/demarreCaliberPow", "damage/kinetic/lanzOdermattMaterial",
                                            "damage/kinetic/lanzOdermattWorkingLength",
                                            "damage/kinetic/lanzOdermattDensity"}
LO = "damage/kinetic/lanzOdermattWorkingLength"
ADD_FILLER = [("explosiveType", "t", '"a_ix_2"'), ("explosiveMass", "r", "0.1"), ("fuseDelayDist", "r", "0.4"),
              ("explodeTreshold", "r", "14.0")]  # the M61 APHE's set; 100 g of A-IX-2
SOFT = ("he_", "frag", "smoke", "sam", "aam", "rocket", "atgm", "heat", "hesh", "shrapnel", "practice")
ROUGH = ("apcr", "apds")  # de Marre kinds our estimate is wrong for
# 19 Dec (Dani: "a toggle to make an ammo have tracers so you can see wtf you're shooting at"): the game's tracer
# names are "<size>mm<Colour>"; these sizes have Red and White, all but 37 also Green. "noColor" = none.
TRACER_SIZES = (7, 12, 20, 30, 37, 50, 76, 100, 152)


def parse(text):
    """Every bullet{} of a text: [{path: (line number, type, value)}] - the first of each path."""
    out, cur, path, depth0 = [], None, [], 0
    depth = 0
    for i, line in enumerate(text.split("\n")):
        s = line.strip()
        m = OPEN.match(line)
        if m:
            depth += 1
            if cur is None and m.group(1) == "bullet":
                cur, path, depth0 = {"": (i, "", "")}, [], depth  # "": the line the bullet starts on
                out.append(cur)
            elif cur is not None:
                path.append(m.group(1))
        elif s == "}":
            if cur is not None:
                if depth == depth0:
                    cur = None
                else:
                    path.pop()
            depth -= 1
        elif cur is not None:
            m = KEY.match(line)
            if m:
                cur.setdefault("/".join(path + [m.group(1)]), (i, m.group(2), m.group(3)))
    return out


def slim(bullets):
    """parse() -> what the pack keeps: [{path: [type, value]}] for the paths we use."""
    return [{p: [v[1], v[2]] for p, v in b.items() if p in KEEP or p[7:] in KEEP or "armorpower/ArmorPower" in p}
            for b in bullets]


def pack():
    if not _pack:
        try:
            with open(os.path.join(HERE, "shell_edit.pack"), "rb") as f:
                _pack.update(json.loads(zlib.decompress(f.read())))
        except (OSError, ValueError):
            _pack["_types"] = []
    return _pack


def own(stem, name):
    """Your gun's own shell: its bullets, or [] if we don't know it."""
    return pack().get(stem or "", {}).get(name, [])


def num(b, path):
    v = b.get(path)
    try:
        return float(v[-1].split(",")[0]) if v else None
    except ValueError:
        return None


def pre(b):
    return "rocket/" if any(p.startswith("rocket/") for p in b) else ""


def kind(b):
    return (b.get("bulletType") or b.get("rocket/bulletType") or ["", ""])[-1].strip('"')


def pen_paths(b):
    """(kind, paths) of what sets a bullet's penetration, or (None, ())."""
    P = pre(b)
    if P + "cumulativeDamage/armorPower" in b:
        return "jet", (P + "cumulativeDamage/armorPower",)
    if (num(b, "armorpower/ArmorPower0m") or 0) > 30:  # a de Marre factor next to a table is scaled along with it
        return "table", tuple(sorted(p for p in b if p.startswith("armorpower/ArmorPower")
                                     or p == "damage/kinetic/demarrePenetrationK"))
    if LO in b:
        return "rod", (LO,)
    if "damage/kinetic/demarrePenetrationK" in b and not P and not kind(b).startswith(SOFT):
        return "demarre", ("damage/kinetic/demarrePenetrationK",)
    return None, ()


def rod_shape(length, d):
    """The part of a long rod's penetration that depends on its length (mm) and diameter (mm)."""
    import math
    return length / math.tanh(0.283 + 0.0656 * length / d)


def estimate(b):
    """De Marre penetration at the muzzle in mm the way the game works it out (within a few %), or None = can't tell."""
    v, m, c = num(b, "speed"), num(b, "mass"), num(b, "damageCaliber") or num(b, "caliber")
    k = num(b, "damage/kinetic/demarrePenetrationK")
    if not (v and m and c and k) or kind(b).startswith(ROUGH):
        return None
    f = lambda key, d: num(b, "damage/kinetic/" + key) or d
    pen = k * 100 * v ** f("demarreSpeedPow", 1.43) * m ** f("demarreMassPow", 0.71) / \
        (1900 ** 1.43 * (c * 10) ** f("demarreCaliberPow", 1.07))
    # a filler weakens the shell (the game's steps); one you added is left out, so the stock figure stays the same
    pct = 0 if "explosiveMass" in b.get("+", ()) else 100 * (num(b, "explosiveMass") or 0) / m
    steps = [(0.65, 1.0), (1.6, 0.93), (2.0, 0.9), (3.0, 0.85), (4.0, 0.75)]
    knap = 0.75
    for n, (top, kk) in enumerate(steps):
        if pct <= top:
            lo, lk = steps[n - 1] if n else (0.0, 1.0)
            knap = lk + (kk - lk) * (pct - lo) / (top - lo) if n else 1.0
            break
    return pen * knap


def pen_hint(stats):
    """A shell's penetration at 10 m in mm from its card numbers, or None. A belt keeps them per round ("rounds"):
    its best round counts (21 Dec, Dani: the 2A42's APDS-FS showed "x stock" though its 101 mm is known)."""
    tens = [p for r in [stats] + list(stats.get("rounds") or []) for d, p in (r.get("kinetic") or []) if d == 10]
    return max(tens) if tens else None


def rough(bullets, hint=None):
    """True: this shell's penetration field is a multiplier (we don't know its millimetres)."""
    for b in bullets:
        k = pen_paths(b)[0]
        if k:
            return k in ("rod", "demarre") and not hint and (k == "rod" or estimate(b) is None)
    return False


def paths(b, fid):
    if fid == "pen":
        return pen_paths(b)[1]
    P = pre(b)
    if (P and fid in SHELL_ONLY) or (not P and fid in ROCKET_ONLY):
        return ()
    return tuple(P + p for f in FIELDS if f[0] == fid for p in f[2] if P + p in b)


def stock(bullets, fid, hint=None):
    """The value a field shows before you change it (first bullet that has it), or None = this shell has no such value."""
    scale, text = next((f[3], f[4]) for f in FIELDS if f[0] == fid)
    for b in bullets:
        ps = paths(b, fid)
        if not ps:
            continue
        if text:  # a belt whose bullets differ shows "mixed" - any pick then goes to all of them
            seen = {x[p][-1].strip('"') for x in bullets for p in paths(x, fid)}
            return b[ps[0]][-1].strip('"') if len(seen) == 1 else "mixed"
        if fid == "pen" and pen_paths(b)[0] in ("rod", "demarre"):
            e = hint or (estimate(b) if pen_paths(b)[0] == "demarre" else None)
            return round(e) if e else 1.0
        v = num(b, ps[0])
        if v is not None:
            return round(v * scale, 4)
    return None


def tracers(bullets):
    """The tracer names offered for a shell: the size that fits its calibre in red, green and white, and none."""
    mm = max([num(b, pre(b) + "caliber") or 0 for b in bullets] or [0]) * 1000
    size = max([x for x in TRACER_SIZES if x <= mm + 0.5] or [TRACER_SIZES[0]])
    return ["%dmm%s" % (size, c) for c in ("Red", "Green", "White") if (size, c) != (37, "Green")] + ["noColor"]


def can_add(bullets):
    """True: a shell (not a missile) without an explosive filler - one can be added."""
    return bool(bullets) and all(not pre(b) and "explosiveMass" not in b for b in bullets)


def with_added(bullets, edits):
    """The bullets as they are with your added filler: its lines listed under "+"."""
    if not (edits or {}).get("add_filler") or not can_add(bullets):
        return bullets
    return [dict(b, **{k: (t, v) for k, t, v in ADD_FILLER}, **{"+": tuple(k for k, _, _ in ADD_FILLER)}) for b in bullets]


def fields(bullets, hint=None, edits=None):
    """[(id, label, stock value, text?)] of what this shell lets you change. hint: its penetration in mm, if known;
    edits: your changes (an added filler brings its fields)."""
    bullets = with_added(bullets, edits)
    out = []
    for fid, label, _, _, text in FIELDS:
        v = stock(bullets, fid, hint)
        if v is None or (not text and v == 0 and fid not in ("filler", "fuze")):
            continue
        if fid == "pen" and rough(bullets, hint):
            label = "Penetration (x stock)"
        out.append((fid, label, v, text))
    return out


def fmt(x):
    return ("%.6f" % x).rstrip("0").rstrip(".") if "." in "%.6f" % x else "%d" % x


def changes(bullets, edits):
    """Per bullet: [(path, type, new value, a new line?)] for your edits."""
    bullets = with_added(bullets, edits)
    out = [[] for _ in bullets]
    for fid, new in (edits or {}).items():
        if not any(f[0] == fid for f in FIELDS):
            continue
        text = next(f[4] for f in FIELDS if f[0] == fid)
        old = stock(bullets, fid)
        if fid == "pen" and old is not None:
            old = edits.get("pen0") or old
        if old is None or new == old:
            continue
        for n, b in enumerate(bullets):
            for p in paths(b, fid):
                typ, raw = b[p][-2], b[p][-1]
                if text:
                    if re.fullmatch(r"[\w.]+", str(new)):
                        out[n].append((p, typ, '"%s"' % new, p in b.get("+", ())))
                    continue
                parts = [x.strip() for x in raw.split(",")]
                try:
                    first = float(parts[0])
                    if p == LO:  # the length that gives new / old of the penetration (found by halving)
                        d = (num(b, "damageCaliber") or num(b, "caliber") or 0.03) * 1000
                        want, lo, hi = rod_shape(first, d) * float(new) / old, 1.0, 100000.0
                        for _ in range(60):
                            mid = (lo + hi) / 2
                            lo, hi = (mid, hi) if rod_shape(mid, d) < want else (lo, mid)
                        out[n].append((p, typ, fmt(lo), False))
                        continue
                    parts[0] = fmt(first * float(new) / old if old else float(new) / next(
                        f[3] for f in FIELDS if f[0] == fid))
                except (ValueError, ZeroDivisionError):
                    continue
                out[n].append((p, typ, ", ".join(parts), p in b.get("+", ())))
    for n, b in enumerate(bullets):  # an added line you left at its starting value still has to be written
        out[n] += [(p, b[p][-2], b[p][-1], True) for p in b.get("+", ()) if not any(c[0] == p for c in out[n])]
    return out


def text_apply(text, edits):
    """A copied shell's text with your values in."""
    found = parse(text)
    ch = changes(found, edits)
    lines = text.split("\n")
    for b, cs in zip(found, ch):
        for p, typ, new, fresh in cs:
            i = b[""][0] if fresh else b[p][0]  # a new line goes right under "bullet{"
            pad = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
            if fresh:
                lines[i] += "\n%s  %s:%s=%s" % (pad, p, typ, new)
            else:
                lines[i] = pad + "%s:%s=%s" % (p.split("/")[-1], typ, new)
    return "\n".join(lines)


def override_lines(name, bullets, edits):
    """Your values for one of the gun's own shells, as lines for the gun wrapper."""
    return change_lines(name, bullets, changes(bullets, edits))


def change_lines(name, bullets, per):
    """per: for each bullet its [(path, type, new value, a new line?)] -> lines for the gun wrapper."""
    out = []
    for n, cs in enumerate(per):
        blocks = ([name] if name else []) + ["bullet[%d]" % (n + 1) if len(bullets) > 1 else "bullet"]
        for p, typ, new, fresh in cs:
            way = blocks + p.split("/")[:-1]
            leaf = "%s:%s=%s " if fresh else '"@override:%s":%s=%s '
            out.append("".join('"@override:%s" { ' % x for x in way) + leaf % (p.split("/")[-1], typ, new) + "}" * len(way))
    return out
