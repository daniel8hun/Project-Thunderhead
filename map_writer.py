"""NDX Map Writer (was: Ask3lad Map Writer) - puts Ask3lad's Ground / Air / Naval test drives on any War Thunder map.

Reads the missions Ask3lad Test Drive installed in UserMissions\\Ask3lad, moves the whole layout
onto the chosen map - wherever you click on the map preview, or the best spot found from the
terrain - fixes every height, and saves a copy in UserMissions\\Ask3lad_MapWriter.
Ask3lad's own files are never changed. Needs Python 3 and Pillow (the .bat installs Pillow).
"""
import hashlib, json, math, os, re, threading, time, zipfile, zlib
from array import array
from itertools import accumulate

import sys
# next to the .exe when built with "Build EXE.bat", else next to this script
HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))


def _crash_log():
    """The EXE has no console, so an error that stops the program would vanish. This writes it to "crash log.txt"
    next to the program: Python errors with their traceback, and hard crashes (faulthandler) with where they hit.
    An empty log is removed again when the program closes normally."""
    import atexit, faulthandler, traceback
    path = os.path.join(HERE, "crash log.txt")
    try:
        log = open(path, "a", encoding="utf-8")
    except OSError:
        return
    faulthandler.enable(log)

    def report(kind, value, tb):
        log.write("%s  Python %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), sys.version.split()[0]))
        traceback.print_exception(kind, value, tb, file=log)
        log.flush()
        sys.__excepthook__(kind, value, tb)
    sys.excepthook = report
    threading.excepthook = lambda a: report(a.exc_type, a.exc_value, a.exc_traceback)

    def tidy():
        log.close()
        try:
            if os.path.getsize(path) == 0:
                os.remove(path)
        except OSError:
            pass
    atexit.register(tidy)


_crash_log()
# data files (map packs, tab modules, .json tables) may sit next to the app or in a "data" subfolder
DATA_DIRS = [d for d in (HERE, os.path.join(HERE, "data")) if os.path.isdir(d)]
sys.path.insert(0, DATA_DIRS[-1])


def _note_error(what):
    """The error being handled goes into "app log.txt" (data\\applog.py) with its traceback."""
    try:
        import applog
        applog.error(what)
    except Exception:
        pass


# terrain of every map + map list, split over mapdata1.pack / mapdata2.pack
PACKS = [zipfile.ZipFile(os.path.join(d, f)) for d in DATA_DIRS for f in sorted(os.listdir(d))
         if f.startswith("mapdata") and f.endswith(".pack")]


def read_pack(member):
    for z in PACKS:
        if member in z.NameToInfo:
            return z.read(member)
    raise KeyError(member)
OUT_FOLDER = "Ask3lad_MapWriter"
NODATA = -32768
STRICT_GROUND = False  # set per build: True for the Ground mission
SPAWN_MODE = None      # Air mission: "runway", "air" or "carrier" - read from Ask3lad's file
MISSIONS = {  # label -> file in UserMissions\Ask3lad
    "Ground": "ask3lad_testdrive.blk",
    "Air": "ask3lad_testdrive_air.blk",
    "Naval": "ask3lad_testdrive_naval.blk",
}
WT_GUESSES = [r"D:\SteamLibrary\steamapps\common\War Thunder",
              r"C:\Program Files (x86)\Steam\steamapps\common\War Thunder",
              os.path.expandvars(r"%LOCALAPPDATA%\WarThunder")]
WT_GUESSES += [d + r":\SteamLibrary\steamapps\common\War Thunder" for d in "CEFG"]
WT_GUESSES += [d + r":\Games\War Thunder" for d in "CDEF"]

PACKED = {n for z in PACKS for n in z.namelist()}
MAPS = json.loads(read_pack("maps.json").decode("utf-8"))
_fit = json.loads(read_pack("fit.json")) if "fit.json" in PACKED else {}
FIT = _fit.get("fit", {})            # pre-computed fit per "Mission|map", sorts the list
UNSUITABLE = _fit.get("unsuitable", {})  # "Mission|map" -> why that combination makes no sense


# ---------------------------------------------------------------- terrain
class Grid:
    """One heightmap file: 0.25 m units, row-delta coded, zlib packed."""
    def __init__(self, member):
        blob = read_pack(member)
        cut = blob.index(b"\n")
        hdr = json.loads(blob[:cut])
        raw = array("h", zlib.decompress(blob[cut + 1:]))
        n = hdr["size"]
        h = array("i")
        for r in range(n):  # undo the per-row delta coding. The deltas are 16-bit and wrap round (a jump to or
            # from NODATA): so must the sums - 16 Dec 2026, Carentan's east half read as thousands of metres down
            h.extend(((v + 32768) & 0xFFFF) - 32768 for v in accumulate(raw[r * n:(r + 1) * n]))
        self.n, self.h = n, h
        self.cell, self.ox, self.oz = hdr["cell"], hdr["ox"], hdr["oz"]
        rows = [r for r in range(0, n, 8) if any(h[r * n + c] != NODATA for c in range(0, n, 8))]
        cols = [c for c in range(0, n, 8) if any(h[r * n + c] != NODATA for r in range(0, n, 8))]
        self.box = (self.ox + cols[0] * self.cell, self.oz + rows[0] * self.cell,
                    self.ox + cols[-1] * self.cell, self.oz + rows[-1] * self.cell)

    def height(self, x, z):
        fx, fz = (x - self.ox) / self.cell, (z - self.oz) / self.cell
        c, r = int(math.floor(fx)), int(math.floor(fz))
        if c < 0 or r < 0 or c >= self.n - 1 or r >= self.n - 1:
            return None
        n, h = self.n, self.h
        a, b, d, e = h[r * n + c], h[r * n + c + 1], h[(r + 1) * n + c], h[(r + 1) * n + c + 1]
        if NODATA in (a, b, d, e):
            return None
        tx, tz = fx - c, fz - r
        return ((a * (1 - tx) + b * tx) * (1 - tz) + (d * (1 - tx) + e * tx) * tz) / 4.0


class Terrain:
    """Detailed heightmap, plus an optional wide one (naval maps) used outside the detailed area."""
    def __init__(self, name):
        self.fine = Grid(name + ".hm")
        self.wide = Grid(name + ".wide.hm") if name + ".wide.hm" in PACKED else None
        self.water = MAPS.get(name, {}).get("water", 0.0)
        self.cell = self.fine.cell
        b = self.fine.box
        self.center = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        self.radius = max(b[2] - b[0], b[3] - b[1]) / 2
        if self.wide:
            w = self.wide.box
            b = (min(b[0], w[0]), min(b[1], w[1]), max(b[2], w[2]), max(b[3], w[3]))
        self.box = b

    def height(self, x, z):
        h = self.fine.height(x, z)
        if h is None and self.wide:
            h = self.wide.height(x, z)
        return h

    def surface(self, x, z):  # ground or water surface, whichever is higher
        t = self.height(x, z)
        return None if t is None else max(t, self.water)

    def slope(self, x, z):
        s = max(self.cell, 4.0)
        a, b = self.height(x - s, z), self.height(x + s, z)
        c, d = self.height(x, z - s), self.height(x, z + s)
        if None in (a, b, c, d):
            return 9.9
        return max(abs(b - a), abs(d - c)) / (2 * s)

    def cell_at(self, x, z):
        """Resolution of the terrain data at this point (detailed area or the coarse outer terrain)."""
        if self.fine.height(x, z) is not None or not self.wide:
            return self.fine.cell
        return self.wide.cell

    def safe_ground(self, x, z):
        """Ground height plus a margin; coarse terrain data gets a bigger margin."""
        h = self.height(x, z)
        c = self.cell_at(x, z)
        return None if h is None else h + (1.0 if c <= 8 else 2.0 + c * 0.03)


_cache = {}
def terrain(name):
    if name not in _cache:
        _cache[name] = Terrain(name)
    return _cache[name]


# ---------------------------------------------------------------- mission parsing
TM = re.compile(r"tm:m=\[\[([^\]]*)\] \[([^\]]*)\] \[([^\]]*)\] \[([^\]]*)\]\]")

class Placement:
    """One tm:m matrix in the mission (unit, zone or waypoint)."""
    def __init__(self, line, block, kind, name, rows):
        self.line, self.block, self.kind, self.name = line, block, kind, name
        self.axes = rows[:3]
        self.x, self.y, self.z = rows[3]
        self.cls, self.agl, self.weight = "ground", 0.0, 0.0


def parse(text, src):
    lines = text.split("\n")
    stack, name, out, classes = [], None, [], {}
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.endswith("{"):
            stack.append(s[:-1])
            continue
        if s == "}":
            if stack:
                stack.pop()
            continue
        if s.startswith("name:t=") and stack[:1] == ["units"] and len(stack) == 2:
            name = s[8:-1]
        if s.startswith("unit_class:t=") and stack[:1] == ["units"] and len(stack) == 2 and name:
            classes.setdefault(name, s[14:-1])
        m = TM.search(s)
        if not m or not stack or stack[0] not in ("units", "areas", "wayPoints"):
            continue
        rows = [[float(v) for v in g.split(",")] for g in m.groups()]
        if stack[0] == "units":
            p = Placement(i, "units", stack[1], name or "", rows)
        else:
            p = Placement(i, stack[0], stack[0], stack[1] if len(stack) > 1 else "", rows)
        out.append(p)
    for p in out:
        classify(p, src)
        p.unit_class = classes.get(p.name, "") if p.block == "units" else ""
    return lines, out


def classify(p, src):
    t = src.height(p.x, p.z) if src else None
    surf = None if t is None else max(t, src.water)
    if p.kind == "ships":
        p.cls, p.agl = "water", p.y - (src.water if src else 0.0)
    elif surf is None:  # outside the source terrain data
        p.cls, p.agl = ("air", p.y) if (p.y > 200 or p.kind == "armada") else ("ground", 0.0)
    else:
        agl = p.y - surf
        if agl > 30 or (p.kind == "armada" and agl > 5):
            p.cls, p.agl = "air", agl
        elif t < src.water - 1:
            p.cls, p.agl = "water", p.y - src.water
        else:
            p.cls, p.agl = "ground", max(agl, 0.0)
    n = p.name
    if n.startswith("Point_MapCorner"):
        p.cls, p.weight = "corner", 0.0
    elif n == "You":
        p.weight = 10.0
    elif n.startswith(("Target_", "Shooter_", "Friendly_Carrier", "Airfield_", "Zone_Player_Spawn")):
        p.weight = 3.0
    elif n.startswith(("Sys_", "Zone_", "Path_")):
        p.weight = 1.0
    else:
        p.weight = 0.3
    if p.cls == "air":
        p.weight = min(p.weight, 0.5)


# ---------------------------------------------------------------- placement search
def score_one(t, p, x, z, ang=0.0):
    if p.block == "units" and p.unit_class in AIRFIELDS and SPAWN_MODE != "air":
        s_ = airfield_surface(t, p, ang, x, z)  # prefer flat spots: less of a raised platform
        if s_ is None:
            return 0.0
        d = s_[1] - s_[0]
        return 1.0 if d <= 10 else (0.7 if d <= 25 else (0.4 if d <= MAX_RAISE else 0.0))
    if p.block == "units" and p.kind == "ships":
        return 1.0 if fits(t, p, x, z, ang) else 0.0
    if p.cls == "air":
        return 1.0 if t.height(x, z) is not None else 0.5
    h = t.height(x, z)
    if h is None:
        return 0.0
    if p.cls == "water":
        return 1.0 if h < t.water - 4 else (0.3 if h < t.water else 0.0)
    if h <= t.water + 0.5:
        return 0.0
    ok = 1.0 if t.slope(x, z) < 0.25 else 0.3
    # tank test drive on coarse terrain data = less exact ground placement
    return ok * 0.5 if (STRICT_GROUND and t.cell_at(x, z) > 16) else ok


def fit(t, plist, pivot, ax, az, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    got = tot = 0.0
    for p in plist:
        dx, dz = p.x - pivot[0], p.z - pivot[1]
        got += p.weight * score_one(t, p, ax + dx * ca + dz * sa, az - dx * sa + dz * ca, ang)
        tot += p.weight
    return got / tot if tot else 0.0


def rank(t, raw, ax, az):
    # small tie-breaker: prefer the map's detailed centre over empty far-away terrain
    return raw - min(math.hypot(ax - t.center[0], az - t.center[1]) / (t.radius * 3 + 1), 1.0) * 0.08


def best_spot(t, places, progress=None):
    """Search the map for the spot + rotation where the most units fit. Tank test drives stay
    inside the detailed battle area; air and naval ones may use the whole map."""
    key = [p for p in places if p.weight >= 1 and p.cls != "corner"]
    if not key:
        key = [p for p in places if p.cls != "corner"]
    w = sum(p.weight for p in key)
    pivot = (sum(p.x * p.weight for p in key) / w, sum(p.z * p.weight for p in key) / w)
    x0, z0, x1, z1 = t.fine.box if STRICT_GROUND else t.box
    steps, rots = 22, [k * math.pi / 4 for k in range(8)]
    cands = []
    for i in range(steps + 1):
        for j in range(steps + 1):
            ax, az = x0 + (x1 - x0) * i / steps, z0 + (z1 - z0) * j / steps
            for a in rots:
                cands.append((rank(t, fit(t, key, pivot, ax, az, a), ax, az), ax, az, a))
        if progress:
            progress(i / steps * 0.8)
    cands.sort(reverse=True)
    step = max(x1 - x0, z1 - z0) / steps
    best = None
    for _, ax, az, a in cands[:4]:  # refine the 4 best
        for di in range(-3, 4):
            for dj in range(-3, 4):
                for da in (-0.3927, -0.1963, 0, 0.1963, 0.3927):
                    x, z = ax + di * step / 3, az + dj * step / 3
                    raw = fit(t, places, pivot, x, z, a + da)
                    c = (rank(t, raw, x, z), raw, x, z, a + da)
                    if best is None or c[0] > best[0]:
                        best = c
    if progress:
        progress(1.0)
    return pivot, best[1:]  # (fit, x, z, angle)



# ---------------------------------------------------------------- placing
def move_xy(x, z, pivot, ax, az, ang):
    """Rotate (x, z) around the pivot by ang and put the pivot at (ax, az)."""
    ca, sa = math.cos(ang), math.sin(ang)
    dx, dz = x - pivot[0], z - pivot[1]
    return ax + dx * ca + dz * sa, az - dx * sa + dz * ca


def you_pivot(places):
    """The player's start position; the layout is placed relative to it."""
    for p in places:
        if p.block == "units" and p.name == "You":
            return (p.x, p.z)
    key = [p for p in places if p.weight >= 1 and p.cls != "corner"] or places
    w = sum(p.weight for p in key) or 1.0
    return (sum(p.x * p.weight for p in key) / w, sum(p.z * p.weight for p in key) / w)


def ship_size(p):
    """(length, draft) in metres; unknown ships count as a mid-size ship."""
    return SHIPS.get(p.unit_class) or (100, 5)


def local_to_world(p, ang, x, z, lx, lz):
    """A point given in the unit's own frame (metres), after the layout rotation, unit at (x, z)."""
    ca, sa = math.cos(ang), math.sin(ang)
    r0, r2 = p.axes[0], p.axes[2]
    ux, uz = r0[0] * ca + r0[2] * sa, -r0[0] * sa + r0[2] * ca
    vx, vz = r2[0] * ca + r2[2] * sa, -r2[0] * sa + r2[2] * ca
    n, m = math.hypot(ux, uz) or 1.0, math.hypot(vx, vz) or 1.0
    return x + lx * ux / n + lz * vx / m, z + lx * uz / n + lz * vz / m


RUNWAY_BUFFER = 300.0   # metres past each runway end that must not stick up above it
AIRFIELD_LIFT = 1.0     # the airfield sits this much above the highest point under it
WATER_CLEARANCE = 3.0   # ...and at least this much above the water
MAX_RAISE = 40.0        # beyond this the platform would hang too far above the low side


def airfield_points(p, ang, x, z):
    """Points covering the airfield's flat area plus a buffer past both runway ends."""
    cx, cz, L, W = AIRFIELDS[p.unit_class]["flat"]
    L += 2 * RUNWAY_BUFFER
    return [local_to_world(p, ang, x, z, cx + L * (i / 8 - 0.5), cz + W * (j / 2 - 0.5)) for i in range(9) for j in range(3)]


def airfield_surface(t, p, ang, x, z):
    """(lowest, highest) surface under the airfield - water counts as its level + clearance; None off-map."""
    hs = []
    for q in airfield_points(p, ang, x, z):
        h = t.height(*q)
        if h is None:
            return None
        hs.append(max(h, t.water + WATER_CLEARANCE))
    return min(hs), max(hs)


def fits(t, p, x, z, ang=0.0):
    """True when this unit can stand here: tanks on dry, not too steep ground; ships with their
    whole hull in water deeper than their draft; airfields on dry, nearly flat ground."""
    if p.cls == "air":
        return True
    if p.block == "units" and p.unit_class in AIRFIELDS:
        if SPAWN_MODE == "air":
            return True  # just scenery when you start in the air
        s_ = airfield_surface(t, p, ang, x, z)  # raised above ground/water, so only the raise is limited
        return s_ is not None and s_[1] - s_[0] <= MAX_RAISE
    h = t.height(x, z)
    if h is None:
        return False
    if p.cls == "water":
        if p.block == "units" and p.kind == "ships":
            length, draft = ship_size(p)
            if h > t.water - draft - 1:
                return False
            r = length / 2
            for k in range(8):
                hh = t.height(x + r * math.cos(k * math.pi / 4), z + r * math.sin(k * math.pi / 4))
                if hh is None or hh > t.water - draft:
                    return False
            return True
        return h < t.water - 4
    return h > t.water + 0.5 and t.slope(x, z) < 0.25


def open_water(t, x, z, r=1500.0):
    """Share of deep water within r metres - a pond is not a place for a ship."""
    n = tot = 0
    for i in range(-6, 7):
        for j in range(-6, 7):
            if i * i + j * j > 36:
                continue
            tot += 1
            h = t.height(x + i * r / 6, z + j * r / 6)
            n += h is not None and h < t.water - 4
    return n / tot


def nearest_fit(t, p, x, z, rmax, ang=0.0):
    step = max(t.cell * 1.5, 20.0, rmax / 80)
    r = step
    while r <= rmax:
        n = max(8, min(48, int(2 * math.pi * r / step)))
        for k in range(n):
            a = 2 * math.pi * k / n
            cx, cz = x + r * math.cos(a), z + r * math.sin(a)
            if fits(t, p, cx, cz, ang):
                return cx, cz
        r += step
    return None


def auto_spot(t, places, progress=None):
    """Best spot from the terrain search, as (x, z, angle) for the player's start."""
    pivot, (_, ax, az, ang) = best_spot(t, places, progress)
    x, z = move_xy(*you_pivot(places), pivot, ax, az, ang)
    return x, z, ang


def best_rotation(t, places, x, z):
    key = [p for p in places if p.weight >= 1 and p.cls != "corner"]
    pivot = you_pivot(places)
    return max((fit(t, key, pivot, x, z, k * math.pi / 12), k * math.pi / 12) for k in range(24))[1]


def move_group(places, pos, p, dx, dz):
    """Move a unit together with its own waypoints, its Path_ route and zones sitting on it."""
    for q in places:
        same = q.block == "units" and q.name == p.name
        route = q.block == "wayPoints" and q.name == "Path_" + p.name
        on_it = q.block == "areas" and math.hypot(q.x - p.x, q.z - p.z) < 10
        props = (p.unit_class in AIRFIELDS and q.block == "units" and q.weight < 1 and q.cls != "air"
                 and math.hypot(q.x - p.x, q.z - p.z) < 2000)
        if same or route or on_it or props:
            qx, qz = pos[id(q)]
            pos[id(q)] = (qx + dx, qz + dz)


def plan(t, places, spot, snap=True, overrides=None):
    """New (x, z) for every placement, plus which important units were moved or still don't fit.
    overrides = {unit name: (x, z)} for units you dragged to a place of your own."""
    overrides = overrides or {}
    ax, az, ang = spot
    pivot = you_pivot(places)
    pos = {id(p): move_xy(p.x, p.z, pivot, ax, az, ang) for p in places}
    reach = max([math.hypot(p.x - pivot[0], p.z - pivot[1]) for p in places if p.weight >= 1] + [1000.0])
    moved, bad, done = [], [], set()
    for p in places:
        if p.block != "units" or p.cls == "corner" or p.name in done:
            continue
        custom = p.name in overrides and p.name != "You"
        if not custom and (p.weight < 1 or p.cls == "air"):
            continue
        done.add(p.name)
        x, z = pos[id(p)]
        if custom:  # your own spot for this unit
            tx, tz = overrides[p.name]
            move_group(places, pos, p, tx - x, tz - z)
            x, z = tx, tz
        if fits(t, p, x, z, ang):
            continue
        new = nearest_fit(t, p, x, z, 3000.0 if custom else max(1500.0, reach * 0.3), ang) if snap else None
        if not new:
            bad.append(p.name)
            continue
        move_group(places, pos, p, new[0] - x, new[1] - z)
        moved.append((p.name, (x, z), new))
    return pos, moved, bad


def plan_fit(t, places, pos, ang=0.0):
    """Share (by weight) of the important units that can stand where they ended up."""
    seen, got, tot = set(), 0.0, 0.0
    for p in places:
        if p.block != "units" or p.weight < 1 or p.cls in ("air", "corner") or p.name in seen:
            continue
        seen.add(p.name)
        tot += p.weight
        got += p.weight if fits(t, p, *pos[id(p)], ang) else 0.0
    return got / tot if tot else 1.0


# ---------------------------------------------------------------- writing
def fmt(v):
    s = "%.6g" % v
    return "0" if s == "-0" else s


def relocate(lines, places, dst_name, spot, pos, mission_label):
    t = terrain(dst_name)
    ang = spot[2]
    ca, sa = math.cos(ang), math.sin(ang)
    corners = MAPS[dst_name].get("corners") or [[t.box[0], t.box[1]], [t.box[2], t.box[3]]]
    corner_i, out, fields, new_y = 0, list(lines), [], {}
    # airfields first, so their parked planes / lights can sit on the (raised) airfield
    places = sorted(places, key=lambda q: 0 if (q.block == "units" and q.unit_class in AIRFIELDS) else 1)
    for p in places:
        if p.cls == "corner":
            (nx, nz), axes, ny = corners[min(corner_i, 1)], p.axes, p.y
            corner_i += 1
        else:
            nx, nz = pos[id(p)]
            axes = [[r[0] * ca + r[2] * sa, r[1], -r[0] * sa + r[2] * ca] for r in p.axes]
            if p.cls == "water":
                ny = t.water + p.agl
            elif p.cls == "air":
                ny = (t.surface(nx, nz) or 0.0) + p.agl
            elif p.block == "units" and p.unit_class in AIRFIELDS:
                s_ = airfield_surface(t, p, ang, nx, nz)
                g = t.safe_ground(nx, nz)
                ny = s_[1] + AIRFIELD_LIFT if s_ else (p.y if g is None else max(g, t.water + WATER_CLEARANCE))
                fields.append((p, ny))
            else:
                g = t.safe_ground(nx, nz)
                ny = p.y if g is None else max(g, t.water) + p.agl
        if p.block == "units" and p.weight < 1 and p.cls != "air" and p.unit_class not in AIRFIELDS:
            for f, fy in fields:
                if math.hypot(p.x - f.x, p.z - f.z) < 2000:  # airfield prop: keep its height on the airfield
                    ny = fy + max(p.y - f.y, 0.3)  # never below the deck
                    break
        new_y[p.name] = new_y.get(p.name, ny - p.y)
        mat = " ".join("[%s]" % ", ".join(fmt(v) for v in r) for r in axes)
        mat += " [%.2f, %.2f, %.2f]" % (nx, ny, nz)
        out[p.line] = TM.sub(lambda m: "tm:m=[" + mat + "]", out[p.line], count=1)
    out = fix_teleports(out, new_y)
    label = MAPS[dst_name]["label"]
    for i, ln in enumerate(out):
        s = ln.strip()
        if s.startswith("level:t="):
            out[i] = ln[: ln.index("level:t=")] + 'level:t="levels/%s.bin"' % dst_name
        elif s.startswith("locName:t="):
            out[i] = ln[: ln.index("locName:t=")] + 'locName:t="Map Writer - %s (%s)"' % (mission_label, label)
    return "\n".join(out)


def stationary_trigger(names):
    """A trigger that keeps these ships where they were placed (re-applied every second, so it
    also holds after Ask3lad's respawn triggers bring a ship back)."""
    objs = "".join('        object:t="%s"\n' % n for n in names)
    return ("  MapWriter_Stationary_Ships{\n    is_enabled:b=yes\n    comments:t=\"\"\n\n"
            "    props{\n      actionsType:t=\"PERFORM_ONE_BY_ONE\"\n      conditionsType:t=\"ALL\"\n"
            "      enableAfterComplete:b=yes\n    }\n\n"
            "    events{\n      periodicEvent{\n        time:r=1\n      }\n    }\n\n"
            "    conditions{}\n    actions{\n      unitSetProperties{\n" + objs +
            "        move_type:t=\"HALT\"\n        speed:r=0\n        lockSpeed:b=yes\n        cannotMove:b=yes\n"
            "      }\n    }\n\n    else_actions{}\n  }\n")


def insert_trigger(text, trigger):
    """Add a trigger at the top of the mission's triggers block."""
    i = text.find("\ntriggers{\n")
    j = text.find("\n  is_enabled:b=yes\n", i) if i >= 0 else -1
    if j < 0:
        return text
    j += len("\n  is_enabled:b=yes\n")
    return text[:j] + "\n" + trigger + text[j:]


def add_stationary(text, places):
    names = sorted({p.name for p in places if p.block == "units" and p.kind == "ships"
                    and p.name != "You" and "Mover" not in p.name})
    return insert_trigger(text, stationary_trigger(names)) if names else text


def remove_nuke(text):
    """Ask3lad's Air mission always sets off a nuke 3.5 min in (Opt_Nuke_Event: explosion at Zone_Nuke +
    a Tu-95 ordered to bomb it); his app has no switch for it. Turn the event off and put the bomber to sleep."""
    text = re.sub(r"(\n  Opt_Nuke_Event\{\n    is_enabled:b=)yes", r"\1no", text)
    if 'name:t="Event_Nuke_Bomber"' in text and "MapWriter_No_Nuke{" not in text:
        text = insert_trigger(text, (
            "  MapWriter_No_Nuke{\n    is_enabled:b=yes\n    comments:t=\"\"\n\n"
            "    props{\n      actionsType:t=\"PERFORM_ONE_BY_ONE\"\n      conditionsType:t=\"ALL\"\n"
            "      enableAfterComplete:b=no\n    }\n\n    events{\n      initMission{}\n    }\n\n"
            "    conditions{}\n    actions{\n      unitPutToSleep{\n        target:t=\"Event_Nuke_Bomber\"\n"
            "      }\n    }\n\n    else_actions{}\n  }\n"))
    return text


def fix_teleports(lines, dy):
    """Ask3lad's air spawn teleports you to a fixed height above sea level (e.g. 128 m) - on a mountain
    map that's underground. Shift each absolute teleport height by how much its target point moved up/down."""
    out = list(lines)
    for i, ln in enumerate(out):
        if "teleportHeightType:t=\"absolute\"" not in ln:
            continue
        lo, hi = i, i
        while lo > 0 and "{" not in out[lo]:
            lo -= 1
        while hi < len(out) - 1 and "}" not in out[hi]:
            hi += 1
        block = out[lo:hi + 1]
        tgt = next((re.search(r'target:t="([^"]+)"', b).group(1) for b in block if re.search(r'target:t="([^"]+)"', b)), None)
        if tgt not in dy:
            continue
        for k in range(lo, hi + 1):
            m = re.search(r"teleportHeightValue:r=([-\d.]+)", out[k])
            if m:
                out[k] = out[k][:m.start(1)] + "%.1f" % (float(m.group(1)) + dy[tgt]) + out[k][m.end(1):]
    return out


NUKE_RE = re.compile(r"(\n  Opt_Nuke_Event\{\n    is_enabled:b=)(yes|no)")


def nuke_is_on(text):
    m = NUKE_RE.search(text)
    return bool(m and m.group(2) == "yes")


def restore_nuke(text):
    """Undo remove_nuke (when you untick the box again)."""
    text = NUKE_RE.sub(r"\1yes", text)
    i = text.find("  MapWriter_No_Nuke{\n")
    if i >= 0:
        j = text.find("\n  }\n", i)
        text = text[:i] + text[j + len("\n  }\n"):].lstrip("\n") if j >= 0 else text
        text = text.replace("\n\n\n", "\n\n")
    return text


# ---- Ask3lad's air respawn speed: his air start / respawn sets you to 0 km/h in mid-air (a stall).
SPEED_MARK = "// MapWriter speed fix"
SPEED_FILES = ["ask3lad_testdrive_air.blk", "ask3lad_testdrive_air_sam.blk", "ask3lad_testdrive_air_duel.blk"]


def respawn_kmh(wt):
    """Flying speed for your aircraft: ~210 km/h props, 450 jets, 120 helicopters."""
    try:
        import air_battle
        p = air_battle.DATA["aircraft"].get(player_vehicle(wt, "ask3lad_air_player"))
    except Exception:
        p = None
    if not p:
        return 210
    return 120 if p["role"] == "heli" else (450 if p["jet"] else 210)


def fix_air_speed(text, kmh):
    """Give you flying speed where Ask3lad's mission puts you in the air: the air-start and air-respawn
    triggers (speed 0 -> kmh) and a respawn that sets no speed (duel). Runway / carrier / airfield starts
    keep their 0. Every changed line is marked, and a marked file is left alone."""
    if SPEED_MARK in text:
        return text

    def zero(b):
        return re.sub(r'(object:t="You"\n\s*speed:r=)0\b', r"\g<1>%d  %s" % (kmh, SPEED_MARK), b)

    def respawn(b):  # unitRespawn of You and no speed set afterwards: add it right after the respawn lands
        if not re.search(r'unitRespawn\{[^}]*object:t="You"', b) or "speed:r=" in b:
            return b

        def add(m):
            i = m.group(2)
            return (m.group(1) + f"{i}wait{{  {SPEED_MARK}\n{i}  time:r=1.2\n{i}}}\n"
                    f"{i}unitSetProperties{{  {SPEED_MARK}\n{i}  object:t=\"You\"\n{i}  speed:r={kmh}\n{i}}}\n")
        return re.sub(r"(\n(\s*)unitRespawn\{\n.*?\n\2\}\n)", add, b, count=1, flags=re.S)

    for name, fn in ((r"Spawn_Air\w*", zero), (r"Sys_Respawn_Speed", zero), (r"Respawn_Player", respawn)):
        text = re.sub(r"(?ms)^  (%s)\{\n.*?^  \}\n" % name, lambda m: fn(m.group(0)), text)
    return text


def patch_ask3lad_speed(wt):
    """fix_air_speed on Ask3lad's own air missions, after every Apply in his app. Returns files fixed."""
    done, kmh = 0, None
    for f in SPEED_FILES:
        p = os.path.join(wt, "UserMissions", "Ask3lad", f)
        try:
            with open(p, encoding="utf-8", errors="replace", newline="") as fh:
                raw = fh.read()
        except OSError:
            continue
        if SPEED_MARK in raw:
            continue
        crlf = "\r\n" in raw  # keep his line endings exactly as they are
        text = raw.replace("\r\n", "\n")
        kmh = kmh or respawn_kmh(wt)
        new = fix_air_speed(text, kmh)
        if new == text or new.count("{") != new.count("}"):
            continue
        new = new.replace("\n", "\r\n") if crlf else new
        mode = os.stat(p).st_mode
        try:
            os.chmod(p, mode | 0o200)  # his files may be read-only
            write_atomic(p, new)
        finally:
            try:
                os.chmod(p, mode)
            except OSError:
                pass
        done += 1
    return done


def enforce_nuke(wt, off):
    """Make every Map Writer mission file match the nuke checkbox - also old ones made before the
    switch existed, and ones auto-sync rebuilt from older settings. Returns how many files changed."""
    folder = os.path.join(wt, "UserMissions", OUT_FOLDER)
    changed = 0
    if not os.path.isdir(folder):
        return 0
    for fn in os.listdir(folder):
        if not (fn.startswith("mw_") and fn.endswith(".blk")):
            continue
        path = os.path.join(folder, fn)
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if "Opt_Nuke_Event{" not in text:
            continue
        new = remove_nuke(text) if (off and nuke_is_on(text)) else (restore_nuke(text) if (not off and not nuke_is_on(text)) else text)
        if new != text:
            if off and nuke_is_on(new):
                raise RuntimeError("couldn't switch the nuke off in %s" % fn)
            write_atomic(path, new)
            changed += 1
    return changed


APP_SETTINGS = os.path.join(HERE, "mapwriter_settings.json")


def load_app_settings():
    try:
        with open(APP_SETTINGS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_app_settings(**kw):
    st = load_app_settings()
    st.update(kw)
    try:
        write_atomic(APP_SETTINGS, json.dumps(st, indent=1))
    except OSError:
        pass  # e.g. read-only folder: just don't remember


def mission_source(text):
    m = re.search(r'level:t="levels/([^"]+)\.bin"', text)
    return m.group(1) if m else None


def load_mission(wt, mission_label):
    path = os.path.join(wt, "UserMissions", "Ask3lad", MISSIONS[mission_label])
    if not os.path.exists(path):
        raise RuntimeError("Can't find %s.\nOpen Ask3lad Test Drive and Apply the %s mission once." % (path, mission_label))
    text = open(path, encoding="utf-8", errors="replace").read()
    src_name = mission_source(text)
    src = terrain(src_name) if src_name in MAPS else None
    global STRICT_GROUND
    STRICT_GROUND = mission_label == "Ground"
    lines, places = parse(text, src)
    global SPAWN_MODE
    SPAWN_MODE = spawn_mode(text) if mission_label == "Air" else None
    for p in places:
        if p.block == "units" and p.name == "You":
            p.unit_class = player_vehicle(wt, p.unit_class)
        if p.block == "units" and p.unit_class in AIRFIELDS and SPAWN_MODE == "air":
            p.weight = 0.3   # only scenery when you start in the air
        if p.block == "units" and p.name.startswith("Friendly_Carrier") and SPAWN_MODE == "carrier":
            p.weight = 10.0  # you start on it
    return lines, places


def spawn_mode(text):
    """Which start Ask3lad's Air mission is set to (his editor turns one Spawn_* trigger on)."""
    for trig, mode in (("Spawn_Runway", "runway"), ("Spawn_Carrier", "carrier"), ("Spawn_Air", "air")):
        for m in re.finditer(r"\n  (%s\w*)\{\n    is_enabled:b=(yes|no)" % trig, text):
            if m.group(2) == "yes":
                return mode
    return None


def player_vehicle(wt, unit_class):
    """The real vehicle behind Ask3lad's player slot (his user-vehicle / player files name it)."""
    base = os.path.join(wt, "content", "pkg_local", "gameData")
    for sub in ("units/ships", "units/tankModels", "flightModels"):
        f = os.path.join(base, *sub.split("/"), *unit_class.split("/")) + ".blk"
        try:
            head = open(f, encoding="utf-8", errors="replace").read(4000)
        except OSError:
            continue
        m = re.search(r'include "[^"]*/([^/"]+)\.blk"', head) or re.search(r"// Ask3lad Test Drive 3\.0 player: (\S+)", head)
        if m:
            return m.group(1)
    return unit_class


SETTINGS_EXT = ".mapwriter.json"  # saved next to each mission: how it was placed, used by auto-sync


def mission_path(wt, mission_label):
    return os.path.join(wt, "UserMissions", "Ask3lad", MISSIONS[mission_label])


def source_sig(path):
    """Changes whenever Ask3lad's app rewrites the file."""
    st = os.stat(path)
    return [st.st_mtime_ns, st.st_size]


def dress(wt, text):
    """Your picked camo (and radar) for a mission we're about to write - even if Ask3lad's files were just reset."""
    try:
        import skins
        return skins.dress(wt, text, sys.modules[__name__])
    except Exception:
        return text


def game_version(wt):
    """The installed game's version, e.g. '2.61.0.11' (from aces.vromfs.bin), or '' if it can't be read."""
    try:
        with open(os.path.join(wt, "aces.vromfs.bin"), "rb") as f:
            b = f.read(24)[20:24]
        return ".".join(str(x) for x in reversed(b)) if len(b) == 4 else ""
    except OSError:
        return ""


def write_atomic(path, text):
    """Write to a temp file and swap it in, so the game never sees a half-written file."""
    battle = path.endswith(".blk") and os.path.basename(os.path.dirname(path)) == OUT_FOLDER
    if battle:  # 29 Dec: with Real modules on the "You" tank is loaded through an import (real_modules.shape)
        try:
            import real_modules
            text = real_modules.shape(text, path, real_modules.on(sys.modules[__name__]))
        except Exception:
            battle = False
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)
    if battle:
        real_modules.part(path, text)
    for k, end in OURS.items():  # 8 Dec: what we wrote last - a change we didn't make is Ask3lad's Apply (skins.check_reset)
        if os.path.normpath(path).endswith(end):
            save_app_settings(ours=dict(load_app_settings().get("ours", {}), **{k: hashlib.md5(text.encode("utf-8")).hexdigest()}))


OURS = {"tank": os.path.join("tankModels", "ask3lad_ground_player.blk"),
        "support": os.path.join("flightModels", "ask3lad_ground_support.blk")}


# Time of day and weather: values the game's own missions use (checked in mis.vromfs).
TIMES = [("As in Ask3lad's mission", None), ("Early dawn", "4"), ("Morning", "Morning"), ("Noon", "Noon"),
         ("Day", "Day"), ("Evening", "Evening"), ("Dusk", "Dusk"), ("Night", "Night")]
WEATHERS = [("As in Ask3lad's mission", None), ("Clear", "clear"), ("Good", "good"), ("Hazy", "hazy"),
            ("Thin clouds", "thin_clouds"), ("Cloudy", "cloudy"), ("Cloudy, windy", "cloudy_windy"),
            ("Poor", "poor"), ("Rain", "rain"), ("Thunderstorm", "thunder"), ("Very low visibility", "blind")]


def set_sky(text, env=None, weather=None):
    """Swap the mission's time of day / weather (first one in mission_settings) for the chosen ones."""
    if env:
        text = re.sub(r'(environment:t=)"[^"]*"', r'\1"%s"' % env, text, count=1)
    if weather:
        text = re.sub(r'(weather:t=)"[^"]*"', r'\1"%s"' % weather, text, count=1)
    return text


# ---- Respawn limit: the game allows 4 tries per single mission (gameparams noRespawns.off.maxAttempt=4).
# Ask3lad works around it with triggers that respawn you themselves; we do the same for Map Writer missions.
RESPAWNS = [("Game default (4)", None), ("10", 10), ("25", 25), ("50", 50), ("Unlimited", 0)]
RESPAWN_VAR = "mw_respawns_used"


def _block(text, name):
    m = re.search(r"(?ms)^  %s\{\n.*?^  \}\n" % re.escape(name), text)
    return m


def _limit(trigger_text, limit):
    """Respawn only while fewer than 'limit' respawns were used (0 = unlimited); count each one."""
    if not limit:
        return trigger_text
    cond = (f'      varCompareInt{{\n        var_value:t="{RESPAWN_VAR}"\n        value:i={limit}\n'
            f'        comparasion_func:t="less"\n      }}\n')
    count = f'      varModify{{\n        operator:t="add"\n        value:r=1.0\n        var:t="{RESPAWN_VAR}"\n      }}\n'
    t = re.sub(r"(\n    conditions\{\n)", lambda m: m.group(1) + cond, trigger_text, count=1)
    if t == trigger_text:  # empty conditions{}
        t = trigger_text.replace("\n    conditions{}\n", "\n    conditions{\n" + cond + "    }\n", 1)
    return re.sub(r"(\n    actions\{\n)", lambda m: m.group(1) + count, t, count=1)


def _declare_var(text):
    decl = f"  {RESPAWN_VAR}:i=0\n"
    if re.search(r"(?m)^  %s:i=" % RESPAWN_VAR, text):  # already declared
        return text
    if re.search(r"(?m)^variables\{\}", text):
        return re.sub(r"(?m)^variables\{\}", "variables{\n" + decl.rstrip("\n") + "\n}", text, count=1)
    return re.sub(r"(?m)^variables\{\n", "variables{\n" + decl, text, count=1)


def air_respawn_trigger(text, kmh):
    """A respawn trigger for Ask3lad's Air mission that puts you back the way the mission starts you:
    on the runway / carrier (his own airfield-respawn sequence from the SAM mission) or in the air."""
    mode = spawn_mode(text) or "runway"
    killed = '''      unitWhenStatus{
        object_type:t="isKilled"
        check_objects:t="any"
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        target_type:t="isAlive"
        check_period:r=1
        object:t="You"
      }
'''
    hint = '''      playHint{
        hintType:t="standard"
        name:t="Player Respawning"
        action:t="show"
        shouldFadeOut:b=yes
        isOverFade:b=no
        time:r=2
        priority:i=0
        target_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        shouldBlink:b=no
      }
      wait{
        time:r=2
      }
'''
    if mode == "air":
        spawn = _block(text, "Spawn_Air_Medium") or next(re.finditer(r"(?ms)^  Spawn_Air\w*\{\n.*?^  \}\n", text), None)
        acts = re.search(r"(?ms)\n    actions\{\n(.*?)\n    \}\n", spawn.group(0)).group(1) + "\n" if spawn else ""
        acts = re.sub(r"(object:t=\"You\"\n\s*speed:r=)0\b", r"\g<1>%d" % kmh, acts)
        body = (hint + '      unitRespawn{\n        delay:r=0\n        offset:p3=0, 0, 0\n        object:t="You"\n'
                '        target:t="Point_Air_Spawn"\n      }\n' + acts)
    else:
        src = "Spawn_Carrier" if mode == "carrier" else "Spawn_Runway"
        spawn = _block(text, src)
        rw = re.search(r'runwayName:t="([^"]+)"', spawn.group(0)).group(1) if spawn else "Airfield_01"
        target = "Point_Air_Spawn" if mode == "carrier" else rw
        land = f'      spawnOnAirfield{{\n        runwayName:t="{rw}"\n        objects:t="You"\n      }}\n'
        stop = ('      unitSetProperties{\n        object:t="You"\n        speed:r=0\n        lockSpeed:b=no\n'
                '        cannotMove:b=no\n        enginesEnabled:b=yes\n        takeoffPermission:b=yes\n      }\n')
        body = ('      triggerDisable{\n        target:t="Sys_Respawn_Arm"\n        target:t="Sys_Respawn_Speed"\n      }\n'
                + hint + f'      unitRespawn{{\n        delay:r=0\n        offset:p3=0, 0, 0\n        object:t="You"\n'
                f'        target:t="{target}"\n      }}\n' + stop + '      wait{\n        time:r=0.2\n      }\n' + land
                + '      wait{\n        time:r=0.8\n      }\n' + land + stop)
    return f'''  MW_Respawn_Player{{
    is_enabled:b=yes
    comments:t="Map Writer: respawn without the game's 4-try limit"
    props{{
      actionsType:t="PERFORM_ONE_BY_ONE"
      conditionsType:t="ALL"
      enableAfterComplete:b=yes
    }}
    events{{
      periodicEvent{{
        time:r=0.1
      }}
    }}
    conditions{{
{killed}    }}
    actions{{
{body}    }}
    else_actions{{}}
  }}
'''


def set_respawns(text, label, respawns, kmh=210):
    """respawns: None = leave the game's default; 0 = unlimited; N = up to N respawns."""
    if respawns is None:
        return text
    if label == "Air":
        trig = _limit(air_respawn_trigger(text, kmh), respawns)
        text = insert_trigger(text, trig)
    else:  # Ground / Naval: Ask3lad's own "Infinite Respawns" trigger, switched on (with our count)
        m = _block(text, "Opt_Infinite_Respawns")
        if not m:
            return text
        trig = m.group(0).replace("is_enabled:b=no", "is_enabled:b=yes", 1)
        text = text[:m.start()] + _limit(trig, respawns) + text[m.end():]
    return _declare_var(text) if respawns else text


def apply_damage(text, wt):
    """The Damage tab's buttons for your current aircraft (damage.py), if that file is there."""
    try:
        import damage
        return damage.apply(text, wt, load_app_settings())
    except Exception:
        return text


def build(wt, mission_label, dst_name, spot=None, snap=True, progress=None, overrides=None, stationary=False,
          no_nuke=False, env=None, weather=None, respawns=None):
    """Write the mission. spot = (x, z, angle) for the player's start, or None for the automatic best spot.
    Also saves how it was placed, so auto-sync can rebuild it when Ask3lad's mission changes."""
    sig = source_sig(mission_path(wt, mission_label)) if os.path.exists(mission_path(wt, mission_label)) else None
    lines, places = load_mission(wt, mission_label)
    t = terrain(dst_name)
    if spot is None:
        spot = auto_spot(t, places, progress)
    pos, moved, bad = plan(t, places, spot, snap, overrides)
    result = relocate(lines, places, dst_name, spot, pos, mission_label)
    if stationary:
        result = add_stationary(result, places)
    result = set_sky(result, env, weather)
    result = set_respawns(result, mission_label, respawns, respawn_kmh(wt) if mission_label == "Air" else 210)
    if mission_label == "Air":
        result = apply_damage(result, wt)
    if mission_label == "Air":
        result = fix_air_speed(result, respawn_kmh(wt))
    if no_nuke:
        result = remove_nuke(result)
        if nuke_is_on(result):
            raise RuntimeError("couldn't switch Ask3lad's nuke event off in this mission - please report it on the project's GitHub page (Issues)")
    folder = os.path.join(wt, "UserMissions", OUT_FOLDER)
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, "mw_%s_%s.blk" % (mission_label.lower(), dst_name.lower()))
    result = dress(wt, result)
    try:  # 9 Dec: AI aircraft without avionics damage (their damage notices showed on the player's HUD), as in the battles
        import air_battle
        result = air_battle.no_avionics(wt, result, None)
    except Exception:
        pass
    write_atomic(out, result)
    settings = {"version": 1, "mission": mission_label, "map": dst_name, "spot": list(spot),
                "overrides": {k: list(v) for k, v in (overrides or {}).items()},
                "snap": bool(snap), "stationary": bool(stationary), "no_nuke": bool(no_nuke),
                "env": env, "weather": weather, "respawns": respawns, "source": sig}
    write_atomic(out[:-4] + SETTINGS_EXT, json.dumps(settings, indent=1))
    return out, plan_fit(t, places, pos, spot[2]), [m[0] for m in moved], bad


def sync_missions(wt, force=False, settle=1.5, no_nuke=None):
    """Rebuild every Map Writer mission whose Ask3lad mission changed since it was made (new loadout,
    weapons, targets...), keeping your spawn spot, rotation and dragged units.
    Returns (rebuilt, problems): rebuilt = [(mission, map, fit, moved, bad)], problems = [text]."""
    folder = os.path.join(wt, "UserMissions", OUT_FOLDER)
    rebuilt, problems = [], []
    if not os.path.isdir(folder):
        return rebuilt, problems
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith(SETTINGS_EXT):
            continue
        try:
            with open(os.path.join(folder, fn), encoding="utf-8") as f:
                st = json.load(f)
            m, d = st["mission"], st["map"]
            spot = tuple(float(v) for v in st["spot"])
        except (OSError, ValueError, KeyError, TypeError):
            problems.append("%s: settings file is unreadable" % fn)
            continue
        if m not in MISSIONS or d not in MAPS:
            problems.append("%s: unknown mission or map" % fn)
            continue
        src = mission_path(wt, m)
        if not os.path.exists(src):
            continue  # Ask3lad's mission is gone; leave ours as it is
        if not force:
            if source_sig(src) == st.get("source"):
                continue
            if time.time() - os.path.getmtime(src) < settle:
                continue  # Ask3lad's app may still be writing - pick it up on the next check
        try:
            over = {k: tuple(v) for k, v in st.get("overrides", {}).items()}
            nn = st.get("no_nuke", True) if no_nuke is None else no_nuke
            _, f, moved, bad = build(wt, m, d, spot, st.get("snap", True), None, over, st.get("stationary", False), nn,
                                     st.get("env"), st.get("weather"), st.get("respawns"))
            rebuilt.append((m, d, f, moved, bad))
        except Exception as e:  # keep going with the others
            _note_error("sync: rebuilding a mission")
            problems.append("%s (%s): %s" % (m, MAPS[d]["label"], e))
    return rebuilt, problems


def unsynced_missions(wt):
    """Map Writer missions made before auto-sync existed (no settings file)."""
    folder = os.path.join(wt, "UserMissions", OUT_FOLDER)
    if not os.path.isdir(folder):
        return []
    names = set(os.listdir(folder))
    return [f for f in names if f.startswith("mw_") and f.endswith(".blk") and f[:-4] + SETTINGS_EXT not in names]


# ---------------------------------------------------------------- GUI
def find_wt():
    for d in WT_GUESSES:
        if os.path.isdir(os.path.join(d, "UserMissions")):
            return d
    return ""


AREAS = json.loads(read_pack("areas.json")) if "areas.json" in PACKED else {}
VEHICLES = json.loads(read_pack("vehicles.json").decode("utf-8")) if "vehicles.json" in PACKED else {}


SHIPS = json.loads(read_pack("ships.json")) if "ships.json" in PACKED else {}          # id -> [length m, draft m]
AIRFIELDS = json.loads(read_pack("airfields.json")) if "airfields.json" in PACKED else {}  # dynaf_* -> runway + flat area


def vehicle_name(unit_class):
    return VEHICLES.get(unit_class) or unit_class.replace("_", " ")


def short_name(unit_class):
    """'Wyoming-class, USS Wyoming (BB-32), 1927' -> 'USS Wyoming (BB-32)'"""
    n = vehicle_name(unit_class)
    parts = [x.strip() for x in n.split(",")]
    if len(parts) > 1 and parts[0].endswith("-class"):
        parts = parts[1:]
    if len(parts) > 1 and parts[-1].isdigit():
        parts = parts[:-1]
    return ", ".join(parts)
AREA_COLORS = {
    "Tank battle area": "#ff4040", "Air battle area": "#4db8ff", "Naval battle area": "#2de0c8",
    "Heli battle area": "#c27bff", "Capture point": "#ffd400", "Airfield": "#ffa0dc",
    "Tank spawn": "#7dff4a", "Air spawn": "#8fd3ff", "Naval spawn": "#00e5ff", "Heli spawn": "#d9a6ff",
}
LAYERS = [("Battle areas", "battle"), ("Captures", "capture"), ("Spawns", "spawn"), ("Airfields", "airfield")]
CANVAS = 680


OWNER_FILE = "map_writer_installation.json"  # in the game's UserMissions folder: the copy of this tool that looks after it


def one_copy(wt, ask):
    """One copy of the tool per game. Each copy keeps its own settings, so two copies working on the same game
    overwrite each other's changes to the test drive vehicles and clear each other's picks. The game folder
    remembers which copy looks after it (id + folder); a different copy asks before it takes over.
    ask(folder of the other copy) -> True to take over. Returns False if this copy should close."""
    if not wt or not os.path.isdir(os.path.join(wt, "UserMissions")):
        return True
    me = load_app_settings().get("install_id")
    if not me:
        me = os.urandom(8).hex()
        save_app_settings(install_id=me)
    path = os.path.join(wt, "UserMissions", OWNER_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            own = json.load(f)
    except (OSError, ValueError):
        own = {}
    here = os.path.normcase(os.path.abspath(HERE))
    other = str(own.get("folder") or "")
    elsewhere = bool(other) and os.path.normcase(os.path.abspath(other)) != here
    if own.get("id") == me and not elsewhere:
        return True  # this copy already looks after the game
    if elsewhere and os.path.isdir(other) and not ask(other):  # a copy that is gone (deleted, moved) doesn't count
        return False
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"id": me, "folder": HERE}, f, indent=1)
    except OSError:
        pass
    return True


def gui():
    import io
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from PIL import Image, ImageTk

    root = tk.Tk()
    try:  # the dark look (theme.py in data)
        import theme
        theme.apply(root)
    except Exception:
        pass
    for d_ in (HERE, os.path.join(HERE, "data")):  # our icon in the title bar and taskbar (not Tk's feather)
        if os.path.isfile(os.path.join(d_, "app.ico")):
            try:
                root.iconbitmap(default=os.path.join(d_, "app.ico"))
            except tk.TclError:
                pass
            break
    root.title("NDX Map Writer")
    ico = next((os.path.join(d, "app.ico") for d in DATA_DIRS if os.path.isfile(os.path.join(d, "app.ico"))), None)
    if ico:  # our icon instead of Tk's feather, for this window and every pop-up
        try:
            root.iconbitmap(default=ico)
        except tk.TclError:
            pass
    root.geometry("1320x880")  # 24 Nov: + the left sidebar (ui.Nav)
    root.minsize(1250, 860)  # 26 Nov: the map page's title line + bottom bar around the 680 px map

    wt = tk.StringVar(value=find_wt())
    if not one_copy(wt.get(), lambda other: messagebox.askyesno("Map Writer", (
            "Another copy of this tool already looks after this War Thunder folder:\n\n%s\n\n"
            "Each copy keeps its own settings, so two copies would overwrite each other's changes to your test "
            "drive vehicles.\n\nUse THIS copy from now on?\n\n"
            "Yes - this copy takes over; don't use the other one on this game any more.\n"
            "No - close this copy and change nothing.") % other, icon="warning", default="no")):
        root.destroy()
        return
    mission = tk.StringVar(value="Ground")
    kind = tk.StringVar(value="All maps")
    order = tk.StringVar(value="Best fit first")
    show_all = tk.BooleanVar(value=False)
    search = tk.StringVar()
    view_name = tk.StringVar()
    snap = tk.BooleanVar(value=True)
    still = tk.BooleanVar(value=True)
    no_nuke = tk.BooleanVar(value=load_app_settings().get("no_nuke", True))
    layer_on = {cat: tk.BooleanVar(value=True) for _, cat in LAYERS}
    info = tk.StringVar(value="Pick a map on the left.")
    fit_text = tk.StringVar(value="")
    S = {"map": None, "views": [], "img": None, "box": None, "vbox": None, "tkimg": None,
         "places": None, "spot": None, "plan": None, "busy": False, "pan": None,
         "over": {}, "markers": [], "drag": None, "ghost": None}
    labels = tk.BooleanVar(value=True)

    # ---- top: game folder
    top = ttk.Frame(root); top.pack(fill="x", padx=8, pady=6)
    ttk.Label(top, text="War Thunder folder:").pack(side="left")
    ttk.Entry(top, textvariable=wt).pack(side="left", fill="x", expand=True, padx=4)
    ttk.Button(top, text="Browse…", command=lambda: wt.set(filedialog.askdirectory() or wt.get())).pack(side="left")

    try:  # optional: an add-on module (data\\local_extras.py), if there is one, may add its own buttons to the top bar
        import local_extras
        local_extras.top_bar(top, wt, HERE)
    except ImportError:
        pass

    # ---- pages: the left sidebar (data\ui.py - its PAGES list says where each page sits); the old tab row if it
    # can't start
    try:
        import ui
        tabs = ui.Nav(root)
    except Exception:
        tabs = ttk.Notebook(root)
    if hasattr(tabs, "body"):  # the sidebar runs full height; the game folder bar sits above the pages
        top.pack_forget()
        top.pack(in_=tabs.body, fill="x", pady=(8, 2))
        top.lift()
        tabs.pack(fill="both", expand=True)
    else:
        tabs.pack(fill="both", expand=True, padx=8)
    map_tab = ttk.Frame(tabs); tabs.add(map_tab, text="  Map Writer  ")
    try:
        import air_battle
        ab_tab = ttk.Frame(tabs); tabs.add(ab_tab, text="  Air Battle  ")
        air_battle.build_tab(ab_tab, wt, lambda: (S["map"], S["spot"]),
                             lambda: {"env": TIMES[time_cb.current()][1], "weather": WEATHERS[wx_cb.current()][1]},
                             sys.modules[__name__])
    except Exception as e:
        _note_error("Air Battle page")
        err = ttk.Frame(tabs); tabs.add(err, text="  Air Battle  ")
        ttk.Label(err, text=f"Air Battle couldn't start: {e}\n\nKeep air_battle.py and battle.json next to the Map Writer.",
                  justify="left").pack(padx=12, pady=12, anchor="w")
    def select_map(name, spot, env=None, weather=None):
        """Show this map, spawn spot and sky on the Map Writer tab (for loading a saved ground battle)."""
        S.update(map=name, plan=None, views=MAPS[name].get("views", []), spot=tuple(spot) if spot else None)
        S["over"].clear()
        view_box.config(values=[v["name"] for v in S["views"]])
        if S["views"]:
            view_name.set(S["views"][0]["name"]); set_view()
        draw_legend()
        time_cb.current(next((j for j, (_, v) in enumerate(TIMES) if v == env), 0))
        wx_cb.current(next((j for j, (_, v) in enumerate(WEATHERS) if v == weather), 0))
        load_places()
        refresh()
        if S["places"] is not None and S["spot"] is not None:
            replan(); show_layout()

    try:
        import ground_battle
        gb_tab = ttk.Frame(tabs); tabs.add(gb_tab, text="  Ground Battle  ")
        ground_battle.build_tab(gb_tab, wt, lambda: (S["map"], S["spot"]),
                                lambda: {"env": TIMES[time_cb.current()][1], "weather": WEATHERS[wx_cb.current()][1]},
                                sys.modules[__name__], select_map)
    except Exception as e:
        _note_error("Ground Battle page")
        err = ttk.Frame(tabs); tabs.add(err, text="  Ground Battle  ")
        ttk.Label(err, text=f"Ground Battle couldn't start: {e}\n\nKeep ground_battle.py, air_battle.py and battle.json "
                  "next to the Map Writer (or in data).", justify="left").pack(padx=12, pady=12, anchor="w")
    try:
        import damage
        dmg_tab = ttk.Frame(tabs); tabs.add(dmg_tab, text="  Damage  ")
        damage.build_tab(dmg_tab, wt, sys.modules[__name__],
                         lambda: len(sync_missions(wt.get(), True, no_nuke=no_nuke.get())[0]))
    except Exception as e:
        _note_error("Damage page")
        err = ttk.Frame(tabs); tabs.add(err, text="  Damage  ")
        ttk.Label(err, text=f"Damage tab couldn't start: {e}\n\nKeep damage.py next to the Map Writer (or in data).",
                  justify="left").pack(padx=12, pady=12, anchor="w")
    try:
        import skins
        sk_tab = ttk.Frame(tabs); tabs.add(sk_tab, text="  Additional Vehicle Customization  ")
        skins.build_tab(sk_tab, wt, sys.modules[__name__])
    except Exception as e:
        _note_error("Customization page")
        err = ttk.Frame(tabs); tabs.add(err, text="  Additional Vehicle Customization  ")
        ttk.Label(err, text=f"Vehicle Customization tab couldn't start: {e}\n\nKeep skins.py and battle.json next to the Map Writer "
                  "(or in data).", justify="left").pack(padx=12, pady=12, anchor="w")
    def version_check():  # a game update can outdate our vehicle data: say so once per game version
        try:
            import air_battle
            game, data = game_version(wt.get()), air_battle.DATA.get("game_version", "")
            if game and data and game.split(".")[:3] != data.split(".")[:3] and \
                    load_app_settings().get("warned_version") != game:
                save_app_settings(warned_version=game)
                messagebox.showwarning("NDX Map Writer", "War Thunder was updated to %s, but the Map Writer's vehicle "
                                       "data is from %s.\n\nEverything keeps working, but new vehicles, camos and radars "
                                       "are missing and changed ones may be off until the data is updated." % (game, data))
        except Exception:
            pass
    root.after(1500, version_check)

    def ask3lad_check():  # his app updates itself: say once per version that ours wasn't tested with it yet
        try:
            import applog, update_check as uc
            his = uc.ask3lad_version()
            applog.log("Ask3lad's app: %s (tested with %s)" % (his or "version not found", uc.ASK3LAD_TESTED))
            if uc.ask3lad_newer(his) and load_app_settings().get("warned_ask3lad") != his:
                save_app_settings(warned_ask3lad=his)
                messagebox.showwarning("NDX Map Writer", "Ask3lad's app was updated to %s. This version of the Map "
                                       "Writer was tested with %s.\n\nMost things should keep working. If a page fails "
                                       "or looks wrong, look for a newer version of the Map Writer." % (his, uc.ASK3LAD_TESTED))
        except Exception:
            pass
    root.after(2500, ask3lad_check)
    try:
        import loadout_fixer
        fix_tab = ttk.Frame(tabs); tabs.add(fix_tab, text="  Loadout Fixer  ")
        loadout_fixer.build_tab(fix_tab, wt)
    except Exception as e:  # missing file or zstandard: the Map Writer still works
        _note_error("Loadout Fixer page")
        err = ttk.Frame(tabs); tabs.add(err, text="  Loadout Fixer  ")
        ttk.Label(err, text=f"Loadout Fixer couldn't start: {e}\n\nKeep loadout_fixer.py and views.json next to the "
                  "Map Writer, and run Start Map Writer.bat once (it installs zstandard).", justify="left").pack(padx=12, pady=12, anchor="w")
    if hasattr(tabs, "load_extras"):  # pages the sidebar builds itself (ui.EXTRA), then the last page you had open
        try:
            tabs.load_extras(wt, sys.modules[__name__])
        except Exception:
            pass

    # 26 Nov: the page style (data\ui.py) - title line (+ the view controls on its right), the left column as three
    # tabs (1 Map: pick it / 2 Spawn / 3 Mission: settings rows), the map on the right, Create / Load / status in the
    # bottom bar. Same variables and functions as before. Without ui.py: the old layout's look is gone, so it needs it.
    import ui
    _, tools = ui.page_title(map_tab, "Map Writer", tools=True)
    ttk.Label(tools, text="View:").pack(side="left")
    view_box = ttk.Combobox(tools, textvariable=view_name, state="readonly", width=20)
    view_box.pack(side="left", padx=(4, 8))
    for label, cat in LAYERS:
        ttk.Checkbutton(tools, text=label, variable=layer_on[cat], command=lambda: redraw()).pack(side="left", padx=4)
    ttk.Checkbutton(tools, text="Names", variable=labels, command=lambda: redraw()).pack(side="left", padx=4)
    bar = ui.bottom_bar(map_tab)
    left, right = ui.body(map_tab, CANVAS)
    cv = tk.Canvas(right, width=CANVAS, height=CANVAS, bg="#10141a", highlightthickness=0, cursor="crosshair")
    cv.pack(anchor="nw")
    legend = tk.Canvas(right, width=CANVAS, height=40, bg="#1b2027", highlightthickness=0)
    legend.pack(anchor="nw", pady=(4, 0))
    ttk.Label(left, textvariable=fit_text, font=("Segoe UI", 10, "bold"), wraplength=380, justify="left").pack(
        side="bottom", anchor="w", pady=(6, 0))
    tabs_ = ui.steps(left, ["Map", "Spawn", "Mission"])

    # ---- 1 Map: mission + map list
    p = tabs_["Map"]
    slot = ui.row(p, "Mission")
    for m in MISSIONS:
        ttk.Radiobutton(slot, text=m, value=m, variable=mission, style=ui.on_card("radio")).pack(side="left", padx=(6, 0))
    slot = ui.row(p, "Show")
    kinds = ["All maps"] + sorted({v["kind"] for v in MAPS.values()})
    ttk.Combobox(slot, values=kinds, textvariable=kind, state="readonly", width=14).pack(side="left")
    ttk.Combobox(slot, values=["Best fit first", "By name"], textvariable=order, state="readonly", width=13).pack(side="left", padx=(4, 0))
    ttk.Checkbutton(ui.row(p, "Also maps that don't suit it"), variable=show_all, style=ui.on_card("check"),
                    command=lambda: refresh()).pack()
    ttk.Entry(ui.row(p, "Search"), textvariable=search, width=26).pack()
    lf = ttk.Frame(p); lf.pack(fill="both", expand=True, pady=(6, 2))
    lst = tk.Listbox(lf, activestyle="none", font=("Consolas", 9), exportselection=False)
    sb = ttk.Scrollbar(lf, command=lst.yview); lst.config(yscrollcommand=sb.set)
    lst.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
    ttk.Label(p, text="% = how well the layout fits that map automatically (grey = poor fit; you can still place it "
              "yourself)", foreground="#8d9099", wraplength=370, justify="left").pack(fill="x")
    shown = []

    def refresh(*_):
        lst.delete(0, "end"); shown.clear()
        q = search.get().lower()
        fit_of = lambda k: FIT.get("%s|%s" % (mission.get(), k), -1)
        if order.get() == "By name":
            items = sorted(MAPS.items(), key=lambda kv: (kv[1]["label"], kv[0]))
        else:
            items = sorted(MAPS.items(), key=lambda kv: (-fit_of(kv[0]), kv[1]["label"]))
        lv = os.path.join(wt.get(), "levels")
        for k, v in items:
            if kind.get() != "All maps" and v["kind"] != kind.get():
                continue
            if v["kind"] != "Ask3lad custom" and os.path.isdir(lv) and not os.path.isfile(os.path.join(lv, k + ".bin")):
                continue  # 26 Nov: the game no longer has this map (e.g. hangar_field) - a mission there won't load
            if q and q not in v["label"].lower() and q not in k.lower():
                continue
            why = UNSUITABLE.get("%s|%s" % (mission.get(), k))
            if why and not show_all.get():
                continue
            f = fit_of(k)
            shown.append(k)
            lst.insert("end", "%4s %-12s %s%s" % ("%d%%" % round(f * 100) if f >= 0 else "?", v["kind"][:12], v["label"],
                                                  "  (unsuitable)" if why else ""))
            if why or 0 <= f < 0.6:
                lst.itemconfig("end", foreground="#6b6e75")
        if S["map"] in shown:
            i = shown.index(S["map"]); lst.selection_set(i); lst.see(i)

    # ---- 2 Spawn / 3 Mission: settings rows
    p = tabs_["Spawn"]
    btn = lambda m, t, c, **k: ttk.Button(m, text=t, command=c, style=ui.on_card("button"), **k)
    ui.section(p, "Your spawn", first=True)
    slot = ui.row(p, "Rotate")
    btn(slot, "⟲ 15°", lambda: rotate(-15), width=6).pack(side="left")
    btn(slot, "⟳ 15°", lambda: rotate(15), width=6).pack(side="left", padx=2)
    btn(slot, "Best here", lambda: best_rot()).pack(side="left")
    btn(ui.row(p, "Best spot on this map", "Finds it for you"), "Auto", lambda: auto()).pack()
    btn(ui.row(p, "Units I dragged", "Puts them back"), "Reset", lambda: (S["over"].clear(), replan())).pack()
    ttk.Checkbutton(ui.row(p, "Move units that don't fit", "To the nearest good spot"), variable=snap,
                    style=ui.on_card("check"), command=lambda: replan()).pack()
    ttk.Checkbutton(ui.row(p, "Ships stay where I put them", "No sailing around"), variable=still,
                    style=ui.on_card("check")).pack()
    p = tabs_["Mission"]
    ui.section(p, "Mission", first=True)
    time_cb = ttk.Combobox(ui.row(p, "Time"), state="readonly", width=17, values=[a for a, _ in TIMES]); time_cb.current(0)
    time_cb.pack()
    wx_cb = ttk.Combobox(ui.row(p, "Weather"), state="readonly", width=17, values=[a for a, _ in WEATHERS]); wx_cb.current(0)
    wx_cb.pack()
    resp_cb = ttk.Combobox(ui.row(p, "Respawns", "The game's own: 4"), state="readonly", width=18,
                           values=[a for a, _ in RESPAWNS])
    resp_cb.current(len(RESPAWNS) - 1)  # unlimited
    resp_cb.pack()
    ttk.Checkbutton(ui.row(p, "Turn off Ask3lad's nuke event", "All my Air missions"), variable=no_nuke,
                    style=ui.on_card("check"), command=lambda: nuke_toggled()).pack()
    ui.section(p, "My missions")
    btn(ui.row(p, "Sync with Ask3lad's loadout", "Also automatic after each Apply in his app"),
        "Sync now", lambda: run_sync(True)).pack()
    btn(ui.row(p, "Output folder"), "Open", lambda: open_folder()).pack()

    # ---- bottom bar
    go = ttk.Button(bar, text="Create mission", command=lambda: create()); go.pack(side="left")
    saved_cb = ttk.Combobox(bar, state="readonly", width=26, postcommand=lambda: list_saved())
    saved_cb.set("Load a mission I made…")
    saved_cb.pack(side="left", padx=(8, 0))
    saved_cb.bind("<<ComboboxSelected>>", lambda e: load_saved())
    ttk.Button(bar, text="Delete all mine", command=lambda: clear_all()).pack(side="left", padx=(6, 0))
    ttk.Label(bar, textvariable=info, wraplength=560, justify="left").pack(side="left", padx=(12, 0))

    # ---- coordinates
    def w2c(x, z):
        vx0, vz0, vx1, vz1 = S["vbox"]
        return (x - vx0) / (vx1 - vx0) * CANVAS, (vz1 - z) / (vz1 - vz0) * CANVAS

    def c2w(cx, cy):
        vx0, vz0, vx1, vz1 = S["vbox"]
        return vx0 + cx / CANVAS * (vx1 - vx0), vz1 - cy / CANVAS * (vz1 - vz0)

    # ---- drawing
    def draw_legend():
        legend.delete("all")
        x = 8
        items = [("You", "#ffe14d"), ("Target", "#ff5050"), ("Shooter", "#ff9f40"), ("Ship", "#40a0ff"),
                 ("Aircraft", "#ffffff"), ("Placed by you", "#00e5a0"), ("Moved to fit", "#ff4dff"), ("Doesn't fit", "#ff2d2d")]
        for lab, col in items:
            legend.create_oval(x, 6, x + 9, 15, fill=col, outline="")
            legend.create_text(x + 13, 11, text=lab, anchor="w", fill="#ddd", font=("Segoe UI", 8)); x += 22 + 6 * len(lab)
        x = 8
        for lab in (sorted({a["label"] for a in AREAS.get(S["map"], [])}) if S["map"] else []):
            col = AREA_COLORS.get(lab, "#ccc")
            legend.create_rectangle(x, 25, x + 9, 34, outline=col, width=2)
            legend.create_text(x + 13, 30, text=lab, anchor="w", fill="#ddd", font=("Segoe UI", 8)); x += 22 + 6 * len(lab)

    def redraw():
        cv.delete("all")
        if S["img"] is None:
            cv.create_text(CANVAS / 2, CANVAS / 2, text="Pick a map on the left", fill="#888", font=("Segoe UI", 14))
            return
        bx0, bz0, bx1, bz1 = S["box"]; vx0, vz0, vx1, vz1 = S["vbox"]
        W, H = S["img"].size
        crop = (int((vx0 - bx0) / (bx1 - bx0) * W), int((bz1 - vz1) / (bz1 - bz0) * H),
                int((vx1 - bx0) / (bx1 - bx0) * W), int((bz1 - vz0) / (bz1 - bz0) * H))
        S["tkimg"] = ImageTk.PhotoImage(S["img"].crop(crop).resize((CANVAS, CANVAS), Image.BILINEAR))
        cv.create_image(0, 0, anchor="nw", image=S["tkimg"])
        sx = CANVAS / (vx1 - vx0); sz = CANVAS / (vz1 - vz0)
        for a in AREAS.get(S["map"], []):
            if not layer_on[a["cat"]].get():
                continue
            col = AREA_COLORS.get(a["label"], "#ccc")
            if "box" in a:
                pts = [c for x, z in a["box"] for c in w2c(x, z)]
                cv.create_polygon(*pts, outline=col, fill="", width=2, dash=(6, 3))
                tx, ty = min(pts[0::2]), min(pts[1::2])
                cv.create_text(tx + 4, ty + 4, text=a["label"], anchor="nw", fill=col, font=("Segoe UI", 9, "bold"))
            else:
                cx, cy = w2c(*a["c"])
                if a["cat"] == "spawn":
                    cv.create_polygon(cx, cy - 5, cx + 5, cy, cx, cy + 5, cx - 5, cy, fill=col, outline="black")
                else:
                    rx, ry = max(a["r"] * sx, 6), max(a["r"] * sz, 6)
                    cv.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, outline=col, width=2)
                    if a.get("tag"):
                        cv.create_text(cx, cy, text=a["tag"], fill=col, font=("Segoe UI", 9, "bold"))
        draw_layout()

    def draw_layout():
        S["markers"] = []
        drawn_af = set()
        if not (S["places"] and S["spot"] and S["plan"]):
            return
        pos, moved, bad = S["plan"]
        moved_names = {m[0]: m for m in moved}
        ang = S["spot"][2]
        vx0, vz0, vx1, vz1 = S["vbox"]
        mpp = (vx1 - vx0) / CANVAS  # metres per pixel
        t = terrain(S["map"])
        for p in S["places"]:  # airfields: flat area + runway
            if p.block != "units" or p.cls == "corner" or p.unit_class not in AIRFIELDS or p.name in drawn_af:
                continue
            drawn_af.add(p.name)
            x, z = pos[id(p)]
            a = AIRFIELDS[p.unit_class]
            ok = fits(t, p, x, z, ang)
            cx, cz, L, W = a["flat"]
            box = [local_to_world(p, ang, x, z, cx + sx * L / 2, cz + sz * W / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            cv.create_polygon(*[c for q in box for c in w2c(*q)], outline="#ffffff" if ok else "#ff2d2d", fill="", dash=(4, 3), width=2)
            (sx_, sz_), (ex_, ez_) = a["runway"]
            hw = a["width"] / 2
            rw = [local_to_world(p, ang, x, z, lx, lz) for lx, lz in ((sx_, sz_ - hw), (ex_, ez_ - hw), (ex_, ez_ + hw), (sx_, sz_ + hw))]
            cv.create_polygon(*[c for q in rw for c in w2c(*q)], fill="#c8c8c8", outline="#202020")
            tx, ty = w2c(*local_to_world(p, ang, x, z, (sx_ + ex_) / 2, cz - W / 2 - 150))
            km = math.hypot(ex_ - sx_, ez_ - sz_) / 1000
            note = " - scenery (air start)" if SPAWN_MODE == "air" else ("" if ok else " - too uneven, even raised")
            cv.create_text(tx, ty, text="Airfield (%.1f km runway)%s" % (km, note),
                           fill="#ffffff" if ok else "#ff6060", font=("Segoe UI", 8, "bold"))
        drawn = set()
        for p in S["places"]:
            if p.block != "units" or p.cls == "corner" or p.name in drawn or p.name == "You":
                continue
            if p.unit_class in AIRFIELDS:
                x, z = w2c(*pos[id(p)])
                S["markers"].append((p.name, x, z)); drawn.add(p.name)
                cv.create_rectangle(x - 5, z - 5, x + 5, z + 5, fill="#c8c8c8", outline="black")
                continue
            if p.weight < 1 and p.name not in S["over"]:
                continue
            drawn.add(p.name)
            x, z = w2c(*pos[id(p)])
            if p.cls == "air":
                col, r = "#ffffff", 4
            elif p.kind == "ships":
                col, r = "#40a0ff", 5
            elif p.name.startswith("Target_"):
                col, r = "#ff5050", 5
            elif p.name.startswith("Shooter_"):
                col, r = "#ff9f40", 5
            else:
                col, r = "#ffcc80", 4
            if p.name in moved_names:
                ox, oz = w2c(*moved_names[p.name][1])
                cv.create_line(ox, oz, x, z, fill="#ff4dff", dash=(3, 2), width=2)
                cv.create_oval(x - r - 3, z - r - 3, x + r + 3, z + r + 3, outline="#ff4dff", width=2)
            if p.name in S["over"]:
                cv.create_oval(x - r - 5, z - r - 5, x + r + 5, z + r + 5, outline="#00e5a0", width=2)
            if p.name in bad:
                cv.create_line(x - 7, z - 7, x + 7, z + 7, fill="#ff2d2d", width=3)
                cv.create_line(x - 7, z + 7, x + 7, z - 7, fill="#ff2d2d", width=3)
            if p.kind == "ships":
                hull = ship_size(p)[0] / 2 / mpp
                if hull > r + 2:
                    cv.create_oval(x - hull, z - hull, x + hull, z + hull, outline=col, width=1, dash=(2, 2))
            if p.cls == "air":
                cv.create_line(x - 6, z, x + 6, z, fill=col, width=2); cv.create_line(x, z - 6, x, z + 6, fill=col, width=2)
            else:
                cv.create_oval(x - r, z - r, x + r, z + r, fill=col, outline="black")
            if labels.get() and p.unit_class:
                t = short_name(p.unit_class)
                cv.create_text(x + 9, z + 1, text=t, anchor="w", fill="black", font=("Segoe UI", 8, "bold"))
                cv.create_text(x + 8, z, text=t, anchor="w", fill=col, font=("Segoe UI", 8, "bold"))
            S["markers"].append((p.name, x, z))
        # the player on top, with a heading arrow
        you = next((p for p in S["places"] if p.block == "units" and p.name == "You"), None)
        if you:
            x, z = w2c(*pos[id(you)])
            a = S["spot"][2]
            fx = you.axes[0][0] * math.cos(a) + you.axes[0][2] * math.sin(a)
            fz = -you.axes[0][0] * math.sin(a) + you.axes[0][2] * math.cos(a)
            n = math.hypot(fx, fz) or 1
            cv.create_line(x, z, x + fx / n * 26, z - fz / n * 26, fill="#ffe14d", width=3, arrow="last")
            cv.create_oval(x - 7, z - 7, x + 7, z + 7, fill="#ffe14d", outline="black", width=2)
            you_txt = "YOU: " + short_name(you.unit_class) if you.unit_class and not you.unit_class.startswith(("userVehicles", "ask3lad_")) else "YOU"
            cv.create_text(x + 11, z - 9, text=you_txt, anchor="sw", fill="black", font=("Segoe UI", 9, "bold"))
            cv.create_text(x + 10, z - 10, text=you_txt, anchor="sw", fill="#ffe14d", font=("Segoe UI", 9, "bold"))
            S["markers"].append(("You", x, z))
        if S["ghost"]:  # unit being dragged: green = fits there, red = doesn't
            name, gx, gy, ok = S["ghost"]
            col = "#00ff66" if ok else "#ff2d2d"
            cv.create_oval(gx - 9, gy - 9, gx + 9, gy + 9, outline=col, width=3)
            cv.create_text(gx + 12, gy - 12, text=name if ok else name + " - can't go here", anchor="sw",
                           fill=col, font=("Segoe UI", 9, "bold"))

    # ---- state changes
    def replan():
        if not (S["places"] and S["spot"] and S["map"]):
            redraw(); return
        t = terrain(S["map"])
        S["plan"] = plan(t, S["places"], S["spot"], snap.get(), S["over"])
        f = plan_fit(t, S["places"], S["plan"][0], S["spot"][2])
        pos, moved, bad = S["plan"]
        msg = "Fit: %d%%" % round(f * 100)
        if S["over"]:
            msg += "   ·   %d unit(s) placed by you" % len(S["over"])
        if moved:
            msg += "   ·   %d unit(s) moved to fit" % len(moved)
        if bad:
            msg += "   ·   %d unit(s) can't fit on this map: %s" % (len(bad), ", ".join(bad[:6]))
        you = next((p for p in S["places"] if p.block == "units" and p.name == "You"), None)
        if you and you.cls == "water" and open_water(t, *pos[id(you)]) < 0.5:
            msg += "\n⚠ Your ship is in a small or narrow body of water."
        if you and you.cls == "water" and not fits(t, you, *pos[id(you)], S["spot"][2]):
            msg += "\n⚠ Your ship's hull doesn't fit here (too shallow or too close to shore)."
        elif you and you.cls == "ground" and t.cell_at(*pos[id(you)]) > 16:
            msg += "\n⚠ Coarse terrain here (outside the detailed area) - your tank drops in from a few metres up."
        if mission.get() == "Air":
            if SPAWN_MODE == "air":
                msg += "\nℹ You start in the air (set in Ask3lad's editor), so the airfield is just scenery and isn't checked."
            elif SPAWN_MODE == "carrier":
                msg += "\nℹ You start on the carrier (set in Ask3lad's editor) - it needs open water."
            elif SPAWN_MODE == "runway":
                af = next((p for p in S["places"] if p.block == "units" and p.unit_class in AIRFIELDS), None)
                s_ = airfield_surface(t, af, S["spot"][2], *pos[id(af)]) if af else None
                msg += "\nℹ You start on the runway (set in Ask3lad's editor)."
                if s_:
                    deck = s_[1] + AIRFIELD_LIFT
                    wet = s_[0] <= t.water + WATER_CLEARANCE
                    if s_[1] <= t.water + WATER_CLEARANCE:
                        msg += " The airfield sits on the water, %.0f m above the waterline." % (deck - t.water)
                    elif wet:
                        msg += " The airfield is partly over water; its deck is %.0f m above the waterline." % (deck - t.water)
                    elif deck - s_[0] > 3:
                        msg += " The airfield is raised up to %.0f m above the ground under it." % (deck - s_[0])
                    else:
                        msg += " The ground under the airfield is flat."
        why = UNSUITABLE.get("%s|%s" % (mission.get(), S["map"]))
        if why:
            msg += "\n⚠ This map doesn't really suit the %s mission: %s." % (mission.get(), why)
        fit_text.set(msg)
        redraw()

    def show_layout():
        """Switch to the smallest view that shows the whole layout."""
        if not (S["plan"] and S["views"]):
            return
        pos, _, bad = S["plan"]
        pts = [pos[id(p)] for p in S["places"] if p.block == "units" and p.weight >= 1
               and p.cls in ("ground", "water") and p.name not in bad]
        x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
        z0, z1 = min(q[1] for q in pts), max(q[1] for q in pts)
        inside = lambda b: b[0] <= x0 and b[2] >= x1 and b[1] <= z0 and b[3] >= z1
        if S["vbox"] and inside(S["vbox"]):
            return
        views = sorted(S["views"], key=lambda v: (v["box"][2] - v["box"][0]) * (v["box"][3] - v["box"][1]))
        v = next((v for v in views if inside(v["box"])), views[-1])
        view_name.set(v["name"]); set_view()

    def set_view(*_):
        v = next((v for v in S["views"] if v["name"] == view_name.get()), None)
        if not v:
            return
        S["img"] = Image.open(io.BytesIO(read_pack(v["img"]))).convert("RGB")
        S["box"] = list(v["box"]); S["vbox"] = list(v["box"])
        redraw()

    def busy(text, work, done):
        if S["busy"]:
            return
        S["busy"] = True; info.set(text); go.config(state="disabled")
        def run():
            try:
                res, err = work(), None
            except Exception as e:  # shown in the window
                _note_error("Map Writer: a job")
                res, err = None, e
            def finish():
                S["busy"] = False; go.config(state="normal")
                if err:
                    info.set("Error: %s" % err)
                else:
                    done(res)
            root.after(0, finish)
        threading.Thread(target=run, daemon=True).start()

    def load_places():
        try:
            S["places"] = load_mission(wt.get(), mission.get())[1]
        except Exception as e:
            _note_error("reading the mission")
            S["places"] = None; info.set(str(e))

    def pick_map(*_):
        sel = lst.curselection()
        if not sel or shown[sel[0]] == S["map"]:
            return
        name = shown[sel[0]]
        S.update(map=name, spot=None, plan=None, views=MAPS[name].get("views", []))
        S["over"].clear()
        view_box.config(values=[v["name"] for v in S["views"]])
        if S["views"]:
            view_name.set(S["views"][0]["name"]); set_view()
        draw_legend()
        load_places()  # re-read Ask3lad's file: picks up changes made in his editor
        if S["places"] is None:
            return
        busy("Loading %s and finding a good spot…" % MAPS[name]["label"],
             lambda: auto_spot(terrain(name), S["places"]),
             lambda spot: (S.update(spot=spot), replan(), show_layout(),
                           info.set("Click = put YOUR spawn there · drag a unit = put it where you want · Q/E = rotate · "
                                    "wheel = zoom · right-drag = pan · Ctrl+wheel = rotate")))

    def change_mission(*_):
        S["places"] = None; S["plan"] = None; S["over"].clear()
        refresh()
        if S["map"] and not S.get("loading"):
            load_places()
            if S["places"]:
                auto()

    def auto():
        if not (S["map"] and S["places"]):
            return
        busy("Finding the best spot…", lambda: auto_spot(terrain(S["map"]), S["places"]),
             lambda spot: (S.update(spot=spot), replan(), show_layout(), info.set("Auto spot chosen. Click anywhere to move it.")))

    def rotate(deg):
        if S["spot"]:
            x, z, a = S["spot"]; S["spot"] = (x, z, a + math.radians(deg)); replan()

    def best_rot():
        if S["spot"] and S["map"]:
            x, z, _ = S["spot"]
            S["spot"] = (x, z, best_rotation(terrain(S["map"]), S["places"], x, z)); replan()

    def unit_at(cx, cy):
        best = None
        for name, x, y in S["markers"]:
            d = math.hypot(cx - x, cy - y)
            if d <= 10 and (best is None or d < best[0]):
                best = (d, name)
        return best[1] if best else None

    def unit_of(name):
        return next(p for p in S["places"] if p.block == "units" and p.name == name)

    def press(e):
        cv.focus_set()
        if S["img"] is None or not S["places"] or S["busy"]:
            return
        S["drag"] = unit_at(e.x, e.y) if S["plan"] else None
        if not S["drag"]:  # empty spot: put your spawn (and the layout) here
            x, z = c2w(e.x, e.y)
            a = S["spot"][2] if S["spot"] else 0.0
            pin_airfield()
            S["spot"] = (x, z, a); replan()

    def pin_airfield():
        """Air start: the airfield is only scenery, so moving your spawn leaves it where it is (pinned like a
        unit you dragged yourself; its parked aircraft and props stay with it). Runway / carrier: it follows you."""
        if SPAWN_MODE != "air" or not S["plan"]:
            return
        for p in S["places"]:
            if p.block == "units" and p.unit_class in AIRFIELDS and p.name not in S["over"]:
                S["over"][p.name] = S["plan"][0][id(p)]

    def drag(e):
        if not S["drag"]:
            return
        x, z = c2w(e.x, e.y)
        ok = S["drag"] == "You" or fits(terrain(S["map"]), unit_of(S["drag"]), x, z, S["spot"][2])
        S["ghost"] = (S["drag"], e.x, e.y, ok)
        redraw()

    def release(e):
        name, S["drag"], moved_it = S["drag"], None, S["ghost"] is not None
        S["ghost"] = None
        if not name or not moved_it:
            redraw(); return
        x, z = c2w(e.x, e.y)
        if name == "You":
            pin_airfield()
            S["spot"] = (x, z, S["spot"][2])
        else:
            S["over"][name] = (x, z)
        replan()

    def hover(e):
        if S["img"] is None or not S["map"]:
            return
        x, z = c2w(e.x, e.y)
        t = terrain(S["map"]) if S["map"] in _cache else None
        h = t.height(x, z) if t else None
        if h is None:
            what = "no terrain data"
        elif h < t.water:
            what = "water, %.0f m deep" % (t.water - h)
        else:
            what = "ground %.0f m%s" % (h, ", steep" if t.slope(x, z) >= 0.25 else "")
        u = unit_at(e.x, e.y) if S["markers"] else None
        if u and u != "You":
            q = unit_of(u)
            what = "%s: %s  —  drag to move it" % (u, vehicle_name(q.unit_class)) if q.unit_class else u
        elif u:
            what = "YOU  —  drag (or click elsewhere) to move your spawn and the layout"
        root.title("NDX Map Writer  —  x %.0f  z %.0f  —  %s" % (x, z, what))

    def zoom(e, factor):
        if S["vbox"] is None:
            return
        x, z = c2w(e.x, e.y)
        vx0, vz0, vx1, vz1 = S["vbox"]; bx0, bz0, bx1, bz1 = S["box"]
        w = min(max((vx1 - vx0) * factor, (bx1 - bx0) / 24), (bx1 - bx0))
        h = w * (bz1 - bz0) / (bx1 - bx0)
        fx, fz = (x - vx0) / (vx1 - vx0), (z - vz0) / (vz1 - vz0)
        S["vbox"] = [x - fx * w, z - fz * h, x - fx * w + w, z - fz * h + h]
        redraw()

    def wheel(e):
        up = (getattr(e, "delta", 0) > 0) or e.num == 4
        if e.state & 0x0004:  # Ctrl = rotate
            rotate(-5 if up else 5)
        else:
            zoom(e, 0.8 if up else 1.25)

    def pan_start(e):
        S["pan"] = (e.x, e.y, list(S["vbox"])) if S["vbox"] else None

    def pan_move(e):
        if not S["pan"]:
            return
        sx, sy, (vx0, vz0, vx1, vz1) = S["pan"]
        dx = (e.x - sx) / CANVAS * (vx1 - vx0); dz = (e.y - sy) / CANVAS * (vz1 - vz0)
        S["vbox"] = [vx0 - dx, vz0 + dz, vx1 - dx, vz1 + dz]
        redraw()

    def create():
        if not S["map"]:
            messagebox.showinfo("Map Writer", "Pick a map first."); return
        if not os.path.isdir(os.path.join(wt.get(), "UserMissions")):
            messagebox.showerror("Map Writer", "That doesn't look like the War Thunder folder (no UserMissions inside)."); return
        m, dst, spot, over = mission.get(), S["map"], S["spot"], dict(S["over"])

        def done(res):
            out, f, moved, bad = res
            msg = "Saved: %s   (fit %d%%)" % (out, round(f * 100))
            if moved:
                msg += "\nMoved to fit: " + ", ".join(moved[:10])
            if bad:
                msg += "\nCan't fit on this map (left where they land): " + ", ".join(bad[:10])
            if m == "Ground" and terrain(dst).cell > 16:
                msg += "\nNote: this map only has coarse terrain data, so tanks start a little high and drop onto the ground."
            msg += '\nIn game: Single missions > User missions > "Map Writer - %s (%s)"' % (m, MAPS[dst]["label"])
            msg += "\nAuto-sync: it updates by itself when you change loadout/targets and Apply in Ask3lad's app."
            info.set(msg)
        env, wx = TIMES[time_cb.current()][1], WEATHERS[wx_cb.current()][1]
        resp = RESPAWNS[resp_cb.current()][1]
        busy("Writing the mission…", lambda: build(wt.get(), m, dst, spot, snap.get(), None, over, still.get(), no_nuke.get(),
                                                   env, wx, resp), done)

    def open_folder():
        p = os.path.join(wt.get(), "UserMissions", OUT_FOLDER)
        os.makedirs(p, exist_ok=True); os.startfile(p)

    saved = []  # sidecar paths, in the dropdown's order

    def list_saved():
        """The missions you made (newest first), from the settings saved next to each one."""
        p = os.path.join(wt.get(), "UserMissions", OUT_FOLDER)
        saved.clear()
        names = []
        files = [os.path.join(p, f) for f in os.listdir(p) if f.endswith(SETTINGS_EXT)] if os.path.isdir(p) else []
        for f in sorted(files, key=os.path.getmtime, reverse=True):
            try:
                with open(f, encoding="utf-8") as fh:
                    st = json.load(fh)
            except (OSError, ValueError):
                continue
            if st.get("map") in MAPS and st.get("mission") in MISSIONS:
                saved.append(f)
                names.append("%s - %s  (%s)" % (st["mission"], MAPS[st["map"]]["label"],
                                                time.strftime("%d %b %H:%M", time.localtime(os.path.getmtime(f)))))
        saved_cb.configure(values=names or ["(no missions yet)"])

    def load_saved():
        """Put a mission you made back in the editor: map, spawn spot and direction, units you dragged, options.
        "Create mission" then overwrites it."""
        i = saved_cb.current()
        saved_cb.set("Load a mission I made…")
        if i < 0 or i >= len(saved):
            return
        try:
            with open(saved[i], encoding="utf-8") as fh:
                st = json.load(fh)
        except (OSError, ValueError) as e:
            info.set("Couldn't read that mission's settings: %s" % e); return
        name = st["map"]
        S["loading"] = True
        try:
            if mission.get() != st["mission"]:
                mission.set(st["mission"])  # its normal "find the best spot" is skipped while loading
        finally:
            S["loading"] = False
        S.update(map=name, plan=None, views=MAPS[name].get("views", []),
                 spot=tuple(st["spot"]) if st.get("spot") else None)
        S["over"].clear()
        S["over"].update({k: tuple(v) for k, v in (st.get("overrides") or {}).items()})
        view_box.config(values=[v["name"] for v in S["views"]])
        if S["views"]:
            view_name.set(S["views"][0]["name"]); set_view()
        draw_legend()
        snap.set(st.get("snap", True)); still.set(st.get("stationary", True))
        time_cb.current(next((j for j, (_, v) in enumerate(TIMES) if v == st.get("env")), 0))
        wx_cb.current(next((j for j, (_, v) in enumerate(WEATHERS) if v == st.get("weather")), 0))
        resp_cb.current(next((j for j, (_, v) in enumerate(RESPAWNS) if v == st.get("respawns")), 0))
        load_places()
        refresh()
        if S["places"] is None:
            return
        if S["spot"] is None:
            auto(); return
        replan(); show_layout()
        info.set("Loaded %s on %s. Change anything and press Create mission to update it." % (
            st["mission"], MAPS[name]["label"]))

    def clear_all():
        p = os.path.join(wt.get(), "UserMissions", OUT_FOLDER)
        files = [f for f in os.listdir(p) if f.startswith("mw_") and f.endswith(".blk")] if os.path.isdir(p) else []
        if files and messagebox.askyesno("Map Writer", "Delete %d Map Writer mission(s)?" % len(files)):
            for f in os.listdir(p):
                if f.startswith("mw_") and f.endswith((".blk", SETTINGS_EXT, ".groundbattle.json")):
                    os.remove(os.path.join(p, f))
            info.set("Deleted %d Map Writer mission(s)." % len(files))

    def run_sync(force=False):
        """Rebuild missions whose Ask3lad source changed. Runs on the UI thread (it's quick), so it
        never overlaps with what the window is doing."""
        if S["busy"] or S["drag"] or not os.path.isdir(os.path.join(wt.get(), "UserMissions")):
            return
        try:  # Ask3lad's air missions put you in the air at 0 km/h: fix them after each Apply in his app
            patch_ask3lad_speed(wt.get())
        except Exception:
            pass  # e.g. his file is locked right now: next check
        put_back, extra_problems = "", []
        try:  # 8 Dec (Dani): his Apply is a clean reset - the Customization extras it wiped are forgotten, not put back
            import skins
            put_back = skins.check_reset(wt.get(), sys.modules[__name__])
            if put_back:  # 18 Dec (Dani): warn clearly - the status line alone was missed
                root.after(200, lambda t=put_back: messagebox.showwarning("NDX Map Writer - picks cleared", t))
        except Exception as e:
            _note_error("Customization reset check")
            extra_problems = ["Customization reset check failed: %s" % e]
        rebuilt, problems = sync_missions(wt.get(), force, no_nuke=no_nuke.get())
        problems += extra_problems
        try:
            fixed = enforce_nuke(wt.get(), no_nuke.get())
        except Exception as e:
            _note_error("nuke setting")
            fixed = 0
            problems.append(str(e))
        if fixed:
            rebuilt.append(("nuke", None, 1.0, [], []))  # report below
        if rebuilt and S["places"] is not None:
            load_places()  # the window shows the new targets too
            replan()
        seen = S.setdefault("seen_problems", set())
        new_problems = [p for p in problems if force or p not in seen]
        seen.update(problems)
        if not (rebuilt or new_problems or force or put_back):
            return  # nothing new to say (known problems are shown once, not every 2 seconds)
        lines_ = [put_back] if put_back else []
        if rebuilt:
            real = [r for r in rebuilt if r[0] != "nuke"]
            if real:
                lines_.append("Synced with Ask3lad's latest changes: " + ", ".join("%s (%s)" % (m, MAPS[d]["label"]) for m, d, *_ in real))
            if len(real) != len(rebuilt):
                lines_.append("Nuke event is now %s in your Map Writer missions." % ("OFF" if no_nuke.get() else "ON"))
            for m, d, f, moved, bad in real:
                if moved or bad:
                    lines_.append("  %s (%s): fit %d%%%s%s" % (m, MAPS[d]["label"], round(f * 100),
                                                             ", moved to fit: " + ", ".join(moved[:6]) if moved else "",
                                                             ", can't fit: " + ", ".join(bad[:6]) if bad else ""))
        elif force and not problems:
            lines_.append("Nothing to sync - your Map Writer missions already match Ask3lad's missions.")
        if new_problems:
            lines_.append("Sync problems: " + "; ".join(new_problems[:4]))
        info.set("\n".join(lines_))

    def nuke_toggled():
        save_app_settings(no_nuke=no_nuke.get())
        try:
            n = enforce_nuke(wt.get(), no_nuke.get())
            info.set("Nuke event %s in %d Map Writer mission(s)." % ("turned OFF" if no_nuke.get() else "turned back ON", n)
                     if n else "Nuke event setting saved: %s for all Map Writer Air missions." % ("OFF" if no_nuke.get() else "ON"))
        except Exception as e:
            _note_error("nuke switch")
            info.set("Error: %s" % e)

    def auto_sync():
        try:
            run_sync(False)
        finally:
            root.after(2000, auto_sync)

    def startup():
        old = unsynced_missions(wt.get()) if os.path.isdir(os.path.join(wt.get(), "UserMissions")) else []
        run_sync(False)
        if old:
            info.set(info.get() + "\n%d older Map Writer mission(s) can't auto-sync yet - open and Create them once: %s"
                     % (len(old), ", ".join(sorted(old)[:5])))
        root.after(2000, auto_sync)

    # ---- bindings
    for var in (kind, search, order):
        var.trace_add("write", refresh)
    mission.trace_add("write", change_mission)
    view_box.bind("<<ComboboxSelected>>", set_view)
    lst.bind("<<ListboxSelect>>", pick_map)
    cv.bind("<ButtonPress-1>", press); cv.bind("<B1-Motion>", drag); cv.bind("<ButtonRelease-1>", release)
    cv.bind("<Motion>", hover)
    cv.bind("<MouseWheel>", wheel); cv.bind("<Button-4>", wheel); cv.bind("<Button-5>", wheel)
    cv.bind("<ButtonPress-3>", pan_start); cv.bind("<B3-Motion>", pan_move)
    cv.bind("<ButtonPress-2>", pan_start); cv.bind("<B2-Motion>", pan_move)
    cv.bind("<KeyPress-q>", lambda e: rotate(-15)); cv.bind("<KeyPress-e>", lambda e: rotate(15))
    refresh(); redraw(); draw_legend()
    root.after(700, startup)
    root.mainloop()


if __name__ == "__main__":
    gui()
